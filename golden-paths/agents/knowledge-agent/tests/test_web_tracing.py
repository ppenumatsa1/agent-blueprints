import json
from runpy import run_module
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase, override_settings
from opentelemetry.sdk.trace.export import SpanExportResult

from knowledge_agent.preflight import ReadFailure
from knowledge_agent.web import tracing
from knowledge_agent.web.services import read_agent


class WebTracingTests(SimpleTestCase):
    @patch("knowledge_agent.web.tracing.ManagedIdentityCredential")
    @patch("knowledge_agent.web.tracing.configure_native_tracing")
    def test_disabled_startup_does_not_create_exporter_or_credential(
        self, configure: Mock, credential: Mock
    ) -> None:
        tracing.start_native_tracing()
        configure.assert_not_called()
        credential.assert_not_called()

    @override_settings(
        TELEMETRY_ENABLED=True,
        TELEMETRY_CONNECTION_STRING="synthetic-private-destination",
    )
    @patch("knowledge_agent.web.tracing._handle", None)
    @patch("knowledge_agent.web.tracing._credential", None)
    @patch("knowledge_agent.web.tracing.atexit.register")
    @patch("knowledge_agent.web.tracing.ManagedIdentityCredential")
    @patch("knowledge_agent.web.tracing.configure_native_tracing")
    @patch("django.core.wsgi.get_wsgi_application")
    def test_wsgi_initializes_once_and_closes_exporter_before_its_credential(
        self, application: Mock, configure: Mock, credential: Mock, register: Mock
    ) -> None:
        lifecycle = Mock()
        lifecycle.attach_mock(configure.return_value.shutdown, "shutdown")
        lifecycle.attach_mock(credential.return_value.close, "close")
        try:
            run_module("knowledge_agent.web.wsgi", run_name="__web_wsgi_test__")
            tracing.start_native_tracing()
            configure.assert_called_once_with(
                enabled=True,
                connection_string="synthetic-private-destination",
                credential=credential.return_value,
            )
            credential.assert_called_once_with(
                client_id="50000000-0000-4000-8000-000000000005",
                connection_timeout=10,
                read_timeout=10,
                retry_total=0,
                logging_enable=False,
            )
            register.assert_called_once_with(tracing.stop_native_tracing)
        finally:
            tracing.stop_native_tracing()
        self.assertEqual([call[0] for call in lifecycle.mock_calls], ["shutdown", "close"])
        tracing.stop_native_tracing()
        self.assertEqual(len(lifecycle.mock_calls), 2)

    @override_settings(TELEMETRY_ENABLED=True)
    @patch("knowledge_agent.web.tracing._handle", None)
    @patch("knowledge_agent.web.tracing.ManagedIdentityCredential")
    @patch("knowledge_agent.web.tracing.configure_native_tracing")
    def test_failed_initialization_closes_the_exporter_credential(
        self, configure: Mock, credential: Mock
    ) -> None:
        configure.side_effect = ValueError("Invalid native telemetry configuration.")
        with self.assertRaises(ValueError):
            tracing.start_native_tracing()
        credential.return_value.close.assert_called_once()

    @patch("knowledge_agent.web.services.token")
    @patch("knowledge_agent.web.services.DelegatedCredential")
    @patch("knowledge_agent.web.services.AIProjectClient")
    def test_probe_hook_observes_status_without_changing_delegated_sdk_identity(
        self, project: Mock, delegated: Mock, token: Mock
    ) -> None:
        observation = tracing.NativeReadObservation()

        def sdk_read(**kwargs: object) -> None:
            self.assertEqual(set(kwargs), {"agent_name", "agent_version", "raw_response_hook"})
            hook = kwargs["raw_response_hook"]
            self.assertEqual(hook, observation.observe_response)
            if not callable(hook):
                raise AssertionError("SDK response hook missing.")
            hook(SimpleNamespace(http_response=SimpleNamespace(status_code=200)))

        project.return_value.__enter__.return_value.agents.get_version.side_effect = sdk_read
        request = Mock()
        read_agent(request, response_hook=observation.observe_response)
        delegated.assert_called_once_with(request)
        self.assertIs(project.call_args.kwargs["credential"], delegated.return_value)
        self.assertEqual(observation.http_status, 200)

    def test_failed_sdk_read_keeps_actual_status_separate_from_fresh_export(self) -> None:
        exporter = SimpleNamespace(
            last_trace_id="1" * 32,
            last_http_status=200,
            last_result=SpanExportResult.SUCCESS,
            last_span_count=1,
        )
        handle = Mock(exporter=exporter)
        handle.provider.force_flush.return_value = True
        with (
            patch("knowledge_agent.web.tracing._handle", handle),
            self.assertLogs("knowledge_agent.web.tracing", level="INFO") as logs,
            self.assertRaises(ReadFailure),
            tracing.native_read_trace() as observation,
        ):
            observation.observe_response(
                SimpleNamespace(
                    http_response=SimpleNamespace(status_code=403),
                    body="private-document-and-token-canary",
                )
            )
            exporter.last_trace_id = "2" * 32
            raise ReadFailure(403, "private-error-canary")
        receipt = json.loads(logs.records[0].getMessage())
        self.assertEqual(
            receipt,
            {
                "event": "native_sdk_read_trace",
                "operation": "agents_get_version",
                "read_outcome": "failed",
                "read_http_status": 403,
                "trace_id": "2" * 32,
                "selected_span_count": 1,
                "export_http_status": 200,
                "export_result": "success",
                "provider_flush_completed": True,
                "flush_succeeded": True,
            },
        )
        self.assertNotIn("private", logs.records[0].getMessage())
        self.assertEqual(handle.provider.force_flush.call_count, 2)

    def test_prior_success_cannot_verify_a_new_read_without_a_fresh_native_trace(self) -> None:
        handle = Mock(
            exporter=SimpleNamespace(
                last_trace_id="1" * 32,
                last_http_status=200,
                last_result=SpanExportResult.SUCCESS,
                last_span_count=1,
            )
        )
        handle.provider.force_flush.return_value = True
        with (
            patch("knowledge_agent.web.tracing._handle", handle),
            self.assertLogs("knowledge_agent.web.tracing", level="INFO") as logs,
            tracing.native_read_trace() as observation,
        ):
            observation.observe_response(
                SimpleNamespace(http_response=SimpleNamespace(status_code=200))
            )
        receipt = json.loads(logs.records[0].getMessage())
        self.assertEqual(receipt["read_outcome"], "completed")
        self.assertEqual(receipt["read_http_status"], 200)
        self.assertFalse(receipt["flush_succeeded"])
        self.assertEqual(receipt["export_result"], "not_observed")
        self.assertIsNone(receipt["trace_id"])
        self.assertIsNone(receipt["export_http_status"])
        self.assertIsNone(receipt["selected_span_count"])

    def test_incomplete_flush_cannot_attribute_previous_export_status_to_a_new_trace(self) -> None:
        exporter = SimpleNamespace(
            last_trace_id="1" * 32,
            last_http_status=200,
            last_result=SpanExportResult.SUCCESS,
            last_span_count=1,
        )
        handle = Mock(exporter=exporter)
        handle.provider.force_flush.side_effect = [True, False]
        with (
            patch("knowledge_agent.web.tracing._handle", handle),
            self.assertLogs("knowledge_agent.web.tracing", level="INFO") as logs,
            tracing.native_read_trace(),
        ):
            exporter.last_trace_id = "2" * 32
        receipt = json.loads(logs.records[0].getMessage())
        self.assertEqual(receipt["trace_id"], "2" * 32)
        self.assertFalse(receipt["provider_flush_completed"])
        self.assertFalse(receipt["flush_succeeded"])
        self.assertEqual(receipt["export_result"], "not_observed")
        self.assertIsNone(receipt["export_http_status"])

    def test_incomplete_prior_drain_prevents_the_next_sdk_read(self) -> None:
        handle = Mock()
        handle.provider.force_flush.return_value = False
        with (
            patch("knowledge_agent.web.tracing._handle", handle),
            self.assertRaises(ReadFailure) as failure,
            tracing.native_read_trace(),
        ):
            self.fail("An incomplete earlier export must prevent a new read.")
        self.assertEqual(failure.exception.code, "NativeTelemetryDrainIncomplete")
