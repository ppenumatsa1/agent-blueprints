"""Synthetic cohosted MCP telemetry through the backend exporter."""

import unittest
from unittest.mock import patch

from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.infrastructure.telemetry import SafeExporter
from business_service.auth import AccessDenied
from tests.backend import test_native_business_cohosting as fixtures


class BusinessTelemetryTests(unittest.TestCase):
    def test_mcp_outcomes_are_exported_on_correlated_server_spans(self):
        fixture = fixtures.NativeBusinessCohostingTests()
        fixture.setUp()
        exporter = InMemorySpanExporter()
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
            "id": 1,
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
        with fixture.client() as client:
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
                    self.assertEqual(bool(response.json()["result"].get("isError")), error is not None)
                    spans = exporter.get_finished_spans()
                    matching = [
                        (span, event)
                        for span in spans
                        for event in span.events
                        if event.name == "business.read"
                    ]
                    self.assertEqual(len(matching), 1)
                    span, event = matching[0]
                    self.assertEqual(f"{span.context.trace_id:032x}", parent_trace)
                    server = next(
                        item for item in spans if item.context.span_id == span.parent.span_id
                    )
                    self.assertEqual(f"{server.parent.span_id:016x}", parent_span)
                    self.assertEqual(event.attributes["blueprint.tool.name"], "get_order_summary")
                    self.assertEqual(event.attributes["blueprint.business.outcome"], outcome)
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
                    ):
                        self.assertNotIn(marker, serialized)
            exporter.clear()
            with patch(
                "business_service.business_api.BusinessAPI.get_order_summary",
                return_value=None,
            ):
                response = client.post("/api/business/mcp", headers=headers, json=payload)
            self.assertTrue(response.json()["result"]["isError"])
            outcomes = [
                event.attributes["blueprint.business.outcome"]
                for span in exporter.get_finished_spans()
                for event in span.events
                if event.name == "business.read"
            ]
            self.assertEqual(outcomes, ["failed"])


if __name__ == "__main__":
    unittest.main()
