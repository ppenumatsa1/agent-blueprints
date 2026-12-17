import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import Event, ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.trace import Link, SpanContext, Status, StatusCode, TraceState

from knowledge_agent import telemetry


class TelemetryTests(unittest.TestCase):
    def test_native_span_is_reduced_before_delegate_sees_it(self) -> None:
        context = SpanContext(10, 20, False, trace_state=TraceState([("private", "secret")]))
        span = ReadableSpan(
            name="AgentsOperations.get_version",
            context=context,
            parent=context,
            resource=Resource({"host.name": "private-host", "user.id": "private-user"}),
            attributes={
                "http.request.method": "POST",
                "http.response.status_code": 200,
                "gen_ai.operation.name": "create_response",
                "gen_ai.input.messages": "private question",
                "gen_ai.output.messages": "private answer",
                "gen_ai.conversation.id": "private-conversation",
                "url.full": "https://private.example/?token=secret",
            },
            events=[Event("private", {"content": "secret"})],
            links=[Link(context, {"private": "secret"})],
            status=Status(StatusCode.ERROR, "private provider error"),
            start_time=1,
            end_time=2,
        )
        delegate = Mock(spec=SpanExporter)
        delegate.export.return_value = SpanExportResult.SUCCESS
        exporter = telemetry.MetadataOnlyExporter(delegate)
        self.assertIs(exporter.export([span]), SpanExportResult.SUCCESS)
        safe = delegate.export.call_args.args[0][0]
        self.assertEqual(safe.name, "native.http.POST")
        self.assertEqual(
            dict(safe.attributes),
            {
                "http.request.method": "POST",
                "http.response.status_code": 200,
                "gen_ai.operation.name": "create_response",
            },
        )
        self.assertEqual(safe.context.trace_id, 10)
        self.assertEqual(safe.context.span_id, 20)
        self.assertEqual(len(safe.context.trace_state), 0)
        self.assertEqual(len(safe.parent.trace_state), 0)
        self.assertEqual((safe.start_time, safe.end_time), (1, 2))
        self.assertFalse(safe.events)
        self.assertFalse(safe.links)
        self.assertIsNone(safe.status.description)
        self.assertNotIn("private", str(safe.resource.attributes))
        self.assertNotIn("secret", str(safe.to_json()))

    def test_invalid_metadata_is_not_promoted_and_failure_is_fixed(self) -> None:
        delegate = Mock(spec=SpanExporter)
        delegate.export.return_value = SpanExportResult.FAILURE
        exporter = telemetry.MetadataOnlyExporter(delegate)
        span = ReadableSpan(
            name="AgentsOperations.get_version",
            attributes={
                "http.request.method": "private",
                "http.response.status_code": True,
                "gen_ai.operation.name": "private",
            },
        )
        with self.assertLogs("knowledge_agent.telemetry", level="ERROR") as logged:
            self.assertIs(exporter.export([span]), SpanExportResult.FAILURE)
        safe = delegate.export.call_args.args[0][0]
        self.assertEqual(safe.name, "native.agent.get_version")
        self.assertFalse(safe.attributes)
        self.assertNotIn("private", str(logged.output))
        provider = Mock()
        provider.force_flush.return_value = True
        self.assertFalse(telemetry.TelemetryHandle(provider, exporter).force_flush())

    def test_unrelated_native_or_web_spans_do_not_claim_probe_export(self) -> None:
        delegate = Mock(spec=SpanExporter)
        exporter = telemetry.MetadataOnlyExporter(delegate)
        self.assertIs(
            exporter.export([ReadableSpan(name="private user question")]),
            SpanExportResult.SUCCESS,
        )
        delegate.export.assert_not_called()
        self.assertIsNone(exporter.last_result)
        self.assertIsNone(exporter.last_trace_id)
        self.assertEqual(exporter.last_span_count, 0)

    @patch("knowledge_agent.telemetry.AzureMonitorTraceExporter")
    def test_disabled_does_not_initialize_or_require_configuration(self, exporter: Mock) -> None:
        self.assertIsNone(
            telemetry.configure_native_tracing(
                enabled=False, connection_string="", credential=Mock()
            )
        )
        exporter.assert_not_called()

    @patch("knowledge_agent.telemetry.set_global_textmap")
    @patch("knowledge_agent.telemetry.azure_settings")
    @patch("knowledge_agent.telemetry.trace")
    @patch("knowledge_agent.telemetry.TracerProvider")
    @patch("knowledge_agent.telemetry.BatchSpanProcessor")
    @patch("knowledge_agent.telemetry.AzureMonitorTraceExporter")
    def test_enabled_uses_native_controls_and_managed_credential(
        self,
        exporter: Mock,
        processor: Mock,
        provider: Mock,
        trace: Mock,
        settings: Mock,
        propagator: Mock,
    ) -> None:
        credential = Mock()
        trace.ProxyTracerProvider = SimpleNamespace
        trace.get_tracer_provider.return_value = SimpleNamespace()
        with patch.object(telemetry, "_HANDLE", None), patch.dict("os.environ"):
            result = telemetry.configure_native_tracing(
                enabled=True, connection_string="synthetic", credential=credential
            )
            again = telemetry.configure_native_tracing(
                enabled=True, connection_string="synthetic", credential=credential
            )
            self.assertIs(result, again)
            self.assertEqual(os.environ["AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING"], "false")
            for name in (
                "APPLICATIONINSIGHTS_STATSBEAT_DISABLED_ALL",
                "APPLICATIONINSIGHTS_SDKSTATS_DISABLED",
                "APPLICATIONINSIGHTS_CONTROLPLANE_DISABLED",
                "APPLICATIONINSIGHTS_OPENTELEMETRY_RESOURCE_METRIC_DISABLED",
            ):
                self.assertEqual(os.environ[name], "true")
        self.assertIs(exporter.call_args.kwargs["credential"], credential)
        self.assertTrue(exporter.call_args.kwargs["disable_offline_storage"])
        self.assertFalse(exporter.call_args.kwargs["logging_enable"])
        self.assertEqual(exporter.call_args.kwargs["retry_total"], 0)
        processor.assert_called_once()
        provider.assert_called_once()
        propagator.assert_called_once()
        carrier = {}
        propagator.call_args.args[0].inject(carrier)
        self.assertEqual(carrier, {})
        self.assertEqual(settings.tracing_implementation, "opentelemetry")

    def test_pinned_native_exporter_conversion_has_no_side_channel_or_host_identity(self) -> None:
        credential = Mock()
        with (
            patch.object(telemetry, "_HANDLE", None),
            patch.dict("os.environ"),
            patch("knowledge_agent.telemetry.trace.get_tracer_provider"),
            patch("knowledge_agent.telemetry.trace.set_tracer_provider"),
            patch("knowledge_agent.telemetry.TracerProvider"),
            patch("knowledge_agent.telemetry.BatchSpanProcessor"),
            patch("knowledge_agent.telemetry.set_global_textmap"),
        ):
            from opentelemetry.trace import ProxyTracerProvider

            with patch(
                "knowledge_agent.telemetry.trace.get_tracer_provider",
                return_value=ProxyTracerProvider(),
            ):
                handle = telemetry.configure_native_tracing(
                    enabled=True,
                    connection_string="InstrumentationKey=00000000-0000-0000-0000-000000000001",
                    credential=credential,
                )
            delegate = handle.exporter.delegate
            try:
                self.assertIsNone(delegate.storage)
                self.assertFalse(delegate._should_collect_stats())
                self.assertFalse(delegate._should_collect_customer_sdkstats())
                self.assertFalse(delegate._should_collect_otel_resource_metric())
                delegate.client.track = Mock(
                    return_value=SimpleNamespace(errors=[], items_received=1, items_accepted=1)
                )
                span = ReadableSpan(
                    name="AgentsOperations.get_version",
                    context=SpanContext(123, 456, False),
                    attributes={"gen_ai.input.messages": "content-canary"},
                    start_time=1_000_000_000,
                    end_time=2_000_000_000,
                )
                self.assertIs(handle.exporter.export([span]), SpanExportResult.SUCCESS)
                envelope = delegate.client.track.call_args.args[0][0].as_dict()
                self.assertNotIn("content-canary", json.dumps(envelope))
                for tag in ("ai.device.id", "ai.cloud.roleInstance", "ai.internal.nodeName"):
                    self.assertEqual(envelope["tags"][tag], "managed-runtime")
                credential.get_token.assert_not_called()
            finally:
                delegate.shutdown()


if __name__ == "__main__":
    unittest.main()
