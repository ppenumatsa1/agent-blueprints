"""Opt-in native SDK tracing without user, content or host metadata."""

from __future__ import annotations

import logging
import os
from collections.abc import Sequence
from dataclasses import dataclass
from threading import Lock

from azure.core.credentials import TokenCredential
from azure.core.settings import settings as azure_settings
from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter
from opentelemetry import trace
from opentelemetry.propagate import set_global_textmap
from opentelemetry.propagators.composite import CompositePropagator
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.trace import SpanContext, Status
from opentelemetry.util.types import AttributeValue

_LOG = logging.getLogger(__name__)
_LOCK = Lock()
_HANDLE: TelemetryHandle | None = None
_RESOURCE = Resource(
    {
        "service.name": "knowledge-agent-native-sdk",
        "service.instance.id": "managed-runtime",
        "device.id": "managed-runtime",
    }
)
_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"})
_OPERATIONS = frozenset({"chat", "create_response", "get_agent", "create_conversation"})
_EXPORT_LOGGERS = (
    "azure.monitor.opentelemetry.exporter.export._base",
    "azure.monitor.opentelemetry.exporter.export.trace._exporter",
)


class _SuppressExporterDetails(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        # Native rejection logs can include the full envelope; emit our fixed failure instead.
        return False


def _context(value: SpanContext | None) -> SpanContext | None:
    if value is None:
        return None
    return SpanContext(value.trace_id, value.span_id, value.is_remote, value.trace_flags)


def _metadata_span(span: ReadableSpan) -> ReadableSpan:
    original = span.attributes or {}
    attributes: dict[str, AttributeValue] = {}
    method = original.get("http.request.method", original.get("http.method"))
    name = "native.sdk.operation"
    if isinstance(method, str) and method in _METHODS:
        attributes["http.request.method"] = method
        name = f"native.http.{method}"
    elif span.name == "AgentsOperations.get_version":
        name = "native.agent.get_version"
    status = original.get("http.response.status_code", original.get("http.status_code"))
    if type(status) is int and 100 <= status <= 599:
        attributes["http.response.status_code"] = status
    operation = original.get("gen_ai.operation.name")
    if isinstance(operation, str) and operation in _OPERATIONS:
        attributes["gen_ai.operation.name"] = operation
    return ReadableSpan(
        name=name,
        context=_context(span.context),
        parent=_context(span.parent),
        resource=_RESOURCE,
        attributes=attributes,
        events=(),
        links=(),
        kind=span.kind,
        status=Status(span.status.status_code),
        start_time=span.start_time,
        end_time=span.end_time,
    )


class MetadataOnlyExporter(SpanExporter):
    """Keep native span correlation/timing, with a closed metadata allowlist."""

    def __init__(self, delegate: SpanExporter) -> None:
        self.delegate = delegate
        self.last_result: SpanExportResult | None = None
        self.last_trace_id: str | None = None
        self.last_http_status: int | None = None
        self.last_span_count = 0

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        # This component proves the selected SDK readback, not general web/model tracing.
        safe = [
            _metadata_span(span) for span in spans if span.name == "AgentsOperations.get_version"
        ]
        if not safe:
            return SpanExportResult.SUCCESS
        self.last_span_count = len(safe)
        if safe and safe[0].context:
            self.last_trace_id = format(safe[0].context.trace_id, "032x")
        self.last_result = self.delegate.export(safe)
        if self.last_result is not SpanExportResult.SUCCESS:
            _LOG.error("Native telemetry export failed; no content or provider error is logged.")
        return self.last_result

    def shutdown(self) -> None:
        self.delegate.shutdown()


@dataclass(frozen=True)
class TelemetryHandle:
    provider: TracerProvider
    exporter: MetadataOnlyExporter

    def force_flush(self, timeout_millis: int = 10000) -> bool:
        flushed = self.provider.force_flush(timeout_millis=timeout_millis)
        return flushed and self.exporter.last_result is SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        self.provider.shutdown()


def configure_native_tracing(
    *,
    enabled: bool,
    connection_string: str,
    credential: TokenCredential,
) -> TelemetryHandle | None:
    """Initialize once per worker with a managed-identity exporter credential.

    The web owner supplies configuration; never pass a delegated user credential.
    No incoming HTTP, log, metric or model-content instrumentation is installed.
    """
    global _HANDLE
    if not enabled:
        return None
    if not connection_string.strip():
        raise ValueError("Native telemetry requires an Application Insights connection string.")
    with _LOCK:
        if _HANDLE is not None:
            return _HANDLE
        if not isinstance(trace.get_tracer_provider(), trace.ProxyTracerProvider):
            raise RuntimeError("Native telemetry requires an unconfigured tracer provider.")
        for key in (
            "APPLICATIONINSIGHTS_OPENTELEMETRY_RESOURCE_METRIC_DISABLED",
            "APPLICATIONINSIGHTS_STATSBEAT_DISABLED_ALL",
            "APPLICATIONINSIGHTS_SDKSTATS_DISABLED",
            "APPLICATIONINSIGHTS_CONTROLPLANE_DISABLED",
        ):
            os.environ[key] = "true"
        for key in (
            "AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING",
            "AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED",
            "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT",
        ):
            os.environ[key] = "false"
        detail_filter = _SuppressExporterDetails()
        for name in _EXPORT_LOGGERS:
            logging.getLogger(name).addFilter(detail_filter)
        exporter: MetadataOnlyExporter | None = None

        def response_status(response: object) -> None:
            http_response = getattr(response, "http_response", None)
            code = getattr(http_response, "status_code", None)
            if exporter is not None:
                exporter.last_http_status = (
                    code if type(code) is int and 100 <= code <= 599 else None
                )

        try:
            delegate = AzureMonitorTraceExporter(
                connection_string=connection_string,
                credential=credential,
                disable_offline_storage=True,
                logging_enable=False,
                retry_total=0,
                raw_response_hook=response_status,
            )
        except ValueError:
            raise ValueError("Invalid native telemetry configuration.") from None
        exporter = MetadataOnlyExporter(delegate)
        provider = TracerProvider(resource=_RESOURCE)
        provider.add_span_processor(
            BatchSpanProcessor(
                exporter, max_export_batch_size=32, max_queue_size=128, schedule_delay_millis=1000
            )
        )
        trace.set_tracer_provider(provider)
        azure_settings.tracing_implementation = "opentelemetry"
        set_global_textmap(CompositePropagator(()))
        _HANDLE = TelemetryHandle(provider, exporter)
        return _HANDLE
