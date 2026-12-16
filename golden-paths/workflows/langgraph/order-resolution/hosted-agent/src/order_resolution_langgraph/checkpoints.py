"""Entra-authenticated PostgreSQL connections for native LangGraph checkpoints."""

from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
import re
from typing import AsyncIterator

from azure.identity.aio import ManagedIdentityCredential
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import AsyncConnection
from psycopg.rows import dict_row


POSTGRES_SCOPE = "https://ossrdbms-aad.database.windows.net/.default"


@dataclass(frozen=True)
class CheckpointDatabase:
    host: str
    database: str
    user: str
    ca_file: str
    client_id: str | None = None
    port: int = 5432

    def __post_init__(self) -> None:
        if (
            len(self.host) > 253
            or re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
                            r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+", self.host)
            is None
        ):
            raise ValueError("Checkpoint host must be a fully qualified DNS name.")
        if any(
            not value or len(value) > 256 or any(ord(char) < 32 for char in value)
            for value in (self.database, self.user)
        ):
            raise ValueError("Checkpoint database and user must be nonempty bounded values.")
        if not isinstance(self.port, int) or isinstance(self.port, bool) or not 1 <= self.port <= 65535:
            raise ValueError("Checkpoint database port is invalid.")
        if not Path(self.ca_file).is_absolute() or not Path(self.ca_file).is_file():
            raise ValueError("Checkpoint CA bundle must be an existing absolute file.")
        if self.client_id is not None and not self.client_id.strip():
            raise ValueError("Managed identity client ID cannot be empty.")


@asynccontextmanager
async def open_checkpoint_saver(
    settings: CheckpointDatabase,
) -> AsyncIterator[AsyncPostgresSaver]:
    """Open one verified TLS connection with a fresh managed-identity token.

    Checkpoint schema migration is a separately authorized administrative step.
    """
    async with ManagedIdentityCredential(client_id=settings.client_id) as credential:
        token = await credential.get_token(POSTGRES_SCOPE)
        async with await AsyncConnection.connect(
            host=settings.host,
            port=settings.port,
            dbname=settings.database,
            user=settings.user,
            password=token.token,
            sslmode="verify-full",
            sslrootcert=settings.ca_file,
            connect_timeout=10,
            autocommit=True,
            prepare_threshold=0,
            row_factory=dict_row,
        ) as connection:
            yield AsyncPostgresSaver(connection)
