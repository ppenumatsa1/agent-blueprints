"""Subprocess probe: capture real SDK logs and exported spans with synthetic canaries."""

import asyncio
import json
import logging
import os
import tempfile
from builtins import ExceptionGroup
from unittest.mock import patch
from types import SimpleNamespace

import httpx
from opentelemetry import trace
from opentelemetry import _logs
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from order_resolution_langgraph.graph import ReviewDecision, observed
from order_resolution_langgraph.business import BusinessClient, Caller
from order_resolution_langgraph import server
from order_resolution_langgraph.recovery import RecoveryClient
from order_resolution_langgraph.tracing import record_toolbox_failure, review_phase

CASE = "00000000-0000-0000-0000-000000000001"
CANARIES = (
    "synthetic-private-conversation",
    "synthetic-user-secret",
    "synthetic-session-secret",
    "synthetic-call-secret",
    "synthetic-approval-handle",
    "synthetic-bearer-secret",
    "synthetic-path-secret",
    "synthetic-baggage-secret",
    "deadc0de-0000-4000-8000-000000000001",
)


class Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append((record.name, dict(record.__dict__)))


async def main():
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    capture = Capture()
    captured_headers = []
    logging.getLogger().addHandler(capture)
    logging.getLogger().setLevel(logging.INFO)

    @observed("triage")
    async def actual_node(state):
        return {}

    async def synthetic_turn(request, response_context):
        await actual_node({"case_id": CASE})
        try:
            with review_phase("toolbox_call"):
                raise RuntimeError("synthetic-approval-handle synthetic-bearer-secret")
        except RuntimeError:
            pass
        record_toolbox_failure(ExceptionGroup("synthetic-bearer-secret", [
            httpx.HTTPStatusError(
                "synthetic-approval-handle synthetic-bearer-secret",
                request=httpx.Request(
                    "POST", "https://example.test/synthetic-path-secret",
                    headers={"Authorization": "Bearer synthetic-bearer-secret"},
                ),
                response=httpx.Response(
                    403, headers={"x-private": "synthetic-call-secret"},
                    content=b"synthetic-approval-handle",
                ),
            )
        ]))
        class Credential:
            async def get_token(self, scope):
                return SimpleNamespace(token="synthetic-bearer-secret")

        def respond(request):
            captured_headers.append(dict(request.headers))
            if request.url.path.endswith("/review/recover"):
                body = json.loads(request.content) if request.method == "POST" else {}
                return httpx.Response(200, json={
                    "thread_id": "00000000-0000-0000-0000-000000000003",
                    "continuation_id": (
                        "00000000-0000-0000-0000-000000000005"
                        if request.method == "POST"
                        else "00000000-0000-0000-0000-000000000004"
                    ),
                    "attempt_id": body.get("attempt_id"),
                    "command": {
                        "platform_user_id": CANARIES[1], "platform_session_id": CANARIES[2],
                        "platform_call_id": CANARIES[3], "conversation_id": CANARIES[0],
                        "channel": "foundry-responses", "proposal_version": 1,
                        "action": "partial_refund_10", "destination_id": "synthetic-refund",
                        "handle": "ordr-delegated-synthetic-approval-handle", "decision": "approved",
                    },
                })
            return httpx.Response(200, json={})

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(respond),
            trust_env=False,
        ) as client:
            await client.get(
                "https://example.test/synthetic-path-secret",
                headers={"Authorization": "Bearer synthetic-bearer-secret"},
            )
            services = BusinessClient(
                "https://example.test/api/internal/hosted/v1",
                "api://00000000-0000-0000-0000-000000000001/.default",
                Credential(), Caller("user", "session", "call"), client, None,
            )
            await services._post(CASE, "read", {"handle": "synthetic-approval-handle"})
            services.bind_continuation(CANARIES[8])
            await services.apply_review(ReviewDecision(
                case_id=CASE, proposal_version=1, action="partial_refund_10",
                destination_id="synthetic-refund", handle="ordr-delegated-synthetic-approval-handle",
                channel="foundry-responses", decision="approved", conversation_id=CANARIES[0],
            ))
            recovery = RecoveryClient(
                "https://example.test/api/internal/hosted/v1",
                "api://00000000-0000-0000-0000-000000000001/.default",
                Credential(), client,
            )
            await recovery.recover(CASE)
        return {"case_id": CASE, "decision": "pending"}

    with tempfile.TemporaryDirectory(prefix="langgraph-privacy-") as root:
        os.environ["AGENTSERVER_STATE_ROOT"] = root
        os.environ.pop("OTEL_SDK_DISABLED", None)
        with patch.object(server, "_run_turn", synthetic_turn):
            app = server.create_host()
            log_provider = _logs.get_logger_provider()
            if not isinstance(log_provider, LoggerProvider):
                raise AssertionError("The SDK logging provider was not initialized.")
            log_exporter = InMemoryLogRecordExporter()
            log_provider.add_log_record_processor(SimpleLogRecordProcessor(log_exporter))
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/responses",
                    headers={
                        "x-agent-user-id": CANARIES[1],
                        "x-agent-session-id": CANARIES[2],
                        "x-agent-foundry-call-id": CANARIES[3],
                        "authorization": "Bearer synthetic-bearer-secret",
                        "traceparent": "00-0123456789abcdef0123456789abcdef-0123456789abcdef-01",
                        "tracestate": "secret=synthetic-baggage-secret",
                        "baggage": "secret=synthetic-baggage-secret",
                    },
                    json={
                        "input": CANARIES[4], "store": False, "stream": False,
                        "conversation": {"id": CANARIES[0]},
                    },
                )
                if response.status_code != 200:
                    raise AssertionError(f"Unexpected synthetic status: {response.status_code}")
                with patch.object(
                    server, "_run_turn",
                    side_effect=RuntimeError("synthetic-approval-handle synthetic-bearer-secret"),
                ):
                    failure = await client.post(
                        "/responses", json={"input": "{}", "store": False, "stream": False}
                    )
                if failure.status_code < 400:
                    raise AssertionError("The synthetic failure was not surfaced.")
    provider.force_flush()
    log_provider.force_flush()
    spans = exporter.get_finished_spans()
    exported = json.dumps([
        {
            "name": item.name,
            "attributes": dict(item.attributes or {}),
            "events": [dict(event.attributes or {}) for event in item.events],
            "status": str(item.status),
            "resource": dict(item.resource.attributes),
            "trace_id": f"{item.context.trace_id:032x}",
            "parent": f"{item.parent.span_id:016x}" if item.parent else None,
        }
        for item in spans
    ])
    logs = "\n".join(str(record) for _, record in capture.records)
    logs += "\n".join(str(record) for record in log_exporter.get_finished_logs())
    for value in CANARIES:
        if value in logs:
            fields = sorted({
                f"{name}:{record.get('funcName')}:{key}"
                for name, record in capture.records
                for key, item in record.items()
                if value in str(item)
            })
            filters = [type(item).__name__ for item in logging.getLogger("azure.ai.agentserver").filters]
            raise AssertionError(f"Synthetic canary appeared in {fields}, filters={filters}: {value}")
        if value in exported:
            raise AssertionError(f"Synthetic canary appeared in spans: {value}")
    if not any(item.name == "order_resolution.graph" and
               item.attributes.get("order_resolution.case_id") == CASE for item in spans):
        raise AssertionError("The approved opaque case correlation was not retained.")
    if not any(item.name == "invoke_agent" and
               f"{item.context.trace_id:032x}" == "0123456789abcdef0123456789abcdef"
               for item in spans):
        raise AssertionError("W3C traceparent was not retained.")
    if not any(
        event.name == "review.boundary"
        and dict(event.attributes or {}) == {
            "phase": "toolbox_call", "state": "failed", "error": "runtime_error"
        }
        and f"{item.context.trace_id:032x}" == "0123456789abcdef0123456789abcdef"
        for item in spans for event in item.events
    ):
        raise AssertionError("The safe boundary event or its trace correlation was not retained.")
    if not any(
        event.name == "review.toolbox_failure"
        and dict(event.attributes or {}) == {
            "error.type": "HTTPStatusError", "http.response.status_code": 403, "truncated": False
        }
        and f"{item.context.trace_id:032x}" == "0123456789abcdef0123456789abcdef"
        for item in spans for event in item.events
    ):
        raise AssertionError("The safe Toolbox failure status or trace correlation was not retained.")
    if not any(
        name == "order_resolution_langgraph.tracing"
        and record.get("msg") == "review_boundary phase=%s state=%s error=%s trace_id=%s"
        and record.get("args") == (
            "toolbox_call", "failed", "runtime_error", "0123456789abcdef0123456789abcdef"
        )
        for name, record in capture.records
    ):
        raise AssertionError("The safe boundary failure log was not captured.")
    if len(captured_headers) != 5 or any(
        header in item for item in captured_headers[1:] for header in ("baggage", "tracestate")
    ):
        raise AssertionError("Unapproved propagation headers were forwarded.")
    if any(not item.get("traceparent") for item in captured_headers[1:]):
        raise AssertionError("The downstream request did not carry traceparent.")
    print("PRIVACY_PROBE_PASSED")


if __name__ == "__main__":
    asyncio.run(main())
