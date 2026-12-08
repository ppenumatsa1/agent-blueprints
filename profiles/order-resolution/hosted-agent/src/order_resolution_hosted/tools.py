"""Compose the real native model/MCP stage with fresh API-owned run authority."""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from pydantic import BaseModel, ConfigDict
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

from app.order_resolution.tool_contracts import OrderSummary, PaymentSummary, VerifiedReadBinding
from app.order_resolution.tool_middleware import DurableToolEventSink, TrustedPrincipal
from app.order_resolution.tool_policy import load_policy_path
from app.order_resolution.tool_stage import (
    BoundMCPTransport,
    ToolStage,
    ToolStageOutcome,
    TrustedRunContext,
)

from .model import create_chat_client


class ToolAuthority(BaseModel):
    model_config = ConfigDict(extra="forbid")

    binding_id: UUID
    run_id: UUID
    case_id: UUID
    tenant_id: str
    subject_id: str
    conversation_id: str
    channel: str
    purpose: str
    scopes: list[str]
    roles: list[str]
    issued_at: datetime
    expires_at: datetime
    order_id: str


class HostedToolStage:
    def __init__(self, store, caller, conversation_id):
        self.store = store
        self.caller = caller
        self.conversation_id = conversation_id

    async def run(self, case_id, conversation_id, *, summary_intent=None):
        span = trace.get_current_span()
        span.set_attribute("blueprint.workflow.stage", "tool_stage")
        try:
            outcome = await self._run(case_id, conversation_id, summary_intent=summary_intent)
        except BaseException as error:
            error_type = type(error).__name__
            span.set_attribute(
                "error.type",
                error_type
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]{0,127}", error_type)
                else "Error",
            )
            span.set_attribute("blueprint.tool_stage.status", "failed")
            span.set_status(Status(StatusCode.ERROR))
            raise
        span.set_attribute("blueprint.tool_stage.status", outcome.status)
        if outcome.status in {"failed", "timeout"}:
            span.set_attribute(
                "error.type",
                "TimeoutError" if outcome.status == "timeout" else "ToolStageFailure",
            )
            span.set_status(Status(StatusCode.ERROR))
        return outcome

    async def _run(self, case_id, conversation_id, *, summary_intent=None):
        if summary_intent is None:
            return ToolStageOutcome("no_call")
        requested = {
            "order_summary": "get_order_summary",
            "payment_summary": "get_payment_summary",
        }.get(summary_intent)
        if requested is None or conversation_id != self.conversation_id:
            return ToolStageOutcome("denied")
        authority = ToolAuthority.model_validate(
            await asyncio.to_thread(
                self.store.tool_request, case_id, self.caller, conversation_id, "authority"
            )
        )
        if (
            str(authority.case_id) != case_id
            or authority.conversation_id != conversation_id
            or authority.channel != "foundry-responses"
            or authority.purpose != "order-tool-read"
            or "workflow.read" not in authority.scopes
            or "Workflow.User" not in authority.roles
        ):
            return ToolStageOutcome("denied")

        async def write(case, observation_id, observation):
            receipt = await asyncio.to_thread(
                self.store.tool_request,
                case,
                self.caller,
                conversation_id,
                "observations",
                observation_id=str(observation_id),
                observation=observation.model_dump(mode="json"),
            )
            if receipt != {"observation_id": str(observation_id)}:
                raise RuntimeError("The tool observation acknowledgment is invalid.")

        sink = DurableToolEventSink(UUID(case_id), write)
        cached = await asyncio.to_thread(
            self.store.tool_request,
            case_id,
            self.caller,
            conversation_id,
            "receipt",
            tool_name=requested,
        )
        if set(cached) != {"receipt"}:
            raise RuntimeError("The tool receipt acknowledgment is invalid.")
        if cached["receipt"] is not None:
            receipt = cached["receipt"]
            if (
                set(receipt) != {"payload", "execution_id", "run_id", "tool_name"}
                or receipt["run_id"] != str(authority.run_id)
                or receipt["tool_name"] != requested
            ):
                raise RuntimeError("The tool receipt acknowledgment is invalid.")
            UUID(receipt["execution_id"])
            result_type = OrderSummary if requested == "get_order_summary" else PaymentSummary
            if result_type.model_validate(receipt["payload"]).order_id != authority.order_id:
                raise RuntimeError("The tool receipt acknowledgment is invalid.")
            trace.get_current_span().set_attribute("blueprint.tool_stage.receipt_reused", True)
            return ToolStageOutcome("success")
        if authority.expires_at <= datetime.now(timezone.utc):
            return ToolStageOutcome("denied")

        principal = TrustedPrincipal(
            authority.tenant_id,
            authority.subject_id,
            case_id,
            conversation_id,
            tuple(authority.roles),
            authority.expires_at,
        )
        context = TrustedRunContext(
            authority.tenant_id,
            authority.subject_id,
            case_id,
            conversation_id,
            authority.channel,
            str(authority.run_id),
            authority.issued_at,
            authority.expires_at,
        )
        binding = VerifiedReadBinding(
            authority.tenant_id,
            authority.subject_id,
            authority.case_id,
            authority.order_id,
            conversation_id,
            authority.channel,
            str(authority.run_id),
            authority.purpose,
            authority.issued_at,
            authority.expires_at,
        )
        import app.order_resolution.tool_stage as stage_module

        policy = load_policy_path(
            Path(stage_module.__file__).parent / "assets" / "order-tools.yaml"
        )
        http_clients = []

        async def resolve_principal(case, conversation):
            return principal if (case, conversation) == (case_id, conversation_id) else None

        async def resolve_binding(actor, run):
            return binding if actor == principal and run == context else None

        def client_factory(actor, bound, snapshot):
            http = httpx2.AsyncClient(
                trust_env=False,
                headers={
                    "Authorization": self.store.tool_authorization_header(),
                    "X-Order-Read-Binding": str(authority.binding_id),
                    "X-Order-Platform-User": self.caller.user_id,
                    "X-Order-Platform-Session": self.caller.session_id,
                    "X-Order-Platform-Call": self.caller.call_id,
                    "X-Order-Conversation": conversation_id,
                    "X-Order-Policy-Version": snapshot.version,
                    "X-Order-Policy-Digest": snapshot.digest,
                },
            )
            http_clients.append(http)
            return Client(
                streamable_http_client(self.store.tool_mcp_endpoint(), http_client=http),
                cache=None,
            )

        transport = BoundMCPTransport(
            binding_resolver=resolve_binding, client_factory=client_factory, require_receipt=True
        )
        stage = ToolStage(
            policy=policy,
            principal_resolver=resolve_principal,
            transport=transport,
            model_factory=create_chat_client,
            event_sink_factory=lambda case: sink,
        )
        trace.get_current_span().set_attribute("blueprint.tool_stage.receipt_reused", False)
        try:
            return await stage.run(
                case_id, conversation_id, summary_intent=summary_intent, run_context=context
            )
        finally:
            for http in http_clients:
                await http.aclose()
