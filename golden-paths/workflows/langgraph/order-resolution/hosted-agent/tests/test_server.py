import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx

from order_resolution_langgraph import server


class ServerTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        state = tempfile.TemporaryDirectory(prefix="langgraph-host-test-")
        cls.addClassCleanup(state.cleanup)
        env = patch.dict(os.environ, {
            "AGENTSERVER_STATE_ROOT": state.name, "ORDER_RESOLUTION_HOST_MODE": "workflow",
        })
        env.start()
        cls.addClassCleanup(env.stop)
        cls.app = server.create_host()

    async def test_native_response_contains_runtime_output(self):
        output = {"case_id": "00000000-0000-0000-0000-000000000001", "decision": "failed",
                  "failure_code": "policy_evidence_invalid"}
        with patch.object(server, "_run_turn", new=AsyncMock(return_value=output)):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/responses", json={"input": "{}", "store": False, "stream": False}
                )
        self.assertEqual(response.status_code, 200)
        item = response.json()["output"][0]
        self.assertEqual(item["type"], "message")
        self.assertEqual(json.loads(item["content"][0]["text"]), output)

    async def test_internal_error_is_sanitized(self):
        with patch.object(
            server, "_run_turn", new=AsyncMock(side_effect=RuntimeError("secret-handle"))
        ):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/responses", json={"input": "{}", "store": False, "stream": False}
                )
        self.assertGreaterEqual(response.status_code, 400)
        self.assertNotIn("secret-handle", response.text)

    async def test_workload_turn_binds_platform_identity(self):
        case_id = str(uuid4())
        caller = SimpleNamespace(user_id="user", session_id="session", call_id="call")
        runtime = SimpleNamespace(start=AsyncMock(return_value={"decision": "pending"}))

        class AsyncResource:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return None

        business = unittest.mock.Mock(return_value=object())
        request = {
            "background": True, "store": True, "metadata": {"operation_id": "id"},
            "conversation": {"id": "conversation"}, "input": json.dumps({"case_id": case_id}),
        }
        with (
            patch.dict(os.environ, {
                "ORDER_RESOLUTION_API_ENDPOINT": "https://example.test/api/internal/hosted/v1",
                "ORDER_RESOLUTION_API_SCOPE": "api://00000000-0000-0000-0000-000000000001/.default",
            }),
            patch.object(server, "get_request_context", return_value=caller),
            patch.object(server, "_database", return_value=object()),
            patch.object(server, "ManagedIdentityCredential", return_value=AsyncResource()),
            patch.object(server.httpx, "AsyncClient", return_value=AsyncResource()),
            patch.object(server, "BusinessClient", business),
            patch.object(server, "OrderResolutionRuntime", return_value=runtime),
        ):
            result = await server._run_turn(request, SimpleNamespace(conversation_id="conversation"))
        self.assertEqual(result, {"decision": "pending"})
        runtime.start.assert_awaited_once_with(case_id, "conversation")
        bound = business.call_args.args[3]
        self.assertEqual((bound.user_id, bound.session_id, bound.call_id), ("user", "session", "call"))

    async def test_missing_platform_identity_is_rejected(self):
        caller = SimpleNamespace(user_id=None, session_id="session", call_id="call")
        with (
            patch.object(server, "get_request_context", return_value=caller),
            patch.object(server, "_database") as database,
            patch.object(server, "BusinessClient") as business,
        ):
            with self.assertRaises(PermissionError):
                await server._run_turn({}, SimpleNamespace(conversation_id=None))
        database.assert_not_called()
        business.assert_not_called()

    async def test_unbound_http_request_is_rejected_before_authority_or_checkpoint(self):
        with (
            patch.object(server, "_database") as database,
            patch.object(server, "BusinessClient") as business,
        ):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/responses", json={"input": "synthetic-secret", "store": False, "stream": False}
                )
        self.assertGreaterEqual(response.status_code, 400)
        self.assertNotIn("synthetic-secret", response.text)
        database.assert_not_called()
        business.assert_not_called()

    async def test_workflow_lifespan_still_runs_recovery(self):
        recovering = asyncio.Event()
        shutdown = asyncio.Event()
        messages = []

        async def recovery():
            recovering.set()
            await asyncio.Event().wait()

        async def receive():
            if not messages:
                return {"type": "lifespan.startup"}
            await shutdown.wait()
            return {"type": "lifespan.shutdown"}

        async def send(message):
            messages.append(message["type"])

        with patch.object(server, "_run_recovery", new=recovery):
            lifecycle = asyncio.create_task(
                self.app({"type": "lifespan", "asgi": {"version": "3.0"}}, receive, send)
            )
            try:
                await asyncio.wait_for(recovering.wait(), timeout=10)
            finally:
                shutdown.set()
                await asyncio.wait_for(lifecycle, timeout=10)
        self.assertEqual(messages, ["lifespan.startup.complete", "lifespan.shutdown.complete"])


class BootstrapTest(unittest.IsolatedAsyncioTestCase):
    def test_native_bootstrap_without_workflow_dependencies(self):
        process = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("bootstrap_probe.py")), "-v"],
            env=os.environ.copy(), text=True, capture_output=True, timeout=60,
        )
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)

    async def test_boundary_does_not_read_invocation_body_or_accept_websocket(self):
        downstream = AsyncMock()
        receive = AsyncMock(side_effect=AssertionError("Request body must not be read."))
        send = AsyncMock()
        boundary = server.BootstrapBoundary(downstream)
        await boundary({"type": "http", "method": "POST", "path": "/responses"}, receive, send)
        self.assertEqual(send.await_args_list[0].args[0]["status"], 503)
        send.reset_mock()
        await boundary({"type": "websocket", "path": "/responses"}, receive, send)
        send.assert_awaited_once_with({"type": "websocket.close", "code": 1008})
        receive.assert_not_awaited()
        downstream.assert_not_awaited()

    def test_unknown_host_mode_fails_closed(self):
        for mode in ("", "Bootstrap", "true", "workflows"):
            with self.subTest(mode=mode), patch.dict(
                os.environ, {"ORDER_RESOLUTION_HOST_MODE": mode}
            ):
                with self.assertRaisesRegex(ValueError, "ORDER_RESOLUTION_HOST_MODE"):
                    server.validate_environment()
                with self.assertRaisesRegex(ValueError, "ORDER_RESOLUTION_HOST_MODE"):
                    server.create_host()

    def test_default_and_explicit_workflow_still_require_configuration(self):
        for settings in ({}, {"ORDER_RESOLUTION_HOST_MODE": "workflow"}):
            with self.subTest(settings=settings), patch.dict(os.environ, settings, clear=True):
                with self.assertRaisesRegex(ValueError, "ORDER_RESOLUTION_CHECKPOINT_HOST"):
                    server.validate_environment()


if __name__ == "__main__":
    unittest.main()
