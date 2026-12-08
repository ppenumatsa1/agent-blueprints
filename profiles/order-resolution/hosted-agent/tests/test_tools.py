import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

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
from agent_framework.observability import ChatTelemetryLayer, enable_instrumentation
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from order_resolution_hosted.application import CallerContext
from order_resolution_hosted.tools import HostedToolStage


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

    async def fresh_run(self, receipt):
        class ScriptedClient(
            FunctionInvocationLayer, ChatMiddlewareLayer, ChatTelemetryLayer, BaseChatClient
        ):
            def __init__(self):
                super().__init__()
                self.responses = 0

            async def _inner_get_response(self, *, messages, stream, options, **kwargs):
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
        client.session.call_tool = AsyncMock(
            return_value=CallToolResult(
                content=[],
                structuredContent=receipt,
            )
        )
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
        enable_instrumentation(
            enable_sensitive_data=False, enable_message_events=False, force=True
        )
        self.receipt["payload"]["customer_name"] = "privacy-canary-tool-result"
        try:
            with (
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
            chats = [span for span in spans if span.attributes.get("gen_ai.operation.name") == "chat"]
            tools = [
                span for span in spans
                if span.attributes.get("gen_ai.operation.name") == "execute_tool"
            ]
            agents = [
                span for span in spans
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
                with tracer.start_as_current_span(
                    "executor.process tool_stage", record_exception=False
                ), self.assertRaises(RuntimeError):
                    await self.stage.run(
                        self.case, "conversation", summary_intent="order_summary"
                    )
            self.assertEqual(outcome.status, "success")
            spans = exporter.get_finished_spans()
            self.assertEqual([span.name for span in spans], ["executor.process tool_stage"] * 2)
            self.assertTrue(spans[0].attributes["blueprint.tool_stage.receipt_reused"])
            self.assertEqual(spans[1].status.status_code, StatusCode.ERROR)
            self.assertEqual(spans[1].attributes["error.type"], "RuntimeError")
            self.assertFalse(spans[1].events)
        finally:
            provider.shutdown()
