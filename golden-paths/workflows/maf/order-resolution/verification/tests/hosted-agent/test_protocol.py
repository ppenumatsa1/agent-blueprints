import asyncio
import json
import logging
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

from order_resolution_hosted.application import CallerContext
from order_resolution_hosted.azure_core_tracing import (
    AgentServerStartupLogPrivacyFilter,
    install_agentserver_startup_log_privacy,
)
from order_resolution_hosted.host import (
    _INSTRUMENTATION_OPTIONS,
    _PRIVACY_ENVIRONMENT,
    _caller,
    _configured_azure_hosts,
    _configure_host_observability,
    _conversation,
    create_responses_server,
    _start_case,
    parse_turn,
    run,
)
from order_resolution_hosted.httpx_tracing import HttpxPrivacyTracerProvider
from order_resolution_hosted.observability import InvokeAgentSpanHook


class FakeApplication:
    def __init__(self):
        self.started = []
        self.resumed = []

    def authorize_start(self, caller, conversation_id, case_id):
        self.started.append((caller, conversation_id, case_id))
        return {"case_id": str(case_id)}

    def authorize_resume(self, caller, conversation_id, request_id, value):
        self.resumed.append((caller, conversation_id, request_id, value))
        return value


class FakeRequest:
    def __init__(self, *, items, text=None, responses=None):
        self.scope = SimpleNamespace(user_id="user", session_id="session", call_id="call")
        self.conversation_id = "conversation"
        self._items = items
        self._text = text
        self._responses = responses
        self.workflow_responses_called = False

    async def get_input_items(self):
        return self._items

    async def get_input_text(self):
        return self._text

    async def get_workflow_responses(self):
        self.workflow_responses_called = True
        return self._responses


class ProtocolTests(unittest.TestCase):
    def test_runtime_defers_maf_construction_until_after_agentserver_setup(self):
        server = SimpleNamespace(run=lambda: None)
        order = []
        application = SimpleNamespace(
            prewarm=lambda: order.append("prewarm"),
            build_workflow=lambda caller, conversation: (caller, conversation),
        )

        def construct(**kwargs):
            kwargs["configure_observability"]()
            return server

        with (
            patch(
                "order_resolution_hosted.host.ResponsesHostServer",
                side_effect=construct,
            ) as responses_host,
            patch(
                "order_resolution_hosted.host.load_application",
                side_effect=lambda: (order.append("load"), application)[1],
            ) as load,
            patch(
                "order_resolution_hosted.host._configure_host_observability",
                side_effect=lambda **_: (
                    order.append("configure"),
                    Mock(spec=HttpxPrivacyTracerProvider),
                )[1],
            ),
            patch("order_resolution_hosted.host._install_logging_privacy"),
            patch("order_resolution_hosted.host._assert_privacy_controls"),
        ):
            run()
            responses_host.assert_called_once()
            self.assertEqual(order, ["configure", "load", "prewarm"])
            options = responses_host.call_args.kwargs["options"]
            self.assertTrue(options.resilient_background)
            self.assertIsInstance(options.create_span_hook, InvokeAgentSpanHook)

            workflow = responses_host.call_args.kwargs["workflow"]
            request = SimpleNamespace(
                scope=SimpleNamespace(
                    user_id="user",
                    session_id="session",
                    call_id="call",
                ),
                conversation_id="conversation",
            )
            caller, conversation = workflow(request)
        self.assertEqual(caller.user_id, "user")
        self.assertEqual(conversation, "conversation")
        load.assert_called_once_with()

    def test_host_observability_uses_supported_builtins_with_privacy_disabled(self):
        order = []
        with (
            patch.dict(
                os.environ,
                {"FOUNDRY_PROJECT_ENDPOINT": "https://trusted.example/project"},
            ),
            patch(
                "order_resolution_hosted.host._install_logging_privacy",
                side_effect=lambda: order.append("logging-privacy"),
            ) as logging_privacy,
            patch(
                "order_resolution_hosted.host.enable_instrumentation",
                side_effect=lambda **_: order.append("enable"),
            ) as enable,
            patch(
                "order_resolution_hosted.host.configure_agentserver_observability",
                side_effect=lambda **_: order.append("configure"),
            ) as configure,
            patch(
                "order_resolution_hosted.host._configured_azure_hosts",
                return_value=("trusted.example",),
            ),
            patch(
                "order_resolution_hosted.host.install_azure_core_tracing_privacy",
                side_effect=lambda **_: order.append("azure-privacy"),
            ) as azure_privacy,
            patch(
                "order_resolution_hosted.host._assert_privacy_controls",
                side_effect=lambda: order.append("assert-privacy"),
            ),
            patch(
                "order_resolution_hosted.host.HttpxPrivacyTracerProvider", autospec=True
            ) as provider_type,
            patch(
                "order_resolution_hosted.host.HttpxPrivacyMeterProvider", autospec=True
            ) as meter_provider_type,
        ):
            provider = _configure_host_observability(
                connection_string="InstrumentationKey=test",
                log_level="INFO",
                enable_sensitive_data=True,
            )
        logging_privacy.assert_called_once_with()
        provider_type.assert_called_once_with(
            allowed_hosts=("trusted.example",),
            foundry_project_endpoint="https://trusted.example/project",
        )
        azure_privacy.assert_called_once_with(
            allowed_hosts=("trusted.example",),
            foundry_project_endpoint="https://trusted.example/project",
        )
        enable.assert_called_once_with(
            enable_sensitive_data=False,
            enable_message_events=False,
            force=True,
        )
        configure.assert_called_once_with(
            connection_string="InstrumentationKey=test",
            log_level="INFO",
            enable_sensitive_data=False,
            instrumentation_options={
                **_INSTRUMENTATION_OPTIONS,
                "httpx": {
                    **_INSTRUMENTATION_OPTIONS["httpx"],
                    "meter_provider": meter_provider_type.return_value,
                    "tracer_provider": provider_type.return_value,
                },
            },
        )
        self.assertIs(provider, provider_type.return_value)
        provider.assert_installed.assert_called_once_with()
        self.assertEqual(
            order, ["logging-privacy", "configure", "enable", "azure-privacy", "assert-privacy"]
        )
        self.assertEqual(
            _INSTRUMENTATION_OPTIONS,
            {
                "azure_sdk": {"enabled": True},
                "fastapi": {
                    "excluded_urls": r"^https?://[^/?#]+/healthz$",
                },
                "httpx": {"enabled": True},
                "openai_agents": {"enabled": False},
                "urllib": {"enabled": False},
            },
        )
        self.assertEqual(
            _PRIVACY_ENVIRONMENT,
            {
                "ENABLE_SENSITIVE_DATA": "false",
                "ENABLE_MESSAGE_EVENTS": "false",
                "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": "false",
                "AZURE_TRACING_GEN_AI_INSTRUMENT_RESPONSES_API": "false",
                "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_CLIENT_REQUEST": "",
                "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_CLIENT_RESPONSE": "",
                "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SERVER_REQUEST": "",
                "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SERVER_RESPONSE": "",
            },
        )

    def test_agentserver_setup_prewarms_application_once_outside_request_handlers(self):
        checkpoint_type = "app.order_resolution.workflow:OrderResolutionDecision"
        application = SimpleNamespace(
            checkpoint_types=(checkpoint_type,),
            prewarm=Mock(),
            build_workflow=lambda *_: object(),
        )

        def construct(**kwargs):
            kwargs["configure_observability"](connection_string="configured")
            return object()

        with (
            patch(
                "order_resolution_hosted.host.ResponsesHostServer", side_effect=construct
            ) as server_type,
            patch("order_resolution_hosted.host.CheckpointStoreProvider") as checkpoint_provider,
            patch("order_resolution_hosted.host._install_logging_privacy"),
            patch("order_resolution_hosted.host._assert_privacy_controls"),
            patch(
                "order_resolution_hosted.host._configure_host_observability",
                return_value=Mock(spec=HttpxPrivacyTracerProvider),
            ) as builtins,
        ):
            create_responses_server(application)
            configure = server_type.call_args.kwargs["configure_observability"]
            configure(connection_string="configured")
            configure(connection_string="configured")
        self.assertEqual(builtins.call_count, 3)
        application.prewarm.assert_called_once_with()
        checkpoint_provider.assert_called_once_with(allowed_checkpoint_types=[checkpoint_type])

    def test_swallowed_observability_failure_stops_host_startup(self):
        logger = logging.getLogger("azure.ai.agentserver")
        original_filters = list(logger.filters)
        self.addCleanup(setattr, logger, "filters", original_filters)
        canary = "https://example.test/cases/synthetic-case?query=synthetic-secret"
        with (
            patch("order_resolution_hosted.host.install_httpx_logging_privacy"),
            patch("order_resolution_hosted.host.install_identity_logging_privacy"),
            patch("order_resolution_hosted.host.install_foundry_storage_log_privacy"),
            patch(
                "order_resolution_hosted.host._configure_host_observability",
                side_effect=RuntimeError(canary),
            ),
            self.assertLogs(level="WARNING") as logged,
        ):
            with self.assertRaisesRegex(RuntimeError, "privacy configuration did not complete"):
                create_responses_server(SimpleNamespace(checkpoint_types=()))
        self.assertTrue(any("observability" in line.lower() for line in logged.output))
        self.assertIn("RuntimeError", "\n".join(logged.output))
        self.assertNotIn("synthetic-case", "\n".join(logged.output))
        self.assertNotIn("synthetic-secret", "\n".join(logged.output))

    def test_host_rechecks_privacy_after_agentserver_initialization(self):
        def construct(**kwargs):
            kwargs["configure_observability"]()
            return object()

        with (
            patch("order_resolution_hosted.host.ResponsesHostServer", side_effect=construct),
            patch("order_resolution_hosted.host._install_logging_privacy"),
            patch(
                "order_resolution_hosted.host._configure_host_observability",
                return_value=Mock(spec=HttpxPrivacyTracerProvider),
            ),
            patch(
                "order_resolution_hosted.host._assert_privacy_controls",
                side_effect=RuntimeError("privacy control removed"),
            ),
        ):
            with self.assertRaisesRegex(RuntimeError, "privacy control removed"):
                create_responses_server(SimpleNamespace(checkpoint_types=()))

    def test_host_rechecks_httpx_privacy_after_agentserver_initialization(self):
        provider = Mock(spec=HttpxPrivacyTracerProvider)
        provider.assert_installed.side_effect = [None, ValueError("HTTPX privacy removed")]

        def construct(**kwargs):
            kwargs["configure_observability"]()
            return object()

        with (
            patch("order_resolution_hosted.host.ResponsesHostServer", side_effect=construct),
            patch("order_resolution_hosted.host._install_logging_privacy"),
            patch(
                "order_resolution_hosted.host._configure_host_observability",
                return_value=provider,
            ),
            patch("order_resolution_hosted.host._assert_privacy_controls"),
        ):
            with self.assertRaisesRegex(ValueError, "HTTPX privacy removed"):
                create_responses_server(SimpleNamespace(checkpoint_types=()))

    def test_startup_filter_rejects_unreviewed_sdk_and_leaves_other_logs_untouched(self):
        with patch("order_resolution_hosted.azure_core_tracing.version", return_value="9.0.0"):
            with self.assertRaisesRegex(RuntimeError, "reviewed SDK version"):
                install_agentserver_startup_log_privacy()
        record = logging.LogRecord(
            "azure.ai.agentserver",
            logging.WARNING,
            "_base.py",
            1,
            "Unrelated diagnostic: %s",
            ("safe detail",),
            None,
            "__init__",
        )
        self.assertTrue(AgentServerStartupLogPrivacyFilter().filter(record))
        self.assertEqual(record.getMessage(), "Unrelated diagnostic: safe detail")

    def test_azure_dependency_hosts_use_trusted_defaults_and_configured_endpoints(self):
        values = {
            "FOUNDRY_PROJECT_ENDPOINT": "https://foundry.example/project?case=private",
            "IDENTITY_ENDPOINT": "http://127.0.0.1:1234/token?secret=private",
            "AZURE_AUTHORITY_HOST": "https://login.example/",
        }
        with patch.dict(os.environ, values, clear=True):
            self.assertEqual(
                _configured_azure_hosts(),
                ("127.0.0.1", "169.254.169.254", "foundry.example", "login.example"),
            )
            os.environ["IDENTITY_ENDPOINT"] = "https://user:password@identity.example/"
            with self.assertRaisesRegex(ValueError, "IDENTITY_ENDPOINT"):
                _configured_azure_hosts()
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                _configured_azure_hosts(), ("169.254.169.254", "login.microsoftonline.com")
            )

    def test_requires_trusted_caller_and_conversation_binding(self):
        request = SimpleNamespace(
            scope=SimpleNamespace(user_id="user", session_id="session", call_id="call"),
            conversation_id="conversation",
        )
        self.assertEqual(_caller(request), CallerContext("user", "session", "call"))
        self.assertEqual(_conversation(request), "conversation")
        for field in ("user_id", "session_id", "call_id"):
            with self.subTest(field=field):
                broken = SimpleNamespace(
                    scope=SimpleNamespace(user_id="user", session_id="session", call_id="call"),
                    conversation_id="conversation",
                )
                setattr(broken.scope, field, None)
                with self.assertRaises(PermissionError):
                    _caller(broken)
        request.conversation_id = None
        with self.assertRaises(PermissionError):
            _conversation(request)

    def test_start_command_is_exact_and_structured(self):
        case_id = uuid4()
        self.assertEqual(_start_case(json.dumps({"case_id": str(case_id)})), case_id)
        for value in (
            None,
            str(case_id),
            "{}",
            json.dumps({"case_id": str(case_id), "extra": True}),
        ):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    _start_case(value)

    def test_parser_uses_native_checkpoint_validation_before_resume(self):
        application = FakeApplication()
        value = {"decision": "approved"}
        request = FakeRequest(
            items=[
                SimpleNamespace(
                    type="function_call_output",
                    call_id="request-1",
                    output=json.dumps(value),
                )
            ],
            responses={"request-1": value},
        )
        turn = asyncio.run(parse_turn(application, request))
        self.assertTrue(request.workflow_responses_called)
        self.assertEqual(turn.responses, {"request-1": value})
        self.assertEqual(application.resumed[0][2], "request-1")

    def test_delegated_start_authorizes_prebound_case_without_native_conversation(self):
        application = FakeApplication()
        case_id = str(uuid4())
        request = FakeRequest(items=[])
        request.conversation_id = None
        request.request = {
            "metadata": {"operation": "fresh_start"},
            "store": True,
            "background": False,
            "input": json.dumps({"case_id": case_id, "conversation_id": "business-conversation"}),
        }
        turn = asyncio.run(parse_turn(application, request))
        self.assertEqual(turn.input, {"case_id": case_id})
        self.assertEqual(application.started[0][1:], ("business-conversation", UUID(case_id)))
        for field, value in (
            ("store", False),
            ("background", True),
            ("conversation", {"id": "other-conversation"}),
            ("previous_response_id", "other-response"),
        ):
            with self.subTest(field=field):
                with patch.dict(request.request, {field: value}):
                    with self.assertRaises(PermissionError):
                        asyncio.run(parse_turn(application, request))
        self.assertEqual(len(application.started), 1)

    def test_parser_rejects_non_workflow_approval_response(self):
        request = FakeRequest(
            items=[{"type": "mcp_approval_response"}],
            responses={},
        )
        with self.assertRaises(PermissionError):
            asyncio.run(parse_turn(FakeApplication(), request))


if __name__ == "__main__":
    unittest.main()
