"""Privacy-bounded Responses spans and W3C traceparent propagation."""

from contextvars import ContextVar
from typing import Any

from opentelemetry import context, trace
from opentelemetry.trace import SpanKind, Status, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

_active: ContextVar[tuple[tuple[Any, object], ...]] = ContextVar(
    "order_resolution_invocation_spans", default=()
)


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
