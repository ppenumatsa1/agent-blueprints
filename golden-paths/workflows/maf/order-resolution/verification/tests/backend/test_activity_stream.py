import os
import time
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.errors import install_exception_handlers
from app.api.routes.activity_stream import StreamSigningKeys, router
from app.api.routes.activity_stream import stream_store
from app.composition import create_app
from app.config import Settings
from app.domain.policy import CaseAccessPolicy
from app.infrastructure.identity import EntraIdentity
from app.order_resolution.acceptance import AcceptanceFaults
from app.order_resolution.application import build_application
from app.order_resolution.persistence import OrderResolutionStore
from app.order_resolution.service import OrderResolutionService
from tests.backend import test_security
from tests.backend.test_cloud_integration import hosted_settings


class OrderResolutionActivityStreamTests(test_security.ActivityStreamTests):
    def setUp(self):
        super().setUp()
        self.store = OrderResolutionStore("postgresql://localhost/test", pool_max_size=2)
        self.store.acceptance_faults = AcceptanceFaults(enabled=True, deployment_revision="a" * 40)
        self.service = OrderResolutionService(self.store, Mock(), Mock(), CaseAccessPolicy())
        self.app.state.service = self.service

    def test_explicit_profile_managed_identity_capability_refreshes(self):
        self.store._connector.options = replace(
            self.store._connector.options,
            auth_mode="managed-identity",
            tls_mode="verify-full",
            tls_root_cert="system",
        )
        with (
            patch("app.api.routes.activity_stream.STREAM_SECONDS", 1),
            patch("app.api.routes.activity_stream.HEARTBEAT_SECONDS", 1),
            patch("app.api.routes.activity_stream.asyncio.sleep", new_callable=AsyncMock),
        ):
            response = self.client.get(self.path, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.text.count("event: activity.refresh"), 1)
        self.assertNotIn("data: [", response.text)

    def test_unknown_profile_subclass_and_instance_overrides_fall_back(self):
        class UnknownService(OrderResolutionService):
            pass

        original = self.service
        self.app.state.service = UnknownService(self.store, Mock(), Mock(), CaseAccessPolicy())
        self.assertEqual(self.client.get(self.path, headers=self.headers).status_code, 503)
        self.app.state.service = original
        self.store.get_for_activity_stream = AsyncMock()
        self.assertEqual(self.client.get(self.path, headers=self.headers).status_code, 503)
        self.store.get_for_activity_stream.assert_not_called()
        del self.store.get_for_activity_stream
        original.policy.authorize_read = Mock()
        self.assertEqual(self.client.get(self.path, headers=self.headers).status_code, 503)
        original.policy.authorize_read.assert_not_called()
        self.identity.authenticate.assert_not_called()

    def test_active_sync_fault_remains_armed_without_disabling_async_refresh(self):
        self.store.acceptance_faults.set_postgres_transient(True)
        with self.assertRaisesRegex(RuntimeError, "Injected synthetic PostgreSQL"):
            self.store.connect()
        with (
            patch("app.api.routes.activity_stream.STREAM_SECONDS", 1),
            patch("app.api.routes.activity_stream.HEARTBEAT_SECONDS", 1),
            patch("app.api.routes.activity_stream.asyncio.sleep", new_callable=AsyncMock),
        ):
            response = self.client.get(self.path, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertIn("event: activity.refresh", response.text)
        self.assertTrue(self.store.acceptance_faults.postgres_transient())


class ProfileManagedIdentityIntegrationTests(unittest.TestCase):
    def test_actual_hosted_poc_constructor_supports_configured_unarmed_controller(self):
        settings = replace(
            hosted_settings(),
            database_managed_identity_client_id=test_security.API,
            acceptance_mode=True,
            deployment_revision="a" * 40,
        )
        with (
            patch.dict(
                os.environ,
                {
                    "ORDER_RESOLUTION_POC_SELF_DECISION": "true",
                    "ORDER_RESOLUTION_POC_SCOPE": "isolated-development",
                },
            ),
            patch("app.order_resolution.poc.ManagedIdentityOnly") as synchronous,
            patch("app.composition._build_hosted_workflow_host", return_value=Mock()),
            patch("psycopg.connect") as database,
        ):
            app = create_app(settings, build_application())
        self.addCleanup(app.state.telemetry.shutdown)
        self.addCleanup(app.state.service.store.close)
        store = app.state.service.store
        self.assertIs(stream_store(app.state.service), store)
        self.assertTrue(store.poc_enabled)
        self.assertTrue(app.state.service.hosted_mode)
        self.assertIs(type(store.acceptance_faults), AcceptanceFaults)
        self.assertTrue(store.acceptance_faults.enabled)
        self.assertFalse(store.acceptance_faults.postgres_transient())
        self.assertEqual(store.acceptance_faults.armed(uuid4()), [])
        synchronous.return_value.get_token.assert_not_called()
        database.assert_not_called()

    def test_real_authentication_and_async_profile_read_revoke_without_pool_or_sync_tokens(self):
        tokens = test_security.TokenFixture()
        settings = Settings(
            test_security.TENANT,
            test_security.API,
            "postgresql://localhost/test",
            Path("test-checkpoints"),
        )
        store = OrderResolutionStore(
            settings.database_url,
            auth_mode="managed-identity",
            tls_mode="verify-full",
            tls_root_cert="system",
        )
        store.acceptance_faults = AcceptanceFaults(enabled=True, deployment_revision="a" * 40)
        case_id = uuid4()
        row = dict(
            id=case_id,
            tenant_id=test_security.TENANT,
            owner_id=test_security.OWNER,
            reviewer_id=test_security.REVIEWER,
            payload={},
            status="pending",
            decision=None,
            request_id=None,
            checkpoint_id=None,
            terminal_checkpoint_id=None,
            execution_complete=False,
            failure_code=None,
        )
        revoked = {**row, "owner_id": test_security.STRANGER, "reviewer_id": test_security.STRANGER}
        connections = []

        class Connection:
            def __init__(self, value):
                self.execute = AsyncMock(
                    return_value=SimpleNamespace(fetchone=AsyncMock(return_value=value))
                )
                self.close = AsyncMock()

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                await self.close()

        for value in (row, row, revoked, row, row, revoked):
            connections.append(Connection(value))
        app = FastAPI()
        app.state.service = OrderResolutionService(store, Mock(), Mock(), CaseAccessPolicy())
        app.state.identity = EntraIdentity(settings, Mock())
        install_exception_handlers(app)
        app.include_router(router, prefix="/api")
        credential = SimpleNamespace(
            get_token=AsyncMock(
                return_value=SimpleNamespace(
                    token="database-token-canary", expires_on=time.time() + 3600
                )
            ),
            close=AsyncMock(),
        )
        with (
            patch("azure.identity.aio.ManagedIdentityCredential", return_value=credential),
            patch("psycopg.AsyncConnection.connect", new=AsyncMock(side_effect=connections)),
            patch("psycopg.connect") as synchronous,
            patch.object(store._pool, "connection") as pool,
            patch(
                "app.api.routes.activity_stream.stream_signing_keys",
                new=AsyncMock(
                    return_value=StreamSigningKeys({"keys": [tokens.jwk(tokens.first, "one")]})
                ),
            ),
            patch("app.api.routes.activity_stream.STREAM_SECONDS", 2),
            patch("app.api.routes.activity_stream.HEARTBEAT_SECONDS", 1),
            patch("app.api.routes.activity_stream.asyncio.sleep", new_callable=AsyncMock),
        ):
            for armed in (False, True):
                with self.subTest(sync_postgres_fault=armed):
                    store.acceptance_faults.set_postgres_transient(armed)
                    response = TestClient(app).get(
                        f"/api/cases/{case_id}/activity/stream",
                        headers={"Authorization": f"Bearer {tokens.token()}"},
                    )
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.text.count("event: activity.refresh"), 1)
                    self.assertIn("event: unavailable", response.text)
                    self.assertNotIn("canary", response.text)
                    self.assertEqual(store.acceptance_faults.postgres_transient(), armed)
        credential.get_token.assert_awaited_once()
        credential.close.assert_awaited_once()
        for connection in connections:
            connection.close.assert_awaited_once()
        synchronous.assert_not_called()
        pool.assert_not_called()
        app.state.identity.jwks.get_signing_key_from_jwt.assert_not_called()
