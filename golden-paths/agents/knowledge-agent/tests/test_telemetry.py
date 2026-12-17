import json
import os
import time
import unittest
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, patch

import httpx2
from azure.ai.projects import AIProjectClient
from azure.core.credentials import AccessToken
from azure.core.settings import settings as azure_settings
from openai import PermissionDeniedError
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import Event, ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import Link, SpanContext, SpanKind, Status, StatusCode, TraceState
from opentelemetry.util._once import Once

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

    def test_disabled_question_scope_does_not_create_spans_or_swallow_errors(self) -> None:
        with (
            patch.object(telemetry, "_HANDLE", None),
            patch("knowledge_agent.telemetry.trace.get_tracer") as get_tracer,
        ):
            with telemetry.question_trace():
                pass
            with self.assertRaisesRegex(ValueError, "synthetic-error"):
                with telemetry.question_trace():
                    raise ValueError("synthetic-error")
        get_tracer.assert_not_called()

    @patch("knowledge_agent.telemetry.AIProjectInstrumentor")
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
        instrumentor: Mock,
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
            self.assertEqual(os.environ["AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING"], "true")
            for name in (
                "AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED",
                "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT",
                "AZURE_TRACING_GEN_AI_ENABLE_TRACE_CONTEXT_PROPAGATION",
                "AZURE_TRACING_GEN_AI_TRACE_CONTEXT_PROPAGATION_INCLUDE_BAGGAGE",
            ):
                self.assertEqual(os.environ[name], "false")
            for name in (
                "APPLICATIONINSIGHTS_STATSBEAT_DISABLED_ALL",
                "APPLICATIONINSIGHTS_SDKSTATS_DISABLED",
                "APPLICATIONINSIGHTS_CONTROLPLANE_DISABLED",
                "APPLICATIONINSIGHTS_OPENTELEMETRY_RESOURCE_METRIC_DISABLED",
            ):
                self.assertEqual(os.environ[name], "true")
        instrumentor.return_value.instrument.assert_called_once_with(
            enable_content_recording=False,
            enable_trace_context_propagation=False,
            enable_baggage_propagation=False,
        )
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
            patch("knowledge_agent.telemetry.AIProjectInstrumentor"),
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


class NativeQuestionPathTests(unittest.TestCase):
    """Drive the real SDK instrumentation and the real exporter conversion."""

    CANARIES = (
        "private-question-canary",
        "private-answer-canary",
        "conv_private_canary",
        "resp_private_canary",
        "private-model-canary",
        "private-denial-canary",
        "private-host-canary",
        "private-token-canary",
        "private-source-canary",
        "private-oauth-canary",
    )

    def setUp(self) -> None:
        patcher = patch.dict("os.environ")
        patcher.start()
        self.addCleanup(patcher.stop)
        trace._TRACER_PROVIDER = None
        trace._TRACER_PROVIDER_SET_ONCE = Once()
        self.addCleanup(self._reset)
        handle_patcher = patch.object(telemetry, "_HANDLE", None)
        handle_patcher.start()
        self.addCleanup(handle_patcher.stop)
        self.credential = Mock()
        self.handle = telemetry.configure_native_tracing(
            enabled=True,
            connection_string="InstrumentationKey=00000000-0000-0000-0000-000000000001",
            credential=self.credential,
        )
        assert self.handle is not None
        self.envelopes: list[dict[str, object]] = []
        self.output = ""

        def track(items: list[Any], **_: object) -> SimpleNamespace:
            self.envelopes.extend(item.as_dict() for item in items)
            return SimpleNamespace(errors=[], items_received=len(items), items_accepted=len(items))

        self.handle.exporter.delegate.client.track = track

    def _reset(self) -> None:
        self.handle.shutdown()
        azure_settings.tracing_implementation = None
        trace._TRACER_PROVIDER = None
        trace._TRACER_PROVIDER_SET_ONCE = Once()

    def _ask(self, *, deny: bool, propagate_denial: bool = False) -> None:
        def handler(request: httpx2.Request) -> httpx2.Response:
            if request.url.path.endswith("/conversations"):
                return httpx2.Response(
                    200,
                    json={"id": "conv_private_canary", "object": "conversation", "created_at": 1},
                )
            if deny:
                body = {"error": {"code": "PermissionDenied", "message": "private-denial-canary"}}
                return httpx2.Response(403, json=body)
            message = {
                "id": "msg_1",
                "type": "message",
                "status": "completed",
                "role": "assistant",
                "content": [
                    {"type": "output_text", "text": "private-answer-canary", "annotations": []}
                ],
            }
            usage = {
                "input_tokens": 5,
                "output_tokens": 7,
                "total_tokens": 12,
                "input_tokens_details": {"cached_tokens": 0},
                "output_tokens_details": {"reasoning_tokens": 0},
            }
            return httpx2.Response(
                200,
                json={
                    "id": "resp_private_canary",
                    "object": "response",
                    "created_at": 1,
                    "status": "completed",
                    "model": "private-model-canary",
                    "output": [message],
                    "parallel_tool_calls": True,
                    "tool_choice": "auto",
                    "tools": [],
                    "usage": usage,
                },
            )

        with AIProjectClient(
            endpoint="https://private-host-canary.services.ai.azure.com/api/projects/p",
            credential=SimpleNamespace(
                get_token=lambda *_, **__: AccessToken("synthetic", int(time.time()) + 3600)
            ),
            allow_preview=True,
            logging_enable=False,
        ) as project:
            runtime = project.get_openai_client(
                agent_name="agent",
                http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
                max_retries=0,
            )
            try:
                conversation = runtime.conversations.create()
                response = runtime.responses.create(
                    conversation=conversation.id,
                    input=(
                        "private-question-canary "
                        "https://private-source-canary.sharepoint.com/a?code=private-oauth-canary"
                    ),
                    extra_headers={
                        "x-agent-version-override": "1",
                        "Authorization": "Bearer private-token-canary",
                    },
                )
                self.output = response.output_text
            except PermissionDeniedError:
                if not deny or propagate_denial:
                    raise
        self.handle.provider.force_flush()

    def _dependencies(self) -> dict[str, dict[str, Any]]:
        found: dict[str, dict[str, Any]] = {}
        for envelope in self.envelopes:
            data = envelope["data"]["baseData"]  # type: ignore[index]
            found[data["name"]] = data
        return found

    def test_real_question_path_exports_only_fixed_metadata(self) -> None:
        self._ask(deny=False)
        self.assertEqual(self.output, "private-answer-canary")
        found = self._dependencies()
        self.assertEqual(set(found), {"native.conversation.create", "native.response.create"})
        self.assertEqual(self.handle.exporter.question_span_count, 2)
        for data in found.values():
            self.assertTrue(data["success"])
        self.assertEqual(
            found["native.response.create"]["properties"],
            {"gen_ai.operation.name": "responses"},
        )
        serialized = json.dumps(self.envelopes)
        for canary in self.CANARIES:
            self.assertNotIn(canary, serialized)
        # A question trace is not a get_version probe trace.
        self.assertEqual(self.handle.exporter.last_span_count, 0)
        self.assertIsNone(self.handle.exporter.last_trace_id)
        self.assertIsNone(self.handle.exporter.last_result)

    def test_real_denied_question_exports_failure_without_provider_text(self) -> None:
        self._ask(deny=True)
        found = self._dependencies()
        self.assertEqual(set(found), {"native.conversation.create", "native.response.create"})
        self.assertFalse(found["native.response.create"]["success"])
        self.assertEqual(
            found["native.response.create"]["properties"],
            {
                "gen_ai.operation.name": "responses",
                "native.error.type": "openai.PermissionDeniedError",
            },
        )
        self.assertTrue(found["native.conversation.create"]["success"])
        serialized = json.dumps(self.envelopes)
        for canary in self.CANARIES:
            self.assertNotIn(canary, serialized)
        self.assertNotIn("exception", serialized.lower())
        self.assertNotIn("Traceback", serialized)

    def test_question_parent_correlates_native_sdk_spans_without_content(self) -> None:
        memory = InMemorySpanExporter()
        delegate = self.handle.exporter.delegate
        self.addCleanup(delegate.shutdown)
        self.handle.exporter.delegate = memory
        with telemetry.question_trace():
            self._ask(deny=False)
        self.assertTrue(self.handle.provider.force_flush())
        spans = {span.name: span for span in memory.get_finished_spans()}
        self.assertEqual(
            set(spans),
            {"application.question", "native.conversation.create", "native.response.create"},
        )
        parent = spans["application.question"]
        self.assertIs(parent.status.status_code, StatusCode.OK)
        self.assertEqual(dict(parent.attributes), {})
        self.assertEqual(self.handle.exporter.question_span_count, 2)
        for name in ("native.conversation.create", "native.response.create"):
            child = spans[name]
            self.assertEqual(child.context.trace_id, parent.context.trace_id)
            self.assertEqual(child.parent.span_id, parent.context.span_id)
        serialized = "\n".join(span.to_json() for span in spans.values())
        for canary in self.CANARIES:
            self.assertNotIn(canary, serialized)
        self.credential.get_token.assert_not_called()

    def test_question_parent_records_failure_without_exception_details(self) -> None:
        memory = InMemorySpanExporter()
        delegate = self.handle.exporter.delegate
        self.addCleanup(delegate.shutdown)
        self.handle.exporter.delegate = memory
        with self.assertRaises(PermissionDeniedError):
            with telemetry.question_trace():
                self._ask(deny=True, propagate_denial=True)
        self.assertTrue(self.handle.provider.force_flush())
        spans = {span.name: span for span in memory.get_finished_spans()}
        parent = spans["application.question"]
        self.assertIs(parent.status.status_code, StatusCode.ERROR)
        self.assertIs(spans["native.response.create"].status.status_code, StatusCode.ERROR)
        for span in spans.values():
            self.assertFalse(span.events)
            self.assertIsNone(span.status.description)
        serialized = "\n".join(span.to_json() for span in spans.values())
        for canary in self.CANARIES:
            self.assertNotIn(canary, serialized)
        self.assertNotIn("exception", serialized.lower())


class QuestionSelectionTests(unittest.TestCase):
    @staticmethod
    def _span(name: str, trace_id: int, **attributes: object) -> ReadableSpan:
        return ReadableSpan(
            name=name,
            context=SpanContext(trace_id, trace_id, False),
            attributes=attributes,
            kind=SpanKind.CLIENT,
        )

    def test_probe_fields_never_describe_question_exports(self) -> None:
        question = self._span(
            "responses",
            2,
            **{"gen_ai.provider.name": "microsoft.foundry", "gen_ai.operation.name": "responses"},
        )
        probe = self._span("AgentsOperations.get_version", 1)
        delegate = Mock(spec=SpanExporter)
        exporter = telemetry.MetadataOnlyExporter(delegate)
        flags: list[bool] = []

        def record(_: object) -> SpanExportResult:
            flags.append(exporter.probe_export)
            return SpanExportResult.SUCCESS

        delegate.export.side_effect = record
        self.assertIs(exporter.export([question]), SpanExportResult.SUCCESS)
        self.assertIsNone(exporter.last_trace_id)
        self.assertIsNone(exporter.last_result)
        self.assertIs(exporter.export([question, probe]), SpanExportResult.SUCCESS)
        self.assertEqual(exporter.last_trace_id, format(1, "032x"))
        self.assertEqual((exporter.last_span_count, exporter.question_span_count), (1, 2))
        self.assertEqual(flags, [False, True, False])
        self.assertFalse(exporter.probe_export)

    def test_only_native_foundry_client_spans_and_known_errors_are_selected(self) -> None:
        delegate = Mock(spec=SpanExporter)
        exporter = telemetry.MetadataOnlyExporter(delegate)
        foundry = {"gen_ai.provider.name": "microsoft.foundry"}
        spans = [
            self._span("AIProjectClient.get_openai_client", 1),
            self._span("private user question", 2, **foundry),
            self._span("responses", 3, **{"gen_ai.operation.name": "responses"}),
            self._span(
                "responses",
                4,
                **{"gen_ai.provider.name": "other", "gen_ai.operation.name": "responses"},
            ),
            self._span("responses", 5, **foundry, **{"gen_ai.operation.name": "private-operation"}),
            ReadableSpan(
                name="responses",
                context=SpanContext(6, 6, False),
                attributes={**foundry, "gen_ai.operation.name": "responses"},
                kind=SpanKind.INTERNAL,
            ),
        ]
        self.assertIs(exporter.export(spans), SpanExportResult.SUCCESS)
        delegate.export.assert_not_called()
        failing = self._span(
            "responses",
            7,
            **foundry,
            **{"gen_ai.operation.name": "responses", "error.type": "private.TenantSecretError"},
        )
        delegate.export.return_value = SpanExportResult.FAILURE
        with self.assertLogs("knowledge_agent.telemetry", level="ERROR") as logged:
            self.assertIs(exporter.export([failing]), SpanExportResult.FAILURE)
        safe = delegate.export.call_args.args[0][0]
        self.assertEqual(safe.name, "native.response.create")
        self.assertEqual(dict(safe.attributes), {"gen_ai.operation.name": "responses"})
        self.assertNotIn("Secret", str(logged.output))

    @patch("knowledge_agent.telemetry.AIProjectInstrumentor")
    @patch("knowledge_agent.telemetry.AzureMonitorTraceExporter")
    def test_missing_sdk_instrumentation_fails_closed(
        self, exporter: Mock, instrumentor: Mock
    ) -> None:
        instrumentor.return_value.is_instrumented.return_value = False
        trace._TRACER_PROVIDER = None
        trace._TRACER_PROVIDER_SET_ONCE = Once()
        try:
            with patch.object(telemetry, "_HANDLE", None), patch.dict("os.environ"):
                with self.assertRaises(RuntimeError):
                    telemetry.configure_native_tracing(
                        enabled=True, connection_string="synthetic", credential=Mock()
                    )
                self.assertIsNone(telemetry._HANDLE)
        finally:
            trace._TRACER_PROVIDER = None
            trace._TRACER_PROVIDER_SET_ONCE = Once()
            azure_settings.tracing_implementation = None


if __name__ == "__main__":
    unittest.main()
