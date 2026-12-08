import asyncio
import inspect
import os
import subprocess
import sys
import unittest
from importlib.metadata import version
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from agent_framework.observability import enable_instrumentation
from agent_framework_foundry_hosting import (
    CheckpointStoreProvider,
    FoundryRequestScope,
    HostedResponseRequest,
    ResponsesHostServer,
    WorkflowTurn,
)
from azure.ai.agentserver.core import (
    AgentConfig,
    AgentServerHost,
    FoundryAgentRequestContext,
    configure_observability,
)
from azure.ai.agentserver.core._tracing import _setup_distro_export
from azure.ai.agentserver.responses import ResponsesServerOptions
from azure.ai.agentserver.responses.hosting._endpoint_handler import (
    TaskConflictError,
    _ResponseEndpointHandler,
    _flush_spans_for_mode,
)
from azure.ai.agentserver.responses.hosting._observability import (
    CreateSpanHook,
    start_create_span,
)
from azure.ai.agentserver.responses.hosting._dispatch import decide_disposition
from azure.ai.agentserver.responses.hosting._resilient_input import ResilientResponseInput
from azure.ai.agentserver.responses.hosting._resilient_orchestrator import (
    ResilientResponseOrchestrator,
)
from azure.ai.projects.models import (
    AgentDetails,
    AgentEndpointConfig,
    CodeConfiguration,
    ContainerConfiguration,
    FixedRatioVersionSelectionRule,
    HostedAgentDefinition,
    ProtocolVersionRecord,
    VersionSelector,
)
from azure.ai.projects.operations import AgentsOperations
from order_resolution_hosted.client import _JsonResponse, _is_in_progress_conversation_lock
from order_resolution_hosted.model import create_chat_client
from order_resolution_hosted.observability import InvokeAgentSpanHook
from starlette.requests import Request


class SdkCompatibilityTests(unittest.TestCase):
    def test_retryable_lock_matches_the_pinned_server_rejection(self):
        handler = SimpleNamespace(_session_headers=lambda _: {})
        context = SimpleNamespace(response_id="synthetic-response")
        for status in ("in_progress", "completed"):
            with self.subTest(status=status):
                response = _ResponseEndpointHandler._execution_error_response(
                    handler, context, TaskConflictError(current_status=status), None
                )
                self.assertEqual(response.status_code, 409)
                self.assertEqual(
                    _is_in_progress_conversation_lock(
                        _JsonResponse(response.status_code, response.body)
                    ),
                    status == "in_progress",
                )

    def test_tool_stage_import_does_not_require_mcp_server(self):
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys; sys.modules['fastmcp'] = None; "
                "from app.order_resolution.tool_stage import ToolStage",
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_client_header_is_forwarded_but_persisted_for_background_recovery(self):
        proof = "synthetic-request-capability"
        request = Request(
            {
                "type": "http",
                "headers": [
                    (b"x-client-order-proof", proof.encode()),
                    (b"authorization", b"Bearer synthetic-workload-token"),
                ],
                "query_string": b"",
            }
        )
        event = asyncio.Event()
        execution = SimpleNamespace(
            stream=False,
            store=True,
            background=True,
            response_id="response-test",
            parsed={
                "input": '{"case_id":"synthetic"}',
                "store": True,
                "background": True,
                "conversation": {"id": "conversation"},
            },
            input_items=[],
            previous_response_id=None,
            conversation_id="conversation",
            user_id="workload",
            call_id="call",
            prefetched_history_ids=None,
            agent_reference=None,
            agent_session_id="session",
            agent_session_guid=None,
            cancellation_signal=event,
        )
        handler = SimpleNamespace(
            _provider=None,
            _runtime_options=SimpleNamespace(
                default_fetch_history_count=-1, steerable_conversations=False
            ),
            _shutdown_requested=event,
        )
        context = _ResponseEndpointHandler._create_response_context(
            handler, execution, request=request
        )
        self.assertEqual(context.client_headers, {"x-client-order-proof": proof})
        execution.context = context
        orchestrator = SimpleNamespace(_runtime_state=None)
        disposition = decide_disposition(background=True, store=True, resilient_background=True)
        self.assertEqual(disposition, "re-invoke")
        durable, _ = ResilientResponseOrchestrator.build_resilient_input(
            orchestrator, execution, None, disposition=disposition
        )
        persisted = durable.to_task_input()
        self.assertEqual(persisted["client_headers"]["x-client-order-proof"], proof)
        recovered = ResilientResponseInput.from_task_input(persisted)
        self.assertEqual(
            (recovered.user_id_key, recovered.agent_session_id, recovered.call_id),
            ("workload", "session", "call"),
        )
        self.assertEqual(recovered.request["conversation"], {"id": "conversation"})
        self.assertNotIn("synthetic-workload-token", repr(persisted))
        self.assertNotIn("authorization", recovered.client_headers)
        self.assertEqual(
            recovered.client_headers["x-client-order-proof"],
            proof,
        )

    def test_exact_supported_versions_are_installed(self):
        expected = {
            "agent-framework-core": "1.26.0",
            "agent-framework-foundry": "1.16.2",
            "agent-framework-foundry-hosting": "1.0.0b261112",
            "azure-ai-agentserver-core": "2.3.1b1",
            "azure-ai-agentserver-responses": "2.4.0",
            "azure-ai-projects": "2.11.0",
            "azure-identity": "1.27.0",
            "azure-monitor-opentelemetry-exporter": "1.0.0b59",
            "httpx": "0.28.1",
            "opentelemetry-api": "1.45.2",
            "opentelemetry-sdk": "1.45.2",
        }
        self.assertEqual({name: version(name) for name in expected}, expected)

    def test_public_hosting_and_publishing_surface_has_not_drifted(self):
        host = inspect.signature(ResponsesHostServer)
        for parameter in (
            "workflow",
            "parse_response",
            "checkpoint_store_provider",
            "options",
        ):
            self.assertIn(parameter, host.parameters)
        self.assertIn("kwargs", host.parameters)
        agent_server_host = inspect.signature(AgentServerHost)
        for parameter in (
            "applicationinsights_connection_string",
            "configure_observability",
        ):
            self.assertIn(parameter, agent_server_host.parameters)
        for parameter in (
            "connection_string",
            "enable_sensitive_data",
            "instrumentation_options",
        ):
            self.assertIn(parameter, inspect.signature(configure_observability).parameters)
        for parameter in (
            "enable_sensitive_data",
            "enable_message_events",
            "force",
        ):
            self.assertIn(parameter, inspect.signature(enable_instrumentation).parameters)
        self.assertIn(
            "create_span_hook",
            inspect.signature(ResponsesServerOptions).parameters,
        )
        for member in ("get_input_items", "get_input_text", "get_workflow_responses"):
            self.assertTrue(inspect.iscoroutinefunction(getattr(HostedResponseRequest, member)))
        self.assertIn("responses", inspect.signature(WorkflowTurn).parameters)
        self.assertIn(
            "allowed_checkpoint_types", inspect.signature(CheckpointStoreProvider).parameters
        )

        publish = inspect.signature(AgentsOperations.create_version_from_code)
        for parameter in (
            "agent_name",
            "definition",
            "code",
            "code_zip_sha256",
            "metadata",
        ):
            self.assertIn(parameter, publish.parameters)
        definition = HostedAgentDefinition(
            cpu="0.5",
            memory="1Gi",
            code_configuration=CodeConfiguration(
                runtime="python_3_13",
                entry_point=["python", "main.py"],
                dependency_resolution="remote_build",
            ),
            protocol_versions=[ProtocolVersionRecord(protocol="responses", version="2.0.0")],
        )
        self.assertEqual(definition.code_configuration.runtime, "python_3_13")
        self.assertEqual(definition.protocol_versions[0].version, "2.0.0")
        for parameter in ("agent_name", "definition", "metadata"):
            self.assertIn(parameter, inspect.signature(AgentsOperations.create_version).parameters)
        image = "registry.example.test/order-resolution@sha256:" + "a" * 64
        container = HostedAgentDefinition(
            cpu="0.5",
            memory="1Gi",
            container_configuration=ContainerConfiguration(image=image),
            protocol_versions=[ProtocolVersionRecord(protocol="responses", version="2.0.0")],
            environment_variables={"PYTHONNOUSERSITE": "1"},
        )
        self.assertEqual(container.as_dict()["container_configuration"]["image"], image)
        self.assertNotIn("code_configuration", container.as_dict())
        agent = AgentDetails(
            agent_endpoint=AgentEndpointConfig(
                version_selector=VersionSelector(
                    version_selection_rules=[
                        FixedRatioVersionSelectionRule(agent_version="9", traffic_percentage=100)
                    ]
                )
            )
        )
        rule = agent.get("agent_endpoint").get("version_selector").get("version_selection_rules")[0]
        self.assertEqual(
            (rule.get("type"), rule.get("agent_version"), rule.get("traffic_percentage")),
            ("FixedRatio", "9", 100),
        )

    def test_supported_create_span_hook_lifecycle_is_app_supplied(self):
        hook = InvokeAgentSpanHook({})
        self.assertIsInstance(hook, CreateSpanHook)
        self.assertIsNone(ResponsesServerOptions().create_span_hook)
        options = ResponsesServerOptions(create_span_hook=hook)
        self.assertIs(options.create_span_hook, hook)
        with (
            patch.object(hook, "on_span_start") as start,
            patch.object(hook, "on_span_end") as end,
        ):
            span = start_create_span(
                "create_response",
                {"gen_ai.operation.name": "invoke_agent"},
                hook=hook,
            )
            span.set_tag("gen_ai.agent.version", "5")
            span.end()
            span.end()
        start.assert_called_once_with(
            "create_response",
            {"gen_ai.operation.name": "invoke_agent"},
        )
        end.assert_called_once_with(
            "create_response",
            {
                "gen_ai.operation.name": "invoke_agent",
                "gen_ai.agent.version": "5",
            },
            None,
        )

    def test_supported_async_flush_waits_for_export_without_blocking_event_loop(self):
        with (
            patch(
                "azure.ai.agentserver.responses.hosting._endpoint_handler.flush_spans_async",
                new_callable=AsyncMock,
            ) as flush_async,
            patch(
                "azure.ai.agentserver.responses.hosting._endpoint_handler.schedule_flush_spans"
            ) as schedule_background,
        ):
            asyncio.run(_flush_spans_for_mode("async"))
        flush_async.assert_awaited_once_with()
        schedule_background.assert_not_called()

    def test_supported_entra_mode_injects_managed_identity_exporter_credential(self):
        credential = object()
        with (
            patch.dict(
                os.environ,
                {
                    "APPLICATIONINSIGHTS_AUTH_MODE": "entra",
                    "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": "false",
                },
                clear=True,
            ),
            patch(
                "azure.identity.ManagedIdentityCredential",
                return_value=credential,
            ) as credential_factory,
            patch("microsoft.opentelemetry.use_microsoft_opentelemetry") as configure_distro,
        ):
            _setup_distro_export(
                resource=object(),
                span_processors=[],
                metric_readers=[],
                log_record_processors=[],
                connection_string=(
                    "InstrumentationKey=00000000-0000-0000-0000-000000000000;"
                    "IngestionEndpoint=https://monitor.example.test/"
                ),
                enable_sensitive_data=False,
                instrumentation_options={},
            )
        credential_factory.assert_called_once_with()
        options = configure_distro.call_args.kwargs
        self.assertTrue(options["enable_azure_monitor"])
        self.assertIs(options["azure_monitor_exporter_credential"], credential)
        self.assertFalse(options["enable_sensitive_data"])

    def test_platform_scope_rejects_conflicting_caller_session(self):
        config = AgentConfig(
            agent_name="order-resolution",
            agent_version="1",
            agent_id="agent-id",
            is_hosted=True,
            project_endpoint="https://project.example.test",
            project_id="project-id",
            session_id="platform-session",
            port=8088,
            appinsights_connection_string="",
            otlp_endpoint="",
            sse_keepalive_interval=15,
        )
        context = FoundryAgentRequestContext(
            call_id="platform-call",
            user_id="api-workload-user",
            session_id="platform-session",
        )
        scope = FoundryRequestScope.from_context(config, context)
        self.assertEqual(scope.session_id, "platform-session")
        self.assertEqual(scope.user_id, "api-workload-user")
        self.assertEqual(scope.call_id, "platform-call")
        with self.assertRaisesRegex(RuntimeError, "does not match"):
            FoundryRequestScope.from_context(
                config,
                FoundryAgentRequestContext(
                    call_id="platform-call",
                    user_id="api-workload-user",
                    session_id="caller-invented-session",
                ),
            )

    def test_foundry_chat_client_uses_only_injected_endpoint_and_model(self):
        credential = object()
        client = object()
        with (
            patch.dict(
                os.environ,
                {
                    "FOUNDRY_PROJECT_ENDPOINT": "https://project.example.test",
                    "AZURE_AI_MODEL_DEPLOYMENT_NAME": "configured-deployment",
                },
                clear=True,
            ),
            patch(
                "order_resolution_hosted.model.DefaultAzureCredential",
                return_value=credential,
            ),
            patch(
                "order_resolution_hosted.model.FoundryChatClient",
                return_value=client,
            ) as chat,
        ):
            self.assertIs(create_chat_client(), client)
        chat.assert_called_once_with(
            project_endpoint="https://project.example.test",
            model="configured-deployment",
            credential=credential,
        )


if __name__ == "__main__":
    unittest.main()
