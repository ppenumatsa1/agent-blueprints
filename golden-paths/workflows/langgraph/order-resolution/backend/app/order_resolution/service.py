import hashlib
import json
import os
import re
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.domain.errors import (
    AccessDenied,
    Conflict,
    HostedWorkflowError,
    InvalidInput,
    ToolReadUnavailable,
)
from app.domain.models import AccessPolicy, BusinessRules, Case, Principal, WorkflowHost
from app.infrastructure.identity import AuthenticatedRequest
from app.order_resolution.approval_policy import DELEGATED_APPROVAL_PREFIX
from app.order_resolution.durability import (
    Actor,
    AuthorizationDenied,
    Conflict as DurabilityConflict,
    Decision as DurableDecision,
    DecisionCommand,
    record_decision,
)
from app.order_resolution.persistence import IdempotencyDigestConflict, OrderResolutionStore
from app.order_resolution.rules import POLICY_FAILURE_CODES
from app.usecases.service import WorkflowService


class OrderResolutionService(WorkflowService):
    """Bind decisions and effects to the current durable proposal."""

    store: OrderResolutionStore

    def __init__(
        self,
        store: OrderResolutionStore,
        host: WorkflowHost,
        rules: BusinessRules,
        policy: AccessPolicy,
        *,
        hosted_mode: bool = False,
        execution_enabled: bool = True,
    ) -> None:
        super().__init__(store, host, rules, policy)
        self.hosted_mode = hosted_mode
        self.execution_enabled = execution_enabled
        tool_feature = os.environ.get("ORDER_RESOLUTION_TOOL_MCP_ENABLED", "false")
        native_feature = os.environ.get("ORDER_RESOLUTION_NATIVE_SUMMARIES_ENABLED", "false")
        if tool_feature not in ("true", "false") or native_feature not in ("true", "false"):
            raise ValueError("Invalid Order Resolution tool feature configuration.")
        self.tool_reads_enabled = tool_feature == "true" or (
            self.hosted_mode and native_feature == "true"
        )

    async def submit(
        self,
        actor: Principal,
        reviewer_id: str | None,
        payload: dict[str, Any],
        idempotency_key: str,
        *,
        authenticated_request: AuthenticatedRequest | None = None,
    ) -> Case:
        if not self.execution_enabled:
            raise HostedWorkflowError("Workflow execution is unavailable in API-only mode.")
        if (self.store.approval_mode == "app_users") != (reviewer_id is None):
            raise AccessDenied("Submission is not authorized.")
        self_review = actor.subject == reviewer_id
        if not self_review or not self.hosted_mode or not self.store.permits_poc_submission(actor):
            self.policy.authorize_submission(actor, reviewer_id)
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", idempotency_key):
            raise InvalidInput("The idempotency key must be 1-128 safe characters.")
        source = self.rules.normalize_input(payload)
        # Reject results that cannot be persisted; the graph recomputes its own proposal.
        preview = self.rules.validate(source)
        requires_binding = "summary_intent" in source
        if requires_binding and (
            not self.tool_reads_enabled
            or getattr(self.host, "supports_summary_intent", False) is not True
        ):
            raise ToolReadUnavailable("Requested summary is unavailable.")
        delegated_start = None
        if self.hosted_mode and requires_binding:
            delegated_start = getattr(self.host, "start_delegated", None)
            if (
                not callable(delegated_start)
                or not isinstance(authenticated_request, AuthenticatedRequest)
                or authenticated_request.principal != actor
                or not authenticated_request.access_token
            ):
                raise AccessDenied("Summary reads require the authenticated submitter.")
        initial_payload = source
        if self_review:
            if (preview.get("proposal") or {}).get("approval_required") is not True:
                raise AccessDenied(
                    "POC self-review requires a synthetic proposal awaiting approval."
                )
            initial_payload = (
                {**preview, "summary_intent": source["summary_intent"]}
                if "summary_intent" in source
                else preview
            )
            identity_payload = initial_payload
        else:
            identity_payload = self.rules.request_identity(source)
        binding = {
            "demo_order_id": source["order"]["id"],
            "require_demo_order": requires_binding,
        }

        def request_digest(value: dict[str, Any]) -> str:
            identity = {"reviewer_id": reviewer_id, "payload": value}
            if self.store.approval_mode == "app_users":
                identity["approval_mode"] = "app_users"
                identity["approval_policy_version"] = 1
            canonical = json.dumps(
                identity,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
            return hashlib.sha256(canonical).hexdigest()

        try:
            case = self.store.create(
                actor,
                reviewer_id,
                initial_payload,
                idempotency_key,
                request_digest(identity_payload),
                **binding,
            )
        except IdempotencyDigestConflict:
            if self_review or "summary_intent" in source:
                raise
            case = None
            if identity_payload != source:
                # Preserve exact retries of requests hashed before identity normalization.
                try:
                    case = self.store.create(
                        actor,
                        reviewer_id,
                        source,
                        idempotency_key,
                        request_digest(source),
                        **binding,
                    )
                except IdempotencyDigestConflict:
                    pass
            if case is None:
                legacy = self.rules.validate(source)
                case = self.store.create(
                    actor,
                    reviewer_id,
                    source,
                    idempotency_key,
                    request_digest(legacy),
                    **binding,
                )
        if case.status == "failed" and case.execution_complete:
            return self.store.get(case.id)
        if requires_binding:
            order_id = source["order"]["id"]
            stored_order = case.payload.get("order") if isinstance(case.payload, dict) else None
            if (
                case.tenant_id != actor.tenant_id
                or case.owner_id != actor.subject
                or not isinstance(stored_order, dict)
                or stored_order.get("id") != order_id
            ):
                raise Conflict("The case cannot be bound to the requested order.")
        try:
            if delegated_start is not None:
                await delegated_start(case.id, authenticated_request)
            else:
                await self.host.start(case.id, actor)
        except Conflict:
            pass
        return self.store.get(case.id)

    def read(self, actor: Principal, case_id: UUID) -> Case:
        case = super().read(actor, case_id)
        if (
            self.hosted_mode
            and case.status == "failed"
            and not case.execution_complete
            and case.failure_code in POLICY_FAILURE_CODES
        ):
            reconcile = getattr(self.host, "completed_policy_failure", None)
            if callable(reconcile):
                evidence = reconcile(case.id, case.failure_code)
                if evidence is not None:
                    conversation_id, response_id = evidence
                    self.store.finish_hosted_policy_failure(case.id, conversation_id, response_id)
                    return self.store.get(case.id)
        return case

    def record_bound_decision(
        self,
        actor: Principal,
        case_id: UUID,
        decision: str,
        *,
        proposal_version: int,
        action: str,
        destination_id: str,
        handle: str,
        channel: str,
        now: datetime | None = None,
        hosted_callback: bool = False,
    ):
        case = self.store.get(case_id)
        try:
            poc_decision = (
                self.hosted_mode
                and hosted_callback
                and case.owner_id == case.reviewer_id == actor.subject
                and self.store.permits_poc_decision(case_id, actor, decision)
            )
            idempotent_repeat = case.decision == decision and case.status in (
                "approved",
                "rejected",
                "completed",
            )
            if not idempotent_repeat and not poc_decision:
                self.policy.authorize_decision(actor, case)
            proposal = self.store.get_current_proposal(str(case_id))
            decision_store = self.store
            if hosted_callback:
                store = self.store

                class HostedDecisionStore:
                    get_current_proposal = store.get_current_proposal
                    claim_decision = store.claim_hosted_decision

                decision_store = HostedDecisionStore()
            return record_decision(
                decision_store,
                proposal,
                Actor(actor.tenant_id, actor.subject, actor.scopes, actor.roles),
                DecisionCommand(
                    case_id=str(case_id),
                    proposal_version=proposal_version,
                    action=action,
                    destination_id=destination_id,
                    handle=handle,
                    decision=DurableDecision(decision),
                    scope="workflow.approve",
                    channel=channel,
                ),
                now=now or datetime.now(timezone.utc),
                protected_self_decision=poc_decision,
            )
        except (AccessDenied, AuthorizationDenied) as exc:
            self.store.audit_authorization_denial(case_id, actor.subject)
            raise AccessDenied("Decision is not authorized.") from exc
        except DurabilityConflict as exc:
            raise Conflict(str(exc)) from exc
        except ValueError as exc:
            raise InvalidInput("The decision is invalid.") from exc

    async def decide_bound(
        self,
        actor: Principal,
        case_id: UUID,
        decision: str,
        *,
        proposal_version: int | None,
        action: str | None,
        destination_id: str | None,
        handle: str | None,
        channel: str | None,
        authenticated_request: AuthenticatedRequest | None = None,
    ) -> Case:
        if not self.execution_enabled:
            raise HostedWorkflowError("Workflow execution is unavailable in API-only mode.")
        if (
            proposal_version is None
            or action is None
            or destination_id is None
            or handle is None
            or channel is None
        ):
            self.store.audit_authorization_denial(case_id, actor.subject)
            raise AccessDenied("Decision is not authorized.")
        decision_command = DecisionCommand(
            case_id=str(case_id),
            proposal_version=proposal_version,
            action=action,
            destination_id=destination_id,
            handle=handle,
            decision=DurableDecision(decision),
            scope="workflow.approve",
            channel=channel,
        )
        if self.hosted_mode:
            try:
                if handle.startswith(DELEGATED_APPROVAL_PREFIX):
                    resume_review = getattr(self.host, "resume_review", None)
                    if (
                        not callable(resume_review)
                        or authenticated_request is None
                        or authenticated_request.principal != actor
                    ):
                        raise AccessDenied("A fresh authenticated reviewer request is required.")
                    await resume_review(case_id, authenticated_request, decision_command)
                    case = self.store.get(case_id)
                    if not case.execution_complete or case.decision != decision:
                        raise HostedWorkflowError("The delegated review outcome is unverified.")
                    return case
                raise AccessDenied("A fresh authenticated reviewer request is required.")
            except (AccessDenied, PermissionError) as exc:
                self.store.audit_authorization_denial(case_id, actor.subject)
                raise AccessDenied("Decision is not authorized.") from exc
        else:
            case = self.store.get(case_id)
            if (
                case.status == "pending"
                and self.store.get_current_proposal(str(case_id)).decision_handle_digest is None
            ):
                try:
                    self.policy.authorize_decision(actor, case)
                except AccessDenied:
                    self.store.audit_authorization_denial(case_id, actor.subject)
                    raise
                await self.host.resume(case_id, actor)
            self.record_bound_decision(
                actor,
                case_id,
                decision,
                proposal_version=proposal_version,
                action=action,
                destination_id=destination_id,
                handle=handle,
                channel=channel,
            )
            await self.host.resume(case_id, actor, decision_command)
        return self.store.get(case_id)
