from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.api.schemas import CaseStatus

Stage = Literal["authorization", "policy", "proposal", "approval", "effect", "persistence"]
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


class StudioViewOutput(StudioModel):
    schema_version: Literal["workflow-studio/1"] = "workflow-studio/1"
    case_id: UUID
    approval_required: bool | None
    latest_output: LatestOutput
    decision_availability: DecisionAvailability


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


class ObservationReceipt(StudioModel):
    schema_version: Literal["workflow-step-receipt/1"] = "workflow-step-receipt/1"
    batch_id: UUID
    accepted: int


class StepsOutput(StudioModel):
    schema_version: Literal["workflow-steps/1"] = "workflow-steps/1"
    items: list[StepEvent]
    next_cursor: str | None
    completeness: Literal["complete", "incomplete", "legacy_lifecycle_only"]
