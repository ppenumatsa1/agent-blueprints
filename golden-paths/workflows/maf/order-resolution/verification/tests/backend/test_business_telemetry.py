"""Synthetic cohosted MCP telemetry through the backend exporter."""

import unittest
from unittest.mock import patch

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.infrastructure.telemetry import SafeExporter
from business_service.auth import AccessDenied
from tests.backend import test_native_business_cohosting as fixtures


class BusinessTelemetryTests(unittest.TestCase):
    def test_identity_attribute_filter_is_limited_to_fastmcp_scope(self):
        exporter = InMemorySpanExporter()
        provider = TracerProvider()
        self.addCleanup(provider.shutdown)
        provider.add_span_processor(SimpleSpanProcessor(SafeExporter(exporter)))
        for scope in ("fastmcp", "another.scope"):
            with provider.get_tracer(scope).start_as_current_span(
                scope, attributes={"enduser.id": "synthetic-subject", "safe.attribute": "kept"}
            ):
                pass
        fastmcp, other = exporter.get_finished_spans()
        self.assertNotIn("enduser.id", fastmcp.attributes)
        self.assertEqual(fastmcp.attributes["safe.attribute"], "kept")
        self.assertEqual(other.attributes["enduser.id"], "synthetic-subject")

    def test_mcp_outcomes_are_exported_on_correlated_server_spans(self):
        fixture = fixtures.NativeBusinessCohostingTests()
        fixture.setUp()
        exporter = InMemorySpanExporter()
        raw_exporter = InMemorySpanExporter()
        parent_trace = "1234567890abcdef1234567890abcdef"
        parent_span = "1234567890abcdef"
        token = fixture.token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2025-11-25",
            "traceparent": f"00-{parent_trace}-{parent_span}-01",
        }
        payload = {
            "jsonrpc": "2.0",
            "id": "synthetic-jsonrpc-request",
            "method": "tools/call",
            "params": {
                "name": "get_order_summary",
                "arguments": {
                    "request": {
                        "case_id": str(fixtures.CASE),
                        "order_id": fixtures.ORDER,
                        "run_id": "synthetic-run",
                    }
                },
            },
        }
        provider = TracerProvider()
        self.addCleanup(provider.shutdown)
        with (
            patch("opentelemetry.trace.get_tracer_provider", return_value=provider),
            fixture.client() as client,
        ):
            provider.add_span_processor(SimpleSpanProcessor(raw_exporter))
            client.app.state.telemetry.provider.add_span_processor(
                SimpleSpanProcessor(SafeExporter(exporter))
            )
            for outcome, error in (
                ("succeeded", None),
                ("denied", AccessDenied()),
                ("failed", RuntimeError("synthetic-private-failure")),
            ):
                with self.subTest(outcome=outcome):
                    exporter.clear()
                    raw_exporter.clear()
                    if error is None:
                        response = client.post("/api/business/mcp", headers=headers, json=payload)
                    else:
                        with patch(
                            "business_service.business_api.BusinessAPI.get_order_summary",
                            side_effect=error,
                        ):
                            response = client.post(
                                "/api/business/mcp", headers=headers, json=payload
                            )
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(
                        bool(response.json()["result"].get("isError")), error is not None
                    )
                    spans = exporter.get_finished_spans()
                    matching = [
                        (span, event)
                        for span in spans
                        for event in span.events
                        if event.name == "business.read"
                    ]
                    self.assertEqual(len(matching), 1)
                    span, event = matching[0]
                    raw_span = next(
                        item
                        for item in raw_exporter.get_finished_spans()
                        if item.context.span_id == span.context.span_id
                    )
                    self.assertEqual(raw_span.instrumentation_scope.name, "fastmcp")
                    self.assertEqual(raw_span.attributes["enduser.id"], "synthetic-subject")
                    self.assertEqual(
                        raw_span.attributes["jsonrpc.request.id"], "synthetic-jsonrpc-request"
                    )
                    self.assertIn("mcp.session.id", raw_span.attributes)
                    for key in (
                        "enduser.id",
                        "enduser.scope",
                        "mcp.session.id",
                        "jsonrpc.request.id",
                    ):
                        self.assertNotIn(key, span.attributes)
                    self.assertEqual(span.status, raw_span.status)
                    self.assertEqual(span.events, raw_span.events)
                    self.assertEqual(span.resource, raw_span.resource)
                    self.assertEqual(span.instrumentation_scope, raw_span.instrumentation_scope)
                    self.assertEqual(span.kind, raw_span.kind)
                    self.assertEqual(span.start_time, raw_span.start_time)
                    self.assertEqual(span.end_time, raw_span.end_time)
                    self.assertEqual(span.links, raw_span.links)
                    self.assertEqual(f"{span.context.trace_id:032x}", parent_trace)
                    server = next(
                        item for item in spans if item.context.span_id == span.parent.span_id
                    )
                    self.assertEqual(f"{server.parent.span_id:016x}", parent_span)
                    self.assertEqual(event.attributes["blueprint.tool.name"], "get_order_summary")
                    self.assertEqual(event.attributes["blueprint.business.read.outcome"], outcome)
                    self.assertEqual(server.attributes["http.response.status_code"], 200)
                    serialized = "".join(item.to_json() for item in spans)
                    for marker in (
                        token,
                        str(fixtures.CASE),
                        fixtures.ORDER,
                        "synthetic-run",
                        "Synthetic Customer",
                        "synthetic-private-denial",
                        "synthetic-private-failure",
                        fixtures.OWNER,
                        fixtures.TENANT,
                        "synthetic-subject",
                        "synthetic-jsonrpc-request",
                    ):
                        with self.subTest(marker=marker):
                            self.assertNotIn(marker, serialized, "Synthetic marker was exported.")
            exporter.clear()
            with patch(
                "business_service.business_api.BusinessAPI.get_order_summary",
                return_value=None,
            ):
                response = client.post("/api/business/mcp", headers=headers, json=payload)
            self.assertTrue(response.json()["result"]["isError"])
            outcomes = [
                event.attributes["blueprint.business.read.outcome"]
                for span in exporter.get_finished_spans()
                for event in span.events
                if event.name == "business.read"
            ]
            self.assertEqual(outcomes, ["failed"])


if __name__ == "__main__":
    unittest.main()
