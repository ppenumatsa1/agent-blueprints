"""HTTPX-only HTTP dependencies and exception recording.

Pass ``HttpxPrivacyTracerProvider()`` as HTTPX's ``tracer_provider`` option
when the instrumentation is initialized. The global provider must already
exist when HTTPX requests its tracer. Use a fresh instance exclusively for
that installation, serialize startup, and call ``assert_installed`` before
handling requests. The check cannot detect later replacement of instrumentation.
The HTTPX 0.66b2 instrumentation uses ``start_as_current_span``; a future
change to that lifecycle needs revalidation.
Unhandled exceptions can still leak through parent spans. HTTPX duration
metrics use a separate path that this tracer does not control.
"""

from __future__ import annotations

from contextlib import contextmanager
from importlib.metadata import version
from typing import Any, Iterator

import httpx
from opentelemetry import metrics, trace
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.trace import Span, Status, StatusCode, Tracer, TracerProvider

from .azure_core_tracing import (
    _HTTP_METHODS,
    _UNKNOWN_ROUTE,
    _FoundryDependencyScope,
    _classify_dependency,
    _make_foundry_dependency_scope,
    _normalize_host,
    _not_found_kind,
)
from .privacy_routes import _match_hosted_callback

_HTTPX_SCOPE = "opentelemetry.instrumentation.httpx"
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
_SAFE_PROTOCOLS = frozenset({"1.0", "1.1", "2", "2.0", "3", "3.0"})
_SAFE_METRIC_LABELS = {
    "http.method": _HTTP_METHODS | {"_OTHER"},
    "http.request.method": _HTTP_METHODS | {"_OTHER"},
    "http.scheme": frozenset({"http", "https"}),
    "http.flavor": _SAFE_PROTOCOLS,
    "network.protocol.version": _SAFE_PROTOCOLS,
    "error.type": frozenset(name for name, _ in _SAFE_TYPES.values())
    | {str(code) for code in range(100, 600)},
}


def _exception_type(error: Exception) -> tuple[str, str]:
    for cls in type(error).__mro__:
        if cls in _SAFE_TYPES:
            return _SAFE_TYPES[cls]
    return "Error", "Error"


class _HttpxPrivacyTracer(Tracer):
    def __init__(
        self,
        delegate: Tracer,
        hosts: frozenset[str],
        dependency_scope: _FoundryDependencyScope | None,
    ) -> None:
        self._delegate = delegate
        self._hosts = hosts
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
        attributes = attributes or {}
        original_url = attributes.get("url.full", attributes.get("http.url"))
        raw_method = attributes.get("http.request.method", attributes.get("http.method", name))
        method = raw_method if type(raw_method) is str and raw_method in _HTTP_METHODS else "_OTHER"
        match = _classify_dependency(original_url, method, self._hosts, self._dependency_scope)
        route, operation, service = match or (_UNKNOWN_ROUTE, "dependency.unknown", None)
        name = f"{method} {operation}"
        safe_attributes: dict[str, Any] = {
            "blueprint.dependency.producer": "httpx",
            "http.request.method": method,
        }
        if "http.method" in attributes:
            safe_attributes["http.method"] = method
        if service is not None:
            safe_attributes["blueprint.dependency.operation"] = operation
            safe_attributes["blueprint.dependency.service"] = service
        elif method == "POST" and type(original_url) is str:
            try:
                callback = _match_hosted_callback(httpx.Request(method, original_url))
            except (ValueError, httpx.InvalidURL):
                callback = None
            if callback is not None:
                route, callback_operation = callback
                name = f"POST {route}"
                safe_attributes["blueprint.callback.operation"] = callback_operation
        # b59 derives both dependency name and data from these fields.
        safe_attributes.update(
            {
                "http.url": route,
                "url.full": route,
            }
        )
        if route != _UNKNOWN_ROUTE:
            safe_attributes.update({"http.route": route, "blueprint.dependency.route": route})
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
            finally:
                final = getattr(span, "attributes", {}) or {}
                status = final.get("http.response.status_code", final.get("http.status_code"))
                if status == 404:
                    span.set_attribute(
                        "blueprint.dependency.not_found", _not_found_kind(method, operation)
                    )
                protocol = final.get("network.protocol.version")
                if protocol is not None and protocol not in _SAFE_PROTOCOLS:
                    span.set_attribute("network.protocol.version", "unknown")


class HttpxPrivacyTracerProvider(TracerProvider):
    """Keep HTTPX spans and safe failures, optionally naming trusted Foundry routes.

    Pass the same explicit host allowlist and project endpoint as Azure Core to
    enable route classification. Neither recognized successes nor 404s are
    dropped. Known Foundry and callback URLs use truthful identifier-free route
    templates for Azure Monitor's HTTP name conversion. Do not configure URL
    hooks alongside this provider.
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
        self._hosts = frozenset(host for host in hosts if host is not None)
        self._dependency_scope = _make_foundry_dependency_scope(
            foundry_project_endpoint, self._hosts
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
            self._hosts,
            self._dependency_scope,
        )
        self._tracer_created = True
        return tracer


class _HttpxDurationHistogram:
    def __init__(self, histogram: Any) -> None:
        self._histogram = histogram

    def record(self, amount: int | float, attributes: Any = None, context: Any = None) -> None:
        safe = {
            key: value
            for key, value in (attributes or {}).items()
            if (
                type(value) is str
                and value in _SAFE_METRIC_LABELS.get(key, ())
                or key in ("http.status_code", "http.response.status_code")
                and type(value) is int
                and 100 <= value <= 599
            )
        }
        self._histogram.record(amount, attributes=safe, context=context)


class _HttpxDurationMeter:
    def __init__(self, meter: Any) -> None:
        self._meter = meter

    def create_histogram(self, *args: Any, **kwargs: Any) -> _HttpxDurationHistogram:
        return _HttpxDurationHistogram(self._meter.create_histogram(*args, **kwargs))


class HttpxPrivacyMeterProvider(metrics.MeterProvider):
    """Keep HTTPX duration samples without host, port or unbounded dimensions."""

    def get_meter(
        self,
        name: str,
        version: str | None = None,
        schema_url: str | None = None,
        attributes: Any = None,
    ) -> _HttpxDurationMeter:
        if name != _HTTPX_SCOPE:
            raise ValueError("This provider is restricted to HTTPX instrumentation.")
        return _HttpxDurationMeter(
            metrics.get_meter_provider().get_meter(name, version, schema_url, attributes)
        )
