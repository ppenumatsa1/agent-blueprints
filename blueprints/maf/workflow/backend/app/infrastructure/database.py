import asyncio
import os
import queue
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import parse_qs, urlsplit

import psycopg
from aiohttp import ClientError
from azure.core.exceptions import (
    DecodeError,
    HttpResponseError,
    ServiceRequestError,
    ServiceResponseError,
)
from psycopg.rows import dict_row


POSTGRES_TOKEN_SCOPE = "https://ossrdbms-aad.database.windows.net/.default"
_ASYNC_CREDENTIAL_ERRORS = (
    HttpResponseError,
    ServiceRequestError,
    ServiceResponseError,
    DecodeError,
    ClientError,
    TimeoutError,
    ValueError,
    OSError,
)


class TokenProvider(Protocol):
    def get_token(self, scope: str) -> str: ...


class DefaultAzureCredentialTokenProvider:
    """Create the Azure credential only when the first token is requested."""

    def __init__(self, managed_identity_client_id: str | None):
        self._client_id = managed_identity_client_id
        self._credential = None
        self._lock = threading.Lock()

    def get_token(self, scope: str) -> str:
        if self._credential is None:
            with self._lock:
                if self._credential is None:
                    from azure.identity import DefaultAzureCredential

                    self._credential = DefaultAzureCredential(
                        managed_identity_client_id=self._client_id,
                        exclude_interactive_browser_credential=True,
                    )
        return self._credential.get_token(scope).token


class AsyncManagedIdentityTokenProvider:
    """Cache only tokens; each refresh owns and closes its asynchronous transport."""

    def __init__(self, managed_identity_client_id: str | None):
        self._client_id = managed_identity_client_id
        self._token = None
        self._expires_at = 0.0
        self._refresh_slot = threading.BoundedSemaphore(1)

    async def get_token(self, scope: str) -> str:
        if scope != POSTGRES_TOKEN_SCOPE:
            raise psycopg.OperationalError("Activity streaming is temporarily unavailable.")
        if self._token is not None and time.monotonic() < self._expires_at:
            return self._token
        if not self._refresh_slot.acquire(blocking=False):
            raise psycopg.OperationalError("Activity streaming is temporarily unavailable.")
        self._token = None
        self._expires_at = 0.0
        credential = None
        try:
            from azure.identity.aio import ManagedIdentityCredential

            credential = ManagedIdentityCredential(client_id=self._client_id)
            async with asyncio.timeout(5):
                token = await credential.get_token(scope)
            lifetime = token.expires_on - time.time() - 60
            if not token.token or lifetime <= 0:
                raise ValueError("Expired database credential.")
        except asyncio.CancelledError:
            raise
        except _ASYNC_CREDENTIAL_ERRORS:
            raise psycopg.OperationalError(
                "Activity streaming is temporarily unavailable."
            ) from None
        finally:
            try:
                if credential is not None:
                    try:
                        async with asyncio.timeout(1):
                            await credential.close()
                    except _ASYNC_CREDENTIAL_ERRORS:
                        self._token = None
                        self._expires_at = 0.0
                        raise psycopg.OperationalError(
                            "Activity streaming is temporarily unavailable."
                        ) from None
            finally:
                self._refresh_slot.release()
        self._token = token.token
        self._expires_at = time.monotonic() + max(0, token.expires_on - time.time() - 60)
        return self._token


@dataclass(frozen=True)
class DatabaseConnectionOptions:
    dsn: str
    auth_mode: str = "password"
    password: str | None = None
    managed_identity_client_id: str | None = None
    tls_mode: str | None = None
    tls_root_cert: str | None = None


class DatabaseConnector:
    def __init__(
        self,
        options: DatabaseConnectionOptions,
        token_provider: TokenProvider | None = None,
    ):
        self.options = options
        self.token_provider = token_provider
        self._stream_token_provider = AsyncManagedIdentityTokenProvider(
            options.managed_identity_client_id
        )

    def connect(self, *, dict_rows: bool = True):
        password = self.options.password
        if self.options.auth_mode == "managed-identity":
            provider = self.token_provider or DefaultAzureCredentialTokenProvider(
                self.options.managed_identity_client_id
            )
            self.token_provider = provider
            password = provider.get_token(POSTGRES_TOKEN_SCOPE)
        kwargs = {}
        if self.options.tls_mode:
            kwargs["sslmode"] = self.options.tls_mode
        if self.options.tls_root_cert:
            kwargs["sslrootcert"] = self.options.tls_root_cert
        if dict_rows:
            kwargs["row_factory"] = dict_row
        if password:
            kwargs["password"] = password
        return psycopg.connect(self.options.dsn, **kwargs)

    async def connect_for_activity_stream(self):
        if self.options.auth_mode not in ("password", "managed-identity"):
            raise psycopg.OperationalError("Activity streaming is temporarily unavailable.")
        parameters = psycopg.conninfo.conninfo_to_dict(self.options.dsn)
        parameters["options"] = (
            parameters.get("options", "")
            + " -cstatement_timeout=5000 -clock_timeout=5000 -cdefault_transaction_read_only=on"
        )
        parameters["connect_timeout"] = "5"
        if self.options.password:
            parameters["password"] = self.options.password
        if self.options.tls_mode:
            parameters["sslmode"] = self.options.tls_mode
        if self.options.tls_root_cert:
            parameters["sslrootcert"] = self.options.tls_root_cert
        async with asyncio.timeout(5):
            if self.options.auth_mode == "managed-identity":
                if (
                    parameters.get("sslmode") != "verify-full"
                    or parameters.get("sslrootcert") != "system"
                ):
                    raise psycopg.OperationalError("Activity streaming is temporarily unavailable.")
                parameters["password"] = await self._stream_token_provider.get_token(
                    POSTGRES_TOKEN_SCOPE
                )
            return await psycopg.AsyncConnection.connect(
                **parameters, row_factory=dict_row, autocommit=True
            )


class BoundedConnectionPool:
    """Small synchronous pool with bounded borrowers and expiring connections."""

    def __init__(
        self,
        factory: Callable[[], psycopg.Connection],
        *,
        min_size: int,
        max_size: int,
        timeout_seconds: float,
        max_lifetime_seconds: float,
        open_connection: Callable[[str], psycopg.Connection] | None = None,
        checkout_failure: Callable[[BaseException], None] | None = None,
    ):
        self._factory = factory
        self._open_connection = open_connection
        self._checkout_failure = checkout_failure
        self._min_size = min_size
        self._timeout = timeout_seconds
        self._max_lifetime = max_lifetime_seconds
        self._available: queue.LifoQueue[tuple[psycopg.Connection, float]] = queue.LifoQueue()
        self._borrowers = threading.BoundedSemaphore(max_size)
        self._opened = False
        self._closed = False
        self._lock = threading.Lock()

    def _create(self, reason: str) -> psycopg.Connection:
        if self._open_connection is not None:
            return self._open_connection(reason)
        return self._factory()

    def open(self) -> None:
        with self._lock:
            if self._closed:
                raise RuntimeError("The PostgreSQL pool is closed.")
            if self._opened:
                return
            created = []
            try:
                for _ in range(self._min_size):
                    created.append((self._create("initial"), time.monotonic()))
            except BaseException:
                for connection, _ in created:
                    connection.close()
                raise
            for item in created:
                self._available.put(item)
            self._opened = True

    def _borrow(self) -> tuple[psycopg.Connection, float]:
        self.open()
        if not self._borrowers.acquire(timeout=self._timeout):
            error = TimeoutError("The PostgreSQL connection pool is exhausted.")
            if self._checkout_failure is not None:
                self._checkout_failure(error)
            raise error
        try:
            try:
                connection, created_at = self._available.get_nowait()
            except queue.Empty:
                return self._create("growth"), time.monotonic()
            if connection.closed or time.monotonic() - created_at >= self._max_lifetime:
                connection.close()
                return self._create("replacement"), time.monotonic()
            return connection, created_at
        except BaseException:
            self._borrowers.release()
            raise

    @contextmanager
    def connection(self) -> Iterator[psycopg.Connection]:
        yield from self._connection()

    def _connection(self) -> Iterator[psycopg.Connection]:
        connection, created_at = self._borrow()
        reusable = True
        try:
            yield connection
            connection.commit()
        except BaseException:
            reusable = False
            try:
                connection.rollback()
            finally:
                raise
        finally:
            expired = time.monotonic() - created_at >= self._max_lifetime
            if reusable and not connection.closed and not expired and not self._closed:
                self._available.put((connection, created_at))
            else:
                connection.close()
            self._borrowers.release()

    def close(self) -> None:
        with self._lock:
            self._closed = True
            while True:
                try:
                    connection, _ = self._available.get_nowait()
                except queue.Empty:
                    break
                connection.close()


def connector_from_environment(dsn: str) -> DatabaseConnector:
    configured_tls = parse_qs(urlsplit(dsn).query).get("sslmode", ["disable"])[0]
    configured_root_cert = parse_qs(urlsplit(dsn).query).get("sslrootcert", [None])[0]
    tls_mode = os.environ.get("DATABASE_TLS_MODE", configured_tls)
    return DatabaseConnector(
        DatabaseConnectionOptions(
            dsn=dsn,
            auth_mode=os.environ.get("DATABASE_AUTH_MODE", "password"),
            password=os.environ.get("DATABASE_PASSWORD") or None,
            managed_identity_client_id=os.environ.get("DATABASE_MANAGED_IDENTITY_CLIENT_ID")
            or None,
            tls_mode=tls_mode,
            tls_root_cert=(
                os.environ.get("DATABASE_TLS_ROOT_CERT")
                or configured_root_cert
                or ("system" if tls_mode == "verify-full" else None)
            ),
        )
    )
