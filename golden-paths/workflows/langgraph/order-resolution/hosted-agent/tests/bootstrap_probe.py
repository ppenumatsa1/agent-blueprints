"""Verify a native bootstrap host in its own observability process."""

import asyncio
import os
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from order_resolution_langgraph import server


class BootstrapProbe(unittest.IsolatedAsyncioTestCase):
    async def test_health_and_inert_boundary(self):
        with tempfile.TemporaryDirectory(prefix="langgraph-bootstrap-") as state:
            with (
                patch.dict(os.environ, {
                    "ORDER_RESOLUTION_HOST_MODE": "bootstrap",
                    "AGENTSERVER_STATE_ROOT": state,
                }, clear=True),
                patch.object(server, "_database") as database,
                patch.object(server, "validate_business_settings") as business_settings,
                patch.object(server, "validate_toolbox_configuration") as toolbox_settings,
                patch.object(server, "ManagedIdentityCredential") as credential,
                patch.object(server, "BusinessClient") as business,
                patch.object(server, "OrderResolutionRuntime") as runtime,
                patch.object(server, "_run_turn", new=AsyncMock()) as turn,
                patch.object(server, "_run_recovery", new=AsyncMock()) as recovery,
            ):
                server.validate_environment()
                app = server.create_host()
                # The captured mode cannot be changed on a running host.
                os.environ["ORDER_RESOLUTION_HOST_MODE"] = "workflow"
                started = asyncio.Event()
                shutdown = asyncio.Event()
                lifecycle_messages = []

                async def receive():
                    if not started.is_set():
                        return {"type": "lifespan.startup"}
                    await shutdown.wait()
                    return {"type": "lifespan.shutdown"}

                async def send(message):
                    lifecycle_messages.append(message["type"])
                    if message["type"] == "lifespan.startup.complete":
                        started.set()

                lifecycle = asyncio.create_task(
                    app({"type": "lifespan", "asgi": {"version": "3.0"}}, receive, send)
                )
                try:
                    await asyncio.wait_for(started.wait(), timeout=10)
                    async with httpx.AsyncClient(
                        transport=httpx.ASGITransport(app=app), base_url="http://test"
                    ) as client:
                        self.assertEqual((await client.get("/readiness")).status_code, 200)
                        for method, path in (
                            ("POST", "/responses"), ("GET", "/responses/existing"),
                            ("POST", "/responses/existing/cancel"),
                            ("POST", "/conversations"), ("GET", "/sessions"),
                            ("POST", "/files"), ("POST", "/readiness"),
                            ("GET", "/readiness/"), ("GET", "/unknown"),
                        ):
                            with self.subTest(method=method, path=path):
                                response = await client.request(
                                    method, path, content=b"synthetic-private-input"
                                )
                                self.assertEqual(response.status_code, 503)
                                self.assertEqual(response.headers["cache-control"], "no-store")
                                self.assertNotIn("synthetic-private-input", response.text)
                                self.assertNotIn("id", response.json())
                finally:
                    shutdown.set()
                    await asyncio.wait_for(lifecycle, timeout=10)
                self.assertEqual(
                    lifecycle_messages, ["lifespan.startup.complete", "lifespan.shutdown.complete"]
                )
                for dependency in (
                    database, business_settings, toolbox_settings, credential, business, runtime,
                ):
                    dependency.assert_not_called()
                recovery.assert_not_awaited()
                turn.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
