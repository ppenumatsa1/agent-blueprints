import re
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from app.api.studio_schemas import (
    EVENT_DATA_TYPES,
    EVENT_DATA_TYPES_V2,
    EVENT_DATA_TYPES_V3,
    CaseCreatedEventData,
    CaseStatusEventData,
    DecisionDeniedEventData,
    DecisionEventData,
    EffectEventData,
    EventData,
    EventDataV2,
    EventDataV3,
    ExecutorObservation,
    ExecutorObservedEventData,
    StepEvent,
    StepObservedEventData,
    ToolObservedEventData,
    WorkflowEvent,
    WorkflowEventV2,
    WorkflowEventV3,
)
from app.domain.errors import Conflict, InvalidInput, NotFound

_CURSOR = re.compile(
    r"we1\.([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})"
    r"\.([1-9][0-9]{0,18})"
)
_MAX_POSITION = 2**63 - 1
_SAFE_FAILURE_CODES = frozenset(
    {
        "policy_evidence_missing",
        "policy_evidence_invalid",
        "policy_evidence_conflict",
        "action_failed",
    }
)


def event_cursor(case_id: UUID, position: int) -> str:
    if not 1 <= position <= _MAX_POSITION:
        raise ValueError("The workflow event position is invalid.")
    return f"we1.{case_id}.{position}"


def decode_event_cursor(case_id: UUID, cursor: str | None) -> int:
    if cursor is None:
        return 0
    if not isinstance(cursor, str) or len(cursor) > 128:
        raise InvalidInput("The workflow event cursor is invalid.")
    match = _CURSOR.fullmatch(cursor)
    if match is None or match.group(1) != str(case_id):
        raise InvalidInput("The workflow event cursor is invalid.")
    position = int(match.group(2))
    if position > _MAX_POSITION:
        raise InvalidInput("The workflow event cursor is invalid.")
    return position


def append_event(
    connection,
    case_id: UUID,
    source_key: str,
    event_type: str,
    data: EventData | EventDataV2 | EventDataV3,
) -> None:
    allowed_types = (
        EVENT_DATA_TYPES.get(event_type),
        EVENT_DATA_TYPES_V2.get(event_type),
        EVENT_DATA_TYPES_V3.get(event_type),
    )
    if not 1 <= len(source_key) <= 256 or type(data) not in allowed_types:
        raise ValueError("The workflow event projection is invalid.")
    body = data.model_dump(mode="json")
    connection.execute(
        """
        INSERT INTO order_resolution_event_heads (case_id) VALUES (%s)
        ON CONFLICT (case_id) DO NOTHING
        """,
        (case_id,),
    )
    connection.execute(
        "SELECT last_position FROM order_resolution_event_heads WHERE case_id = %s FOR UPDATE",
        (case_id,),
    ).fetchone()
    existing = connection.execute(
        """
        SELECT event_type, body FROM order_resolution_events
        WHERE case_id = %s AND source_key = %s
        """,
        (case_id, source_key),
    ).fetchone()
    if existing is not None:
        if existing["event_type"] != event_type or existing["body"] != body:
            raise Conflict("The workflow event source conflicts with its existing projection.")
        return
    head = connection.execute(
        """
        UPDATE order_resolution_event_heads SET last_position = last_position + 1
        WHERE case_id = %s RETURNING last_position
        """,
        (case_id,),
    ).fetchone()
    connection.execute(
        """
        INSERT INTO order_resolution_events
            (case_id, position, event_id, source_key, event_type, body)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (case_id, head["last_position"], uuid4(), source_key, event_type, Jsonb(body)),
    )


def append_case_created(connection, case_id: UUID) -> None:
    append_event(connection, case_id, "case:created", "case.created", CaseCreatedEventData())


def append_tool_observation(
    connection, case_id: UUID, observation_id: UUID, observation: ToolObservedEventData
) -> None:
    """Append a caller-observed fact in the caller's transaction.

    The trusted caller supplies fresh random UUIDv4 identifiers, never external IDs,
    and reuses observation_id for retries. No execution or authorization is inferred.
    """
    if not isinstance(observation_id, UUID) or observation_id.version != 4:
        raise ValueError("An opaque UUIDv4 observation identifier is required.")
    if type(observation) is not ToolObservedEventData:
        raise ValueError("A typed tool observation is required.")
    validated = ToolObservedEventData.model_validate(observation.model_dump())
    append_event(connection, case_id, f"tool:{observation_id}", "tool.observed", validated)


def append_case_status(connection, case_id: UUID, source_key: str) -> None:
    row = connection.execute(
        "SELECT status, execution_complete, failure_code FROM wf_cases WHERE id = %s",
        (case_id,),
    ).fetchone()
    if row is None:
        raise NotFound("Record not found.")
    code = row["failure_code"]
    safe_code = code if code in _SAFE_FAILURE_CODES else "workflow_failed" if code else None
    append_event(
        connection,
        case_id,
        source_key,
        "case.status",
        CaseStatusEventData(
            status=row["status"],
            execution_complete=row["execution_complete"],
            failure_code=safe_code,
        ),
    )


def append_decision(connection, case_id: UUID, proposal_version: int, decision: str) -> None:
    append_event(
        connection,
        case_id,
        f"decision:{proposal_version}",
        "decision.recorded",
        DecisionEventData(decision=decision),
    )


def append_decision_denied(connection, case_id: UUID, audit_id: int) -> None:
    append_event(
        connection,
        case_id,
        f"decision-denied:{audit_id}",
        "decision.denied",
        DecisionDeniedEventData(),
    )


def append_effect(connection, request, status: str) -> None:
    identity = request.identity
    append_event(
        connection,
        UUID(identity.case_id),
        f"effect:{request.key}:{status}",
        "effect.status",
        EffectEventData(
            status=status,
            action=identity.action,
            proposal_version=identity.proposal_version,
        ),
    )


def append_step(connection, case_id: UUID, event: StepEvent | ExecutorObservation) -> None:
    if isinstance(event, ExecutorObservation):
        append_event(
            connection,
            case_id,
            f"step:{event.event_id}",
            "executor.observed",
            ExecutorObservedEventData(
                executor_id=event.stage,
                phase=event.phase,
                state=event.state,
                invocation_id=event.invocation_id,
                executor_instance_id=event.stage_instance_id,
                observed_at=event.created_at,
            ),
        )
        return
    append_event(
        connection,
        case_id,
        f"step:{event.event_id}",
        "step.observed",
        StepObservedEventData(
            phase=event.phase,
            stage=event.stage,
            state=event.state,
            invocation_id=event.invocation_id,
            stage_instance_id=event.stage_instance_id,
            observed_at=event.created_at,
        ),
    )


def project_event(case_id: UUID, row: dict, schema_version: int = 1) -> WorkflowEvent:
    try:
        event_type = row["event_type"]
        data_types = {
            1: EVENT_DATA_TYPES,
            2: EVENT_DATA_TYPES_V2,
            3: EVENT_DATA_TYPES_V3,
        }[schema_version]
        data_type = data_types[event_type]
        data = data_type.model_validate(row["body"])
        event_class = {1: WorkflowEvent, 2: WorkflowEventV2, 3: WorkflowEventV3}[schema_version]
        return event_class(
            case_id=case_id,
            event_id=row["event_id"],
            cursor=event_cursor(case_id, row["position"]),
            type=event_type,
            recorded_at=row["recorded_at"],
            data=data,
        )
    except (KeyError, TypeError, ValueError, ValidationError):
        raise psycopg.DataError("Workflow events are temporarily unavailable.") from None
