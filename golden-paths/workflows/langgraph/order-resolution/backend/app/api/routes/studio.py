import asyncio
from collections.abc import AsyncIterator
from typing import Annotated, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.api.dependencies import current_identity, poll_read, workflow_service
from app.api.routes import activity_stream as activity
from app.api.studio_schemas import (
    StepsOutput,
    StudioHistoryOutput,
    StudioViewOutput,
    StudioViewOutputV2,
    WorkflowEventsOutput,
    WorkflowEventsOutputV2,
    WorkflowEventsOutputV3,
)
from app.domain.errors import (
    AccessDenied,
    AuthenticationFailed,
    BlueprintError,
    HostedWorkflowError,
    InvalidInput,
    NotFound,
)
from app.infrastructure.identity import AuthenticatedRequest
from app.order_resolution.activity_stream import supports_replay_stream
from app.order_resolution.events import decode_event_cursor
from app.order_resolution.service import OrderResolutionService
from app.order_resolution.studio import StudioProjection
from app.usecases.service import WorkflowService

router = APIRouter(prefix="/studio/cases", tags=["studio"])
capabilities_router = APIRouter(prefix="/studio", tags=["studio"])
_EVENTS_MAX_VERSION = 3


class StudioCapabilities(BaseModel):
    schema_version: Literal["workflow-studio-capabilities/1"] = "workflow-studio-capabilities/1"
    approval_mode: Literal["assigned_reviewer", "app_users"]


@capabilities_router.get("/capabilities", response_model=StudioCapabilities)
def capabilities(
    actor: Annotated[AuthenticatedRequest, Depends(current_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> StudioCapabilities:
    del actor
    return StudioCapabilities(approval_mode=_projection(service).store.approval_mode)


def _projection(service: WorkflowService) -> StudioProjection:
    if not isinstance(service, OrderResolutionService):
        raise HostedWorkflowError("The Order Resolution Studio is unavailable.")
    return StudioProjection(service)


@router.get("", response_model=StudioHistoryOutput)
def history(
    actor: Annotated[AuthenticatedRequest, Depends(current_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
    status: Annotated[
        str | None,
        Query(pattern="^(created|pending|approved|rejected|completed|failed)$"),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
) -> StudioHistoryOutput:
    with poll_read(service):
        return _projection(service).history(
            actor.principal, status=status, cursor=cursor, limit=limit
        )


@router.get("/{case_id}", response_model=StudioViewOutput | StudioViewOutputV2)
def view(
    case_id: UUID,
    actor: Annotated[AuthenticatedRequest, Depends(current_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
    schema_version: Annotated[int, Query(ge=1, le=2)] = 1,
) -> StudioViewOutput | StudioViewOutputV2:
    with poll_read(service):
        return _projection(service).view(actor.principal, case_id, schema_version=schema_version)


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


@router.get(
    "/{case_id}/events",
    response_model=WorkflowEventsOutput | WorkflowEventsOutputV2 | WorkflowEventsOutputV3,
)
def events(
    case_id: UUID,
    actor: Annotated[AuthenticatedRequest, Depends(current_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
    response: Response,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
    after: Annotated[str | None, Query(max_length=128)] = None,
    schema_version: Annotated[int, Query(ge=1, le=_EVENTS_MAX_VERSION)] = 1,
) -> WorkflowEventsOutput | WorkflowEventsOutputV2 | WorkflowEventsOutputV3:
    try:
        with poll_read(service):
            page = _projection(service).events(
                actor.principal,
                case_id,
                after=after,
                limit=limit,
                schema_version=schema_version,
            )
            response.headers["X-Workflow-Event-Max-Version"] = str(_EVENTS_MAX_VERSION)
            return page
    except (psycopg.Error, TimeoutError) as exc:
        raise HTTPException(
            status_code=503, detail="Workflow events are temporarily unavailable."
        ) from exc


async def _next_stream_event(
    service: WorkflowService,
    actor: AuthenticatedRequest,
    case_id: UUID,
    position: int,
    schema_version: int,
):
    store = activity.stream_store(service)
    if not supports_replay_stream(service):
        raise activity.ActivityStreamCapacityError()
    return await store.next_workflow_event_for_stream(
        actor.principal, case_id, position, schema_version
    )


@router.get("/{case_id}/events/stream")
async def events_stream(
    case_id: UUID,
    request: Request,
    actor: Annotated[AuthenticatedRequest, Depends(activity.activity_stream_identity)],
    service: Annotated[WorkflowService, Depends(activity.activity_stream_service)],
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID", max_length=128)] = None,
    after: Annotated[str | None, Query(max_length=128)] = None,
    schema_version: Annotated[int, Query(ge=1, le=_EVENTS_MAX_VERSION)] = 1,
) -> StreamingResponse:
    try:
        await activity._activity_stream_runtime.call(
            activity.stream_activity,
            service,
            actor,
            case_id,
            timeout=activity.STREAM_SECONDS,
        )
        if last_event_id is not None and after is not None and last_event_id != after:
            raise InvalidInput("The workflow event cursor is invalid.")
        position = decode_event_cursor(
            case_id, last_event_id if last_event_id is not None else after
        )
        await activity._activity_stream_runtime.call(
            _next_stream_event,
            service,
            actor,
            case_id,
            position,
            schema_version,
            timeout=activity.STREAM_SECONDS,
        )
    except (activity.ActivityStreamCapacityError, TimeoutError, psycopg.Error) as exc:
        raise HTTPException(
            status_code=503, detail="Workflow events are temporarily unavailable."
        ) from exc

    async def stream() -> AsyncIterator[str]:
        current_position = position
        loop = asyncio.get_running_loop()
        deadline = loop.time() + activity.STREAM_SECONDS
        delivered = 0
        while delivered < 100:
            remaining = deadline - loop.time()
            if remaining <= 0:
                return
            try:
                current = await activity._activity_stream_runtime.call(
                    activity.stream_authenticate,
                    request,
                    actor.access_token,
                    timeout=remaining,
                )
                remaining = deadline - loop.time()
                if remaining <= 0:
                    return
                event = await activity._activity_stream_runtime.call(
                    _next_stream_event,
                    service,
                    current,
                    case_id,
                    current_position,
                    schema_version,
                    timeout=remaining,
                )
            except (AccessDenied, AuthenticationFailed, NotFound, InvalidInput):
                yield "event: unavailable\ndata: {}\n\n"
                return
            except (activity.ActivityStreamCapacityError, TimeoutError, psycopg.Error):
                yield "event: retry\ndata: {}\n\n"
                return
            except BlueprintError:
                yield "event: retry\ndata: {}\n\n"
                return
            if event is not None:
                yield (
                    f"event: workflow.event\nid: {event.cursor}\n"
                    f"data: {event.model_dump_json()}\n\n"
                )
                current_position = decode_event_cursor(case_id, event.cursor)
                delivered += 1
                continue
            yield ": heartbeat\n\n"
            remaining = deadline - loop.time()
            if remaining <= 0:
                return
            await asyncio.sleep(min(activity.HEARTBEAT_SECONDS, remaining))

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
