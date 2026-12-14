"""Offline only: ephemeral signing keys, synthetic JWTs, fake existing-table rows."""

import ast
import asyncio
import contextlib
import io
import logging
import time
import unittest
from functools import wraps
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import UUID

import httpx2
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from starlette.testclient import TestClient

from business_service.app import create_app
from business_service.auth import AuthSettings, BusinessTokenVerifier
from business_service.contracts import OrderSummary, PaymentSummary, ReadRequest
from business_service.database import Database, DatabaseSettings

TENANT = "10000000-0000-0000-0000-000000000001"
ALICE = "20000000-0000-0000-0000-000000000001"
BOB = "20000000-0000-0000-0000-000000000002"
CHARLIE = "20000000-0000-0000-0000-000000000003"
CLIENT = "30000000-0000-0000-0000-000000000001"
AGENT_CLIENT = "30000000-0000-0000-0000-000000000002"
CASE = UUID("40000000-0000-0000-0000-000000000001")
OTHER_CASE = UUID("40000000-0000-0000-0000-000000000002")
AUDIENCE = "50000000-0000-0000-0000-000000000001"
ORDER = "synthetic-order-001"
TARGET = {"case_id": str(CASE), "order_id": ORDER, "run_id": "synthetic-run"}
ENV = {"BUSINESS_ALLOWED_HOSTS": "testserver,localhost,127.0.0.1"}
REVIEW = {
    "case_id": str(CASE),
    "handle": "synthetic-decision-handle",
    "proposal_version": 1,
    "decision": "approved",
}


class Cursor:
    def __init__(self, row):
        self.row = row

    def fetchone(self):
        return self.row


class FakeDatabase(Database):
    """Uses production parameterized SQL against a deliberately bounded fake connection."""

    def __init__(self):
        self.calls = []
        self.case = {
            "tenant_id": TENANT,
            "id": CASE,
            "owner_id": ALICE,
            "reviewer_id": BOB,
            "approval_mode": "assigned_reviewer",
            "approval_policy_version": 1,
        }
        self.closed = False

    @contextlib.contextmanager
    def open_read(self):
        yield self

    def close(self):
        self.closed = True

    def execute(self, query, parameters):
        self.calls.append((query, parameters))
        if "FROM wf_cases WHERE" in query:
            return Cursor(
                dict(self.case)
                if parameters == (self.case["tenant_id"], self.case["id"])
                else None
            )
        if parameters != (TENANT, CASE, ORDER):
            return Cursor(None)
        if "order_demo_payments" in query:
            return Cursor(
                {
                    "order_id": ORDER,
                    "status": "captured",
                    "captured_minor": 12500,
                    "refunded_minor": 0,
                    "currency": "USD",
                    "fake_reference": "synthetic-payment-001",
                }
            )
        return Cursor(
            {
                "order_id": ORDER,
                "status": "shipped",
                "customer_name": "Synthetic Customer",
            }
        )


class Fixture:
    def __init__(self, *, resume_review_enabled=False):
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.public = (
            self.key.public_key()
            .public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            .decode()
        )
        self.settings = AuthSettings(
            tenant_id=TENANT,
            audience=AUDIENCE,
            allowed_client_ids=frozenset({CLIENT, AGENT_CLIENT}),
            resource_url="https://testserver",
        )
        self.verifier = BusinessTokenVerifier(self.settings, public_key=self.public)
        self.database = FakeDatabase()
        self.app = create_app(
            verifier=self.verifier,
            database=self.database,
            environ={
                **ENV,
                **(
                    {"ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED": "true"}
                    if resume_review_enabled
                    else {}
                ),
            },
        )

    def token(self, subject=ALICE, roles=None, **overrides):
        now = int(time.time())
        claims = {
            "iss": self.settings.issuer,
            "aud": AUDIENCE,
            "tid": TENANT,
            "oid": subject,
            "sub": "synthetic-subject",
            "azp": CLIENT,
            "ver": "2.0",
            "idtyp": "user",
            "iat": now,
            "nbf": now,
            "exp": now + 300,
            "scp": "Orders.Read Payments.Read",
            "roles": roles if roles is not None else ["Order.Support"],
        }
        claims.update(overrides)
        for key in list(claims):
            if claims[key] is None:
                del claims[key]
        return jwt.encode(claims, self.key, algorithm="RS256")


class RestTests(unittest.TestCase):
    def setUp(self):
        self.fixture = Fixture()
        self.client = TestClient(self.fixture.app, base_url="https://testserver")
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def read(self, token=None, *, payment=False, case=CASE, order=ORDER, headers=None):
        headers = dict(headers or {})
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        suffix = "payment-summary" if payment else "summary"
        return self.client.get(
            f"/cases/{case}/orders/{order}/{suffix}",
            params={"run_id": "synthetic-run"},
            headers=headers,
        )

    def test_alice_order_allowed_payment_denied_without_payment_query(self):
        token = self.fixture.token()
        response = self.read(token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "order_id": ORDER,
                "status": "shipped",
                "customer_name": "Synthetic Customer",
            },
        )
        self.fixture.database.calls.clear()
        self.assertEqual(self.read(token, payment=True).status_code, 403)
        self.assertEqual(self.fixture.database.calls, [])

    def test_bob_both_allowed_and_exact_payment_projection(self):
        token = self.fixture.token(BOB, ["Order.Supervisor"])
        self.assertEqual(self.read(token).status_code, 200)
        payment = self.read(token, payment=True)
        self.assertEqual(payment.status_code, 200)
        self.assertEqual(payment.json()["captured_minor"], 12500)
        self.assertEqual(payment.json()["fake_reference"], "synthetic-payment-001")
        self.assertEqual(len(payment.json()), 6)

    def test_scope_and_actual_role_are_independently_required(self):
        for token in (
            self.fixture.token(roles=[]),
            self.fixture.token(roles=["Workflow.User"]),
            self.fixture.token(scp="Payments.Read"),
            self.fixture.token(roles=["order.support"]),
        ):
            with self.subTest():
                self.fixture.database.calls.clear()
                response = self.read(token)
                self.assertEqual(response.status_code, 403)
                self.assertEqual(self.fixture.database.calls, [])
        response = self.read(self.fixture.token(scp="Payments.Read"))
        self.assertIn('scope="Orders.Read"', response.headers["WWW-Authenticate"])

    def test_authentication_matrix(self):
        now = int(time.time())
        invalid = [
            {},
            {"exp": now - 1},
            {"exp": None},
            {"iat": None},
            {"nbf": None},
            {"nbf": now + 300},
            {"iat": now + 300},
            {"aud": "https://graph.microsoft.com"},
            {"aud": "https://ai.azure.com"},
            {"aud": "synthetic-workflow-resource"},
            {"aud": [AUDIENCE, "other-resource"]},
            {"iss": "https://invalid.example/v2.0"},
            {"tid": "10000000-0000-0000-0000-000000000002"},
            {"ver": "1.0"},
            {"scp": None},
            {"scp": ["Orders.Read"]},
            {"roles": "Order.Support"},
            {"idtyp": "app"},
            {"oid": None},
            {"azp": CHARLIE},
            {"act": {"sub": ALICE}},
            {"xms_sub_fct": "3 11"},
            {"xms_sub_fct": "13"},
            {"xms_act_fct": 11},
            {"xms_sub_fct": ["13"]},
            {"exp": True},
        ]
        for index, claims in enumerate(invalid):
            if index == 0:
                token = None
            else:
                token = self.fixture.token(**claims)
            with self.subTest(claims=claims):
                self.assertEqual(self.read(token).status_code, 401)
        token = self.fixture.token()
        self.assertEqual(self.read(token + "tampered").status_code, 401)
        self.assertEqual(self.read("not-a-jwt").status_code, 401)
        self.assertEqual(self.fixture.database.calls, [])

    def test_wrong_signature_and_unsigned_denied(self):
        other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        claims = jwt.decode(self.fixture.token(), options={"verify_signature": False})
        for token in (
            jwt.encode(claims, other, algorithm="RS256"),
            jwt.encode(
                claims, "synthetic-hmac-key-not-used-by-server", algorithm="HS256"
            ),
            jwt.encode(claims, None, algorithm="none"),
        ):
            self.assertEqual(self.read(token).status_code, 401)

    def test_assigned_policy_and_target_binding(self):
        self.assertEqual(
            self.read(self.fixture.token(CHARLIE, ["Order.Supervisor"])).status_code,
            403,
        )
        self.assertEqual(
            self.read(self.fixture.token(), case=OTHER_CASE).status_code, 403
        )
        self.assertEqual(
            self.read(self.fixture.token(), order="unassociated-order").status_code, 403
        )
        self.fixture.database.case["approval_policy_version"] = 2
        self.assertEqual(self.read(self.fixture.token()).status_code, 403)
        self.assertFalse(
            any("order_demo_payments" in sql for sql, _ in self.fixture.database.calls)
        )

    def test_native_agent_obo_keeps_human_case_permissions(self):
        token = self.fixture.token(
            azp=AGENT_CLIENT,
            scp="Orders.Read",
            xms_act_fct="9 11 3",
            xms_par_app_azp=CLIENT,
        )
        self.assertEqual(self.read(token).status_code, 200)
        self.assertEqual(self.read(token, payment=True).status_code, 403)
        # A trusted agent does not confer access to somebody else's case.
        stranger = self.fixture.token(
            CHARLIE, ["Order.Supervisor"], azp=AGENT_CLIENT, xms_act_fct="11"
        )
        self.assertEqual(self.read(stranger).status_code, 403)
        # Blueprint membership never substitutes for the exact caller allowlist.
        unknown = self.fixture.token(
            azp=CHARLIE, xms_act_fct="11", xms_par_app_azp=CLIENT
        )
        self.assertEqual(self.read(unknown).status_code, 401)

    def test_business_reads_do_not_require_or_confer_workflow_write_scopes(self):
        self.fixture.database.case.update(approval_mode="app_users", reviewer_id=None)
        token = self.fixture.token(
            roles=["Order.Support", "Workflow.User"], scp="Orders.Read"
        )
        self.assertEqual(self.read(token).status_code, 200)
        access = asyncio.run(self.fixture.verifier.verify_token(token))
        principal = self.fixture.verifier.principal(access)
        self.assertNotIn("workflow.write", principal.scopes)
        self.assertNotIn("workflow.approve", principal.scopes)
        self.assertEqual(
            self.read(
                self.fixture.token(
                    roles=["Order.Support", "Workflow.User"],
                    scp="workflow.read workflow.write workflow.approve",
                )
            ).status_code,
            403,
        )

    def test_app_users_requires_native_resource_workflow_role(self):
        self.fixture.database.case.update(approval_mode="app_users", reviewer_id=None)
        token = self.fixture.token(CHARLIE, ["Order.Supervisor"])
        self.assertEqual(self.read(token).status_code, 403)
        admitted = self.fixture.token(
            CHARLIE,
            ["Order.Supervisor", "Workflow.User"],
            scp="Orders.Read Payments.Read",
        )
        self.assertEqual(self.read(admitted).status_code, 200)
        self.assertEqual(self.read(admitted, payment=True).status_code, 200)
        self.fixture.database.case["reviewer_id"] = BOB
        self.assertEqual(self.read(admitted).status_code, 403)

    def test_arbitrary_identity_headers_never_authorize(self):
        forged = {
            "X-Order-Subject": BOB,
            "X-Order-Roles": "Order.Supervisor",
            "X-Order-Read-Binding": "synthetic-forged-grant",
        }
        self.assertEqual(self.read(headers=forged).status_code, 401)
        self.assertEqual(
            self.read(self.fixture.token(), payment=True, headers=forged).status_code,
            403,
        )

    def test_metadata_challenge_request_limits_and_no_redirects(self):
        response = self.read()
        self.assertIn("resource_metadata", response.headers["WWW-Authenticate"])
        metadata = self.client.get("/.well-known/oauth-protected-resource/mcp")
        self.assertEqual(metadata.status_code, 200)
        self.assertEqual(metadata.json()["resource"], "https://testserver/mcp")
        self.assertEqual(
            set(metadata.json()["scopes_supported"]), {"Orders.Read", "Payments.Read"}
        )
        self.assertEqual(
            self.client.post("/mcp", content=b"x" * 16385).status_code, 413
        )
        self.assertEqual(
            self.client.get(
                "/mcp", headers={"Origin": "https://evil.example"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/mcp", headers={"Host": "evil.example"}).status_code, 400
        )
        response = self.client.get("/mcp/", follow_redirects=False)
        self.assertNotIn(response.status_code, (301, 302, 307, 308))
        response = self.client.get(
            "/mcp",
            headers=[("Authorization", "Bearer one"), ("Authorization", "Bearer two")],
        )
        self.assertEqual(response.status_code, 401)

    def test_parameterized_read_only_existing_tables(self):
        self.read(self.fixture.token(BOB, ["Order.Supervisor"]), payment=True)
        for sql, parameters in self.fixture.database.calls:
            self.assertNotIn(ALICE, sql)
            self.assertNotIn(TENANT, sql)
            self.assertTrue(sql.strip().startswith("SELECT"))
            self.assertNotIn("INSERT", sql)
            self.assertIsInstance(parameters, tuple)
        self.assertIn("order_demo_case_orders", self.fixture.database.calls[-1][0])

    def test_token_not_present_in_response_or_rejection_logs(self):
        token = self.fixture.token(aud="wrong-resource")
        output = io.StringIO()
        handler = logging.StreamHandler(output)
        root = logging.getLogger()
        root.addHandler(handler)
        try:
            response = self.read(token)
        finally:
            root.removeHandler(handler)
        self.assertNotIn(token, response.text + output.getvalue())

    def test_expiry_rechecked_after_database_delay(self):
        token = self.fixture.token(exp=int(time.time()) + 30)
        from business_service.business_api import BusinessAPI

        access = asyncio.run(self.fixture.verifier.verify_token(token))
        principal = self.fixture.verifier.principal(access)
        api = BusinessAPI(self.fixture.database)
        with patch(
            "business_service.business_api.time.time", return_value=principal.expires_at
        ):
            from business_service.auth import AuthenticationRequired

            with self.assertRaises(AuthenticationRequired):
                api.get_order_summary(principal, ReadRequest.model_validate(TARGET))
        self.assertEqual(self.fixture.database.calls, [])
        actual = self.fixture.database.get_case
        clock = patch(
            "business_service.business_api.time.time", return_value=principal.expires_at
        )

        def delayed(*args):
            row = actual(*args)
            clock.start()
            return row

        try:
            with patch.object(self.fixture.database, "get_case", side_effect=delayed):
                with self.assertRaises(AuthenticationRequired):
                    api.get_order_summary(principal, ReadRequest.model_validate(TARGET))
        finally:
            clock.stop()
        self.assertEqual(len(self.fixture.database.calls), 1)

    def test_malformed_repository_output_is_unavailable_not_invalid_request(self):
        actual = self.fixture.database.get_order_summary

        def corrupt(*args):
            return {**actual(*args), "private_column": "must-not-leak"}

        with patch.object(
            self.fixture.database, "get_order_summary", side_effect=corrupt
        ):
            response = self.read(self.fixture.token())
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("must-not-leak", response.text)

    def test_database_failure_does_not_return_success_shaped_result(self):
        with (
            patch.object(
                self.fixture.database, "get_case", side_effect=RuntimeError("private")
            ),
            self.assertLogs("business_service.rest_api", level="ERROR") as logged,
        ):
            response = self.read(self.fixture.token())
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private", response.text)
        self.assertNotIn("private", str(logged.output))
        self.assertEqual(logged.records[0].error_type, "RuntimeError")


def with_lifespan(method):
    """AnyIO cancel scopes must enter/exit in the same test task, not setup/cleanup tasks."""

    @wraps(method)
    async def run(self):
        async with self.fixture.app.router.lifespan_context(self.fixture.app):
            await method(self)

    return run


class McpTestCase(unittest.IsolatedAsyncioTestCase):
    resume_review_enabled = False

    async def asyncSetUp(self):
        self.fixture = Fixture(resume_review_enabled=self.resume_review_enabled)

    @contextlib.asynccontextmanager
    async def session(self, token, *, expose_http=False):
        async with httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=self.fixture.app),
            base_url="https://testserver",
            headers={"Authorization": f"Bearer {token}"},
        ) as http:
            async with streamable_http_client(
                "https://testserver/mcp", http_client=http
            ) as (
                read,
                write,
            ):
                async with ClientSession(
                    read, write, read_timeout_seconds=10
                ) as client:
                    await client.initialize()
                    yield (client, http) if expose_http else client


class McpTests(McpTestCase):
    @with_lifespan
    async def test_real_native_protocol_tools_and_alice_denial(self):
        async with self.session(self.fixture.token()) as client:
            tools = await client.list_tools()
            self.assertEqual(
                {tool.name for tool in tools.tools},
                {"get_order_summary", "get_payment_summary"},
            )
            result = await client.call_tool("get_order_summary", {"request": TARGET})
            self.assertFalse(result.is_error)
            self.assertEqual(result.structured_content["order_id"], ORDER)
            self.fixture.database.calls.clear()
            with self.assertLogs(
                "business_service.mcp_server", level="WARNING"
            ) as logged:
                denied = await client.call_tool(
                    "get_payment_summary", {"request": TARGET}
                )
            self.assertTrue(denied.is_error)
            self.assertIn("not authorized", denied.content[0].text)
            self.assertEqual(self.fixture.database.calls, [])
            self.assertEqual(logged.records[0].getMessage(), "business_read_denied")
            self.assertEqual(logged.records[0].tool_name, "get_payment_summary")
            self.assertNotIn(ALICE, str(logged.output))
            self.assertNotIn(TENANT, str(logged.output))

    @with_lifespan
    async def test_real_native_protocol_bob_and_strict_arguments(self):
        async with self.session(
            self.fixture.token(BOB, ["Order.Supervisor"])
        ) as client:
            result = await client.call_tool("get_payment_summary", {"request": TARGET})
            self.assertFalse(result.is_error)
            self.assertEqual(result.structured_content["captured_minor"], 12500)
            denied = await client.call_tool(
                "get_order_summary", {"request": TARGET, "principal": {"oid": BOB}}
            )
            self.assertTrue(denied.is_error)
            denied = await client.call_tool(
                "get_order_summary", {"request": {**TARGET, "tenant_id": TENANT}}
            )
            self.assertTrue(denied.is_error)

    @with_lifespan
    async def test_malformed_repository_output_is_an_mcp_error(self):
        async with self.session(self.fixture.token()) as client:
            actual = self.fixture.database.get_order_summary

            def corrupt(*args):
                return {**actual(*args), "private_column": "must-not-leak"}

            with patch.object(
                self.fixture.database, "get_order_summary", side_effect=corrupt
            ):
                result = await client.call_tool(
                    "get_order_summary", {"request": TARGET}
                )
            self.assertTrue(result.is_error)
            self.assertNotIn("must-not-leak", str(result))

    @with_lifespan
    async def test_concurrent_identities_no_cross_user_authority(self):
        async def call(subject, roles):
            async with self.session(self.fixture.token(subject, roles)) as client:
                return await client.call_tool(
                    "get_payment_summary", {"request": TARGET}
                )

        alice, bob = await asyncio.gather(
            call(ALICE, ["Order.Support"]), call(BOB, ["Order.Supervisor"])
        )
        self.assertTrue(alice.is_error)
        self.assertFalse(bob.is_error)

    @with_lifespan
    async def test_per_request_token_switch_and_auth_failures(self):
        token = self.fixture.token(BOB, ["Order.Supervisor"])
        async with self.session(token, expose_http=True) as (client, http):
            for subject, roles, denied in (
                (BOB, ["Order.Supervisor"], False),
                (ALICE, ["Order.Support"], True),
                (BOB, ["Order.Supervisor"], False),
            ):
                http.headers["Authorization"] = (
                    f"Bearer {self.fixture.token(subject, roles)}"
                )
                result = await client.call_tool(
                    "get_payment_summary", {"request": TARGET}
                )
                self.assertEqual(result.is_error, denied)
        async with httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=self.fixture.app),
            base_url="https://testserver",
        ) as http:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "get_payment_summary",
                    "arguments": {"request": TARGET},
                },
            }
            headers = {
                "Accept": "application/json, text/event-stream",
                "MCP-Protocol-Version": "2026-07-28",
            }
            for token in (None, "invalid", self.fixture.token(idtyp="app")):
                auth = {"Authorization": f"Bearer {token}"} if token else {}
                response = await http.post(
                    "/mcp", json=payload, headers={**headers, **auth}
                )
                self.assertEqual(response.status_code, 401)
                self.assertIn("resource_metadata", response.headers["WWW-Authenticate"])


class ResumeReviewMcpTests(McpTestCase):
    resume_review_enabled = True

    @with_lifespan
    async def test_approval_requires_delegated_workflow_and_payment_entitlements(self):
        scope = "workflow.approve Payments.Read"
        roles = ["Workflow.Approver", "Order.Supervisor"]
        database = self.fixture.database
        with patch.object(
            database,
            "get_pending_hosted_review",
            return_value={"order_id": ORDER, "approval_mode": "assigned_reviewer"},
        ) as pending:
            for scopes, entitlements in (
                ("Payments.Read", roles),
                (scope, ["Order.Supervisor"]),
                ("workflow.approve", roles),
                (scope, ["Workflow.Approver"]),
                (scope, ["Workflow.User", "Order.Supervisor"]),
                (scope, roles),
            ):
                with self.subTest(scopes=scopes, roles=entitlements):
                    pending.reset_mock()
                    database.calls.clear()
                    token = self.fixture.token(
                        BOB,
                        entitlements,
                        scp=scopes,
                        azp=AGENT_CLIENT,
                        xms_act_fct="11",
                    )
                    async with self.session(token) as client:
                        result = await client.call_tool(
                            "verify_resume_review", {"request": REVIEW}
                        )
                    if scopes == scope and entitlements == roles:
                        self.assertFalse(result.is_error)
                        self.assertEqual(
                            result.structured_content, {"authorized": True}
                        )
                        self.assertEqual(pending.call_args.kwargs["subject_id"], BOB)
                        self.assertEqual(len(database.calls), 1)
                        self.assertIn("order_demo_payments", database.calls[0][0])
                    else:
                        self.assertTrue(result.is_error)
                        if "Workflow.User" not in entitlements:
                            pending.assert_not_called()
                        self.assertEqual(database.calls, [])

    @with_lifespan
    async def test_rejection_does_not_read_payment_or_accept_body_identity(self):
        token = self.fixture.token(BOB, ["Workflow.Approver"], scp="workflow.approve")
        request = {**REVIEW, "decision": "rejected"}
        database = self.fixture.database
        with patch.object(
            database,
            "get_pending_hosted_review",
            return_value={"order_id": ORDER, "approval_mode": "assigned_reviewer"},
        ) as pending:
            async with self.session(token) as client:
                denied = await client.call_tool(
                    "verify_resume_review", {"request": {**request, "reviewer_id": BOB}}
                )
                self.assertTrue(denied.is_error)
                pending.assert_not_called()
                result = await client.call_tool(
                    "verify_resume_review", {"request": request}
                )
            self.assertFalse(result.is_error)
            self.assertEqual(result.structured_content, {"authorized": True})
            self.assertEqual(pending.call_args.kwargs["decision"], "rejected")
            self.assertEqual(database.calls, [])


class StructureTests(unittest.TestCase):
    def test_mcp_never_imports_database_and_package_never_imports_backend(self):
        source = (
            Path(__file__).resolve().parents[3]
            / "business-service"
            / "src"
            / "business_service"
        )
        for path in source.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    self.assertFalse(
                        (node.module or "").startswith(("app.", "backend."))
                    )
                    if path.name == "mcp_server.py":
                        self.assertNotIn("database", node.module or "")

    def test_dto_shapes_and_strict_values(self):
        self.assertEqual(
            set(OrderSummary.model_fields), {"order_id", "status", "customer_name"}
        )
        self.assertEqual(
            set(PaymentSummary.model_fields),
            {
                "order_id",
                "status",
                "captured_minor",
                "refunded_minor",
                "currency",
                "fake_reference",
            },
        )

    def test_database_mi_and_tls_configuration_rejects_weakened_or_secret_dsns(self):
        base = "host=synthetic.postgres.database.azure.com dbname=synthetic user=synthetic-mi"
        DatabaseSettings(base)
        DatabaseSettings(base + " sslmode=verify-full sslrootcert=system")
        for suffix in (
            " password=not-a-real-password",
            " sslmode=require",
            " sslrootcert=custom.pem",
            " options=-cdefault_transaction_read_only=off",
            " service=untrusted",
        ):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                DatabaseSettings(base + suffix)

    def test_database_uses_managed_identity_tls_and_read_only_snapshot(self):
        base = "host=synthetic.postgres.database.azure.com dbname=synthetic user=synthetic-mi"
        credential = MagicMock()
        credential.get_token.return_value.token = "ephemeral-synthetic-db-credential"
        connection = MagicMock()
        connect = MagicMock()
        connect.return_value.__enter__.return_value = connection
        with (
            patch(
                "business_service.database.ManagedIdentityCredential",
                return_value=credential,
            ),
            patch("business_service.database.psycopg.connect", connect),
        ):
            database = Database(DatabaseSettings(base))
            credential.get_token.assert_not_called()
            with database.open_read() as actual:
                self.assertIs(actual, connection)
            database.close()
        credential.get_token.assert_called_once_with(
            "https://ossrdbms-aad.database.windows.net/.default"
        )
        self.assertEqual(connect.call_args.kwargs["sslmode"], "verify-full")
        self.assertEqual(connect.call_args.kwargs["sslrootcert"], "system")
        self.assertEqual(connect.call_args.kwargs["connect_timeout"], 5)
        self.assertIn(
            "default_transaction_read_only=on", connect.call_args.kwargs["options"]
        )
        self.assertIn("statement_timeout=5000", connect.call_args.kwargs["options"])
        connection.execute.assert_called_once_with(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
        )
        connect.return_value.__exit__.assert_called_once()
        credential.close.assert_called_once()

    def test_database_failure_redacts_driver_details(self):
        import psycopg

        base = "host=synthetic.postgres.database.azure.com dbname=synthetic user=synthetic-mi"
        credential = MagicMock()
        with (
            patch(
                "business_service.database.ManagedIdentityCredential",
                return_value=credential,
            ),
            patch(
                "business_service.database.psycopg.connect",
                side_effect=psycopg.OperationalError(
                    "ephemeral-synthetic-db-credential"
                ),
            ),
        ):
            database = Database(DatabaseSettings(base))
            with self.assertRaises(RuntimeError) as error, database.open_read():
                self.fail("Connection must not succeed.")
            database.close()
        self.assertEqual(str(error.exception), "Business data temporarily unavailable.")
        self.assertIsNone(error.exception.__cause__)


if __name__ == "__main__":
    unittest.main()
