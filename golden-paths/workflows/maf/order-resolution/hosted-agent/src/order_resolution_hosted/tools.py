"""Compose the real native model/MCP stage with fresh API-owned run authority."""

from __future__ import annotations

import asyncio
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import parse_qsl, urlsplit
from uuid import UUID, uuid4

import httpx2
from agent_framework_foundry_hosting import FoundryToolbox
from azure.ai.agentserver.core import get_request_context
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import CallToolResult
from pydantic import BaseModel, ConfigDict
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

from app.order_resolution.tool_contracts import (
    OrderSummary,
    PaymentSummary,
    ReadRequest,
    VerifiedReadBinding,
)
from app.order_resolution.tool_middleware import DurableToolEventSink, TrustedPrincipal
from app.order_resolution.tool_policy import load_policy_path
from app.order_resolution.tool_stage import (
    BoundMCPTransport,
    ToolStage,
    ToolStageOutcome,
    TrustedRunContext,
)

from .model import create_chat_client
from .credentials import application_credential

if TYPE_CHECKING:
    from app.order_resolution.workflow import OrderResolutionDecision

    from .application import CallerContext


def _toolbox_endpoint() -> str | None:
    if "TOOLBOX_ENDPOINT" not in os.environ:
        return None
    endpoint = os.environ["TOOLBOX_ENDPOINT"].strip()
    project = urlsplit(os.environ.get("FOUNDRY_PROJECT_ENDPOINT", "").strip())
    parsed = urlsplit(endpoint)
    query = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True)
    prefix = project.path.rstrip("/") + "/toolboxes/"
    path = parsed.path.removeprefix(prefix)
    if (
        not endpoint
        or project.scheme != "https"
        or not project.hostname
        or project.username is not None
        or project.password is not None
        or project.query
        or project.fragment
        or parsed.scheme != "https"
        or parsed.netloc != project.netloc
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
        or not parsed.path.startswith(prefix)
        or re.fullmatch(r"[A-Za-z0-9._-]+/(?:versions/[A-Za-z0-9._-]+/)?mcp", path) is None
        or any(segment in (".", "..") for segment in parsed.path.split("/"))
        or len(query) != 1
        or query[0][0] != "api-version"
        or not query[0][1]
    ):
        raise ValueError("TOOLBOX_ENDPOINT must be a toolbox in FOUNDRY_PROJECT_ENDPOINT.")
    return endpoint


def _require_toolbox_context(caller: CallerContext) -> None:
    context = get_request_context()
    if (context.user_id, context.session_id, context.call_id) != (
        caller.user_id,
        caller.session_id,
        caller.call_id,
    ):
        raise PermissionError("The native Toolbox requires the current Foundry request context.")


def _toolbox_tool_name(tool: str) -> str:
    label = os.environ.get("TOOLBOX_BUSINESS_SERVER_LABEL", "")
    if label and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", label) is None:
        raise ValueError("TOOLBOX_BUSINESS_SERVER_LABEL is invalid.")
    return f"{label}___{tool}" if label else tool


async def verify_delegated_review(caller: CallerContext, decision: OrderResolutionDecision) -> None:
    """Check only the exact decision in the current Toolbox call; this does not claim it."""
    from .application import FOUNDRY_RESPONSES_CHANNEL

    _require_toolbox_context(caller)
    endpoint = _toolbox_endpoint()
    if endpoint is None or decision.channel != FOUNDRY_RESPONSES_CHANNEL:
        raise PermissionError("The native Toolbox is required for delegated review.")
    name = _toolbox_tool_name("verify_resume_review")
    request = decision.model_dump(
        mode="json", include={"case_id", "handle", "proposal_version", "decision"}
    )

    def parse_result(result: CallToolResult) -> str:
        if result.is_error:
            return "Delegated review was not verified."
        content = result.structured_content
        if (
            not isinstance(content, dict)
            or set(content) != {"authorized"}
            or (content["authorized"] is not True)
        ):
            raise ValueError("The native Toolbox did not verify delegated review.")
        return '{"authorized":true}'

    async with asyncio.timeout(30):
        async with FoundryToolbox(
            application_credential(),
            url=endpoint,
            allowed_tools=[name],
            load_prompts=False,
            parse_tool_results=parse_result,
            timeout=10,
            request_timeout=10,
        ) as toolbox:
            _require_toolbox_context(caller)
            if await toolbox.call_tool(name, request=request) != '{"authorized":true}':
                raise PermissionError("The native Toolbox did not verify delegated review.")
            _require_toolbox_context(caller)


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
    def __init__(self, store, caller, conversation_id, *, use_bound_order_read: bool = False):
        self.store = store
        self.caller = caller
        self.conversation_id = conversation_id
        self.toolbox_endpoint = _toolbox_endpoint()
        self._use_bound_order_read = use_bound_order_read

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
        bound_order_read = self._use_bound_order_read and requested == "get_order_summary"
        if self.toolbox_endpoint is not None and not bound_order_read:
            return await self._run_toolbox(case_id, conversation_id, requested)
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

    async def _run_toolbox(self, case_id, conversation_id, requested):
        from .application import _require_application_principal, _validate_case_identity

        _require_toolbox_context(self.caller)
        case_uuid = UUID(case_id)
        principal = _require_application_principal(
            await asyncio.to_thread(
                self.store.resolve_start_principal,
                case_id=case_uuid,
                caller=self.caller,
                conversation_id=conversation_id,
            )
        )
        bound = self.store.for_binding(self.caller, conversation_id, "owner")
        case = await asyncio.to_thread(bound.get, case_uuid)
        _validate_case_identity(case, case_uuid)
        if case.tenant_id != principal.tenant_id:
            raise PermissionError("The native Toolbox case belongs to another tenant.")
        order = case.payload.get("order") if isinstance(case.payload, dict) else None
        request = ReadRequest(
            case_id=case_uuid,
            order_id=order.get("id") if isinstance(order, dict) else None,
            run_id=uuid4().hex,
        )
        remote_name = _toolbox_tool_name(requested)
        response_type = OrderSummary if requested == "get_order_summary" else PaymentSummary

        def parse_result(result: CallToolResult) -> str:
            if result.is_error:
                # Let the native SDK raise its tool error; never retry through the legacy path.
                return "\n".join(item.text for item in result.content if item.type == "text")[:8192]
            content = result.structured_content
            if not isinstance(content, dict):
                raise ValueError("The native Toolbox read requires structured content.")
            serialized = json.dumps(content, allow_nan=False, separators=(",", ":"))
            if len(serialized.encode("utf-8")) > 8192:
                raise ValueError("The native Toolbox read exceeds the response limit.")
            try:
                payload = response_type.model_validate(content)
            except ValueError:
                raise ValueError(
                    "The native Toolbox response does not match the read contract."
                ) from None
            if payload.order_id != request.order_id:
                raise ValueError("The native Toolbox returned a different order.")
            return payload.model_dump_json()

        async with asyncio.timeout(30):
            async with FoundryToolbox(
                application_credential(),
                url=self.toolbox_endpoint,
                allowed_tools=[remote_name],
                load_prompts=False,
                parse_tool_results=parse_result,
                timeout=10,
                request_timeout=10,
            ) as toolbox:
                _require_toolbox_context(self.caller)
                result = await toolbox.call_tool(
                    remote_name, request=request.model_dump(mode="json")
                )
                payload = response_type.model_validate_json(result)
                if payload.order_id != request.order_id:
                    raise ValueError("The native Toolbox returned a different order.")
        trace.get_current_span().set_attribute("blueprint.tool_stage.receipt_reused", False)
        return ToolStageOutcome("success")
