import asyncio
import unittest
import os
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

import httpx
import psycopg
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.domain.errors import AccessDenied, AuthenticationFailed
from app.domain.models import Principal
from app.infrastructure.identity import AuthenticatedRequest
from app.order_resolution.order_mcp import (
    _AuthenticatedMCP,
    VerifiedReadBinding,
    create_order_mcp,
    with_mcp_lifespan,
)
from app.order_resolution.tool_policy import load_policy_path


CASE = uuid4()
OTHER_CASE = uuid4()
POLICY = load_policy_path(
    Path(__file__).resolve().parents[3] / "backend" / "app/order_resolution/assets/order-tools.yaml"
)


class Identity:
    def authenticate(self, token):
        roles = {
            "support": {"Workflow.User", "Order.Support"},
            "supervisor": {"Workflow.User", "Order.Supervisor"},
            "unprivileged": {"Workflow.User"},
        }
        if token not in roles:
            raise AuthenticationFailed("Invalid token.")
        return AuthenticatedRequest(
            Principal(
                "tenant-a",
                token,
                frozenset({"workflow.read"}),
                frozenset(roles[token]),
                datetime.now(timezone.utc) + timedelta(minutes=10),
            ),
            token,
        )


class MCPAuthenticationConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def test_slow_authentication_does_not_block_the_event_loop(self):
        started = threading.Event()
        release = threading.Event()
        seen = []

        class BlockingIdentity:
            def authenticate(self, token):
                started.set()
                if not release.wait(timeout=2):
                    raise RuntimeError("Authentication blocked the event loop.")
                return Identity().authenticate(token)

        async def app(scope, receive, send):
            seen.append(scope["state"]["mcp_principal"])

        async def receive():
            return {"type": "http.disconnect"}

        async def send(message):
            pass

        middleware = _AuthenticatedMCP(app, BlockingIdentity())
        scope = {
            "type": "http",
            "method": "GET",
            "headers": [(b"authorization", b"Bearer support")],
        }
        task = asyncio.create_task(middleware(scope, receive, send))
        try:
            self.assertTrue(await asyncio.to_thread(started.wait, 3))
            release.set()
            await task
        finally:
            release.set()
        self.assertEqual([actor.subject for actor in seen], ["support"])


class Service:
    def __init__(self):
        self.store = self
        self.case_reads = 0
        self.data_reads = 0

    def read(self, principal, case_id):
        self.case_reads += 1
        if case_id != CASE or principal.tenant_id != "tenant-a":
            raise AccessDenied()

    @contextmanager
    def connect(self):
        self.data_reads += 1
        yield object()


def binding(principal, binding_id):
    if binding_id != "valid":
        return None
    now = datetime.now(timezone.utc)
    return VerifiedReadBinding(
        "tenant-a",
        principal.subject,
        CASE,
        "order-1",
        "conversation",
        "local",
        "run",
        "order-tool-read",
        now - timedelta(seconds=1),
        now + timedelta(minutes=1),
    )


class OrderMCPTests(unittest.TestCase):
    def setUp(self):
        self.service = Service()
        self.resolver = binding
        self.patches = [
            patch(
                "app.order_resolution.demo_data.get_order_summary",
                return_value={
                    "order_id": "order-1",
                    "status": "open",
                    "customer_name": "demo",
                },
            ),
            patch(
                "app.order_resolution.demo_data.get_payment_summary",
                return_value={
                    "order_id": "order-1",
                    "status": "paid",
                    "captured_minor": 42,
                    "refunded_minor": 0,
                    "currency": "USD",
                    "fake_reference": "fake",
                },
            ),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def client(self, resolver=None, *, default_resolver=False, identity=None):
        options = {} if default_resolver else {"binding_resolver": resolver or self.resolver}
        mount, mcp_lifespan = create_order_mcp(self.service, identity or Identity(), **options)

        from contextlib import asynccontextmanager

        @asynccontextmanager
        async def lifespan(app):
            yield

        app = FastAPI(lifespan=with_mcp_lifespan(lifespan, mcp_lifespan))
        app.mount("/api/order-tools", mount)
        return TestClient(app)

    def call(
        self,
        client,
        *,
        token="support",
        tool="get_order_summary",
        args=None,
        headers=None,
    ):
        request_headers = {
            "accept": "application/json, text/event-stream",
            "authorization": f"Bearer {token}",
            "x-order-read-binding": "valid",
            "x-order-policy-version": POLICY.version,
            "x-order-policy-digest": POLICY.digest,
        }
        request_headers.update(headers or {})
        return client.post(
            "/api/order-tools/",
            headers=request_headers,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": tool,
                    "arguments": args
                    or {"request": {"case_id": str(CASE), "order_id": "order-1", "run_id": "run"}},
                },
            },
        )

    def test_allowed_reads_and_role_denial(self):
        with self.client() as client:
            order = self.call(client)
            self.assertEqual(order.status_code, 200)
            self.assertFalse(order.json()["result"].get("isError", False))
            self.assertNotIn("captured_minor", order.text)
            denied = self.call(client, tool="get_payment_summary")
            self.assertTrue(denied.json()["result"]["isError"])
            self.assertEqual(self.service.data_reads, 1)
            payment = self.call(client, token="supervisor", tool="get_payment_summary")
            self.assertFalse(payment.json()["result"].get("isError", False))
            self.assertIn("captured_minor", payment.text)
            self.assertEqual(self.service.data_reads, 2)

    def test_unauthenticated_workload_forged_and_policy_mismatch_deny(self):
        with self.client() as client:
            missing = client.post(
                "/api/order-tools/",
                headers={"accept": "application/json, text/event-stream"},
            )
            self.assertEqual(missing.status_code, 401)
            for token in ("bad", "workload"):
                self.assertEqual(self.call(client, token=token).status_code, 401)
            for kw in (
                {"token": "unprivileged"},
                {"headers": {"x-order-policy-digest": "sha256:" + "0" * 64}},
                {"headers": {"x-order-policy-version": "2"}},
                {
                    "args": {
                        "request": {"case_id": str(CASE), "order_id": "order-1", "run_id": "run"},
                        "roles": ["Order.Supervisor"],
                    }
                },
                {
                    "args": {
                        "request": {
                            "case_id": str(CASE),
                            "order_id": "order-1",
                            "run_id": "run",
                            "tenant_id": "tenant-a",
                        }
                    }
                },
            ):
                response = self.call(client, **kw)
                self.assertTrue(response.json()["result"]["isError"], response.text)
            self.assertEqual(self.service.data_reads, 0)

    def test_wrong_case_resource_tenant_expired_and_missing_binding_deny(self):
        with self.client() as client:
            for args in (
                {"request": {"case_id": str(OTHER_CASE), "order_id": "order-1", "run_id": "run"}},
                {"request": {"case_id": str(CASE), "order_id": "other", "run_id": "run"}},
                {"request": {"case_id": str(CASE), "order_id": "../bad", "run_id": "run"}},
                {"request": {"case_id": str(CASE), "order_id": "order-1", "run_id": "wrong"}},
                {"request": {"case_id": str(CASE), "order_id": "order-1"}},
            ):
                self.assertTrue(self.call(client, args=args).json()["result"]["isError"])
            self.assertTrue(
                self.call(client, headers={"x-order-read-binding": "missing"}).json()["result"][
                    "isError"
                ]
            )
        now = datetime.now(timezone.utc)
        for changes in (
            {"tenant_id": "other"},
            {"subject": "other"},
            {"purpose": "resume"},
            {"expires_at": now - timedelta(seconds=1)},
            {"issued_at": now - timedelta(minutes=10)},
        ):
            with self.client(lambda p, b: replace(binding(p, b), **changes)) as client:
                self.assertTrue(self.call(client).json()["result"]["isError"])
        self.assertEqual(self.service.case_reads, 0)
        self.assertEqual(self.service.data_reads, 0)

    def test_unwired_binding_and_case_authorization_fail_closed(self):
        with self.client(default_resolver=True) as client:
            self.assertTrue(self.call(client).json()["result"]["isError"])
        self.service.read = lambda principal, case_id: (_ for _ in ()).throw(AccessDenied())
        with self.client() as client:
            self.assertTrue(self.call(client).json()["result"]["isError"])
        self.assertEqual(self.service.data_reads, 0)

    def test_missing_or_expired_delegated_expiry_denies(self):
        for expires in (None, datetime.now(timezone.utc) - timedelta(seconds=1)):
            actor = Principal(
                "tenant-a",
                "support",
                frozenset({"workflow.read"}),
                frozenset({"Workflow.User", "Order.Support"}),
                expires,
            )
            with patch.object(
                Identity, "authenticate", return_value=AuthenticatedRequest(actor, "")
            ):
                with self.client() as client:
                    self.assertTrue(self.call(client).json()["result"]["isError"])
        self.assertEqual(self.service.data_reads, 0)

    def test_signed_entra_audience_and_delegated_identity_at_transport(self):
        import time
        from types import SimpleNamespace

        import jwt
        from cryptography.hazmat.primitives.asymmetric import rsa

        from app.config import Settings
        from app.infrastructure.identity import EntraIdentity

        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        tenant, audience, subject = (str(uuid4()) for _ in range(3))
        settings = Settings(tenant, audience, "postgresql://localhost/test", Path("."))

        class Keys:
            def get_signing_key_from_jwt(self, token):
                return SimpleNamespace(key=key.public_key())

        identity = EntraIdentity(settings, Keys())
        now = int(time.time())
        claims = {
            "iss": identity.issuer,
            "aud": audience,
            "exp": now + 300,
            "nbf": now - 1,
            "iat": now - 1,
            "tid": tenant,
            "oid": subject,
            "sub": "synthetic",
            "ver": "2.0",
            "scp": "workflow.read",
            "roles": ["Workflow.User", "Order.Support"],
        }

        def signed(**changes):
            return jwt.encode(claims | changes, key, algorithm="RS256", headers={"kid": "test-key"})

        def verified_binding(principal, binding_id):
            return replace(binding(principal, binding_id), tenant_id=tenant)

        self.service.read = MagicMock()
        with self.client(verified_binding, identity=identity) as client:
            for token in (
                signed(aud=str(uuid4())),
                signed(exp=now - 1),
                signed(scp=None),
            ):
                self.assertEqual(self.call(client, token=token).status_code, 401)
            self.assertEqual(self.service.data_reads, 0)
            result = self.call(client, token=signed())
            self.assertFalse(result.json()["result"].get("isError", False))
        self.assertEqual(self.service.data_reads, 1)

    def test_case_access_is_checked_even_when_binding_matches(self):
        def wrong_case(principal, binding_id):
            return replace(binding(principal, binding_id), case_id=OTHER_CASE)

        with self.client(wrong_case) as client:
            response = self.call(
                client,
                args={
                    "request": {"case_id": str(OTHER_CASE), "order_id": "order-1", "run_id": "run"}
                },
            )
            self.assertTrue(response.json()["result"]["isError"])
        self.assertEqual(self.service.case_reads, 1)
        self.assertEqual(self.service.data_reads, 0)

    def test_concurrent_calls_do_not_exchange_principals(self):
        def resolver(principal, binding_id):
            return replace(binding(principal, binding_id), subject="supervisor")

        with self.client(resolver) as client:
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(
                    pool.map(
                        lambda token: self.call(client, token=token),
                        ["support", "supervisor"],
                    )
                )
        self.assertTrue(results[0].json()["result"]["isError"])
        self.assertFalse(results[1].json()["result"].get("isError", False))
        self.assertEqual(self.service.data_reads, 1)

    def test_oversize_body_and_unexpected_projection_are_rejected(self):
        with self.client() as client:
            response = client.post(
                "/api/order-tools/",
                headers={"authorization": "Bearer support"},
                content=b"x" * 16_385,
            )
            self.assertEqual(response.status_code, 413)
            self.assertEqual(self.service.data_reads, 0)
            with patch(
                "app.order_resolution.demo_data.get_order_summary",
                return_value={
                    "order_id": "order-1",
                    "status": "open",
                    "customer_name": "demo",
                    "captured_minor": 42,
                },
            ):
                response = self.call(client)
                self.assertTrue(response.json()["result"]["isError"])
                self.assertNotIn("captured_minor", response.text)

    def test_profile_composition_mount_is_opt_in_and_lifespan_runs(self):
        from contextlib import asynccontextmanager

        from app.application import ApplicationComponents
        from app.composition import create_app
        from app.config import Settings
        from app.order_resolution.persistence import OrderResolutionStore
        from app.order_resolution.rules import OrderResolutionRules

        def fake_lifespan(store, components, *args, **kwargs):
            @asynccontextmanager
            async def lifespan(app):
                components.initialize(store)
                yield

            return lifespan

        settings = Settings(str(uuid4()), str(uuid4()), "postgresql://localhost/test", Path("."))
        components = ApplicationComponents(
            rules=OrderResolutionRules(), policy=MagicMock(), action=MagicMock()
        )
        store = MagicMock(spec=OrderResolutionStore)
        with (
            patch("app.composition.create_lifespan", side_effect=fake_lifespan),
            patch("app.composition.OrderResolutionWorkflowHost"),
            patch("app.composition.OnBehalfOf"),
            patch("app.order_resolution.order_mcp.validate_mcp_schema") as validate,
        ):
            for enabled, expected in (("false", 404), ("true", 401)):
                with patch.dict("os.environ", {"ORDER_RESOLUTION_TOOL_MCP_ENABLED": enabled}):
                    app = create_app(settings, components, store=store, identity=Identity())
                    with TestClient(app) as client:
                        self.assertEqual(client.post("/api/order-tools/").status_code, expected)
                    self.assertEqual(validate.call_count, int(enabled == "true"))
            validate.side_effect = ValueError("Invalid demo schema.")
            with patch.dict("os.environ", {"ORDER_RESOLUTION_TOOL_MCP_ENABLED": "true"}):
                app = create_app(settings, components, store=store, identity=Identity())
                with self.assertRaisesRegex(ValueError, "Invalid demo schema"):
                    with TestClient(app):
                        self.fail("Startup must fail closed.")

    def test_schema_validation_checks_actual_database_role(self):
        from app.order_resolution.order_mcp import validate_mcp_schema

        connection = MagicMock()
        connection.execute.return_value.fetchone.return_value = {"current_role_name": "runtime"}
        store = MagicMock()
        store.connect.return_value.__enter__.return_value = connection
        with (
            patch("app.order_resolution.migrations.validate_demo_connection") as validate,
            patch("app.order_resolution.migrations.validate_tool_events_connection") as events,
        ):
            validate_mcp_schema(store)
        validate.assert_called_once_with(connection, runtime_role="runtime")
        events.assert_called_once_with(connection)


@unittest.skipUnless(os.environ.get("MAF_TEST_DATABASE_URL"), "isolated PostgreSQL required")
class OrderMCPLoopbackPostgresTests(unittest.TestCase):
    def setUp(self):
        from app.order_resolution import demo_data, migrations, seed_demo_data
        from app.order_resolution.persistence import OrderResolutionStore
        from app.domain.policy import CaseAccessPolicy
        from app.usecases.service import WorkflowService
        from tests.backend.test_security import scoped_url

        base_dsn = os.environ["MAF_TEST_DATABASE_URL"]
        schema = "mcp_test_" + uuid4().hex
        with psycopg.connect(base_dsn, autocommit=True) as connection:
            connection.execute(
                psycopg.sql.SQL("CREATE SCHEMA {}").format(psycopg.sql.Identifier(schema))
            )

        def drop_schema():
            with psycopg.connect(base_dsn, autocommit=True) as connection:
                connection.execute(
                    psycopg.sql.SQL("DROP SCHEMA {} CASCADE").format(psycopg.sql.Identifier(schema))
                )

        self.addCleanup(drop_schema)
        dsn = scoped_url(base_dsn, schema)
        migrations.upgrade(dsn)
        tenant = "synthetic-tenant-" + uuid4().hex
        other_tenant = "synthetic-tenant-" + uuid4().hex
        case_id, unrelated_case = uuid4(), uuid4()
        order_id = seed_demo_data.ORDER_ID
        with psycopg.connect(dsn) as connection:
            seed_demo_data.seed(connection, tenant_id=tenant)
            for case in (case_id, unrelated_case):
                connection.execute(
                    """
                    INSERT INTO wf_cases
                        (id, tenant_id, owner_id, reviewer_id, idempotency_key,
                         input_digest, payload, status)
                    VALUES (%s, %s, 'alice', 'bob', %s, 'synthetic-digest', '{}', 'created')
                    """,
                    (case, tenant, str(case)),
                )
            self.assertTrue(
                demo_data.bind_case_order(
                    connection, tenant_id=tenant, case_id=case_id, order_id=order_id
                )
            )

        store = OrderResolutionStore(dsn)
        self.addCleanup(store.close)
        store.initialize()
        service = WorkflowService(store, None, None, CaseAccessPolicy())
        now = datetime.now(timezone.utc)
        actors = {
            "alice": Principal(
                tenant,
                "alice",
                frozenset({"workflow.read"}),
                frozenset({"Workflow.User", "Order.Support"}),
                now + timedelta(minutes=5),
            ),
            "bob": Principal(
                tenant,
                "bob",
                frozenset({"workflow.read"}),
                frozenset({"Workflow.User", "Order.Supervisor"}),
                now + timedelta(minutes=5),
            ),
            "other": Principal(
                other_tenant,
                "bob",
                frozenset({"workflow.read"}),
                frozenset({"Workflow.User", "Order.Supervisor"}),
                now + timedelta(minutes=5),
            ),
        }

        class FixtureIdentity:
            def authenticate(self, token):
                if token not in actors:
                    raise AuthenticationFailed("Authentication required.")
                return AuthenticatedRequest(actors[token], token)

        binding_targets = {
            "alice-binding": (tenant, "alice", case_id),
            "bob-binding": (tenant, "bob", case_id),
            "unrelated-binding": (tenant, "bob", unrelated_case),
            "cross-tenant-binding": (other_tenant, "bob", case_id),
        }

        def resolve(principal, binding_id):
            target = binding_targets.get(binding_id)
            if target is None:
                return None
            bound_tenant, subject, bound_case = target
            now = datetime.now(timezone.utc)
            return VerifiedReadBinding(
                bound_tenant,
                subject,
                bound_case,
                order_id,
                "synthetic-conversation",
                "local",
                "synthetic-run",
                "order-tool-read",
                now - timedelta(seconds=1),
                now + timedelta(minutes=1),
            )

        self.requests = 0
        mcp, mcp_lifespan = create_order_mcp(service, FixtureIdentity(), binding_resolver=resolve)

        async def counted(scope, receive, send):
            if scope["type"] == "http":
                self.requests += 1
            await mcp(scope, receive, send)

        from contextlib import asynccontextmanager

        @asynccontextmanager
        async def lifespan(app):
            yield

        app = FastAPI(lifespan=with_mcp_lifespan(lifespan, mcp_lifespan))
        app.mount("/api/order-tools", counted)
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        self.addCleanup(listener.close)
        self.url = f"http://127.0.0.1:{listener.getsockname()[1]}/api/order-tools/"
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="on"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()

        def stop_server():
            server.should_exit = True
            thread.join(timeout=10)
            if thread.is_alive():
                raise RuntimeError("The MCP loopback server did not stop.")

        self.addCleanup(stop_server)
        for _ in range(500):
            if server.started:
                break
            if not thread.is_alive():
                break
            time.sleep(0.01)
        self.assertTrue(server.started, "The MCP loopback server failed to start.")
        self.case_id = case_id
        self.unrelated_case = unrelated_case
        self.order_id = order_id

    def test_scoped_reads_through_streamable_http_and_postgres(self):
        from app.order_resolution import demo_data

        def call(client, token, binding_id, tool, case):
            return client.post(
                self.url,
                headers={
                    "accept": "application/json, text/event-stream",
                    "authorization": f"Bearer {token}",
                    "x-order-read-binding": binding_id,
                    "x-order-policy-version": POLICY.version,
                    "x-order-policy-digest": POLICY.digest,
                },
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {
                        "name": tool,
                        "arguments": {
                            "request": {
                                "case_id": str(case),
                                "order_id": self.order_id,
                                "run_id": "synthetic-run",
                            }
                        },
                    },
                },
            )

        with (
            patch.object(
                demo_data, "get_order_summary", wraps=demo_data.get_order_summary
            ) as order,
            patch.object(
                demo_data, "get_payment_summary", wraps=demo_data.get_payment_summary
            ) as payment,
            httpx.Client(timeout=10, trust_env=False) as client,
        ):
            result = call(client, "bob", "bob-binding", "get_payment_summary", self.case_id)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json()["result"]["structuredContent"]["captured_minor"], 12500)
            self.assertEqual((self.requests, order.call_count, payment.call_count), (1, 0, 1))

            result = call(client, "alice", "alice-binding", "get_payment_summary", self.case_id)
            self.assertTrue(result.json()["result"]["isError"])
            self.assertEqual((self.requests, order.call_count, payment.call_count), (2, 0, 1))

            result = call(client, "alice", "alice-binding", "get_order_summary", self.case_id)
            projection = result.json()["result"]["structuredContent"]
            self.assertEqual(
                projection,
                {
                    "order_id": self.order_id,
                    "status": "shipped",
                    "customer_name": "Synthetic Customer",
                },
            )
            for field in (
                "captured_minor",
                "refunded_minor",
                "currency",
                "fake_reference",
            ):
                self.assertNotIn(field, result.text)
            self.assertEqual((self.requests, order.call_count, payment.call_count), (3, 1, 1))

            result = call(
                client,
                "other",
                "cross-tenant-binding",
                "get_payment_summary",
                self.case_id,
            )
            self.assertTrue(result.json()["result"]["isError"])
            self.assertNotIn("synthetic-payment-001", result.text)
            self.assertEqual((self.requests, order.call_count, payment.call_count), (4, 1, 1))

            result = call(client, "bob", "bob-binding", "get_payment_summary", self.unrelated_case)
            self.assertTrue(result.json()["result"]["isError"])
            self.assertEqual((self.requests, order.call_count, payment.call_count), (5, 1, 1))

            result = call(
                client,
                "bob",
                "unrelated-binding",
                "get_payment_summary",
                self.unrelated_case,
            )
            self.assertTrue(result.json()["result"]["isError"])
            self.assertNotIn("synthetic-payment-001", result.text)
            self.assertEqual((self.requests, order.call_count, payment.call_count), (6, 1, 2))

            result = call(client, "unknown", "bob-binding", "get_payment_summary", self.case_id)
            self.assertEqual(result.status_code, 401)
            self.assertEqual((self.requests, order.call_count, payment.call_count), (7, 1, 2))
