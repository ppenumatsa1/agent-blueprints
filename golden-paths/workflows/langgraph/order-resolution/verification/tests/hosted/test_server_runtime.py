"""Exercise the native adapter and graph with synthetic application services."""

import asyncio
import json
import os
import tempfile
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx
from langgraph.checkpoint.memory import InMemorySaver

from order_resolution_langgraph import server
from test_runtime import RuntimeServices, in_memory_lock


class ServerRuntimeTest(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_context_and_parse_are_safely_attributed(self):
        private = "private-token-or-payload"
        for boundary in ("caller_context", "parse"):
            with self.subTest(boundary=boundary):
                context = SimpleNamespace(user_id=private, session_id="session", call_id="call")
                if boundary == "caller_context":
                    context.call_id = ""
                request = {"metadata": {"operation": "fresh_review"}, "input": private}
                with patch.object(server, "get_request_context", return_value=context):
                    with self.assertLogs("order_resolution_langgraph.tracing", level="WARNING") as logs:
                        with self.assertRaises((PermissionError, ValueError)):
                            await server._run_turn(request, SimpleNamespace(conversation_id=None))
                text = "\n".join(record.getMessage() for record in logs.records)
                self.assertIn(f"phase={boundary} state=failed", text)
                self.assertNotIn(private, text)

    async def test_native_background_start_and_delegated_review(self):
        case_id = str(uuid4())
        services = RuntimeServices(case_id)
        saver = InMemorySaver()

        @asynccontextmanager
        async def open_saver(_settings):
            yield saver

        class Credential:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return None

        verify = AsyncMock()
        headers = {
            "x-agent-user-id": "synthetic-owner",
            "x-agent-session-id": "synthetic-session",
            "x-agent-foundry-call-id": "synthetic-start-call",
        }
        runtime_type = server.OrderResolutionRuntime
        with (
            tempfile.TemporaryDirectory(prefix="langgraph-server-test-") as root,
            patch.dict(os.environ, {
                "AGENTSERVER_STATE_ROOT": root,
                "ORDER_RESOLUTION_API_ENDPOINT": "https://example.test/api/internal/hosted/v1",
                "ORDER_RESOLUTION_API_SCOPE": "api://00000000-0000-0000-0000-000000000001/.default",
            }),
            patch.object(server, "_database", return_value=object()),
            patch.object(server, "ManagedIdentityCredential", return_value=Credential()),
            patch.object(server, "BusinessClient", return_value=services),
            patch.object(server, "open_checkpoint_saver", open_saver),
            patch.object(server, "verify_delegated_review", verify),
            patch.object(
                server, "OrderResolutionRuntime",
                side_effect=lambda *args, **kwargs: runtime_type(
                    *args, **kwargs, lock_factory=in_memory_lock
                ),
            ),
        ):
            app = server.create_host()
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                start = await client.post("/responses", headers=headers, json={
                    "input": json.dumps({"case_id": case_id}),
                    "conversation": {"id": "conversation"}, "metadata": {"operation_id": "id"},
                    "background": True, "store": True, "stream": False,
                })
                self.assertEqual(start.status_code, 200)
                response_id = start.json()["id"]
                for _ in range(100):
                    await asyncio.sleep(0.01)
                    result = await client.get(f"/responses/{response_id}", headers=headers)
                    if result.json().get("status") not in ("queued", "in_progress"):
                        break
                self.assertEqual(result.json()["status"], "completed")
                pending = json.loads(result.json()["output"][0]["content"][0]["text"])
                self.assertEqual(pending, {"case_id": case_id, "decision": "pending"})

                review = {
                    "case_id": case_id, "proposal_version": 1, "action": "partial_refund_10",
                    "destination_id": "synthetic-refund", "handle": services.request_id,
                    "channel": "foundry-responses", "decision": "approved",
                    "conversation_id": "conversation",
                }
                reviewer = headers | {
                    "x-agent-user-id": "synthetic-reviewer",
                    "x-agent-foundry-call-id": "synthetic-review-call",
                }
                response = await client.post("/responses", headers=reviewer, json={
                    "input": json.dumps(review), "metadata": {"operation": "fresh_review"},
                    "background": False, "store": False, "stream": False,
                })
                self.assertEqual(response.status_code, 200)
                output = json.loads(response.json()["output"][0]["content"][0]["text"])
                self.assertEqual(output, {"case_id": case_id, "decision": "approved"})
        self.assertEqual(services.effects, ["approved"])
        verify.assert_awaited_once()
        self.assertEqual(verify.await_args.kwargs["caller_user_id"], "synthetic-reviewer")


if __name__ == "__main__":
    unittest.main()
