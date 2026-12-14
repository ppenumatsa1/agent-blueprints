from __future__ import annotations

import asyncio
import hashlib
import hmac
import importlib
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Protocol
from uuid import NAMESPACE_URL, UUID, uuid5

from agent_framework import (
    Executor,
    InMemoryCheckpointStorage,
    WorkflowBuilder,
    WorkflowContext,
    handler,
)

if TYPE_CHECKING:
    from agent_framework import WorkflowCheckpoint


FOUNDRY_RESPONSES_CHANNEL = "foundry-responses"


def _approval_request_id(
    case_id: UUID,
    caller: "CallerContext",
    conversation_id: str,
) -> str:
    identity = json.dumps(
        [
            "order-resolution-hosted-approval-v1",
            str(case_id),
            caller.user_id,
            caller.session_id,
            conversation_id,
            FOUNDRY_RESPONSES_CHANNEL,
        ],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return str(uuid5(NAMESPACE_URL, identity))


@dataclass(frozen=True)
class CallerContext:
    """Opaque platform identity supplied by AgentServer protocol 2.0.0.

    These identifiers correlate an invocation; they do not establish human authority.
    """

    user_id: str
    session_id: str
    call_id: str

    def __post_init__(self) -> None:
        for value, label in (
            (self.user_id, "Foundry user"),
            (self.session_id, "Foundry session"),
            (self.call_id, "Foundry call"),
        ):
            if not isinstance(value, str) or not value.strip() or len(value) > 512:
                raise PermissionError(f"{label} identity is required.")


class HostedIdentityBindings(Protocol):
    """Resolve human authority from an application-prebound conversation."""

    def resolve_start_principal(
        self,
        *,
        case_id: UUID,
        caller: CallerContext,
        conversation_id: str,
    ) -> Any:
        """Verify a pre-established owner binding and return its principal."""
        ...

    def authorize_resume(
        self,
        *,
        case_id: UUID,
        caller: CallerContext,
        conversation_id: str,
        channel: str,
    ) -> Any:
        """Verify a pre-established reviewer binding and return its principal."""
        ...


class HostedApplication(Protocol):
    @property
    def checkpoint_types(self) -> tuple[str, ...]: ...

    def build_workflow(self, caller: CallerContext, conversation_id: str) -> Any: ...

    def build_review_workflow(self, caller: CallerContext) -> Any: ...

    def authorize_start(
        self,
        caller: CallerContext,
        conversation_id: str,
        case_id: UUID,
    ) -> dict[str, Any]: ...

    def authorize_resume(
        self,
        caller: CallerContext,
        conversation_id: str,
        request_id: str,
        value: Any,
    ) -> Any: ...

    def publish_checkpoint_approval(
        self, caller: CallerContext, checkpoint: WorkflowCheckpoint
    ) -> None: ...

    def prewarm(self) -> None: ...


class HostedBusinessStore(Protocol):
    """Application-owned business lifecycle correlated to hosted workflow state."""

    def get(self, case_id: UUID) -> Any: ...

    def commit_resolution(self, case_id: UUID, candidate: dict[str, Any]) -> Any: ...

    def prepare_hosted_approval(
        self,
        case_id: UUID,
        candidate_request_id: str,
        *,
        channel: str,
    ) -> Any: ...

    def prepare_checkpoint_approval(
        self, case_id: UUID, request_id: str, checkpoint_id: str, payload: str
    ) -> None: ...

    def get_current_proposal(self, case_id: str) -> Any: ...

    def claim_hosted_decision(self, decision: Any) -> Any: ...

    def apply_automatic(self, case_id: UUID, action: Any) -> None: ...

    def apply_once(self, case_id: UUID, approved: bool, action: Any) -> None: ...

    def finish_hosted(self, case_id: UUID) -> None: ...


class _HostedDecisionStore:
    def __init__(self, store: HostedBusinessStore) -> None:
        self._store = store

    def get_current_proposal(self, case_id: str) -> Any:
        return self._store.get_current_proposal(case_id)

    def claim_decision(self, decision: Any) -> Any:
        return self._store.claim_hosted_decision(decision)


class _HostedWorkflowStore:
    hosted = True

    def __init__(
        self,
        store: HostedBusinessStore,
        caller: CallerContext,
        conversation_id: str,
        *,
        native_resume_review_enabled: bool = False,
    ) -> None:
        self._store = store
        self._caller = caller
        self._conversation_id = conversation_id
        self._native_resume_review_enabled = native_resume_review_enabled

    def _bound(self, binding_kind: str) -> HostedBusinessStore:
        return _bound_store(
            self._store,
            self._caller,
            self._conversation_id,
            binding_kind,
        )

    def get(self, case_id: UUID) -> Any:
        return self._bound("owner").get(case_id)

    def get_for_decision(self, case_id: UUID) -> Any:
        return self._bound("decision").get(case_id)

    def get_current_proposal(self, case_id: str) -> Any:
        return self._bound("decision").get_current_proposal(case_id)

    def commit_resolution(self, case_id: UUID, candidate: dict[str, Any], *, hosted: bool) -> Any:
        if hosted is not True:
            raise PermissionError("The hosted workflow requires its owner binding.")
        return self._bound("owner").commit_resolution(case_id, candidate)

    def prepare_workflow_approval(self, case_id: UUID, request_id: str) -> None:
        from app.order_resolution.approval_policy import DELEGATED_APPROVAL_PREFIX

        if request_id.startswith(DELEGATED_APPROVAL_PREFIX):
            if not self._native_resume_review_enabled:
                raise PermissionError("Hosted review checkpoints are disabled.")
            # The scoped checkpoint provider publishes this request after request_info.
            return
        store = self._bound("owner")
        case = store.get(case_id)
        _validate_case_identity(case, case_id)
        proposal = store.prepare_hosted_approval(
            case_id,
            request_id,
            channel=FOUNDRY_RESPONSES_CHANNEL,
        )
        _validate_case_proposal(case, proposal)
        expected_digest = hashlib.sha256(request_id.encode("utf-8")).hexdigest()
        if (
            not hmac.compare_digest(
                getattr(proposal, "decision_handle_digest", "") or "",
                expected_digest,
            )
            or getattr(proposal, "decision_channel", None) != FOUNDRY_RESPONSES_CHANNEL
        ):
            raise RuntimeError(
                "The hosted business store did not bind the native request identity."
            )

    def apply_automatic(self, case_id: UUID, action: Any) -> None:
        from app.order_resolution.observability import workflow_business_stage

        store = self._bound("owner")
        store.apply_automatic(case_id, action)
        with workflow_business_stage(
            "persistence",
            case_id=case_id,
            conversation_id=self._conversation_id,
            outcome="automatic",
        ):
            store.finish_hosted(case_id)

    def apply_once(self, case_id: UUID, approved: bool, action: Any) -> None:
        from app.order_resolution.observability import workflow_business_stage

        store = self._bound("decision")
        store.apply_once(case_id, approved, action)
        with workflow_business_stage(
            "persistence",
            case_id=case_id,
            conversation_id=self._conversation_id,
            outcome="approved" if approved else "rejected",
        ):
            store.finish_hosted(case_id)


def _bound_store(
    store: HostedBusinessStore,
    caller: CallerContext,
    conversation_id: str,
    binding_kind: str,
) -> HostedBusinessStore:
    factory = getattr(store, "for_binding", None)
    if callable(factory):
        return factory(caller, conversation_id, binding_kind)
    return store


def _require_application_principal(value: Any) -> Any:
    from app.domain.models import Principal

    if not isinstance(value, Principal):
        raise TypeError("The hosted identity resolver must return an application Principal.")
    if any(
        not isinstance(item, str) or not item.strip() or len(item) > 256
        for item in (value.tenant_id, value.subject)
    ) or any(
        not isinstance(items, frozenset)
        or any(not isinstance(item, str) or not item.strip() for item in items)
        for items in (value.scopes, value.roles)
    ):
        raise PermissionError("The bound application principal is invalid.")
    return value


def _validate_approval_policy(record: Any) -> None:
    def field(name: str) -> Any:
        return record.get(name) if isinstance(record, dict) else getattr(record, name, None)

    mode = field("approval_mode")
    version = field("approval_policy_version")
    reviewer = field("reviewer_id")
    if (
        mode not in ("assigned_reviewer", "app_users")
        or type(version) is not int
        or version != 1
        or (mode == "assigned_reviewer" and reviewer is None)
        or (mode == "app_users" and reviewer is not None)
        or (reviewer is not None and (not isinstance(reviewer, str) or not reviewer.strip()))
    ):
        raise PermissionError("The persisted approval policy is invalid.")


def _validate_case_identity(case: Any, case_id: UUID) -> None:
    _validate_approval_policy(case)
    if getattr(case, "id", None) != case_id or any(
        not isinstance(value, str) or not value.strip()
        for value in (getattr(case, "tenant_id", None), getattr(case, "owner_id", None))
    ):
        raise PermissionError("The persisted case identity is invalid.")


def _validate_case_proposal(case: Any, proposal: Any) -> None:
    _validate_approval_policy(case)
    _validate_approval_policy(proposal)
    if getattr(proposal, "case_id", None) != str(case.id) or any(
        getattr(case, name, None) != getattr(proposal, name, None)
        for name in (
            "tenant_id",
            "owner_id",
            "reviewer_id",
            "approval_mode",
            "approval_policy_version",
        )
    ):
        raise PermissionError("The case and proposal approval bindings do not match.")


def _validate_hosted_decision(record: Any, command: Any, principal: Any) -> None:
    decision = getattr(command.decision, "value", command.decision)
    observed_decision = getattr(
        getattr(record, "decision", None),
        "value",
        getattr(record, "decision", None),
    )
    expected = (
        command.case_id,
        command.proposal_version,
        command.action,
        command.destination_id,
        decision,
        principal.subject,
        principal.tenant_id,
        command.scope,
        command.channel,
    )
    observed = (
        getattr(record, "case_id", None),
        getattr(record, "proposal_version", None),
        getattr(record, "action", None),
        getattr(record, "destination_id", None),
        observed_decision,
        getattr(record, "actor_id", None),
        getattr(record, "tenant_id", None),
        getattr(record, "scope", None),
        getattr(record, "channel", None),
    )
    if observed != expected:
        raise RuntimeError("The hosted decision acknowledgment is not authoritative.")


class GeneratedOrderResolutionApplication:
    """Bind the native workflow to authorization and the protected business API."""

    def __init__(
        self,
        *,
        store: HostedBusinessStore,
        action: Any,
        policy: Any,
        identity_bindings: HostedIdentityBindings,
        workflow_factory: Any,
        protected_self_decision_enabled: bool = False,
        native_resume_review_enabled: bool = False,
    ) -> None:
        self._store = store
        self._action = action
        self._policy = policy
        self._identity_bindings = identity_bindings
        self._workflow_factory = workflow_factory
        self._protected_self_decision_enabled = protected_self_decision_enabled
        self._native_resume_review_enabled = native_resume_review_enabled

    @property
    def checkpoint_types(self) -> tuple[str, ...]:
        return ("app.order_resolution.workflow:OrderResolutionDecision",)

    def prewarm(self) -> None:
        prewarm = getattr(self._store, "prewarm", None)
        if callable(prewarm):
            prewarm()

    def build_workflow(self, caller: CallerContext, conversation_id: str) -> Any:
        if not conversation_id:
            raise PermissionError("A Foundry conversation binding is required.")
        return self._build_resolution_workflow(
            _HostedWorkflowStore(
                self._store,
                caller,
                conversation_id,
                native_resume_review_enabled=self._native_resume_review_enabled,
            ),
            caller,
            conversation_id,
        )

    def _build_resolution_workflow(
        self, store: Any, caller: CallerContext, conversation_id: str
    ) -> Any:
        options = {}
        if (
            os.environ.get("ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED") == "true"
            or "TOOLBOX_ENDPOINT" in os.environ
        ):
            from .tools import HostedToolStage

            options["tool_stage"] = HostedToolStage(
                self._store,
                caller,
                conversation_id,
                use_bound_order_read=self._native_resume_review_enabled,
            )
        return self._workflow_factory(store, self._action, None, **options)

    def build_review_workflow(self, caller: CallerContext) -> Any:
        if not self._native_resume_review_enabled:
            raise PermissionError("Hosted review checkpoints are disabled.")
        return WorkflowBuilder(
            name="order-resolution-fresh-review",
            start_executor=_ReviewExecutor(self, caller),
        ).build()

    async def execute_review(
        self, caller: CallerContext, command: dict[str, Any]
    ) -> dict[str, str]:
        from app.order_resolution.approval_policy import DELEGATED_APPROVAL_PREFIX
        from app.order_resolution.observability import workflow_business_stage
        from app.order_resolution.workflow import OrderResolutionDecision

        from .business import HttpHostedBusinessStore
        from .checkpoint_resume import resume_pending_checkpoint
        from .observations import bind_invocation, finish_invocation
        from .tools import verify_delegated_review

        decision = OrderResolutionDecision.model_validate(command)
        conversation_id = decision.conversation_id
        if (
            not self._native_resume_review_enabled
            or not isinstance(self._store, HttpHostedBusinessStore)
            or decision.channel != FOUNDRY_RESPONSES_CHANNEL
            or not decision.handle.startswith(DELEGATED_APPROVAL_PREFIX)
            or conversation_id is None
            or not conversation_id.strip()
            or decision.session_id is not None
        ):
            raise PermissionError("A bound fresh hosted review is required.")
        bind_invocation(self._store, decision.case_id, conversation_id, "resume")
        try:
            with workflow_business_stage(
                "authorization",
                case_id=decision.case_id,
                conversation_id=conversation_id,
                outcome=decision.decision,
                proposal_version=decision.proposal_version,
            ):
                await verify_delegated_review(caller, decision)
            store = self._store.for_review(caller, decision)
            checkpoint = await asyncio.to_thread(store.claim_checkpoint)
            storage = InMemoryCheckpointStorage()
            await storage.save(checkpoint)
            workflow = self._build_resolution_workflow(store, caller, conversation_id)
            outputs = [
                event.data
                async for event in resume_pending_checkpoint(
                    workflow, storage, checkpoint_id=checkpoint.checkpoint_id, decision=decision
                )
                if event.type == "output"
            ]
            expected = {"case_id": str(decision.case_id), "decision": decision.decision}
            if outputs != [expected]:
                raise RuntimeError("The restored review did not yield the expected outcome.")
            return expected
        except BaseException as exc:
            finish_invocation(exc)
            raise

    def authorize_start(
        self,
        caller: CallerContext,
        conversation_id: str,
        case_id: UUID,
    ) -> dict[str, Any]:
        from app.order_resolution.approval_policy import DELEGATED_APPROVAL_PREFIX
        from app.order_resolution.observability import (
            capture_trace_link,
            workflow_business_stage,
        )
        from .observations import bind_invocation, finish_invocation, flush_invocation

        bind_invocation(self._store, case_id, conversation_id, "start")

        try:
            with workflow_business_stage(
                "authorization",
                case_id=case_id,
                conversation_id=conversation_id,
            ):
                principal = _require_application_principal(
                    self._identity_bindings.resolve_start_principal(
                        case_id=case_id,
                        caller=caller,
                        conversation_id=conversation_id,
                    )
                )
                store = _bound_store(self._store, caller, conversation_id, "owner")
                case = store.get(case_id)
                _validate_case_identity(case, case_id)
                self._policy.authorize_read(principal, case)
            if case.status not in ("created", "pending"):
                raise ValueError("The case is not eligible for a new hosted workflow run.")
            request_id = _approval_request_id(case_id, caller, conversation_id)
            delegated_request_id = f"{DELEGATED_APPROVAL_PREFIX}{request_id}"
            if self._native_resume_review_enabled and (
                (
                    case.status == "created"
                    and case.payload.get("summary_intent") in ("order_summary", "payment_summary")
                )
                or (case.status == "pending" and case.request_id == delegated_request_id)
            ):
                request_id = delegated_request_id
            if case.status == "pending" and case.request_id != request_id:
                raise ValueError("The pending approval belongs to a different workflow request.")
            workflow_input: dict[str, Any] = {
                "case_id": str(case_id),
                "conversation_id": conversation_id,
                "request_id": request_id,
            }
            trace_link = capture_trace_link()
            if trace_link is not None:
                workflow_input["trace_link"] = trace_link
            flush_invocation()
            return workflow_input
        except BaseException as exc:
            finish_invocation(exc)
            raise

    def publish_checkpoint_approval(
        self, caller: CallerContext, checkpoint: WorkflowCheckpoint
    ) -> None:
        from agent_framework import WorkflowCheckpointException

        from app.order_resolution.approval_policy import DELEGATED_APPROVAL_PREFIX
        from app.order_resolution.checkpoint_codec import (
            MAX_CHECKPOINT_BYTES,
            encode_checkpoint,
            waiting_approval,
        )

        if not self._native_resume_review_enabled:
            raise PermissionError("Hosted review checkpoints are disabled.")
        case_id, conversation_id, request_id = waiting_approval(checkpoint)
        expected = DELEGATED_APPROVAL_PREFIX + _approval_request_id(
            case_id, caller, conversation_id
        )
        if request_id != expected:
            raise PermissionError("The approval checkpoint belongs to a different hosted binding.")
        payload = encode_checkpoint(checkpoint)
        if len(payload.encode("utf-8")) > MAX_CHECKPOINT_BYTES:
            raise WorkflowCheckpointException("The hosted checkpoint exceeds its size limit.")
        _bound_store(self._store, caller, conversation_id, "owner").prepare_checkpoint_approval(
            case_id, request_id, checkpoint.checkpoint_id, payload
        )

    def authorize_resume(
        self,
        caller: CallerContext,
        conversation_id: str,
        request_id: str,
        value: Any,
    ) -> Any:
        from app.order_resolution.durability import (
            Actor,
            Decision,
            DecisionCommand,
            record_decision,
        )
        from app.order_resolution.workflow import OrderResolutionDecision
        from app.order_resolution.observability import workflow_business_stage
        from .observations import bind_invocation, finish_invocation, flush_invocation

        response = (
            value
            if isinstance(value, OrderResolutionDecision)
            else OrderResolutionDecision.model_validate(value)
        )
        bind_invocation(self._store, response.case_id, conversation_id, "resume")
        try:
            if response.handle != request_id:
                raise PermissionError(
                    "The approval handle does not match the pending workflow request."
                )
            if response.channel != FOUNDRY_RESPONSES_CHANNEL:
                raise PermissionError("Cross-channel workflow resume is not authorized.")
            if response.conversation_id != conversation_id or (
                response.session_id is not None and response.session_id != caller.session_id
            ):
                raise PermissionError(
                    "The workflow resume binding does not match this conversation."
                )

            with workflow_business_stage(
                "authorization",
                case_id=response.case_id,
                conversation_id=conversation_id,
                outcome=response.decision,
            ):
                principal = _require_application_principal(
                    self._identity_bindings.authorize_resume(
                        case_id=response.case_id,
                        caller=caller,
                        conversation_id=conversation_id,
                        channel=response.channel,
                    )
                )
                store = _bound_store(self._store, caller, conversation_id, "decision")
                case = store.get(response.case_id)
                _validate_case_identity(case, response.case_id)
                from .business import _BoundBusinessStore

                # Only the authenticated API callback can decide a protected self-review.
                if not (
                    self._protected_self_decision_enabled
                    and type(store) is _BoundBusinessStore
                    and case.approval_mode == "assigned_reviewer"
                    and case.owner_id == case.reviewer_id == principal.subject
                    and case.tenant_id == principal.tenant_id
                ):
                    self._policy.authorize_decision(principal, case)
                proposal = store.get_current_proposal(str(response.case_id))
                _validate_case_proposal(case, proposal)
                if proposal.proposal_version != response.proposal_version:
                    raise PermissionError("The decision proposal version does not match.")
            command = DecisionCommand(
                case_id=str(response.case_id),
                proposal_version=response.proposal_version,
                action=response.action,
                destination_id=response.destination_id,
                handle=response.handle,
                decision=Decision(response.decision),
                scope="workflow.approve",
                channel=response.channel,
            )
            with workflow_business_stage(
                "approval",
                case_id=response.case_id,
                conversation_id=conversation_id,
                outcome=response.decision,
                proposal_version=response.proposal_version,
            ):
                record_hosted_decision = getattr(store, "record_hosted_decision", None)
                if callable(record_hosted_decision):
                    decision = record_hosted_decision(command)
                    _validate_hosted_decision(decision, command, principal)
                else:
                    record_decision(
                        _HostedDecisionStore(store),
                        proposal,
                        Actor(
                            principal.tenant_id,
                            principal.subject,
                            principal.scopes,
                            principal.roles,
                        ),
                        command,
                        now=datetime.now(timezone.utc),
                    )
            flush_invocation()
            return response
        except BaseException as exc:
            finish_invocation(exc)
            raise


class _ReviewExecutor(Executor):
    def __init__(self, application: GeneratedOrderResolutionApplication, caller: CallerContext):
        super().__init__(id="fresh-review")
        self._application = application
        self._caller = caller

    @handler
    async def review(
        self, command: dict[str, Any], ctx: WorkflowContext[None, dict[str, str]]
    ) -> None:
        await ctx.yield_output(await self._application.execute_review(self._caller, command))


def _load_factory(specification: str) -> Any:
    module_name, separator, factory_name = specification.partition(":")
    if not module_name or not separator or not factory_name:
        raise ValueError("A factory must use module:function syntax.")
    factory = getattr(importlib.import_module(module_name), factory_name)
    return factory()


def build_generated_application() -> GeneratedOrderResolutionApplication:
    """Compose the generated app without attaching the local checkpoint host.

    This hosted factory always selects the new topology; it cannot route an
    approval-only checkpoint to the local legacy builder. Before routing traffic,
    require a verified drain of old hosted conversations and their pending,
    in-flight, or ambiguous work, unless authoritative per-conversation version
    routing is implemented. No automatic drain or cutover gate is provided here.
    """

    from app.order_resolution.approval_policy import OrderResolutionAccessPolicy
    from app.order_resolution.poc import poc_self_decision_enabled
    from app.order_resolution.workflow import build_order_resolution_workflow

    from .business import HttpHostedBusinessStore

    native_resume_review = os.environ.get("ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED") == "true"
    if native_resume_review:
        from .tools import _toolbox_endpoint

        if (
            os.environ.get("ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED") != "true"
            or not _toolbox_endpoint()
        ):
            raise ValueError("Hosted review requires the bound order read and native Toolbox.")
    store = HttpHostedBusinessStore.from_environment()
    return GeneratedOrderResolutionApplication(
        store=store,
        action=object(),
        policy=OrderResolutionAccessPolicy(),
        identity_bindings=store,
        workflow_factory=build_order_resolution_workflow,
        protected_self_decision_enabled=poc_self_decision_enabled(),
        native_resume_review_enabled=native_resume_review,
    )


def load_application() -> HostedApplication:
    specification = os.environ.get(
        "ORDER_RESOLUTION_HOSTED_APPLICATION",
        "order_resolution_hosted.application:build_generated_application",
    )
    application = _load_factory(specification)
    for member in (
        "build_workflow",
        "authorize_start",
        "authorize_resume",
        "checkpoint_types",
    ):
        if not hasattr(application, member):
            raise TypeError(f"The hosted application is missing {member}.")
    return application
