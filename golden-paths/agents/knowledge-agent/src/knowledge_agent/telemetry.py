"""Opt-in native SDK tracing without user, content or host metadata."""

from __future__ import annotations

import logging
import os
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from threading import Lock

from azure.ai.projects.telemetry import AIProjectInstrumentor
from azure.core.credentials import TokenCredential
from azure.core.settings import settings as azure_settings
from azure.monitor.opentelemetry.exporter import (
    AzureMonitorLogExporter,
    AzureMonitorMetricExporter,
    AzureMonitorTraceExporter,
)
from opentelemetry import trace
from opentelemetry._logs import SeverityNumber
from opentelemetry.propagate import set_global_textmap
from opentelemetry.propagators.composite import CompositePropagator
from opentelemetry.sdk._logs import LoggerProvider, ReadableLogRecord
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor, LogRecordExportResult
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    MetricExportResult,
    MetricsData,
    PeriodicExportingMetricReader,
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.trace import SpanContext, SpanKind, Status, StatusCode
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
_OPERATIONS = frozenset(
    {"chat", "create_response", "get_agent", "create_conversation", "responses"}
)
_PROVIDER = "microsoft.foundry"
_QUESTION_SCOPE = "knowledge_agent.telemetry.question"
_QUESTION_NAME = "application.question"
# Native question-path spans emitted by AIProjectInstrumentor; exported under fixed names.
_QUESTION_SPANS = {
    "create_conversation": "native.conversation.create",
    "responses": "native.response.create",
}
_TOKEN_COUNTS = ("gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens")
# SDK-owned exception class names only; messages and stack traces are never exported.
_ERROR_TYPES = frozenset(
    {
        f"openai.{name}"
        for name in (
            "APIConnectionError",
            "APITimeoutError",
            "AuthenticationError",
            "BadRequestError",
            "ConflictError",
            "InternalServerError",
            "NotFoundError",
            "PermissionDeniedError",
            "RateLimitError",
            "UnprocessableEntityError",
        )
    }
)
_EXPORT_LOGGERS = (
    "azure.monitor.opentelemetry.exporter.export._base",
    "azure.monitor.opentelemetry.exporter.export.trace._exporter",
    "azure.monitor.opentelemetry.exporter.export.logs._exporter",
    "azure.monitor.opentelemetry.exporter.export.metrics._exporter",
)


class _SuppressExporterDetails(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        # Native rejection logs can include the full envelope.
        if record.levelno < logging.WARNING:
            return False
        record.msg = "Native telemetry transport failed; provider details suppressed."
        record.args = ()
        record.exc_info = None
        record.exc_text = None
        record.stack_info = None
        return True


class _OperationLogExporter(AzureMonitorLogExporter):
    last_result: LogRecordExportResult | None = None

    def export(self, batch: Sequence[ReadableLogRecord], **kwargs: object) -> LogRecordExportResult:
        try:
            self.last_result = super().export(batch, **kwargs)
        except Exception:
            self.last_result = LogRecordExportResult.FAILURE
        if self.last_result is not LogRecordExportResult.SUCCESS:
            _LOG.error("Native operation log export failed; provider details suppressed.")
        return self.last_result


class _OperationMetricExporter(AzureMonitorMetricExporter):
    last_result: MetricExportResult | None = None

    def export(
        self, metrics_data: MetricsData, timeout_millis: float = 10000, **kwargs: object
    ) -> MetricExportResult:
        try:
            self.last_result = super().export(metrics_data, timeout_millis, **kwargs)
        except Exception:
            self.last_result = MetricExportResult.FAILURE
        if self.last_result is not MetricExportResult.SUCCESS:
            _LOG.error("Native operation metric export failed; provider details suppressed.")
        return self.last_result


class OperationSignals:
    """Emit only already-projected operation metadata, never application logs."""

    def __init__(self, *, connection_string: str, credential: TokenCredential) -> None:
        self.log_exporter = _OperationLogExporter(
            connection_string=connection_string,
            credential=credential,
            disable_offline_storage=True,
            logging_enable=False,
            retry_total=0,
        )
        try:
            self.metric_exporter = _OperationMetricExporter(
                connection_string=connection_string,
                credential=credential,
                disable_offline_storage=True,
                logging_enable=False,
                retry_total=0,
            )
        except Exception:
            self.log_exporter.shutdown()
            raise RuntimeError("Native operation telemetry initialization failed.") from None
        self.logs = LoggerProvider(resource=_RESOURCE, shutdown_on_exit=False)
        self.logs.add_log_record_processor(
            BatchLogRecordProcessor(
                self.log_exporter,
                max_export_batch_size=32,
                max_queue_size=128,
                schedule_delay_millis=1000,
            )
        )
        self.logger = self.logs.get_logger("knowledge_agent.telemetry.operations")
        self.metrics = MeterProvider(
            resource=_RESOURCE,
            metric_readers=[PeriodicExportingMetricReader(self.metric_exporter)],
            shutdown_on_exit=False,
        )
        meter = self.metrics.get_meter("knowledge_agent.telemetry.operations")
        self.operations = meter.create_counter("knowledge.operation.count", unit="{operation}")
        self.errors = meter.create_counter("knowledge.operation.errors", unit="{error}")
        self.duration = meter.create_histogram("knowledge.operation.duration", unit="s")
        self.input_tokens = meter.create_counter("knowledge.usage.input_tokens", unit="{token}")
        self.output_tokens = meter.create_counter("knowledge.usage.output_tokens", unit="{token}")

    def emit(self, span: ReadableSpan) -> None:
        failed = span.status.status_code is StatusCode.ERROR
        context = (
            trace.set_span_in_context(trace.NonRecordingSpan(span.context))
            if span.context is not None
            else None
        )
        attributes = dict(span.attributes or {})
        attributes["native.operation"] = span.name
        self.logger.emit(
            timestamp=span.end_time,
            context=context,
            severity_number=SeverityNumber.ERROR if failed else SeverityNumber.INFO,
            body="Native operation failed." if failed else "Native operation completed.",
            attributes=attributes,
        )
        dimensions = {"native.operation": span.name}
        self.operations.add(1, dimensions)
        if failed:
            self.errors.add(1, dimensions)
        if (
            span.start_time is not None
            and span.end_time is not None
            and span.end_time >= span.start_time
        ):
            self.duration.record((span.end_time - span.start_time) / 1e9, dimensions)
        for key, counter in (
            ("gen_ai.usage.input_tokens", self.input_tokens),
            ("gen_ai.usage.output_tokens", self.output_tokens),
        ):
            count = attributes.get(key)
            if type(count) is int:
                counter.add(count, dimensions)

    def force_flush(self, timeout_millis: int = 10000) -> bool:
        logs = self.logs.force_flush(timeout_millis=timeout_millis)
        metrics = self.metrics.force_flush(timeout_millis=timeout_millis)
        return (
            logs
            and metrics
            and self.log_exporter.last_result is not LogRecordExportResult.FAILURE
            and self.metric_exporter.last_result is not MetricExportResult.FAILURE
        )

    def shutdown(self) -> None:
        self.logs.shutdown()
        self.metrics.shutdown()


def _context(value: SpanContext | None) -> SpanContext | None:
    if value is None:
        return None
    return SpanContext(value.trace_id, value.span_id, value.is_remote, value.trace_flags)


def _question_name(span: ReadableSpan) -> str | None:
    original = span.attributes or {}
    operation = original.get("gen_ai.operation.name")
    if (
        span.kind is not SpanKind.CLIENT
        or original.get("gen_ai.provider.name") != _PROVIDER
        or not isinstance(operation, str)
    ):
        return None
    return _QUESTION_SPANS.get(operation)


def _is_application_question(span: ReadableSpan) -> bool:
    scope = span.instrumentation_scope
    return (
        span.name == _QUESTION_NAME
        and span.kind is SpanKind.INTERNAL
        and scope is not None
        and scope.name == _QUESTION_SCOPE
    )


def _metadata_span(span: ReadableSpan, question_name: str | None = None) -> ReadableSpan:
    original = span.attributes or {}
    attributes: dict[str, AttributeValue] = {}
    method = original.get("http.request.method", original.get("http.method"))
    name = "native.sdk.operation"
    if isinstance(method, str) and method in _METHODS:
        attributes["http.request.method"] = method
        name = f"native.http.{method}"
    elif span.name == "AgentsOperations.get_version":
        name = "native.agent.get_version"
    if question_name is not None:
        name = question_name
    status = original.get("http.response.status_code", original.get("http.status_code"))
    if type(status) is int and 100 <= status <= 599:
        attributes["http.response.status_code"] = status
    operation = original.get("gen_ai.operation.name")
    if isinstance(operation, str) and operation in _OPERATIONS:
        attributes["gen_ai.operation.name"] = operation
    error_type = original.get("error.type")
    if question_name is not None and isinstance(error_type, str) and error_type in _ERROR_TYPES:
        # The exporter omits the semantic-convention error.type key, so use a fixed custom key.
        attributes["native.error.type"] = error_type
    if question_name == "native.response.create":
        for key in _TOKEN_COUNTS:
            count = original.get(key)
            if type(count) is int and 0 <= count <= 2**63 - 1:
                attributes[key] = count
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
    """Keep native span correlation/timing, with a closed metadata allowlist.

    Probe fields describe only ``AgentsOperations.get_version`` exports. Question-path
    fields describe only native conversation/response spans, not the application
    parent, so one never stands in for the other.
    """

    def __init__(self, delegate: SpanExporter, signals: OperationSignals | None = None) -> None:
        self.delegate = delegate
        self.signals = signals
        self.last_result: SpanExportResult | None = None
        self.last_trace_id: str | None = None
        self.last_http_status: int | None = None
        self.last_span_count = 0
        self.question_span_count = 0
        self.last_question_result: SpanExportResult | None = None
        self.probe_export = False

    def _send(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        try:
            return self.delegate.export(spans)
        except Exception:
            return SpanExportResult.FAILURE

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        probe = [
            _metadata_span(span) for span in spans if span.name == "AgentsOperations.get_version"
        ]
        question = [_metadata_span(span, name) for span in spans if (name := _question_name(span))]
        application = [
            _metadata_span(span, _QUESTION_NAME) for span in spans if _is_application_question(span)
        ]
        outcome = SpanExportResult.SUCCESS
        if probe:
            self.last_span_count = len(probe)
            if probe[0].context:
                self.last_trace_id = format(probe[0].context.trace_id, "032x")
            self.probe_export = True
            try:
                self.last_result = self._send(probe)
            finally:
                self.probe_export = False
            outcome = self.last_result
        if question or application:
            self.last_question_result = self._send([*question, *application])
            if self.signals is not None:
                try:
                    for span in (*question, *application):
                        self.signals.emit(span)
                except Exception:
                    self.last_question_result = SpanExportResult.FAILURE
            self.question_span_count += len(question)
            if outcome is SpanExportResult.SUCCESS:
                outcome = self.last_question_result
        if outcome is not SpanExportResult.SUCCESS:
            _LOG.error("Native telemetry export failed; no content or provider error is logged.")
        return outcome

    def shutdown(self) -> None:
        try:
            self.delegate.shutdown()
        finally:
            if self.signals is not None:
                self.signals.shutdown()


@dataclass(frozen=True)
class TelemetryHandle:
    provider: TracerProvider
    exporter: MetadataOnlyExporter

    def force_flush(self, timeout_millis: int = 10000) -> bool:
        flushed = self.provider.force_flush(timeout_millis=timeout_millis)
        signals = self.exporter.signals
        other_flushed = signals.force_flush(timeout_millis) if signals is not None else True
        return flushed and other_flushed and self.exporter.last_result is SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        self.provider.shutdown()
        AIProjectInstrumentor().uninstrument()


@contextmanager
def question_trace() -> Iterator[None]:
    """Parent the actual answer path without accepting content or actor metadata.

    The web owner wraps the answer operation, including native SDK calls. This is
    a no-op unless tracing was explicitly configured. Native SDK spans inherit the
    local context; provider-side model/Search spans and HTTP propagation are not
    enabled or implied.
    """
    handle = _HANDLE
    if handle is None:
        yield
        return
    with handle.provider.get_tracer(_QUESTION_SCOPE).start_as_current_span(
        _QUESTION_NAME,
        record_exception=False,
        set_status_on_exception=False,
    ) as span:
        try:
            yield
        except Exception:
            span.set_status(Status(StatusCode.ERROR))
            raise
        else:
            span.set_status(Status(StatusCode.OK))


def configure_native_tracing(
    *,
    enabled: bool,
    connection_string: str,
    credential: TokenCredential,
) -> TelemetryHandle | None:
    """Initialize once per worker with a managed-identity exporter credential.

    The web owner supplies configuration; never pass a delegated user credential.
    No incoming HTTP or general application-log instrumentation is installed. Only the SDK's own
    conversation/response instrumentation is enabled, with content, trace-context and
    baggage disabled; the exporter then keeps a closed set of fixed fields.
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
        # The SDK requires this experimental gate for its native conversation/response spans.
        # Content, trace-context and baggage stay off; the exporter also drops all but fixed fields.
        os.environ["AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING"] = "true"
        for key in (
            "AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED",
            "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT",
            "AZURE_TRACING_GEN_AI_ENABLE_TRACE_CONTEXT_PROPAGATION",
            "AZURE_TRACING_GEN_AI_TRACE_CONTEXT_PROPAGATION_INCLUDE_BAGGAGE",
        ):
            os.environ[key] = "false"
        detail_filter = _SuppressExporterDetails()
        for name in _EXPORT_LOGGERS:
            logging.getLogger(name).addFilter(detail_filter)
        exporter: MetadataOnlyExporter | None = None

        def response_status(response: object) -> None:
            http_response = getattr(response, "http_response", None)
            code = getattr(http_response, "status_code", None)
            if exporter is not None and exporter.probe_export:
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
        try:
            signals = OperationSignals(connection_string=connection_string, credential=credential)
        except Exception:
            delegate.shutdown()
            raise RuntimeError("Native operation telemetry initialization failed.") from None
        exporter = MetadataOnlyExporter(delegate, signals)
        provider = TracerProvider(resource=_RESOURCE)
        provider.add_span_processor(
            BatchSpanProcessor(
                exporter, max_export_batch_size=32, max_queue_size=128, schedule_delay_millis=1000
            )
        )
        trace.set_tracer_provider(provider)
        azure_settings.tracing_implementation = "opentelemetry"
        set_global_textmap(CompositePropagator(()))
        instrumentor = AIProjectInstrumentor()
        try:
            instrumentor.instrument(
                enable_content_recording=False,
                enable_trace_context_propagation=False,
                enable_baggage_propagation=False,
            )
            if not instrumentor.is_instrumented():
                raise RuntimeError("Native SDK instrumentation did not initialize.")
        except Exception:
            provider.shutdown()
            raise RuntimeError("Native SDK instrumentation did not initialize.") from None
        _HANDLE = TelemetryHandle(provider, exporter)
        return _HANDLE
