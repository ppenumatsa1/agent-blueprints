import asyncio
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

import psycopg
from aiohttp import ClientError
from azure.core.exceptions import (
    ClientAuthenticationError,
    ServiceRequestError,
    ServiceResponseError,
)
from azure.identity import CredentialUnavailableError

from app.domain.errors import NotFound
from app.infrastructure.database import (
    POSTGRES_TOKEN_SCOPE,
    AsyncManagedIdentityTokenProvider,
    DatabaseConnectionOptions,
    DatabaseConnector,
)
from app.infrastructure.store import PostgresStore


class AsyncStreamDatabaseTests(unittest.IsolatedAsyncioTestCase):
    def connector(self, auth_mode="managed-identity"):
        return DatabaseConnector(
            DatabaseConnectionOptions(
                "postgresql://localhost/test",
                auth_mode=auth_mode,
                password="password-canary",
                managed_identity_client_id="identity-client",
                tls_mode="verify-full",
                tls_root_cert="system",
            ),
            token_provider=Mock(),
        )

    def credential(self, token="token-canary"):
        return SimpleNamespace(
            get_token=AsyncMock(
                return_value=SimpleNamespace(token=token, expires_on=time.time() + 3600)
            ),
            close=AsyncMock(),
        )

    async def test_managed_identity_cache_expiration_and_read_only_parameters(self):
        connector = self.connector()
        first, second = self.credential(), self.credential("refreshed-canary")
        connection = Mock()
        with (
            patch(
                "azure.identity.aio.ManagedIdentityCredential", side_effect=[first, second]
            ) as factory,
            patch("psycopg.AsyncConnection.connect", new=AsyncMock(return_value=connection)) as db,
            patch("psycopg.connect") as sync_db,
        ):
            self.assertIs(await connector.connect_for_activity_stream(), connection)
            await connector.connect_for_activity_stream()
            first.get_token.assert_awaited_once_with(POSTGRES_TOKEN_SCOPE)
            first.close.assert_awaited_once()
            factory.assert_called_once_with(client_id="identity-client")
            connector._stream_token_provider._expires_at = 0
            await connector.connect_for_activity_stream()
            second.close.assert_awaited_once()
            self.assertEqual(db.call_args.kwargs["password"], "refreshed-canary")
            sync_db.assert_not_called()
        connector.token_provider.get_token.assert_not_called()
        parameters = db.call_args.kwargs
        self.assertEqual(parameters["sslmode"], "verify-full")
        self.assertEqual(parameters["sslrootcert"], "system")
        self.assertEqual(parameters["connect_timeout"], "5")
        self.assertIn("-cstatement_timeout=5000", parameters["options"])
        self.assertIn("-clock_timeout=5000", parameters["options"])
        self.assertIn("-cdefault_transaction_read_only=on", parameters["options"])
        self.assertTrue(parameters["autocommit"])

    async def test_password_compatibility_has_no_credential_acquisition(self):
        with (
            patch("azure.identity.aio.ManagedIdentityCredential") as factory,
            patch("psycopg.AsyncConnection.connect", new=AsyncMock()) as db,
        ):
            await self.connector("password").connect_for_activity_stream()
        factory.assert_not_called()
        self.assertEqual(db.call_args.kwargs["password"], "password-canary")
        self.assertEqual(db.call_args.kwargs["sslmode"], "verify-full")

    async def test_token_failure_and_expired_token_are_safe_and_close_resources(self):
        for invalid in (
            CredentialUnavailableError("private-unavailable"),
            ClientAuthenticationError("private-token-and-url"),
            ServiceRequestError("private-request"),
            ServiceResponseError("private-response"),
            ClientError("private-transport"),
            OSError("private-os"),
            TimeoutError("private-timeout"),
            "expired",
        ):
            with self.subTest(invalid=invalid):
                credential = self.credential()
                if invalid != "expired":
                    credential.get_token.side_effect = invalid
                else:
                    credential.get_token.return_value.expires_on = time.time()
                connector = self.connector()
                with (
                    patch("azure.identity.aio.ManagedIdentityCredential", return_value=credential),
                    patch("psycopg.AsyncConnection.connect", new=AsyncMock()) as db,
                ):
                    with self.assertRaises(psycopg.OperationalError) as failure:
                        await connector.connect_for_activity_stream()
                self.assertNotIn("private", str(failure.exception))
                self.assertIsNone(connector._stream_token_provider._token)
                credential.close.assert_awaited_once()
                db.assert_not_called()

    async def test_token_cancel_and_saturation_close_transport_release_slot(self):
        provider = AsyncManagedIdentityTokenProvider(None)
        credential = self.credential()
        started = asyncio.Event()

        async def blocked(scope):
            started.set()
            await asyncio.Event().wait()

        credential.get_token.side_effect = blocked
        with patch("azure.identity.aio.ManagedIdentityCredential", return_value=credential):
            task = asyncio.create_task(provider.get_token(POSTGRES_TOKEN_SCOPE))
            await started.wait()
            with self.assertRaises(psycopg.OperationalError):
                await provider.get_token(POSTGRES_TOKEN_SCOPE)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            credential.close.assert_awaited_once()
            credential.get_token.side_effect = None
            self.assertEqual(await provider.get_token(POSTGRES_TOKEN_SCOPE), "token-canary")
        self.assertEqual(len(asyncio.all_tasks()), 1)

    async def test_token_timeout_and_failed_close_do_not_cache_or_leak(self):
        credential = self.credential()
        credential.close.side_effect = OSError("private-close-canary")
        provider = AsyncManagedIdentityTokenProvider(None)
        with patch("azure.identity.aio.ManagedIdentityCredential", return_value=credential):
            with self.assertRaises(psycopg.OperationalError) as failure:
                await provider.get_token(POSTGRES_TOKEN_SCOPE)
        self.assertNotIn("private", str(failure.exception))
        self.assertIsNone(provider._token)
        credential.close.side_effect = None

        # Exercise the caller's bounded cancellation, not a synchronous credential thread.
        async def blocked(scope):
            await asyncio.Event().wait()

        credential.get_token.side_effect = blocked
        with patch("azure.identity.aio.ManagedIdentityCredential", return_value=credential):
            with self.assertRaises(TimeoutError):
                async with asyncio.timeout(0.01):
                    await provider.get_token(POSTGRES_TOKEN_SCOPE)
        self.assertEqual(credential.close.await_count, 2)
        self.assertEqual(len(asyncio.all_tasks()), 1)

    async def test_unexpected_programming_errors_propagate_without_caching_or_lost_capacity(self):
        for stage in ("token", "close"):
            with self.subTest(stage=stage):
                provider = AsyncManagedIdentityTokenProvider(None)
                credential = self.credential()
                failure = RuntimeError("programming-error")
                target = credential.get_token if stage == "token" else credential.close
                target.side_effect = failure
                with patch("azure.identity.aio.ManagedIdentityCredential", return_value=credential):
                    with self.assertRaises(RuntimeError) as caught:
                        await provider.get_token(POSTGRES_TOKEN_SCOPE)
                    self.assertIs(caught.exception, failure)
                    self.assertIsNone(provider._token)
                    credential.close.assert_awaited_once()
                    target.side_effect = None
                    self.assertEqual(await provider.get_token(POSTGRES_TOKEN_SCOPE), "token-canary")

    async def test_managed_identity_rejects_unsafe_tls_before_any_io(self):
        for tls_mode, root in (("require", "system"), ("verify-full", None)):
            connector = DatabaseConnector(
                DatabaseConnectionOptions(
                    "postgresql://localhost/test",
                    auth_mode="managed-identity",
                    tls_mode=tls_mode,
                    tls_root_cert=root,
                )
            )
            with (
                patch("azure.identity.aio.ManagedIdentityCredential") as factory,
                patch("psycopg.AsyncConnection.connect", new=AsyncMock()) as db,
            ):
                with self.assertRaises(psycopg.OperationalError):
                    await connector.connect_for_activity_stream()
            factory.assert_not_called()
            db.assert_not_called()

    async def test_managed_identity_query_closes_on_missing_case_error_and_cancellation(self):
        class Connection:
            def __init__(self):
                self.close = AsyncMock()
                self.execute = AsyncMock(
                    return_value=SimpleNamespace(fetchone=AsyncMock(return_value=None))
                )

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                await self.close()

        store = PostgresStore(
            "postgresql://localhost/test",
            auth_mode="managed-identity",
            tls_mode="verify-full",
            tls_root_cert="system",
        )
        for failure in ("missing", "query", "cancel"):
            with self.subTest(failure=failure):
                connection, credential = Connection(), self.credential()
                if failure == "query":
                    connection.execute.side_effect = psycopg.OperationalError("private-query")
                elif failure == "cancel":

                    async def blocked(*args):
                        await asyncio.Event().wait()

                    connection.execute.side_effect = blocked
                with (
                    patch("azure.identity.aio.ManagedIdentityCredential", return_value=credential),
                    patch(
                        "psycopg.AsyncConnection.connect",
                        new=AsyncMock(return_value=connection),
                    ),
                    patch.object(store._pool, "connection") as pooled,
                ):
                    expected = {
                        "missing": NotFound,
                        "query": psycopg.OperationalError,
                        "cancel": TimeoutError,
                    }[failure]
                    with self.assertRaises(expected):
                        async with asyncio.timeout(0.05):
                            await store.get_for_activity_stream(uuid4())
                    pooled.assert_not_called()
                connection.close.assert_awaited_once()
        self.assertEqual(len(asyncio.all_tasks()), 1)
