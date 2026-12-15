from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.api.schemas import CaseStatus

Stage = Literal["authorization", "policy", "proposal", "approval", "effect", "persistence"]
ExecutorId = Literal["triage", "policy", "resolution", "hitl"]
Phase = Literal["start", "resume"]
CaptureStatus = Literal["recording", "complete", "incomplete"]
Action = Literal["partial_refund_10", "replacement_shipment"]


class StudioModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class StudioHistoryItem(StudioModel):
    id: UUID
    status: CaseStatus
    decision: Literal["approved", "rejected"] | None
    created_at: datetime
    updated_at: datetime
    execution_complete: bool
    approval_required: bool | None
    input_summary: str = Field(max_length=160)


class StudioHistoryOutput(StudioModel):
    schema_version: Literal["workflow-history/2"] = "workflow-history/2"
    items: list[StudioHistoryItem]
    next_cursor: str | None


class SafeProposal(StudioModel):
    version: int = Field(ge=1)
    action: Action
    amount: str | None = Field(default=None, max_length=32, pattern=r"^\d{1,18}\.\d{2}$")
    currency: Literal["USD"] | None = None


class VerifiedAction(StudioModel):
    type: Action
    amount: str | None = Field(default=None, max_length=32, pattern=r"^\d{1,18}\.\d{2}$")
    currency: Literal["USD"] | None = None
    quantity: Literal[1] | None = None


class LatestOutput(StudioModel):
    state: Literal["proposed", "awaiting_review", "applied", "rejected", "failed", "unavailable"]
    proposal: SafeProposal | None
    verified_actions: list[VerifiedAction]
    failure_code: (
        Literal[
            "policy_evidence_missing",
            "policy_evidence_invalid",
            "policy_evidence_conflict",
            "action_failed",
            "workflow_failed",
        ]
        | None
    )


class DecisionAvailability(StudioModel):
    allowed: bool
    reason: Literal[
        "eligible",
        "not_pending",
        "approval_not_required",
        "not_authorized",
        "proposal_unavailable",
        "proposal_binding_invalid",
        "proposal_expired",
        "binding_unavailable",
    ]


class DecisionAvailabilityV2(DecisionAvailability):
    allowed_decisions: Annotated[list[Literal["approved", "rejected"]], Field(max_length=2)]

    @model_validator(mode="after")
    def consistent_decisions(self):
        if (
            self.allowed != bool(self.allowed_decisions)
            or self.allowed != (self.reason == "eligible")
            or len(self.allowed_decisions) != len(set(self.allowed_decisions))
        ):
            raise ValueError("The decision availability is inconsistent.")
        return self


class StudioViewOutput(StudioModel):
    schema_version: Literal["workflow-studio/1"] = "workflow-studio/1"
    case_id: UUID
    approval_required: bool | None
    latest_output: LatestOutput
    decision_availability: DecisionAvailability


class StudioViewOutputV2(StudioViewOutput):
    schema_version: Literal["workflow-studio/2"] = "workflow-studio/2"
    decision_availability: DecisionAvailabilityV2


class StepEvent(StudioModel):
    event_id: UUID
    stage_instance_id: UUID
    invocation_id: UUID
    phase: Phase
    stage: Stage
    state: Literal["started", "succeeded", "failed"]
    created_at: datetime
    trace_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    span_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{16}$")
    error_type: str | None = Field(
        default=None, max_length=128, pattern=r"^[A-Za-z_][A-Za-z0-9_.]{0,127}$"
    )

    @field_validator("created_at")
    @classmethod
    def aware_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("A timezone-aware observation timestamp is required.")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def valid_details(self):
        if (self.trace_id is None) != (self.span_id is None):
            raise ValueError("Trace and span identifiers must be supplied together.")
        if self.trace_id == "0" * 32 or self.span_id == "0" * 16:
            raise ValueError("Trace identifiers must be real, nonzero identifiers.")
        if self.error_type is not None and self.state != "failed":
            raise ValueError("Only failed events may include an error type.")
        return self


class ExecutorObservation(StepEvent):
    kind: Literal["executor"]
    stage: ExecutorId


class ObservationBatch(StudioModel):
    schema_version: Literal["workflow-step-batch/1"] = "workflow-step-batch/1"
    batch_id: UUID
    conversation_id: str = Field(min_length=1, max_length=512)
    channel: Literal["foundry-responses"] = "foundry-responses"
    invocation_id: UUID
    phase: Phase
    capture_status: CaptureStatus
    events: Annotated[list[StepEvent], Field(max_length=64)]

    @model_validator(mode="after")
    def bound_events(self):
        if any(
            event.invocation_id != self.invocation_id or event.phase != self.phase
            for event in self.events
        ):
            raise ValueError("Events must belong to the batch invocation and phase.")
        if len({event.event_id for event in self.events}) != len(self.events):
            raise ValueError("Event identifiers must be unique within the frozen batch.")
        return self


class ObservationBatchV2(ObservationBatch):
    schema_version: Literal["workflow-step-batch/2"] = "workflow-step-batch/2"
    events: Annotated[list[StepEvent | ExecutorObservation], Field(max_length=64)]


class ObservationReceipt(StudioModel):
    schema_version: Literal["workflow-step-receipt/1"] = "workflow-step-receipt/1"
    batch_id: UUID
    accepted: int


class StepsOutput(StudioModel):
    schema_version: Literal["workflow-steps/1"] = "workflow-steps/1"
    items: list[StepEvent]
    next_cursor: str | None
    completeness: Literal["complete", "incomplete", "legacy_lifecycle_only"]


class CaseCreatedEventData(StudioModel):
    status: Literal["created"] = "created"
    execution_complete: Literal[False] = False


class CaseStatusEventData(StudioModel):
    status: CaseStatus
    execution_complete: bool
    failure_code: (
        Literal[
            "policy_evidence_missing",
            "policy_evidence_invalid",
            "policy_evidence_conflict",
            "action_failed",
            "workflow_failed",
        ]
        | None
    )


class DecisionEventData(StudioModel):
    decision: Literal["approved", "rejected"]


class DecisionDeniedEventData(StudioModel):
    operation: Literal["decision"] = "decision"
    reason: Literal["authorization_denied"] = "authorization_denied"


class EffectEventData(StudioModel):
    status: Literal["claimed", "unknown", "verified"]
    action: Action
    proposal_version: int = Field(ge=1)


class StepObservedEventData(StudioModel):
    phase: Phase
    stage: Stage
    state: Literal["started", "succeeded", "failed"]
    invocation_id: UUID
    stage_instance_id: UUID
    observed_at: datetime

    @field_validator("observed_at")
    @classmethod
    def aware_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("A timezone-aware observation timestamp is required.")
        return value.astimezone(timezone.utc)


class ExecutorObservedEventData(StudioModel):
    executor_id: ExecutorId
    phase: Phase
    state: Literal["started", "succeeded", "failed"]
    invocation_id: UUID
    executor_instance_id: UUID
    observed_at: datetime
    provenance: Literal["executor_callback"] = "executor_callback"

    @field_validator("observed_at")
    @classmethod
    def aware_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("A timezone-aware observation timestamp is required.")
        return value.astimezone(timezone.utc)


class ToolObservedEventData(StudioModel):
    tool: Literal["get_order_summary", "get_payment_summary"] | None
    state: Literal["requested", "allowed", "denied", "started", "succeeded", "failed", "no-call"]
    correlation_id: UUID
    reason: (
        Literal[
            "not_authorized",
            "policy_unavailable",
            "tool_unavailable",
            "execution_error",
            "timeout",
        ]
        | None
    ) = None
    policy_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def valid_observation(self):
        if self.correlation_id.version != 4:
            raise ValueError("An opaque UUIDv4 correlation identifier is required.")
        if self.state == "no-call" and self.tool is not None:
            raise ValueError("A no-call observation cannot name a tool.")
        if self.tool is None and self.state not in ("no-call", "denied", "failed"):
            raise ValueError("This observation requires a tool.")
        valid_reasons = {
            "denied": {"not_authorized", "policy_unavailable"},
            "failed": {"tool_unavailable", "execution_error", "timeout"},
        }
        if self.reason is not None and self.reason not in valid_reasons.get(self.state, set()):
            raise ValueError("The reason does not match the observation state.")
        if self.tool is None and self.state in ("denied", "failed") and self.reason is None:
            raise ValueError("A turn-level denial or failure requires a reason.")
        if self.policy_digest is not None and self.state not in ("allowed", "denied"):
            raise ValueError("A policy digest is only valid for a policy decision.")
        if self.policy_digest is not None and self.tool is None:
            raise ValueError("A policy digest requires a tool decision.")
        return self


EventData = (
    CaseCreatedEventData
    | CaseStatusEventData
    | DecisionEventData
    | EffectEventData
    | StepObservedEventData
)
EventDataV2 = (
    CaseCreatedEventData
    | CaseStatusEventData
    | DecisionEventData
    | DecisionDeniedEventData
    | EffectEventData
    | StepObservedEventData
    | ExecutorObservedEventData
)
EventType = Literal[
    "case.created", "case.status", "decision.recorded", "effect.status", "step.observed"
]
EventTypeV2 = EventType | Literal["executor.observed", "decision.denied"]
EventDataV3 = EventDataV2 | ToolObservedEventData
EventTypeV3 = EventTypeV2 | Literal["tool.observed"]
EVENT_DATA_TYPES = {
    "case.created": CaseCreatedEventData,
    "case.status": CaseStatusEventData,
    "decision.recorded": DecisionEventData,
    "effect.status": EffectEventData,
    "step.observed": StepObservedEventData,
}
EVENT_DATA_TYPES_V2 = {
    **EVENT_DATA_TYPES,
    "executor.observed": ExecutorObservedEventData,
    "decision.denied": DecisionDeniedEventData,
}
EVENT_DATA_TYPES_V3 = {**EVENT_DATA_TYPES_V2, "tool.observed": ToolObservedEventData}


class WorkflowEvent(StudioModel):
    schema_version: Literal["workflow-event/1"] = "workflow-event/1"
    case_id: UUID
    event_id: UUID
    cursor: str = Field(min_length=1, max_length=128)
    type: EventType
    recorded_at: datetime
    data: EventData

    @model_validator(mode="after")
    def matching_type(self):
        data_types = {
            "workflow-event/1": EVENT_DATA_TYPES,
            "workflow-event/2": EVENT_DATA_TYPES_V2,
            "workflow-event/3": EVENT_DATA_TYPES_V3,
        }[self.schema_version]
        if type(self.data) is not data_types[self.type]:
            raise ValueError("The workflow event data does not match its type.")
        return self


class WorkflowEventV2(WorkflowEvent):
    schema_version: Literal["workflow-event/2"] = "workflow-event/2"
    type: EventTypeV2
    data: EventDataV2


class WorkflowEventV3(WorkflowEvent):
    schema_version: Literal["workflow-event/3"] = "workflow-event/3"
    type: EventTypeV3
    data: EventDataV3


class WorkflowEventsOutput(StudioModel):
    schema_version: Literal["workflow-events/1"] = "workflow-events/1"
    case_id: UUID
    items: list[WorkflowEvent]
    next_cursor: str | None
    has_more: bool
    history_coverage: Literal["since_enabled", "legacy"]
    step_completeness: Literal["complete", "incomplete", "legacy_lifecycle_only"]


class WorkflowEventsOutputV2(WorkflowEventsOutput):
    schema_version: Literal["workflow-events/2"] = "workflow-events/2"
    items: list[WorkflowEventV2]


class WorkflowEventsOutputV3(WorkflowEventsOutput):
    schema_version: Literal["workflow-events/3"] = "workflow-events/3"
    items: list[WorkflowEventV3]
