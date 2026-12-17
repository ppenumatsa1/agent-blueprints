import os
import unittest
from unittest.mock import Mock, patch

from opentelemetry.sdk.metrics.export import MetricExportResult
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SpanExportResult

from app.infrastructure.telemetry import Telemetry


class TelemetryIdentityTests(unittest.TestCase):
    def setUp(self):
        provider = TracerProvider()
        self.addCleanup(provider.shutdown)
        self.enterContext(
            patch(
                "app.infrastructure.telemetry.trace.get_tracer_provider",
                return_value=provider,
            )
        )
        self.credential_factory = self.enterContext(
            patch("azure.identity.ManagedIdentityCredential")
        )
        exporter = Mock()
        exporter.export.return_value = SpanExportResult.SUCCESS
        self.trace_factory = self.enterContext(
            patch(
                "azure.monitor.opentelemetry.exporter.AzureMonitorTraceExporter",
                return_value=exporter,
            )
        )
        metric_exporter = Mock()
        metric_exporter.export.return_value = MetricExportResult.SUCCESS
        self.metric_factory = self.enterContext(
            patch(
                "azure.monitor.opentelemetry.exporter.AzureMonitorMetricExporter",
                return_value=metric_exporter,
            )
        )

    def configure(self):
        telemetry = Telemetry("azure-monitor", "configured")
        self.addCleanup(telemetry.shutdown)
        return telemetry

    def assert_exporter_identity(self, client_id):
        self.credential_factory.assert_called_once_with(client_id=client_id)
        credential = self.credential_factory.return_value
        self.assertIs(self.trace_factory.call_args.kwargs["credential"], credential)
        self.assertIs(self.metric_factory.call_args.kwargs["credential"], credential)

    def test_api_identity_does_not_require_a_global_sdk_identity(self):
        with patch.dict(
            os.environ, {"API_MANAGED_IDENTITY_CLIENT_ID": "api"}, clear=True
        ):
            self.configure()
            self.assert_exporter_identity("api")
            self.assertNotIn("AZURE_CLIENT_ID", os.environ)

    def test_api_identity_preserves_a_different_global_sdk_selection(self):
        with patch.dict(
            os.environ,
            {"API_MANAGED_IDENTITY_CLIENT_ID": "api", "AZURE_CLIENT_ID": "other"},
            clear=True,
        ):
            self.configure()
            self.assert_exporter_identity("api")
            self.assertEqual(os.environ["AZURE_CLIENT_ID"], "other")

    def test_global_identity_remains_supported_without_an_api_selection(self):
        with patch.dict(os.environ, {"AZURE_CLIENT_ID": "existing"}, clear=True):
            self.configure()
            self.assert_exporter_identity("existing")

    def test_no_identity_preserves_exporter_default_authentication(self):
        with patch.dict(os.environ, {}, clear=True):
            self.configure()
            self.credential_factory.assert_not_called()
            self.assertNotIn("credential", self.trace_factory.call_args.kwargs)
            self.assertNotIn("credential", self.metric_factory.call_args.kwargs)

    def test_trace_destinations_distinguish_the_selected_api_identity(self):
        with patch.dict(
            os.environ, {"API_MANAGED_IDENTITY_CLIENT_ID": "first"}, clear=True
        ):
            self.configure()
            os.environ["API_MANAGED_IDENTITY_CLIENT_ID"] = "second"
            self.configure()
        self.assertEqual(self.trace_factory.call_count, 2)


if __name__ == "__main__":
    unittest.main()
