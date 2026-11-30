import hashlib
import re
from datetime import datetime, timezone
from uuid import UUID

from app.api.studio_schemas import (
    DecisionAvailability,
    LatestOutput,
    SafeProposal,
    StepsOutput,
    StudioHistoryItem,
    StudioHistoryOutput,
    StudioViewOutput,
    VerifiedAction,
)
from app.domain.errors import AccessDenied, Conflict, InvalidInput, NotFound
from app.domain.models import Principal
from app.usecases.history import _encode_cursor, decode_history_cursor


def _input_summary(payload: dict) -> str:
    order = payload.get("order")
    if not isinstance(order, dict):
        return "Order resolution"
    if order.get("issue") == "damaged_item":
        return "Damaged item"
    if order.get("issue") == "late_delivery":
        delay = order.get("delay_days")
        if type(delay) is int and 3 < delay <= 9999:
            return f"Late delivery · {delay} days late"
        return "Late delivery"
    return "Order resolution"


class StudioProjection:
    """Authorized, allowlisted live projections; acceptance fixtures are not a source."""

    def __init__(self, service):
        self.service = service
        self.store = service.store

    def _proposal(self, case):
        try:
            proposal = self.store.get_current_proposal(str(case.id))
        except (Conflict, NotFound):
            return None, None
        try:
            expected = self.service.rules.validate(
                {
                    "order": case.payload.get("order"),
                    "policy_evidence": case.payload.get("policy_evidence"),
                }
            ).get("proposal")
        except InvalidInput:
            return None, None
        if not isinstance(expected, dict):
            return None, None
        binding = (
            proposal.case_id == str(case.id)
            and proposal.tenant_id == case.tenant_id
            and proposal.owner_id == case.owner_id
            and proposal.reviewer_id == case.reviewer_id
            and proposal.proposal_version == expected["version"]
            and proposal.action == expected["action"]
            and proposal.destination_id == expected["destination_id"]
            and proposal.input_digest == expected["input_digest"]
            and proposal.policy_evidence_digest == expected["policy_evidence_digest"]
            and proposal.policy_version == expected["policy_id"]
            and proposal.approval_required == expected["approval_required"]
        )
        if not binding:
            return None, None
        if expected.get("amount") is not None and not re.fullmatch(
            r"\d{1,18}\.\d{2}", expected["amount"]
        ):
            return None, None
        return proposal, SafeProposal(
            version=proposal.proposal_version,
            action=proposal.action,
            amount=expected.get("amount"),
            currency=expected.get("currency"),
        )

    def history(self, actor: Principal, *, status, cursor, limit) -> StudioHistoryOutput:
        # The base service applies the policy to candidates before page boundaries.
        page = self.service.history(actor, status=status, cursor=cursor, limit=limit)
        items = []
        for item in page.items:
            case = self.service.read(actor, item.id)
            proposal, _ = self._proposal(case)
            items.append(
                StudioHistoryItem(
                    id=case.id,
                    status=case.status,
                    decision=case.decision,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                    execution_complete=case.execution_complete,
                    approval_required=proposal.approval_required if proposal else None,
                    input_summary=_input_summary(case.payload),
                )
            )
        return StudioHistoryOutput(items=items, next_cursor=page.next_cursor)

    def _availability(self, actor, case, proposal) -> DecisionAvailability:
        reason = "eligible"
        if case.status != "pending" or case.execution_complete or case.decision is not None:
            reason = "not_pending"
        elif proposal is None:
            reason = "proposal_unavailable"
        elif not proposal.approval_required:
            reason = "approval_not_required"
        else:
            try:
                self.service.policy.authorize_decision(actor, case)
            except AccessDenied:
                reason = "not_authorized"
            if reason == "eligible":
                if (
                    not case.request_id
                    or proposal.decision_channel
                    != ("foundry-responses" if self.service.hosted_mode else "api")
                    or proposal.decision_handle_digest
                    != hashlib.sha256(case.request_id.encode()).hexdigest()
                ):
                    reason = "binding_unavailable"
                elif (
                    proposal.decision_expires_at is None
                    or proposal.decision_expires_at <= datetime.now(timezone.utc)
                ):
                    reason = "proposal_expired"
        return DecisionAvailability(allowed=reason == "eligible", reason=reason)

    def view(self, actor: Principal, case_id: UUID) -> StudioViewOutput:
        case = self.service.read(actor, case_id)
        proposal, safe_proposal = self._proposal(case)
        actions = (
            [
                VerifiedAction.model_validate(row)
                for row in self.store.verified_studio_actions(case_id, proposal)
            ]
            if proposal
            else []
        )
        state = "unavailable"
        failure_code = None
        if case.status == "failed" or case.failure_code:
            state = "failed"
            failure_code = (
                case.failure_code
                if case.failure_code
                in (
                    "policy_evidence_missing",
                    "policy_evidence_invalid",
                    "policy_evidence_conflict",
                    "action_failed",
                )
                else "workflow_failed"
            )
        elif case.decision == "rejected":
            state = "rejected"
        elif actions:
            state = "applied"
        elif safe_proposal is not None:
            state = "awaiting_review" if case.status == "pending" else "proposed"
        return StudioViewOutput(
            case_id=case_id,
            approval_required=proposal.approval_required if proposal else None,
            latest_output=LatestOutput(
                state=state,
                proposal=safe_proposal,
                verified_actions=actions,
                failure_code=failure_code,
            ),
            decision_availability=self._availability(actor, case, proposal),
        )

    def steps(self, actor: Principal, case_id: UUID, *, cursor, limit) -> StepsOutput:
        self.service.read(actor, case_id)
        if not 1 <= limit <= 100:
            raise InvalidInput("The steps page size is invalid.")
        scope = f"studio-steps:{case_id}"
        position = decode_history_cursor(cursor, scope)
        items, has_more, completeness = self.store.list_steps(actor, case_id, position, limit)
        # This is a display-order cursor, never a commit watermark. Refresh from
        # the first page and deduplicate event_id to discover late commits.
        next_cursor = (
            _encode_cursor("history", items[-1].created_at, items[-1].event_id, scope)
            if has_more and items
            else None
        )
        return StepsOutput(items=items, next_cursor=next_cursor, completeness=completeness)
