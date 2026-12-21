import hashlib
import hmac
import json
import re
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

from app.domain.errors import (
    AccessDenied,
    ActionError,
    Conflict,
    InvalidInput,
    NotFound,
)
from app.domain.models import Case, Principal, TransactionalAction
from app.infrastructure.store import PostgresStore, _case
from app.infrastructure.telemetry import instrumented
from app.order_resolution.durability import (
    Actor,
    AuthorizationDenied,
    Conflict as DecisionConflict,
    Decision,
    DecisionCommand,
    DecisionRecord,
    Proposal,
    RequestClaim,
    record_decision,
)
from app.order_resolution.demo_data import bind_case_order
from app.order_resolution.effects import (
    EffectIdentity,
    EffectLedgerRecord,
    EffectRequest,
    EffectStatus,
    Observation,
)
from app.order_resolution.events import (
    append_case_created,
    append_case_status,
    append_decision,
    append_decision_denied,
    append_effect,
)
from app.order_resolution.poc import decision_allowed, operator_allowed
from app.order_resolution.approval_policy import DELEGATED_APPROVAL_PREFIX, admitted
from app.order_resolution.studio_store import StudioStore


_CASE_FOR_UPDATE = """
    SELECT c.*, d.decision
    FROM wf_cases AS c
    LEFT JOIN wf_decisions AS d ON d.case_id = c.id
    WHERE c.id = %s
    FOR UPDATE OF c
"""
_DIGEST = re.compile(r"[0-9a-f]{64}")
DECISION_TTL = timedelta(minutes=15)
SYNTHETIC_TOOL_IDENTITY = "order-resolution-synthetic-tool-v1"
HOSTED_CHANNEL = "foundry-responses"


class IdempotencyDigestConflict(Conflict):
    """A verified existing idempotency key has a different request digest."""


@dataclass(frozen=True)
class HostedOperation:
    operation_id: str
    case_id: UUID
    operation_kind: str
    request_digest: str
    status: str
    remote_id: str | None


@dataclass(frozen=True)
class HostedOperationClaim:
    record: HostedOperation
    acquired: bool


@dataclass(frozen=True)
class HostedConversationBinding:
    conversation_id: str


@dataclass(frozen=True)
class HostedReviewContinuation:
    thread_id: UUID
    continuation_id: UUID
    attempt_id: UUID | None
    command: dict


def _proposal(row) -> Proposal:
    return Proposal(
        case_id=str(row["case_id"]),
        proposal_version=row["proposal_version"],
        tenant_id=row["tenant_id"],
        owner_id=row["owner_id"],
        reviewer_id=row["reviewer_id"],
        input_digest=row["input_digest"],
        policy_evidence_digest=row["policy_evidence_digest"],
        policy_version=row["policy_version"],
        action=row["action"],
        destination_id=row["destination_id"],
        approval_required=row["approval_required"],
        reason_codes=tuple(row["reason_codes"]),
        decision_handle_digest=row["decision_handle_digest"],
        decision_expires_at=row["decision_expires_at"],
        decision_channel=row["decision_channel"],
        approval_mode=row["approval_mode"],
        approval_policy_version=row["approval_policy_version"],
    )


def _decision(row) -> DecisionRecord:
    return DecisionRecord(
        case_id=str(row["case_id"]),
        proposal_version=row["proposal_version"],
        action=row["action"],
        destination_id=row["destination_id"],
        decision=Decision(row["decision"]),
        actor_id=row["actor_id"],
        tenant_id=row["tenant_id"],
        scope=row["decision_scope"],
        channel=row["decision_channel"],
        decided_at=row["decided_at"],
    )


def _effect(row) -> EffectLedgerRecord:
    identity = EffectIdentity(
        str(row["case_id"]),
        row["proposal_version"],
        row["action"],
        row["destination_id"],
    )
    request = EffectRequest(
        identity=identity,
        key=row["effect_key"],
        digest=row["request_digest"],
        body=bytes(row["request_body"]),
    )
    return EffectLedgerRecord(
        request=request,
        status=EffectStatus(row["status"]),
        result_digest=row["result_digest"],
    )


class OrderResolutionStore(StudioStore, PostgresStore):
    """PostgreSQL business state correlated with, but separate from, LangGraph checkpoints."""

    acceptance_faults = None
    poc_enabled = False
    approval_mode = "assigned_reviewer"

    def _read_filter(self, actor: Principal) -> tuple[str, list[object]]:
        return (
            "(c.approval_policy_version = 1 AND "
            "((c.approval_mode = 'assigned_reviewer' AND c.reviewer_id IS NOT NULL "
            "AND (c.owner_id = %s OR c.reviewer_id = %s)) OR "
            "(c.approval_mode = 'app_users' AND c.reviewer_id IS NULL AND %s)))",
            [actor.subject, actor.subject, admitted(actor)],
        )

    def get_history_projection(
        self, actor: Principal, case_ids: list[UUID]
    ) -> dict[UUID, tuple[Case, Proposal | None]]:
        if not case_ids:
            return {}
        if len(case_ids) > 100:
            raise ValueError("The history projection exceeds the page size.")
        access, parameters = self._read_filter(actor)
        with self.connect() as connection:
            cases = connection.execute(
                f"""
                SELECT c.*, d.decision
                FROM wf_cases AS c
                LEFT JOIN wf_decisions AS d ON d.case_id = c.id
                WHERE c.tenant_id = %s AND {access} AND c.id = ANY(%s)
                """,
                [actor.tenant_id, *parameters, case_ids],
            ).fetchall()
            authorized_ids = [row["id"] for row in cases]
            proposals = (
                connection.execute(
                    """
                    SELECT * FROM order_resolution_proposals
                    WHERE case_id = ANY(%s) AND is_current
                    """,
                    (authorized_ids,),
                ).fetchall()
                if authorized_ids
                else []
            )
        proposals_by_case = {row["case_id"]: _proposal(row) for row in proposals}
        return {row["id"]: (_case(row), proposals_by_case.get(row["id"])) for row in cases}

    @staticmethod
    def hosted_decision_kind(case) -> str:
        if case.approval_policy_version != 1:
            raise AccessDenied("The hosted approval policy is invalid.")
        if case.approval_mode == "assigned_reviewer" and case.reviewer_id:
            return "reviewer"
        if case.approval_mode == "app_users" and case.reviewer_id is None:
            return "approver"
        raise AccessDenied("The hosted approval policy is invalid.")

    def _verify_hosted_decision_authority(self, connection, case, decision) -> None:
        binding = connection.execute(
            """
            SELECT tenant_id, subject_id, scopes, roles, principal_kind, channel
            FROM order_resolution_hosted_bindings
            WHERE case_id = %s FOR UPDATE
            """,
            (case.id,),
        ).fetchone()
        if binding is None:
            raise Conflict("The hosted decision binding is missing.")
        principal = Principal(
            binding["tenant_id"],
            binding["subject_id"],
            frozenset(binding["scopes"]),
            frozenset(binding["roles"]),
        )
        shared = case.approval_mode == "app_users"
        strict_reviewer = (
            case.approval_mode == "assigned_reviewer"
            and principal.subject == case.reviewer_id
            and "workflow.approve" in principal.scopes
            and "Workflow.Approver" in principal.roles
        )
        protected_self = (
            case.approval_mode == "assigned_reviewer"
            and case.owner_id == case.reviewer_id == principal.subject
            and self.poc_enabled
            and decision_allowed(
                connection,
                case.id,
                principal.tenant_id,
                principal.subject,
                decision.decision.value,
                require_audit=False,
            )
        )
        valid = (
            admitted(principal) and binding["principal_kind"] == "approver"
            if shared
            else (strict_reviewer or protected_self) and binding["principal_kind"] == "reviewer"
        )
        if (
            not valid
            or principal.tenant_id != case.tenant_id
            or principal.subject != decision.actor_id
            or principal.tenant_id != decision.tenant_id
            or decision.scope != "workflow.approve"
            or decision.channel != HOSTED_CHANNEL
            or binding["channel"] != decision.channel
        ):
            raise Conflict("The hosted decision binding is not authorized.")

    def permits_poc_submission(self, actor: Principal) -> bool:
        if not self.poc_enabled:
            return False
        with self.connect() as connection:
            return operator_allowed(connection, actor)

    def permits_poc_decision(
        self, case_id: UUID, actor: Principal, decision: str, *, connection=None
    ) -> bool:
        if not self.poc_enabled:
            return False
        if connection is None:
            with self.connect() as conn:
                return self.permits_poc_decision(case_id, actor, decision, connection=conn)
        return operator_allowed(connection, actor) and decision_allowed(
            connection,
            case_id,
            actor.tenant_id,
            actor.subject,
            decision,
            require_audit=False,
        )

    def permits_poc_effect(self, connection, decision: DecisionRecord) -> bool:
        return self.poc_enabled and decision_allowed(
            connection,
            UUID(decision.case_id),
            decision.tenant_id,
            decision.actor_id,
            decision.decision.value,
            require_audit=True,
        )

    def recoverable(self) -> list[tuple[UUID, str]]:
        from app.order_resolution.rules import POLICY_FAILURE_CODES

        cases = super().recoverable()
        with self.connect() as connection:
            failures = connection.execute(
                """
                SELECT c.id, c.status FROM wf_cases AS c
                WHERE c.status = 'failed' AND NOT c.execution_complete
                    AND c.failure_code = ANY(%s) AND c.checkpoint_id IS NULL
                    AND c.payload ->> 'resolution_failure' = c.failure_code
                    AND c.payload -> 'proposal' = 'null'::jsonb
                    AND NOT EXISTS (SELECT 1 FROM wf_decisions AS d WHERE d.case_id = c.id)
                    AND NOT EXISTS (
                        SELECT 1 FROM order_resolution_hosted_bindings AS b WHERE b.case_id = c.id
                    )
                ORDER BY c.created_at, c.id
                """,
                (sorted(POLICY_FAILURE_CODES),),
            ).fetchall()
            cases += [(row["id"], row["status"]) for row in failures]
        return cases

    def has_matching_tool_binding(self, case_id: UUID) -> bool:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT 1 FROM wf_cases c
                JOIN order_demo_case_orders b
                    ON b.case_id = c.id AND b.tenant_id = c.tenant_id
                WHERE c.id = %s AND b.order_id = c.payload -> 'order' ->> 'id'
                """,
                (case_id,),
            ).fetchone()
        return row is not None

    def connect(self):
        if self.acceptance_faults is not None and self.acceptance_faults.postgres_transient():
            raise RuntimeError("Injected synthetic PostgreSQL transient failure.")
        return super().connect()

    @instrumented("database.create")
    def create(
        self,
        actor: Principal,
        reviewer_id: str | None,
        payload: dict,
        idempotency_key: str,
        input_digest: str,
        *,
        demo_order_id: str | None = None,
        require_demo_order: bool = True,
    ):
        if demo_order_id is not None:
            order = payload.get("order") if isinstance(payload, dict) else None
            if (
                not isinstance(demo_order_id, str)
                or not demo_order_id
                or len(demo_order_id) > 128
                or not isinstance(order, dict)
                or order.get("id") != demo_order_id
            ):
                raise Conflict("The case cannot be bound to the requested order.")
        case_id = uuid4()
        with self.connect() as connection:
            inserted = connection.execute(
                """
                INSERT INTO wf_cases
                    (id, tenant_id, owner_id, reviewer_id, payload,
                     idempotency_key, input_digest, status, approval_mode,
                     approval_policy_version)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'created', %s, 1)
                ON CONFLICT (tenant_id, owner_id, idempotency_key) DO NOTHING
                RETURNING id
                """,
                (
                    case_id,
                    actor.tenant_id,
                    actor.subject,
                    reviewer_id,
                    Jsonb(payload),
                    idempotency_key,
                    input_digest,
                    self.approval_mode,
                ),
            ).fetchone()
            if inserted:
                connection.execute(
                    "INSERT INTO wf_audit (case_id, event, actor_id) VALUES (%s, 'created', %s)",
                    (case_id, actor.subject),
                )
                append_case_created(connection, case_id)
            else:
                existing = connection.execute(
                    """
                    SELECT id, input_digest, payload FROM wf_cases
                    WHERE tenant_id = %s AND owner_id = %s AND idempotency_key = %s
                    """,
                    (actor.tenant_id, actor.subject, idempotency_key),
                ).fetchone()
                if existing is None:
                    raise Conflict("The idempotency key was already used for a different request.")
                if existing["input_digest"] != input_digest:
                    raise IdempotencyDigestConflict(
                        "The idempotency key was already used for a different request."
                    )
                case_id = existing["id"]
                if demo_order_id is not None:
                    stored_order = (
                        existing["payload"].get("order")
                        if isinstance(existing["payload"], dict)
                        else None
                    )
                    binding = connection.execute(
                        """
                        SELECT b.order_id FROM order_demo_case_orders b
                        JOIN wf_cases c ON c.id = b.case_id AND c.tenant_id = b.tenant_id
                        WHERE b.tenant_id = %s AND b.case_id = %s
                        """,
                        (actor.tenant_id, case_id),
                    ).fetchone()
                    if (
                        not isinstance(stored_order, dict)
                        or stored_order.get("id") != demo_order_id
                        or (
                            binding is not None and binding["order_id"] != demo_order_id
                        )
                        or (require_demo_order and binding is None)
                    ):
                        raise Conflict(
                            "The case cannot be bound to the requested order."
                        )
            if inserted and demo_order_id is not None:
                if (
                    not bind_case_order(
                        connection,
                        tenant_id=actor.tenant_id,
                        case_id=case_id,
                        order_id=demo_order_id,
                    )
                    and require_demo_order
                ):
                    raise Conflict("The case cannot be bound to the requested order.")
        case = self.get(case_id)
        claim = RequestClaim(
            actor.tenant_id,
            actor.subject,
            idempotency_key,
            input_digest,
            str(case.id),
        )
        recorded = self.claim_request(claim)
        if recorded != claim:
            raise Conflict("The request identity is bound to a different case.")
        return case

    def claim_request(self, claim: RequestClaim) -> RequestClaim:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO order_resolution_requests
                    (tenant_id, owner_id, request_key, request_digest, case_id)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT DO NOTHING
                """,
                (
                    claim.tenant_id,
                    claim.owner_id,
                    claim.request_key,
                    claim.request_digest,
                    UUID(claim.case_id),
                ),
            )
            row = connection.execute(
                """
                SELECT tenant_id, owner_id, request_key, request_digest, case_id
                FROM order_resolution_requests
                WHERE tenant_id = %s AND owner_id = %s AND request_key = %s
                """,
                (claim.tenant_id, claim.owner_id, claim.request_key),
            ).fetchone()
        if row is None:
            raise Conflict("The request claim could not be verified.")
        return RequestClaim(
            row["tenant_id"],
            row["owner_id"],
            row["request_key"],
            row["request_digest"],
            str(row["case_id"]),
        )

    def save_pending(self, case_id: UUID, checkpoint_id: str, request_id: str) -> None:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT status, checkpoint_id, request_id FROM wf_cases WHERE id = %s FOR UPDATE",
                (case_id,),
            ).fetchone()
            if row is None:
                raise NotFound("Record not found.")
            if row["status"] != "created":
                if row["checkpoint_id"] == checkpoint_id and row["request_id"] == request_id:
                    return
                raise Conflict("The workflow already has a pending request.")
            connection.execute(
                """
                UPDATE wf_cases SET status = 'pending', checkpoint_id = %s, request_id = %s,
                    failure_code = NULL, updated_at = now() WHERE id = %s
                """,
                (checkpoint_id, request_id, case_id),
            )
            audit = connection.execute(
                """
                INSERT INTO wf_audit (case_id, event)
                VALUES (%s, 'checkpoint_saved') RETURNING id
                """,
                (case_id,),
            ).fetchone()
            append_case_status(connection, case_id, f"audit:{audit['id']}")

    def mark_action_failed(self, case_id: UUID) -> None:
        with self.connect() as connection:
            before = connection.execute(
                "SELECT status, failure_code FROM wf_cases WHERE id = %s FOR UPDATE",
                (case_id,),
            ).fetchone()
            result = connection.execute(
                """
                UPDATE wf_cases SET status = 'failed', failure_code = 'action_failed',
                    updated_at = now()
                WHERE id = %s AND status IN ('approved', 'failed')
                """,
                (case_id,),
            )
            if result.rowcount:
                audit = connection.execute(
                    """
                    INSERT INTO wf_audit (case_id, event)
                    VALUES (%s, 'action_failed') RETURNING id
                    """,
                    (case_id,),
                ).fetchone()
                if before["status"] != "failed" or before["failure_code"] != "action_failed":
                    append_case_status(connection, case_id, f"audit:{audit['id']}")

    @instrumented("database.finish")
    def finish(self, case_id: UUID, terminal_checkpoint_id: str) -> None:
        with self.connect() as connection:
            before = connection.execute(
                """
                SELECT execution_complete, failure_code FROM wf_cases WHERE id = %s FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            result = connection.execute(
                """
                UPDATE wf_cases SET execution_complete = TRUE, terminal_checkpoint_id = %s,
                    failure_code = NULL, updated_at = now()
                WHERE id = %s AND status IN ('completed', 'rejected')
                """,
                (terminal_checkpoint_id, case_id),
            )
            if result.rowcount != 1:
                raise Conflict("The workflow finished without a matching business outcome.")
            audit = connection.execute(
                """
                INSERT INTO wf_audit (case_id, event)
                VALUES (%s, 'workflow_finished') RETURNING id
                """,
                (case_id,),
            ).fetchone()
            if not before["execution_complete"] or before["failure_code"] is not None:
                append_case_status(connection, case_id, f"audit:{audit['id']}")

    def mark_recovery_failed(self, case_id: UUID, code: str) -> None:
        with self.connect() as connection:
            before = connection.execute(
                "SELECT failure_code FROM wf_cases WHERE id = %s FOR UPDATE", (case_id,)
            ).fetchone()
            result = connection.execute(
                "UPDATE wf_cases SET failure_code = %s, updated_at = now() WHERE id = %s",
                (code, case_id),
            )
            if result.rowcount != 1:
                raise NotFound("Record not found.")
            audit = connection.execute(
                """
                INSERT INTO wf_audit (case_id, event)
                VALUES (%s, 'recovery_failed') RETURNING id
                """,
                (case_id,),
            ).fetchone()
            if before["failure_code"] != code:
                append_case_status(connection, case_id, f"audit:{audit['id']}")

    def persist_proposal(self, case_id: UUID) -> Proposal:
        case = self.get(case_id)
        value = case.payload.get("proposal")
        if not isinstance(value, dict):
            raise Conflict("An authoritative proposal is required.")
        with self.connect() as connection:
            return self._persist_proposal(connection, case, value)

    @staticmethod
    def _persist_proposal(connection, case, value: dict, *, insert: bool = True) -> Proposal:
        requested = Proposal(
            case_id=str(case.id),
            proposal_version=value["version"],
            tenant_id=case.tenant_id,
            owner_id=case.owner_id,
            reviewer_id=case.reviewer_id,
            input_digest=value["input_digest"],
            policy_evidence_digest=value["policy_evidence_digest"],
            policy_version=value["policy_id"],
            action=value["action"],
            destination_id=value["destination_id"],
            approval_required=value["approval_required"],
            reason_codes=tuple(value["reason_codes"]),
            decision_handle_digest=None,
            decision_expires_at=None,
            decision_channel=None,
            approval_mode=case.approval_mode,
            approval_policy_version=case.approval_policy_version,
        )
        if insert:
            connection.execute(
                """
                INSERT INTO order_resolution_proposals
                    (case_id, proposal_version, tenant_id, owner_id, reviewer_id,
                     input_digest, policy_evidence_digest, policy_version, action,
                     destination_id, approval_required, reason_codes, approval_mode,
                     approval_policy_version)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT DO NOTHING
                """,
                (
                    case.id,
                    requested.proposal_version,
                    requested.tenant_id,
                    requested.owner_id,
                    requested.reviewer_id,
                    requested.input_digest,
                    requested.policy_evidence_digest,
                    requested.policy_version,
                    requested.action,
                    requested.destination_id,
                    requested.approval_required,
                    Jsonb(list(requested.reason_codes)),
                    requested.approval_mode,
                    requested.approval_policy_version,
                ),
            )
        current = connection.execute(
            """
            SELECT * FROM order_resolution_proposals
            WHERE case_id = %s AND is_current
            FOR UPDATE
            """,
            (case.id,),
        ).fetchone()
        if current is None:
            raise Conflict("The current proposal could not be verified.")
        recorded = _proposal(current)
        if recorded.submission_identity != requested.submission_identity:
            raise Conflict("The current proposal conflicts with the submitted request.")
        return recorded

    def commit_resolution(
        self,
        case_id: UUID,
        candidate: dict,
        *,
        hosted: bool,
        conversation_id: str | None = None,
        channel: str | None = None,
    ):
        from app.order_resolution.rules import OrderResolutionRules

        if type(hosted) is not bool or not isinstance(candidate, dict):
            raise InvalidInput("The resolution candidate is invalid.")
        if hosted:
            if channel != HOSTED_CHANNEL or not conversation_id:
                raise AccessDenied("The hosted resolution binding is not authorized.")
            conversation_id = self._hosted_value(conversation_id, "Hosted conversation identity")
        elif conversation_id is not None or channel is not None:
            raise AccessDenied("A local resolution cannot use a hosted binding.")
        try:
            candidate_json = json.dumps(
                candidate,
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            )
        except (TypeError, ValueError):
            raise InvalidInput("The resolution candidate is invalid.") from None
        if len(candidate_json.encode()) > 16_384:
            raise InvalidInput("The resolution candidate is invalid.")

        with self.connect() as connection:
            row = connection.execute(_CASE_FOR_UPDATE, (case_id,)).fetchone()
            if row is None:
                raise NotFound("Record not found.")
            case = _case(row)
            binding = connection.execute(
                """
                SELECT tenant_id, subject_id, scopes, principal_kind, conversation_id, channel
                FROM order_resolution_hosted_bindings WHERE case_id = %s FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            if hosted:
                if (
                    binding is None
                    or binding["tenant_id"] != case.tenant_id
                    or binding["subject_id"] != case.owner_id
                    or "workflow.read" not in binding["scopes"]
                    or binding["principal_kind"] != "owner"
                    or binding["conversation_id"] != conversation_id
                    or binding["channel"] != channel
                ):
                    raise AccessDenied("The hosted resolution binding is not authorized.")
            elif binding is not None:
                raise AccessDenied("A hosted case requires its owner binding.")
            payload = case.payload
            if not isinstance(payload, dict):
                raise Conflict("The stored resolution input is invalid.")
            source = {
                "order": payload.get("order"),
                "policy_evidence": payload.get("policy_evidence"),
            }
            if "summary_intent" in payload:
                source["summary_intent"] = payload["summary_intent"]
            try:
                expected = OrderResolutionRules().validate(source)
            except InvalidInput:
                raise Conflict("The stored resolution input is invalid.") from None
            expected_json = json.dumps(
                expected,
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            )
            if candidate_json != expected_json:
                raise Conflict("The resolution candidate conflicts with the stored input.")
            stored_json = json.dumps(
                payload,
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            )
            if stored_json != expected_json and set(payload) != set(source):
                raise Conflict("The stored resolution conflicts with the candidate.")
            if expected["proposal"] is not None:
                if case.status != "created" or case.execution_complete or case.decision is not None:
                    if stored_json != expected_json:
                        raise Conflict("The record is not ready for resolution.")
                    self._persist_proposal(connection, case, expected["proposal"], insert=False)
                else:
                    if stored_json != expected_json:
                        connection.execute(
                            "UPDATE wf_cases SET payload = %s, updated_at = now() WHERE id = %s",
                            (Jsonb(expected), case_id),
                        )
                    self._persist_proposal(connection, case, expected["proposal"])
            else:
                code = expected["resolution_failure"]
                proposal_exists = connection.execute(
                    "SELECT 1 FROM order_resolution_proposals WHERE case_id = %s LIMIT 1",
                    (case_id,),
                ).fetchone()
                if proposal_exists is not None or case.decision is not None:
                    raise Conflict("The resolution failure conflicts with business state.")
                if case.status == "failed":
                    if stored_json != expected_json or case.failure_code != code:
                        raise Conflict("The resolution failure conflicts with the stored record.")
                elif (
                    case.status != "created" or case.execution_complete or case.decision is not None
                ):
                    raise Conflict("The record is not ready for resolution.")
                else:
                    connection.execute(
                        """
                        UPDATE wf_cases SET payload = %s, status = 'failed',
                            failure_code = %s, updated_at = now()
                        WHERE id = %s
                        """,
                        (Jsonb(expected), code, case_id),
                    )
                    audit = connection.execute(
                        """
                        INSERT INTO wf_audit (case_id, event)
                        VALUES (%s, 'resolution_failed') RETURNING id
                        """,
                        (case_id,),
                    ).fetchone()
                    append_case_status(connection, case_id, f"audit:{audit['id']}")
        return self.get(case_id)

    def finish_resolution_failure(self, case_id: UUID, terminal_checkpoint_id: str) -> None:
        from app.order_resolution.rules import POLICY_FAILURE_CODES

        if not isinstance(terminal_checkpoint_id, str) or not terminal_checkpoint_id:
            raise InvalidInput("The terminal workflow checkpoint is required.")
        with self.connect() as connection:
            row = connection.execute(_CASE_FOR_UPDATE, (case_id,)).fetchone()
            if row is None:
                raise NotFound("Record not found.")
            case = _case(row)
            binding = connection.execute(
                "SELECT 1 FROM order_resolution_hosted_bindings WHERE case_id = %s",
                (case_id,),
            ).fetchone()
            if (
                binding is not None
                or case.status != "failed"
                or case.decision is not None
                or case.failure_code not in POLICY_FAILURE_CODES
                or case.payload.get("proposal", "missing") is not None
                or case.payload.get("resolution_failure") != case.failure_code
            ):
                raise Conflict("The workflow failure conflicts with business state.")
            if case.execution_complete:
                if case.terminal_checkpoint_id != terminal_checkpoint_id:
                    raise Conflict("The workflow failure has a different terminal checkpoint.")
                return
            if case.terminal_checkpoint_id is not None:
                raise Conflict("The workflow failure checkpoint is inconsistent.")
            connection.execute(
                """
                UPDATE wf_cases SET execution_complete = TRUE, terminal_checkpoint_id = %s,
                    updated_at = now() WHERE id = %s
                """,
                (terminal_checkpoint_id, case_id),
            )
            append_case_status(connection, case_id, "resolution:failure-completed")

    def finish_hosted_policy_failure(
        self, case_id: UUID, conversation_id: str, response_id: str
    ) -> None:
        from app.order_resolution.rules import POLICY_FAILURE_CODES

        with self.connect() as connection:
            row = connection.execute(_CASE_FOR_UPDATE, (case_id,)).fetchone()
            if row is None:
                raise NotFound("Record not found.")
            case = _case(row)
            binding = connection.execute(
                """
                SELECT tenant_id, subject_id, scopes, principal_kind, conversation_id, channel,
                    hosted_status
                FROM order_resolution_hosted_bindings WHERE case_id = %s FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            operation = connection.execute(
                """
                SELECT status, remote_id FROM order_resolution_hosted_operations
                WHERE case_id = %s AND operation_id = %s AND operation_kind = 'start'
                """,
                (case_id, f"case:{case_id}:start"),
            ).fetchone()
            conflicting = connection.execute(
                """
                SELECT
                    EXISTS (SELECT 1 FROM order_resolution_proposals WHERE case_id = %s)
                    OR EXISTS (SELECT 1 FROM order_resolution_effects WHERE case_id = %s)
                    AS present
                """,
                (case_id, case_id),
            ).fetchone()
            if (
                binding is None
                or binding["tenant_id"] != case.tenant_id
                or binding["subject_id"] != case.owner_id
                or "workflow.read" not in binding["scopes"]
                or binding["principal_kind"] != "owner"
                or binding["conversation_id"] != conversation_id
                or binding["channel"] != HOSTED_CHANNEL
                or operation is None
                or operation["status"] != "acknowledged"
                or operation["remote_id"] != response_id
                or case.status != "failed"
                or case.failure_code not in POLICY_FAILURE_CODES
                or case.payload.get("proposal", "missing") is not None
                or case.payload.get("resolution_failure") != case.failure_code
                or case.decision is not None
                or case.checkpoint_id is not None
                or case.terminal_checkpoint_id is not None
                or conflicting["present"]
            ):
                raise Conflict("The hosted failure completion conflicts with business state.")
            if case.execution_complete:
                if binding["hosted_status"] != "completed":
                    raise Conflict("The hosted completion state is inconsistent.")
                return
            if binding["hosted_status"] != "bound":
                raise Conflict("The hosted workflow is not ready to complete.")
            connection.execute(
                "UPDATE wf_cases SET execution_complete = TRUE, updated_at = now() WHERE id = %s",
                (case_id,),
            )
            connection.execute(
                """
                UPDATE order_resolution_hosted_bindings
                SET hosted_status = 'completed', updated_at = now()
                WHERE case_id = %s
                """,
                (case_id,),
            )
            append_case_status(connection, case_id, "resolution:hosted-failure-completed")

    def bind_decision_handle(
        self,
        case_id: UUID,
        handle: str,
        *,
        channel: str = "api",
        now: datetime | None = None,
    ) -> Proposal:
        with self.connect() as connection:
            return self._bind_decision_handle(
                connection,
                case_id,
                handle,
                channel=channel,
                now=now,
            )

    def _bind_decision_handle(
        self,
        connection: psycopg.Connection,
        case_id: UUID,
        handle: str,
        *,
        channel: str,
        now: datetime | None = None,
    ) -> Proposal:
        if not handle:
            raise Conflict("The native pending request identity is required.")
        current_time = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        digest = hashlib.sha256(handle.encode("utf-8")).hexdigest()
        expires = current_time + DECISION_TTL
        row = connection.execute(
            """
            SELECT * FROM order_resolution_proposals
            WHERE case_id = %s AND is_current
            FOR UPDATE
            """,
            (case_id,),
        ).fetchone()
        if row is None:
            raise Conflict("The current proposal is missing.")
        proposal = _proposal(row)
        if not proposal.approval_required:
            raise Conflict("The proposal does not accept a decision binding.")
        if proposal.decision_handle_digest is None:
            updated = connection.execute(
                """
                UPDATE order_resolution_proposals
                SET decision_handle_digest = %s, decision_expires_at = %s,
                    decision_channel = %s
                WHERE case_id = %s AND proposal_version = %s
                RETURNING *
                """,
                (digest, expires, channel, case_id, proposal.proposal_version),
            ).fetchone()
            if updated is None:
                raise Conflict("The decision binding could not be verified.")
            return _proposal(updated)
        if proposal.decision_handle_digest != digest or proposal.decision_channel != channel:
            raise Conflict("The proposal is bound to a different native pending request.")
        return proposal

    def get_current_proposal(self, case_id: str) -> Proposal:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM order_resolution_proposals WHERE case_id = %s AND is_current",
                (UUID(case_id),),
            ).fetchone()
        if row is None:
            raise Conflict("The current proposal is missing.")
        return _proposal(row)

    def get_decision(self, case_id: UUID) -> DecisionRecord | None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM order_resolution_decisions
                WHERE case_id = %s
                ORDER BY proposal_version DESC
                LIMIT 1
                """,
                (case_id,),
            ).fetchone()
        return _decision(row) if row is not None else None

    def claim_decision(self, decision: DecisionRecord, *, hosted: bool = False) -> DecisionRecord:
        return self._claim_decision(decision, hosted=hosted)

    def _claim_decision(
        self,
        decision: DecisionRecord,
        *,
        hosted: bool,
        review_transaction: psycopg.Connection | None = None,
    ) -> DecisionRecord:
        case_id = UUID(decision.case_id)
        with (
            self.connect() if review_transaction is None else nullcontext(review_transaction)
        ) as connection:
            case = connection.execute(_CASE_FOR_UPDATE, (case_id,)).fetchone()
            proposal = connection.execute(
                """
                SELECT * FROM order_resolution_proposals
                WHERE case_id = %s AND proposal_version = %s AND is_current
                FOR UPDATE
                """,
                (case_id, decision.proposal_version),
            ).fetchone()
            if proposal is None or _proposal(proposal).action_identity != decision.action_identity:
                raise Conflict("The decision does not match the current proposal.")
            proposal_record = _proposal(proposal)
            case_record = _case(case) if case is not None else None
            if (
                case_record is None
                or proposal_record.tenant_id != case_record.tenant_id
                or proposal_record.owner_id != case_record.owner_id
                or proposal_record.reviewer_id != case_record.reviewer_id
                or proposal_record.approval_mode != case_record.approval_mode
                or proposal_record.approval_policy_version != case_record.approval_policy_version
            ):
                raise Conflict("The proposal approval policy conflicts with the case.")
            if (case_record.request_id or "").startswith(DELEGATED_APPROVAL_PREFIX) and (
                review_transaction is None or not hosted
            ):
                raise AccessDenied("The case requires a fresh delegated approval.")
            bound_shared_authority = False
            if hosted:
                binding = connection.execute(
                    """
                    SELECT tenant_id, subject_id, scopes, roles, principal_kind,
                        conversation_id, channel
                    FROM order_resolution_hosted_bindings
                    WHERE case_id = %s FOR UPDATE
                    """,
                    (case_id,),
                ).fetchone()
                expected_kind = (
                    "approver" if proposal_record.approval_mode == "app_users" else "reviewer"
                )
                principal = (
                    Principal(
                        binding["tenant_id"],
                        binding["subject_id"],
                        frozenset(binding["scopes"]),
                        frozenset(binding["roles"]),
                    )
                    if binding is not None
                    else None
                )
                shared = proposal_record.approval_mode == "app_users"
                strict = proposal_record.approval_mode == "assigned_reviewer"
                bound_shared_authority = bool(
                    shared
                    and principal is not None
                    and admitted(principal)
                    and binding["principal_kind"] == expected_kind
                )
                reviewer_authority = bool(
                    strict
                    and principal is not None
                    and principal.subject == proposal_record.reviewer_id
                    and "workflow.approve" in principal.scopes
                    and "Workflow.Approver" in principal.roles
                    and binding["principal_kind"] == expected_kind
                )
                if (
                    binding is None
                    or not (bound_shared_authority or reviewer_authority)
                    or principal.tenant_id != proposal_record.tenant_id
                    or principal.subject != decision.actor_id
                    or principal.tenant_id != decision.tenant_id
                    or binding["channel"] != decision.channel
                    or decision.channel != HOSTED_CHANNEL
                    or decision.scope != "workflow.approve"
                ):
                    raise AccessDenied("Decision is not authorized.")
            if decision.actor_id == proposal_record.owner_id and not (
                bound_shared_authority
                or (
                    hosted
                    and self.poc_enabled
                    and decision_allowed(
                        connection,
                        case_id,
                        decision.tenant_id,
                        decision.actor_id,
                        decision.decision.value,
                        require_audit=False,
                    )
                )
            ):
                raise AccessDenied("Decision is not authorized.")
            connection.execute(
                """
                INSERT INTO order_resolution_decisions
                    (case_id, proposal_version, action, destination_id, decision,
                     actor_id, tenant_id, decision_scope, decision_channel, decided_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (case_id, proposal_version) DO NOTHING
                """,
                (
                    case_id,
                    decision.proposal_version,
                    decision.action,
                    decision.destination_id,
                    decision.decision.value,
                    decision.actor_id,
                    decision.tenant_id,
                    decision.scope,
                    decision.channel,
                    decision.decided_at,
                ),
            )
            row = connection.execute(
                """
                SELECT * FROM order_resolution_decisions
                WHERE case_id = %s AND proposal_version = %s
                """,
                (case_id, decision.proposal_version),
            ).fetchone()
            if row is None:
                raise Conflict("The decision claim could not be verified.")
            recorded = _decision(row)
            if recorded == decision:
                hosted = connection.execute(
                    """
                    SELECT hosted_status, pending_request_id, channel
                    FROM order_resolution_hosted_bindings
                    WHERE case_id = %s FOR UPDATE
                    """,
                    (case_id,),
                ).fetchone()
                existing = connection.execute(
                    "SELECT decision, actor_id FROM wf_decisions WHERE case_id = %s",
                    (case_id,),
                ).fetchone()
                if existing is None:
                    local_pending = (
                        case is not None
                        and case["status"] == "pending"
                        and bool(case["checkpoint_id"])
                        and bool(case["request_id"])
                    )
                    hosted_pending = (
                        case is not None
                        and case["status"] == "pending"
                        and not case["checkpoint_id"]
                        and hosted is not None
                        and hosted["hosted_status"] == "pending"
                        and case["request_id"] == hosted["pending_request_id"]
                        and hosted["channel"] == decision.channel
                    )
                    if not local_pending and not hosted_pending:
                        raise Conflict("The workflow is not waiting for a decision.")
                    connection.execute(
                        "INSERT INTO wf_decisions (case_id, decision, actor_id) VALUES (%s, %s, %s)",
                        (case_id, decision.decision.value, decision.actor_id),
                    )
                    connection.execute(
                        "UPDATE wf_cases SET status = %s, updated_at = now() WHERE id = %s",
                        (decision.decision.value, case_id),
                    )
                    audit = connection.execute(
                        """
                        INSERT INTO wf_audit (case_id, event, actor_id)
                        VALUES (%s, 'decision_recorded', %s) RETURNING id
                        """,
                        (case_id, decision.actor_id),
                    ).fetchone()
                    if hosted_pending:
                        connection.execute(
                            """
                            UPDATE order_resolution_hosted_bindings
                            SET hosted_status = 'decision-recorded', updated_at = now()
                            WHERE case_id = %s
                            """,
                            (case_id,),
                        )
                    append_decision(
                        connection,
                        case_id,
                        decision.proposal_version,
                        decision.decision.value,
                    )
                    append_case_status(connection, case_id, f"audit:{audit['id']}")
                elif (
                    existing["decision"] != decision.decision.value
                    or existing["actor_id"] != decision.actor_id
                ):
                    raise Conflict("The workflow decision conflicts with the proposal decision.")
            return recorded

    def audit_authorization_denial(self, case_id: UUID, actor_id: str) -> None:
        with self.connect() as connection:
            audit = connection.execute(
                """
                INSERT INTO order_resolution_audit
                    (case_id, event, actor_id, reason_code)
                VALUES (%s, 'decision_denied', %s, 'authorization_denied')
                RETURNING id
                """,
                (case_id, actor_id),
            ).fetchone()
            append_decision_denied(connection, case_id, audit["id"])

    def claim_hosted_operation(
        self,
        case_id: UUID,
        operation_id: str,
        operation_kind: str,
        request_digest: str,
        *,
        request_id: str | None = None,
    ) -> HostedOperationClaim:
        if (
            not operation_id
            or len(operation_id) > 256
            or operation_kind not in ("conversation", "start", "resume")
            or not _DIGEST.fullmatch(request_digest)
        ):
            raise ValueError("The hosted operation claim is invalid.")
        if request_id is not None:
            if operation_kind != "start":
                raise ValueError("Only a hosted start claim can record a request ID.")
            request_id = str(UUID(request_id))
        with self.connect() as connection:
            inserted = connection.execute(
                """
                INSERT INTO order_resolution_hosted_operations
                    (operation_id, case_id, operation_kind, request_digest, status, first_request_id)
                VALUES (%s, %s, %s, %s, 'pending', %s)
                ON CONFLICT (operation_id) DO NOTHING
                RETURNING operation_id
                """,
                (operation_id, case_id, operation_kind, request_digest, request_id),
            ).fetchone()
            row = connection.execute(
                """
                SELECT operation_id, case_id, operation_kind, request_digest,
                    status, remote_id
                FROM order_resolution_hosted_operations
                WHERE operation_id = %s
                """,
                (operation_id,),
            ).fetchone()
        if row is None:
            raise Conflict("The hosted operation claim could not be verified.")
        operation = HostedOperation(**row)
        if (
            operation.case_id != case_id
            or operation.operation_kind != operation_kind
            or operation.request_digest != request_digest
        ):
            raise Conflict("The hosted operation ID is bound to different content.")
        return HostedOperationClaim(operation, acquired=inserted is not None)

    def get_hosted_operation(self, operation_id: str) -> HostedOperation | None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT operation_id, case_id, operation_kind, request_digest,
                    status, remote_id
                FROM order_resolution_hosted_operations
                WHERE operation_id = %s
                """,
                (operation_id,),
            ).fetchone()
        return HostedOperation(**row) if row is not None else None

    def update_hosted_operation(
        self,
        operation_id: str,
        request_digest: str,
        status: str,
        remote_id: str | None,
    ) -> HostedOperation:
        if status not in ("pending", "acknowledged", "failed", "rejected", "unknown"):
            raise ValueError("The hosted operation status is invalid.")
        if (status in ("acknowledged", "failed")) != bool(remote_id):
            raise ValueError("Acknowledged and failed hosted operations require a remote ID.")
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT operation_id, case_id, operation_kind, request_digest,
                    status, remote_id
                FROM order_resolution_hosted_operations
                WHERE operation_id = %s
                FOR UPDATE
                """,
                (operation_id,),
            ).fetchone()
            if row is None or row["request_digest"] != request_digest:
                raise Conflict("The hosted operation claim is missing or conflicts.")
            current = HostedOperation(**row)
            if current.status == "failed" and status == "unknown":
                return current
            if current.status in ("acknowledged", "failed"):
                if current.status == status and current.remote_id == remote_id:
                    return current
                raise Conflict("A recorded hosted response cannot change outcome.")
            connection.execute(
                """
                UPDATE order_resolution_hosted_operations
                SET status = %s, remote_id = %s, updated_at = now()
                WHERE operation_id = %s
                """,
                (status, remote_id, operation_id),
            )
            if status == "failed" and current.operation_kind in ("start", "resume"):
                changed = connection.execute(
                    """
                    UPDATE wf_cases SET failure_code = 'hosted_response_failed', updated_at = now()
                    WHERE id = %s AND NOT execution_complete AND failure_code IS NULL
                    RETURNING id
                    """,
                    (current.case_id,),
                ).fetchone()
                audit = connection.execute(
                    """
                    INSERT INTO wf_audit (case_id, event)
                    SELECT id, 'hosted_response_failed' FROM wf_cases
                    WHERE id = %s AND NOT execution_complete RETURNING id
                    """,
                    (current.case_id,),
                ).fetchone()
                if changed is not None and audit is not None:
                    append_case_status(connection, current.case_id, f"audit:{audit['id']}")
        operation = self.get_hosted_operation(operation_id)
        if operation is None:
            raise Conflict("The hosted operation update could not be verified.")
        return operation

    @staticmethod
    def _hosted_value(value: str, label: str) -> str:
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > 512
            or any(ord(character) < 0x20 for character in value)
        ):
            raise ValueError(f"{label} is invalid.")
        return value

    def bind_hosted_principal(
        self,
        case_id: UUID,
        principal: Principal,
        *,
        conversation_id: str,
        principal_kind: str,
    ) -> None:
        conversation_id = self._hosted_value(conversation_id, "Hosted conversation identity")
        if principal_kind != "owner":
            raise ValueError("The hosted principal kind is invalid.")
        scopes = sorted(principal.scopes)
        roles = sorted(principal.roles)
        with self.connect() as connection:
            case_row = connection.execute(_CASE_FOR_UPDATE, (case_id,)).fetchone()
            if case_row is None:
                raise NotFound("The case was not found.")
            case = _case(case_row)
            if not (
                principal.tenant_id == case.tenant_id
                and principal.subject == case.owner_id
                and "workflow.read" in principal.scopes
            ):
                raise AccessDenied("The hosted owner is not authorized for the case.")
            row = connection.execute(
                """
                SELECT * FROM order_resolution_hosted_bindings
                WHERE case_id = %s FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            if row is None:
                connection.execute(
                    """
                    INSERT INTO order_resolution_hosted_bindings
                        (case_id, caller_id, session_id, conversation_id,
                         tenant_id, subject_id, scopes, roles, principal_kind, channel)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        case_id,
                        None,
                        None,
                        conversation_id,
                        principal.tenant_id,
                        principal.subject,
                        Jsonb(scopes),
                        Jsonb(roles),
                        principal_kind,
                        HOSTED_CHANNEL,
                    ),
                )
                from app.order_resolution.hosted_tools import issue_grant

                issue_grant(connection, case_id, principal, conversation_id)
                return
            current = (
                row["tenant_id"],
                row["subject_id"],
                sorted(row["scopes"]),
                sorted(row["roles"]),
                row["principal_kind"],
            )
            requested = (
                principal.tenant_id,
                principal.subject,
                scopes,
                roles,
                principal_kind,
            )
            if (
                row["conversation_id"],
                row["channel"],
            ) == (conversation_id, HOSTED_CHANNEL) and current == requested:
                from app.order_resolution.hosted_tools import issue_grant

                issue_grant(connection, case_id, principal, conversation_id)
                return
            raise Conflict("The hosted owner binding cannot change identity.")

    def record_hosted_platform_binding(
        self,
        case_id: UUID,
        *,
        conversation_id: str,
        caller_id: str,
        session_id: str,
    ) -> None:
        conversation_id = self._hosted_value(conversation_id, "Hosted conversation identity")
        caller_id = self._hosted_value(caller_id, "Hosted caller identity")
        session_id = self._hosted_value(session_id, "Hosted session identity")
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT conversation_id, caller_id, session_id
                FROM order_resolution_hosted_bindings
                WHERE case_id = %s FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            if row is None or row["conversation_id"] != conversation_id:
                raise AccessDenied("The hosted platform binding is not authorized.")
            connection.execute(
                """
                UPDATE order_resolution_hosted_bindings
                SET caller_id = %s, session_id = %s, updated_at = now()
                WHERE case_id = %s
                """,
                (caller_id, session_id, case_id),
            )

    def acceptance_binding(self, case_id: UUID) -> dict[str, str]:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT conversation_id, session_id
                FROM order_resolution_hosted_bindings
                WHERE case_id = %s
                """,
                (case_id,),
            ).fetchone()
        if row is None or not row["session_id"]:
            raise NotFound("The hosted platform binding is not available.")
        return {
            "conversation_id": row["conversation_id"],
            "session_id": row["session_id"],
        }

    def acceptance_start_claim_request_id(self, case_id: UUID) -> str | None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT first_request_id
                FROM order_resolution_hosted_operations
                WHERE case_id = %s AND operation_id = %s
                    AND operation_kind = 'start' AND status = 'acknowledged'
                """,
                (case_id, f"case:{case_id}:start"),
            ).fetchone()
        return str(row["first_request_id"]) if row and row["first_request_id"] else None

    def acceptance_snapshot(self, case_id: UUID) -> dict[str, object]:
        case = self.get(case_id)
        try:
            proposal = self.get_current_proposal(str(case_id))
            if (
                proposal.tenant_id != case.tenant_id
                or proposal.owner_id != case.owner_id
                or proposal.reviewer_id != case.reviewer_id
                or proposal.approval_mode != case.approval_mode
                or proposal.approval_policy_version != case.approval_policy_version
            ):
                raise Conflict("The proposal approval policy conflicts with the case.")
        except (Conflict, NotFound):
            proposal = None
        proposal_payload = case.payload.get("proposal")
        if not isinstance(proposal_payload, dict):
            proposal_payload = {}
        with self.connect() as connection:
            counts = connection.execute(
                """
                SELECT
                    (SELECT count(*) FROM order_resolution_decisions
                     WHERE case_id = %s AND decision = 'approved') AS approved,
                    (SELECT count(*) FROM order_resolution_decisions
                     WHERE case_id = %s AND decision = 'rejected') AS rejected,
                    (SELECT count(*) FROM wf_audit
                     WHERE case_id = %s
                       AND event IN ('checkpoint_saved', 'hosted_request_saved'))
                        AS approval_requests,
                    (SELECT count(*) FROM order_resolution_effects
                     WHERE case_id = %s) AS claims,
                    (SELECT count(*)
                     FROM order_resolution_synthetic_effects s
                     JOIN order_resolution_effects e ON e.effect_key = s.effect_key
                     WHERE e.case_id = %s) AS effects,
                    (SELECT count(*) FROM wf_audit
                     WHERE case_id = %s
                       AND event IN (
                           'workflow_finished',
                           'hosted_workflow_finished',
                           'resolution_failed'
                       )) AS terminal,
                    (SELECT count(*) FROM order_resolution_audit
                     WHERE case_id = %s AND event = 'decision_denied') AS denials
                """,
                (case_id, case_id, case_id, case_id, case_id, case_id, case_id),
            ).fetchone()
            actions = connection.execute(
                """
                SELECT action, amount::text, currency
                FROM order_resolution_actions
                WHERE case_id = %s
                ORDER BY created_at
                """,
                (case_id,),
            ).fetchall()
        return {
            "status": case.status,
            "execution_complete": case.execution_complete,
            "failure_code": case.failure_code,
            "decision": case.decision,
            "proposal": (
                {
                    "version": proposal.proposal_version,
                    "action": proposal.action,
                    "destination_id": proposal.destination_id,
                    "approval_required": proposal.approval_required,
                    "amount": proposal_payload.get("amount"),
                    "currency": proposal_payload.get("currency"),
                }
                if proposal is not None
                else None
            ),
            "counts": {name: int(counts[name]) for name in counts.keys()},
            "verified_actions": [
                {
                    "type": row["action"],
                    **(
                        {"amount": row["amount"], "currency": row["currency"]}
                        if row["amount"] is not None
                        else {"quantity": 1}
                    ),
                }
                for row in actions
            ],
        }

    def bind_hosted_resume_authority(
        self,
        case_id: UUID,
        principal: Principal,
        *,
        conversation_id: str,
        channel: str,
        decision_command: DecisionCommand,
    ) -> None:
        conversation_id = self._hosted_value(conversation_id, "Hosted conversation identity")
        if channel != HOSTED_CHANNEL or decision_command.channel != HOSTED_CHANNEL:
            raise AccessDenied("The hosted decision channel is not authorized.")
        scopes = sorted(principal.scopes)
        roles = sorted(principal.roles)
        with self.connect() as connection:
            case_row = connection.execute(_CASE_FOR_UPDATE, (case_id,)).fetchone()
            if case_row is None:
                raise NotFound("The case was not found.")
            case = _case(case_row)
            principal_kind = self.hosted_decision_kind(case)
            shared_mode = case.approval_mode == "app_users"
            failed_response = connection.execute(
                """
                SELECT 1 FROM order_resolution_hosted_operations
                WHERE case_id = %s AND operation_kind IN ('start', 'resume')
                    AND status = 'failed'
                LIMIT 1
                """,
                (case_id,),
            ).fetchone()
            if not (
                principal.tenant_id == case.tenant_id
                and (
                    admitted(principal)
                    if shared_mode
                    else principal.subject == case.reviewer_id
                    and "workflow.approve" in principal.scopes
                    and "Workflow.Approver" in principal.roles
                )
                and (
                    shared_mode
                    or principal.subject != case.owner_id
                    or self.permits_poc_decision(
                        case_id,
                        principal,
                        decision_command.decision.value,
                        connection=connection,
                    )
                )
                and case.checkpoint_id is None
                and case.request_id == decision_command.handle
                and case.failure_code != "hosted_response_failed"
                and (case.execution_complete or failed_response is None)
            ):
                raise AccessDenied("The hosted reviewer is not authorized for the case.")
            row = connection.execute(
                """
                SELECT * FROM order_resolution_hosted_bindings
                WHERE case_id = %s FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            if row is None:
                raise NotFound("The hosted owner binding was not found.")
            if (
                row["conversation_id"],
                row["channel"],
            ) != (conversation_id, channel):
                raise AccessDenied("The case is bound to a different hosted conversation.")
            proposal_row = connection.execute(
                """
                SELECT * FROM order_resolution_proposals
                WHERE case_id = %s AND is_current
                FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            if proposal_row is None:
                raise Conflict("The current proposal was not found.")
            proposal = _proposal(proposal_row)
            handle_digest = hashlib.sha256(decision_command.handle.encode("utf-8")).hexdigest()
            command_matches = not (
                decision_command.case_id != str(case_id)
                or decision_command.proposal_version != proposal.proposal_version
                or decision_command.action != proposal.action
                or decision_command.destination_id != proposal.destination_id
                or decision_command.scope != "workflow.approve"
                or decision_command.channel != proposal.decision_channel
                or proposal.decision_handle_digest != handle_digest
            )
            requested = (
                principal.tenant_id,
                principal.subject,
                scopes,
                roles,
                principal_kind,
            )
            current = (
                row["tenant_id"],
                row["subject_id"],
                sorted(row["scopes"]),
                sorted(row["roles"]),
                row["principal_kind"],
            )
            if case.status in ("approved", "rejected", "completed"):
                intent = connection.execute(
                    """
                    SELECT proposal_version, action, destination_id, handle_digest,
                        decision, actor_id, tenant_id, decision_scope, decision_channel
                    FROM order_resolution_hosted_decision_intents
                    WHERE case_id = %s
                    """,
                    (case_id,),
                ).fetchone()
                decision_row = connection.execute(
                    """
                    SELECT * FROM order_resolution_decisions
                    WHERE case_id = %s AND proposal_version = %s
                    """,
                    (case_id, decision_command.proposal_version),
                ).fetchone()
                decision = _decision(decision_row) if decision_row is not None else None
                if (
                    not command_matches
                    or current != requested
                    or intent is None
                    or decision is None
                    or intent["proposal_version"] != decision_command.proposal_version
                    or intent["action"] != decision_command.action
                    or intent["destination_id"] != decision_command.destination_id
                    or intent["handle_digest"] != handle_digest
                    or intent["decision"] != decision_command.decision.value
                    or intent["actor_id"] != principal.subject
                    or intent["tenant_id"] != principal.tenant_id
                    or intent["decision_scope"] != decision_command.scope
                    or intent["decision_channel"] != decision_command.channel
                    or decision.proposal_version != decision_command.proposal_version
                    or decision.action != decision_command.action
                    or decision.destination_id != decision_command.destination_id
                    or decision.decision != decision_command.decision
                    or decision.actor_id != principal.subject
                    or decision.tenant_id != principal.tenant_id
                    or decision.scope != decision_command.scope
                    or decision.channel != decision_command.channel
                ):
                    raise Conflict(
                        "The hosted decision replay conflicts with the authoritative decision."
                    )
                return
            if (
                case.status != "pending"
                or not command_matches
                or proposal.decision_expires_at is None
                or datetime.now(timezone.utc) >= proposal.decision_expires_at
            ):
                raise AccessDenied(
                    "The hosted decision does not match the current proposal."
                )
            if (
                shared_mode
                and decision_command.decision.value == "approved"
                and "Order.Supervisor" not in principal.roles
            ):
                raise AccessDenied("Approval requires the Order.Supervisor role.")
            intent = (
                case_id,
                decision_command.proposal_version,
                decision_command.action,
                decision_command.destination_id,
                handle_digest,
                decision_command.decision.value,
                principal.subject,
                principal.tenant_id,
                decision_command.scope,
                decision_command.channel,
            )
            connection.execute(
                """
                INSERT INTO order_resolution_hosted_decision_intents
                    (case_id, proposal_version, action, destination_id, handle_digest,
                     decision, actor_id, tenant_id, decision_scope, decision_channel)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (case_id) DO NOTHING
                """,
                intent,
            )
            stored_intent = connection.execute(
                """
                SELECT case_id, proposal_version, action, destination_id, handle_digest,
                    decision, actor_id, tenant_id, decision_scope, decision_channel
                FROM order_resolution_hosted_decision_intents
                WHERE case_id = %s
                """,
                (case_id,),
            ).fetchone()
            if stored_intent is None or tuple(stored_intent.values()) != intent:
                raise Conflict("The hosted decision intent conflicts with an existing intent.")
            if current == requested:
                return
            if row["principal_kind"] != "owner" and not (
                shared_mode and row["principal_kind"] == "approver"
            ):
                raise Conflict("The hosted approver binding cannot change identity.")
            connection.execute(
                """
                UPDATE order_resolution_hosted_bindings
                SET tenant_id = %s, subject_id = %s,
                    scopes = %s, roles = %s, principal_kind = %s,
                    updated_at = now()
                WHERE case_id = %s
                """,
                (
                    principal.tenant_id,
                    principal.subject,
                    Jsonb(scopes),
                    Jsonb(roles),
                    principal_kind,
                    case_id,
                ),
            )

    def load_hosted_binding(self, case_id: UUID) -> HostedConversationBinding:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT conversation_id
                FROM order_resolution_hosted_bindings
                WHERE case_id = %s
                """,
                (case_id,),
            ).fetchone()
        if row is None:
            raise NotFound("The hosted conversation binding was not found.")
        return HostedConversationBinding(conversation_id=row["conversation_id"])

    def authorize_hosted_binding(
        self,
        case_id: UUID,
        *,
        conversation_id: str,
        channel: str,
        binding_kind: str,
    ) -> Principal:
        conversation_id = self._hosted_value(conversation_id, "Hosted conversation identity")
        with self.connect() as connection:
            principal_kind = binding_kind
            if binding_kind == "decision":
                case_row = connection.execute(_CASE_FOR_UPDATE, (case_id,)).fetchone()
                if case_row is None:
                    raise NotFound("The case was not found.")
                case = _case(case_row)
                if (case.request_id or "").startswith(DELEGATED_APPROVAL_PREFIX):
                    raise AccessDenied("The case requires a fresh delegated approval.")
                principal_kind = self.hosted_decision_kind(case)
            row = connection.execute(
                """
                SELECT conversation_id, channel, principal_kind,
                    tenant_id, subject_id, scopes, roles
                FROM order_resolution_hosted_bindings
                WHERE case_id = %s
                FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            if row is None:
                raise NotFound("The hosted request binding was not found.")
            if (
                row["conversation_id"],
                row["channel"],
                row["principal_kind"],
            ) != (conversation_id, channel, principal_kind):
                raise AccessDenied("The hosted request binding is not authorized.")
            return Principal(
                row["tenant_id"],
                row["subject_id"],
                frozenset(row["scopes"]),
                frozenset(row["roles"]),
            )

    def resolve_hosted_start_principal(
        self,
        case_id: UUID,
        *,
        conversation_id: str,
        channel: str,
    ) -> Principal:
        return self.authorize_hosted_binding(
            case_id,
            conversation_id=conversation_id,
            channel=channel,
            binding_kind="owner",
        )

    def authorize_hosted_resume(
        self,
        case_id: UUID,
        *,
        conversation_id: str,
        channel: str,
    ) -> Principal:
        return self.authorize_hosted_binding(
            case_id,
            conversation_id=conversation_id,
            channel=channel,
            binding_kind="decision",
        )

    def allocate_hosted_thread(
        self,
        case_id: UUID,
        *,
        channel: str,
        conversation_id: str,
        caller_id: str,
        session_id: str,
    ) -> UUID:
        with self.connect() as connection:
            case = connection.execute(_CASE_FOR_UPDATE, (case_id,)).fetchone()
            binding = connection.execute(
                """
                SELECT * FROM order_resolution_hosted_bindings
                WHERE case_id = %s FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            self._verify_thread_owner(
                case, binding, channel, conversation_id, caller_id, session_id
            )
            thread = connection.execute(
                """
                INSERT INTO order_resolution_hosted_threads (case_id, conversation_id)
                VALUES (%s, %s)
                ON CONFLICT (case_id) DO NOTHING RETURNING thread_id
                """,
                (case_id, conversation_id),
            ).fetchone()
            if thread is None:
                thread = connection.execute(
                    """
                    SELECT thread_id FROM order_resolution_hosted_threads
                    WHERE case_id = %s AND conversation_id = %s
                    """,
                    (case_id, conversation_id),
                ).fetchone()
            if thread is None:
                raise Conflict("The workflow thread is bound to another conversation.")
            return thread["thread_id"]

    @staticmethod
    def _verify_thread_owner(
        case, binding, channel, conversation_id, caller_id, session_id
    ) -> None:
        if (
            case is None
            or binding is None
            or binding["tenant_id"] != case["tenant_id"]
            or binding["subject_id"] != case["owner_id"]
            or binding["principal_kind"] != "owner"
            or "workflow.read" not in binding["scopes"]
            or channel != HOSTED_CHANNEL
            or binding["channel"] != channel
            or binding["conversation_id"] != conversation_id
            or binding["caller_id"] != caller_id
            or binding["session_id"] != session_id
            or binding["hosted_status"] not in ("bound", "pending")
        ):
            raise AccessDenied("The hosted workflow owner binding is not authorized.")

    def prepare_hosted_approval(
        self,
        case_id: UUID,
        candidate_request_id: str,
        *,
        channel: str,
        conversation_id: str,
        caller_id: str,
        session_id: str,
    ) -> Proposal:
        request_id = self._hosted_value(candidate_request_id, "Hosted request identity")
        if channel != HOSTED_CHANNEL:
            raise Conflict("The hosted request channel is not authorized.")
        if not request_id.startswith(DELEGATED_APPROVAL_PREFIX):
            raise AccessDenied("The hosted workflow requires fresh delegated review.")
        with self.connect() as connection:
            case = connection.execute(
                """
                SELECT status, checkpoint_id, request_id, tenant_id, owner_id
                FROM wf_cases WHERE id = %s FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            binding = connection.execute(
                """
                SELECT caller_id, session_id, conversation_id, channel,
                    hosted_status, pending_request_id, tenant_id, subject_id, principal_kind, scopes
                FROM order_resolution_hosted_bindings
                WHERE case_id = %s FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            self._verify_thread_owner(
                case, binding, channel, conversation_id, caller_id, session_id
            )
            thread = connection.execute(
                """
                SELECT request_id FROM order_resolution_hosted_threads
                WHERE case_id = %s AND conversation_id = %s FOR UPDATE
                """,
                (case_id, conversation_id),
            ).fetchone()
            if thread is None or thread["request_id"] not in (None, request_id):
                raise Conflict("The hosted approval has no matching workflow thread.")
            if (
                case is not None
                and case["status"] == "pending"
                and case["checkpoint_id"] is None
                and case["request_id"] == request_id
                and binding["hosted_status"] == "pending"
                and binding["pending_request_id"] == request_id
            ):
                if thread["request_id"] != request_id:
                    raise Conflict("The hosted approval thread binding is incomplete.")
                return self._bind_decision_handle(
                    connection,
                    case_id,
                    request_id,
                    channel=channel,
                )
            if (
                case is None
                or case["status"] != "created"
                or case["checkpoint_id"] is not None
                or case["request_id"] is not None
                or binding["hosted_status"] != "bound"
                or binding["pending_request_id"] is not None
            ):
                raise Conflict("The hosted workflow already has a pending request.")
            proposal = connection.execute(
                """
                SELECT approval_required FROM order_resolution_proposals
                WHERE case_id = %s AND is_current FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            if proposal is None or not proposal["approval_required"]:
                raise Conflict("The hosted workflow does not require approval.")
            connection.execute(
                "UPDATE order_resolution_hosted_threads SET request_id = %s WHERE case_id = %s",
                (request_id, case_id),
            )
            connection.execute(
                """
                UPDATE wf_cases SET status = 'pending', request_id = %s,
                    checkpoint_id = NULL,
                    failure_code = CASE
                        WHEN failure_code IS NOT NULL THEN failure_code
                        WHEN EXISTS (
                                SELECT 1 FROM order_resolution_hosted_operations AS operation
                                WHERE operation.case_id = wf_cases.id
                                    AND operation.operation_kind IN ('start', 'resume')
                                    AND operation.status = 'failed'
                            )
                        THEN 'hosted_response_failed'
                        ELSE NULL
                    END,
                    updated_at = now()
                WHERE id = %s
                """,
                (request_id, case_id),
            )
            connection.execute(
                """
                UPDATE order_resolution_hosted_bindings
                SET hosted_status = 'pending', pending_request_id = %s,
                    updated_at = now()
                WHERE case_id = %s
                """,
                (request_id, case_id),
            )
            audit = connection.execute(
                """
                INSERT INTO wf_audit (case_id, event)
                VALUES (%s, 'hosted_request_saved') RETURNING id
                """,
                (case_id,),
            ).fetchone()
            proposal = self._bind_decision_handle(
                connection,
                case_id,
                request_id,
                channel=channel,
            )
            append_case_status(connection, case_id, f"audit:{audit['id']}")
            return proposal

    def claim_hosted_review_thread(
        self,
        case_id: UUID,
        command: DecisionCommand,
        *,
        conversation_id: str,
        caller_id: str,
        session_id: str,
        call_id: str,
    ) -> tuple[UUID, UUID]:
        """Called only by the hosted review path after current-call Toolbox authorization."""
        if (
            command.case_id != str(case_id)
            or not command.handle.startswith(DELEGATED_APPROVAL_PREFIX)
            or command.channel != HOSTED_CHANNEL
            or command.scope != "workflow.approve"
        ):
            raise AccessDenied("The hosted review command is not authorized.")
        conversation_id = self._hosted_value(conversation_id, "Hosted conversation identity")
        digest = self._review_invocation_digest(caller_id, session_id, call_id)
        with self.connect() as connection:
            case_row = connection.execute(_CASE_FOR_UPDATE, (case_id,)).fetchone()
            if (
                case_row is None
                or case_row["status"] != "pending"
                or case_row["checkpoint_id"] is not None
                or case_row["request_id"] != command.handle
                or case_row["execution_complete"]
                or case_row["failure_code"] is not None
            ):
                raise AccessDenied("The case is not ready for the hosted review.")
            binding = connection.execute(
                """
                SELECT tenant_id, subject_id, scopes, roles, principal_kind,
                    conversation_id, channel, hosted_status, pending_request_id
                FROM order_resolution_hosted_bindings WHERE case_id = %s FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            # The case lock also serializes creation of this immutable intent.
            intent = connection.execute(
                """
                SELECT proposal_version, action, destination_id, handle_digest, decision,
                    actor_id, tenant_id, decision_scope, decision_channel
                FROM order_resolution_hosted_decision_intents WHERE case_id = %s
                """,
                (case_id,),
            ).fetchone()
            if (
                binding is None
                or binding["hosted_status"] != "pending"
                or binding["pending_request_id"] != command.handle
                or binding["conversation_id"] != conversation_id
                or binding["channel"] != command.channel
                or binding["principal_kind"] != self.hosted_decision_kind(_case(case_row))
                or binding["tenant_id"] != case_row["tenant_id"]
                or intent is None
                or tuple(intent.values())
                != (
                    command.proposal_version,
                    command.action,
                    command.destination_id,
                    hashlib.sha256(command.handle.encode("utf-8")).hexdigest(),
                    command.decision.value,
                    binding["subject_id"],
                    binding["tenant_id"],
                    command.scope,
                    command.channel,
                )
            ):
                raise AccessDenied("The hosted review does not match the bound approval.")
            proposal_row = connection.execute(
                "SELECT * FROM order_resolution_proposals WHERE case_id = %s AND is_current FOR UPDATE",
                (case_id,),
            ).fetchone()
            saved = connection.execute(
                """
                SELECT thread_id, review_invocation_digest
                FROM order_resolution_hosted_threads
                WHERE case_id = %s AND request_id = %s AND conversation_id = %s FOR UPDATE
                """,
                (case_id, command.handle, conversation_id),
            ).fetchone()
            if (
                proposal_row is None
                or saved is None
                or saved["review_invocation_digest"] is not None
            ):
                raise Conflict("The exact hosted review thread is unavailable.")
            proposal = _proposal(proposal_row)
            store = self

            class ReviewDecisionStore:
                def get_current_proposal(self, _case_id: str) -> Proposal:
                    return proposal

                def claim_decision(self, decision: DecisionRecord) -> DecisionRecord:
                    return store._claim_decision(
                        decision, hosted=True, review_transaction=connection
                    )

            try:
                now = connection.execute("SELECT clock_timestamp() AS now").fetchone()["now"]
                recorded = record_decision(
                    ReviewDecisionStore(),
                    proposal,
                    Actor(
                        binding["tenant_id"],
                        binding["subject_id"],
                        frozenset(binding["scopes"]),
                        frozenset(binding["roles"]),
                    ),
                    command,
                    now=now,
                )
            except AuthorizationDenied as exc:
                raise AccessDenied("The hosted review decision is not authorized.") from exc
            except DecisionConflict as exc:
                raise Conflict(str(exc)) from exc
            if recorded.decided_at != now:
                raise Conflict("The hosted review decision has already been claimed.")
            updated = connection.execute(
                """
                UPDATE order_resolution_hosted_threads SET review_invocation_digest = %s
                WHERE case_id = %s AND request_id = %s AND review_invocation_digest IS NULL
                """,
                (digest, case_id, command.handle),
            )
            if updated.rowcount != 1:
                raise Conflict("The hosted review invocation claim could not be recorded.")
            continuation_id = uuid4()
            connection.execute(
                """
                INSERT INTO order_resolution_review_continuations
                    (case_id, platform_user_id, platform_session_id, platform_call_id,
                     continuation_id, phase)
                VALUES (%s, %s, %s, %s, %s, 'ready')
                """,
                (case_id, caller_id, session_id, call_id, continuation_id),
            )
            return saved["thread_id"], continuation_id

    def _review_invocation_digest(self, caller_id: str, session_id: str, call_id: str) -> str:
        invocation = [
            self._hosted_value(value, label)
            for value, label in (
                (caller_id, "Hosted caller identity"),
                (session_id, "Hosted session identity"),
                (call_id, "Hosted call identity"),
            )
        ]
        return hashlib.sha256(
            json.dumps(invocation, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    def authorize_hosted_review_execution(
        self,
        case_id: UUID,
        command: DecisionCommand,
        *,
        conversation_id: str,
        caller_id: str,
        session_id: str,
        call_id: str,
        connection=None,
    ) -> tuple[Case, Proposal]:
        if (
            command.case_id != str(case_id)
            or not command.handle.startswith(DELEGATED_APPROVAL_PREFIX)
            or command.channel != HOSTED_CHANNEL
            or command.scope != "workflow.approve"
        ):
            raise AccessDenied("The hosted review command is not authorized.")
        digest = self._review_invocation_digest(caller_id, session_id, call_id)
        with self.connect() if connection is None else nullcontext(connection) as connection:
            case_row = connection.execute(_CASE_FOR_UPDATE, (case_id,)).fetchone()
            if (
                case_row is None
                or case_row["checkpoint_id"] is not None
                or case_row["request_id"] != command.handle
                or case_row["decision"] != command.decision.value
                or case_row["status"] not in ("approved", "rejected", "completed")
            ):
                raise AccessDenied("The case has no matching hosted review decision.")
            row = connection.execute(
                """
                SELECT c.review_invocation_digest, d.*, b.conversation_id, b.hosted_status,
                    b.pending_request_id
                FROM order_resolution_hosted_threads AS c
                JOIN order_resolution_decisions AS d ON d.case_id = c.case_id
                JOIN order_resolution_hosted_bindings AS b ON b.case_id = c.case_id
                WHERE c.case_id = %s AND c.request_id = %s AND d.proposal_version = %s
                    AND c.conversation_id = b.conversation_id
                """,
                (case_id, command.handle, command.proposal_version),
            ).fetchone()
            if (
                row is None
                or not hmac.compare_digest(row["review_invocation_digest"] or "", digest)
                or row["conversation_id"] != conversation_id
                or row["hosted_status"] not in ("decision-recorded", "completed")
                or row["pending_request_id"] != command.handle
            ):
                raise AccessDenied("The hosted review execution is bound to another invocation.")
            proposal_row = connection.execute(
                "SELECT * FROM order_resolution_proposals WHERE case_id = %s AND is_current FOR UPDATE",
                (case_id,),
            ).fetchone()
            case = _case(case_row)
            recorded = _decision(row)
            if proposal_row is None:
                raise Conflict("The hosted review has no current proposal.")
            proposal = _proposal(proposal_row)
            if (
                proposal.action_identity != recorded.action_identity
                or proposal.tenant_id != case.tenant_id
                or proposal.owner_id != case.owner_id
                or proposal.reviewer_id != case.reviewer_id
                or proposal.approval_mode != case.approval_mode
                or proposal.approval_policy_version != case.approval_policy_version
                or proposal.decision_handle_digest
                != hashlib.sha256(command.handle.encode("utf-8")).hexdigest()
                or (recorded.action, recorded.destination_id, recorded.decision)
                != (command.action, command.destination_id, command.decision)
            ):
                raise AccessDenied("The hosted review does not match the current decision.")
            self._verify_hosted_decision_authority(connection, case, recorded)
            return case, proposal

    def recoverable_hosted_reviews(self, *, after: UUID | None, limit: int) -> list[UUID]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT r.case_id
                FROM order_resolution_review_continuations AS r
                JOIN wf_cases AS c ON c.id = r.case_id
                JOIN order_resolution_hosted_bindings AS b ON b.case_id = r.case_id
                WHERE r.phase = 'ready' AND NOT c.execution_complete
                    AND c.failure_code IS NULL AND c.status IN ('approved', 'rejected')
                    AND b.hosted_status = 'decision-recorded'
                    AND (%s::uuid IS NULL OR r.case_id > %s::uuid)
                ORDER BY r.case_id LIMIT %s
                """,
                (after, after, limit),
            ).fetchall()
            return [row["case_id"] for row in rows]

    def recover_hosted_review(
        self,
        case_id: UUID,
        *,
        expected_continuation_id: UUID | None = None,
        attempt_id: UUID | None = None,
    ) -> HostedReviewContinuation:
        if (expected_continuation_id is None) != (attempt_id is None):
            raise InvalidInput("A recovery attempt requires both identifiers.")
        with self.connect() as connection:
            case = connection.execute(_CASE_FOR_UPDATE, (case_id,)).fetchone()
            row = connection.execute(
                """
                SELECT r.*, t.thread_id, t.conversation_id, t.request_id,
                    d.proposal_version, d.action, d.destination_id, d.decision
                FROM order_resolution_review_continuations AS r
                JOIN order_resolution_hosted_threads AS t ON t.case_id = r.case_id
                JOIN order_resolution_proposals AS p ON p.case_id = r.case_id AND p.is_current
                JOIN order_resolution_decisions AS d
                    ON d.case_id = p.case_id AND d.proposal_version = p.proposal_version
                WHERE r.case_id = %s
                FOR UPDATE OF r, t
                """,
                (case_id,),
            ).fetchone()
            if (
                case is None
                or row is None
                or row["phase"] != "ready"
                or case["execution_complete"]
                or case["failure_code"] is not None
                or case["status"] not in ("approved", "rejected")
            ):
                raise Conflict("The hosted review is not eligible for recovery.")
            effect = connection.execute(
                """
                SELECT EXISTS (
                    SELECT 1 FROM order_resolution_effects WHERE case_id = %s
                ) OR EXISTS (
                    SELECT 1 FROM order_resolution_actions WHERE case_id = %s
                ) AS present
                """,
                (case_id, case_id),
            ).fetchone()
            if effect["present"]:
                raise Conflict("The hosted review effect requires reconciliation.")
            command = {
                "platform_user_id": row["platform_user_id"],
                "platform_session_id": row["platform_session_id"],
                "platform_call_id": row["platform_call_id"],
                "conversation_id": row["conversation_id"],
                "channel": HOSTED_CHANNEL,
                "proposal_version": row["proposal_version"],
                "action": row["action"],
                "destination_id": row["destination_id"],
                "handle": row["request_id"],
                "decision": row["decision"],
            }
            decision = DecisionCommand(
                case_id=str(case_id),
                proposal_version=command["proposal_version"],
                action=command["action"],
                destination_id=command["destination_id"],
                handle=command["handle"],
                decision=Decision(command["decision"]),
                scope="workflow.approve",
                channel=command["channel"],
            )
            self.authorize_hosted_review_execution(
                case_id,
                decision,
                conversation_id=command["conversation_id"],
                caller_id=command["platform_user_id"],
                session_id=command["platform_session_id"],
                call_id=command["platform_call_id"],
                connection=connection,
            )
            continuation_id = row["continuation_id"]
            if attempt_id is not None:
                if expected_continuation_id != continuation_id or attempt_id == row["attempt_id"]:
                    raise Conflict("The hosted review recovery attempt is stale.")
                continuation_id = uuid4()
                connection.execute(
                    """
                    UPDATE order_resolution_review_continuations
                    SET continuation_id = %s, attempt_id = %s WHERE case_id = %s
                    """,
                    (continuation_id, attempt_id, case_id),
                )
            else:
                attempt_id = row["attempt_id"]
            return HostedReviewContinuation(row["thread_id"], continuation_id, attempt_id, command)

    def authorize_review_continuation(
        self, case_id: UUID, continuation_id: UUID, *, begin_effect: bool
    ) -> None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT continuation_id, phase FROM order_resolution_review_continuations
                WHERE case_id = %s FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            if (
                row is None
                or row["continuation_id"] != continuation_id
                or (not begin_effect and row["phase"] != "effect_started")
            ):
                raise AccessDenied("The hosted review continuation is not authorized.")
            if begin_effect and row["phase"] == "ready":
                connection.execute(
                    """
                    UPDATE order_resolution_review_continuations SET phase = 'effect_started'
                    WHERE case_id = %s
                    """,
                    (case_id,),
                )

    def claim_hosted_decision(self, decision: DecisionRecord) -> DecisionRecord:
        case_id = UUID(decision.case_id)
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT c.status, c.checkpoint_id, c.request_id,
                    b.hosted_status, b.pending_request_id, b.channel,
                    i.proposal_version, i.action, i.destination_id, i.decision,
                    i.actor_id, i.tenant_id, i.decision_scope, i.decision_channel
                FROM wf_cases AS c
                JOIN order_resolution_hosted_bindings AS b ON b.case_id = c.id
                JOIN order_resolution_hosted_decision_intents AS i ON i.case_id = c.id
                WHERE c.id = %s
                """,
                (case_id,),
            ).fetchone()
        if (
            row is None
            or row["checkpoint_id"] is not None
            or not row["request_id"]
            or row["request_id"].startswith(DELEGATED_APPROVAL_PREFIX)
            or row["request_id"] != row["pending_request_id"]
            or row["channel"] != decision.channel
            or row["proposal_version"] != decision.proposal_version
            or row["action"] != decision.action
            or row["destination_id"] != decision.destination_id
            or row["decision"] != decision.decision.value
            or row["actor_id"] != decision.actor_id
            or row["tenant_id"] != decision.tenant_id
            or row["decision_scope"] != decision.scope
            or row["decision_channel"] != decision.channel
            or (row["status"] == "pending" and row["hosted_status"] != "pending")
            or (
                row["status"] in ("approved", "rejected")
                and row["hosted_status"] != "decision-recorded"
            )
            or row["status"] not in ("pending", "approved", "rejected")
        ):
            raise Conflict("The hosted workflow is not waiting for this decision.")
        return self.claim_decision(decision, hosted=True)

    def finish_hosted(self, case_id: UUID) -> None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT c.status, c.execution_complete, c.terminal_checkpoint_id,
                    d.decision, b.hosted_status, b.pending_request_id
                FROM wf_cases AS c
                LEFT JOIN wf_decisions AS d ON d.case_id = c.id
                JOIN order_resolution_hosted_bindings AS b ON b.case_id = c.id
                WHERE c.id = %s
                FOR UPDATE OF c, b
                """,
                (case_id,),
            ).fetchone()
            if row is None:
                raise Conflict("The hosted workflow binding is missing.")
            if row["decision"] is None:
                outcome = "automatic"
            else:
                outcome = row["decision"]
                case_row = connection.execute(
                    _CASE_FOR_UPDATE,
                    (case_id,),
                ).fetchone()
                decision_row = connection.execute(
                    """
                    SELECT * FROM order_resolution_decisions
                    WHERE case_id = %s
                    ORDER BY proposal_version DESC LIMIT 1
                    """,
                    (case_id,),
                ).fetchone()
                if case_row is None or decision_row is None:
                    raise Conflict("The hosted decision is missing.")
                self._verify_hosted_decision_authority(
                    connection, _case(case_row), _decision(decision_row)
                )
            expected_status = "completed" if outcome != "rejected" else "rejected"
            if (
                row["status"] != expected_status
                or row["decision"] not in (None, "approved", "rejected")
                or row["terminal_checkpoint_id"] is not None
            ):
                raise Conflict("The hosted workflow outcome conflicts with business state.")
            if row["execution_complete"]:
                if row["hosted_status"] != "completed":
                    raise Conflict("The hosted completion state is inconsistent.")
                return
            expected_hosted_status = "bound" if outcome == "automatic" else "decision-recorded"
            if row["hosted_status"] != expected_hosted_status:
                raise Conflict("The hosted workflow is not ready to complete.")
            connection.execute(
                """
                UPDATE wf_cases SET execution_complete = TRUE, failure_code = NULL,
                    updated_at = now() WHERE id = %s
                """,
                (case_id,),
            )
            connection.execute(
                """
                UPDATE order_resolution_hosted_bindings
                SET hosted_status = 'completed', updated_at = now()
                WHERE case_id = %s
                """,
                (case_id,),
            )
            audit = connection.execute(
                """
                INSERT INTO wf_audit (case_id, event)
                VALUES (%s, 'hosted_workflow_finished') RETURNING id
                """,
                (case_id,),
            ).fetchone()
            append_case_status(connection, case_id, f"audit:{audit['id']}")

    def claim_effect(self, request: EffectRequest) -> EffectLedgerRecord:
        with self.connect() as connection:
            inserted = connection.execute(
                """
                INSERT INTO order_resolution_effects
                    (case_id, proposal_version, action, destination_id, effect_key,
                     request_digest, request_body, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'claimed')
                ON CONFLICT DO NOTHING
                RETURNING effect_key
                """,
                (
                    UUID(request.identity.case_id),
                    request.identity.proposal_version,
                    request.identity.action,
                    request.identity.destination_id,
                    request.key,
                    request.digest,
                    request.body,
                ),
            ).fetchone()
            row = connection.execute(
                """
                SELECT * FROM order_resolution_effects
                WHERE case_id = %s AND proposal_version = %s
                    AND action = %s AND destination_id = %s
                """,
                (
                    UUID(request.identity.case_id),
                    request.identity.proposal_version,
                    request.identity.action,
                    request.identity.destination_id,
                ),
            ).fetchone()
            if inserted is not None:
                append_effect(connection, request, "claimed")
        if row is None:
            raise Conflict("The effect claim could not be verified.")
        return _effect(row)

    def mark_effect_unknown(self, request: EffectRequest) -> None:
        with self.connect() as connection:
            previous = connection.execute(
                """
                SELECT status FROM order_resolution_effects
                WHERE case_id = %s AND proposal_version = %s AND action = %s
                    AND destination_id = %s AND effect_key = %s
                    AND request_digest = %s AND request_body = %s
                FOR UPDATE
                """,
                (
                    UUID(request.identity.case_id),
                    request.identity.proposal_version,
                    request.identity.action,
                    request.identity.destination_id,
                    request.key,
                    request.digest,
                    request.body,
                ),
            ).fetchone()
            if previous is None:
                raise Conflict("The unknown effect outcome conflicts with the ledger.")
            result = connection.execute(
                """
                UPDATE order_resolution_effects
                SET status = CASE WHEN status = 'verified' THEN status ELSE 'unknown' END,
                    updated_at = now()
                WHERE case_id = %s AND proposal_version = %s AND action = %s
                    AND destination_id = %s AND effect_key = %s
                    AND request_digest = %s AND request_body = %s
                """,
                (
                    UUID(request.identity.case_id),
                    request.identity.proposal_version,
                    request.identity.action,
                    request.identity.destination_id,
                    request.key,
                    request.digest,
                    request.body,
                ),
            )
            if result.rowcount != 1:
                raise Conflict("The unknown effect outcome conflicts with the ledger.")
            if previous["status"] == "claimed":
                append_effect(connection, request, "unknown")

    def mark_effect_verified(self, request: EffectRequest, result_digest: str) -> None:
        if not _DIGEST.fullmatch(result_digest):
            raise Conflict("The effect result digest is invalid.")
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM order_resolution_effects
                WHERE case_id = %s AND proposal_version = %s AND action = %s
                    AND destination_id = %s
                FOR UPDATE
                """,
                (
                    UUID(request.identity.case_id),
                    request.identity.proposal_version,
                    request.identity.action,
                    request.identity.destination_id,
                ),
            ).fetchone()
            if row is None or _effect(row).request != request:
                raise Conflict("The verified effect conflicts with the ledger.")
            if row["status"] == "verified" and row["result_digest"] != result_digest:
                raise Conflict("A different effect result is already verified.")
            connection.execute(
                """
                UPDATE order_resolution_effects
                SET status = 'verified', result_digest = %s, updated_at = now()
                WHERE case_id = %s AND proposal_version = %s AND action = %s
                    AND destination_id = %s
                """,
                (
                    result_digest,
                    UUID(request.identity.case_id),
                    request.identity.proposal_version,
                    request.identity.action,
                    request.identity.destination_id,
                ),
            )
            if row["status"] != "verified":
                append_effect(connection, request, "verified")

    def fail_resolution(self, case_id: UUID, code: str) -> None:
        if code not in (
            "policy_evidence_missing",
            "policy_evidence_conflict",
            "policy_evidence_invalid",
        ):
            raise ValueError("Unknown Order Resolution failure code.")
        with self.connect() as connection:
            result = connection.execute(
                """
                UPDATE wf_cases SET status = 'failed', execution_complete = TRUE,
                    failure_code = %s, updated_at = now()
                WHERE id = %s AND status = 'created'
                """,
                (code, case_id),
            )
            if result.rowcount != 1:
                raise Conflict("The record is not ready for resolution failure.")
            audit = connection.execute(
                """
                INSERT INTO wf_audit (case_id, event)
                VALUES (%s, 'resolution_failed') RETURNING id
                """,
                (case_id,),
            ).fetchone()
            append_case_status(connection, case_id, f"audit:{audit['id']}")

    def _apply(self, case_id: UUID, action: TransactionalAction, *, automatic: bool) -> None:
        with self.connect() as connection:
            row = connection.execute(_CASE_FOR_UPDATE, (case_id,)).fetchone()
            if row is None:
                raise NotFound("Record not found.")
            case = _case(row)
            proposal = self.get_current_proposal(str(case_id))
            if (
                proposal.tenant_id != case.tenant_id
                or proposal.owner_id != case.owner_id
                or proposal.reviewer_id != case.reviewer_id
                or proposal.approval_mode != case.approval_mode
                or proposal.approval_policy_version != case.approval_policy_version
            ):
                raise Conflict("The proposal approval policy conflicts with the case.")
            ledger = connection.execute(
                "SELECT action_key FROM wf_action_ledger WHERE case_id = %s", (case_id,)
            ).fetchone()
            if not automatic and case.approval_mode == "app_users":
                decision_row = connection.execute(
                    """
                    SELECT * FROM order_resolution_decisions
                    WHERE case_id = %s AND proposal_version = %s
                    """,
                    (case_id, proposal.proposal_version),
                ).fetchone()
                if decision_row is None:
                    raise Conflict("The shared approval decision is missing.")
                self._verify_hosted_decision_authority(connection, case, _decision(decision_row))
            if ledger:
                expected_decision = None if automatic else "approved"
                if case.status != "completed" or case.decision != expected_decision:
                    raise Conflict("The action ledger and record state are inconsistent.")
                return
            if automatic:
                if (
                    proposal.approval_required
                    or case.status not in ("created", "pending")
                    or case.decision is not None
                ):
                    raise Conflict("The record is not ready for automatic resolution.")
            elif case.decision != "approved" or case.status not in (
                "approved",
                "failed",
            ):
                raise Conflict("The record is not ready for its approved action.")
            try:
                action.apply(connection, case)
            except Exception as exc:
                raise ActionError("The configured action failed.") from exc
            action_key = EffectIdentity.from_proposal(proposal).key
            connection.execute(
                "INSERT INTO wf_action_ledger (case_id, action_key) VALUES (%s, %s)",
                (case_id, action_key),
            )
            connection.execute(
                """
                UPDATE wf_cases SET status = 'completed',
                    failure_code = CASE
                        WHEN failure_code = 'hosted_response_failed'
                            OR EXISTS (
                                SELECT 1 FROM order_resolution_hosted_operations AS operation
                                WHERE operation.case_id = wf_cases.id
                                    AND operation.operation_kind IN ('start', 'resume')
                                    AND operation.status = 'failed'
                            )
                        THEN COALESCE(failure_code, 'hosted_response_failed')
                        WHEN EXISTS (
                            SELECT 1 FROM order_resolution_hosted_bindings AS binding
                            WHERE binding.case_id = wf_cases.id
                        ) THEN failure_code
                        ELSE NULL
                    END,
                    updated_at = now()
                WHERE id = %s
                """,
                (case_id,),
            )
            audit = connection.execute(
                "INSERT INTO wf_audit (case_id, event) VALUES (%s, %s) RETURNING id",
                (
                    case_id,
                    "automatic_action_applied" if automatic else "action_applied",
                ),
            ).fetchone()
            append_case_status(connection, case_id, f"audit:{audit['id']}")

    def apply_automatic(self, case_id: UUID, action: TransactionalAction) -> None:
        self._apply(case_id, action, automatic=True)

    def apply_once(self, case_id: UUID, approved: bool, action: TransactionalAction) -> None:
        if not approved:
            case = self.get(case_id)
            if case.decision != "rejected" or case.status != "rejected":
                raise Conflict("The rejected record has an inconsistent state.")
            return
        self._apply(case_id, action, automatic=False)

    def finish_automatic(self, case_id: UUID, terminal_checkpoint_id: str) -> None:
        with self.connect() as connection:
            before = connection.execute(
                """
                SELECT execution_complete, failure_code FROM wf_cases WHERE id = %s FOR UPDATE
                """,
                (case_id,),
            ).fetchone()
            result = connection.execute(
                """
                UPDATE wf_cases SET execution_complete = TRUE, terminal_checkpoint_id = %s,
                    failure_code = NULL, updated_at = now()
                WHERE id = %s AND status = 'completed'
                    AND NOT EXISTS (SELECT 1 FROM wf_decisions WHERE case_id = %s)
                """,
                (terminal_checkpoint_id, case_id, case_id),
            )
            if result.rowcount != 1:
                raise Conflict(
                    "The automatic workflow finished without a matching business outcome."
                )
            audit = connection.execute(
                """
                INSERT INTO wf_audit (case_id, event)
                VALUES (%s, 'workflow_finished') RETURNING id
                """,
                (case_id,),
            ).fetchone()
            if not before["execution_complete"] or before["failure_code"] is not None:
                append_case_status(connection, case_id, f"audit:{audit['id']}")


class PostgresSyntheticDestination:
    """Synthetic downstream with durable atomic key/digest binding."""

    def __init__(self, store: OrderResolutionStore):
        self.store = store
        self.identity = SYNTHETIC_TOOL_IDENTITY
        self.timeouts: list[float] = []
        self.force_unknown = False
        self.timeout_after_send_once = False

    @staticmethod
    def _milliseconds(timeout_seconds: float) -> int:
        if timeout_seconds <= 0:
            raise TimeoutError("The downstream deadline expired.")
        return max(1, int(timeout_seconds * 1000))

    def observe(self, request: EffectRequest, *, timeout_seconds: float) -> Observation:
        self.timeouts.append(timeout_seconds)
        if self.force_unknown:
            return Observation.UNKNOWN
        with self.store.connect() as connection:
            milliseconds = self._milliseconds(timeout_seconds)
            connection.execute(
                "SELECT set_config('statement_timeout', %s, true)",
                (str(milliseconds),),
            )
            connection.execute(
                "SELECT set_config('lock_timeout', %s, true)",
                (str(milliseconds),),
            )
            row = connection.execute(
                """
                SELECT request_digest, request_body, result_digest
                FROM order_resolution_synthetic_effects
                WHERE effect_key = %s
                """,
                (request.key,),
            ).fetchone()
        if row is None:
            return Observation.ABSENT
        if row["request_digest"] != request.digest or bytes(row["request_body"]) != request.body:
            return Observation.CONFLICT
        return (
            Observation.APPLIED if row["result_digest"] == request.digest else Observation.UNKNOWN
        )

    def send(self, request: EffectRequest, *, timeout_seconds: float) -> None:
        self.timeouts.append(timeout_seconds)
        if hashlib.sha256(request.body).hexdigest() != request.digest:
            raise Conflict("The synthetic downstream request digest is invalid.")
        with self.store.connect() as connection:
            milliseconds = self._milliseconds(timeout_seconds)
            connection.execute(
                "SELECT set_config('statement_timeout', %s, true)",
                (str(milliseconds),),
            )
            connection.execute(
                "SELECT set_config('lock_timeout', %s, true)",
                (str(milliseconds),),
            )
            connection.execute(
                """
                INSERT INTO order_resolution_synthetic_effects
                    (effect_key, request_digest, request_body, result_digest)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (effect_key) DO NOTHING
                """,
                (request.key, request.digest, request.body, request.digest),
            )
            row = connection.execute(
                """
                SELECT request_digest, request_body, result_digest
                FROM order_resolution_synthetic_effects
                WHERE effect_key = %s
                """,
                (request.key,),
            ).fetchone()
            if (
                row is None
                or row["request_digest"] != request.digest
                or bytes(row["request_body"]) != request.body
                or row["result_digest"] != request.digest
            ):
                raise Conflict("The synthetic downstream key has conflicting content.")
            connection.commit()
        if self.timeout_after_send_once:
            self.timeout_after_send_once = False
            raise TimeoutError("The synthetic effect applied before acknowledgment timed out.")
