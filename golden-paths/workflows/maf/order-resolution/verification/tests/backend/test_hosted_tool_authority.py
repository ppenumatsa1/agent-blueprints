import os
import asyncio
import socket
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import psycopg
import httpx2
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from app.domain.errors import AccessDenied, AuthenticationFailed
from app.domain.models import Principal
from app.infrastructure.identity import AuthenticatedRequest
from app.order_resolution import demo_data, migrations, seed_demo_data
from app.order_resolution.hosted_tools import HostedToolRepository
from app.order_resolution.persistence import OrderResolutionStore
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.tool_contracts import ReadRequest
from app.order_resolution.order_mcp import create_order_mcp, with_mcp_lifespan
from app.order_resolution.tool_contracts import VerifiedReadBinding
from app.order_resolution.tool_middleware import TrustedPrincipal
from app.order_resolution.tool_policy import load_policy_path
from app.order_resolution.tool_stage import BoundMCPTransport, ToolStage, TrustedRunContext
from tests.backend.test_order_resolution import payload
from tests.backend.test_security import scoped_url
from tests.backend.test_tool_stage import ScriptedClient


@unittest.skipUnless(os.environ.get("MAF_TEST_DATABASE_URL"), "isolated PostgreSQL required")
class HostedToolAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.base = os.environ["MAF_TEST_DATABASE_URL"]
        self.schema = "hosted_tools_" + uuid4().hex
        with psycopg.connect(self.base, autocommit=True) as connection:
            connection.execute(
                psycopg.sql.SQL("CREATE SCHEMA {}").format(psycopg.sql.Identifier(self.schema))
            )
        self.addCleanup(self.drop_schema)
        self.dsn = scoped_url(self.base, self.schema)
        migrations.upgrade(self.dsn)
        self.store = OrderResolutionStore(self.dsn)
        self.addCleanup(self.store.close)
        self.tenant = "synthetic-" + uuid4().hex
        with self.store.connect() as connection:
            seed_demo_data.seed(connection, tenant_id=self.tenant)
        self.actor = Principal(
            self.tenant,
            "owner",
            frozenset({"workflow.read", "workflow.write"}),
            frozenset({"Workflow.User", "Order.Supervisor"}),
            token_expires_at=datetime.now(timezone.utc) + timedelta(minutes=3),
        )
        self.case = self.store.create(
            self.actor,
            "reviewer",
            OrderResolutionRules().normalize_input(payload(order_id=seed_demo_data.ORDER_ID)),
            uuid4().hex,
            "a" * 64,
            demo_order_id=seed_demo_data.ORDER_ID,
        )
        self.flag = patch.dict(os.environ, {"ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED": "true"})
        self.flag.start()
        self.addCleanup(self.flag.stop)
        self.body = {
            "platform_user_id": "platform-user",
            "platform_session_id": "platform-session",
            "platform_call_id": "original-call",
            "conversation_id": "conversation",
            "channel": "foundry-responses",
        }
        self.repository = HostedToolRepository(self.store)

    def drop_schema(self):
        with psycopg.connect(self.base, autocommit=True) as connection:
            connection.execute(
                psycopg.sql.SQL("DROP SCHEMA {} CASCADE").format(
                    psycopg.sql.Identifier(self.schema)
                )
            )

    def grant(self, actor=None):
        self.store.bind_hosted_principal(
            self.case.id,
            actor or self.actor,
            conversation_id="conversation",
            principal_kind="owner",
        )
        return self.repository.claim(self.case.id, self.body)

    def request(self, authority):
        return ReadRequest(
            case_id=self.case.id,
            order_id=seed_demo_data.ORDER_ID,
            run_id=str(authority["run_id"]),
        )

    def test_owner_binding_and_original_human_expiry_are_atomic_and_immutable(self):
        with self.assertRaises(AccessDenied):
            self.grant(replace(self.actor, token_expires_at=None))
        with self.store.connect() as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT 1 FROM order_resolution_hosted_bindings WHERE case_id=%s",
                    (self.case.id,),
                ).fetchone()
            )
        authority = self.grant()
        self.assertEqual(authority["expires_at"], self.actor.token_expires_at)
        self.assertEqual(self.grant()["run_id"], authority["run_id"])
        for key in (
            "platform_user_id",
            "platform_session_id",
            "platform_call_id",
            "conversation_id",
        ):
            with self.subTest(key=key), self.assertRaises(AccessDenied):
                self.repository.claim(self.case.id, {**self.body, key: "crossed"})

    def test_missing_grant_crossed_owner_and_order_never_read(self):
        with self.assertRaises(AccessDenied):
            self.repository.authority(self.case.id, self.body)
        with self.assertRaises(AccessDenied):
            self.grant(replace(self.actor, subject="reviewer"))
        authority = self.grant()
        with patch.object(demo_data, "get_order_summary") as read:
            for changed in (
                {"order_id": "crossed-order"},
                {"run_id": str(uuid4())},
            ):
                request = self.request(authority).model_copy(update=changed)
                with self.assertRaises(AccessDenied):
                    self.repository.read(
                        self.case.id, self.body, "get_order_summary", request=request
                    )
            with self.store.connect() as connection:
                connection.execute(
                    "UPDATE wf_cases SET owner_id='another-owner' WHERE id=%s",
                    (self.case.id,),
                )
            with self.assertRaises(AccessDenied):
                self.repository.read(self.case.id, self.body, "get_order_summary")
            read.assert_not_called()

    def test_concurrent_retry_returns_one_durable_server_execution(self):
        authority = self.grant()
        original = demo_data.get_order_summary
        with patch.object(demo_data, "get_order_summary", wraps=original) as read:
            with ThreadPoolExecutor(max_workers=4) as executor:
                receipts = list(
                    executor.map(
                        lambda _: self.repository.read(
                            self.case.id,
                            self.body,
                            "get_order_summary",
                            request=self.request(authority),
                            binding_id=str(authority["binding_id"]),
                        ),
                        range(4),
                    )
                )
            self.assertEqual(read.call_count, 1)
        self.assertTrue(all(item == receipts[0] for item in receipts))
        with self.store.connect() as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT count(*) AS n FROM order_resolution_tool_executions"
                ).fetchone()["n"],
                1,
            )

    def test_expired_grant_reconciles_receipt_but_never_executes_another_tool(self):
        authority = self.grant()
        receipt = self.repository.read(self.case.id, self.body, "get_order_summary")

        class AfterExpiry(datetime):
            @classmethod
            def now(cls, tz=None):
                return authority["expires_at"] + timedelta(seconds=1)

        with patch("app.order_resolution.hosted_tools.datetime", AfterExpiry):
            self.assertEqual(
                self.repository.read(
                    self.case.id, self.body, "get_order_summary", cached_only=True
                ),
                receipt,
            )
            self.assertIsNone(
                self.repository.read(
                    self.case.id, self.body, "get_payment_summary", cached_only=True
                )
            )
            with patch.object(demo_data, "get_payment_summary") as read:
                with self.assertRaises(AccessDenied):
                    self.repository.read(self.case.id, self.body, "get_payment_summary")
                read.assert_not_called()

        class BeyondRecovery(datetime):
            @classmethod
            def now(cls, tz=None):
                return authority["expires_at"] + timedelta(minutes=16)

        with patch("app.order_resolution.hosted_tools.datetime", BeyondRecovery):
            with self.assertRaises(AccessDenied):
                self.repository.read(self.case.id, self.body, "get_order_summary", cached_only=True)

    def test_revocation_and_real_order_roles_are_enforced_for_cached_receipts(self):
        self.grant()
        self.repository.read(self.case.id, self.body, "get_order_summary")
        with self.store.connect() as connection:
            connection.execute(
                "UPDATE order_resolution_hosted_tool_runs SET revoked_at=now() WHERE case_id=%s",
                (self.case.id,),
            )
        with self.assertRaises(AccessDenied):
            self.repository.read(self.case.id, self.body, "get_order_summary", cached_only=True)

    def test_workflow_user_or_admin_is_not_an_order_role(self):
        self.grant(replace(self.actor, roles=frozenset({"Workflow.User", "Administrator"})))
        with patch.object(demo_data, "get_order_summary") as read:
            with self.assertRaises(AccessDenied):
                self.repository.read(self.case.id, self.body, "get_order_summary")
            read.assert_not_called()

    def test_receipt_and_server_observation_rollback_together(self):
        self.grant()
        with patch(
            "app.order_resolution.events.append_tool_observation",
            side_effect=RuntimeError("Synthetic event failure."),
        ):
            with self.assertRaises(RuntimeError):
                self.repository.read(self.case.id, self.body, "get_order_summary")
        self.assertIsNone(
            self.repository.read(self.case.id, self.body, "get_order_summary", cached_only=True)
        )

    def test_internal_authority_receipt_and_claim_routes_require_exact_workload(self):
        from app.api.errors import install_exception_handlers
        from app.api.routes.hosted_service import router
        from app.domain.policy import CaseAccessPolicy
        from app.order_resolution.service import OrderResolutionService

        actor = self.actor

        class Identity:
            def authenticate_service(self, token):
                if token != "synthetic-workload":
                    raise AuthenticationFailed("Not the authorized hosted workload.")
                return AuthenticatedRequest(actor, token)

        app = FastAPI()
        app.state.identity = Identity()
        app.state.service = OrderResolutionService(
            self.store, object(), OrderResolutionRules(), CaseAccessPolicy()
        )
        install_exception_handlers(app)
        app.include_router(router, prefix="/api/internal/hosted/v1")
        self.store.bind_hosted_principal(
            self.case.id, self.actor, conversation_id="conversation", principal_kind="owner"
        )
        prefix = f"/api/internal/hosted/v1/cases/{self.case.id}"
        with TestClient(app) as client:
            for token in (None, "delegated-human"):
                headers = {} if token is None else {"Authorization": f"Bearer {token}"}
                response = client.post(prefix + "/bindings/start", json=self.body, headers=headers)
                self.assertEqual(response.status_code, 401)
            headers = {"Authorization": "Bearer synthetic-workload"}
            start = client.post(prefix + "/bindings/start", json=self.body, headers=headers)
            self.assertEqual(start.status_code, 200, start.text)
            authority = client.post(prefix + "/tools/authority", json=self.body, headers=headers)
            self.assertEqual(authority.status_code, 200, authority.text)
            self.assertEqual(authority.json()["subject_id"], "owner")
            empty = client.post(
                prefix + "/tools/receipt",
                json={**self.body, "tool_name": "get_order_summary"},
                headers=headers,
            )
            self.assertEqual(empty.json(), {"receipt": None})
            crossed = client.post(
                prefix + "/tools/authority",
                json={**self.body, "platform_call_id": "reviewer-or-new-call"},
                headers=headers,
            )
            self.assertEqual(crossed.status_code, 403)
            receipt = self.repository.read(self.case.id, self.body, "get_order_summary")
            recovered = client.post(
                prefix + "/tools/receipt",
                json={**self.body, "tool_name": "get_order_summary"},
                headers=headers,
            )
            self.assertEqual(recovered.json(), {"receipt": receipt})

    def test_native_model_workload_mcp_and_postgres_receipt_roundtrip(self):
        authority = self.grant()

        class WorkloadIdentity:
            def authenticate_service(self, token):
                if token != "synthetic-workload":
                    raise AuthenticationFailed("Not the authorized hosted workload.")
                return AuthenticatedRequest(
                    Principal("workload-tenant", "workload", frozenset(), frozenset()),
                    token,
                )

        mount, mcp_lifespan = create_order_mcp(
            SimpleNamespace(store=self.store),
            WorkloadIdentity(),
            hosted_repository=self.repository,
        )

        @asynccontextmanager
        async def lifespan(app):
            yield

        app = FastAPI(lifespan=with_mcp_lifespan(lifespan, mcp_lifespan))
        app.mount("/api/order-tools", mount)
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        url = f"http://127.0.0.1:{listener.getsockname()[1]}/api/order-tools/"
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="on"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()

        async def exercise():
            for _ in range(500):
                if server.started or not thread.is_alive():
                    break
                await asyncio.sleep(0.01)
            self.assertTrue(server.started)
            policy = load_policy_path(
                Path(__file__).resolve().parents[3]
                / "backend"
                / "app/order_resolution/assets/order-tools.yaml"
            )
            principal = TrustedPrincipal(
                self.actor.tenant_id,
                self.actor.subject,
                str(self.case.id),
                "conversation",
                tuple(self.actor.roles),
                authority["expires_at"],
            )
            context = TrustedRunContext(
                self.tenant,
                "owner",
                str(self.case.id),
                "conversation",
                "foundry-responses",
                str(authority["run_id"]),
                authority["issued_at"],
                authority["expires_at"],
            )
            binding = VerifiedReadBinding(
                self.tenant,
                "owner",
                self.case.id,
                seed_demo_data.ORDER_ID,
                "conversation",
                "foundry-responses",
                str(authority["run_id"]),
                "order-tool-read",
                authority["issued_at"],
                authority["expires_at"],
            )
            clients = []
            events = []

            async def resolve_principal(case, conversation):
                return principal

            async def resolve_binding(actor, run):
                return binding

            async def emit(event):
                events.append(event)

            def factory(actor, bound, snapshot):
                http = httpx2.AsyncClient(
                    trust_env=False,
                    headers={
                        "Authorization": "Bearer synthetic-workload",
                        "X-Order-Read-Binding": str(authority["binding_id"]),
                        "X-Order-Platform-User": self.body["platform_user_id"],
                        "X-Order-Platform-Session": self.body["platform_session_id"],
                        "X-Order-Platform-Call": self.body["platform_call_id"],
                        "X-Order-Conversation": "conversation",
                        "X-Order-Policy-Version": snapshot.version,
                        "X-Order-Policy-Digest": snapshot.digest,
                    },
                )
                clients.append(http)
                return Client(streamable_http_client(url, http_client=http), cache=None)

            rpc = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "get_order_summary",
                    "arguments": {"request": self.request(authority).model_dump(mode="json")},
                },
            }
            async with httpx2.AsyncClient(trust_env=False) as http:
                for token in ("delegated-human", "synthetic-workload"):
                    response = await http.post(
                        url,
                        json=rpc,
                        headers={
                            "Authorization": f"Bearer {token}",
                            "Accept": "application/json, text/event-stream",
                        },
                    )
                    if token == "delegated-human":
                        self.assertEqual(response.status_code, 401)
                    else:
                        self.assertTrue(response.json()["result"]["isError"])
            self.assertIsNone(
                self.repository.read(self.case.id, self.body, "get_order_summary", cached_only=True)
            )
            model = ScriptedClient([[("call-1", "get_order_summary", {})], []])
            stage = ToolStage(
                policy=policy,
                principal_resolver=resolve_principal,
                transport=BoundMCPTransport(
                    binding_resolver=resolve_binding, client_factory=factory, require_receipt=True
                ),
                model_factory=lambda: model,
                event_sink_factory=lambda case: emit,
            )
            try:
                outcome = await stage.run(
                    str(self.case.id),
                    "conversation",
                    summary_intent="order_summary",
                    run_context=context,
                )
                self.assertEqual(outcome.status, "success")
                self.assertEqual(model.responses, 2)
                receipt = self.repository.read(
                    self.case.id, self.body, "get_order_summary", cached_only=True
                )
                self.assertIsNotNone(receipt)
                self.assertEqual(receipt["run_id"], str(authority["run_id"]))
                self.assertEqual(receipt["payload"]["order_id"], seed_demo_data.ORDER_ID)
            finally:
                for http in clients:
                    await http.aclose()

        try:
            asyncio.run(exercise())
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            listener.close()
            self.assertFalse(thread.is_alive(), "The isolated MCP server did not stop.")
