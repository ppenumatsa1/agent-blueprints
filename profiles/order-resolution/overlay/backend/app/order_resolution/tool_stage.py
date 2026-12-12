"""Opt-in bounded native-agent read stage with host-supplied authority and transport."""

import asyncio
import json
import re
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Literal
from uuid import UUID, uuid4

from agent_framework import (
    Agent,
    AgentResponse,
    ChatMiddleware,
    ChatMiddlewareLayer,
    ChatResponse,
    FunctionInvocationContext,
    FunctionInvocationLayer,
    FunctionTool,
    MiddlewareFailure,
)
from mcp import Client
from mcp.types import CallToolResult

from app.order_resolution.tool_contracts import (
    OrderSummary,
    PaymentSummary,
    VerifiedReadBinding,
)
from app.order_resolution.tool_middleware import (
    TOOL_NAMES,
    EventPersistenceError,
    EventSink,
    ToolPermissionMiddleware,
    TrustedPrincipal,
)
from app.order_resolution.tool_policy import ToolPolicy

_CORRELATION = re.compile(r"[A-Za-z0-9_.:-]{1,128}\Z")
_SUMMARY_REQUESTS = {
    "order_summary": (
        "Gather the order summary for the authorized case.",
        "get_order_summary",
    ),
    "payment_summary": (
        "Gather the payment summary for the authorized case.",
        "get_payment_summary",
    ),
}


@dataclass(frozen=True, slots=True)
class VerifiedToolResult:
    """Only an authenticated transport adapter may assert a verified server result."""

    payload: Mapping[str, Any]
    correlation_id: str


@dataclass(frozen=True, slots=True)
class ToolStageOutcome:
    status: Literal["success", "denied", "failed", "timeout", "no_call"]


PrincipalResolver = Callable[[str, str], Awaitable[TrustedPrincipal]]
Transport = Callable[[str, TrustedPrincipal, ToolPolicy, str], Awaitable[VerifiedToolResult]]


@dataclass(frozen=True, slots=True)
class TrustedRunContext:
    """Host-verified current run; constructing this object does not establish trust."""

    tenant_id: str
    subject_id: str
    case_id: str
    conversation_id: str
    channel: str
    run_id: str
    issued_at: datetime
    expires_at: datetime


class BoundMCPTransport:
    """Translate a zero-argument model call using independently verified host authority.

    The host must supply a separately verified current run context for each turn.
    The resolver must authenticate the principal and verify an active start binding
    for that exact context, including its case-to-order mapping.
    The factory must create a fresh, authenticated MCP client bound to that same
    principal and binding; the server must independently enforce them. Neither a
    binding object nor this adapter proves those host obligations. No default
    resolver or client is supplied.
    """

    def __init__(
        self,
        *,
        binding_resolver: Callable[
            [TrustedPrincipal, TrustedRunContext], Awaitable[VerifiedReadBinding | None]
        ],
        client_factory: Callable[[TrustedPrincipal, VerifiedReadBinding, ToolPolicy], Client],
        require_receipt: bool = False,
    ) -> None:
        if not callable(binding_resolver) or not callable(client_factory):
            raise ValueError(
                "Verified binding and authenticated MCP client factories are required."
            )
        self._binding_resolver = binding_resolver
        self._client_factory = client_factory
        self._require_receipt = require_receipt

    @staticmethod
    def _valid_context(principal: TrustedPrincipal, context: object) -> bool:
        if not isinstance(context, TrustedRunContext):
            return False
        now = datetime.now(timezone.utc)
        return (
            principal.valid_for(principal.case_id, principal.conversation_id)
            and context.tenant_id == principal.tenant_id
            and context.subject_id == principal.subject_id
            and context.case_id == principal.case_id
            and context.conversation_id == principal.conversation_id
            and isinstance(context.channel, str)
            and 1 <= len(context.channel) <= 128
            and isinstance(context.run_id, str)
            and 1 <= len(context.run_id) <= 256
            and isinstance(context.issued_at, datetime)
            and context.issued_at.tzinfo is not None
            and context.issued_at.utcoffset() is not None
            and isinstance(context.expires_at, datetime)
            and context.expires_at.tzinfo is not None
            and context.expires_at.utcoffset() is not None
            and context.issued_at <= now < context.expires_at
            and context.expires_at - context.issued_at <= timedelta(minutes=5)
        )

    @classmethod
    def _valid_binding(cls, principal: TrustedPrincipal, context: object, binding: object) -> bool:
        if not cls._valid_context(principal, context) or not isinstance(
            binding, VerifiedReadBinding
        ):
            return False
        now = datetime.now(timezone.utc)
        return (
            binding.tenant_id == principal.tenant_id
            and binding.subject == principal.subject_id
            and isinstance(binding.case_id, UUID)
            and str(binding.case_id) == principal.case_id
            and binding.conversation_id == principal.conversation_id
            and isinstance(binding.order_id, str)
            and re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", binding.order_id) is not None
            and binding.channel == context.channel
            and binding.run_id == context.run_id
            and binding.purpose == "order-tool-read"
            and isinstance(binding.issued_at, datetime)
            and binding.issued_at.tzinfo is not None
            and binding.issued_at.utcoffset() is not None
            and isinstance(binding.expires_at, datetime)
            and binding.expires_at.tzinfo is not None
            and binding.expires_at.utcoffset() is not None
            and binding.issued_at <= now < binding.expires_at
            and binding.expires_at - binding.issued_at <= timedelta(minutes=5)
        )

    async def __call__(
        self,
        name: str,
        principal: TrustedPrincipal,
        policy: ToolPolicy,
        call_id: str,
        *,
        run_context: TrustedRunContext,
    ) -> VerifiedToolResult:
        if (
            name not in TOOL_NAMES
            or not self._valid_context(principal, run_context)
            or not policy.authorize(name, principal.roles)
        ):
            raise ValueError("Read not authorized.")
        binding = await self._binding_resolver(principal, run_context)
        if not self._valid_binding(principal, run_context, binding):
            raise ValueError("Read not authorized.")
        client = self._client_factory(principal, binding, policy)
        if not isinstance(client, Client):
            raise ValueError("Invalid MCP client.")
        async with client:
            if not self._valid_binding(principal, run_context, binding):
                raise ValueError("Read not authorized.")
            result = await client.session.call_tool(
                name,
                arguments={
                    "request": {
                        "case_id": str(binding.case_id),
                        "order_id": binding.order_id,
                        "run_id": run_context.run_id,
                    }
                },
            )
        if (
            not isinstance(result, CallToolResult)
            or result.is_error
            or not isinstance(result.structured_content, dict)
        ):
            raise ValueError("Invalid MCP response.")
        serialized = json.dumps(result.structured_content, allow_nan=False, separators=(",", ":"))
        if len(serialized.encode("utf-8")) > 8192:
            raise ValueError("Invalid MCP response.")
        content = result.structured_content
        correlation = uuid4().hex
        if self._require_receipt:
            if (
                set(content) != {"payload", "execution_id", "run_id", "tool_name"}
                or content["run_id"] != run_context.run_id
                or content["tool_name"] != name
            ):
                raise ValueError("Invalid MCP receipt.")
            correlation = str(UUID(content["execution_id"]))
            content = content["payload"]
        result_type = OrderSummary if name == "get_order_summary" else PaymentSummary
        payload = result_type.model_validate(content)
        if payload.order_id != binding.order_id:
            raise ValueError("Invalid MCP response.")
        return VerifiedToolResult(payload.model_dump(), correlation)


def _validate_model_response(response: ChatResponse | AgentResponse, *, final: bool) -> None:
    response_type = AgentResponse if final else ChatResponse
    if not isinstance(response, response_type):
        raise MiddlewareFailure("Invalid model response.")
    allowed_reasons = (None, "stop") if final else (None, "stop", "tool_calls")
    if response.finish_reason not in allowed_reasons or response.continuation_token is not None:
        raise MiddlewareFailure("Model response did not complete.")

    calls: set[str] = set()
    results: set[str] = set()
    for message in response.messages:
        for content in message.contents:
            if content.type == "error" or content.exception is not None:
                raise MiddlewareFailure("Model response failed.")
            if final and content.type in ("function_call", "function_result"):
                if not isinstance(content.call_id, str) or not content.call_id:
                    raise MiddlewareFailure("Invalid model response.")
                (calls if content.type == "function_call" else results).add(content.call_id)
    if final and not calls.issubset(results):
        raise MiddlewareFailure("Model response did not complete.")


class _ModelCallLimit(ChatMiddleware):
    def __init__(self) -> None:
        self.calls = 0

    async def process(self, context, call_next) -> None:
        if self.calls >= 3 or context.stream:
            raise MiddlewareFailure("Model call limit exceeded.")
        self.calls += 1
        await call_next()
        _validate_model_response(context.result, final=False)
        for message in context.result.messages:
            for content in message.contents:
                if content.type != "function_call":
                    continue
                if context.options and context.options.get("tool_choice") == "none":
                    raise MiddlewareFailure("Invalid tool request.")
                arguments = content.arguments
                if isinstance(arguments, str):
                    if len(arguments) > 1024:
                        raise MiddlewareFailure("Invalid tool request.")
                    try:
                        arguments = json.loads(arguments)
                    except (TypeError, ValueError) as exc:
                        raise MiddlewareFailure("Invalid tool request.") from exc
                if (
                    content.hosted
                    or content.informational_only
                    or content.name not in TOOL_NAMES
                    or (arguments is not None and arguments != {})
                ):
                    raise MiddlewareFailure("Invalid tool request.")


class _SummaryReadTool(FunctionTool):
    async def invoke(self, *, tool_call_id: str | None = None, **kwargs: Any) -> Any:
        # MAF uses this parameter only for telemetry. Middleware still receives
        # the original provider call ID through the invocation context.
        return await super().invoke(**kwargs)


class ToolStage:
    """Dependencies must be supplied by the host; no credentials or fixture identity are created here.

    The resolver must authenticate and authorize the case/run binding and refresh it
    as required. The transport must authenticate to MCP, independently enforce the
    human/resource/policy binding, validate the tool-specific server response, and
    derive the order identifier from the authoritative case binding, never from
    model input or the model-provided call ID. The call ID is only correlation data.
    Only then may the transport construct VerifiedToolResult. The event sink factory
    creates a fresh per-turn sink that must durably persist observations or raise.
    For a graph invocation, an optional run-context resolver must independently
    verify the actual current host run; case and conversation IDs alone are not
    proof of a human or run. None of those claims are verified by this module.
    """

    def __init__(
        self,
        *,
        policy: ToolPolicy,
        principal_resolver: PrincipalResolver,
        transport: Transport,
        model_factory: Callable[[], FunctionInvocationLayer],
        event_sink_factory: Callable[[str], EventSink],
        run_context_resolver: Callable[[str, str], Awaitable[TrustedRunContext | None]]
        | None = None,
        timeout_seconds: float = 30,
        transport_timeout_seconds: float = 10,
    ) -> None:
        if not (0 < transport_timeout_seconds <= timeout_seconds <= 120):
            raise ValueError("Invalid tool-stage deadlines.")
        if not all(
            callable(value)
            for value in (
                principal_resolver,
                transport,
                model_factory,
                event_sink_factory,
            )
        ):
            raise ValueError("Authenticated host bindings are required.")
        if run_context_resolver is not None and not callable(run_context_resolver):
            raise ValueError("The run-context resolver must be callable.")
        self.policy = policy
        self.principal_resolver = principal_resolver
        self.transport = transport
        self.model_factory = model_factory
        self.event_sink_factory = event_sink_factory
        self.run_context_resolver = run_context_resolver
        self.timeout_seconds = timeout_seconds
        self.transport_timeout_seconds = transport_timeout_seconds

    async def run(
        self,
        case_id: str,
        conversation_id: str,
        *,
        summary_intent: str | None = None,
        run_context: TrustedRunContext | None = None,
    ) -> ToolStageOutcome:
        """Run one turn; a bound MCP transport requires host-verified per-turn context.

        The context must identify the actual current run, independently of model
        or unverified caller data. The class and equality checks do not prove it.
        """
        raw_sink = self.event_sink_factory(case_id)
        if not callable(raw_sink):
            raise EventPersistenceError("A per-turn event sink is required.")

        async def sink(event):
            try:
                await raw_sink(event)
            except EventPersistenceError:
                raise
            except asyncio.CancelledError:
                raise EventPersistenceError("Tool observation acknowledgment is unknown.") from None
            except Exception:
                raise EventPersistenceError("Tool observation persistence failed.") from None

        if summary_intent is None:
            outcome = ToolStageOutcome("no_call")
        elif not isinstance(summary_intent, str) or summary_intent not in _SUMMARY_REQUESTS:
            outcome = ToolStageOutcome("failed")
        else:
            outcome = await self._run(case_id, conversation_id, sink, summary_intent, run_context)
        await sink({"kind": "stage_outcome", "status": outcome.status})
        return outcome

    async def _run(
        self,
        case_id: str,
        conversation_id: str,
        sink: EventSink,
        summary_intent: str,
        run_context: TrustedRunContext | None,
    ) -> ToolStageOutcome:
        middleware: ToolPermissionMiddleware | None = None
        try:
            async with asyncio.timeout(self.timeout_seconds):
                principal = await self.principal_resolver(case_id, conversation_id)
                if not isinstance(principal, TrustedPrincipal) or not principal.valid_for(
                    case_id, conversation_id
                ):
                    return ToolStageOutcome("denied")
                if isinstance(self.transport, BoundMCPTransport):
                    if run_context is None and self.run_context_resolver is not None:
                        run_context = await self.run_context_resolver(case_id, conversation_id)
                    if not self.transport._valid_context(principal, run_context):
                        return ToolStageOutcome("denied")
                client = self.model_factory()
                if (
                    not isinstance(client, FunctionInvocationLayer)
                    or not isinstance(client, ChatMiddlewareLayer)
                    or client.function_middleware
                ):
                    return ToolStageOutcome("failed")
                client.function_invocation_configuration.update(
                    {
                        "enabled": True,
                        "max_iterations": 2,
                        "max_function_calls": 2,
                        "allow_concurrent_invocation": False,
                        "terminate_on_unknown_calls": True,
                        "include_detailed_errors": False,
                        "additional_tools": [],
                    }
                )
                middleware = ToolPermissionMiddleware(principal, self.policy, sink)
                prompt, requested_tool = _SUMMARY_REQUESTS[summary_intent]
                requested_summary_read = False

                async def dispatch(name: str, context: FunctionInvocationContext) -> str:
                    nonlocal requested_summary_read
                    call_id = context.metadata["call_id"]
                    async with asyncio.timeout(self.transport_timeout_seconds):
                        if isinstance(self.transport, BoundMCPTransport):
                            result = await self.transport(
                                name,
                                principal,
                                self.policy,
                                call_id,
                                run_context=run_context,
                            )
                        else:
                            result = await self.transport(name, principal, self.policy, call_id)
                    if (
                        not isinstance(result, VerifiedToolResult)
                        or not isinstance(result.payload, Mapping)
                        or not isinstance(result.correlation_id, str)
                        or not _CORRELATION.fullmatch(result.correlation_id)
                    ):
                        raise ValueError("Invalid verified server response.")
                    serialized = json.dumps(result.payload, allow_nan=False, separators=(",", ":"))
                    if len(serialized.encode("utf-8")) > 8192:
                        raise ValueError("Server response exceeds the limit.")
                    if name == requested_tool:
                        requested_summary_read = True
                    return serialized

                async def get_order_summary(context: FunctionInvocationContext) -> str:
                    """Read the authorized case's order summary."""
                    return await dispatch("get_order_summary", context)

                async def get_payment_summary(
                    context: FunctionInvocationContext,
                ) -> str:
                    """Read the authorized case's payment summary."""
                    return await dispatch("get_payment_summary", context)

                agent = Agent(
                    client=client,
                    name="order-resolution-tools",
                    instructions="Use the available read tools only when needed for the authorized case.",
                    tools=[
                        _SummaryReadTool(name=read.__name__, description=read.__doc__, func=read)
                        for read in (get_order_summary, get_payment_summary)
                    ],
                    middleware=[middleware, _ModelCallLimit()],
                )
                response = await agent.run(prompt, stream=False)
                _validate_model_response(response, final=True)
                status = middleware.outcome or "no_call"
                if status == "success" and not requested_summary_read:
                    status = "failed"
                return ToolStageOutcome(status)
        except EventPersistenceError:
            raise
        except TimeoutError:
            return ToolStageOutcome("timeout")
        except Exception:
            return ToolStageOutcome(
                middleware.outcome
                if middleware and middleware.outcome in ("denied", "timeout")
                else "failed"
            )
