"""Privacy-bounded Responses spans and W3C traceparent propagation."""

import logging
from builtins import ExceptionGroup
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

import httpx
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
_TOOLBOX_LEAF_CLASSES = frozenset({
    "HTTPStatusError", "ConnectError", "ReadError", "WriteError", "CloseError",
    "ConnectTimeout", "ReadTimeout", "WriteTimeout", "PoolTimeout",
    "RemoteProtocolError", "LocalProtocolError", "ProxyError", "UnsupportedProtocol",
    "TimeoutException", "TimeoutError", "ClientAuthenticationError",
    "CredentialUnavailableError", "AzureError", "McpError", "BrokenResourceError",
    "EndOfStream", "JSONDecodeError", "ValidationError", "PermissionError",
    "OSError", "RuntimeError",
})


def record_toolbox_failure(error: Exception) -> None:
    """Inspect bounded group leaves without serializing exception text or response data."""
    pending = [error]
    details: set[tuple[str, int | None]] = set()
    examined = 0
    truncated = False
    while pending and examined < 32 and len(details) < 8:
        item = pending.pop()
        examined += 1
        if isinstance(item, ExceptionGroup):
            remaining = 32 - examined - len(pending)
            children = item.exceptions[:remaining]
            truncated = truncated or len(children) != len(item.exceptions)
            pending.extend(children)
            continue
        leaf = next(
            (cls.__name__ for cls in type(item).__mro__
             if cls.__name__ in _TOOLBOX_LEAF_CLASSES),
            "other",
        )
        status = item.response.status_code if isinstance(item, httpx.HTTPStatusError) else None
        if type(status) is not int or not 100 <= status <= 599:
            status = None
        details.add((leaf, status))
    truncated = truncated or bool(pending)
    span = trace.get_current_span()
    span_context = span.get_span_context()
    trace_id = f"{span_context.trace_id:032x}" if span_context.is_valid else "none"
    for leaf, status in sorted(details or {("other", None)}, key=lambda pair: (pair[0], pair[1] or 0)):
        attributes: dict[str, Any] = {"error.type": leaf, "truncated": truncated}
        if status is not None:
            attributes["http.response.status_code"] = status
        span.add_event("review.toolbox_failure", attributes)
        logger.warning(
            "review_toolbox_failure leaf=%s http_status=%s truncated=%s trace_id=%s",
            leaf, status if status is not None else "none", truncated, trace_id,
        )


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
