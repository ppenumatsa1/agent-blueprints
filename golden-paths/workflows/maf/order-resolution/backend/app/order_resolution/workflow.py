from __future__ import annotations

import hashlib
import hmac
import re
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Iterator, Literal, Protocol
from uuid import UUID, uuid4

from agent_framework import (
    CheckpointStorage,
    Executor,
    Workflow,
    WorkflowBuilder,
    WorkflowContext,
    handler,
    response_handler,
)
from opentelemetry import trace
from pydantic import BaseModel, ConfigDict, Field

from app.domain.errors import ToolReadUnavailable
from app.domain.models import StateRepository, TransactionalAction
from app.order_resolution.observability import (
    record_workflow_outcome,
    stage_completion_observer,
    stage_observer,
    workflow_business_stage,
    workflow_marker_span,
    workflow_stage_span,
)
from app.order_resolution.rules import OrderResolutionRules
from app.workflows.workflow import WORKFLOW_NAME

if TYPE_CHECKING:
    from app.order_resolution.tool_stage import ToolStage

POLICY_FAILURE_OUTPUT_STATE = "order_resolution.policy_failure_output"
TOOL_STAGE_WORKFLOW_NAME = f"{WORKFLOW_NAME}.tool-stage-v1"


@contextmanager
def _native_executor_observation(
    executor_id: str, *, case_id: UUID, conversation_id: str
) -> Iterator[None]:
    observer = stage_observer.get()
    completion = stage_completion_observer.get()
    instance_id = uuid4()
    span_context = trace.get_current_span().get_span_context()
    completion_requested = False
    completion_error: BaseException | None = None

    def defer_completion(error: BaseException | None) -> None:
        nonlocal completion_requested, completion_error
        completion_requested, completion_error = True, error

    def notify(state: str, error: BaseException | None = None) -> None:
        if observer is not None:
            error_type = type(error).__name__ if error is not None else None
            if error_type is not None and not re.fullmatch(
                r"[A-Za-z_][A-Za-z0-9_.]{0,127}", error_type
            ):
                error_type = "Error"
            observer(
                kind="executor",
                case_id=case_id,
                conversation_id=conversation_id,
                stage=executor_id,
                stage_instance_id=instance_id,
                state=state,
                created_at=datetime.now(timezone.utc),
                span_context=span_context,
                error_type=error_type,
            )

    token = stage_completion_observer.set(defer_completion) if completion else None
    try:
        notify("started")
        try:
            yield
        except BaseException as exc:
            notify("failed", exc)
            if not completion_requested:
                defer_completion(exc)
            raise
        else:
            notify("succeeded")
    finally:
        if token is not None:
            stage_completion_observer.reset(token)
        if completion_requested and completion is not None:
            completion(completion_error)


class OrderResolutionDecision(BaseModel):
    """Structured native-workflow reply shared by local and hosted transports."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: UUID
    proposal_version: int = Field(ge=1)
    action: str = Field(min_length=1, max_length=256)
    destination_id: str = Field(min_length=1, max_length=256)
    handle: str = Field(min_length=1, max_length=256)
    channel: str = Field(min_length=1, max_length=64)
    decision: Literal["approved", "rejected"]
    conversation_id: str | None = Field(default=None, min_length=1, max_length=256)
    session_id: str | None = Field(default=None, min_length=1, max_length=256)

    @property
    def approved(self) -> bool:
        return self.decision == "approved"


class AutomaticResolutionStore(Protocol):
    def get(self, case_id: UUID): ...

    def get_current_proposal(self, case_id: str): ...

    def commit_resolution(self, case_id: UUID, candidate: dict[str, Any], *, hosted: bool): ...

    def apply_automatic(self, case_id: UUID, action: TransactionalAction) -> None: ...

    def apply_once(self, case_id: UUID, approved: bool, action: TransactionalAction) -> None: ...


class OrderResolutionExecutor(Executor):
    def __init__(
        self,
        store: AutomaticResolutionStore,
        action: TransactionalAction,
        *,
        native_graph: bool = False,
    ):
        super().__init__(id="hitl" if native_graph else "approval")
        self._store = store
        self._action = action
        self._native_graph = native_graph

    @handler
    async def resolve(self, message: dict[str, Any], ctx: WorkflowContext) -> None:
        case_id = UUID(message["case_id"])
        conversation_id = message.get("conversation_id")
        if not isinstance(conversation_id, str):
            conversation_id = f"local:{case_id}"
        observation = (
            _native_executor_observation("hitl", case_id=case_id, conversation_id=conversation_id)
            if self._native_graph
            else nullcontext()
        )
        with observation:
            with workflow_stage_span(
                "start",
                case_id=case_id,
                conversation_id=conversation_id,
            ):
                case = self._store.get(case_id)
                approval_required = case.payload["proposal"]["approval_required"]
                with workflow_business_stage(
                    "approval",
                    case_id=case_id,
                    conversation_id=conversation_id,
                    outcome="pending" if approval_required else "automatic",
                    approval_required=approval_required,
                ):
                    if approval_required:
                        request_id = message.get("request_id")
                        if request_id is not None and (
                            not isinstance(request_id, str)
                            or not request_id.strip()
                            or len(request_id) > 256
                        ):
                            raise ValueError("The hosted request identity is invalid.")
                        if self._native_graph and getattr(self._store, "hosted", False):
                            if request_id is None:
                                raise ValueError("The hosted request identity is required.")
                            self._store.prepare_workflow_approval(case_id, request_id)
                        request_data = {
                            "case_id": str(case_id),
                            "conversation_id": conversation_id,
                        }
                        trace_link = message.get("trace_link")
                        if isinstance(trace_link, dict):
                            request_data["trace_link"] = trace_link
                        with workflow_marker_span(
                            "hitl_waiting",
                            case_id=case_id,
                            conversation_id=conversation_id,
                            outcome="pending",
                        ):
                            await ctx.request_info(
                                request_data=request_data,
                                response_type=OrderResolutionDecision,
                                request_id=request_id,
                            )
                        record_workflow_outcome("pending")
                        return
                    if self._native_graph and case.owner_id == case.reviewer_id:
                        raise PermissionError("Self-review cannot authorize an automatic effect.")
                with workflow_business_stage(
                    "effect",
                    case_id=case_id,
                    conversation_id=conversation_id,
                    outcome="automatic",
                ):
                    self._store.apply_automatic(case_id, self._action)
                    record_workflow_outcome("automatic")
                await ctx.yield_output({"case_id": str(case_id), "decision": "automatic"})

    @response_handler
    async def handle_decision(
        self,
        original_request: dict[str, Any],
        response: OrderResolutionDecision,
        ctx: WorkflowContext,
    ) -> None:
        case_id = UUID(original_request["case_id"])
        conversation_id = original_request.get("conversation_id") or response.conversation_id
        if not isinstance(conversation_id, str):
            raise ValueError("The workflow resume conversation is missing.")
        observation = (
            _native_executor_observation("hitl", case_id=case_id, conversation_id=conversation_id)
            if self._native_graph
            else nullcontext()
        )
        with observation:
            if response.case_id != case_id:
                raise ValueError("The workflow response belongs to a different case.")
            if self._native_graph:
                self._verify_decision(case_id, original_request, response)
            with workflow_stage_span(
                "resume",
                case_id=case_id,
                conversation_id=conversation_id,
                trace_link=original_request.get("trace_link"),
            ):
                with workflow_marker_span(
                    "hitl_resume",
                    case_id=case_id,
                    conversation_id=conversation_id,
                    outcome=response.decision,
                ):
                    with workflow_business_stage(
                        "effect",
                        case_id=case_id,
                        conversation_id=conversation_id,
                        outcome=response.decision,
                        proposal_version=response.proposal_version,
                    ):
                        self._store.apply_once(case_id, response.approved, self._action)
                        record_workflow_outcome(response.decision)
                await ctx.yield_output(
                    {
                        "case_id": str(case_id),
                        "decision": response.decision,
                    }
                )

    def _verify_decision(
        self,
        case_id: UUID,
        original_request: dict[str, Any],
        response: OrderResolutionDecision,
    ) -> None:
        get_for_decision = getattr(self._store, "get_for_decision", self._store.get)
        case = get_for_decision(case_id)
        proposal = self._store.get_current_proposal(str(case_id))
        digest = hashlib.sha256(response.handle.encode("utf-8")).hexdigest()
        if (
            case.request_id != response.handle
            or case.decision != response.decision
            or proposal.proposal_version != response.proposal_version
            or proposal.action != response.action
            or proposal.destination_id != response.destination_id
            or proposal.decision_channel != response.channel
            or not isinstance(proposal.decision_handle_digest, str)
            or not hmac.compare_digest(proposal.decision_handle_digest, digest)
            or (
                response.conversation_id is not None
                and response.conversation_id != original_request.get("conversation_id")
            )
        ):
            raise PermissionError("The decision does not match the authoritative approval.")


class TriageExecutor(Executor):
    def __init__(
        self,
        store: AutomaticResolutionStore,
        rules: OrderResolutionRules,
        *,
        tool_stage_available: bool,
    ):
        super().__init__(id="triage")
        self._store = store
        self._rules = rules
        self._tool_stage_available = tool_stage_available

    @handler
    async def triage(self, message: dict[str, Any], ctx: WorkflowContext[dict[str, Any]]) -> None:
        case_id = UUID(message["case_id"])
        conversation_id = message.get("conversation_id")
        if not isinstance(conversation_id, str):
            conversation_id = f"local:{case_id}"
        with _native_executor_observation(
            "triage", case_id=case_id, conversation_id=conversation_id
        ):
            case = self._store.get(case_id)
            source = self._rules.normalize_input(case.payload)
            if "summary_intent" in source and not self._tool_stage_available:
                raise ToolReadUnavailable("Requested summary is unavailable.")
            result = {
                "case_id": str(case_id),
                "conversation_id": conversation_id,
                "source": source,
                "triage": self._rules.triage(source),
            }
            for key in ("request_id", "trace_link"):
                if key in message:
                    result[key] = message[key]
            await ctx.send_message(result)


class PolicyExecutor(Executor):
    def __init__(self, rules: OrderResolutionRules):
        super().__init__(id="policy")
        self._rules = rules

    @handler
    async def evaluate(self, message: dict[str, Any], ctx: WorkflowContext[dict[str, Any]]) -> None:
        case_id = UUID(message["case_id"])
        conversation_id = message["conversation_id"]
        with _native_executor_observation(
            "policy",
            case_id=case_id,
            conversation_id=conversation_id,
        ):
            with workflow_business_stage(
                "policy",
                case_id=case_id,
                conversation_id=conversation_id,
            ):
                policy = self._rules.evaluate_policy(message["source"], message["triage"])
            await ctx.send_message({**message, "policy": policy})


class ToolStageExecutor(Executor):
    def __init__(self, tool_stage: ToolStage):
        super().__init__(id="tool_stage")
        self._tool_stage = tool_stage

    @handler
    async def gather(self, message: dict[str, Any], ctx: WorkflowContext[dict[str, Any]]) -> None:
        summary_intent = message["source"].get("summary_intent")
        outcome = await self._tool_stage.run(
            message["case_id"],
            message["conversation_id"],
            summary_intent=summary_intent,
        )
        if summary_intent is not None and getattr(outcome, "status", None) != "success":
            raise ToolReadUnavailable("Requested summary is unavailable.")
        await ctx.send_message(message)


class ResolutionExecutor(Executor):
    def __init__(self, store: AutomaticResolutionStore, rules: OrderResolutionRules):
        super().__init__(id="resolution")
        self._store = store
        self._rules = rules

    @handler
    async def resolve(
        self,
        message: dict[str, Any],
        ctx: WorkflowContext[dict[str, Any], dict[str, Any]],
    ) -> None:
        case_id = UUID(message["case_id"])
        conversation_id = message["conversation_id"]
        with _native_executor_observation(
            "resolution", case_id=case_id, conversation_id=conversation_id
        ):
            with workflow_business_stage(
                "proposal",
                case_id=case_id,
                conversation_id=conversation_id,
            ):
                candidate = self._rules.resolve(
                    message["source"], message["triage"], message["policy"]
                )
                committed = self._store.commit_resolution(
                    case_id,
                    candidate,
                    hosted=getattr(self._store, "hosted", False),
                )
                if committed.id != case_id or committed.payload != candidate:
                    raise RuntimeError("The resolution acknowledgment is not authoritative.")
            failure = candidate.get("resolution_failure")
            if failure is not None:
                if committed.status != "failed" or committed.failure_code != failure:
                    raise RuntimeError("The resolution failure was not durably recorded.")
                with workflow_stage_span(
                    "start",
                    case_id=case_id,
                    conversation_id=conversation_id,
                ):
                    record_workflow_outcome("failed")
                    output = {
                        "case_id": str(case_id),
                        "decision": "failed",
                        "failure_code": failure,
                    }
                    ctx.set_state(POLICY_FAILURE_OUTPUT_STATE, output)
                    await ctx.yield_output(output)
                return
            if committed.status not in ("created", "pending"):
                raise RuntimeError("The case is not eligible for workflow resolution.")
            await ctx.send_message(
                {
                    key: value
                    for key, value in message.items()
                    if key in ("case_id", "conversation_id", "request_id", "trace_link")
                }
            )


def build_order_resolution_workflow(
    store: StateRepository,
    action: TransactionalAction,
    checkpoint_storage: CheckpointStorage | None = None,
    *,
    tool_stage: ToolStage | None = None,
) -> Workflow:
    """Compose the application with MAF's native workflow and host-owned checkpoints."""
    rules = OrderResolutionRules()
    triage = TriageExecutor(store, rules, tool_stage_available=tool_stage is not None)
    policy = PolicyExecutor(rules)
    resolution = ResolutionExecutor(store, rules)
    approval = OrderResolutionExecutor(store, action, native_graph=True)
    builder = WorkflowBuilder(
        name=WORKFLOW_NAME if tool_stage is None else TOOL_STAGE_WORKFLOW_NAME,
        start_executor=triage,
        checkpoint_storage=checkpoint_storage,
    )
    if tool_stage is None:
        builder.add_edge(triage, policy)
    else:
        stage = ToolStageExecutor(tool_stage)
        builder.add_edge(triage, stage).add_edge(stage, policy)
    return builder.add_edge(policy, resolution).add_edge(resolution, approval).build()


def build_legacy_order_resolution_workflow(
    store: StateRepository,
    action: TransactionalAction,
    checkpoint_storage: CheckpointStorage | None = None,
) -> Workflow:
    """Rebuild the original topology for checkpoints created before the native graph."""
    return WorkflowBuilder(
        name=WORKFLOW_NAME,
        start_executor=OrderResolutionExecutor(store, action),
        checkpoint_storage=checkpoint_storage,
    ).build()
