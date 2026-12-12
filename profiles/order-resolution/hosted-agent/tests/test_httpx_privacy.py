import asyncio
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
from azure.monitor.opentelemetry.exporter.export.trace._exporter import _convert_span_to_envelope
from opentelemetry.exporter.otlp.proto.common._internal.trace_encoder import encode_spans
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from order_resolution_hosted.httpx_tracing import HttpxPrivacyTracerProvider


class HttpxUrlPrivacyTests(unittest.TestCase):
    def test_host_bootstrap_excludes_urllib_urls_but_keeps_httpx_spans(self):
        probe = r"""
import inspect
import os
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import httpx
import microsoft.opentelemetry as distro
from azure.monitor.opentelemetry.exporter.export.trace._exporter import _convert_span_to_envelope
from opentelemetry import trace
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from order_resolution_hosted.host import _configure_host_observability

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *_args):
        pass

server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
exporter = InMemorySpanExporter()
reader = InMemoryMetricReader()
real_setup = distro.use_microsoft_opentelemetry
implementation = inspect.getmodule(real_setup)

def setup_with_capture(**kwargs):
    kwargs["span_processors"].append(SimpleSpanProcessor(exporter))
    kwargs["metric_readers"].append(reader)
    return real_setup(**kwargs)

try:
    capture_settings = (
        "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_CLIENT_REQUEST",
        "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_CLIENT_RESPONSE",
        "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SERVER_REQUEST",
        "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SERVER_RESPONSE",
    )
    os.environ.update({name: ".*" for name in capture_settings})
    with (
        patch.object(distro, "use_microsoft_opentelemetry", side_effect=setup_with_capture),
        patch.object(implementation, "_append_console_components"),
        patch.object(implementation, "_append_otlp_components"),
    ):
        _configure_host_observability()
    tracer = trace.get_tracer("privacy-probe")
    base = f"http://127.0.0.1:{server.server_port}"
    canary = "synthetic-urllib-private-canary"
    credential_canary = "synthetic-credential-canary"
    assert all(os.environ[name] == "" for name in capture_settings)
    with tracer.start_as_current_span("workflow") as parent:
        parent_id = parent.get_span_context().span_id
        with urllib.request.urlopen(f"{base}/{canary}?token={canary}") as response:
            assert response.status == 200
        with httpx.Client(trust_env=False) as client:
            assert client.get(
                f"{base}/{canary}?token={canary}",
                headers={"Authorization": f"Bearer {credential_canary}"},
            ).status_code == 200
    trace.get_tracer_provider().force_flush()
    spans = exporter.get_finished_spans()
    httpx_spans = [
        span for span in spans
        if span.instrumentation_scope.name == "opentelemetry.instrumentation.httpx"
    ]
    assert len(httpx_spans) == 1
    assert httpx_spans[0].parent.span_id == parent_id
    assert credential_canary not in str(_convert_span_to_envelope(httpx_spans[0]))
    assert not any(
        span.instrumentation_scope.name == "opentelemetry.instrumentation.urllib"
        for span in spans
    )
    assert all(canary not in span.to_json() for span in spans)
    metrics = reader.get_metrics_data()
    names = {
        metric.name
        for resource in metrics.resource_metrics
        for scope in resource.scope_metrics
        for metric in scope.metrics
    }
    assert names & {"http.client.duration", "http.client.request.duration"}
    assert canary not in str(metrics)
finally:
    server.shutdown()
    server.server_close()
    thread.join()
"""
        result = subprocess.run(
            [sys.executable, "-c", probe],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_instrumented_callbacks_redact_url_and_keep_spans_metrics_and_parentage(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append(self.headers.get("traceparent"))
                self.send_response(503 if "failure" in self.path else 200)
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        reader = InMemoryMetricReader()
        meter_provider = MeterProvider(metric_readers=[reader])
        self.addCleanup(provider.shutdown)
        self.addCleanup(meter_provider.shutdown)
        instrumentor = HTTPXClientInstrumentor()
        self.addCleanup(instrumentor.uninstrument)
        base = f"http://127.0.0.1:{server.server_port}"
        canary = "synthetic-case-privacy-canary"
        query_canary = "synthetic-query-canary"
        credentials_canary = "synthetic-credentials-canary"
        instrumentor.instrument(tracer_provider=provider, meter_provider=meter_provider)
        with httpx.Client(trust_env=False) as client:
            client.post(f"{base}/cases/{canary}/bindings/start?token={canary}")
        baseline = exporter.get_finished_spans()[-1]
        self.assertEqual(baseline.instrumentation_scope.name, "opentelemetry.instrumentation.httpx")
        self.assertIn(canary, _convert_span_to_envelope(baseline).data.base_data.data)
        instrumentor.uninstrument()
        exporter.clear()
        requests.clear()
        instrumentor.instrument(
            tracer_provider=HttpxPrivacyTracerProvider(provider),
            meter_provider=meter_provider,
        )
        tracer = provider.get_tracer("test")

        async def async_request():
            async with httpx.AsyncClient(trust_env=False) as client:
                return await client.post(f"{base}/cases/{canary}/failure?search={query_canary}")

        with tracer.start_as_current_span("invoke_workflow") as parent:
            with httpx.Client(trust_env=False) as client:
                self.assertEqual(
                    client.post(
                        f"http://{credentials_canary}:pass@127.0.0.1:{server.server_port}"
                        f"/cases/{canary}/bindings/start?search={query_canary}"
                    ).status_code,
                    200,
                )
            self.assertEqual(asyncio.run(async_request()).status_code, 503)
            parent_id = parent.get_span_context().span_id
        spans = [
            span
            for span in exporter.get_finished_spans()
            if span.instrumentation_scope.name == "opentelemetry.instrumentation.httpx"
        ]
        self.assertEqual(len(spans), 2)
        self.assertEqual(len(requests), 2)
        for span, traceparent in zip(spans, requests):
            self.assertEqual(span.instrumentation_scope.name, "opentelemetry.instrumentation.httpx")
            self.assertEqual(span.parent.span_id, parent_id)
            self.assertIn(f"{span.context.span_id:016x}", traceparent)
            envelope = _convert_span_to_envelope(span)
            for value in (base, canary, query_canary, credentials_canary):
                self.assertNotIn(value, str(envelope))
                self.assertNotIn(value.encode(), encode_spans([span]).SerializeToString())
        self.assertEqual(spans[1].status.status_code, StatusCode.ERROR)
        self.assertEqual(_convert_span_to_envelope(spans[1]).data.base_data.result_code, "503")
        metrics = reader.get_metrics_data()
        names = {
            metric.name
            for resource in metrics.resource_metrics
            for scope in resource.scope_metrics
            for metric in scope.metrics
        }
        self.assertTrue(names & {"http.client.duration", "http.client.request.duration"})

    def test_allowlisted_hosted_callbacks_label_route_template_without_leaking_case_id(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")

            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        self.addCleanup(provider.shutdown)
        instrumentor = HTTPXClientInstrumentor()
        self.addCleanup(instrumentor.uninstrument)
        instrumentor.instrument(
            tracer_provider=HttpxPrivacyTracerProvider(provider, allowed_hosts=("127.0.0.1",)),
        )
        base = f"http://127.0.0.1:{server.server_port}"
        case_uuid = "052fd45d-d4bd-4f59-9cd5-e22650f1a982"
        query_canary = "synthetic-query-canary"
        unknown_canary = "synthetic-unknown-segment"
        review_callbacks = {
            "checkpoints/prepare": "hosted.checkpoints.prepare",
            "review/claim": "hosted.review.claim",
            "review/read": "hosted.review.read",
            "review/effect": "hosted.review.effect",
            "review/finish": "hosted.review.finish",
        }

        with httpx.Client(trust_env=False) as client:
            self.assertEqual(
                client.post(
                    f"{base}/api/internal/hosted/v1/cases/{case_uuid}/finish?token={query_canary}"
                ).status_code,
                200,
            )
            self.assertEqual(
                client.post(
                    f"{base}/api/internal/hosted/v1/cases/{case_uuid}/observations?q={query_canary}"
                ).status_code,
                200,
            )
            self.assertEqual(
                client.post(
                    f"{base}/api/internal/hosted/v1/cases/{case_uuid}/{unknown_canary}"
                ).status_code,
                200,
            )
            self.assertEqual(
                client.get(f"{base}/api/internal/hosted/v1/cases/{case_uuid}/finish").status_code,
                200,
            )
            for path in review_callbacks:
                self.assertEqual(
                    client.post(
                        f"{base}/api/internal/hosted/v1/cases/{case_uuid}/{path}?q={query_canary}"
                    ).status_code,
                    200,
                )

        spans = exporter.get_finished_spans()
        self.assertEqual(len(spans), 4 + len(review_callbacks))
        finish_span, obs_span, unknown_span, get_span, *review_spans = spans

        self.assertEqual(finish_span.name, "POST /api/internal/hosted/v1/cases/{case_id}/finish")
        self.assertEqual(
            finish_span.attributes["http.route"],
            "/api/internal/hosted/v1/cases/{case_id}/finish",
        )
        self.assertEqual(finish_span.attributes["blueprint.callback.operation"], "hosted.finish")

        self.assertEqual(obs_span.name, "POST /api/internal/hosted/v1/cases/{case_id}/observations")
        self.assertEqual(
            obs_span.attributes["blueprint.callback.operation"],
            "hosted.observations.append",
        )

        self.assertNotIn("http.route", unknown_span.attributes)
        self.assertNotIn("blueprint.callback.operation", unknown_span.attributes)

        self.assertNotIn("http.route", get_span.attributes)
        self.assertNotIn("blueprint.callback.operation", get_span.attributes)

        for (path, operation), span in zip(review_callbacks.items(), review_spans, strict=True):
            template = f"/api/internal/hosted/v1/cases/{{case_id}}/{path}"
            envelope = _convert_span_to_envelope(span)
            self.assertEqual(span.name, f"POST {template}")
            self.assertEqual(envelope.data.base_data.data, template)
            self.assertEqual(
                envelope.data.base_data.properties["blueprint.callback.operation"], operation
            )

        for span in spans:
            envelope = _convert_span_to_envelope(span)
            for canary in (base, case_uuid, query_canary, unknown_canary):
                self.assertNotIn(canary, str(envelope))
                self.assertNotIn(canary, span.to_json())
                self.assertNotIn(canary.encode(), encode_spans([span]).SerializeToString())
        finish_envelope = _convert_span_to_envelope(finish_span)
        self.assertEqual(finish_envelope.data.base_data.name, finish_span.name)
        self.assertEqual(finish_envelope.data.base_data.data, finish_span.attributes["http.route"])
        self.assertEqual(
            finish_envelope.data.base_data.properties["blueprint.callback.operation"],
            "hosted.finish",
        )
