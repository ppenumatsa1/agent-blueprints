import json
import os
import subprocess
import sys
import unittest


_PROBE = r"""
import asyncio
import io
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import microsoft.opentelemetry as distro
from agent_framework import WorkflowBuilder, executor
from agent_framework.observability import enable_instrumentation
from azure.ai.agentserver.core import configure_observability
from azure.ai.agentserver.responses.store._foundry_provider import FoundryStorageProvider
from azure.ai.agentserver.responses.store._foundry_settings import FoundryStorageSettings
from azure.core.exceptions import ResourceNotFoundError, ServiceRequestError
from azure.core.pipeline.policies import AsyncBearerTokenCredentialPolicy
from azure.core.pipeline.transport import AioHttpTransport
from azure.core.rest import HttpRequest
from azure.core.settings import settings
from azure.core.tracing import SpanKind as AzureSpanKind
from azure.core.tracing.ext.opentelemetry_span import OpenTelemetrySpan
from azure.monitor.opentelemetry.exporter.export.trace._exporter import (
    _convert_span_events_to_envelopes, _convert_span_to_envelope,
)
from azure.monitor.opentelemetry.exporter.export.logs._exporter import _convert_log_to_envelope
from microsoft.opentelemetry._azure_monitor import _configure as monitor_configure
from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from order_resolution_hosted.azure_core_tracing import (
    PrivacyAzureSpan,
    assert_azure_core_tracing_privacy_installed,
    install_azure_core_tracing_privacy,
    install_foundry_storage_log_privacy,
)
from order_resolution_hosted.observability import InvokeAgentSpanHook

logging.disable(logging.CRITICAL)
mode = __import__("sys").argv[1]
path_canary = "d3ca3e94-bec5-49fa-9d6f-4f4dad7907c0"
query_canary = "36799f77-1831-4235-b160-2af0b0ed56e8"
header_canary = "7636e46c-5784-4c81-a557-c071b6ae3240"
host_canary = "synthetic-storage-host-canary"
requests = []
storage_logs = []


class StorageCapture(logging.Handler):
    def emit(self, record):
        if record.module != "_foundry_logging_policy":
            return
        message = record.getMessage()
        rendered = self.format(record)
        canary = any(value in rendered for value in (path_canary, query_canary, header_canary))
        storage_logs.append({
            "level": record.levelname,
            "canary": canary,
            "message": None if canary else message,
        })


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        requests.append(self.headers.get("traceparent"))
        self.send_response(404 if "/missing/" in self.path else 200)
        self.send_header("x-request-id", header_canary)
        self.send_header("apim-request-id", header_canary)
        self.end_headers()
        self.wfile.write(b'{"error":{"code":"NotFound","message":"not found"}}')

    def log_message(self, *_args):
        pass


class Credential:
    async def get_token(self, *_args, **_kwargs):
        raise AssertionError("This test must not request credentials")


async def local_auth(_self, _request):
    pass


real_send = AioHttpTransport.send


async def send(self, request, *args, **kwargs):
    if "/throw/" in request.url:
        raise ServiceRequestError("transport failure " + request.url + "&id=" + header_canary)
    return await real_send(self, request, *args, **kwargs)


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
exporter = InMemorySpanExporter()
log_exporter = InMemoryLogRecordExporter()
log_provider = LoggerProvider()
log_provider.add_log_record_processor(SimpleLogRecordProcessor(log_exporter))
console_output = io.StringIO()
reader = InMemoryMetricReader()
real_setup = distro.use_microsoft_opentelemetry


def setup_with_capture(**kwargs):
    kwargs["span_processors"].append(SimpleSpanProcessor(exporter))
    kwargs["metric_readers"].append(reader)
    return real_setup(**kwargs)


async def run_storage():
    base = f"http://127.0.0.1:{server.server_port}"
    provider = FoundryStorageProvider(
        Credential(), FoundryStorageSettings(storage_base_url=base + "/storage/")
    )
    results = []
    try:
        for path in ("ok", "missing", "throw"):
            request = HttpRequest(
                "GET", f"{base}/{path}/{path_canary}?token={query_canary}",
                headers={"x-ms-client-request-id": header_canary},
            )
            try:
                await provider._send_storage_request(request)
                results.append("success")
            except Exception as exc:
                if path == "ok":
                    raise
                results.append(type(exc).__name__)
                if path == "throw":
                    assert all(value in str(exc) for value in (path_canary, query_canary, header_canary))
    finally:
        await provider.aclose()
    return results


@executor(id="storage-probe")
async def workflow_executor(_text: str) -> str:
    result.extend(await run_storage())
    return "done"


result = []
try:
    try:
        install_azure_core_tracing_privacy()
        raise AssertionError("installation before provider initialization succeeded")
    except RuntimeError:
        pass

    with (
        patch.object(distro, "use_microsoft_opentelemetry", side_effect=setup_with_capture),
        patch("microsoft.opentelemetry._distro._append_console_components"),
        patch("microsoft.opentelemetry._distro._append_otlp_components"),
        patch("azure.ai.agentserver.core._tracing._append_managed_otlp_components", return_value=False),
        patch.object(AsyncBearerTokenCredentialPolicy, "on_request", local_auth),
        patch.object(AioHttpTransport, "send", send),
    ):
        configure_observability(
            enable_sensitive_data=False,
            instrumentation_options={
                "azure_sdk": {"enabled": False},
                "requests": {"enabled": False},
                "httpx": {"enabled": False},
                "urllib": {"enabled": False},
                "openai_agents": {"enabled": False},
            },
        )
        if mode == "privacy":
            settings.tracing_enabled = False
            install_azure_core_tracing_privacy()
            assert not settings.tracing_enabled()
            assert_azure_core_tracing_privacy_installed()
            settings.tracing_enabled = True
            for invalid_hosts in ("example.test", ("*.example.test",), ("https://example.test",)):
                try:
                    install_azure_core_tracing_privacy(allowed_hosts=invalid_hosts)
                    raise AssertionError("invalid hostname accepted")
                except ValueError:
                    pass
            with patch.object(settings.tracing_implementation, "set_value", side_effect=RuntimeError("installation failed")):
                try:
                    install_azure_core_tracing_privacy(allowed_hosts=("127.0.0.1", "trusted.example.test"))
                    raise AssertionError("installation failure was not raised")
                except RuntimeError as exc:
                    assert str(exc) == "installation failed"
            install_azure_core_tracing_privacy(allowed_hosts=("127.0.0.1", "trusted.example.test"))
            assert settings.tracing_implementation() is PrivacyAzureSpan
            with patch.object(monitor_configure, "_setup_additional_azure_sdk_instrumentations"):
                monitor_configure._setup_azure_instrumentations(
                    {"disable_tracing": False, "instrumentation_options": {
                        "azure_sdk": {"enabled": True}
                    }}
                )
            try:
                assert_azure_core_tracing_privacy_installed()
                raise AssertionError("overwritten privacy plugin was not detected")
            except RuntimeError:
                pass
            install_azure_core_tracing_privacy(allowed_hosts=("127.0.0.1", "trusted.example.test"))
            assert_azure_core_tracing_privacy_installed()
        else:
            settings.tracing_implementation = OpenTelemetrySpan
            settings.tracing_enabled = True
        enable_instrumentation(enable_sensitive_data=False, enable_message_events=False, force=True)
        metrics.get_meter("privacy-sentinel").create_counter("privacy.sentinel").add(1)
        logging.disable(logging.NOTSET)
        storage_logger = logging.getLogger("azure.ai.agentserver")
        storage_logger.setLevel(logging.INFO)
        storage_capture = StorageCapture()
        console_handler = logging.StreamHandler(console_output)
        otel_handler = LoggingHandler(logger_provider=log_provider)
        storage_logger.addHandler(storage_capture)
        storage_logger.addHandler(console_handler)
        storage_logger.addHandler(otel_handler)
        if mode == "privacy":
            install_foundry_storage_log_privacy()
        anchor = InvokeAgentSpanHook({})
        anchor.on_span_start("create_response", {})
        asyncio.run(WorkflowBuilder(start_executor=workflow_executor, name="privacy-probe").build().run("input"))
        anchor.on_span_end("create_response", {}, None)
        storage_logger.removeHandler(storage_capture)
        storage_logger.removeHandler(console_handler)
        storage_logger.removeHandler(otel_handler)
        trace.get_tracer_provider().force_flush()
        log_provider.force_flush()

    spans = exporter.get_finished_spans()
    clients = [span for span in spans if span.kind.name == "CLIENT"]
    workflow_spans = [span for span in spans if span.instrumentation_scope.name.startswith("agent_framework")]
    output = []
    for span in clients:
        envelope = _convert_span_to_envelope(span)
        payload = span.to_json() + str(envelope)
        output.append({
            "status": span.status.status_code.name,
            "description": bool(span.status.description),
            "http_status": span.attributes.get("http.response.status_code") or span.attributes.get("http.status_code"),
            "error_type": span.attributes.get("error.type"),
            "canary": any(value in payload for value in (path_canary, query_canary, header_canary, host_canary)),
            "events": len(span.events),
            "parent": bool(span.parent),
            "target": span.attributes.get("url.full") or span.attributes.get("http.url"),
        })
    metric_data = reader.get_metrics_data()
    names = sorted({
        metric.name
        for resource in metric_data.resource_metrics
        for scope in resource.scope_metrics
        for metric in scope.metrics
    }) if metric_data else []
    azure_metrics = sorted({
        metric.name
        for resource in metric_data.resource_metrics
        for scope in resource.scope_metrics
        if scope.scope.name.startswith("azure")
        for metric in scope.metrics
    }) if metric_data else []
    sentinel_values = [
        point.value
        for resource in metric_data.resource_metrics
        for scope in resource.scope_metrics
        for metric in scope.metrics
        if metric.name == "privacy.sentinel"
        for point in metric.data.data_points
    ] if metric_data else []
    log_payloads = [
        str(item.log_record.body) + str(item.log_record.attributes) + str(_convert_log_to_envelope(item))
        for item in log_exporter.get_finished_logs()
    ]
    sentinel_span = PrivacyAzureSpan(
        name="GET",
        kind=AzureSpanKind.CLIENT,
        attributes={"url.full": f"https://{host_canary}/private?token={query_canary}"},
    )
    sentinel_span.add_attribute("http.url", f"https://{host_canary}/private?token={query_canary}")
    sentinel_span.add_attribute("server.address", host_canary)
    sentinel_span.add_attribute("custom.private", host_canary)
    sentinel_span.finish()
    sentinel = exporter.get_finished_spans()[-1].to_json()
    trusted_span = PrivacyAzureSpan(name="GET", kind=AzureSpanKind.CLIENT)
    trusted_span.add_attribute("url.full", f"https://trusted.example.test/private?token={query_canary}")
    trusted_span.add_attribute("server.address", "trusted.example.test")
    trusted_span.add_attribute("az.namespace", "Microsoft.Storage")
    trusted_span.add_attribute("http.request.method", "GET")
    trusted_span.add_attribute("http.response.status_code", 503)
    trusted_span.add_attribute("network.protocol.version", "2")
    trusted_span.finish()
    trusted = exporter.get_finished_spans()[-1]
    unrelated_span = PrivacyAzureSpan(name="send message", kind=AzureSpanKind.CLIENT)
    unrelated_span.add_attribute("az.namespace", "Microsoft.ServiceBus")
    unrelated_span.add_attribute("messaging.system", "servicebus")
    unrelated_span.add_attribute("custom.measure", 42)
    unrelated_span.add_attribute("server.address", host_canary)
    unrelated_span.finish()
    unrelated = exporter.get_finished_spans()[-1]
    try:
        with PrivacyAzureSpan(name="send message", kind=AzureSpanKind.CLIENT):
            raise ValueError(f"https://{host_canary}/private?token={query_canary}")
    except ValueError as exc:
        assert host_canary in str(exc) and query_canary in str(exc)
    unrelated_error = exporter.get_finished_spans()[-1]
    try:
        with PrivacyAzureSpan(name="read entity", kind=AzureSpanKind.CLIENT):
            raise ResourceNotFoundError(f"https://{host_canary}/private?token={query_canary}")
    except ResourceNotFoundError as exc:
        assert host_canary in str(exc) and query_canary in str(exc)
    sdk_error_span = exporter.get_finished_spans()[-1]
    try:
        with PrivacyAzureSpan(name="GET", kind=AzureSpanKind.CLIENT):
            raise ValueError(f"https://{host_canary}/private?token={query_canary}")
    except ValueError as exc:
        assert host_canary in str(exc) and query_canary in str(exc)
    http_error_span = exporter.get_finished_spans()[-1]
    http_error_envelopes = _convert_span_events_to_envelopes(http_error_span)
    sdk_error = {
        "name": sdk_error_span.name,
        "status": sdk_error_span.status.status_code.name,
        "description": sdk_error_span.status.description,
        "error_type": sdk_error_span.attributes.get("error.type"),
        "events": [
            {"name": event.name, "attributes": dict(event.attributes)}
            for event in sdk_error_span.events
        ],
        "canary": host_canary in sdk_error_span.to_json() or query_canary in sdk_error_span.to_json()
            or host_canary in str(_convert_span_to_envelope(sdk_error_span))
            or query_canary in str(_convert_span_to_envelope(sdk_error_span)),
    }
    print(json.dumps({
        "clients": output,
        "results": result,
        "workflow_spans": len(workflow_spans),
        "workflow_parent": any(
            client.parent and client.parent.span_id == workflow.context.span_id
            for workflow in workflow_spans for client in clients
        ),
        "traceparent_matches": len(requests) == 2 and all(
            header and any(f"{span.context.span_id:016x}" in header for span in clients)
            for header in requests
        ),
        "all_spans_canary": any(
            any(value in span.to_json() for value in (path_canary, query_canary, header_canary))
            for span in spans
        ),
        "sentinel_host_canary": host_canary in sentinel or query_canary in sentinel,
        "trusted_attributes": dict(trusted.attributes),
        "trusted_canary": query_canary in trusted.to_json(),
        "unrelated_name": unrelated.name,
        "unrelated_attributes": dict(unrelated.attributes),
        "unrelated_error": {
            "name": unrelated_error.name,
            "status": unrelated_error.status.status_code.name,
            "description": unrelated_error.status.description,
            "error_type": unrelated_error.attributes.get("error.type"),
            "events": [
                {"name": event.name, "attributes": dict(event.attributes)}
                for event in unrelated_error.events
            ],
            "canary": host_canary in unrelated_error.to_json() or query_canary in unrelated_error.to_json()
                or host_canary in str(_convert_span_to_envelope(unrelated_error))
                or query_canary in str(_convert_span_to_envelope(unrelated_error)),
        },
        "non_http_sdk_error": sdk_error,
        "http_error": {
            "status": http_error_span.status.status_code.name,
            "error_type": http_error_span.attributes.get("error.type"),
            "events": [
                {"name": event.name, "attributes": dict(event.attributes)}
                for event in http_error_span.events
            ],
            "event_envelope_count": len(http_error_envelopes),
            "event_envelope_has_type": "ValueError" in str(http_error_envelopes),
            "canary": host_canary in http_error_span.to_json() or query_canary in http_error_span.to_json()
                or host_canary in str(_convert_span_to_envelope(http_error_span))
                or query_canary in str(_convert_span_to_envelope(http_error_span))
                or host_canary in str(http_error_envelopes)
                or query_canary in str(http_error_envelopes),
        },
        "metric_names": names,
        "azure_metrics": azure_metrics,
        "sentinel_values": sentinel_values,
        "metric_canary": any(value in str(metric_data) for value in (path_canary, query_canary, header_canary)),
        "storage_logs": storage_logs,
        "console_canaries": [
            value in console_output.getvalue()
            for value in (path_canary, query_canary, header_canary)
        ],
        "export_canaries": [
            any(value in payload for payload in log_payloads)
            for value in (path_canary, query_canary, header_canary)
        ],
        "export_levels": [
            item.log_record.severity_text for item in log_exporter.get_finished_logs()
        ],
    }))
finally:
    settings.tracing_implementation.unset_value()
    settings.tracing_enabled.unset_value()
    server.shutdown()
    server.server_close()
    thread.join()
    log_provider.shutdown()
"""

_SYNC_PROBE = r"""
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import requests
from azure.core.pipeline import Pipeline
from azure.core.pipeline.policies import DistributedTracingPolicy
from azure.core.pipeline.transport import RequestsTransport
from azure.core.rest import HttpRequest
from azure.core.settings import settings
from azure.monitor.opentelemetry.exporter.export.trace._exporter import _convert_span_to_envelope
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from order_resolution_hosted.azure_core_tracing import install_azure_core_tracing_privacy

logging.disable(logging.CRITICAL)
canary = "synthetic-sync-private-canary"
headers = []


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        headers.append(self.headers.get("traceparent"))
        self.send_response(
            404 if "/storage/state_stores/" in self.path or "/tasks/" in self.path
            else 503 if "/failure/" in self.path else 200
        )
        self.end_headers()

    def log_message(self, *_args):
        pass


original = requests.Session.send


def send(self, request, *args, **kwargs):
    if "/throw/" in request.url:
        raise requests.ConnectionError("transport failure " + request.url)
    return original(self, request, *args, **kwargs)


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
provider = TracerProvider()
exporter = InMemorySpanExporter()
provider.add_span_processor(SimpleSpanProcessor(exporter))
trace.set_tracer_provider(provider)
settings.tracing_enabled = True
base = f"http://127.0.0.1:{server.server_port}"
install_azure_core_tracing_privacy(
    allowed_hosts=("127.0.0.1",), foundry_project_endpoint=base
)
try:
    with patch.object(requests.Session, "send", send):
        with provider.get_tracer("test").start_as_current_span("parent") as parent:
            with RequestsTransport() as transport:
                pipeline = Pipeline(transport=transport, policies=[DistributedTracingPolicy()])
                assert pipeline.run(HttpRequest("GET", f"{base}/ok/{canary}?q={canary}")).http_response.status_code == 200
                assert pipeline.run(HttpRequest(
                    "GET", f"{base}/storage/state_stores/{canary}/items/{canary}?q={canary}"
                )).http_response.status_code == 404
                assert pipeline.run(HttpRequest(
                    "GET", f"{base}/tasks/{canary}?q={canary}"
                )).http_response.status_code == 404
                assert pipeline.run(HttpRequest("GET", f"{base}/failure/{canary}?q={canary}")).http_response.status_code == 503
                try:
                    pipeline.run(HttpRequest("GET", f"{base}/throw/{canary}?q={canary}"))
                    raise AssertionError("transport exception was swallowed")
                except Exception as exc:
                    assert canary in str(exc)
            parent_id = parent.get_span_context().span_id
    clients = [span for span in exporter.get_finished_spans() if span.kind.name == "CLIENT"]
    print(json.dumps({
        "statuses": [
            [
                span.attributes.get("http.response.status_code") or span.attributes.get("http.status_code"),
                span.attributes.get("error.type"),
                span.status.status_code.name,
            ]
            for span in clients
        ],
        "canary": any(
            canary in span.to_json() or canary in str(_convert_span_to_envelope(span))
            for span in clients
        ),
        "labels": [span.attributes.get("blueprint.dependency.operation") for span in clients],
        "parents": all(span.parent and span.parent.span_id == parent_id for span in clients),
        "traceparent_matches": len(headers) == 4 and all(
            header and any(f"{span.context.span_id:016x}" in header for span in clients)
            for header in headers
        ),
    }))
finally:
    settings.tracing_implementation.unset_value()
    settings.tracing_enabled.unset_value()
    server.shutdown()
    server.server_close()
    thread.join()
    provider.shutdown()
"""

_TRACING_SETTING_PROBE = r"""
import asyncio
import json
import logging
import os
import sys
from unittest.mock import patch

from azure.ai.agentserver.responses.store._foundry_provider import FoundryStorageProvider
from azure.ai.agentserver.responses.store._foundry_settings import FoundryStorageSettings
from azure.core.exceptions import ServiceRequestError
from azure.core.pipeline.policies import AsyncBearerTokenCredentialPolicy, AsyncRetryPolicy
from azure.core.pipeline.transport import AioHttpTransport, AsyncHttpResponse
from azure.core.rest import HttpRequest
from azure.core.settings import settings
from azure.monitor.opentelemetry.exporter.export.trace._exporter import _convert_span_to_envelope
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from order_resolution_hosted.azure_core_tracing import (
    PrivacyAzureSpan, assert_azure_core_tracing_privacy_installed,
    install_azure_core_tracing_privacy,
)

logging.disable(logging.CRITICAL)
mode = sys.argv[1]
if mode == "unset":
    os.environ.pop("AZURE_TRACING_ENABLED", None)
else:
    os.environ["AZURE_TRACING_ENABLED"] = mode
canary = "4e767343-3502-4c0f-b3ab-b47c30b94c46"
query_canary = "8f058009-fbee-4069-8022-d25317f6a8a6"
endpoint = "http://127.0.0.1:8089"
attempts = []
exporter = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(exporter))
trace.set_tracer_provider(provider)
initial_enabled = settings.tracing_enabled()
initial_implementation = settings.tracing_implementation()
assert initial_implementation is None


class Credential:
    async def get_token(self, *_args, **_kwargs):
        raise AssertionError("This test must not request credentials")


async def local_auth(_self, _request):
    pass


async def no_retry_delay(_self, *_args, **_kwargs):
    pass


async def offline_send(_self, request, *_args, **_kwargs):
    kind = next(name for name in ("success", "failure", "override") if f"/{name}/" in request.url)
    attempts.append({"kind": kind, "traceparent": request.headers.get("traceparent")})
    if kind == "failure":
        raise ServiceRequestError("failure " + request.url)
    response = AsyncHttpResponse(request, internal_response=None)
    response.status_code = 200
    response.reason = "OK"
    return response


async def run_storage():
    store = FoundryStorageProvider(
        Credential(), FoundryStorageSettings(storage_base_url=endpoint + "/storage/")
    )
    try:
        response = await store._send_storage_request(
            HttpRequest("GET", f"{endpoint}/success/{canary}?token={query_canary}")
        )
        try:
            await store._send_storage_request(
                HttpRequest("GET", f"{endpoint}/failure/{canary}?token={query_canary}")
            )
        except ServiceRequestError as exc:
            propagated = canary in str(exc) and query_canary in str(exc)
        else:
            raise AssertionError("transport failure was swallowed")
        if mode == "false":
            with trace.get_tracer("privacy-probe").start_as_current_span("override-parent"):
                await store._client.send_request(
                    HttpRequest("GET", f"{endpoint}/override/{canary}?token={query_canary}"),
                    tracing_options={"enabled": True},
                )
        return response.status_code, propagated
    finally:
        await store.aclose()


try:
    with (
        patch.object(settings.tracing_enabled, "set_value", side_effect=AssertionError("setting changed")),
        patch.object(settings.tracing_enabled, "unset_value", side_effect=AssertionError("setting changed")),
    ):
        install_azure_core_tracing_privacy(allowed_hosts=("127.0.0.1",))
        assert_azure_core_tracing_privacy_installed()
    assert settings.tracing_implementation() is PrivacyAzureSpan
    after_enabled = settings.tracing_enabled()
    with (
        patch.object(AsyncBearerTokenCredentialPolicy, "on_request", local_auth),
        patch.object(AsyncRetryPolicy, "sleep", no_retry_delay),
        patch.object(AioHttpTransport, "send", offline_send),
        provider.get_tracer("privacy-probe").start_as_current_span("parent"),
    ):
        status, propagated = asyncio.run(run_storage())
    spans = exporter.get_finished_spans()
    parents = {span.name: span.context.span_id for span in spans if span.name in ("parent", "override-parent")}
    clients = [span for span in spans if span.kind.name == "CLIENT"]
    def output(span):
        payload = span.to_json() + str(_convert_span_to_envelope(span))
        return {
            "status": span.status.status_code.name,
            "error_type": span.attributes.get("error.type"),
            "http_status": span.attributes.get("http.response.status_code") or span.attributes.get("http.status_code"),
            "parent": span.parent.span_id if span.parent else None,
            "span_id": f"{span.context.span_id:016x}",
            "trace_id": f"{span.context.trace_id:032x}",
            "canary": canary in payload or query_canary in payload,
        }
    print(json.dumps({
        "initial_enabled": initial_enabled, "after_enabled": after_enabled,
        "parents": parents, "clients": [output(span) for span in clients],
        "attempts": attempts, "status": status, "propagated": propagated,
    }))
finally:
    settings.tracing_implementation.unset_value()
    settings.tracing_enabled.unset_value()
    provider.shutdown()
"""

_STARTUP_PROBE = r"""
import asyncio
import json
import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from urllib.parse import urlsplit

import microsoft.opentelemetry as distro
from agent_framework import WorkflowBuilder, executor
from agent_framework_foundry_hosting import ResponsesHostServer, WorkflowTurn
from azure.ai.agentserver.core import configure_observability
from azure.ai.agentserver.responses.store._foundry_provider import FoundryStorageProvider
from azure.core.pipeline.policies import AsyncBearerTokenCredentialPolicy
from azure.core.pipeline.transport import AioHttpTransport
from azure.core.rest import HttpRequest
from azure.core.settings import settings
from microsoft.opentelemetry._azure_monitor import _configure as monitor_configure
from opentelemetry import trace
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from order_resolution_hosted.azure_core_tracing import (
    FoundryStorageLogPrivacyFilter, PrivacyAzureSpan,
    install_azure_core_tracing_privacy, install_foundry_storage_log_privacy,
)

logging.disable(logging.CRITICAL)
events = []
exporter = InMemorySpanExporter()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *_args):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
os.environ["FOUNDRY_HOSTING_ENVIRONMENT"] = "synthetic"
os.environ["FOUNDRY_PROJECT_ENDPOINT"] = f"http://127.0.0.1:{server.server_port}/project"
os.environ["AZURE_TRACING_ENABLED"] = "true"
real_setup = distro.use_microsoft_opentelemetry
real_provider_init = FoundryStorageProvider.__init__
real_send = AioHttpTransport.send


def setup_with_capture(**kwargs):
    kwargs["span_processors"].append(SimpleSpanProcessor(exporter))
    return real_setup(**kwargs)


def provider_init(self, *args, **kwargs):
    events.append("provider-created")
    return real_provider_init(self, *args, **kwargs)


async def local_auth(_self, _request):
    pass


async def send(self, request, *args, **kwargs):
    assert settings.tracing_implementation() is PrivacyAzureSpan
    assert any(
        isinstance(item, FoundryStorageLogPrivacyFilter)
        for item in logging.getLogger("azure.ai.agentserver").filters
    )
    events.append("storage-send")
    return await real_send(self, request, *args, **kwargs)


def observability(**kwargs):
    events.append("observability-start")
    install_foundry_storage_log_privacy()
    configure_observability(
        **kwargs,
        instrumentation_options={
            "azure_sdk": {"enabled": True}, "requests": {"enabled": False},
            "httpx": {"enabled": False}, "urllib": {"enabled": False},
            "openai_agents": {"enabled": False},
        },
    )
    configured_host = urlsplit(os.environ["FOUNDRY_PROJECT_ENDPOINT"]).hostname
    install_azure_core_tracing_privacy(allowed_hosts=(configured_host,))
    events.append("controls-installed")


def fail_runtime(**_kwargs):
    raise RuntimeError("synthetic privacy initialization failure")


def fail_value(**_kwargs):
    raise ValueError("synthetic privacy initialization failure")


@executor(id="startup-probe")
async def executor_fn(value: str) -> str:
    return value


async def check(host):
    provider = host._orchestrator._provider
    assert isinstance(provider, FoundryStorageProvider)
    try:
        response = await provider._send_storage_request(
            HttpRequest("GET", provider._settings.storage_base_url + "responses/startup")
        )
        return response.status_code
    finally:
        await provider.aclose()


try:
    with (
        patch.object(distro, "use_microsoft_opentelemetry", side_effect=setup_with_capture),
        patch("microsoft.opentelemetry._distro._append_console_components"),
        patch("microsoft.opentelemetry._distro._append_otlp_components"),
        patch("azure.ai.agentserver.core._tracing._append_managed_otlp_components", return_value=False),
        patch.object(monitor_configure, "_setup_additional_azure_sdk_instrumentations"),
        patch.object(FoundryStorageProvider, "__init__", provider_init),
        patch.object(AsyncBearerTokenCredentialPolicy, "on_request", local_auth),
        patch.object(AioHttpTransport, "send", send),
    ):
        host = ResponsesHostServer(
            workflow=WorkflowBuilder(start_executor=executor_fn, name="startup-probe").build(),
            parse_response=lambda _request: WorkflowTurn(input="input"),
            configure_observability=observability,
        )
        assert events == ["provider-created", "observability-start", "controls-installed"]
        with trace.get_tracer("test").start_as_current_span("parent"):
            status = asyncio.run(check(host))
        trace.get_tracer_provider().force_flush()
        observed_events = list(events)
        unchecked_host = ResponsesHostServer(
            workflow=WorkflowBuilder(start_executor=executor_fn, name="startup-failure").build(),
            parse_response=lambda _request: WorkflowTurn(input="input"),
            configure_observability=fail_runtime,
        )
        runtime_failure_swallowed = True
        asyncio.run(unchecked_host._orchestrator._provider.aclose())
        try:
            ResponsesHostServer(
                workflow=WorkflowBuilder(start_executor=executor_fn, name="startup-failure").build(),
                parse_response=lambda _request: WorkflowTurn(input="input"),
                configure_observability=fail_value,
            )
        except ValueError:
            value_failure_propagated = True
        else:
            value_failure_propagated = False
    clients = [span for span in exporter.get_finished_spans() if span.kind.name == "CLIENT"]
    print(json.dumps({
        "events": observed_events, "status": status, "client_count": len(clients),
        "target": clients[0].attributes.get("url.full") or clients[0].attributes.get("http.url"),
        "host": urlsplit(os.environ["FOUNDRY_PROJECT_ENDPOINT"]).hostname,
        "parent": bool(clients[0].parent),
        "runtime_failure_swallowed": runtime_failure_swallowed,
        "value_failure_propagated": value_failure_propagated,
    }))
finally:
    settings.tracing_implementation.unset_value()
    settings.tracing_enabled.unset_value()
    server.shutdown()
    server.server_close()
    thread.join()
"""

_UNCAUGHT_PROBE = r"""
import asyncio
import io
import json
import logging
from unittest.mock import patch

import microsoft.opentelemetry as distro
from agent_framework import WorkflowBuilder, executor
from agent_framework.observability import enable_instrumentation
from azure.ai.agentserver.core import configure_observability
from azure.ai.agentserver.responses.hosting._observability import start_create_span
from azure.ai.agentserver.responses.store._foundry_provider import FoundryStorageProvider
from azure.ai.agentserver.responses.store._foundry_settings import FoundryStorageSettings
from azure.core.exceptions import ServiceRequestError
from azure.core.pipeline.policies import AsyncBearerTokenCredentialPolicy, RequestIdPolicy
from azure.core.pipeline.transport import AioHttpTransport
from azure.core.settings import settings
from azure.monitor.opentelemetry.exporter.export.logs._exporter import _convert_log_to_envelope
from azure.monitor.opentelemetry.exporter.export.trace._exporter import _convert_span_to_envelope
from opentelemetry import trace
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from order_resolution_hosted.azure_core_tracing import (
    install_azure_core_tracing_privacy,
    install_foundry_storage_log_privacy,
)
from order_resolution_hosted.observability import InvokeAgentSpanHook

mode = __import__("sys").argv[1]
path_canary = "130b4e14-b079-4efb-9207-4af9657fa44f"
query_canary = "9ced6cc8-81d0-4642-956b-0b068032ee9a"
header_canary = "c5257282-197d-47f3-af76-c6d3e2ef832a"
canaries = (path_canary, query_canary, header_canary)
span_exporter = InMemorySpanExporter()
log_exporter = InMemoryLogRecordExporter()
log_provider = LoggerProvider()
log_provider.add_log_record_processor(SimpleLogRecordProcessor(log_exporter))
otel_handler = LoggingHandler(logger_provider=log_provider)
local_leaks = []
storage_records = []
console_output = io.StringIO()


class Capture(logging.Handler):
    def emit(self, record):
        rendered = self.format(record)
        if any(value in rendered for value in canaries):
            local_leaks.append([record.name, record.levelname])
        if record.name == "azure.ai.agentserver" and record.module == "_foundry_logging_policy":
            message = record.getMessage()
            storage_records.append({
                "module": record.module, "function": record.funcName,
                "level": record.levelname,
                "template": str(record.msg) if mode == "baseline" else None,
                "arg_types": [type(arg).__name__ for arg in record.args],
                "exception_type": record.exc_info[0].__name__ if record.exc_info else None,
                "message_path_canary": path_canary in message,
                "message_query_canary": query_canary in message,
                "message_header_canary": header_canary in message,
                "formatted_query_canary": query_canary in rendered,
                "safe_message": message if not any(value in message for value in canaries) else None,
            })


class Credential:
    async def get_token(self, *_args, **_kwargs):
        raise AssertionError("This test must not request credentials")


async def local_auth(_self, _request):
    pass


async def send(_self, request, *_args, **_kwargs):
    raise ServiceRequestError(
        "transport failure " + request.url + "&token=" + query_canary + "&header=" + header_canary
    )


real_request_id = RequestIdPolicy.on_request


def inject_request_id(self, request):
    real_request_id(self, request)
    request.http_request.headers["x-ms-client-request-id"] = header_canary


real_setup = distro.use_microsoft_opentelemetry


def setup_with_capture(**kwargs):
    kwargs["span_processors"].append(SimpleSpanProcessor(span_exporter))
    return real_setup(**kwargs)


@executor(id="uncaught-storage-probe")
async def workflow_executor(_text: str) -> str:
    provider = FoundryStorageProvider(
        Credential(), FoundryStorageSettings(storage_base_url="http://127.0.0.1:12345/storage/")
    )
    try:
        await provider.get_response(path_canary)
    finally:
        await provider.aclose()
    return "unreachable"


async def run():
    create_span = start_create_span("create_response", {}, InvokeAgentSpanHook({}))
    try:
        await WorkflowBuilder(start_executor=workflow_executor, name="uncaught-privacy-probe").build().run("input")
    except Exception as exc:
        create_span.end(exc)
        seen = []
        current = exc
        while current is not None and id(current) not in [item[0] for item in seen]:
            seen.append((
                id(current), type(current).__name__, path_canary in str(current),
                query_canary in str(current), header_canary in str(current),
            ))
            current = current.__cause__ or current.__context__
        return [item[1:] for item in seen]
    create_span.end()
    raise AssertionError("transport failure was swallowed")


with (
    patch.object(distro, "use_microsoft_opentelemetry", side_effect=setup_with_capture),
    patch("microsoft.opentelemetry._distro._append_console_components"),
    patch("microsoft.opentelemetry._distro._append_otlp_components"),
    patch("azure.ai.agentserver.core._tracing._append_managed_otlp_components", return_value=False),
    patch.object(AsyncBearerTokenCredentialPolicy, "on_request", local_auth),
    patch.object(RequestIdPolicy, "on_request", inject_request_id),
    patch.object(AioHttpTransport, "send", send),
):
    configure_observability(
        enable_sensitive_data=False,
        instrumentation_options={
            "azure_sdk": {"enabled": False}, "requests": {"enabled": False},
            "httpx": {"enabled": False}, "urllib": {"enabled": False},
            "openai_agents": {"enabled": False},
        },
    )
    settings.tracing_enabled = True
    install_azure_core_tracing_privacy(allowed_hosts=("127.0.0.1",))
    if mode == "privacy":
        install_foundry_storage_log_privacy()
        install_foundry_storage_log_privacy()
    enable_instrumentation(enable_sensitive_data=False, enable_message_events=False, force=True)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    capture = Capture()
    console_handler = logging.StreamHandler(console_output)
    root.addHandler(capture)
    root.addHandler(console_handler)
    root.addHandler(otel_handler)
    try:
        exceptions = asyncio.run(run())
    finally:
        root.removeHandler(capture)
        root.removeHandler(console_handler)
        root.removeHandler(otel_handler)
    trace.get_tracer_provider().force_flush()
    log_provider.force_flush()

spans = span_exporter.get_finished_spans()
logs = log_exporter.get_finished_logs()
otel_leaks = []
otel_storage = []
for item in logs:
    payload = str(item.log_record.body) + str(item.log_record.attributes) + str(_convert_log_to_envelope(item))
    if any(value in payload for value in canaries):
        otel_leaks.append(item.instrumentation_scope.name)
    if item.instrumentation_scope.name == "azure.ai.agentserver":
        otel_storage.append({
            "severity": item.log_record.severity_text,
            "trace_id": item.log_record.trace_id,
            "span_id": item.log_record.span_id,
        })
print(json.dumps({
    "exceptions": exceptions,
    "spans": [
        {
            "name": item.name, "scope": item.instrumentation_scope.name,
            "kind": item.kind.name, "status": item.status.status_code.name,
            "parent": bool(item.parent),
            "id": item.context.span_id, "parent_id": item.parent.span_id if item.parent else None,
            "trace_id": item.context.trace_id,
            "error_type": item.attributes.get("error.type"),
            "canary": any(
                value in item.to_json() or value in str(_convert_span_to_envelope(item))
                for value in canaries
            ),
        }
        for item in spans
    ],
    "local_leaks": local_leaks,
    "console_canaries": [value in console_output.getvalue() for value in canaries],
    "export_canaries": [
        any(
            value in str(item.log_record.body) + str(item.log_record.attributes)
                + str(_convert_log_to_envelope(item))
            for item in logs
        )
        for value in canaries
    ],
    "storage_records": storage_records,
    "otel_leaks": otel_leaks,
    "otel_storage": otel_storage,
    "log_count": len(logs),
    "privacy_filter_count": sum(
        type(item).__name__ == "FoundryStorageLogPrivacyFilter"
        for item in logging.getLogger("azure.ai.agentserver").filters
    ),
}))
log_provider.shutdown()
settings.tracing_implementation.unset_value()
settings.tracing_enabled.unset_value()
"""


class AzureCoreTracingPrivacyTests(unittest.TestCase):
    def test_routine_storage_log_guard_preserves_slow_retry_and_unknown_results(self):
        import logging
        from unittest.mock import patch
        from opentelemetry.sdk.trace import TracerProvider
        import order_resolution_hosted.azure_core_tracing as privacy

        provider = TracerProvider()
        self.addCleanup(provider.shutdown)
        request_id = "7636e46c-5784-4c81-a557-c071b6ae3240"
        privacy_filter = privacy.FoundryStorageLogPrivacyFilter()
        with provider.get_tracer("test").start_as_current_span("workflow") as parent:
            completed = privacy._CompletedDependency(
                privacy._request_id(request_id),
                f"{parent.get_span_context().trace_id:032x}",
                "GET",
                "foundry.storage.responses",
                200,
                0,
            )
            token = privacy._completed_dependency.set(completed)
            self.addCleanup(privacy._completed_dependency.reset, token)
            for level, status, duration, retry, known, expected in (
                (logging.INFO, 200, 10.0, 0, True, False),
                (logging.INFO, 200, 1000.0, 0, True, True),
                (logging.INFO, 200, float("nan"), 0, True, True),
                (logging.INFO, 200, 10.0, 1, True, True),
                (logging.INFO, 200, 10.0, 0, False, True),
                (logging.INFO, None, 10.0, 0, True, True),
                (logging.WARNING, 200, 10.0, 0, True, True),
                (logging.WARNING, 404, 10.0, 0, True, True),
                (logging.ERROR, 503, 10.0, 0, True, True),
            ):
                from dataclasses import replace

                with self.subTest(status=status, duration=duration, retry=retry, known=known):
                    metadata = replace(completed, retry_count=retry) if known else None
                    with patch.object(privacy, "_completed_dependency") as context:
                        context.get.return_value = metadata
                        record = logging.LogRecord(
                            "azure.ai.agentserver",
                            level,
                            "_foundry_logging_policy.py",
                            1,
                            privacy._STORAGE_RESPONSE,
                            (
                                "GET",
                                "***/storage/responses/id-canary",
                                status,
                                duration,
                                request_id,
                                "trace-canary",
                                "request-canary",
                                "apim-canary",
                                True,
                            ),
                            None,
                            "send",
                        )
                        self.assertEqual(privacy_filter.filter(record), expected)
                        if expected:
                            self.assertNotIn("canary", str(record.__dict__))

    def test_real_storage_pipeline_noise_reduction_keeps_spans_retries_and_latency(self):
        probe = r"""
import asyncio, json, logging, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from azure.ai.agentserver.responses.store._foundry_provider import FoundryStorageProvider
from azure.ai.agentserver.responses.store._foundry_settings import FoundryStorageSettings
from azure.core.pipeline.policies import AsyncBearerTokenCredentialPolicy
from azure.core.rest import HttpRequest
from azure.monitor.opentelemetry.exporter.export.trace._exporter import _convert_span_to_envelope
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from order_resolution_hosted.azure_core_tracing import (
    FoundryStorageLogPrivacyFilter, install_azure_core_tracing_privacy,
)
attempts = {}
class Server(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        attempts[path] = attempts.get(path, 0) + 1
        status = 503 if path.endswith("/retry") and attempts[path] == 1 else (
            404 if path.endswith("/missing") else 200)
        if path.endswith("/slow"): time.sleep(1.05)
        self.send_response(status); self.end_headers(); self.wfile.write(b"{}")
    def do_PUT(self): self.do_GET()
    def log_message(self, *_): pass
class Capture(logging.Handler):
    def __init__(self): super().__init__(); self.records = []
    def emit(self, record):
        if record.module == "_foundry_logging_policy" and record.funcName == "send":
            self.records.append((record.levelno, record.getMessage()))
class Credential:
    async def get_token(self, *_a, **_k): raise AssertionError("no credential requests")
async def no_auth(*_a, **_k): pass
server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
thread = threading.Thread(target=server.serve_forever); thread.start()
provider = TracerProvider(); trace.set_tracer_provider(provider)
exporter = InMemorySpanExporter(); provider.add_span_processor(SimpleSpanProcessor(exporter))
endpoint = f"http://127.0.0.1:{server.server_port}/api/projects/project-canary"
install_azure_core_tracing_privacy(
    allowed_hosts=("127.0.0.1",), foundry_project_endpoint=endpoint)
logger = logging.getLogger("azure.ai.agentserver"); logger.setLevel(logging.INFO)
capture = Capture(); logger.addHandler(capture); logger.propagate = False
if sys.argv[1] == "candidate": logger.addFilter(FoundryStorageLogPrivacyFilter())
async def run():
    client = FoundryStorageProvider(
        Credential(), FoundryStorageSettings(storage_base_url=endpoint + "/storage/"))
    try:
        with provider.get_tracer("semantic").start_as_current_span("workflow") as parent:
            for method, suffix in (
                ("GET", "responses/fast-a"), ("GET", "responses/fast-b"),
                ("GET", "responses/fast-c"), ("GET", "responses/retry"),
                ("GET", "responses/missing"), ("GET", "unknown/unclassified"),
                ("PUT", "responses/write"), ("GET", "responses/slow"),
            ):
                try:
                    await client._send_storage_request(HttpRequest(
                        method, endpoint + "/storage/" + suffix))
                except Exception:
                    if not suffix.endswith("/missing"): raise
            parent_id = parent.get_span_context().span_id
    finally: await client.aclose()
    return parent_id
try:
    with patch.object(AsyncBearerTokenCredentialPolicy, "on_request", no_auth):
        parent_id = asyncio.run(run())
    spans = [s for s in exporter.get_finished_spans() if s.kind == trace.SpanKind.CLIENT]
    print(json.dumps({
        "logs": len(capture.records),
        "warnings": sum(level >= logging.WARNING for level, _ in capture.records),
        "spans": len(spans),
        "retry_counts": [s.attributes.get("http.request.resend_count") for s in spans
                         if s.attributes.get("http.request.resend_count")],
        "slow_spans": sum(s.end_time-s.start_time >= 1000000000 for s in spans),
        "parents_preserved": all(s.parent.span_id == parent_id for s in spans),
        "classified_names_preserved": all(
            _convert_span_to_envelope(s).data.base_data.name != (
                s.attributes.get("http.request.method") or s.attributes.get("http.method")
            ) + " /"
            for s in spans if s.attributes.get("blueprint.dependency.operation")),
        "private_spans": any("canary" in s.to_json() for s in spans),
        "private": any("canary" in text for _, text in capture.records),
    }))
finally:
    server.shutdown(); server.server_close(); thread.join(); provider.shutdown()
"""
        results = []
        for mode in ("baseline", "candidate"):
            result = subprocess.run(
                [sys.executable, "-c", probe, mode],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            results.append(json.loads(result.stdout))
        baseline, candidate = results
        self.assertEqual(baseline["logs"], 9)
        self.assertEqual(candidate["logs"], 6)
        self.assertEqual(candidate["warnings"], baseline["warnings"])
        self.assertEqual(candidate["spans"], baseline["spans"])
        self.assertEqual(candidate["spans"], 9)
        self.assertEqual(candidate["retry_counts"], [1])
        self.assertEqual(candidate["slow_spans"], 1)
        self.assertTrue(candidate["parents_preserved"])
        self.assertTrue(candidate["classified_names_preserved"])
        self.assertFalse(candidate["private_spans"])
        self.assertFalse(candidate["private"])

    def test_real_exporter_uses_truthful_sanitized_route_template(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from azure.core.tracing import SpanKind as AzureSpanKind
        from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter
        from azure.monitor.opentelemetry.exporter.export._base import ExportResult
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExportResult
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
        from opentelemetry.trace import SpanKind, StatusCode
        import order_resolution_hosted.azure_core_tracing as privacy

        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        self.addCleanup(provider.shutdown)
        endpoint = "https://foundry.example.test/api/projects/project-canary"
        hosts = frozenset({"foundry.example.test"})
        scope = privacy._make_foundry_dependency_scope(endpoint, hosts)
        route = "/api/projects/{project_id}/storage/state_stores/{store_id}/items/{item_id}"
        with (
            patch.object(privacy, "_allowed_hosts", hosts),
            patch.object(privacy, "_foundry_dependency_scope", scope),
            provider.get_tracer("test").start_as_current_span("GET", kind=SpanKind.CLIENT) as span,
        ):
            wrapped = privacy.PrivacyAzureSpan(span=span, name="GET", kind=AzureSpanKind.CLIENT)
            request = SimpleNamespace(
                method="GET",
                url=f"{endpoint}/storage/state_stores/store-canary/items/key-canary?token=query-canary",
            )
            wrapped.set_http_attributes(request, SimpleNamespace(status_code=404))
            # The pinned DistributedTracingPolicy writes http.url again afterwards.
            wrapped.add_attribute("http.url", request.url)
            wrapped.add_attribute("http.request.resend_count", 2)
        result = exporter.get_finished_spans()[-1]
        with patch.dict(
            os.environ,
            {
                "APPLICATIONINSIGHTS_STATSBEAT_DISABLED_ALL": "true",
                "APPLICATIONINSIGHTS_SDKSTATS_DISABLED": "true",
            },
        ):
            azure_exporter = AzureMonitorTraceExporter(
                connection_string="InstrumentationKey=01234567-89ab-cdef-0123-456789abcdef",
                disable_offline_storage=True,
                tracer_provider=provider,
            )
        self.addCleanup(azure_exporter.shutdown)
        with patch.object(azure_exporter, "_transmit", return_value=ExportResult.SUCCESS) as send:
            self.assertEqual(azure_exporter.export((result,)), SpanExportResult.SUCCESS)
        envelope = next(
            item for item in send.call_args.args[0] if item.data.base_type == "RemoteDependencyData"
        )
        self.assertEqual(result.name, "GET foundry.storage.state_item")
        self.assertEqual(envelope.data.base_data.name, f"GET {route}")
        self.assertEqual(envelope.data.base_data.data, route)
        self.assertFalse(envelope.data.base_data.success)
        self.assertEqual(result.attributes["http.route"], route)
        self.assertEqual(result.attributes["http.request.resend_count"], 2)
        self.assertEqual(result.status.status_code, StatusCode.ERROR)
        self.assertEqual(envelope.data.base_data.result_code, "404")
        self.assertNotIn("canary", str(envelope))

    def run_probe(self, mode, probe=_PROBE):
        environment = os.environ.copy()
        for name in (
            "APPLICATIONINSIGHTS_CONNECTION_STRING",
            "OTEL_EXPORTER_OTLP_ENDPOINT",
            "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT",
            "OTEL_EXPORTER_OTLP_METRICS_ENDPOINT",
            "OTEL_EXPORTER_OTLP_LOGS_ENDPOINT",
            "AZURE_SDK_TRACING_IMPLEMENTATION",
            "AZURE_TRACING_ENABLED",
        ):
            environment.pop(name, None)
        result = subprocess.run(
            [sys.executable, "-c", probe, mode],
            env=environment,
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_pinned_storage_optional_and_required_lookups_share_http_shape(self):
        import asyncio
        from types import SimpleNamespace
        from unittest.mock import patch

        from agent_framework import WorkflowCheckpointException
        from agent_framework_foundry_hosting import FoundryCheckpointStore
        from azure.ai.agentserver.core.storage import FoundryStateStore, FoundryStorageNotFoundError

        from order_resolution_hosted import azure_core_tracing as privacy

        endpoint = "https://foundry.example.test/api/projects/private-project"
        hosts = frozenset({"foundry.example.test"})
        scope = privacy._make_foundry_dependency_scope(endpoint, hosts)
        requests = []

        async def send(_, request):
            route, operation, _ = privacy._classify_dependency(
                request.url, request.method, hosts, scope
            )
            requests.append((request.method, route, operation))
            if request.method == "POST":
                return SimpleNamespace(text=lambda: "{}")
            raise FoundryStorageNotFoundError("synthetic 404", status_code=404)

        async def run():
            arguments = ("private-store", object(), endpoint)
            async with await FoundryStateStore.get_or_create(*arguments) as store:
                with self.assertRaises(FoundryStorageNotFoundError):
                    await store.get()
                self.assertIsNone(await store.get_item("private-key"))
            checkpoint = FoundryCheckpointStore("private-context", SimpleNamespace(call_id=None))
            with patch.object(checkpoint, "_get_store", return_value=FoundryStateStore(*arguments)):
                with self.assertRaises(WorkflowCheckpointException):
                    await checkpoint.load("private-key")

        with (
            patch.dict(os.environ, {"FOUNDRY_HOSTING_ENVIRONMENT": "synthetic"}),
            patch.object(FoundryStateStore, "_send_storage_request", new=send),
        ):
            asyncio.run(run())
        self.assertEqual([method for method, *_ in requests], ["GET", "POST", "GET", "GET", "GET"])
        self.assertEqual(requests[0], requests[2])
        self.assertEqual(requests[3], requests[4])
        for method, _, operation in (requests[0], requests[3]):
            self.assertEqual(privacy._not_found_kind(method, operation), "lookup-intent-unresolved")

    def test_dependency_routes_preserve_status_and_parent_without_origin(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from azure.core.tracing import SpanKind as AzureSpanKind
        from azure.monitor.opentelemetry.exporter.export.trace._exporter import (
            _convert_span_to_envelope,
        )
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
        from opentelemetry.trace import SpanKind, StatusCode

        import order_resolution_hosted.azure_core_tracing as privacy

        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        self.addCleanup(provider.shutdown)
        hosts = frozenset({"foundry.example.test"})
        scope = privacy._make_foundry_dependency_scope(
            "https://foundry.example.test/api/projects/project-canary", hosts
        )
        for endpoint in (
            "https://untrusted.example.test/project",
            "https://user:password@foundry.example.test/project",
            "https://foundry.example.test/project?token=private",
        ):
            with self.subTest(endpoint=endpoint), self.assertRaises(ValueError):
                privacy._make_foundry_dependency_scope(endpoint, hosts)
        base = "https://foundry.example.test/api/projects/project-canary/storage"
        cases = (
            (f"{base}/state_stores/store-canary?query=query-canary", "foundry.storage.state_store"),
            (
                f"{base}/state_stores/store-canary/items/key-canary?query=query-canary",
                "foundry.storage.state_item",
            ),
            (
                f"{base}/state_stores/store-canary/items:keys?query=query-canary",
                "foundry.storage.state_item_list",
            ),
            (
                "https://foundry.example.test/api/projects/project-canary/tasks/task-canary"
                "?query=query-canary",
                "foundry.task.item",
            ),
            (
                "https://foundry.example.test/api/projects/project-canary/tasks?query=query-canary",
                "foundry.task.collection",
            ),
            ("https://foundry.example.test/other/storage/state_stores/store-canary", None),
            ("https://untrusted.example.test/storage/state_stores/store-canary", None),
            (f"{base}/responses/response-canary", "foundry.storage.responses"),
            (f"{base}/responses/response-canary/unrecognized", None),
            (f"{base}/state_stores/store-canary/items/key-canary/unrecognized", None),
            (
                "https://foundry.example.test/msi/token?secret=query-canary",
                "identity.managed_token",
            ),
        )
        tracer = provider.get_tracer("test")
        with (
            patch.object(privacy, "_allowed_hosts", hosts),
            patch.object(privacy, "_foundry_dependency_scope", scope),
            tracer.start_as_current_span("parent") as parent,
        ):
            parent_id = parent.get_span_context().span_id
            for url, _ in cases:
                with tracer.start_as_current_span("GET", kind=SpanKind.CLIENT) as span:
                    wrapped = privacy.PrivacyAzureSpan(
                        span=span, name="GET", kind=AzureSpanKind.CLIENT
                    )
                    wrapped.set_http_attributes(
                        SimpleNamespace(method="GET", url=url),
                        SimpleNamespace(status_code=404),
                    )

        spans = [span for span in exporter.get_finished_spans() if span.kind == SpanKind.CLIENT]
        self.assertEqual(len(spans), len(cases))
        for span, (url, expected) in zip(spans, cases):
            envelope = _convert_span_to_envelope(span)
            self.assertEqual(span.parent.span_id, parent_id)
            self.assertEqual(span.status.status_code, StatusCode.ERROR)
            self.assertEqual(envelope.data.base_data.result_code, "404")
            self.assertEqual(span.attributes.get("blueprint.dependency.operation"), expected)
            self.assertEqual(span.attributes["blueprint.dependency.producer"], "azure-core")
            self.assertEqual(
                span.attributes.get("blueprint.dependency.service"),
                "managed-identity"
                if expected == "identity.managed_token"
                else "foundry"
                if expected
                else None,
            )
            self.assertEqual(
                envelope.data.base_data.properties.get("blueprint.dependency.operation"), expected
            )
            route = span.attributes["url.full"]
            self.assertEqual(envelope.data.base_data.data, route)
            self.assertEqual(envelope.data.base_data.name, f"GET {route}")
            self.assertFalse(envelope.data.base_data.success)
            if expected == "identity.managed_token":
                self.assertEqual(route, "/msi/token")
                self.assertEqual(
                    span.attributes["blueprint.dependency.not_found"], "managed-identity-token-404"
                )
            elif expected in ("foundry.storage.state_store", "foundry.storage.state_item"):
                self.assertEqual(
                    span.attributes["blueprint.dependency.not_found"], "lookup-intent-unresolved"
                )
            elif expected is None:
                self.assertEqual(route, "/dependency.unknown")
                self.assertNotIn("http.route", span.attributes)
            for canary in (
                "project-canary",
                "store-canary",
                "key-canary",
                "task-canary",
                "query-canary",
                "response-canary",
            ):
                self.assertNotIn(canary, str(envelope))

    def test_storage_log_filter_preserves_diagnostics_and_scope(self):
        import logging
        from unittest.mock import patch

        from azure.ai.agentserver.responses.store import _foundry_logging_policy
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.trace import NonRecordingSpan, SpanContext, TraceFlags
        from order_resolution_hosted.azure_core_tracing import (
            FoundryStorageLogPrivacyFilter,
            install_foundry_storage_log_privacy,
        )

        privacy_filter = FoundryStorageLogPrivacyFilter()
        logger = logging.getLogger("azure.ai.agentserver")
        previous_filters = list(logger.filters)
        with patch("order_resolution_hosted.azure_core_tracing.version", return_value="9.0.0"):
            with self.assertRaisesRegex(RuntimeError, "reviewed AgentServer version"):
                install_foundry_storage_log_privacy()
        with patch.object(_foundry_logging_policy, "logger", logging.getLogger("different-logger")):
            with self.assertRaisesRegex(RuntimeError, "does not match"):
                install_foundry_storage_log_privacy()
        self.assertEqual(logger.filters, previous_filters)
        client_id = "7636e46c-5784-4c81-a557-c071b6ae3240"
        request_id = "87654321-4321-4321-4321-cba987654321"
        traceparent = "00-1234567890abcdef1234567890abcdef-1234567890abcdef-01"
        response_template = (
            "Foundry storage %s %s -> %d (%.1fms, "
            "x-ms-client-request-id=%s, traceparent=%s, "
            "x-request-id=%s, apim-request-id=%s, has_call_id=%s)"
        )
        provider = TracerProvider()
        try:
            with provider.get_tracer("test").start_as_current_span("parent") as parent:
                context = parent.get_span_context()
                for level, status, duration, expected_status, expected_duration in (
                    (logging.INFO, 200, 12.5, "200", "12.5"),
                    (logging.WARNING, 404, 12.5, "404", "12.5"),
                    (logging.ERROR, None, float("nan"), "unknown", "unknown"),
                    (logging.ERROR, 600, -1.0, "unknown", "unknown"),
                    (logging.ERROR, False, True, "unknown", "unknown"),
                ):
                    record = logging.LogRecord(
                        "azure.ai.agentserver",
                        level,
                        "_foundry_logging_policy.py",
                        1,
                        response_template,
                        (
                            "GET",
                            "***/storage/responses/private-path-canary?api-version=query-canary",
                            status,
                            duration,
                            client_id,
                            traceparent,
                            request_id,
                            client_id,
                            True,
                        ),
                        None,
                        "send",
                    )
                    record.private_extra = "private-extra-canary"
                    self.assertTrue(privacy_filter.filter(record))
                    text = record.getMessage()
                    self.assertEqual(record.levelno, level)
                    self.assertIn("GET storage.responses", text)
                    self.assertIn(f"status={expected_status}", text)
                    self.assertIn(f"duration_ms={expected_duration}", text)
                    self.assertIn(f"trace_id={context.trace_id:032x}", text)
                    self.assertIn(f"span_id={context.span_id:016x}", text)
                    self.assertNotIn(client_id, text)
                    self.assertNotIn(traceparent, text)
                    self.assertNotIn(request_id, text)
                    self.assertNotIn("canary", text)
                    self.assertFalse(hasattr(record, "private_extra"))
        finally:
            provider.shutdown()

        remote = SpanContext(
            trace_id=int("1234567890abcdef1234567890abcdef", 16),
            span_id=int("1234567890abcdef", 16),
            is_remote=True,
            trace_flags=TraceFlags(1),
        )
        remote_record = logging.LogRecord(
            "azure.ai.agentserver",
            logging.INFO,
            "_foundry_logging_policy.py",
            1,
            response_template,
            (
                "GET",
                "***/storage/responses/id",
                200,
                1.0,
                client_id,
                traceparent,
                request_id,
                client_id,
                True,
            ),
            None,
            "send",
        )
        with trace.use_span(NonRecordingSpan(remote), end_on_exit=False):
            self.assertTrue(privacy_filter.filter(remote_record))
        self.assertIn("trace_id=unavailable, span_id=unavailable", remote_record.getMessage())
        self.assertNotIn(traceparent, remote_record.getMessage())

        other = logging.LogRecord(
            "azure.ai.agentserver",
            logging.ERROR,
            "other.py",
            1,
            "unrelated event %s",
            ("preserved",),
            None,
            "send",
        )
        self.assertTrue(privacy_filter.filter(other))
        self.assertEqual(other.getMessage(), "unrelated event preserved")
        child = logging.LogRecord(
            "azure.ai.agentserver.child",
            logging.ERROR,
            "_foundry_logging_policy.py",
            1,
            "unrelated event %s",
            ("preserved",),
            None,
            "send",
        )
        self.assertTrue(privacy_filter.filter(child))
        self.assertEqual(child.getMessage(), "unrelated event preserved")

        try:
            raise ValueError("https://private-canary/path?token=private-canary")
        except ValueError:
            changed_shape = logging.LogRecord(
                "azure.ai.agentserver",
                logging.ERROR,
                "_foundry_logging_policy.py",
                1,
                "new SDK format %s",
                ("private-canary",),
                sys.exc_info(),
                "send",
            )
        changed_shape.stack_info = "private-canary"
        changed_shape.extra_private = "private-canary"
        self.assertTrue(privacy_filter.filter(changed_shape))
        self.assertEqual(changed_shape.levelno, logging.ERROR)
        self.assertIn("unsupported format", changed_shape.getMessage())
        self.assertIn("error.type=ValueError", changed_shape.getMessage())
        self.assertNotIn("private-canary", logging.Formatter().format(changed_shape))
        self.assertIsNone(changed_shape.exc_info)
        self.assertIsNone(changed_shape.stack_info)
        self.assertFalse(hasattr(changed_shape, "extra_private"))

    def test_foundry_storage_privacy_and_failures_against_baseline(self):
        baseline = self.run_probe("baseline")
        protected = self.run_probe("privacy")

        self.assertTrue(any(span["canary"] for span in baseline["clients"]))
        self.assertTrue(any(span["description"] for span in baseline["clients"]))
        self.assertEqual(len(protected["clients"]), len(baseline["clients"]))
        self.assertGreaterEqual(len(protected["clients"]), 3)
        self.assertFalse(
            any(span["canary"] or span["description"] for span in protected["clients"])
        )
        self.assertFalse(protected["all_spans_canary"])
        self.assertFalse(protected["sentinel_host_canary"])
        self.assertFalse(protected["trusted_canary"])
        self.assertEqual(protected["trusted_attributes"]["url.full"], "/dependency.unknown")
        self.assertNotIn("server.address", protected["trusted_attributes"])
        self.assertEqual(protected["trusted_attributes"]["az.namespace"], "Microsoft.Storage")
        self.assertEqual(protected["trusted_attributes"]["http.request.method"], "GET")
        self.assertEqual(protected["trusted_attributes"]["http.response.status_code"], 503)
        self.assertEqual(protected["trusted_attributes"]["network.protocol.version"], "2")
        self.assertEqual(protected["unrelated_name"], "send message")
        self.assertEqual(protected["unrelated_attributes"]["az.namespace"], "Microsoft.ServiceBus")
        self.assertEqual(protected["unrelated_attributes"]["messaging.system"], "servicebus")
        self.assertEqual(protected["unrelated_attributes"]["custom.measure"], 42)
        self.assertNotIn("server.address", protected["unrelated_attributes"])
        self.assertEqual(
            protected["unrelated_error"],
            {
                "name": "send message",
                "status": "ERROR",
                "description": "ValueError",
                "error_type": "ValueError",
                "events": [{"name": "exception", "attributes": {"exception.type": "ValueError"}}],
                "canary": False,
            },
        )
        self.assertEqual(
            protected["non_http_sdk_error"],
            {
                "name": "read entity",
                "status": "ERROR",
                "description": "ResourceNotFoundError",
                "error_type": "ResourceNotFoundError",
                "events": [
                    {"name": "exception", "attributes": {"exception.type": "ResourceNotFoundError"}}
                ],
                "canary": False,
            },
        )
        self.assertEqual(
            protected["http_error"],
            {
                "status": "ERROR",
                "error_type": "ValueError",
                "events": [{"name": "exception", "attributes": {"exception.type": "ValueError"}}],
                "event_envelope_count": 1,
                "event_envelope_has_type": True,
                "canary": False,
            },
        )
        self.assertTrue(
            all(span["target"] == "/dependency.unknown" for span in protected["clients"])
        )
        self.assertTrue(all(span["parent"] for span in protected["clients"]))
        self.assertTrue(protected["workflow_parent"])
        self.assertTrue(protected["traceparent_matches"])
        self.assertGreater(protected["workflow_spans"], 0)
        self.assertEqual(protected["results"], baseline["results"])
        self.assertEqual(protected["results"][0], "success")
        self.assertEqual(protected["results"][-1], "ServiceRequestError")
        self.assertTrue(
            any(
                span["http_status"] == 404
                and span["status"] == "ERROR"
                and span["error_type"] == "404"
                for span in protected["clients"]
            )
        )
        self.assertTrue(
            any(
                span["http_status"] is None
                and span["status"] == "ERROR"
                and span["error_type"] == "ServiceRequestError"
                for span in protected["clients"]
            )
        )
        self.assertIn("privacy.sentinel", protected["metric_names"])
        self.assertEqual(protected["metric_names"], baseline["metric_names"])
        self.assertEqual(protected["sentinel_values"], [1])
        self.assertEqual(protected["sentinel_values"], baseline["sentinel_values"])
        self.assertEqual(protected["azure_metrics"], baseline["azure_metrics"])
        self.assertFalse(protected["metric_canary"])
        self.assertEqual(
            [record["level"] for record in protected["storage_logs"]],
            [record["level"] for record in baseline["storage_logs"]],
        )
        self.assertTrue(any(record["canary"] for record in baseline["storage_logs"]))
        self.assertFalse(any(record["canary"] for record in protected["storage_logs"]))
        self.assertEqual(baseline["console_canaries"], [True, True, True])
        self.assertEqual(baseline["export_canaries"], [True, True, True])
        self.assertEqual(protected["console_canaries"], [False, False, False])
        self.assertEqual(protected["export_canaries"], [False, False, False])
        self.assertEqual(protected["export_levels"], baseline["export_levels"])
        self.assertTrue(
            any(
                record["level"] == "INFO" and "storage (status=200" in record["message"]
                for record in protected["storage_logs"]
                if record["message"]
            )
        )
        self.assertTrue(
            any(
                record["level"] == "WARNING" and "storage (status=404" in record["message"]
                for record in protected["storage_logs"]
                if record["message"]
            )
        )

    def test_sync_azure_core_success_and_failures(self):
        result = self.run_probe("privacy", _SYNC_PROBE)
        self.assertEqual(
            result["statuses"],
            [
                [200, None, "UNSET"],
                [404, "404", "ERROR"],
                [404, "404", "ERROR"],
                [503, "503", "ERROR"],
                [None, "ServiceRequestError", "ERROR"],
            ],
        )
        self.assertEqual(
            result["labels"],
            [None, "foundry.storage.state_item", "foundry.task.item", None, None],
        )
        self.assertFalse(result["canary"])
        self.assertTrue(result["parents"])
        self.assertTrue(result["traceparent_matches"])

    def test_foundry_storage_respects_sdk_tracing_setting(self):
        for mode in ("unset", "true", "false"):
            with self.subTest(mode=mode):
                result = self.run_probe(mode, _TRACING_SETTING_PROBE)
                self.assertEqual(result["initial_enabled"], mode == "true")
                self.assertEqual(result["after_enabled"], mode != "false")
                self.assertEqual(result["status"], 200)
                self.assertTrue(result["propagated"])
                self.assertEqual(
                    [attempt["kind"] for attempt in result["attempts"]].count("success"), 1
                )
                self.assertEqual(
                    [attempt["kind"] for attempt in result["attempts"]].count("failure"), 4
                )
                normal = [
                    span
                    for span in result["clients"]
                    if span["parent"] == result["parents"]["parent"]
                ]
                if mode == "false":
                    self.assertEqual(normal, [])
                    self.assertEqual(len(result["clients"]), 1)
                    self.assertTrue(
                        all(
                            attempt["traceparent"] is None
                            for attempt in result["attempts"]
                            if attempt["kind"] != "override"
                        )
                    )
                    overrides = [
                        span
                        for span in result["clients"]
                        if span["parent"] == result["parents"]["override-parent"]
                    ]
                    self.assertEqual(len(overrides), 1)
                    header = next(
                        attempt["traceparent"]
                        for attempt in result["attempts"]
                        if attempt["kind"] == "override"
                    )
                    self.assertIn(overrides[0]["trace_id"], header)
                    self.assertIn(overrides[0]["span_id"], header)
                    self.assertEqual(overrides[0]["status"], "UNSET")
                    self.assertEqual(overrides[0]["http_status"], 200)
                else:
                    self.assertEqual(len(result["clients"]), 5)
                    self.assertEqual(len(normal), 5)
                    self.assertEqual(
                        [span["status"] for span in normal],
                        ["UNSET", "ERROR", "ERROR", "ERROR", "ERROR"],
                    )
                    self.assertEqual(normal[0]["http_status"], 200)
                    self.assertTrue(
                        all(
                            span["error_type"] == "ServiceRequestError"
                            and span["http_status"] is None
                            for span in normal[1:]
                        )
                    )
                    for attempt, span in zip(result["attempts"], normal):
                        self.assertIn(span["trace_id"], attempt["traceparent"])
                        self.assertIn(span["span_id"], attempt["traceparent"])
                self.assertFalse(any(span["canary"] for span in result["clients"]))

    def test_actual_agentserver_startup_installs_before_storage(self):
        result = self.run_probe("privacy", _STARTUP_PROBE)
        self.assertEqual(
            result["events"],
            ["provider-created", "observability-start", "controls-installed", "storage-send"],
        )
        self.assertEqual(result["status"], 200)
        self.assertEqual(result["client_count"], 1)
        self.assertEqual(result["host"], "127.0.0.1")
        self.assertEqual(result["target"], "/dependency.unknown")
        self.assertTrue(result["parent"])
        self.assertTrue(result["runtime_failure_swallowed"])
        self.assertTrue(result["value_failure_propagated"])

    def test_uncaught_failure_parent_spans_and_propagation(self):
        result = self.run_probe("privacy", _UNCAUGHT_PROBE)
        self.assertTrue(any(item[0] == "ServiceRequestError" for item in result["exceptions"]))
        self.assertTrue(any(item[1] and item[2] and item[3] for item in result["exceptions"]))
        self.assertTrue(any(span["kind"] == "CLIENT" for span in result["spans"]))
        self.assertTrue(
            any(span["scope"].startswith("agent_framework") for span in result["spans"])
        )
        self.assertTrue(any(span["name"] == "invoke_agent" for span in result["spans"]))
        self.assertFalse(any(span["canary"] for span in result["spans"]))
        spans = {span["id"]: span for span in result["spans"]}
        anchor = next(span for span in result["spans"] if span["name"] == "invoke_agent")
        clients = [span for span in result["spans"] if span["kind"] == "CLIENT"]
        self.assertEqual(anchor["status"], "ERROR")
        for client in clients:
            self.assertEqual(client["status"], "ERROR")
            self.assertEqual(client["error_type"], "ServiceRequestError")
            parent = spans.get(client["parent_id"])
            self.assertIsNotNone(parent)
            self.assertTrue(parent["scope"].startswith("agent_framework"))
            while parent and parent["id"] != anchor["id"]:
                parent = spans.get(parent["parent_id"])
            self.assertIsNotNone(parent)

    def test_uncaught_failure_logs_are_private(self):
        baseline = self.run_probe("baseline", _UNCAUGHT_PROBE)
        result = self.run_probe("privacy", _UNCAUGHT_PROBE)
        self.assertEqual(len(baseline["storage_records"]), 4)
        self.assertEqual(len(baseline["local_leaks"]), 4)
        self.assertEqual(len(baseline["otel_leaks"]), 4)
        self.assertEqual(baseline["console_canaries"], [True, True, True])
        self.assertEqual(baseline["export_canaries"], [True, True, True])
        for record in baseline["storage_records"]:
            self.assertEqual(record["function"], "send")
            self.assertEqual(record["level"], "ERROR")
            self.assertEqual(record["arg_types"], ["str", "str", "float", "str", "str"])
            self.assertEqual(record["exception_type"], "ServiceRequestError")
            self.assertTrue(record["message_path_canary"])
            self.assertFalse(record["message_query_canary"])
            self.assertTrue(record["message_header_canary"])
            self.assertTrue(record["formatted_query_canary"])
        self.assertFalse(
            result["local_leaks"] or result["otel_leaks"],
            {"local": result["local_leaks"], "otel": result["otel_leaks"]},
        )
        self.assertEqual(result["console_canaries"], [False, False, False])
        self.assertEqual(result["export_canaries"], [False, False, False])
        self.assertEqual(len(result["storage_records"]), 4)
        self.assertEqual(len(result["otel_storage"]), 4)
        self.assertEqual(result["privacy_filter_count"], 1)
        for record in result["storage_records"]:
            self.assertEqual(record["level"], "ERROR")
            self.assertIsNone(record["exception_type"])
            self.assertIn("GET storage.responses transport failure", record["safe_message"])
            self.assertIn("error.type=ServiceRequestError", record["safe_message"])
        anchor = next(span for span in result["spans"] if span["name"] == "invoke_agent")
        for record, local in zip(result["otel_storage"], result["storage_records"]):
            self.assertEqual(record["severity"], "ERROR")
            self.assertEqual(record["trace_id"], anchor["trace_id"])
            self.assertTrue(record["span_id"])
            self.assertIn(f"trace_id={record['trace_id']:032x}", local["safe_message"])
            self.assertIn(f"span_id={record['span_id']:016x}", local["safe_message"])


if __name__ == "__main__":
    unittest.main()
