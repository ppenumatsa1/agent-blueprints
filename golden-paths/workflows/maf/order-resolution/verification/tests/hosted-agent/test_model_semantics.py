import asyncio
import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from agent_framework import ChatResponse, Message
from agent_framework.observability import enable_instrumentation
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from order_resolution_hosted.model import create_chat_client


class NativeModelSemanticsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.provider = TracerProvider()
        self.exporter = InMemorySpanExporter()
        self.provider.add_span_processor(SimpleSpanProcessor(self.exporter))
        self.tracer = self.provider.get_tracer("test-native-foundry")
        enable_instrumentation(enable_sensitive_data=False, enable_message_events=False, force=True)

    def tearDown(self):
        self.provider.shutdown()

    async def invoke(self, *, error=None):
        response = ChatResponse(
            messages=[Message("assistant", ["privacy-canary-model-output"])],
            model="synthetic-model",
            usage_details={"input_token_count": 11, "output_token_count": 5},
        )

        async def respond(*args, **kwargs):
            # Keep the real SDK span measurable on Windows' coarse clock.
            await asyncio.sleep(0.02)
            if error is not None:
                raise error
            return response

        transport = AsyncMock(side_effect=respond)
        with (
            patch.dict(
                os.environ,
                {
                    "FOUNDRY_PROJECT_ENDPOINT": "https://synthetic.example.test/api/projects/example",
                    "AZURE_AI_MODEL_DEPLOYMENT_NAME": "synthetic-model",
                    "AZURE_TRACING_GEN_AI_INSTRUMENT_RESPONSES_API": "false",
                },
            ),
            patch("order_resolution_hosted.model.DefaultAzureCredential", return_value=MagicMock()),
            patch("agent_framework.observability.get_tracer", return_value=self.tracer),
            patch(
                "agent_framework_foundry._chat_client.RawFoundryChatClient._inner_get_response",
                transport,
            ),
            self.tracer.start_as_current_span(
                "test.parent", record_exception=False, set_status_on_exception=False
            ),
        ):
            client = create_chat_client()
            await client.get_response([Message("user", ["privacy-canary-model-input"])])
        return transport

    async def test_native_client_emits_one_chat_with_reported_usage_and_no_messages(self):
        transport = await self.invoke()
        self.assertEqual(transport.await_count, 1)
        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 2)
        chat = next(
            span for span in spans if span.attributes.get("gen_ai.operation.name") == "chat"
        )
        agent = next(span for span in spans if span.name == "test.parent")
        self.assertEqual(chat.parent.span_id, agent.context.span_id)
        self.assertEqual(chat.context.trace_id, agent.context.trace_id)
        self.assertEqual(chat.attributes["gen_ai.usage.input_tokens"], 11)
        self.assertEqual(chat.attributes["gen_ai.usage.output_tokens"], 5)
        self.assertEqual(chat.attributes["gen_ai.request.model"], "synthetic-model")
        self.assertGreater(chat.end_time, chat.start_time)
        self.assertNotIn("privacy-canary", chat.to_json())
        self.assertFalse(chat.events)

    async def test_native_failure_exposes_type_not_private_exception(self):
        with self.assertRaises(RuntimeError):
            await self.invoke(error=RuntimeError("privacy-canary-model-error"))
        chat = next(
            span
            for span in self.exporter.get_finished_spans()
            if span.attributes.get("gen_ai.operation.name") == "chat"
        )
        self.assertEqual(chat.status.status_code, StatusCode.ERROR)
        self.assertEqual(chat.attributes["error.type"], "RuntimeError")
        self.assertNotIn("privacy-canary", chat.to_json())
        self.assertFalse(chat.events)
