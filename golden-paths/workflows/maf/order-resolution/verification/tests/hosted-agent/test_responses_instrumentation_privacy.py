import os
import json
import subprocess
import sys
import unittest


_PROBE = r"""
import asyncio
import json
import httpx
from azure.core.settings import settings
from azure.ai.projects.telemetry._responses_instrumentor import ResponsesInstrumentor
from azure.ai.projects.telemetry import _utils
from openai import AsyncOpenAI
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from order_resolution_hosted.azure_core_tracing import PrivacyAzureSpan

provider = TracerProvider()
exporter = InMemorySpanExporter()
provider.add_span_processor(SimpleSpanProcessor(exporter))
trace.set_tracer_provider(provider)
settings.tracing_implementation = PrivacyAzureSpan
_utils._span_impl_type = PrivacyAzureSpan
instrumentor = ResponsesInstrumentor()
instrumentor.instrument(enable_content_recording=False)

async def handler(request):
    return httpx.Response(500, json={"error": {"message": "synthetic-error-canary"}})

async def run():
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as transport:
        client = AsyncOpenAI(
            api_key="synthetic-key", base_url="https://synthetic.invalid/v1",
            http_client=transport, max_retries=0,
        )
        try:
            await client.responses.create(
                model="synthetic-model", input="synthetic-input-canary"
            )
        except Exception:
            pass
        else:
            raise AssertionError("Expected the synthetic service failure")
        await client.close()

asyncio.run(run())
spans = exporter.get_finished_spans()
serialized = " ".join(span.to_json() for span in spans)
print(json.dumps({
    "instrumented": instrumentor.is_instrumented(),
    "spans": len(spans),
    "input_leaked": "synthetic-input-canary" in serialized,
    "error_leaked": "synthetic-error-canary" in serialized,
}))
instrumentor.uninstrument()
provider.shutdown()
"""


class ResponsesInstrumentationPrivacyTests(unittest.TestCase):
    def run_probe(self, enabled):
        env = os.environ.copy()
        env["AZURE_TRACING_GEN_AI_INSTRUMENT_RESPONSES_API"] = str(enabled).lower()
        env["OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT"] = "false"
        result = subprocess.run(
            [sys.executable, "-c", _PROBE],
            env=env,
            capture_output=True,
            text=True,
            timeout=90,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_native_instrumentor_exposes_error_even_when_content_disabled(self):
        result = self.run_probe(True)
        self.assertTrue(result["instrumented"])
        self.assertGreater(result["spans"], 0)
        self.assertFalse(result["input_leaked"])
        self.assertTrue(result["error_leaked"])

    def test_native_opt_out_disables_responses_export(self):
        result = self.run_probe(False)
        self.assertFalse(result["instrumented"])
        self.assertEqual(result["spans"], 0)
        self.assertFalse(result["error_leaked"])
