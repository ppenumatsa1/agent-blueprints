"""Offline cohosting checks: real signatures/ASGI adapters, no live database or Entra."""

import os
import unittest
from contextlib import contextmanager, asynccontextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import UUID

from cryptography.hazmat.primitives import serialization
from fastapi.testclient import TestClient

from business_service.auth import AuthSettings, BusinessTokenVerifier
from business_service.database import Database

from app.composition import create_app, _native_business_app
from app.config import Settings
from app.infrastructure.identity import EntraIdentity
from app.order_resolution.application import build_application
from app.order_resolution.persistence import OrderResolutionStore
from tests.backend.test_security import API, OWNER, REVIEWER, TENANT, TokenFixture

CLIENT = "70000000-0000-4000-8000-000000000007"
CASE = UUID("80000000-0000-4000-8000-000000000008")
ORDER = "synthetic-order-001"


class FixtureDatabase(Database):
    def __init__(self, events):
        self.events = events
        self.case = {
            "tenant_id": TENANT,
            "id": CASE,
            "owner_id": OWNER,
            "reviewer_id": REVIEWER,
            "approval_mode": "assigned_reviewer",
            "approval_policy_version": 1,
        }
        self.calls = []

    @contextmanager
    def open_read(self):
        yield self

    def get_case(self, connection, tenant_id, case_id):
        self.calls.append("case")
        return self.case if tenant_id == TENANT and case_id == CASE else None

    def get_order_summary(self, connection, tenant_id, case_id, order_id):
        self.calls.append("order")
        return (
            {
                "order_id": ORDER,
                "status": "shipped",
                "customer_name": "Synthetic Customer",
            }
            if (tenant_id, case_id, order_id) == (TENANT, CASE, ORDER)
            else None
        )

    def close(self):
        self.events.append("native-close")


class NativeBusinessCohostingTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.tokens = TokenFixture()
        self.settings = Settings(
            TENANT,
            API,
            "postgresql://synthetic-mi@synthetic.postgres.database.azure.com/synthetic"
            "?sslmode=verify-full&sslrootcert=system",
            Path("unused-synthetic-checkpoints"),
            database_auth_mode="managed-identity",
            database_managed_identity_client_id="60000000-0000-4000-8000-000000000006",
            database_tls_mode="verify-full",
            database_tls_root_cert="system",
        )
        self.env = {
            "ORDER_RESOLUTION_NATIVE_BUSINESS_ENABLED": "true",
            "BUSINESS_RESOURCE_URL": "https://testserver/api/business",
            "BUSINESS_ALLOWED_HOSTS": "testserver",
            "BUSINESS_ALLOWED_CLIENT_IDS": CLIENT,
            "BUSINESS_DATABASE_DSN": (
                "postgresql://synthetic-reader@synthetic.postgres.database.azure.com/synthetic"
                "?sslmode=verify-full&sslrootcert=system"
            ),
            "BUSINESS_DATABASE_MI_CLIENT_ID": "70000000-0000-4000-8000-000000000007",
        }
        self.database = FixtureDatabase(self.events)
        public = (
            self.tokens.first.public_key()
            .public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            .decode()
        )
        self.verifier = BusinessTokenVerifier(
            AuthSettings(TENANT, API, frozenset({CLIENT}), self.env["BUSINESS_RESOURCE_URL"]),
            public_key=public,
        )
        self.store = object.__new__(OrderResolutionStore)
        self.store.get = MagicMock(
            return_value=SimpleNamespace(
                id=CASE,
                tenant_id=TENANT,
                owner_id=OWNER,
                reviewer_id=REVIEWER,
                status="pending",
                decision=None,
                approval_mode="assigned_reviewer",
                approval_policy_version=1,
            )
        )
        self.store.get_current_proposal = MagicMock(
            return_value=SimpleNamespace(decision_handle_digest=None)
        )
        self.store.audit_authorization_denial = MagicMock()
        self.host = MagicMock()

    @asynccontextmanager
    async def api_lifespan(self, app):
        self.events.append("api-start")
        try:
            yield
        finally:
            self.events.append("api-close")

    @contextmanager
    def client(self, *, enabled="true", legacy=False):
        env = {**self.env, "ORDER_RESOLUTION_NATIVE_BUSINESS_ENABLED": enabled}
        if enabled is None:
            env.pop("ORDER_RESOLUTION_NATIVE_BUSINESS_ENABLED")
        if legacy:
            env["ORDER_RESOLUTION_TOOL_MCP_ENABLED"] = "true"

        @asynccontextmanager
        async def legacy_lifespan(app):
            self.events.append("legacy-start")
            try:
                yield
            finally:
                self.events.append("legacy-close")

        async def legacy_app(scope, receive, send):
            raise AssertionError("This test must not execute a legacy read.")

        with (
            patch.dict(os.environ, env, clear=True),
            patch("app.composition.create_lifespan", return_value=self.api_lifespan),
            patch("app.composition.OrderResolutionWorkflowHost", return_value=self.host),
            patch("business_service.app.BusinessTokenVerifier", return_value=self.verifier),
            patch("business_service.app.Database", return_value=self.database),
            patch(
                "app.order_resolution.order_mcp.create_order_mcp",
                return_value=(legacy_app, legacy_lifespan),
            ),
        ):
            app = create_app(
                self.settings,
                build_application(),
                store=self.store,
                identity=EntraIdentity(self.settings, self.tokens.client()),
            )
            with TestClient(app, base_url="https://testserver") as client:
                yield client

    def token(self, *, reviewer=False):
        return self.tokens.token(
            subject=REVIEWER if reviewer else OWNER,
            scopes="Orders.Read Payments.Read",
            roles=["Order.Supervisor", "Workflow.User", "Workflow.Approver"],
            azp=CLIENT,
            xms_act_fct="11",
        )

    def test_native_reads_are_mounted_in_existing_process_with_correct_metadata(self):
        token = self.token()
        with self.client() as client:
            headers = {"Authorization": f"Bearer {token}"}
            response = client.get(
                f"/api/business/cases/{CASE}/orders/{ORDER}/summary?run_id=synthetic",
                headers=headers,
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["order_id"], ORDER)
            metadata = client.get("/.well-known/oauth-protected-resource/api/business/mcp")
            self.assertEqual(metadata.status_code, 200, metadata.text)
            self.assertEqual(metadata.json()["resource"], "https://testserver/api/business/mcp")
            response = client.post(
                "/api/business/mcp",
                headers={
                    **headers,
                    "Accept": "application/json, text/event-stream",
                    "MCP-Protocol-Version": "2025-11-25",
                },
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {
                        "name": "get_order_summary",
                        "arguments": {
                            "request": {
                                "case_id": str(CASE),
                                "order_id": ORDER,
                                "run_id": "synthetic",
                            }
                        },
                    },
                },
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertFalse(response.json()["result"].get("isError", False), response.text)
            challenge = client.get(
                f"/api/business/cases/{CASE}/orders/{ORDER}/summary?run_id=synthetic"
            )
            self.assertIn(
                "https://testserver/.well-known/oauth-protected-resource/api/business/mcp",
                challenge.headers["WWW-Authenticate"],
            )
            self.assertEqual(self.events, ["api-start"])
        self.assertEqual(self.events, ["api-start", "native-close", "api-close"])

    def test_native_business_scopes_do_not_authorize_existing_workflow_mutations(self):
        with self.client() as client:
            for reviewer in (False, True):
                headers = {
                    "Authorization": f"Bearer {self.token(reviewer=reviewer)}",
                    "Idempotency-Key": "synthetic-native-negative",
                }
                response = client.post(
                    "/api/cases",
                    headers=headers,
                    json={"reviewer_id": REVIEWER, "payload": {}},
                )
                self.assertEqual(response.status_code, 403, response.text)
                response = client.post(
                    f"/api/cases/{CASE}/decision",
                    headers=headers,
                    json={
                        "decision": "approved",
                        "proposal_version": 1,
                        "action": "synthetic",
                        "destination_id": "synthetic",
                        "handle": "synthetic-current-handle",
                        "channel": "api",
                    },
                )
                self.assertEqual(response.status_code, 403, response.text)
            self.host.start.assert_not_called()
            self.host.resume.assert_not_called()

    def test_default_off_preserves_legacy_mount_and_does_not_close_unused_native_app(
        self,
    ):
        with self.client(enabled=None, legacy=True) as client:
            response = client.get(
                f"/api/business/cases/{CASE}/orders/{ORDER}/summary?run_id=synthetic"
            )
            self.assertEqual(response.status_code, 404)
            paths = [getattr(route, "path", "") for route in client.app.routes]
            self.assertIn("/api/order-tools", paths)
            self.assertNotIn("/api/business", paths)
        self.assertEqual(self.events, ["api-start", "legacy-start", "legacy-close", "api-close"])

    def test_both_mount_lifespans_are_retained(self):
        with self.client(legacy=True) as client:
            paths = [getattr(route, "path", "") for route in client.app.routes]
            self.assertIn("/api/order-tools", paths)
            self.assertIn("/api/business", paths)
        self.assertEqual(
            self.events,
            ["api-start", "legacy-start", "native-close", "legacy-close", "api-close"],
        )

    def test_cohost_rejects_resource_database_and_allowlist_drift(self):
        for update in (
            {"BUSINESS_AUDIENCE": "different-resource"},
            {"BUSINESS_TENANT_ID": CLIENT},
            {"BUSINESS_DATABASE_DSN": "postgresql://other/other"},
            {"BUSINESS_DATABASE_DSN": self.settings.database_url},
            {"BUSINESS_DATABASE_MI_CLIENT_ID": self.settings.database_managed_identity_client_id},
            {"BUSINESS_ALLOWED_ORIGINS": "https://evil.example"},
            {"BUSINESS_RESOURCE_URL": "https://testserver/wrong-path"},
            {"BUSINESS_ALLOWED_HOSTS": "*"},
            {"BUSINESS_ALLOWED_CLIENT_IDS": ""},
        ):
            with (
                self.subTest(update=update),
                patch.dict(os.environ, {**self.env, **update}, clear=True),
                self.assertRaises(ValueError),
            ):
                _native_business_app(self.settings)
        for settings in (
            replace(self.settings, database_auth_mode="password"),
            replace(
                self.settings,
                database_url="postgresql://runtime@synthetic/fixture",
                database_tls_mode="disable",
                database_tls_root_cert=None,
            ),
        ):
            with (
                patch.dict(os.environ, self.env, clear=True),
                self.assertRaises(ValueError),
            ):
                _native_business_app(settings)


if __name__ == "__main__":
    unittest.main()
