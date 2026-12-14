"""Per-run MAF function interception; roles never come from tool arguments."""

import re
import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from agent_framework import FunctionInvocationContext, FunctionMiddleware
from agent_framework import MiddlewareFailure, MiddlewareTermination

from app.order_resolution.tool_policy import ToolPolicy

TOOL_NAMES = frozenset({"get_order_summary", "get_payment_summary"})
_SAFE_ID = re.compile(r"[A-Za-z0-9_.:-]{1,128}\Z")


@dataclass(frozen=True, slots=True)
class TrustedPrincipal:
    """Authority resolved and verified by the authenticated host, not by the model."""

    tenant_id: str
    subject_id: str
    case_id: str
    conversation_id: str
    roles: tuple[str, ...]
    expires_at: datetime

    def valid_for(self, case_id: str, conversation_id: str) -> bool:
        return (
            all(
                isinstance(value, str) and bool(value.strip()) and len(value) <= 256
                for value in (
                    self.tenant_id,
                    self.subject_id,
                    self.case_id,
                    self.conversation_id,
                )
            )
            and self.case_id == case_id
            and self.conversation_id == conversation_id
            and isinstance(self.roles, tuple)
            and all(isinstance(role, str) and 0 < len(role) <= 128 for role in self.roles)
            and isinstance(self.expires_at, datetime)
            and self.expires_at.tzinfo is not None
            and self.expires_at.utcoffset() is not None
            and self.expires_at > datetime.now(timezone.utc)
        )


EventSink = Callable[[dict[str, Any]], Awaitable[None]]


class EventPersistenceError(MiddlewareFailure):
    """The observation could not be durably recorded."""


class DurableToolEventSink:
    """Per-turn adapter. The writer commits each typed observation before returning."""

    def __init__(
        self,
        case_id: UUID,
        writer: Callable[..., Awaitable[None]],
        *,
        write_timeout_seconds: float = 5,
    ) -> None:
        if (
            not isinstance(case_id, UUID)
            or not callable(writer)
            or not 0 < write_timeout_seconds <= 30
        ):
            raise ValueError("A case and durable observation writer are required.")
        self._case_id = case_id
        self._writer = writer
        self._write_timeout_seconds = write_timeout_seconds
        self._turn_id = uuid4()
        self._calls: dict[str, tuple[UUID, str]] = {}
        self._observations: dict[tuple[str, str], tuple[UUID, Any]] = {}
        self._persisted: set[tuple[str, str]] = set()
        self._active: str | None = None
        self._terminal_error: str | None = None

    async def _record(
        self,
        key: tuple[str, str],
        *,
        tool: str | None,
        state: str,
        correlation_id: UUID,
        reason: str | None = None,
        policy_digest: str | None = None,
    ) -> None:
        from app.api.studio_schemas import ToolObservedEventData

        try:
            observation = ToolObservedEventData(
                tool=tool,
                state=state,
                correlation_id=correlation_id,
                reason=reason,
                policy_digest=policy_digest,
            )
            previous = self._observations.get(key)
            if previous is None:
                previous = (uuid4(), observation)
                self._observations[key] = previous
            elif previous[1] != observation:
                raise ValueError("Conflicting observation retry.")
            if key in self._persisted:
                return
            for attempt in range(2):
                try:
                    async with asyncio.timeout(self._write_timeout_seconds):
                        await self._writer(self._case_id, *previous)
                    self._persisted.add(key)
                    return
                except asyncio.CancelledError:
                    raise EventPersistenceError(
                        "Tool observation acknowledgment is unknown."
                    ) from None
                except Exception:
                    if attempt:
                        raise
        except Exception:
            raise EventPersistenceError("Tool observation persistence failed.") from None

    async def __call__(self, event: dict[str, Any]) -> None:
        kind = event.get("kind")
        if kind == "stage_outcome":
            status = event.get("status")
            if status == "no_call":
                await self._record(
                    ("turn", "no-call"), tool=None, state="no-call", correlation_id=self._turn_id
                )
            elif status in ("failed", "timeout", "denied"):
                reason = (
                    "timeout"
                    if status == "timeout"
                    else ("not_authorized" if status == "denied" else "execution_error")
                )
                if self._active is not None:
                    internal, tool = self._calls[self._active]
                    await self._record(
                        (self._active, "failed"),
                        tool=tool,
                        state="failed",
                        correlation_id=internal,
                        reason=reason if reason != "not_authorized" else "execution_error",
                    )
                    self._active = None
                    self._terminal_error = status
                if self._terminal_error != status:
                    await self._record(
                        ("turn", status),
                        tool=None,
                        state="denied" if status == "denied" else "failed",
                        correlation_id=self._turn_id,
                        reason=reason,
                    )
            elif status != "success":
                raise EventPersistenceError("Invalid tool-stage outcome.")
            return
        call_id = event.get("call_id")
        tool = event.get("tool")
        if (
            not isinstance(call_id, str)
            or not _SAFE_ID.fullmatch(call_id)
            or tool not in TOOL_NAMES
        ):
            raise EventPersistenceError("Invalid tool observation.")
        if kind == "requested":
            if call_id not in self._calls:
                self._calls[call_id] = (uuid4(), tool)
        if call_id not in self._calls or self._calls[call_id][1] != tool:
            raise EventPersistenceError("Uncorrelated tool observation.")
        correlation_id = self._calls[call_id][0]
        if kind == "requested":
            state, reason, digest = "requested", None, None
        elif kind == "authorization":
            state = event.get("decision")
            digest = event.get("policy_digest")
            if (
                state not in ("allowed", "denied")
                or not isinstance(digest, str)
                or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
            ):
                raise EventPersistenceError("Invalid policy observation.")
            digest = digest.removeprefix("sha256:")
            reason = "not_authorized" if state == "denied" else None
        elif kind == "execution":
            state = event.get("state")
            if state not in ("started", "succeeded", "failed"):
                raise EventPersistenceError("Invalid execution observation.")
            reason = event.get("reason") if state == "failed" else None
            if state == "failed" and reason not in (
                "timeout",
                "execution_error",
                "tool_unavailable",
            ):
                raise EventPersistenceError("Invalid execution failure.")
            digest = None
        else:
            raise EventPersistenceError("Unsupported tool observation.")
        await self._record(
            (call_id, state),
            tool=tool,
            state=state,
            correlation_id=correlation_id,
            reason=reason,
            policy_digest=digest,
        )
        if state == "started":
            self._active = call_id
        elif state in ("succeeded", "failed", "denied"):
            self._active = None
            self._terminal_error = (
                "timeout"
                if reason == "timeout"
                else ("failed" if state == "failed" else "denied" if state == "denied" else None)
            )


def transactional_tool_observation_writer(connect: Callable):
    """Build a writer using the supplied backend connection/transaction factory."""

    async def write(case_id, observation_id, observation):
        def append():
            from app.order_resolution.events import append_tool_observation

            with connect() as connection:
                append_tool_observation(connection, case_id, observation_id, observation)

        await asyncio.to_thread(append)

    return write


class ToolPermissionMiddleware(FunctionMiddleware):
    """One instance per agent turn. Never dispatch after denial or an invalid request."""

    def __init__(self, principal: TrustedPrincipal, policy: ToolPolicy, emit: EventSink) -> None:
        self.principal = principal
        self.policy = policy
        self.emit = emit
        self.calls = 0
        self.call_ids: set[str] = set()
        self.outcome: str | None = None

    async def process(self, context: FunctionInvocationContext, call_next) -> None:
        try:
            await self._process(context, call_next)
        except (MiddlewareFailure, MiddlewareTermination):
            raise
        except Exception as exc:
            self.outcome = "failed"
            raise MiddlewareFailure("Tool interception failed.") from exc

    async def _process(self, context: FunctionInvocationContext, call_next) -> None:
        name = context.function.name
        call_id = context.metadata.get("call_id")
        if (
            name not in TOOL_NAMES
            or not isinstance(call_id, str)
            or not _SAFE_ID.fullmatch(call_id)
            or call_id in self.call_ids
            or self.calls >= 2
            or context.arguments != {}
        ):
            self.outcome = "failed"
            raise MiddlewareFailure("Invalid or excessive tool request.")
        self.calls += 1
        self.call_ids.add(call_id)
        await self.emit({"kind": "requested", "tool": name, "call_id": call_id})
        allowed = self.principal.valid_for(
            self.principal.case_id, self.principal.conversation_id
        ) and self.policy.authorize(name, self.principal.roles)
        await self.emit(
            {
                "kind": "authorization",
                "tool": name,
                "call_id": call_id,
                "decision": "allowed" if allowed else "denied",
                "policy_version": self.policy.version,
                "policy_digest": self.policy.digest,
            }
        )
        if not allowed:
            self.outcome = "denied"
            context.result = '{"status":"denied"}'
            raise MiddlewareTermination("Tool access denied.")
        await self.emit({"kind": "execution", "tool": name, "call_id": call_id, "state": "started"})
        try:
            await call_next()
        except Exception as exc:
            self.outcome = "timeout" if isinstance(exc, TimeoutError) else "failed"
            await self.emit(
                {
                    "kind": "execution",
                    "tool": name,
                    "call_id": call_id,
                    "state": "failed",
                    "reason": "timeout" if isinstance(exc, TimeoutError) else "execution_error",
                }
            )
            raise MiddlewareFailure("Tool execution failed.") from exc
        await self.emit(
            {
                "kind": "execution",
                "tool": name,
                "call_id": call_id,
                "state": "succeeded",
            }
        )
        self.outcome = "success"
