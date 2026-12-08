"""HTTPX-only exception recording for a configured OpenTelemetry provider.

Pass ``HttpxPrivacyTracerProvider()`` as HTTPX's ``tracer_provider`` option
when the instrumentation is initialized. The global provider must already
exist when HTTPX requests its tracer. Use a fresh instance exclusively for
that installation, serialize startup, and call ``assert_installed`` before
handling requests. The check cannot detect later replacement of instrumentation.
The HTTPX 0.66b2 instrumentation uses ``start_as_current_span``; a future
change to that lifecycle needs revalidation.
Unhandled exceptions can still leak through parent spans. This does not
sanitize HTTPX URL attributes, other instrumentations, or metrics: in
particular, ``http/dup`` duration metrics can contain hostnames.
"""

from __future__ import annotations

from contextlib import contextmanager
from importlib.metadata import version
from typing import Any, Iterator

import httpx
from opentelemetry import trace
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.trace import Span, Status, StatusCode, Tracer, TracerProvider

from .azure_core_tracing import (
    _FoundryDependencyScope,
    _foundry_dependency_operation,
    _make_foundry_dependency_scope,
    _normalize_host,
)

_HTTPX_SCOPE = "opentelemetry.instrumentation.httpx"
_METHODS = frozenset({"CONNECT", "DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT", "TRACE"})
_HTTPX_ERROR_NAMES = (
    "CloseError",
    "ConnectError",
    "ConnectTimeout",
    "CookieConflict",
    "DecodingError",
    "HTTPError",
    "HTTPStatusError",
    "InvalidURL",
    "LocalProtocolError",
    "NetworkError",
    "PoolTimeout",
    "ProtocolError",
    "ProxyError",
    "ReadError",
    "ReadTimeout",
    "RemoteProtocolError",
    "RequestError",
    "RequestNotRead",
    "ResponseNotRead",
    "StreamClosed",
    "StreamConsumed",
    "StreamError",
    "TimeoutException",
    "TooManyRedirects",
    "TransportError",
    "UnsupportedProtocol",
    "WriteError",
    "WriteTimeout",
)
_SAFE_TYPES = {
    **{getattr(httpx, name): (name, f"httpx.{name}") for name in _HTTPX_ERROR_NAMES},
    OSError: ("OSError", "builtins.OSError"),
    TimeoutError: ("TimeoutError", "builtins.TimeoutError"),
    ValueError: ("ValueError", "builtins.ValueError"),
    TypeError: ("TypeError", "builtins.TypeError"),
}


def _exception_type(error: Exception) -> tuple[str, str]:
    for cls in type(error).__mro__:
        if cls in _SAFE_TYPES:
            return _SAFE_TYPES[cls]
    return "Error", "Error"


class _HttpxPrivacyTracer(Tracer):
    def __init__(
        self, delegate: Tracer, dependency_scope: _FoundryDependencyScope | None = None
    ) -> None:
        self._delegate = delegate
        self._dependency_scope = dependency_scope

    def start_span(self, *args: Any, **kwargs: Any) -> Span:
        return self._delegate.start_span(*args, **kwargs)

    @contextmanager
    def start_as_current_span(
        self,
        name: str,
        context: Any = None,
        kind: trace.SpanKind = trace.SpanKind.INTERNAL,
        attributes: Any = None,
        links: Any = None,
        start_time: int | None = None,
        record_exception: bool = True,
        set_status_on_exception: bool = True,
        end_on_exit: bool = True,
    ) -> Iterator[Span]:
        safe_attributes = dict(attributes or {})
        safe_attributes["blueprint.dependency.producer"] = "httpx"
        operation = _foundry_dependency_operation(
            safe_attributes.get("url.full", safe_attributes.get("http.url")),
            self._dependency_scope,
        )
        if operation is not None:
            method = safe_attributes.get(
                "http.request.method", safe_attributes.get("http.method")
            )
            method = method if type(method) is str and method in _METHODS else "_OTHER"
            name = f"{method} {operation}"
            safe_attributes["blueprint.dependency.operation"] = operation
            safe_attributes["blueprint.dependency.service"] = "foundry"
        with self._delegate.start_as_current_span(
            name,
            context=context,
            kind=kind,
            attributes=safe_attributes,
            links=links,
            start_time=start_time,
            record_exception=False,
            set_status_on_exception=False,
            end_on_exit=end_on_exit,
        ) as span:
            try:
                yield span
            except Exception as error:
                if span.is_recording():
                    error_type, qualified_type = _exception_type(error)
                    span.set_attribute("error.type", error_type)
                    if record_exception:
                        span.add_event("exception", {"exception.type": qualified_type})
                    if set_status_on_exception:
                        span.set_status(Status(StatusCode.ERROR))
                raise


class HttpxPrivacyTracerProvider(TracerProvider):
    """Keep HTTPX spans and safe failures, optionally naming trusted Foundry routes.

    Pass the same explicit host allowlist and project endpoint as Azure Core to
    enable route classification. Neither recognized successes nor 404s are
    dropped; hooks must still sanitize URL attributes before export.
    """

    def __init__(
        self,
        delegate: TracerProvider | None = None,
        *,
        allowed_hosts: tuple[str, ...] = (),
        foundry_project_endpoint: str | None = None,
    ) -> None:
        if isinstance(allowed_hosts, str):
            raise ValueError("allowed_hosts must contain exact hostnames.")
        hosts = [_normalize_host(host) for host in allowed_hosts]
        if any(host is None for host in hosts):
            raise ValueError("allowed_hosts must contain exact valid hostnames.")
        self._dependency_scope = _make_foundry_dependency_scope(
            foundry_project_endpoint, frozenset(host for host in hosts if host is not None)
        )
        self._delegate = delegate
        self._tracer_created = False

    def assert_installed(self) -> None:
        """Check this instance created a tracer and HTTPX reports instrumentation."""
        if version("opentelemetry-instrumentation-httpx") != "0.66b2":
            raise ValueError("HTTPX privacy requires a reviewed instrumentation version.")
        if (
            not self._tracer_created
            or not HTTPXClientInstrumentor().is_instrumented_by_opentelemetry
        ):
            raise ValueError("HTTPX privacy instrumentation is not installed.")

    def get_tracer(
        self,
        instrumenting_module_name: str,
        instrumenting_library_version: str | None = None,
        schema_url: str | None = None,
        attributes: Any = None,
    ) -> Tracer:
        if instrumenting_module_name != _HTTPX_SCOPE:
            raise ValueError("This provider is restricted to HTTPX instrumentation.")
        provider = self._delegate or trace.get_tracer_provider()
        if provider is self or isinstance(provider, (trace.ProxyTracerProvider, type(self))):
            raise RuntimeError("HTTPX privacy requires an initialized tracer provider.")
        tracer = _HttpxPrivacyTracer(
            provider.get_tracer(
                instrumenting_module_name,
                instrumenting_library_version,
                schema_url,
                attributes,
            ),
            self._dependency_scope,
        )
        self._tracer_created = True
        return tracer
