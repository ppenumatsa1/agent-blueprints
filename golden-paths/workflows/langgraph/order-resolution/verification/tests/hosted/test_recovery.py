import asyncio
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx

from order_resolution_langgraph.business import AmbiguousWrite
from order_resolution_langgraph.recovery import RecoveryClient, RecoveryWorker
from order_resolution_langgraph.review_lock import ReviewLockBusy
from order_resolution_langgraph.server import RecoveryLifecycle


def command(conversation="conversation"):
    return {
        "platform_user_id": "original-user", "platform_session_id": "original-session",
        "platform_call_id": "original-call", "conversation_id": conversation,
        "channel": "foundry-responses", "proposal_version": 1,
        "action": "partial_refund_10", "destination_id": "synthetic-refund",
        "handle": "ordr-delegated-synthetic", "decision": "approved",
    }


class RecoveryClientTest(unittest.IsolatedAsyncioTestCase):
    async def test_lost_rotation_receipt_is_reconciled_without_reposting(self):
        case_id, thread, original, rotated = (str(uuid4()) for _ in range(4))
        captured = []
        attempt = None
        def respond(request):
            nonlocal attempt
            captured.append(request.method)
            if request.method == "POST":
                body = json.loads(request.content)
                self.assertEqual(body["expected_continuation_id"], original)
                attempt = body["attempt_id"]
                raise httpx.ReadTimeout("synthetic acknowledgment loss", request=request)
            return httpx.Response(200, json={
                "thread_id": thread, "continuation_id": rotated if attempt else original,
                "attempt_id": attempt, "command": command(),
            })

        credential = SimpleNamespace(get_token=AsyncMock(return_value=SimpleNamespace(token="synthetic")))
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            client = RecoveryClient(
                "https://api.example.test/api/internal/hosted/v1",
                f"api://{uuid4()}/.default", credential, http,
            )
            result = await client.recover(case_id)
        self.assertEqual(captured, ["GET", "POST", "GET"])
        self.assertEqual(result[0:2], (thread, rotated))
        self.assertEqual(result[2].call_id, "original-call")
        self.assertEqual(str(result[3].case_id), case_id)

    async def test_unmatched_rotation_receipt_fails_closed(self):
        case_id, thread, original = (str(uuid4()) for _ in range(3))
        methods = []

        def respond(request):
            methods.append(request.method)
            if request.method == "POST":
                raise httpx.ReadTimeout("synthetic acknowledgment loss", request=request)
            return httpx.Response(200, json={
                "thread_id": thread, "continuation_id": original,
                "attempt_id": None, "command": command(),
            })

        credential = SimpleNamespace(get_token=AsyncMock(return_value=SimpleNamespace(token="synthetic")))
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            client = RecoveryClient(
                "https://api.example.test/api/internal/hosted/v1",
                f"api://{uuid4()}/.default", credential, http,
            )
            with self.assertRaises(AmbiguousWrite):
                await client.recover(case_id)
        self.assertEqual(methods, ["GET", "POST", "GET"])

    async def test_changed_binding_during_rotation_is_rejected(self):
        case_id, thread, original, rotated = (str(uuid4()) for _ in range(4))

        def respond(request):
            if request.method == "GET":
                return httpx.Response(200, json={
                    "thread_id": thread, "continuation_id": original,
                    "attempt_id": None, "command": command("original"),
                })
            attempt = json.loads(request.content)["attempt_id"]
            return httpx.Response(200, json={
                "thread_id": thread, "continuation_id": rotated,
                "attempt_id": attempt, "command": command("changed"),
            })

        credential = SimpleNamespace(get_token=AsyncMock(return_value=SimpleNamespace(token="synthetic")))
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            client = RecoveryClient(
                "https://api.example.test/api/internal/hosted/v1",
                f"api://{uuid4()}/.default", credential, http,
            )
            with self.assertRaises(AmbiguousWrite):
                await client.recover(case_id)

    async def test_recovery_worker_starts_and_stops_with_host_lifespan(self):
        started = asyncio.Event()
        stopped = asyncio.Event()
        messages = asyncio.Queue()
        sent = []

        async def worker():
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()

        async def host(scope, receive, send):
            self.assertEqual((await receive())["type"], "lifespan.startup")
            await send({"type": "lifespan.startup.complete"})
            self.assertEqual((await receive())["type"], "lifespan.shutdown")
            await send({"type": "lifespan.shutdown.complete"})

        async def send(message):
            sent.append(message["type"])

        await messages.put({"type": "lifespan.startup"})
        with patch("order_resolution_langgraph.server._run_recovery", worker):
            lifespan = asyncio.create_task(RecoveryLifecycle(host)(
                {"type": "lifespan"}, messages.get, send
            ))
            await asyncio.wait_for(started.wait(), timeout=5)
            await messages.put({"type": "lifespan.shutdown"})
            await asyncio.wait_for(lifespan, timeout=5)
        self.assertTrue(stopped.is_set())
        self.assertEqual(sent, ["lifespan.startup.complete", "lifespan.shutdown.complete"])

    async def test_live_case_is_deferred_not_permanently_blocked(self):
        case_id = str(uuid4())
        client = SimpleNamespace(list_cases=AsyncMock(return_value=([case_id], None)))
        worker = RecoveryWorker(client, None)
        worker.recover_case = AsyncMock(side_effect=ReviewLockBusy("busy"))
        await worker.scan()
        self.assertNotIn(case_id, worker.blocked)
        await worker.scan()
        self.assertEqual(worker.recover_case.await_count, 2)
