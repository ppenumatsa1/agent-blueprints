import hashlib
import json
from uuid import UUID

from psycopg.types.json import Jsonb

from app.api.studio_schemas import (
    ExecutorObservation,
    ObservationBatch,
    ObservationBatchV2,
    StepEvent,
)
from app.domain.errors import AccessDenied, Conflict, InvalidInput
from app.domain.models import Principal
from app.order_resolution.events import append_step, project_event
from app.usecases.history import CursorPosition


def _digest(value: dict) -> str:
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


class StudioStore:
    """Append-only observations and verified result reads, never effect callbacks."""

    def append_observations(
        self, case_id: UUID, batch: ObservationBatch | ObservationBatchV2
    ) -> int:
        digest = _digest({"case_id": str(case_id), **batch.model_dump(mode="json")})
        with self.connect() as connection:
            case = connection.execute(
                "SELECT id FROM wf_cases WHERE id = %s FOR KEY SHARE", (case_id,)
            ).fetchone()
            if case is None:
                raise AccessDenied("The observation conversation binding is not authorized.")
            binding = connection.execute(
                """
                SELECT b.conversation_id, b.channel
                FROM order_resolution_hosted_bindings b
                JOIN wf_cases c ON c.id = b.case_id
                WHERE b.case_id = %s
                FOR SHARE OF b
                """,
                (case_id,),
            ).fetchone()
            if (
                binding is None
                or binding["conversation_id"] != batch.conversation_id
                or binding["channel"] != batch.channel
            ):
                raise AccessDenied("The observation conversation binding is not authorized.")
            connection.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 6))",
                (f"studio-observations:{case_id}",),
            )
            phase_conflict = connection.execute(
                """
                SELECT 1 FROM order_resolution_observation_batches
                WHERE case_id = %s AND invocation_id = %s AND phase <> %s
                """,
                (case_id, batch.invocation_id, batch.phase),
            ).fetchone()
            if phase_conflict:
                raise Conflict("The observation invocation has a different phase.")
            connection.execute(
                """
                INSERT INTO order_resolution_observation_batches
                    (batch_id, case_id, invocation_id, phase, capture_status, request_digest)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (batch_id) DO NOTHING
                """,
                (
                    batch.batch_id,
                    case_id,
                    batch.invocation_id,
                    batch.phase,
                    batch.capture_status,
                    digest,
                ),
            )
            existing = connection.execute(
                "SELECT request_digest FROM order_resolution_observation_batches WHERE batch_id = %s",
                (batch.batch_id,),
            ).fetchone()
            if existing["request_digest"] != digest:
                raise Conflict("The frozen observation batch conflicts with an existing batch.")
            prior_rows = (
                connection.execute(
                    """
                    SELECT invocation_id, stage_instance_id, phase, stage, state, created_at, body
                    FROM order_resolution_observations
                    WHERE case_id = %s AND stage_instance_id = ANY(%s)
                    """,
                    (case_id, [event.stage_instance_id for event in batch.events]),
                ).fetchall()
                if batch.events
                else []
            )
            prior_stages: dict[UUID, list[dict]] = {}
            for row in prior_rows:
                prior_stages.setdefault(row["stage_instance_id"], []).append(row)
            records = []
            expected_digests = {}
            for event in batch.events:
                body = event.model_dump(mode="json")
                event_digest = _digest({"case_id": str(case_id), **body})
                other = prior_stages.setdefault(event.stage_instance_id, [])
                for prior in other:
                    if (
                        prior["invocation_id"] != event.invocation_id
                        or prior["phase"] != event.phase
                        or prior["stage"] != event.stage
                        or prior["body"].get("kind") != body.get("kind")
                        or (
                            prior["body"].get("trace_id") is not None
                            and event.trace_id is not None
                            and (
                                prior["body"]["trace_id"] != event.trace_id
                                or prior["body"]["span_id"] != event.span_id
                            )
                        )
                        or (
                            prior["state"] == "started"
                            and event.state != "started"
                            and event.created_at < prior["created_at"]
                        )
                        or (
                            prior["state"] != "started"
                            and event.state == "started"
                            and event.created_at > prior["created_at"]
                        )
                        or (
                            prior["state"] in ("succeeded", "failed")
                            and event.state in ("succeeded", "failed")
                            and prior["state"] != event.state
                        )
                    ):
                        raise Conflict("The stage instance conflicts with a captured observation.")
                other.append(
                    {
                        "invocation_id": event.invocation_id,
                        "phase": event.phase,
                        "stage": event.stage,
                        "state": event.state,
                        "created_at": event.created_at,
                        "body": body,
                    }
                )
                records.append({**body, "event_digest": event_digest, "body": body})
                expected_digests[event.event_id] = event_digest
            if records:
                inserted_rows = connection.execute(
                    """
                    INSERT INTO order_resolution_observations
                        (event_id, case_id, invocation_id, stage_instance_id,
                         phase, stage, state, created_at, event_digest, body)
                    SELECT x.event_id, %s, x.invocation_id, x.stage_instance_id,
                        x.phase, x.stage, x.state, x.created_at, x.event_digest, x.body
                    FROM jsonb_to_recordset(%s::jsonb) AS x(
                        event_id uuid, invocation_id uuid, stage_instance_id uuid,
                        phase text, stage text, state text, created_at timestamptz,
                        event_digest text, body jsonb
                    )
                    ON CONFLICT DO NOTHING
                    RETURNING event_id
                    """,
                    (case_id, Jsonb(records)),
                ).fetchall()
                stored_rows = connection.execute(
                    """
                    SELECT event_id, event_digest FROM order_resolution_observations
                    WHERE event_id = ANY(%s)
                    """,
                    (list(expected_digests),),
                ).fetchall()
                stored_digests = {row["event_id"]: row["event_digest"] for row in stored_rows}
                if stored_digests != expected_digests:
                    raise Conflict("The frozen event conflicts with an existing observation.")
                inserted = {row["event_id"] for row in inserted_rows}
                for event in batch.events:
                    if event.event_id in inserted:
                        append_step(connection, case_id, event)
        return len(batch.events)

    def list_workflow_events(
        self,
        actor: Principal,
        case_id: UUID,
        position: int,
        limit: int,
        schema_version: int = 1,
    ) -> tuple[list, bool, str]:
        if "workflow.read" not in actor.scopes:
            raise AccessDenied("Record access is not authorized.")
        if schema_version not in (1, 2, 3):
            raise InvalidInput("The workflow event schema version is invalid.")
        read_filter, filter_parameters = self._read_filter(actor)
        binding = (case_id, actor.tenant_id, *filter_parameters)
        with self.connect() as connection:
            coverage = connection.execute(
                """
                SELECT c.created_at < s.enabled_at OR NOT EXISTS (
                    SELECT 1 FROM order_resolution_events e
                    WHERE e.case_id = c.id AND e.source_key = 'case:created'
                ) AS legacy
                FROM wf_cases c CROSS JOIN order_resolution_event_schema s
                WHERE c.id = %s AND c.tenant_id = %s
                    AND {read_filter} AND s.version = 1
                """.format(read_filter=read_filter),
                binding,
            ).fetchone()
            if coverage is None:
                raise AccessDenied("Record access is not authorized.")
            if position:
                valid = connection.execute(
                    """
                    SELECT 1 FROM order_resolution_events e JOIN wf_cases c ON c.id = e.case_id
                    WHERE c.id = %s AND c.tenant_id = %s
                        AND {read_filter} AND e.position = %s
                    """.format(read_filter=read_filter),
                    (*binding, position),
                ).fetchone()
                if valid is None:
                    raise InvalidInput("The workflow event cursor is invalid.")
            rows = connection.execute(
                """
                SELECT e.position, e.event_id, e.event_type, e.body, e.recorded_at
                FROM order_resolution_events e JOIN wf_cases c ON c.id = e.case_id
                WHERE c.id = %s AND c.tenant_id = %s
                    AND {read_filter} AND e.position > %s
                    AND (%s >= 2 OR e.event_type NOT IN ('executor.observed', 'decision.denied'))
                    AND (%s >= 3 OR e.event_type <> 'tool.observed')
                ORDER BY e.position LIMIT %s
                """.format(read_filter=read_filter),
                (*binding, position, schema_version, schema_version, limit + 1),
            ).fetchall()
        return (
            [project_event(case_id, row, schema_version) for row in rows[:limit]],
            len(rows) > limit,
            "legacy" if coverage["legacy"] else "since_enabled",
        )

    async def next_workflow_event_for_stream(
        self, actor: Principal, case_id: UUID, position: int, schema_version: int = 1
    ):
        if "workflow.read" not in actor.scopes:
            raise AccessDenied("Record access is not authorized.")
        if schema_version not in (1, 2, 3):
            raise InvalidInput("The workflow event schema version is invalid.")
        read_filter, filter_parameters = self._read_filter(actor)
        async with await self._connector.connect_for_activity_stream() as connection:
            cursor = await connection.execute(
                """
                SELECT
                    EXISTS (
                        SELECT 1 FROM order_resolution_events previous
                        WHERE previous.case_id = c.id AND previous.position = %s
                    ) AS cursor_exists,
                    e.position, e.event_id, e.event_type, e.body, e.recorded_at
                FROM wf_cases c
                LEFT JOIN LATERAL (
                    SELECT position, event_id, event_type, body, recorded_at
                    FROM order_resolution_events
                    WHERE case_id = c.id AND position > %s
                        AND (%s >= 2 OR event_type NOT IN ('executor.observed', 'decision.denied'))
                        AND (%s >= 3 OR event_type <> 'tool.observed')
                    ORDER BY position LIMIT 1
                ) e ON TRUE
                WHERE c.id = %s AND c.tenant_id = %s
                    AND {read_filter}
                """.format(read_filter=read_filter),
                (
                    position,
                    position,
                    schema_version,
                    schema_version,
                    case_id,
                    actor.tenant_id,
                    *filter_parameters,
                ),
            )
            row = await cursor.fetchone()
        if row is None:
            raise AccessDenied("Record access is not authorized.")
        if position and not row["cursor_exists"]:
            raise InvalidInput("The workflow event cursor is invalid.")
        return project_event(case_id, row, schema_version) if row["event_id"] is not None else None

    def list_steps(
        self,
        actor: Principal,
        case_id: UUID,
        cursor: CursorPosition | None,
        limit: int,
        schema_version: int = 1,
    ) -> tuple[list[StepEvent | ExecutorObservation], bool, str]:
        if schema_version not in (1, 2):
            raise InvalidInput("The workflow event schema version is invalid.")
        read_filter, filter_parameters = self._read_filter(actor)
        conditions = [
            "o.case_id = %s",
            "c.tenant_id = %s",
            read_filter,
        ]
        parameters: list[object] = [
            case_id,
            actor.tenant_id,
            *filter_parameters,
        ]
        if schema_version == 1:
            conditions.append("COALESCE(o.body->>'kind', '') <> 'executor'")
        if cursor is not None:
            conditions.append("(o.created_at, o.event_id) < (%s, %s)")
            parameters.extend((cursor.created_at, cursor.row_id))
        parameters.append(limit + 1)
        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT o.body FROM order_resolution_observations o
                JOIN wf_cases c ON c.id = o.case_id
                WHERE {" AND ".join(conditions)}
                ORDER BY o.created_at DESC, o.event_id DESC LIMIT %s
                """,
                parameters,
            ).fetchall()
            coverage = connection.execute(
                f"""
                SELECT
                    c.created_at < (
                        SELECT enabled_at FROM order_resolution_observation_schema
                        WHERE version = 1
                    ) AS legacy,
                    EXISTS (SELECT 1 FROM order_resolution_observation_batches b
                        WHERE b.case_id = c.id) AS captured,
                    EXISTS (SELECT 1 FROM order_resolution_observations o
                        WHERE o.case_id = c.id) AS observed,
                    EXISTS (SELECT 1 FROM order_resolution_observations o
                        WHERE o.case_id = c.id AND o.body->>'kind' = 'executor') AS native,
                    EXISTS (
                        SELECT 1 FROM order_resolution_observation_batches b
                        WHERE b.case_id = c.id AND (
                            b.capture_status = 'incomplete'
                            OR NOT EXISTS (
                                SELECT 1 FROM order_resolution_observation_batches done
                                WHERE done.case_id = b.case_id
                                    AND done.invocation_id = b.invocation_id
                                    AND done.phase = b.phase
                                    AND done.capture_status = 'complete'
                            )
                        )
                    ) AS unfinished,
                    EXISTS (
                        SELECT 1 FROM order_resolution_observations o WHERE o.case_id = c.id
                        GROUP BY stage_instance_id
                        HAVING count(*) <> 2
                            OR count(*) FILTER (WHERE state = 'started') <> 1
                            OR count(*) FILTER (WHERE state IN ('succeeded', 'failed')) <> 1
                    ) AS unpaired,
                    EXISTS (
                        SELECT 1 FROM wf_decisions d
                        WHERE d.case_id = c.id AND NOT EXISTS (
                            SELECT 1 FROM order_resolution_observation_batches b
                            WHERE b.case_id = d.case_id AND b.phase = 'resume'
                        )
                    ) AS missing_resume
                FROM wf_cases c
                WHERE c.id = %s AND c.tenant_id = %s AND {read_filter}
                """,
                (case_id, actor.tenant_id, *filter_parameters),
            ).fetchone()
            if coverage is None:
                raise AccessDenied("Record access is not authorized.")
        completeness = (
            "legacy_lifecycle_only"
            if not coverage["captured"] and coverage["legacy"]
            else "incomplete"
            if (
                not coverage["captured"]
                or not coverage["observed"]
                or coverage["unfinished"]
                or coverage["unpaired"]
                or coverage["missing_resume"]
                or (schema_version == 1 and coverage["native"])
            )
            else "complete"
        )
        return (
            [
                (
                    ExecutorObservation if row["body"].get("kind") == "executor" else StepEvent
                ).model_validate(row["body"])
                for row in rows[:limit]
            ],
            len(rows) > limit,
            completeness,
        )

    def verified_studio_actions(self, case_id: UUID, proposal) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT a.action AS type, a.amount::text AS amount, a.currency
                FROM order_resolution_actions a
                JOIN order_resolution_effects e
                    ON e.effect_key = a.effect_key AND e.case_id = a.case_id
                    AND e.proposal_version = a.proposal_version
                    AND e.action = a.action AND e.destination_id = a.destination_id
                WHERE a.case_id = %s AND a.proposal_version = %s
                    AND a.action = %s AND a.destination_id = %s
                    AND e.status = 'verified' AND e.result_digest IS NOT NULL
                ORDER BY a.created_at
                """,
                (
                    case_id,
                    proposal.proposal_version,
                    proposal.action,
                    proposal.destination_id,
                ),
            ).fetchall()
        return [
            {**row, "quantity": 1 if row["type"] == "replacement_shipment" else None}
            for row in rows
        ]
