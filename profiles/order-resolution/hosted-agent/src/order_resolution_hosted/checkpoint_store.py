"""Case-scoped checkpoint persistence and hosted approval publication."""

import asyncio
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from agent_framework import CheckpointStorage, WorkflowCheckpoint, WorkflowCheckpointException
from agent_framework_foundry_hosting import CheckpointStoreProvider, FoundryRequestScope
from azure.ai.agentserver.core import FoundryAgentRequestContext
from psycopg import AsyncConnection

from app.order_resolution.approval_policy import DELEGATED_APPROVAL_PREFIX
from app.order_resolution.checkpoint_codec import decode_checkpoint, encode_checkpoint

from .application import CallerContext


class _HostedApprovalCheckpointStorage:
    def __init__(
        self,
        native: CheckpointStorage,
        scope: FoundryRequestScope | None,
        publish: Callable[[CallerContext, WorkflowCheckpoint], None],
    ) -> None:
        self._native = native
        self._scope = scope
        self._publish = publish

    async def save(self, checkpoint: WorkflowCheckpoint) -> str:
        if any(
            request_id.startswith(DELEGATED_APPROVAL_PREFIX)
            for request_id in checkpoint.pending_request_info_events
        ):
            scope = self._scope
            if scope is None:
                raise PermissionError("A scoped Foundry request is required.")
            await asyncio.to_thread(
                self._publish,
                CallerContext(scope.user_id or "", scope.session_id, scope.call_id or ""),
                checkpoint,
            )
        return await self._native.save(checkpoint)

    async def load(self, checkpoint_id: str) -> WorkflowCheckpoint:
        return await self._native.load(checkpoint_id)

    async def list_checkpoints(self, *, workflow_name: str) -> list[WorkflowCheckpoint]:
        return await self._native.list_checkpoints(workflow_name=workflow_name)

    async def list_checkpoint_ids(self, *, workflow_name: str) -> list[str]:
        return await self._native.list_checkpoint_ids(workflow_name=workflow_name)

    async def get_latest(self, *, workflow_name: str) -> WorkflowCheckpoint | None:
        return await self._native.get_latest(workflow_name=workflow_name)

    async def delete(self, checkpoint_id: str) -> bool:
        return await self._native.delete(checkpoint_id)


class HostedApprovalCheckpointProvider(CheckpointStoreProvider):
    def __init__(
        self,
        publish: Callable[[CallerContext, WorkflowCheckpoint], None],
        *,
        allowed_checkpoint_types: list[str],
    ) -> None:
        super().__init__(allowed_checkpoint_types=allowed_checkpoint_types)
        self._publish = publish

    def get_store_for_scope(
        self,
        *,
        scope: FoundryRequestScope | None,
        context_id: str,
        platform_context: FoundryAgentRequestContext,
    ) -> CheckpointStorage:
        native = super().get_store_for_scope(
            scope=scope, context_id=context_id, platform_context=platform_context
        )
        return _HostedApprovalCheckpointStorage(native, scope, self._publish)


class PostgresCheckpointStorage:
    def __init__(
        self,
        connect: Callable[[], AbstractAsyncContextManager[AsyncConnection[Any]]],
        *,
        case_id: UUID,
    ) -> None:
        self._connect = connect
        self._case_id = case_id

    async def save(self, checkpoint: WorkflowCheckpoint) -> str:
        encoded = encode_checkpoint(checkpoint)
        async with self._connect() as conn:
            cursor = await conn.execute(
                """
                INSERT INTO order_resolution_checkpoints
                    (case_id, checkpoint_id, workflow_name, payload)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (case_id, checkpoint_id) DO NOTHING
                """,
                (self._case_id, checkpoint.checkpoint_id, checkpoint.workflow_name, encoded),
            )
            if cursor.rowcount == 0:
                cursor = await conn.execute(
                    """
                    SELECT payload FROM order_resolution_checkpoints
                    WHERE case_id = %s AND checkpoint_id = %s
                    """,
                    (self._case_id, checkpoint.checkpoint_id),
                )
                if await cursor.fetchone() != (encoded,):
                    raise WorkflowCheckpointException("Conflicting Order Resolution checkpoint.")
        return checkpoint.checkpoint_id

    async def load(self, checkpoint_id: str) -> WorkflowCheckpoint:
        async with self._connect() as conn:
            cursor = await conn.execute(
                """
                SELECT payload FROM order_resolution_checkpoints
                WHERE case_id = %s AND checkpoint_id = %s
                """,
                (self._case_id, checkpoint_id),
            )
            row = await cursor.fetchone()
        if row is None:
            raise WorkflowCheckpointException("No checkpoint in this Order Resolution case.")
        checkpoint = decode_checkpoint(row[0])
        if checkpoint.checkpoint_id != checkpoint_id:
            raise WorkflowCheckpointException("Order Resolution checkpoint ID mismatch.")
        return checkpoint

    async def list_checkpoints(self, *, workflow_name: str) -> list[WorkflowCheckpoint]:
        async with self._connect() as conn:
            cursor = await conn.execute(
                """
                SELECT payload FROM order_resolution_checkpoints
                WHERE case_id = %s AND workflow_name = %s ORDER BY checkpoint_id
                """,
                (self._case_id, workflow_name),
            )
            return [decode_checkpoint(payload) for (payload,) in await cursor.fetchall()]

    async def list_checkpoint_ids(self, *, workflow_name: str) -> list[str]:
        checkpoints = await self.list_checkpoints(workflow_name=workflow_name)
        return [item.checkpoint_id for item in checkpoints]

    async def get_latest(self, *, workflow_name: str) -> WorkflowCheckpoint | None:
        checkpoints = await self.list_checkpoints(workflow_name=workflow_name)
        if not checkpoints:
            return None
        def timestamp(item: WorkflowCheckpoint) -> datetime:
            parsed = datetime.fromisoformat(item.timestamp)
            return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)

        latest = max(map(timestamp, checkpoints))
        candidates = [item for item in checkpoints if timestamp(item) == latest]
        parents = {item.previous_checkpoint_id for item in candidates}
        leaves = [item for item in candidates if item.checkpoint_id not in parents]
        return max(leaves or candidates, key=lambda item: item.checkpoint_id)

    async def delete(self, checkpoint_id: str) -> bool:
        async with self._connect() as conn:
            cursor = await conn.execute(
                """
                DELETE FROM order_resolution_checkpoints
                WHERE case_id = %s AND checkpoint_id = %s
                """,
                (self._case_id, checkpoint_id),
            )
            return cursor.rowcount == 1
