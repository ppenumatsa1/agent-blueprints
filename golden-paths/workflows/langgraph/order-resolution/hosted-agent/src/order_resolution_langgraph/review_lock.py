"""Case ownership on the same connection as the native checkpoint saver."""

import hashlib
from contextlib import asynccontextmanager
from uuid import UUID

from psycopg import AsyncConnection


class ReviewLockBusy(RuntimeError):
    """A live invocation owns this case; recovery may inspect it later."""


def lock_key(case_id: str) -> int:
    digest = hashlib.sha256(
        b"order-resolution-review-lock-v1\x00" + UUID(case_id).bytes
    ).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


@asynccontextmanager
async def review_lock(saver, case_id: str):
    connection = saver.conn
    if not isinstance(connection, AsyncConnection):
        raise RuntimeError("Review ownership requires a dedicated PostgreSQL connection.")
    key = lock_key(case_id)
    cursor = await connection.execute("SELECT pg_try_advisory_lock(%s) AS acquired", (key,))
    row = await cursor.fetchone()
    if not (row["acquired"] if isinstance(row, dict) else row[0]):
        raise ReviewLockBusy("The review is already owned by another worker.")
    try:
        yield
    finally:
        cursor = await connection.execute("SELECT pg_advisory_unlock(%s) AS released", (key,))
        row = await cursor.fetchone()
        if not (row["released"] if isinstance(row, dict) else row[0]):
            raise RuntimeError("The review ownership lock was lost.")
