"""Resume the exact waiting graph for a decision already authorized by the API."""

from collections.abc import AsyncIterator

from agent_framework import (
    CheckpointStorage,
    Workflow,
    WorkflowCheckpointException,
    WorkflowEvent,
)

from app.order_resolution.checkpoint_codec import waiting_approval
from app.order_resolution.workflow import OrderResolutionDecision


async def resume_pending_checkpoint(
    workflow: Workflow,
    storage: CheckpointStorage,
    *,
    checkpoint_id: str,
    decision: OrderResolutionDecision,
) -> AsyncIterator[WorkflowEvent]:
    checkpoint = await storage.load(checkpoint_id)
    if (
        checkpoint.checkpoint_id != checkpoint_id
        or checkpoint.workflow_name != workflow.name
        or waiting_approval(checkpoint) != (decision.case_id, decision.conversation_id, decision.handle)
    ):
        raise WorkflowCheckpointException(
            "The checkpoint does not match the authorized pending Order Resolution decision."
        )
    async for event in workflow.run(
        checkpoint_id=checkpoint_id,
        checkpoint_storage=storage,
        responses={decision.handle: decision},
        stream=True,
    ):
        yield event
