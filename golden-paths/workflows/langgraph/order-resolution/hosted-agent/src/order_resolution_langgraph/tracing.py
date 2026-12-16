"""Privacy-bounded Responses spans and W3C traceparent propagation."""

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from opentelemetry import context, trace
from opentelemetry.trace import SpanKind, Status, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

_active: ContextVar[tuple[tuple[Any, object], ...]] = ContextVar(
    "order_resolution_invocation_spans", default=()
)
logger = logging.getLogger(__name__)

_ERROR_CATEGORIES = {
    "AmbiguousWrite": "ambiguous_write",
    "ReviewLockBusy": "lock_busy",
    "ClientAuthenticationError": "authentication",
    "CredentialUnavailableError": "authentication",
    "OperationalError": "database",
    "McpError": "mcp",
    "TimeoutException": "timeout",
    "TimeoutError": "timeout",
    "CancelledError": "cancelled",
    "PermissionError": "permission_denied",
    "ValueError": "invalid_input",
    "ExceptionGroup": "exception_group",
    "OSError": "os_error",
    "RuntimeError": "runtime_error",
}


def _review_event(phase: str, state: str, error: BaseException | None = None) -> None:
    category = "none"
    if error is not None:
        category = next(
            (_ERROR_CATEGORIES[cls.__name__] for cls in type(error).__mro__
             if cls.__name__ in _ERROR_CATEGORIES),
            "other",
        )
    span = trace.get_current_span()
    span_context = span.get_span_context()
    trace_id = f"{span_context.trace_id:032x}" if span_context.is_valid else "none"
    span.add_event("review.boundary", {"phase": phase, "state": state, "error": category})
    logger.warning(
        "review_boundary phase=%s state=%s error=%s trace_id=%s",
        phase, state, category, trace_id,
    )


@contextmanager
def review_phase(phase: str):
    """Record fixed boundary labels and exception categories, never exception details."""
    _review_event(phase, "started")
    try:
        yield
    except BaseException as exc:
        _review_event(phase, "failed", exc)
        raise
    else:
        _review_event(phase, "succeeded")


class SafeInvokeHook:
    def on_span_start(self, name: str, tags: dict[str, Any]) -> None:
        span = trace.get_tracer("order_resolution.langgraph").start_span(
            "invoke_agent", kind=SpanKind.INTERNAL
        )
        token = context.attach(trace.set_span_in_context(span))
        _active.set((*_active.get(), (span, token)))

    def on_span_end(self, name: str, tags: dict[str, Any], error: BaseException | None) -> None:
        stack = _active.get()
        if not stack:
            return
        span, token = stack[-1]
        try:
            if error is not None:
                span.set_status(Status(StatusCode.ERROR))
        finally:
            _active.set(stack[:-1])
            context.detach(token)
            span.end()


class TraceParentMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        values = [
            value.decode("ascii", errors="ignore")
            for name, value in scope.get("headers", [])
            if name.lower() == b"traceparent"
        ]
        carrier = {"traceparent": values[0]} if len(values) == 1 else {}
        parent = TraceContextTextMapPropagator().extract(carrier, context=context.Context())
        token = context.attach(parent)
        try:
            await self.app(scope, receive, send)
        finally:
            context.detach(token)
