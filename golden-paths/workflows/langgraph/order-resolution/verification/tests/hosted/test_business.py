import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx

from order_resolution_langgraph.business import AmbiguousWrite, BusinessClient, Caller
from order_resolution_langgraph.graph import ReviewDecision


class BusinessClientTest(unittest.IsolatedAsyncioTestCase):
    async def test_claim_uses_exact_invocation_and_returns_only_app_thread(self):
        case_id, thread_id, app_id, continuation_id = uuid4(), uuid4(), uuid4(), uuid4()
        requests = []

        def respond(request):
            requests.append(request)
            return httpx.Response(200, json={
                "thread_id": str(thread_id), "continuation_id": str(continuation_id),
            })

        credential = SimpleNamespace(get_token=AsyncMock(return_value=SimpleNamespace(token="synthetic")))
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            client = BusinessClient(
                "https://api.example.test/api/internal/hosted/v1", f"api://{app_id}/.default",
                credential, Caller("caller", "session", "call"), http, AsyncMock(),
            )
            decision = ReviewDecision(
                case_id=case_id, proposal_version=1, action="partial_refund_10",
                destination_id="synthetic-refund", handle="ordr-delegated-example",
                channel="foundry-responses", decision="approved", conversation_id="conversation",
            )
            self.assertEqual(await client.claim_review(decision), str(thread_id))
            await client.apply_review(decision)
        request = requests[0]
        self.assertEqual(request.url.path, f"/api/internal/hosted/v1/cases/{case_id}/review/claim")
        body = json.loads(request.content)
        self.assertEqual(body["platform_call_id"], "call")
        self.assertEqual(body["decision"], "approved")
        self.assertNotIn("thread_id", body)
        self.assertNotIn("case_id", body)
        self.assertEqual(request.headers["authorization"], "Bearer synthetic")
        self.assertEqual(requests[1].headers["X-Review-Continuation"], str(continuation_id))

    async def test_ambiguous_write_fails_closed_without_retry(self):
        attempts = 0

        def respond(request):
            nonlocal attempts
            attempts += 1
            return httpx.Response(503)

        credential = SimpleNamespace(get_token=AsyncMock(return_value=SimpleNamespace(token="synthetic")))
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            client = BusinessClient(
                "https://api.example.test/api/internal/hosted/v1", f"api://{uuid4()}/.default",
                credential, Caller("caller", "session", "call"), http, AsyncMock(),
            )
            with self.assertRaises(AmbiguousWrite):
                await client.apply_automatic(str(uuid4()), "conversation")
        self.assertEqual(attempts, 1)

    def test_requires_exact_tls_endpoint_and_scope(self):
        credential = SimpleNamespace()
        for endpoint, scope in (
            ("http://api.example.test/api/internal/hosted/v1", f"api://{uuid4()}/.default"),
            ("https://api.example.test/api/internal/hosted/v1", "api://bad/.default"),
        ):
            with self.subTest(endpoint=endpoint), self.assertRaises(ValueError):
                BusinessClient(endpoint, scope, credential, Caller("a", "b", "c"), None, AsyncMock())


if __name__ == "__main__":
    unittest.main()
