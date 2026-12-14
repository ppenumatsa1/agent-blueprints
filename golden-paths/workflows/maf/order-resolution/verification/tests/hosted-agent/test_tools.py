import unittest
import asyncio
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

from agent_framework import (
    BaseChatClient,
    ChatMiddlewareLayer,
    ChatResponse,
    Content,
    FunctionInvocationLayer,
    Message,
)
from mcp import Client
from mcp.types import CallToolResult
from agent_framework.exceptions import ToolExecutionException
from agent_framework_foundry_hosting import FoundryToolbox
from azure.ai.agentserver.core import FoundryAgentRequestContext
from azure.ai.agentserver.core._request_context import reset_request_context, set_request_context
from agent_framework.observability import ChatTelemetryLayer, enable_instrumentation
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from order_resolution_hosted.application import CallerContext
from app.domain.models import Principal
from app.order_resolution.workflow import OrderResolutionDecision
from order_resolution_hosted.tools import HostedToolStage, verify_delegated_review


class HostedToolRecoveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.case = str(uuid4())
        self.run_id = str(uuid4())
        now = datetime.now(timezone.utc)
        self.authority = {
            "binding_id": str(uuid4()),
            "run_id": self.run_id,
            "case_id": self.case,
            "tenant_id": "synthetic-tenant",
            "subject_id": "owner",
            "conversation_id": "conversation",
            "channel": "foundry-responses",
            "purpose": "order-tool-read",
            "scopes": ["workflow.read"],
            "roles": ["Workflow.User", "Order.Support"],
            "order_id": "synthetic-order",
            "issued_at": (now - timedelta(minutes=3)).isoformat(),
            "expires_at": (now - timedelta(seconds=1)).isoformat(),
        }
        self.receipt = {
            "execution_id": str(uuid4()),
            "run_id": self.run_id,
            "tool_name": "get_order_summary",
            "payload": {
                "order_id": "synthetic-order",
                "status": "open",
                "customer_name": "Synthetic",
            },
        }
        self.calls = []
        self.caller = CallerContext("platform-workload", "session", "original-call")
        outer = self

        class Store:
            def tool_authorization_header(self):
                return "Bearer synthetic-workload"

            def tool_mcp_endpoint(self):
                return "http://127.0.0.1:8000/api/order-tools/"

            def tool_request(self, case, caller, conversation, operation, **values):
                outer.calls.append((case, caller, conversation, operation, values))
                if operation == "authority":
                    return outer.authority
                if operation == "receipt":
                    return {"receipt": outer.receipt}
                if operation == "observations":
                    return {"observation_id": values["observation_id"]}
                raise AssertionError("Unexpected callback.")

        self.stage = HostedToolStage(Store(), self.caller, "conversation")

    async def test_review_candidate_keeps_only_initial_order_on_bound_read(self):
        with patch("order_resolution_hosted.tools._toolbox_endpoint", return_value="test-toolbox"):
            stage = HostedToolStage(
                self.stage.store, self.caller, "conversation", use_bound_order_read=True
            )
        with patch.object(
            stage, "_run_toolbox", side_effect=PermissionError("native access denied")
        ) as toolbox:
            order = await stage.run(self.case, "conversation", summary_intent="order_summary")
            self.assertEqual(order.status, "success")
            self.assertEqual([call[3] for call in self.calls], ["authority", "receipt"])
            toolbox.assert_not_called()
            with self.assertRaisesRegex(PermissionError, "native access denied"):
                await stage.run(self.case, "conversation", summary_intent="payment_summary")
            toolbox.assert_awaited_once_with(self.case, "conversation", "get_payment_summary")
            self.assertEqual([call[3] for call in self.calls], ["authority", "receipt"])

    async def fresh_run(self, receipt):
        class ScriptedClient(
            FunctionInvocationLayer, ChatMiddlewareLayer, ChatTelemetryLayer, BaseChatClient
        ):
            def __init__(self):
                super().__init__()
                self.responses = 0

            async def _inner_get_response(self, *, messages, stream, options, **kwargs):
                # Exercise native timing across Windows' coarser clock ticks.
                await asyncio.sleep(0.02)
                self.responses += 1
                contents = (
                    [Content.from_function_call("model-call", "get_order_summary", arguments={})]
                    if self.responses == 1
                    else ["done"]
                )
                return ChatResponse(
                    messages=[Message(role="assistant", contents=contents)],
                    model="synthetic-model",
                    usage_details={"input_token_count": 7, "output_token_count": 3},
                )

        model = ScriptedClient()
        client = MagicMock(spec=Client)
        client.__aenter__.return_value = client

        async def read_summary(*args, **kwargs):
            await asyncio.sleep(0.02)
            return CallToolResult(
                content=[],
                structuredContent=receipt,
            )

        client.session.call_tool = AsyncMock(side_effect=read_summary)
        self.receipt = None
        self.authority["expires_at"] = (
            datetime.now(timezone.utc) + timedelta(minutes=1)
        ).isoformat()
        with (
            patch("order_resolution_hosted.tools.create_chat_client", return_value=model),
            patch("order_resolution_hosted.tools.Client", return_value=client),
            patch("order_resolution_hosted.tools.streamable_http_client"),
        ):
            outcome = await self.stage.run(
                self.case, "conversation", summary_intent="order_summary"
            )
        return outcome, model, client

    async def test_fresh_stage_uses_real_native_model_and_server_execution_receipt(self):
        outcome, model, client = await self.fresh_run(self.receipt)
        self.assertEqual(outcome.status, "success")
        self.assertEqual(model.responses, 2)
        client.session.call_tool.assert_awaited_once_with(
            "get_order_summary",
            arguments={
                "request": {
                    "case_id": self.case,
                    "order_id": "synthetic-order",
                    "run_id": self.run_id,
                }
            },
        )
        states = [
            call[4]["observation"]["state"] for call in self.calls if call[3] == "observations"
        ]
        self.assertEqual(states, ["requested", "allowed", "started", "succeeded"])

    async def test_crossed_mcp_receipt_is_not_replaced_with_synthetic_success(self):
        receipt = {**self.receipt, "run_id": str(uuid4())}
        outcome, _, _ = await self.fresh_run(receipt)
        self.assertEqual(outcome.status, "failed")

    async def test_expired_recovered_receipt_never_reenters_model_or_mcp(self):
        with patch("order_resolution_hosted.tools.create_chat_client") as model:
            outcome = await self.stage.run(
                self.case, "conversation", summary_intent="order_summary"
            )
        self.assertEqual(outcome.status, "success")
        model.assert_not_called()
        self.assertEqual([call[3] for call in self.calls], ["authority", "receipt"])
        self.assertTrue(all(call[1] == self.caller for call in self.calls))

    async def test_expired_grant_without_receipt_never_calls_model(self):
        self.receipt = None
        with patch("order_resolution_hosted.tools.create_chat_client") as model:
            outcome = await self.stage.run(
                self.case, "conversation", summary_intent="order_summary"
            )
        self.assertEqual(outcome.status, "denied")
        model.assert_not_called()

    async def test_crossed_receipt_or_authority_fails_closed(self):
        self.receipt["run_id"] = str(uuid4())
        with self.assertRaises(RuntimeError):
            await self.stage.run(self.case, "conversation", summary_intent="order_summary")
        self.authority["case_id"] = str(uuid4())
        outcome = await self.stage.run(self.case, "conversation", summary_intent="order_summary")
        self.assertEqual(outcome.status, "denied")

    async def test_executed_native_model_tool_turns_have_real_parents_usage_and_no_content(self):
        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        tracer = provider.get_tracer("test-native-tools")
        enable_instrumentation(enable_sensitive_data=False, enable_message_events=False, force=True)
        self.receipt["payload"]["customer_name"] = "privacy-canary-tool-result"
        try:
            with (
                patch.dict(os.environ, {"AZURE_TRACING_GEN_AI_INSTRUMENT_RESPONSES_API": "false"}),
                patch("opentelemetry.trace.get_tracer", return_value=tracer),
                patch("agent_framework.observability.get_tracer", return_value=tracer),
                tracer.start_as_current_span("executor.process tool_stage") as executor,
            ):
                outcome, model, _ = await self.fresh_run(self.receipt)
            self.assertEqual(outcome.status, "success")
            spans = exporter.get_finished_spans()
            stage = next(span for span in spans if span.name == "executor.process tool_stage")
            self.assertEqual(stage.context.span_id, executor.get_span_context().span_id)
            self.assertEqual(stage.attributes["blueprint.tool_stage.status"], "success")
            self.assertFalse(stage.attributes["blueprint.tool_stage.receipt_reused"])
            chats = [
                span for span in spans if span.attributes.get("gen_ai.operation.name") == "chat"
            ]
            tools = [
                span
                for span in spans
                if span.attributes.get("gen_ai.operation.name") == "execute_tool"
            ]
            agents = [
                span
                for span in spans
                if span.attributes.get("gen_ai.operation.name") == "invoke_agent"
            ]
            self.assertEqual(len(chats), model.responses)
            self.assertEqual(len(chats), 2)
            self.assertEqual(len(tools), 1)
            self.assertEqual(len(agents), 1)
            self.assertEqual(len(spans), 5)
            self.assertEqual(agents[0].attributes["gen_ai.agent.name"], "order-resolution-tools")
            self.assertEqual(agents[0].parent.span_id, stage.context.span_id)
            self.assertTrue(all(span.parent.span_id == agents[0].context.span_id for span in chats))
            self.assertEqual(tools[0].parent.span_id, agents[0].context.span_id)
            chats.sort(key=lambda span: span.start_time)
            self.assertLessEqual(chats[0].end_time, tools[0].start_time)
            self.assertLessEqual(tools[0].end_time, chats[1].start_time)
            for span in chats:
                self.assertEqual(span.attributes["gen_ai.usage.input_tokens"], 7)
                self.assertEqual(span.attributes["gen_ai.usage.output_tokens"], 3)
                self.assertNotEqual(span.status.status_code, StatusCode.ERROR)
            self.assertEqual(agents[0].attributes["gen_ai.usage.input_tokens"], 14)
            self.assertEqual(agents[0].attributes["gen_ai.usage.output_tokens"], 6)
            self.assertTrue(all(span.end_time > span.start_time for span in spans))
            serialized = "".join(span.to_json() for span in spans)
            self.assertNotIn("privacy-canary-tool-result", serialized)
            self.assertNotIn("Bearer synthetic-workload", serialized)
            self.assertFalse(any(span.events for span in chats + tools))
        finally:
            provider.shutdown()

    async def test_receipt_recovery_records_outcome_without_fabricated_agent_or_model(self):
        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        tracer = provider.get_tracer("test")
        try:
            with patch("opentelemetry.trace.get_tracer", return_value=tracer):
                with tracer.start_as_current_span("executor.process tool_stage"):
                    outcome = await self.stage.run(
                        self.case, "conversation", summary_intent="order_summary"
                    )
                self.receipt["run_id"] = str(uuid4())
                with (
                    tracer.start_as_current_span(
                        "executor.process tool_stage", record_exception=False
                    ),
                    self.assertRaises(RuntimeError),
                ):
                    await self.stage.run(self.case, "conversation", summary_intent="order_summary")
            self.assertEqual(outcome.status, "success")
            spans = exporter.get_finished_spans()
            self.assertEqual([span.name for span in spans], ["executor.process tool_stage"] * 2)
            self.assertTrue(spans[0].attributes["blueprint.tool_stage.receipt_reused"])
            self.assertEqual(spans[1].status.status_code, StatusCode.ERROR)
            self.assertEqual(spans[1].attributes["error.type"], "RuntimeError")
            self.assertFalse(spans[1].events)
        finally:
            provider.shutdown()


class NativeToolboxReadTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.case_id = str(uuid4())
        self.caller = CallerContext("platform-alice", "platform-session", "platform-call")
        self.environment = patch.dict(
            os.environ,
            {
                "TOOLBOX_ENDPOINT": "https://foundry.example.test/api/projects/proof/toolboxes/reads/mcp?api-version=v1",
                "FOUNDRY_PROJECT_ENDPOINT": "https://foundry.example.test/api/projects/proof",
                "TOOLBOX_BUSINESS_SERVER_LABEL": "",
            },
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)
        context = FoundryAgentRequestContext(
            user_id=self.caller.user_id,
            session_id=self.caller.session_id,
            call_id=self.caller.call_id,
        )
        self.context = context
        token = set_request_context(context)
        self.addCleanup(reset_request_context, token)
        for operation in (
            "socket.socket.connect",
            "socket.socket.connect_ex",
            "socket.getaddrinfo",
        ):
            guard = patch(operation, side_effect=AssertionError("Live networking is forbidden."))
            guard.start()
            self.addCleanup(guard.stop)
        self.principal = Principal(
            tenant_id="tenant",
            subject="alice",
            scopes=frozenset({"Orders.Read", "Payments.Read"}),
            roles=frozenset({"Order.Supervisor", "Workflow.User"}),
        )
        self.case = SimpleNamespace(
            id=UUID(self.case_id),
            tenant_id="tenant",
            owner_id="alice",
            reviewer_id="bob",
            approval_mode="assigned_reviewer",
            approval_policy_version=1,
            payload={"order": {"id": "synthetic-order"}},
        )
        self.calls = []
        outer = self

        class Store:
            def resolve_start_principal(self, **kwargs):
                outer.calls.append(("principal", kwargs))
                return outer.principal

            def for_binding(self, caller, conversation, kind):
                outer.calls.append(("binding", caller, conversation, kind))
                return self

            def get(self, case):
                outer.calls.append(("case", case))
                return outer.case

        self.store = Store()
        self.stage = HostedToolStage(self.store, self.caller, "conversation")
        self.result = {
            "order_id": "synthetic-order",
            "status": "open",
            "customer_name": "Synthetic",
        }
        self.remote_calls = []
        self.toolbox_options = []
        self.credential = object()

    async def run_native(self, *, intent="order_summary", result=None, failure=None, review=None):
        outer = self
        actual_factory = FoundryToolbox

        def create(credential, **kwargs):
            outer.assertIs(credential, outer.credential)
            outer.toolbox_options.append(kwargs)
            return actual_factory(credential, **kwargs)

        async def enter(toolbox):
            return toolbox

        async def exit(toolbox, *exc):
            await toolbox._httpx_client.aclose()

        async def invoke(toolbox, name, arguments, trace_context):
            outer.remote_calls.append((name, arguments, toolbox._effective_headers({})))
            if failure is not None:
                raise failure
            return result or CallToolResult(content=[], structuredContent=outer.result)

        with (
            patch(
                "order_resolution_hosted.tools.application_credential", return_value=self.credential
            ),
            patch("order_resolution_hosted.tools.FoundryToolbox", side_effect=create),
            patch.object(FoundryToolbox, "__aenter__", enter),
            patch.object(FoundryToolbox, "__aexit__", exit),
            patch.object(FoundryToolbox, "_invoke_tool", invoke),
            patch("order_resolution_hosted.tools.create_chat_client") as legacy_model,
        ):
            if review is None:
                outcome = await self.stage.run(self.case_id, "conversation", summary_intent=intent)
            else:
                outcome = await verify_delegated_review(self.caller, review)
        legacy_model.assert_not_called()
        return outcome

    def review_decision(self):
        return OrderResolutionDecision(
            case_id=UUID(self.case_id),
            handle="synthetic-review-handle",
            proposal_version=3,
            decision="approved",
            action="partial_refund",
            destination_id="synthetic-destination",
            channel="foundry-responses",
            conversation_id="original-owner-conversation",
        )

    async def test_delegated_review_uses_fresh_call_and_excludes_owner_context(self):
        decision = self.review_decision()
        self.caller = CallerContext("platform-reviewer", "fresh-session", "fresh-call")
        token = set_request_context(
            FoundryAgentRequestContext(
                user_id=self.caller.user_id,
                session_id=self.caller.session_id,
                call_id=self.caller.call_id,
            )
        )
        self.addCleanup(reset_request_context, token)
        self.result = {"authorized": True}
        with patch.dict(os.environ, {"TOOLBOX_BUSINESS_SERVER_LABEL": "business"}):
            await self.run_native(review=decision)
        self.assertEqual(self.calls, [])
        self.assertEqual(
            self.remote_calls,
            [
                (
                    "business___verify_resume_review",
                    {
                        "request": {
                            "case_id": self.case_id,
                            "proposal_version": 3,
                            "handle": "synthetic-review-handle",
                            "decision": "approved",
                        }
                    },
                    {"x-agent-foundry-call-id": "fresh-call"},
                )
            ],
        )

    async def test_delegated_review_fails_closed_on_malformed_result_or_request_context(self):
        decision = self.review_decision()
        for result in (
            CallToolResult(content=[], structuredContent={"authorized": False}),
            CallToolResult(content=[], structuredContent={"authorized": 1}),
            CallToolResult(content=[], structuredContent={"authorized": True, "extra": "private"}),
            CallToolResult(content=[], structuredContent={"authorized": True}, isError=True),
        ):
            with self.subTest(result=result), self.assertRaises(ToolExecutionException):
                await self.run_native(review=decision, result=result)
        self.remote_calls.clear()
        self.context.call_id = "different-call"
        with self.assertRaises(PermissionError):
            await self.run_native(review=decision)
        self.assertEqual(self.remote_calls, [])
        self.assertEqual(self.calls, [])

    async def test_native_order_uses_bound_target_and_only_platform_context_headers(self):
        outcome = await self.run_native()
        self.assertEqual(outcome.status, "success")
        self.assertEqual(self.calls[1], ("binding", self.caller, "conversation", "owner"))
        name, arguments, headers = self.remote_calls[0]
        self.assertEqual(name, "get_order_summary")
        self.assertEqual(set(arguments), {"request"})
        self.assertEqual(arguments["request"]["case_id"], self.case_id)
        self.assertEqual(arguments["request"]["order_id"], "synthetic-order")
        UUID(arguments["request"]["run_id"])
        self.assertNotEqual(arguments["request"]["run_id"], self.caller.call_id)
        self.assertEqual(headers, {"x-agent-foundry-call-id": self.caller.call_id})
        options = self.toolbox_options[0]
        self.assertEqual(options["allowed_tools"], ["get_order_summary"])
        self.assertFalse(options["load_prompts"])
        self.assertNotIn("header_provider", options)
        self.assertNotIn("static_headers", options)
        self.assertNotIn("Authorization", repr(arguments))

    async def test_native_payment_supports_an_explicit_business_server_label(self):
        self.result = {
            "order_id": "synthetic-order",
            "status": "captured",
            "captured_minor": 1800,
            "refunded_minor": 0,
            "currency": "USD",
            "fake_reference": "synthetic-reference",
        }
        with patch.dict(os.environ, {"TOOLBOX_BUSINESS_SERVER_LABEL": "business"}):
            outcome = await self.run_native(intent="payment_summary")
        self.assertEqual(outcome.status, "success")
        self.assertEqual(self.remote_calls[0][0], "business___get_payment_summary")
        self.assertEqual(
            self.toolbox_options[0]["allowed_tools"], ["business___get_payment_summary"]
        )

    async def test_missing_or_crossed_native_context_never_reaches_case_or_tool(self):
        for field in ("call_id", "user_id", "session_id"):
            with self.subTest(field=field):
                value = getattr(self.context, field)
                setattr(self.context, field, "other")
                with self.assertRaises(PermissionError):
                    await self.run_native()
                setattr(self.context, field, value)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.remote_calls, [])

    async def test_mismatched_case_or_tenant_or_order_is_rejected_before_toolbox(self):
        for field, invalid in (
            ("id", uuid4()),
            ("tenant_id", "other-tenant"),
            ("payload", {"order": {"id": "../other-order"}}),
        ):
            with self.subTest(field=field):
                original = getattr(self.case, field)
                setattr(self.case, field, invalid)
                with self.assertRaises((PermissionError, ValueError)):
                    await self.run_native()
                setattr(self.case, field, original)
        self.assertEqual(self.remote_calls, [])
        self.assertEqual(self.toolbox_options, [])

    async def test_native_response_keeps_existing_dto_and_order_bounds(self):
        original = self.result
        for invalid in (
            {**original, "order_id": "other-order"},
            {**original, "unbounded_extra": "not-allowed"},
            {**original, "customer_name": "x" * 8200},
            {**original, "status": 3},
        ):
            with self.subTest(payload=tuple(invalid)):
                self.result = invalid
                with self.assertRaises(ToolExecutionException) as observed:
                    await self.run_native()
                self.assertIsInstance(observed.exception.__cause__, ValueError)
                self.assertNotIn("not-allowed", str(observed.exception))

    async def test_native_consent_and_expiry_errors_propagate_without_legacy_fallback(self):
        from mcp.types import TextContent

        consent = CallToolResult(
            content=[TextContent(type="text", text="oauth_consent_required")], isError=True
        )
        with self.assertRaisesRegex(ToolExecutionException, "oauth_consent_required"):
            await self.run_native(result=consent)
        expired = PermissionError("synthetic expired delegated identity")
        with self.assertRaises(Exception) as observed:
            await self.run_native(failure=expired)
        self.assertIn("expired delegated identity", str(observed.exception))
        self.assertEqual(len(self.remote_calls), 2)

    async def test_no_read_and_crossed_conversation_do_not_invoke_toolbox(self):
        self.assertEqual((await self.run_native(intent=None)).status, "no_call")
        self.assertEqual((await self.run_native(intent="approve")).status, "denied")
        outcome = await self.stage.run(self.case_id, "other", summary_intent="order_summary")
        self.assertEqual(outcome.status, "denied")
        self.assertEqual(self.calls, [])
        self.assertEqual(self.remote_calls, [])

    def test_explicit_native_endpoint_never_accepts_arbitrary_or_empty_target(self):
        for endpoint in (
            "",
            "https://other.example.test/api/projects/proof/toolboxes/reads/mcp",
            "https://foundry.example.test/api/projects/other/toolboxes/reads/mcp",
            "https://foundry.example.test/api/projects/proof/toolboxes/../mcp",
            "https://foundry.example.test/api/projects/proof/toolboxes/reads/mcp?access_token=secret",
            "https://foundry.example.test/api/projects/proof/toolboxes/reads/mcp",
            "https://foundry.example.test/api/projects/proof/toolboxes/reads/mcp?api-version=",
            "https://foundry.example.test/api/projects/proof/toolboxes/reads/mcp?api-version=v1&access_token",
            "https://foundry.example.test/api/projects/proof/toolboxes/reads/mcp?api-version=v1&api-version=v1",
        ):
            with (
                self.subTest(endpoint=endpoint),
                patch.dict(os.environ, {"TOOLBOX_ENDPOINT": endpoint}),
            ):
                with self.assertRaises(ValueError):
                    HostedToolStage(self.store, self.caller, "conversation")
