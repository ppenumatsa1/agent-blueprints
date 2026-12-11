import hashlib
import json
import os
from datetime import datetime
from typing import Annotated, Any, Callable, Literal, TypeVar
from uuid import UUID

from agent_framework import WorkflowCheckpointException
from fastapi import APIRouter, Depends, Header, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.dependencies import current_service_identity, workflow_service
from app.api.studio_schemas import (
    ObservationBatch,
    ObservationBatchV2,
    ObservationReceipt,
)
from app.domain.errors import AccessDenied, HostedWorkflowError, InvalidInput
from app.domain.models import Principal
from app.infrastructure.identity import AuthenticatedRequest
from app.order_resolution.action import RecordOrderResolutionAction
from app.order_resolution.checkpoint_codec import (
    MAX_CHECKPOINT_BYTES,
    decode_checkpoint,
    encode_checkpoint,
    waiting_approval,
)
from app.order_resolution.durability import Decision, DecisionCommand, DecisionRecord, Proposal
from app.order_resolution.persistence import (
    HOSTED_CHANNEL,
    HostedPendingCheckpoint,
    OrderResolutionStore,
)
from app.order_resolution.service import OrderResolutionService
from app.usecases.service import WorkflowService

router = APIRouter(tags=["hosted-service"])
ResultT = TypeVar("ResultT")


@router.post("/cases/{case_id}/observations", response_model=ObservationReceipt)
def append_observations(
    case_id: UUID,
    body: ObservationBatch | ObservationBatchV2,
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> ObservationReceipt:
    accepted = _store(service).append_observations(case_id, body)
    return ObservationReceipt(batch_id=body.batch_id, accepted=accepted)


class BindingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform_user_id: str = Field(min_length=1, max_length=512)
    platform_session_id: str = Field(min_length=1, max_length=512)
    platform_call_id: str = Field(min_length=1, max_length=512)
    conversation_id: str = Field(min_length=1, max_length=512)
    channel: Literal["foundry-responses"] = HOSTED_CHANNEL


class BoundReadInput(BindingInput):
    binding_kind: Literal["owner", "decision"]


class ToolReceiptInput(BindingInput):
    tool_name: Literal["get_order_summary", "get_payment_summary"]


class ToolObservationInput(BindingInput):
    observation_id: UUID
    observation: dict[str, Any]


class CommitResolutionInput(BindingInput):
    candidate: dict[str, Any]


class PrepareApprovalInput(BindingInput):
    request_id: str = Field(min_length=1, max_length=512)


class PrepareCheckpointApprovalInput(PrepareApprovalInput):
    checkpoint: str = Field(min_length=1, max_length=MAX_CHECKPOINT_BYTES)


class CheckpointReference(BaseModel):
    checkpoint_id: str


class ReviewCheckpointOutput(CheckpointReference):
    checkpoint: str


class ClaimDecisionInput(BindingInput):
    proposal_version: int = Field(ge=1)
    action: str = Field(min_length=1, max_length=256)
    destination_id: str = Field(min_length=1, max_length=256)
    handle: str = Field(min_length=1, max_length=512)
    decision: Literal["approved", "rejected"]


class ApplyEffectInput(BindingInput):
    mode: Literal["automatic", "approved", "rejected"]


class FinishHostedInput(BindingInput):
    mode: Literal["automatic", "approved", "rejected"]


class PrincipalOutput(BaseModel):
    tenant_id: str
    subject: str
    scopes: list[str]
    roles: list[str]


class HostedCaseOutput(BaseModel):
    id: UUID
    tenant_id: str
    owner_id: str
    reviewer_id: str | None
    approval_mode: Literal["assigned_reviewer", "app_users"]
    approval_policy_version: int
    payload: dict
    status: str
    decision: Literal["approved", "rejected"] | None
    request_id: str | None
    execution_complete: bool
    failure_code: str | None


class ProposalOutput(BaseModel):
    case_id: str
    proposal_version: int
    tenant_id: str
    owner_id: str
    reviewer_id: str | None
    approval_mode: Literal["assigned_reviewer", "app_users"]
    approval_policy_version: int
    input_digest: str
    policy_evidence_digest: str
    policy_version: str
    action: str
    destination_id: str
    approval_required: bool
    reason_codes: list[str]
    decision_handle_digest: str | None
    decision_expires_at: datetime | None
    decision_channel: str | None


class DecisionOutput(BaseModel):
    case_id: str
    proposal_version: int
    action: str
    destination_id: str
    decision: Literal["approved", "rejected"]
    actor_id: str
    tenant_id: str
    scope: str
    channel: str
    decided_at: datetime


class ReviewExecutionOutput(BaseModel):
    case: HostedCaseOutput
    proposal: ProposalOutput


def _service(value: WorkflowService) -> OrderResolutionService:
    if not isinstance(value, OrderResolutionService):
        raise HostedWorkflowError("The Order Resolution hosted service is unavailable.")
    return value


def _store(value: WorkflowService) -> OrderResolutionStore:
    service = _service(value)
    if not isinstance(service.store, OrderResolutionStore):
        raise HostedWorkflowError("The Order Resolution store is unavailable.")
    return service.store


def _principal(principal) -> PrincipalOutput:
    return PrincipalOutput(
        tenant_id=principal.tenant_id,
        subject=principal.subject,
        scopes=sorted(principal.scopes),
        roles=sorted(principal.roles),
    )


def _case(case) -> HostedCaseOutput:
    return HostedCaseOutput(
        id=case.id,
        tenant_id=case.tenant_id,
        owner_id=case.owner_id,
        reviewer_id=case.reviewer_id,
        approval_mode=case.approval_mode,
        approval_policy_version=case.approval_policy_version,
        payload=case.payload,
        status=case.status,
        decision=case.decision,
        request_id=case.request_id,
        execution_complete=case.execution_complete,
        failure_code=case.failure_code,
    )


def _proposal(proposal: Proposal) -> ProposalOutput:
    return ProposalOutput(
        **{
            **proposal.__dict__,
            "reason_codes": list(proposal.reason_codes),
        }
    )


def _decision(decision: DecisionRecord) -> DecisionOutput:
    return DecisionOutput(
        **{
            **decision.__dict__,
            "decision": decision.decision.value,
        }
    )


def _idempotent(
    store: OrderResolutionStore,
    case_id: UUID,
    operation_id: str,
    operation_kind: Literal["start", "resume"],
    operation_label: str,
    body: BaseModel,
    operation: Callable[[], ResultT],
    *,
    invocation_bound: bool = False,
) -> ResultT:
    if (
        not operation_id
        or len(operation_id) > 256
        or not operation_id.startswith(f"case:{case_id}:")
    ):
        raise InvalidInput("The Idempotency-Key must be bounded and case-bound.")
    logical_body = body.model_dump(mode="json")
    if not invocation_bound:
        logical_body.pop("platform_call_id", None)
    request_digest = hashlib.sha256(
        json.dumps(
            {
                "operation": operation_label,
                "body": logical_body,
            },
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()
    store.claim_hosted_operation(
        case_id,
        operation_id,
        operation_kind,
        request_digest,
    )
    result = operation()
    store.update_hosted_operation(
        operation_id,
        request_digest,
        "acknowledged",
        operation_id,
    )
    faults = getattr(store, "acceptance_faults", None)
    if faults is not None and faults.consume_ack_fault(case_id, operation_label):
        raise HostedWorkflowError("Synthetic acceptance acknowledgment loss.")
    return result


def _authorize_binding(
    store: OrderResolutionStore,
    case_id: UUID,
    body: BindingInput,
    binding_kind: Literal["owner", "decision"],
) -> Principal:
    return store.authorize_hosted_binding(
        case_id,
        conversation_id=body.conversation_id,
        channel=body.channel,
        binding_kind=binding_kind,
    )


def _apply_effect(
    store: OrderResolutionStore,
    case_id: UUID,
    mode: Literal["automatic", "approved", "rejected"],
) -> HostedCaseOutput:
    action = RecordOrderResolutionAction().bind(store)
    if mode == "automatic":
        store.apply_automatic(case_id, action)
    else:
        store.apply_once(case_id, mode == "approved", action)
    return _case(store.get(case_id))


def _finish_hosted(
    store: OrderResolutionStore,
    case_id: UUID,
) -> HostedCaseOutput:
    store.finish_hosted(case_id)
    return _case(store.get(case_id))


def _require_review_checkpoints() -> None:
    if os.environ.get("ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED") != "true":
        raise AccessDenied("Hosted review checkpoints are disabled.")


def _review_command(case_id: UUID, body: ClaimDecisionInput) -> DecisionCommand:
    _require_review_checkpoints()
    return DecisionCommand(
        case_id=str(case_id),
        proposal_version=body.proposal_version,
        action=body.action,
        destination_id=body.destination_id,
        handle=body.handle,
        decision=Decision(body.decision),
        scope="workflow.approve",
        channel=body.channel,
    )


def _review_invocation(body: BindingInput) -> dict[str, str]:
    return {
        "conversation_id": body.conversation_id,
        "caller_id": body.platform_user_id,
        "session_id": body.platform_session_id,
        "call_id": body.platform_call_id,
    }


def _authorize_review_execution(
    store: OrderResolutionStore, case_id: UUID, body: ClaimDecisionInput
) -> ReviewExecutionOutput:
    case, proposal = store.authorize_hosted_review_execution(
        case_id, _review_command(case_id, body), **_review_invocation(body)
    )
    return ReviewExecutionOutput(case=_case(case), proposal=_proposal(proposal))


@router.post("/cases/{case_id}/bindings/start", response_model=PrincipalOutput)
def bind_start(
    case_id: UUID,
    body: BindingInput,
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> PrincipalOutput:
    store = _store(service)
    principal = store.resolve_hosted_start_principal(
        case_id,
        conversation_id=body.conversation_id,
        channel=body.channel,
    )
    from app.order_resolution.hosted_tools import HostedToolRepository, enabled

    if enabled():
        HostedToolRepository(store).claim_if_present(case_id, body.model_dump())
    store.record_hosted_platform_binding(
        case_id,
        conversation_id=body.conversation_id,
        caller_id=body.platform_user_id,
        session_id=body.platform_session_id,
    )
    return _principal(principal)


@router.post("/cases/{case_id}/tools/authority")
def tool_authority(
    case_id: UUID,
    body: BindingInput,
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> dict:
    from app.order_resolution.hosted_tools import HostedToolRepository, enabled

    if not enabled():
        raise AccessDenied("Hosted tools are disabled.")
    return HostedToolRepository(_store(service)).authority(case_id, body.model_dump())


@router.post("/cases/{case_id}/tools/receipt")
def tool_receipt(
    case_id: UUID,
    body: ToolReceiptInput,
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> dict:
    from app.order_resolution.hosted_tools import HostedToolRepository, enabled

    if not enabled():
        raise AccessDenied("Hosted tools are disabled.")
    receipt = HostedToolRepository(_store(service)).read(
        case_id, body.model_dump(), body.tool_name, cached_only=True
    )
    return {"receipt": receipt}


@router.post("/cases/{case_id}/tools/observations")
def tool_observation(
    case_id: UUID,
    body: ToolObservationInput,
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> dict:
    from app.api.studio_schemas import ToolObservedEventData
    from app.order_resolution.events import append_tool_observation
    from app.order_resolution.hosted_tools import HostedToolRepository, enabled

    if not enabled():
        raise AccessDenied("Hosted tools are disabled.")
    store = _store(service)
    repository = HostedToolRepository(store)
    observation = ToolObservedEventData.model_validate(body.observation)
    with store.connect() as connection:
        repository._load(connection, case_id, body.model_dump())
        append_tool_observation(connection, case_id, body.observation_id, observation)
    return {"observation_id": str(body.observation_id)}


@router.post("/cases/{case_id}/bindings/resume", response_model=PrincipalOutput)
def bind_resume(
    case_id: UUID,
    body: BindingInput,
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> PrincipalOutput:
    store = _store(service)
    principal = store.authorize_hosted_resume(
        case_id,
        conversation_id=body.conversation_id,
        channel=body.channel,
    )
    store.record_hosted_platform_binding(
        case_id,
        conversation_id=body.conversation_id,
        caller_id=body.platform_user_id,
        session_id=body.platform_session_id,
    )
    return _principal(principal)


@router.post("/cases/{case_id}/read", response_model=HostedCaseOutput)
def read_case(
    case_id: UUID,
    body: BoundReadInput,
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> HostedCaseOutput:
    store = _store(service)
    _authorize_binding(store, case_id, body, body.binding_kind)
    return _case(store.get(case_id))


@router.post("/cases/{case_id}/proposal/read", response_model=ProposalOutput)
def read_proposal(
    case_id: UUID,
    body: BoundReadInput,
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> ProposalOutput:
    store = _store(service)
    _authorize_binding(store, case_id, body, body.binding_kind)
    return _proposal(store.get_current_proposal(str(case_id)))


@router.post("/cases/{case_id}/resolution/commit", response_model=HostedCaseOutput)
def commit_resolution(
    case_id: UUID,
    body: CommitResolutionInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> HostedCaseOutput:
    store = _store(service)
    _authorize_binding(store, case_id, body, "owner")
    return _idempotent(
        store,
        case_id,
        idempotency_key,
        "start",
        "commit-resolution",
        body,
        lambda: _case(
            store.commit_resolution(
                case_id,
                body.candidate,
                hosted=True,
                conversation_id=body.conversation_id,
                channel=body.channel,
            )
        ),
    )


@router.post("/cases/{case_id}/approvals/prepare", response_model=ProposalOutput)
def prepare_approval(
    case_id: UUID,
    body: PrepareApprovalInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> ProposalOutput:
    store = _store(service)
    _authorize_binding(store, case_id, body, "owner")
    return _idempotent(
        store,
        case_id,
        idempotency_key,
        "start",
        "prepare-approval",
        body,
        lambda: _proposal(
            store.prepare_hosted_approval(
                case_id,
                body.request_id,
                channel=body.channel,
            )
        ),
    )


@router.post("/cases/{case_id}/checkpoints/prepare", response_model=CheckpointReference)
def prepare_checkpoint_approval(
    case_id: UUID,
    body: PrepareCheckpointApprovalInput,
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> CheckpointReference:
    _require_review_checkpoints()
    try:
        if len(body.checkpoint.encode("utf-8")) > MAX_CHECKPOINT_BYTES:
            raise InvalidInput("The hosted checkpoint exceeds its size limit.")
        checkpoint = decode_checkpoint(body.checkpoint)
        identity = waiting_approval(checkpoint)
        if (
            not isinstance(checkpoint.checkpoint_id, str)
            or not 1 <= len(checkpoint.checkpoint_id) <= 256
            or not checkpoint.checkpoint_id.strip()
            or any(ord(character) < 32 for character in checkpoint.checkpoint_id)
        ):
            raise InvalidInput("The hosted checkpoint identity is invalid.")
        payload = encode_checkpoint(checkpoint)
        if len(payload.encode("utf-8")) > MAX_CHECKPOINT_BYTES:
            raise InvalidInput("The hosted checkpoint exceeds its size limit.")
    except (WorkflowCheckpointException, UnicodeError) as exc:
        raise InvalidInput("The hosted checkpoint is invalid.") from exc
    if identity != (case_id, body.conversation_id, body.request_id):
        raise AccessDenied("The hosted checkpoint belongs to a different approval.")
    _store(service).prepare_hosted_approval(
        case_id,
        body.request_id,
        channel=body.channel,
        checkpoint=HostedPendingCheckpoint(
            checkpoint_id=checkpoint.checkpoint_id,
            workflow_name=checkpoint.workflow_name,
            payload=payload,
            conversation_id=body.conversation_id,
            caller_id=body.platform_user_id,
            session_id=body.platform_session_id,
        ),
    )
    return CheckpointReference(checkpoint_id=checkpoint.checkpoint_id)


@router.post("/cases/{case_id}/review/claim", response_model=ReviewCheckpointOutput)
def claim_review_checkpoint(
    case_id: UUID,
    body: ClaimDecisionInput,
    response: Response,
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> ReviewCheckpointOutput:
    claim = _store(service).claim_hosted_review_checkpoint(
        case_id, _review_command(case_id, body), **_review_invocation(body)
    )
    response.headers["Cache-Control"] = "no-store"
    return ReviewCheckpointOutput(checkpoint_id=claim.checkpoint_id, checkpoint=claim.payload)


@router.post("/cases/{case_id}/review/read", response_model=ReviewExecutionOutput)
def read_review_execution(
    case_id: UUID,
    body: ClaimDecisionInput,
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> ReviewExecutionOutput:
    return _authorize_review_execution(_store(service), case_id, body)


@router.post("/cases/{case_id}/review/effect", response_model=HostedCaseOutput)
def apply_review_effect(
    case_id: UUID,
    body: ClaimDecisionInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> HostedCaseOutput:
    store = _store(service)
    _authorize_review_execution(store, case_id, body)
    return _idempotent(
        store,
        case_id,
        idempotency_key,
        "resume",
        "apply-review-effect",
        body,
        lambda: _apply_effect(store, case_id, body.decision),
        invocation_bound=True,
    )


@router.post("/cases/{case_id}/review/finish", response_model=HostedCaseOutput)
def finish_review_execution(
    case_id: UUID,
    body: ClaimDecisionInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> HostedCaseOutput:
    store = _store(service)
    _authorize_review_execution(store, case_id, body)
    return _idempotent(
        store,
        case_id,
        idempotency_key,
        "resume",
        "finish-review",
        body,
        lambda: _finish_hosted(store, case_id),
        invocation_bound=True,
    )


@router.post("/cases/{case_id}/decisions/claim", response_model=DecisionOutput)
def claim_decision(
    case_id: UUID,
    body: ClaimDecisionInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    workflow: Annotated[WorkflowService, Depends(workflow_service)],
) -> DecisionOutput:
    service = _service(workflow)
    store = _store(service)
    actor = _authorize_binding(store, case_id, body, "decision")
    return _idempotent(
        store,
        case_id,
        idempotency_key,
        "resume",
        "claim-decision",
        body,
        lambda: _decision(
            service.record_bound_decision(
                actor,
                case_id,
                body.decision,
                proposal_version=body.proposal_version,
                action=body.action,
                destination_id=body.destination_id,
                handle=body.handle,
                channel=body.channel,
                hosted_callback=True,
            )
        ),
    )


@router.post("/cases/{case_id}/effects/apply", response_model=HostedCaseOutput)
def apply_effect(
    case_id: UUID,
    body: ApplyEffectInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> HostedCaseOutput:
    store = _store(service)
    binding_kind = "owner" if body.mode == "automatic" else "decision"
    _authorize_binding(store, case_id, body, binding_kind)
    return _idempotent(
        store,
        case_id,
        idempotency_key,
        "start" if body.mode == "automatic" else "resume",
        "apply-effect",
        body,
        lambda: _apply_effect(store, case_id, body.mode),
    )


@router.post("/cases/{case_id}/finish", response_model=HostedCaseOutput)
def finish_hosted(
    case_id: UUID,
    body: FinishHostedInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    _: Annotated[AuthenticatedRequest, Depends(current_service_identity)],
    service: Annotated[WorkflowService, Depends(workflow_service)],
) -> HostedCaseOutput:
    store = _store(service)
    binding_kind = "owner" if body.mode == "automatic" else "decision"
    _authorize_binding(store, case_id, body, binding_kind)
    return _idempotent(
        store,
        case_id,
        idempotency_key,
        "start" if body.mode == "automatic" else "resume",
        "finish-hosted",
        body,
        lambda: _finish_hosted(store, case_id),
    )
