import asyncio
import json
import socket
import threading
import unittest
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

import httpx2
import uvicorn
from fastapi import FastAPI
from mcp import Client
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import CallToolResult

from app.order_resolution.order_mcp import create_order_mcp, with_mcp_lifespan
from app.order_resolution.tool_middleware import TrustedPrincipal
from app.order_resolution.tool_stage import (
    BoundMCPTransport,
    ToolStage,
    TrustedRunContext,
)
from tests.backend.test_order_mcp import CASE, POLICY, Identity, Service, binding
from tests.backend.test_tool_stage import ScriptedClient


class NativeMCPStageTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.service = Service()
        self.calls = []
        self.call_bindings = []
        self.events = []
        self.http_clients = []

        def server_binding(who, binding_id):
            if binding_id not in {"valid", "run-a", "run-b"}:
                return None
            return replace(
                binding(who, "valid"),
                run_id="run" if binding_id == "valid" else binding_id,
            )

        mount, mcp_lifespan = create_order_mcp(
            self.service, Identity(), binding_resolver=server_binding
        )

        async def counted(scope, receive, send):
            if scope["type"] != "http" or scope["method"] != "POST":
                return await mount(scope, receive, send)
            body = bytearray()
            while True:
                message = await receive()
                body.extend(message.get("body", b""))
                if not message.get("more_body", False):
                    break
            try:
                rpc = json.loads(body)
                if rpc.get("method") == "tools/call":
                    self.calls.append(rpc["params"])
                    self.call_bindings.append(dict(scope["headers"]).get(b"x-order-read-binding"))
            except (ValueError, AttributeError):
                pass
            delivered = False

            async def buffered():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {
                        "type": "http.request",
                        "body": bytes(body),
                        "more_body": False,
                    }
                return await receive()

            await mount(scope, buffered, send)

        @asynccontextmanager
        async def lifespan(app):
            yield

        app = FastAPI(lifespan=with_mcp_lifespan(lifespan, mcp_lifespan))
        app.mount("/api/order-tools", counted)
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        self.url = f"http://127.0.0.1:{listener.getsockname()[1]}/api/order-tools/"
        self.server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="on"))
        self.thread = threading.Thread(
            target=self.server.run, kwargs={"sockets": [listener]}, daemon=True
        )
        self.thread.start()
        self.addCleanup(listener.close)
        self.addCleanup(self.stop_server)
        for _ in range(500):
            if self.server.started or not self.thread.is_alive():
                break
            await asyncio.sleep(0.01)
        self.assertTrue(self.server.started)
        self.order = patch(
            "app.order_resolution.demo_data.get_order_summary",
            return_value={
                "order_id": "order-1",
                "status": "open",
                "customer_name": "demo",
            },
        )
        self.payment = patch(
            "app.order_resolution.demo_data.get_payment_summary",
            return_value={
                "order_id": "order-1",
                "status": "paid",
                "captured_minor": 42,
                "refunded_minor": 0,
                "currency": "USD",
                "fake_reference": "fake",
            },
        )
        self.order.start()
        self.payment.start()
        self.addCleanup(self.order.stop)
        self.addCleanup(self.payment.stop)

    def stop_server(self):
        self.server.should_exit = True
        self.thread.join(timeout=10)
        if self.thread.is_alive():
            raise RuntimeError("The MCP loopback server did not stop.")

    async def asyncTearDown(self):
        for client in self.http_clients:
            await client.aclose()

    def actor(self, subject="support"):
        roles = {
            "support": ("Workflow.User", "Order.Support"),
            "supervisor": ("Workflow.User", "Order.Supervisor"),
            "unprivileged": ("Workflow.User",),
        }
        return TrustedPrincipal(
            "tenant-a",
            subject,
            str(CASE),
            "conversation",
            roles[subject],
            datetime.now(timezone.utc) + timedelta(minutes=2),
        )

    def stage(self, actor, turns, *, resolver=None, server_binding_id=None):
        async def resolve_principal(case, conversation):
            return actor

        async def resolve_binding(who, context):
            if resolver:
                return resolver(who, context)
            return replace(self.binding(who), run_id=context.run_id, channel=context.channel)

        def client_factory(who, bound, policy):
            http = httpx2.AsyncClient(
                trust_env=False,
                headers={
                    "Authorization": f"Bearer {who.subject_id}",
                    "X-Order-Read-Binding": server_binding_id
                    or ("valid" if bound.run_id == "run" else bound.run_id),
                    "X-Order-Policy-Version": policy.version,
                    "X-Order-Policy-Digest": policy.digest,
                },
            )
            self.http_clients.append(http)
            return Client(streamable_http_client(self.url, http_client=http), cache=None)

        async def emit(event):
            self.events.append(event)

        model = ScriptedClient(turns)
        transport = BoundMCPTransport(
            binding_resolver=resolve_binding, client_factory=client_factory
        )
        return (
            ToolStage(
                policy=POLICY,
                principal_resolver=resolve_principal,
                transport=transport,
                model_factory=lambda: model,
                event_sink_factory=lambda case: emit,
                timeout_seconds=5,
                transport_timeout_seconds=5,
            ),
            model,
        )

    def binding(self, who):
        return binding(type("Fixture", (), {"subject": who.subject_id})(), "valid")

    def run_context(self, actor, *, run_id="run", channel="local"):
        now = datetime.now(timezone.utc)
        return TrustedRunContext(
            actor.tenant_id,
            actor.subject_id,
            actor.case_id,
            actor.conversation_id,
            channel,
            run_id,
            now - timedelta(seconds=1),
            now + timedelta(minutes=1),
        )

    async def run_stage(
        self, stage, *, subject="support", context=None, summary_intent="order_summary"
    ):
        return await stage.run(
            str(CASE),
            "conversation",
            summary_intent=summary_intent,
            run_context=context or self.run_context(self.actor(subject)),
        )

    async def test_real_native_middleware_dispatches_nested_host_bound_request(self):
        for subject, tool, intent in (
            ("support", "get_order_summary", "order_summary"),
            ("supervisor", "get_payment_summary", "payment_summary"),
        ):
            stage, model = self.stage(self.actor(subject), [[("call", tool, {})], []])
            outcome = await self.run_stage(stage, subject=subject, summary_intent=intent)
            self.assertEqual(outcome.status, "success")
            self.assertEqual(model.responses, 2)
            self.assertEqual(self.calls[-1]["name"], tool)
            self.assertEqual(
                self.calls[-1]["arguments"],
                {"request": {"case_id": str(CASE), "order_id": "order-1", "run_id": "run"}},
            )
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.service.data_reads, 2)
        self.assertEqual(sum(event.get("state") == "succeeded" for event in self.events), 2)

    async def test_same_user_and_case_with_crossed_server_run_does_not_read(self):
        actor = self.actor("support")
        stage, _ = self.stage(
            actor,
            [[("a", "get_order_summary", {})], []],
            server_binding_id="run-b",
        )
        result = await self.run_stage(stage, context=self.run_context(actor, run_id="run-a"))
        self.assertEqual(result.status, "failed")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.service.case_reads, 0)
        self.assertEqual(self.service.data_reads, 0)
        self.assertFalse(any(event.get("state") == "succeeded" for event in self.events))

    async def test_denial_forgery_or_cross_user_binding_never_dispatch(self):
        now = datetime.now(timezone.utc)
        cases = [
            ("support", ("a", "get_payment_summary", {}), None),
            ("unprivileged", ("a", "get_order_summary", {}), None),
            (
                "supervisor",
                ("a", "get_order_summary", {"request": {"order_id": "other"}}),
                None,
            ),
            (
                "supervisor",
                ("a", "get_order_summary", {"roles": ["Order.Supervisor"]}),
                None,
            ),
            ("supervisor", ("a", "get_unknown", {}), None),
            (
                "supervisor",
                ("a", "get_order_summary", {}),
                lambda who, context: replace(self.binding(who), subject="support"),
            ),
            (
                "supervisor",
                ("a", "get_order_summary", {}),
                lambda who, context: replace(self.binding(who), case_id=uuid4()),
            ),
            (
                "supervisor",
                ("a", "get_order_summary", {}),
                lambda who, context: replace(self.binding(who), order_id="../bad"),
            ),
            (
                "supervisor",
                ("a", "get_order_summary", {}),
                lambda who, context: replace(
                    self.binding(who), expires_at=now - timedelta(seconds=1)
                ),
            ),
            ("supervisor", ("a", "get_order_summary", {}), lambda who, context: None),
        ]
        for subject, call, resolver in cases:
            with self.subTest(subject=subject, call=call, resolver=resolver):
                stage, _ = self.stage(self.actor(subject), [[call]], resolver=resolver)
                outcome = await self.run_stage(stage, subject=subject)
                self.assertIn(outcome.status, ("failed", "denied"))
        self.assertEqual(self.calls, [])
        self.assertEqual(self.http_clients, [])
        self.assertEqual(self.service.data_reads, 0)

    async def test_server_rejection_is_not_reported_as_success(self):
        stage, _ = self.stage(self.actor("support"), [[("a", "get_order_summary", {})]])
        with patch(
            "app.order_resolution.demo_data.get_order_summary",
            return_value={
                "order_id": "other",
                "status": "open",
                "customer_name": "demo",
            },
        ):
            outcome = await self.run_stage(stage)
        self.assertEqual(outcome.status, "failed")
        self.assertEqual(len(self.calls), 1)
        self.assertFalse(any(event.get("state") == "succeeded" for event in self.events))

    async def test_missing_or_mismatched_run_context_denies_before_model(self):
        actor = self.actor()
        context = self.run_context(actor, run_id="run-a")
        for invalid in (
            None,
            replace(context, tenant_id="other"),
            replace(context, subject_id="supervisor"),
            replace(context, case_id=str(uuid4())),
            replace(context, conversation_id="other"),
            replace(context, run_id=""),
            replace(context, channel=""),
            replace(context, expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)),
        ):
            stage, model = self.stage(actor, [[("a", "get_order_summary", {})]])
            outcome = await stage.run(
                str(CASE),
                "conversation",
                summary_intent="order_summary",
                run_context=invalid,
            )
            self.assertEqual(outcome.status, "denied")
            self.assertEqual(model.responses, 0)
        self.assertEqual(self.http_clients, [])
        self.assertEqual(self.calls, [])

    async def test_crossed_same_conversation_run_or_channel_never_dispatches(self):
        actor = self.actor()
        expected = self.run_context(actor, run_id="run-a")
        seen = []

        for changes in ({"run_id": "run-b"}, {"channel": "other"}):

            def crossed(who, context):
                seen.append(context)
                return replace(
                    self.binding(who),
                    **({"run_id": context.run_id, "channel": context.channel} | changes),
                )

            stage, _ = self.stage(actor, [[("a", "get_order_summary", {})]], resolver=crossed)
            outcome = await self.run_stage(stage, context=expected)
            self.assertEqual(outcome.status, "failed")
        self.assertEqual(seen, [expected, expected])
        self.assertEqual(self.http_clients, [])
        self.assertEqual(self.calls, [])

    async def test_overlapping_same_conversation_runs_keep_separate_contexts(self):
        actor = self.actor()
        stage_a, _ = self.stage(actor, [[("a", "get_order_summary", {})], []])
        stage_b, _ = self.stage(actor, [[("b", "get_order_summary", {})], []])
        stage_b.transport = stage_a.transport
        results = await asyncio.gather(
            self.run_stage(stage_a, context=self.run_context(actor, run_id="run-a")),
            self.run_stage(stage_b, context=self.run_context(actor, run_id="run-b")),
        )
        self.assertEqual([result.status for result in results], ["success", "success"])
        self.assertCountEqual(self.call_bindings, [b"run-a", b"run-b"])
        self.assertEqual(len(self.calls), 2)

    async def test_binding_expiring_during_connection_never_dispatches(self):
        actor = self.actor()

        def short_binding(who, context):
            now = datetime.now(timezone.utc)
            return replace(
                self.binding(who),
                issued_at=now,
                expires_at=now + timedelta(milliseconds=50),
            )

        enter = Client.__aenter__

        async def delayed_enter(client):
            await asyncio.sleep(0.1)
            return await enter(client)

        stage, _ = self.stage(actor, [[("a", "get_order_summary", {})]], resolver=short_binding)
        with patch.object(Client, "__aenter__", delayed_enter):
            result = await self.run_stage(stage)
        self.assertEqual(result.status, "failed")
        self.assertEqual(self.calls, [])
        self.assertEqual(self.service.data_reads, 0)

    async def test_run_context_expiring_during_connection_never_dispatches(self):
        actor = self.actor()
        context = replace(
            self.run_context(actor),
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=2),
        )
        enter = Client.__aenter__
        entered = False

        async def delayed_enter(client):
            nonlocal entered
            entered = True
            await asyncio.sleep(2.1)
            return await enter(client)

        stage, _ = self.stage(actor, [[("a", "get_order_summary", {})]])
        with patch.object(Client, "__aenter__", delayed_enter):
            result = await self.run_stage(stage, context=context)
        self.assertTrue(entered)
        self.assertEqual(result.status, "failed")
        self.assertEqual(self.calls, [])

    async def test_malformed_or_wrong_order_response_never_succeeds(self):
        for payload in (
            {"order_id": "other", "status": "open", "customer_name": "demo"},
            {
                "order_id": "order-1",
                "status": "open",
                "customer_name": "demo",
                "extra": True,
            },
        ):

            async def forged_response(*args, **kwargs):
                return CallToolResult(content=[], structuredContent=payload)

            stage, _ = self.stage(self.actor(), [[("a", "get_order_summary", {})]])
            with patch.object(ClientSession, "call_tool", forged_response):
                result = await self.run_stage(stage)
            self.assertEqual(result.status, "failed")
        self.assertFalse(any(event.get("state") == "succeeded" for event in self.events))

    async def test_concurrent_users_keep_separate_authority(self):
        support, _ = self.stage(self.actor("support"), [[("a", "get_order_summary", {})], []])
        supervisor, _ = self.stage(
            self.actor("supervisor"), [[("b", "get_payment_summary", {})], []]
        )
        denied, _ = self.stage(self.actor("support"), [[("c", "get_payment_summary", {})]])
        results = await asyncio.gather(
            *(
                self.run_stage(stage, subject=subject, summary_intent=intent)
                for stage, subject, intent in (
                    (support, "support", "order_summary"),
                    (supervisor, "supervisor", "payment_summary"),
                    (denied, "support", "payment_summary"),
                )
            )
        )
        self.assertEqual([result.status for result in results], ["success", "success", "denied"])
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.service.data_reads, 2)
