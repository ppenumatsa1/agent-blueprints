"""Privacy-safe OpenTelemetry bridge for the AgentServer Responses root."""

from __future__ import annotations

import logging
import os
import re
import threading
from collections import deque
from collections.abc import Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from opentelemetry import context, trace
from opentelemetry.trace import Span, SpanKind, Status, StatusCode

from .observations import InvocationObservations

_INSTRUMENTATION_SCOPE = "agent-blueprints.order-resolution.hosted"
_ANCHOR_TYPE = "app-owned-invoke-agent"
_ANCHOR_SOURCE = "azure.ai.agentserver.responses.create_span_hook"
_MAX_ATTRIBUTE_LENGTH = 1024
_ALLOWED_TAGS = frozenset(
    {
        "azure.ai.agentserver.responses.conversation_id",
        "azure.ai.agentserver.responses.response_id",
        "azure.ai.agentserver.responses.streaming",
        "gen_ai.agent.id",
        "gen_ai.agent.name",
        "gen_ai.agent.version",
        "gen_ai.conversation.id",
        "gen_ai.operation.name",
        "gen_ai.provider.name",
        "gen_ai.request.model",
        "gen_ai.response.id",
        "gen_ai.system",
        "microsoft.foundry",
        "microsoft.foundry.project.id",
        "request.id",
        "service.name",
    }
)


_HOSTED_CALLBACK_ROUTES: dict[str, tuple[str, str]] = {
    "bindings/start": (
        "/api/internal/hosted/v1/cases/{case_id}/bindings/start",
        "hosted.bindings.start",
    ),
    "bindings/resume": (
        "/api/internal/hosted/v1/cases/{case_id}/bindings/resume",
        "hosted.bindings.resume",
    ),
    "read": (
        "/api/internal/hosted/v1/cases/{case_id}/read",
        "hosted.case.read",
    ),
    "proposal/read": (
        "/api/internal/hosted/v1/cases/{case_id}/proposal/read",
        "hosted.proposal.read",
    ),
    "approvals/prepare": (
        "/api/internal/hosted/v1/cases/{case_id}/approvals/prepare",
        "hosted.approvals.prepare",
    ),
    "decisions/claim": (
        "/api/internal/hosted/v1/cases/{case_id}/decisions/claim",
        "hosted.decisions.claim",
    ),
    "effects/apply": (
        "/api/internal/hosted/v1/cases/{case_id}/effects/apply",
        "hosted.effects.apply",
    ),
    "finish": (
        "/api/internal/hosted/v1/cases/{case_id}/finish",
        "hosted.finish",
    ),
    "observations": (
        "/api/internal/hosted/v1/cases/{case_id}/observations",
        "hosted.observations.append",
    ),
}
_HOSTED_CALLBACK_PATH_RE = re.compile(
    r"^/api/internal/hosted/v1/cases/"
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/"
    r"(?P<operation>bindings/start|bindings/resume|read|proposal/read|"
    r"approvals/prepare|decisions/claim|effects/apply|finish|observations)$"
)


def _match_hosted_callback(request: Any) -> tuple[str, str] | None:
    method = getattr(request, "method", None)
    if isinstance(method, bytes):
        method = method.decode("ascii", errors="ignore")
    if method != "POST":
        return None
    path = getattr(getattr(request, "url", None), "path", None)
    if isinstance(path, bytes):
        path = path.decode("ascii", errors="ignore")
    if not isinstance(path, str):
        return None
    match = _HOSTED_CALLBACK_PATH_RE.fullmatch(path)
    if match is None:
        return None
    return _HOSTED_CALLBACK_ROUTES.get(match.group("operation"))


def sanitize_httpx_url(span: Span, request: Any) -> None:
    if not span.is_recording():
        return
    origin = str(
        request.url.copy_with(path="/", query=None, fragment=None, username=None, password=None)
    )
    attributes: dict[str, Any] = {"http.url": origin, "url.full": origin}
    matched = _match_hosted_callback(request)
    if matched is not None:
        route_template, callback_operation = matched
        attributes["http.route"] = route_template
        attributes["blueprint.callback.operation"] = callback_operation
        span.update_name(f"POST {route_template}")
    span.set_attributes(attributes)


async def sanitize_async_httpx_url(span: Span, request: Any) -> None:
    sanitize_httpx_url(span, request)


@dataclass
class _ActiveAnchor:
    span: Span
    context_token: object | None = None
    observations: InvocationObservations | None = None


class InvokeAgentSpanHook:
    """Bridge the supported Responses create-span lifecycle to OpenTelemetry."""

    def __init__(self, environ: Mapping[str, str] | None = None) -> None:
        self._environ = os.environ if environ is None else environ
        self._active: ContextVar[tuple[_ActiveAnchor, ...]] = ContextVar(
            "order_resolution_invoke_agent_anchors",
            default=(),
        )
        self._pending: deque[InvocationObservations] = deque()
        self._pending_lock = threading.RLock()

    def on_span_start(self, name: str, tags: dict[str, Any]) -> None:
        self.retry_observations(limit=1)
        parent = trace.get_current_span().get_span_context()
        attributes = self._safe_attributes(tags)
        attributes.update(
            {
                "blueprint.trace.anchor.type": _ANCHOR_TYPE,
                "blueprint.trace.anchor.source": _ANCHOR_SOURCE,
                "blueprint.trace.parent.remote": bool(parent.is_remote),
            }
        )
        for environment_name, attribute_name in (
            ("SOURCE_REVISION", "blueprint.source.revision"),
            ("DEPLOYMENT_REVISION", "blueprint.deployment.revision"),
        ):
            value = self._safe_text(self._environ.get(environment_name))
            if value is not None:
                attributes[attribute_name] = value
        tracer = trace.get_tracer(_INSTRUMENTATION_SCOPE)
        span = tracer.start_span(
            "invoke_agent",
            context=context.get_current(),
            kind=SpanKind.INTERNAL,
            attributes=attributes,
        )
        active = _ActiveAnchor(span=span)
        current = self._active.get()
        self._active.set((*current, active))
        try:
            active.context_token = context.attach(trace.set_span_in_context(span))
            active.observations = InvocationObservations(on_delivery_failed=self._enqueue_pending)
        except BaseException:
            self._close_anchor(active, current)
            raise

    def on_span_end(
        self,
        name: str,
        tags: dict[str, Any],
        error: BaseException | None,
    ) -> None:
        current = self._active.get()
        if not current:
            return
        active = current[-1]
        try:
            for key, value in self._safe_attributes(tags).items():
                active.span.set_attribute(key, value)
            agent_version = self._safe_text(tags.get("gen_ai.agent.version"))
            if agent_version is not None:
                active.span.set_attribute("blueprint.agent.version", agent_version)
            if error is not None:
                error_type = type(error).__name__
                active.span.set_attribute(
                    "error.type",
                    error_type
                    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]{0,127}", error_type)
                    else "Error",
                )
                active.span.set_status(Status(StatusCode.ERROR))
            if active.observations is not None:
                if active.observations.owns_hook_completion():
                    delivered = active.observations.finish(error)
                    active.span.set_attribute(
                        "blueprint.workflow.observations",
                        "incomplete"
                        if not delivered or active.observations.incomplete
                        else "complete",
                    )
                    if not delivered:
                        self._enqueue_pending(active.observations)
                else:
                    active.span.set_attribute(
                        "blueprint.workflow.observations",
                        active.observations.hook_status(),
                    )
        except BaseException as failure:
            failure_type = type(failure).__name__
            active.span.set_attribute(
                "error.type",
                failure_type
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]{0,127}", failure_type)
                else "Error",
            )
            active.span.set_attribute("blueprint.workflow.observations", "incomplete")
            active.span.set_status(Status(StatusCode.ERROR))
            raise
        finally:
            self._close_anchor(active, current[:-1])

    def _close_anchor(self, active: _ActiveAnchor, previous: tuple[_ActiveAnchor, ...]) -> None:
        try:
            if active.observations is not None:
                active.observations.close()
        finally:
            try:
                if active.context_token is not None:
                    context.detach(active.context_token)
            finally:
                self._active.set(previous)
                active.span.end()

    def _enqueue_pending(self, observations: InvocationObservations) -> None:
        with self._pending_lock:
            if observations in self._pending:
                return
            if len(self._pending) < 32:
                self._pending.append(observations)
            else:
                logging.getLogger(__name__).warning("workflow_observations_retry_full")

    def retry_observations(self, *, limit: int = 32) -> int:
        """Retry only frozen event appends, never a business operation or create."""
        with self._pending_lock:
            for _ in range(min(limit, len(self._pending))):
                if not self._pending[0].retry_isolated():
                    break
                self._pending.popleft()
            return len(self._pending)

    @classmethod
    def _safe_attributes(cls, tags: Mapping[str, Any]) -> dict[str, Any]:
        attributes: dict[str, Any] = {}
        for key in _ALLOWED_TAGS:
            value = tags.get(key)
            if isinstance(value, (bool, int, float)):
                attributes[key] = value
            else:
                text = cls._safe_text(value)
                if text is not None:
                    attributes[key] = text
        return attributes

    @staticmethod
    def _safe_text(value: Any) -> str | None:
        if not isinstance(value, str):
            return None
        text = value.strip()
        if not text or len(text) > _MAX_ATTRIBUTE_LENGTH:
            return None
        return text
