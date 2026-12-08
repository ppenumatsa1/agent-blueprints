import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

import httpx
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, StatusCode

from order_resolution_hosted.httpx_tracing import HttpxPrivacyTracerProvider


_BOOTSTRAP_PROBE = r"""
import asyncio
import inspect
import json
import logging
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from uuid import UUID

import httpcore
import httpx
import microsoft.opentelemetry as distro
from httpcore._backends.anyio import AnyIOBackend
from httpcore._backends.sync import SyncBackend
from opentelemetry import trace
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode
from azure.monitor.opentelemetry.exporter.export.trace._exporter import (
    _convert_span_events_to_envelopes,
    _convert_span_to_envelope,
)

from app.order_resolution.workflow import build_order_resolution_workflow
from order_resolution_hosted import host
from order_resolution_hosted.application import CallerContext
from order_resolution_hosted.business import AmbiguousBusinessOperation, HttpHostedBusinessStore
from order_resolution_hosted.httpx_tracing import HttpxPrivacyTracerProvider
from order_resolution_hosted.observability import InvokeAgentSpanHook

mode = sys.argv[1]
path_canary = "4e4329ec-a063-472e-9018-325f26dc049a"
query_canary = "synthetic-query-canary"
host_canary = "synthetic-host-canary.invalid"
failure_host = "synthetic-failure.invalid"
os.environ["NO_PROXY"] = "*"

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.headers_seen.append(self.headers.get("traceparent"))
        self.send_response(503 if self.path.startswith("/status") else 200)
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *_args):
        pass

server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
server.headers_seen = []
thread = threading.Thread(target=server.serve_forever)
thread.start()
url = f"http://{host_canary}:{server.server_port}/{path_canary}?q={query_canary}"
sync_connect = SyncBackend.connect_tcp
async_connect = AnyIOBackend.connect_tcp
fail_callback = False

def fail_url():
    return f"synthetic transport failure for {url}"

def connect(self, host, port, *args, **kwargs):
    if host == failure_host or (host == "127.0.0.1" and fail_callback):
        raise httpcore.ConnectError(fail_url())
    return sync_connect(self, "127.0.0.1", port, *args, **kwargs)

async def connect_async(self, host, port, *args, **kwargs):
    if host == failure_host:
        raise httpcore.ConnectError(fail_url())
    return await async_connect(self, "127.0.0.1", port, *args, **kwargs)

async def async_get(target):
    async with httpx.AsyncClient(trust_env=False) as client:
        return await client.get(target)

def sync_get(target):
    with httpx.Client(trust_env=False) as client:
        return client.get(target)

class Token:
    def authorization_header(self):
        return "Bearer synthetic"

class TrackingProvider(HttpxPrivacyTracerProvider):
    def __init__(self):
        super().__init__()
        self.calls = 0

    def get_tracer(self, *args, **kwargs):
        result = super().get_tracer(*args, **kwargs)
        self.calls += 1
        return result

class BaselineProvider(TrackingProvider):
    def get_tracer(self, *args, **kwargs):
        super().get_tracer(*args, **kwargs)
        return trace.get_tracer_provider().get_tracer(*args, **kwargs)

provider = TrackingProvider() if mode == "candidate" else BaselineProvider()
try:
    provider.assert_installed()
    raise AssertionError("an unused provider was accepted")
except ValueError:
    pass
try:
    provider.get_tracer("opentelemetry.instrumentation.httpx")
    raise AssertionError("an uninitialized global provider was accepted")
except RuntimeError:
    pass

exporter = InMemorySpanExporter()
reader = InMemoryMetricReader()
real_setup = distro.use_microsoft_opentelemetry
implementation = inspect.getmodule(real_setup)

def capture_setup(**kwargs):
    kwargs["span_processors"].append(SimpleSpanProcessor(exporter))
    kwargs["metric_readers"].append(reader)
    return real_setup(**kwargs)

try:
    with (
        patch.object(host, "HttpxPrivacyTracerProvider", return_value=provider),
        patch.object(distro, "use_microsoft_opentelemetry", side_effect=capture_setup),
        patch.object(implementation, "_append_console_components"),
        patch.object(implementation, "_append_otlp_components"),
        patch.object(SyncBackend, "connect_tcp", connect),
        patch.object(AnyIOBackend, "connect_tcp", connect_async),
    ):
        logging.disable(logging.CRITICAL)
        host._configure_host_observability()
        assert provider.calls == 1
        provider.assert_installed()
        tracer = trace.get_tracer("test.parent")
        success_parents = []
        failure_parents = []
        for request in (sync_get, lambda target: asyncio.run(async_get(target))):
            with tracer.start_as_current_span("success-parent") as parent:
                success_parents.append(parent.get_span_context().span_id)
                assert request(url).status_code == 200
            try:
                with tracer.start_as_current_span("ordinary-parent") as parent:
                    failure_parents.append(parent.get_span_context().span_id)
                    request(f"http://{failure_host}/{path_canary}?q={query_canary}")
            except httpx.ConnectError as error:
                assert url in str(error)
                assert isinstance(error.__cause__, httpcore.ConnectError)
            else:
                raise AssertionError("the transport exception was swallowed")

        with tracer.start_as_current_span("status-parent"):
            assert asyncio.run(
                async_get(f"http://{host_canary}:{server.server_port}/status")
            ).status_code == 503

        callback = HttpHostedBusinessStore(
            f"http://127.0.0.1:{server.server_port}", Token()
        )
        fail_callback = True
        with tracer.start_as_current_span("callback-parent"):
            for operation in (None, "synthetic-operation"):
                try:
                    callback._request_json(
                        "POST", f"/cases/{path_canary}/read",
                        payload={}, operation_id=operation,
                    )
                except (RuntimeError, AmbiguousBusinessOperation) as error:
                    assert query_canary not in str(error)
                    assert error.__suppress_context__
                else:
                    raise AssertionError("the callback failure was swallowed")

            bound = callback.for_binding(
                CallerContext("synthetic-user", "synthetic-session", "synthetic-call"),
                "synthetic-conversation", "requester",
            )
            anchor = InvokeAgentSpanHook({})
            anchor.on_span_start("create_response", {})
            anchor_id = trace.get_current_span().get_span_context().span_id
            try:
                asyncio.run(
                    build_order_resolution_workflow(bound, object()).run(
                        {"case_id": path_canary, "conversation_id": "synthetic-conversation"}
                    )
                )
            except RuntimeError as error:
                assert query_canary not in str(error)
                anchor.on_span_end("create_response", {}, error)
            else:
                raise AssertionError("the workflow failure was swallowed")
        trace.get_tracer_provider().force_flush()

    spans = exporter.get_finished_spans()
    clients = [
        span for span in spans
        if span.instrumentation_scope.name == "opentelemetry.instrumentation.httpx"
    ]
    errors = [span for span in clients if span.status.status_code == StatusCode.ERROR]
    transport_errors = [span for span in errors if span.attributes.get("error.type") == "ConnectError"]
    assert len(clients) == 8
    assert len(transport_errors) == 5
    assert all(span.parent is not None for span in clients)
    assert {span.parent.span_id for span in clients} >= set(success_parents + failure_parents)
    successes = [span for span in clients if span.status.status_code != StatusCode.ERROR]
    assert len(successes) == 2
    assert all(
        any(f"{span.context.span_id:016x}" in header for header in server.headers_seen if header)
        for span in successes
    )
    status = next(span for span in errors if (
        span.attributes.get("http.response.status_code") or span.attributes.get("http.status_code")
    ) == 503)
    assert _convert_span_to_envelope(status).data.base_data.result_code == "503"
    callback_parent = next(span for span in spans if span.name == "callback-parent")
    assert query_canary not in callback_parent.to_json()
    anchor_span = next(span for span in spans if span.context.span_id == anchor_id)
    assert anchor_span.status.status_code == StatusCode.ERROR
    assert anchor_span.parent.span_id == callback_parent.context.span_id
    workflow_span = next(
        span for span in spans
        if span.instrumentation_scope.name == "agent_framework"
        and span.name.startswith("invoke_workflow")
    )
    assert workflow_span.status.status_code == StatusCode.ERROR
    assert workflow_span.parent.span_id == anchor_id
    assert query_canary not in workflow_span.to_json()
    triage_span = next(
        span for span in spans
        if span.instrumentation_scope.name == "agent_framework"
        and span.name == "executor.process triage"
    )
    assert triage_span.status.status_code == StatusCode.ERROR
    assert query_canary not in triage_span.to_json()
    workflow_errors = [
        span for span in transport_errors
        if span.parent is not None and span.parent.span_id == triage_span.context.span_id
    ]
    assert len(workflow_errors) == 1
    chain = (workflow_errors[0], triage_span, workflow_span, anchor_span, callback_parent)
    for child, parent in zip(chain, chain[1:]):
        assert child.parent is not None
        assert child.parent.span_id == parent.context.span_id
        assert child.context.trace_id == parent.context.trace_id
    assert callback_parent.parent is None
    parents = [span for span in spans if span.name == "ordinary-parent"]
    assert len(parents) == 2
    assert all(query_canary in span.to_json() for span in parents)

    for span in transport_errors:
        event_envelopes = _convert_span_events_to_envelopes(span)
        assert len(event_envelopes) == 1
        if mode == "candidate":
            assert span.attributes["http.url"].startswith("/")
            assert path_canary not in span.attributes["http.url"]
            assert host_canary not in span.to_json()
            assert span.status.description is None
            assert span.events[0].attributes == {"exception.type": "httpx.ConnectError"}
            assert query_canary not in span.to_json()
            assert query_canary not in str(event_envelopes)
        else:
            assert query_canary in span.status.description
            assert query_canary in str(event_envelopes)

    metric_data = reader.get_metrics_data()
    metrics = {
        metric.name: metric
        for resource in metric_data.resource_metrics
        for scope in resource.scope_metrics
        if scope.scope.name == "opentelemetry.instrumentation.httpx"
        for metric in scope.metrics
    }
    summary = {}
    for name in ("http.client.duration", "http.client.request.duration"):
        metric = metrics[name]
        points = metric.data.data_points
        assert sum(point.count for point in points) == 3
        assert host_canary not in str(points)
        summary[name] = sorted(
            (
                json.dumps({
                    key: "synthetic-port" if key in {"server.port", "net.peer.port"} else value
                    for key, value in point.attributes.items()
                }, sort_keys=True),
                point.count,
            )
            for point in points
        )
    if mode == "candidate":
        HTTPXClientInstrumentor().uninstrument()
        try:
            provider.assert_installed()
        except ValueError:
            pass
        else:
            raise AssertionError("an uninstalled HTTPX instrumentor was accepted")
    print(json.dumps({"metrics": summary, "client_errors": len(transport_errors)}))
finally:
    server.shutdown()
    server.server_close()
    thread.join()
"""

_STARTUP_FAILURE_PROBE = r"""
import inspect
import logging
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import httpx
import microsoft.opentelemetry as distro
from azure.ai.agentserver.core import AgentServerHost
from opentelemetry import trace
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from order_resolution_hosted import host
from order_resolution_hosted.httpx_tracing import HttpxPrivacyTracerProvider

class FailingProvider(HttpxPrivacyTracerProvider):
    calls = 0

    def get_tracer(self, *args, **kwargs):
        self.calls += 1
        raise RuntimeError("synthetic initialization failure")

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *_args):
        pass

mode = sys.argv[1]
provider = FailingProvider() if mode == "failure" else HttpxPrivacyTracerProvider()
instrumentor = HTTPXClientInstrumentor()
if mode == "already-instrumented":
    instrumentor.instrument()
    assert instrumentor.is_instrumented_by_opentelemetry
exporter = InMemorySpanExporter()
real_setup = distro.use_microsoft_opentelemetry
implementation = inspect.getmodule(real_setup)

def capture_setup(**kwargs):
    kwargs["span_processors"].append(SimpleSpanProcessor(exporter))
    return real_setup(**kwargs)

def guarded_setup(**kwargs):
    host._configure_host_observability(**kwargs)
    provider.assert_installed()

server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
thread = threading.Thread(target=server.serve_forever)
thread.start()
try:
    with (
        patch.object(host, "HttpxPrivacyTracerProvider", return_value=provider),
        patch.object(distro, "use_microsoft_opentelemetry", side_effect=capture_setup),
        patch.object(implementation, "_append_console_components"),
        patch.object(implementation, "_append_otlp_components"),
    ):
        logging.disable(logging.CRITICAL)
        try:
            AgentServerHost(configure_observability=guarded_setup)
        except ValueError as error:
            assert str(error) == "HTTPX privacy instrumentation is not installed."
        else:
            raise AssertionError("AgentServer continued without the privacy provider")
        if mode == "failure":
            assert provider.calls == 1
            assert not instrumentor.is_instrumented_by_opentelemetry
        else:
            assert instrumentor.is_instrumented_by_opentelemetry
        with httpx.Client(trust_env=False) as client:
            assert client.get(f"http://127.0.0.1:{server.server_port}/").status_code == 200
        trace.get_tracer_provider().force_flush()
    if mode == "failure":
        assert not any(
            span.instrumentation_scope.name == "opentelemetry.instrumentation.httpx"
            for span in exporter.get_finished_spans()
        )
finally:
    server.shutdown()
    server.server_close()
    thread.join()
"""


class HttpxTracingPrivacyTests(unittest.TestCase):
    def test_real_exporter_keeps_existing_hosted_callback_template(self):
        from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter
        from azure.monitor.opentelemetry.exporter.export._base import ExportResult
        from opentelemetry.sdk.trace.export import SpanExportResult

        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        self.addCleanup(provider.shutdown)
        case_id = "4e4329ec-a063-472e-9018-325f26dc049a"
        request = httpx.Request(
            "POST",
            f"https://api.example.test/api/internal/hosted/v1/cases/{case_id}/read?key=query-canary",
        )
        tracer = HttpxPrivacyTracerProvider(provider).get_tracer(
            "opentelemetry.instrumentation.httpx"
        )
        with tracer.start_as_current_span(
            "POST",
            kind=SpanKind.CLIENT,
            attributes={"http.method": "POST", "http.url": str(request.url)},
        ) as span:
            span.set_attribute("http.status_code", 403)
            span.set_status(StatusCode.ERROR)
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
            self.assertEqual(
                azure_exporter.export(exporter.get_finished_spans()), SpanExportResult.SUCCESS
            )
        envelope = next(
            item for item in send.call_args.args[0] if item.data.base_type == "RemoteDependencyData"
        )
        self.assertEqual(
            envelope.data.base_data.name,
            "POST /api/internal/hosted/v1/cases/{case_id}/read",
        )
        self.assertEqual(envelope.data.base_data.result_code, "403")
        self.assertEqual(
            envelope.data.base_data.data, "/api/internal/hosted/v1/cases/{case_id}/read"
        )
        self.assertFalse(envelope.data.base_data.success)
        self.assertNotIn(case_id, str(envelope))
        self.assertNotIn("canary", str(envelope))

    def test_real_exporter_keeps_template_with_current_http_semantics(self):
        from azure.monitor.opentelemetry.exporter.export.trace._exporter import (
            _convert_span_to_envelope,
        )

        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        self.addCleanup(provider.shutdown)
        endpoint = "https://foundry.example.test/api/projects/project-canary"
        tracer = HttpxPrivacyTracerProvider(
            provider,
            allowed_hosts=("foundry.example.test",),
            foundry_project_endpoint=endpoint,
        ).get_tracer("opentelemetry.instrumentation.httpx")
        request = httpx.Request("GET", f"{endpoint}/tasks/task-canary?token=query-canary")
        with tracer.start_as_current_span(
            "GET",
            kind=SpanKind.CLIENT,
            attributes={"http.request.method": "GET", "url.full": str(request.url)},
        ) as span:
            span.set_attribute("http.response.status_code", 404)
            span.set_status(StatusCode.ERROR)
        result = exporter.get_finished_spans()[-1]
        envelope = _convert_span_to_envelope(result)
        self.assertEqual(result.name, "GET foundry.task.item")
        self.assertEqual(
            envelope.data.base_data.name, "GET /api/projects/{project_id}/tasks/{task_id}"
        )
        self.assertEqual(envelope.data.base_data.result_code, "404")
        self.assertEqual(envelope.data.base_data.data, "/api/projects/{project_id}/tasks/{task_id}")
        self.assertFalse(envelope.data.base_data.success)
        self.assertNotIn("canary", str(envelope))

    def test_foundry_labels_are_bounded_and_do_not_hide_errors_or_unknown_routes(self):
        from azure.monitor.opentelemetry.exporter.export.trace._exporter import (
            _convert_span_to_envelope,
        )

        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        self.addCleanup(provider.shutdown)
        endpoint = "https://foundry.example.test/api/projects/project-canary"
        wrapper = HttpxPrivacyTracerProvider(
            provider,
            allowed_hosts=("foundry.example.test", "identity.example.test"),
            foundry_project_endpoint=endpoint,
        )
        tracer = wrapper.get_tracer("opentelemetry.instrumentation.httpx")
        cases = (
            (f"{endpoint}/tasks/task-canary", "foundry.task.item", 200),
            (f"{endpoint}/tasks/task-canary", "foundry.task.item", 404),
            (
                f"{endpoint}/storage/state_stores/store-canary/items/key-canary",
                "foundry.storage.state_item",
                404,
            ),
            (f"{endpoint}/storage/responses/response-canary", "foundry.storage.responses", 503),
            (f"{endpoint}/tasks/task-canary/unrecognized", None, 200),
            ("https://untrusted.example.test/tasks/task-canary", None, 401),
            ("https://identity.example.test/msi/token", "identity.managed_token", 404),
            ("https://untrusted.example.test/msi/token", None, 404),
        )
        with provider.get_tracer("semantic").start_as_current_span("workflow") as parent:
            for url, _, status in cases:
                request = httpx.Request("GET", url + "?token=query-canary")
                with tracer.start_as_current_span(
                    "GET",
                    kind=SpanKind.CLIENT,
                    attributes={
                        "http.method": "GET",
                        "http.url": str(request.url),
                        "server.address": "host-canary",
                        "http.request.method_original": "canary",
                        "http.request.header.authorization": ("credential-canary",),
                    },
                ) as span:
                    span.set_attribute("http.status_code", status)
                    if status >= 400:
                        span.set_status(StatusCode.ERROR)
        spans = [span for span in exporter.get_finished_spans() if span.kind == SpanKind.CLIENT]
        self.assertEqual(len(spans), len(cases))
        for span, (_, operation, status) in zip(spans, cases):
            envelope = _convert_span_to_envelope(span)
            self.assertEqual(span.parent.span_id, parent.get_span_context().span_id)
            self.assertEqual(span.attributes["blueprint.dependency.producer"], "httpx")
            self.assertEqual(span.attributes.get("blueprint.dependency.operation"), operation)
            self.assertEqual(span.name, f"GET {operation or 'dependency.unknown'}")
            self.assertEqual(span.attributes["http.status_code"], status)
            self.assertEqual(span.status.status_code == StatusCode.ERROR, status >= 400)
            self.assertGreaterEqual(span.end_time, span.start_time)
            self.assertNotIn("canary", span.to_json())
            self.assertEqual(envelope.data.base_data.result_code, str(status))
            self.assertEqual(envelope.data.base_data.success, status < 400)
            self.assertEqual(envelope.data.base_data.name, f"GET {envelope.data.base_data.data}")
            self.assertNotIn("://", envelope.data.base_data.data)
            if operation == "identity.managed_token":
                self.assertEqual(envelope.data.base_data.data, "/msi/token")
                self.assertEqual(
                    span.attributes["blueprint.dependency.not_found"], "managed-identity-token-404"
                )
            elif operation is None:
                self.assertEqual(envelope.data.base_data.data, "/dependency.unknown")

    def test_foundry_classification_rejects_untrusted_configuration(self):
        for kwargs in (
            {"allowed_hosts": "foundry.example.test"},
            {"allowed_hosts": ("https://foundry.example.test",)},
            {"foundry_project_endpoint": "https://foundry.example.test/api/projects/private"},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                HttpxPrivacyTracerProvider(**kwargs)

    def test_assert_installed_rejects_unreviewed_httpx_instrumentation(self):
        provider = HttpxPrivacyTracerProvider()
        with patch("order_resolution_hosted.httpx_tracing.version", return_value="9.0.0"):
            with self.assertRaisesRegex(ValueError, "reviewed instrumentation version"):
                provider.assert_installed()

    def test_scoped_provider_preserves_exception_object_and_caller_flags(self):
        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        self.addCleanup(provider.shutdown)
        wrapper = HttpxPrivacyTracerProvider(provider)
        with self.assertRaises(ValueError):
            wrapper.get_tracer("unrelated")
        tracer = wrapper.get_tracer("opentelemetry.instrumentation.httpx")
        original = httpx.ConnectError("synthetic-private-url")
        with self.assertRaises(httpx.ConnectError) as caught:
            with tracer.start_as_current_span("GET", kind=SpanKind.CLIENT):
                raise original
        self.assertIs(caught.exception, original)
        span = exporter.get_finished_spans()[-1]
        self.assertEqual(span.status.status_code, StatusCode.ERROR)
        self.assertIsNone(span.status.description)
        self.assertEqual(span.events[0].attributes, {"exception.type": "httpx.ConnectError"})
        self.assertNotIn("synthetic-private-url", span.to_json())
        with self.assertRaises(httpx.ConnectError):
            with tracer.start_as_current_span(
                "GET", record_exception=False, set_status_on_exception=False
            ):
                raise original
        span = exporter.get_finished_spans()[-1]
        self.assertEqual(span.status.status_code, StatusCode.UNSET)
        self.assertEqual(span.events, ())
        self.assertEqual(span.attributes["error.type"], "ConnectError")
        untrusted_type = type("synthetic_private_type_canary", (Exception,), {})
        with self.assertRaises(untrusted_type):
            with tracer.start_as_current_span("GET"):
                raise untrusted_type("synthetic-private-url")
        span = exporter.get_finished_spans()[-1]
        self.assertEqual(span.attributes["error.type"], "Error")
        self.assertEqual(span.events[0].attributes, {"exception.type": "Error"})
        self.assertNotIn("synthetic_private_type_canary", span.to_json())

    def test_real_bootstrap_sync_async_callbacks_parent_and_metrics(self):
        env = os.environ.copy()
        env["OTEL_SEMCONV_STABILITY_OPT_IN"] = "http/dup"
        results = []
        for mode in ("baseline", "candidate"):
            completed = subprocess.run(
                [sys.executable, "-c", _BOOTSTRAP_PROBE, mode],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
                env=env,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            results.append(json.loads(completed.stdout))
        self.assertEqual(results[0], results[1])

    def test_assert_installed_rejects_failed_and_already_instrumented_startup(self):
        for mode in ("failure", "already-instrumented"):
            with self.subTest(mode=mode):
                completed = subprocess.run(
                    [sys.executable, "-c", _STARTUP_FAILURE_PROBE, mode],
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
                self.assertEqual(completed.returncode, 0, completed.stderr)


if __name__ == "__main__":
    unittest.main()
