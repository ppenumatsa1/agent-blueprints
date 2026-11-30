from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import current_identity, poll_read, workflow_service
from app.api.studio_schemas import StepsOutput, StudioHistoryOutput, StudioViewOutput
from app.domain.errors import HostedWorkflowError
from app.infrastructure.identity import AuthenticatedRequest
from app.order_resolution.service import OrderResolutionService
from app.order_resolution.studio import StudioProjection
from app.usecases.service import WorkflowService

router = APIRouter(prefix="/studio/cases", tags=["studio"])


def _projection(service: WorkflowService) -> StudioProjection:
    if not isinstance(service, OrderResolutionService):
        raise HostedWorkflowError("The Order Resolution Studio is unavailable.")
    return StudioProjection(service)


@router.get("", response_model=StudioHistoryOutput)
def history(
    actor: Annotated[AuthenticatedRequest, Depends(current_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
    status: Annotated[
        str | None, Query(pattern="^(created|pending|approved|rejected|completed|failed)$")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
) -> StudioHistoryOutput:
    with poll_read(service):
        return _projection(service).history(
            actor.principal, status=status, cursor=cursor, limit=limit
        )


@router.get("/{case_id}", response_model=StudioViewOutput)
def view(
    case_id: UUID,
    actor: Annotated[AuthenticatedRequest, Depends(current_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> StudioViewOutput:
    with poll_read(service):
        return _projection(service).view(actor.principal, case_id)


@router.get("/{case_id}/steps", response_model=StepsOutput)
def steps(
    case_id: UUID,
    actor: Annotated[AuthenticatedRequest, Depends(current_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
) -> StepsOutput:
    with poll_read(service):
        return _projection(service).steps(actor.principal, case_id, cursor=cursor, limit=limit)
