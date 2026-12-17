"""Azure Core tracing plugin for privacy-safe HTTP dependency spans.

Install after AgentServer configures OpenTelemetry and before the first Azure
SDK request. The separate storage log filter applies only to the tested
AgentServer storage policy, not other loggers or instrumentation.
Dependencies use path-only, identifier-free templates for Azure Monitor's
HTTP name and data conversion.
Fast successful storage read logs are omitted only when the completed native
HTTP span confirms the same request and no retry; all dependency spans remain.
Install the separate startup log filter before constructing the AgentServer host.
Azure Core's unset tracing setting may enable tracing when a plugin is installed;
an explicit tracing setting is not changed.
"""

from __future__ import annotations

import ipaddress
import logging
import math
import re
from collections.abc import Iterable
from contextvars import ContextVar
from dataclasses import dataclass
from importlib.metadata import version
from types import FunctionType
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from azure.core.exceptions import (
    ClientAuthenticationError,
    HttpResponseError,
    ResourceExistsError,
    ResourceModifiedError,
    ResourceNotFoundError,
    ServiceRequestError,
    ServiceResponseError,
)
from azure.core.settings import settings
from azure.core.tracing import SpanKind
from azure.core.tracing.ext.opentelemetry_span import OpenTelemetrySpan
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.trace import Status, StatusCode

_HTTP_METHODS = frozenset(
    {"CONNECT", "DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT", "TRACE"}
)
_UNKNOWN_ROUTE = "/dependency.unknown"
_MANAGED_IDENTITY_ROUTES = frozenset({"/msi/token", "/metadata/identity/oauth2/token"})
_SAFE_EXCEPTION_TYPES = (
    ServiceRequestError,
    ServiceResponseError,
    ClientAuthenticationError,
    ResourceNotFoundError,
    ResourceExistsError,
    ResourceModifiedError,
    HttpResponseError,
    TimeoutError,
    ConnectionError,
    ValueError,
    TypeError,
    RuntimeError,
)
_SAFE_ERROR_TYPES = frozenset(kind.__name__ for kind in _SAFE_EXCEPTION_TYPES) | {
    "azure_sdk_error",
    "error",
}
_SAFE_AZURE_NAMESPACES = frozenset(
    {
        "Microsoft.CognitiveServices",
        "Microsoft.DocumentDB",
        "Microsoft.EventHub",
        "Microsoft.KeyVault",
        "Microsoft.ManagedIdentity",
        "Microsoft.ServiceBus",
        "Microsoft.Storage",
    }
)


@dataclass(frozen=True)
class _FoundryDependencyScope:
    origin: tuple[str, str, int | None]
    storage_path: str
    task_path: str


_allowed_hosts: frozenset[str] = frozenset()
_foundry_dependency_scope: _FoundryDependencyScope | None = None


@dataclass(frozen=True)
class _CompletedDependency:
    request_id: str
    trace_id: str
    method: str
    operation: str
    status: int
    retry_count: int


_completed_dependency: ContextVar[_CompletedDependency | None] = ContextVar(
    "completed_foundry_dependency", default=None
)
_ROUTINE_LOG_MAX_MS = 1000
_STORAGE_LOGGER = "azure.ai.agentserver"
_STORAGE_START = "Foundry storage %s %s starting (x-ms-client-request-id=%s, traceparent=%s)"
_STORAGE_ERROR = (
    "Foundry storage %s %s transport failure after %.1fms "
    "(x-ms-client-request-id=%s, traceparent=%s)"
)
_STORAGE_RESPONSE = (
    "Foundry storage %s %s -> %d (%.1fms, "
    "x-ms-client-request-id=%s, traceparent=%s, "
    "x-request-id=%s, apim-request-id=%s, has_call_id=%s)"
)
_STARTUP_LOGGER = "azure.ai.agentserver"
_STARTUP_OBSERVABILITY_FAILURE = "Failed to initialize observability; continuing without it."
_LOG_RECORD_FIELDS = frozenset(logging.makeLogRecord({}).__dict__)


def _normalize_host(value: Any) -> str | None:
    if not isinstance(value, str) or not value.isascii() or not value or value != value.strip():
        return None
    host = value.lower().removesuffix(".")
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        labels = host.split(".")
        if len(host) > 253 or not all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels
        ):
            return None
        return host


def _managed_identity_route(value: Any, method: str, allowed_hosts: frozenset[str]) -> str | None:
    if method != "GET" or not isinstance(value, str):
        return None
    try:
        parsed = urlsplit(value)
        host = _normalize_host(parsed.hostname)
    except ValueError:
        return None
    if (
        parsed.scheme in ("http", "https")
        and host in allowed_hosts
        and parsed.username is None
        and parsed.password is None
        and parsed.path in _MANAGED_IDENTITY_ROUTES
    ):
        return parsed.path
    return None


def _make_foundry_dependency_scope(
    endpoint: str | None, allowed_hosts: frozenset[str]
) -> _FoundryDependencyScope | None:
    if not endpoint:
        return None
    try:
        parsed = urlsplit(endpoint)
        host = _normalize_host(parsed.hostname)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("The Foundry project endpoint is invalid.") from exc
    if (
        parsed.scheme not in ("http", "https")
        or host is None
        or host not in allowed_hosts
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("The Foundry project endpoint must be a trusted HTTP(S) endpoint.")
    path = parsed.path.rstrip("/")
    storage_path = f"{path}/" if path.endswith("/storage") else f"{path}/storage/"
    return _FoundryDependencyScope((parsed.scheme, host, port), storage_path, f"{path}/tasks")


def _foundry_dependency_operation(value: Any, scope: _FoundryDependencyScope | None) -> str | None:
    if not isinstance(value, str) or scope is None:
        return None
    try:
        parsed = urlsplit(value)
        origin = (parsed.scheme, _normalize_host(parsed.hostname), parsed.port)
    except ValueError:
        return None
    if origin != scope.origin or parsed.username is not None or parsed.password is not None:
        return None
    if parsed.path == scope.task_path:
        return "foundry.task.collection"
    if parsed.path.startswith(f"{scope.task_path}/"):
        task_id = parsed.path[len(scope.task_path) + 1 :]
        if task_id and "/" not in task_id:
            return "foundry.task.item"
    if not parsed.path.startswith(scope.storage_path):
        return None
    parts = parsed.path[len(scope.storage_path) :].split("/")
    if parts[0] == "state_stores":
        if len(parts) == 1 or (len(parts) == 2 and parts[1]):
            return "foundry.storage.state_store"
        if len(parts) == 4 and parts[1] and parts[2] == "items" and parts[3]:
            return "foundry.storage.state_item"
        if len(parts) == 3 and parts[1] and parts[2] == "items:keys":
            return "foundry.storage.state_item_list"
    if len(parts) == 3 and parts[0] == "responses" and parts[1] and parts[2] == "input_items":
        return "foundry.storage.response_input_items"
    if parts == ["items", "batch", "retrieve"]:
        return "foundry.storage.item_batch_retrieve"
    if parts[0] in ("responses", "history", "items") and (
        len(parts) == 1 or len(parts) == 2 and parts[1]
    ):
        return f"foundry.storage.{parts[0]}"
    return None


def _foundry_dependency_route(
    value: str, scope: _FoundryDependencyScope, operation: str
) -> str | None:
    """Keep actual path structure, replacing project and record identifiers."""
    path = urlsplit(value).path
    if operation.startswith("foundry.task."):
        prefix = scope.task_path
        suffix = "" if operation == "foundry.task.collection" else "/{task_id}"
    else:
        prefix = scope.storage_path.rstrip("/")
        parts = path[len(scope.storage_path) :].split("/")
        if parts[0] == "state_stores":
            suffix = "/state_stores"
            if len(parts) > 1:
                suffix += "/{store_id}"
            if len(parts) == 4:
                suffix += "/items/{item_id}"
            elif len(parts) == 3:
                suffix += "/items:keys"
        elif operation == "foundry.storage.response_input_items":
            suffix = "/responses/{response_id}/input_items"
        elif operation == "foundry.storage.item_batch_retrieve":
            suffix = "/items/batch/retrieve"
        elif parts == ["history", "item_ids"]:
            suffix = "/history/item_ids"
        else:
            suffix = f"/{parts[0]}"
            if len(parts) == 2:
                suffix += "/{response_id}" if parts[0] == "responses" else "/{item_id}"
    segments = prefix.strip("/").split("/")
    if len(segments) > 8:
        return None
    safe_segments = [
        "{project_id}"
        if index and segments[index - 1] == "projects"
        else segment
        if segment in ("api", "projects", "storage", "tasks")
        else "{segment}"
        for index, segment in enumerate(segments)
    ]
    return "/" + "/".join(safe_segments) + suffix


def _classify_dependency(
    url: Any, method: str, hosts: frozenset[str], scope: _FoundryDependencyScope | None
) -> tuple[str, str, str] | None:
    operation = _foundry_dependency_operation(url, scope)
    if operation is not None and scope is not None:
        route = _foundry_dependency_route(url, scope, operation)
        if route is not None:
            return route, operation, "foundry"
    route = _managed_identity_route(url, method, hosts)
    if route is not None:
        return route, "identity.managed_token", "managed-identity"
    return None


def _not_found_kind(method: str, operation: str | None) -> str:
    # open() can create a missing store; get() on the same route cannot.
    # Item GET serves both optional sessions and required checkpoints/approvals.
    if method == "GET" and operation in (
        "foundry.storage.state_store",
        "foundry.storage.state_item",
        "foundry.task.item",
    ):
        return "lookup-intent-unresolved"
    if operation == "identity.managed_token":
        return "managed-identity-token-404"
    return "unclassified"


def _request_id(value: Any) -> str | None:
    if type(value) is not str or len(value) != 36:
        return None
    try:
        return UUID(value).hex
    except ValueError:
        return None


def _routine_storage_success(record: logging.LogRecord, args: tuple[Any, ...]) -> bool:
    completed = _completed_dependency.get()
    _completed_dependency.set(None)
    if record.levelno != logging.INFO or record.exc_info or record.exc_text or record.stack_info:
        return False
    method, url, status, duration, request_id, *_ = args
    if (
        method != "GET"
        or type(status) is not int
        or status != 200
        or type(duration) not in (int, float)
        or not 0 <= duration < _ROUTINE_LOG_MAX_MS
        or type(url) is not str
    ):
        return False
    parts = url.split("?", 1)[0].split("/")
    if len(parts) == 4 and parts[:3] == ["***", "storage", "responses"] and parts[3]:
        operation = "foundry.storage.responses"
    elif (
        len(parts) == 5
        and parts[:3] == ["***", "storage", "responses"]
        and parts[3]
        and parts[4] == "input_items"
    ):
        operation = "foundry.storage.response_input_items"
    elif parts == ["***", "storage", "history", "item_ids"]:
        operation = "foundry.storage.history"
    else:
        return False
    trace_id, _ = _active_trace_ids()
    return bool(
        completed
        and completed.request_id == _request_id(request_id)
        and completed.trace_id == trace_id
        and completed.method == method
        and completed.operation == operation
        and completed.status == status
        and completed.retry_count == 0
    )


def _safe_error_type(exception_type: Any) -> str:
    if not isinstance(exception_type, type) or not issubclass(exception_type, BaseException):
        return "error"
    for known in _SAFE_EXCEPTION_TYPES:
        if issubclass(exception_type, known):
            return known.__name__
    return "azure_sdk_error"


def _storage_operation(value: Any) -> str:
    if not isinstance(value, str):
        return "storage"
    path = value.split("?", 1)[0].split("/")
    if len(path) >= 3 and path[0] == "***" and path[1] == "storage":
        if path[2] in ("responses", "conversations"):
            return "storage." + path[2]
    return "storage"


def _safe_duration(value: Any) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if 0 <= value <= 86_400_000 and math.isfinite(value):
            return f"{value:.1f}"
    return "unknown"


def _safe_status(value: Any) -> str:
    if isinstance(value, int) and not isinstance(value, bool) and 100 <= value <= 599:
        return str(value)
    return "unknown"


def _active_trace_ids() -> tuple[str, str]:
    context = trace.get_current_span().get_span_context()
    if context.is_valid and not context.is_remote:
        return f"{context.trace_id:032x}", f"{context.span_id:016x}"
    return "unavailable", "unavailable"


class FoundryStorageLogPrivacyFilter(logging.Filter):
    """Redact records emitted by the tested Foundry storage logging policy."""

    def filter(self, record: logging.LogRecord) -> bool:
        if (
            record.name != _STORAGE_LOGGER
            or record.module != "_foundry_logging_policy"
            or record.funcName != "send"
        ):
            return True

        args = record.args if isinstance(record.args, tuple) else ()
        error_type = _safe_error_type(record.exc_info[0]) if record.exc_info else "error"
        trace_id, span_id = _active_trace_ids()
        template = record.msg
        if template == _STORAGE_ERROR and len(args) == 5:
            method, url, elapsed, _, _ = args
            record.msg = (
                "Foundry storage %s %s transport failure "
                "(duration_ms=%s, error.type=%s, trace_id=%s, span_id=%s)"
            )
            record.args = (
                method if isinstance(method, str) and method in _HTTP_METHODS else "_OTHER",
                _storage_operation(url),
                _safe_duration(elapsed),
                error_type,
                trace_id,
                span_id,
            )
        elif template == _STORAGE_RESPONSE and len(args) == 9:
            if _routine_storage_success(record, args):
                return False
            method, url, status, elapsed, _, _, _, _, has_id = args
            record.msg = (
                "Foundry storage %s %s (status=%s, duration_ms=%s, "
                "has_call_id=%s, trace_id=%s, span_id=%s)"
            )
            record.args = (
                method if isinstance(method, str) and method in _HTTP_METHODS else "_OTHER",
                _storage_operation(url),
                _safe_status(status),
                _safe_duration(elapsed),
                has_id if isinstance(has_id, bool) else "unknown",
                trace_id,
                span_id,
            )
        elif template == _STORAGE_START and len(args) == 4:
            method, url, _, _ = args
            record.msg = "Foundry storage %s %s starting (trace_id=%s, span_id=%s)"
            record.args = (
                method if isinstance(method, str) and method in _HTTP_METHODS else "_OTHER",
                _storage_operation(url),
                trace_id,
                span_id,
            )
        else:
            record.msg = (
                "Foundry storage log has an unsupported format; details withheld "
                "(error.type=%s, trace_id=%s, span_id=%s)"
            )
            record.args = (error_type, trace_id, span_id)

        # Exception messages, tracebacks, and arbitrary extra fields are untrusted.
        record.exc_info = None
        record.exc_text = None
        record.stack_info = None
        for key in tuple(record.__dict__):
            if key not in _LOG_RECORD_FIELDS:
                del record.__dict__[key]
        return True


def _foundry_storage_logger() -> logging.Logger:
    if version("azure-ai-agentserver-responses") != "2.4.0":
        raise RuntimeError("Foundry storage log privacy requires a reviewed AgentServer version.")
    from azure.ai.agentserver.responses.store import _foundry_logging_policy

    logger = logging.getLogger(_STORAGE_LOGGER)
    if (
        _foundry_logging_policy.logger is not logger
        or _foundry_logging_policy.FoundryStorageLoggingPolicy.send.__module__
        != _foundry_logging_policy.__name__
        or _foundry_logging_policy.FoundryStorageLoggingPolicy.send.__name__ != "send"
    ):
        raise RuntimeError("Foundry storage logging policy does not match the reviewed SDK.")
    return logger


def assert_foundry_storage_log_privacy_installed() -> None:
    if not any(
        isinstance(item, FoundryStorageLogPrivacyFilter)
        for item in _foundry_storage_logger().filters
    ):
        raise RuntimeError("Foundry storage log privacy filter was not installed.")


def install_foundry_storage_log_privacy() -> None:
    """Install on the version-checked SDK logger before any storage requests."""
    logger = _foundry_storage_logger()
    if not any(isinstance(item, FoundryStorageLogPrivacyFilter) for item in logger.filters):
        logger.addFilter(FoundryStorageLogPrivacyFilter())
    assert_foundry_storage_log_privacy_installed()


class AgentServerStartupLogPrivacyFilter(logging.Filter):
    """Redact the reviewed AgentServer observability initialization failure."""

    def filter(self, record: logging.LogRecord) -> bool:
        if (
            record.name != _STARTUP_LOGGER
            or record.module != "_base"
            or record.funcName != "__init__"
            or type(record.msg) is not str
            or record.msg != _STARTUP_OBSERVABILITY_FAILURE
        ):
            return True

        error_type = _safe_error_type(record.exc_info[0]) if record.exc_info else "error"
        if error_type == "azure_sdk_error":
            error_type = "error"
        record.msg = (
            "AgentServer observability initialization failed (error.type=%s; details redacted)"
        )
        record.args = (error_type,)
        record.exc_info = None
        record.exc_text = None
        record.stack_info = None
        for key in tuple(record.__dict__):
            if key not in _LOG_RECORD_FIELDS:
                del record.__dict__[key]
        return True


def _agentserver_startup_logger() -> logging.Logger:
    if version("azure-ai-agentserver-core") != "2.3.1b1":
        raise RuntimeError("AgentServer startup log privacy requires a reviewed SDK version.")
    from azure.ai.agentserver.core import _base

    logger = logging.getLogger(_STARTUP_LOGGER)
    constructor = getattr(getattr(_base, "AgentServerHost", None), "__init__", None)
    if (
        getattr(_base, "logger", None) is not logger
        or not isinstance(constructor, FunctionType)
        or constructor.__module__ != _base.__name__
        or constructor.__qualname__ != "AgentServerHost.__init__"
        or constructor.__globals__.get("logger") is not logger
        or _STARTUP_OBSERVABILITY_FAILURE not in constructor.__code__.co_consts
        or "logger" not in constructor.__code__.co_names
    ):
        raise RuntimeError("AgentServer startup logging does not match the reviewed SDK.")
    return logger


def assert_agentserver_startup_log_privacy_installed() -> None:
    """Verify that the reviewed startup logger still has the privacy filter."""
    if not any(
        type(item) is AgentServerStartupLogPrivacyFilter
        for item in _agentserver_startup_logger().filters
    ):
        raise RuntimeError("AgentServer startup log privacy filter was not installed.")


def install_agentserver_startup_log_privacy() -> None:
    """Install on the version-checked logger before constructing an AgentServer host."""
    logger = _agentserver_startup_logger()
    if not any(type(item) is AgentServerStartupLogPrivacyFilter for item in logger.filters):
        logger.addFilter(AgentServerStartupLogPrivacyFilter())
    assert_agentserver_startup_log_privacy_installed()


class PrivacyAzureSpan(OpenTelemetrySpan):
    """Keep Azure HTTP dependency status while excluding request identifiers."""

    def __init__(
        self,
        span: Any = None,
        name: str | None = "span",
        *,
        kind: SpanKind | None = None,
        links: Any = None,
        **kwargs: Any,
    ) -> None:
        self._http_span = kind == SpanKind.CLIENT and name in _HTTP_METHODS
        self._completed_request: tuple[str, str, str, int] | None = None
        self._request_method = name if name in _HTTP_METHODS else "_OTHER"
        self._http_attributes_set = False
        self._allowed_hosts = _allowed_hosts
        self._foundry_dependency_scope = _foundry_dependency_scope
        attributes = kwargs.pop("attributes", None)
        super().__init__(span=span, name=name, kind=kind, links=links, **kwargs)
        if attributes:
            for key, value in attributes.items():
                self.add_attribute(key, value)

    def add_attribute(self, key: str, value: Any) -> None:
        if key in ("http.url", "url.full"):
            if not self._http_attributes_set:
                match = _classify_dependency(
                    value, self._request_method, self._allowed_hosts, self._foundry_dependency_scope
                )
                super().add_attribute(key, match[0] if match else _UNKNOWN_ROUTE)
        elif key in ("net.peer.name", "server.address", "http.host", "network.peer.address"):
            return
        elif not self._http_span:
            super().add_attribute(key, value)
        elif key in ("http.method", "http.request.method"):
            method = value if isinstance(value, str) and value in _HTTP_METHODS else "_OTHER"
            super().add_attribute(key, method)
        elif key in ("http.status_code", "http.response.status_code"):
            if isinstance(value, int) and not isinstance(value, bool) and 100 <= value <= 599:
                super().add_attribute(key, value)
        elif key == "http.request.resend_count":
            if type(value) is int and value >= 0:
                super().add_attribute(key, value)
        elif key in ("net.peer.port", "server.port"):
            if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 65535:
                super().add_attribute(key, value)
        elif key == "component" and value == "http":
            super().add_attribute(key, value)
        elif key == "az.namespace" and isinstance(value, str) and value in _SAFE_AZURE_NAMESPACES:
            super().add_attribute(key, value)
        elif key in ("network.protocol.version", "http.flavor") and value in (
            "1.0",
            "1.1",
            "2",
            "2.0",
            "3",
            "3.0",
        ):
            super().add_attribute(key, value)
        elif (
            key == "error.type"
            and isinstance(value, str)
            and (
                value in _SAFE_ERROR_TYPES
                or value.isascii()
                and value.isdigit()
                and len(value) == 3
                and 100 <= int(value) <= 599
            )
        ):
            super().add_attribute(key, value)

    def set_http_attributes(self, request: Any, response: Any = None) -> None:
        self._http_span = True
        self._http_attributes_set = True
        method = request.method if request.method in _HTTP_METHODS else "_OTHER"
        match = _classify_dependency(
            request.url, method, self._allowed_hosts, self._foundry_dependency_scope
        )
        route, operation, service = match or (_UNKNOWN_ROUTE, "dependency.unknown", None)
        self.span_instance.set_attributes(
            {
                "blueprint.dependency.producer": "azure-core",
                "http.url": route,
                "url.full": route,
            }
        )
        self.span_instance.update_name(f"{method} {operation}")
        if service is not None:
            self.span_instance.set_attributes(
                {
                    "blueprint.dependency.operation": operation,
                    "blueprint.dependency.service": service,
                    "http.route": route,
                    "blueprint.dependency.route": route,
                }
            )
        self.add_attribute("component", "http")
        self.add_attribute("http.request.method", method)
        status = getattr(response, "status_code", None)
        headers = getattr(request, "headers", {})
        request_id = _request_id(headers.get("x-ms-client-request-id"))
        if request_id and service == "foundry" and type(status) is int:
            self._completed_request = (request_id, request.method, operation, status)
        self.add_attribute("http.response.status_code", status)
        if type(status) is int and status == 404:
            self.span_instance.set_attribute(
                "blueprint.dependency.not_found", _not_found_kind(method, operation)
            )
        if isinstance(status, int) and not isinstance(status, bool) and 400 <= status <= 599:
            self.add_attribute("error.type", str(status))
            self.span_instance.set_status(Status(StatusCode.ERROR))

    def finish(self) -> None:
        completed = None
        if self._completed_request is not None and self.span_instance.is_recording():
            request_id, method, operation, status = self._completed_request
            attributes = getattr(self.span_instance, "attributes", {}) or {}
            retries = attributes.get("http.request.resend_count", 0)
            context = self.span_instance.get_span_context()
            if (
                context.is_valid
                and context.trace_flags.sampled
                and type(retries) is int
                and retries >= 0
            ):
                completed = _CompletedDependency(
                    request_id, f"{context.trace_id:032x}", method, operation, status, retries
                )
        super().finish()
        _completed_dependency.set(completed)

    def __exit__(self, exception_type: Any, exception_value: Any, traceback: Any) -> None:
        if exception_type:
            self._completed_request = None
            error_type = _safe_error_type(exception_type)
            self.add_attribute("error.type", error_type)
            if self._http_span:
                self.span_instance.set_status(Status(StatusCode.ERROR))
            else:
                self.span_instance.set_status(Status(StatusCode.ERROR, error_type))
            self.span_instance.add_event("exception", {"exception.type": error_type})
        # The base implementation records exception text; still use its
        # lifecycle cleanup without passing the exception to it.
        super().__exit__(None, None, None)


def assert_azure_core_tracing_privacy_installed() -> None:
    if not isinstance(trace.get_tracer_provider(), TracerProvider):
        raise RuntimeError("Azure Core privacy requires an initialized OpenTelemetry SDK provider.")
    if settings.tracing_implementation() is not PrivacyAzureSpan:
        raise RuntimeError("Azure Core privacy tracing is not installed.")


def install_azure_core_tracing_privacy(
    *,
    allowed_hosts: Iterable[str] = (),
    foundry_project_endpoint: str | None = None,
) -> None:
    """Install after AgentServer setup with only explicitly trusted service hosts."""
    global _allowed_hosts, _foundry_dependency_scope
    if not isinstance(trace.get_tracer_provider(), TracerProvider):
        raise RuntimeError(
            "Initialize AgentServer observability before Azure Core privacy tracing."
        )
    if version("azure-core") != "1.41.0":
        raise RuntimeError("Azure Core tracing privacy requires reviewed azure-core 1.41.0.")
    if isinstance(allowed_hosts, str):
        raise ValueError("allowed_hosts must be an iterable of exact hostnames.")
    hosts = [_normalize_host(host) for host in allowed_hosts]
    if any(host is None for host in hosts):
        raise ValueError("allowed_hosts must contain only exact valid hostnames.")
    hosts_set = frozenset(host for host in hosts if host is not None)
    dependency_scope = _make_foundry_dependency_scope(foundry_project_endpoint, hosts_set)
    previous_hosts, previous_scope = _allowed_hosts, _foundry_dependency_scope
    _allowed_hosts, _foundry_dependency_scope = hosts_set, dependency_scope
    installed = False
    try:
        settings.tracing_implementation = PrivacyAzureSpan
        assert_azure_core_tracing_privacy_installed()
        installed = True
    finally:
        if not installed:
            _allowed_hosts, _foundry_dependency_scope = previous_hosts, previous_scope
