"""Native graph for deterministic case processing and human decisions."""

from dataclasses import dataclass
from functools import wraps
from typing import Any, Literal, Protocol, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langgraph.errors import GraphInterrupt
from langgraph.runtime import Runtime
from langgraph.types import interrupt
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode
from pydantic import BaseModel, ConfigDict, Field

from . import rules
from .observations import current as current_observations


class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: UUID
    proposal_version: int = Field(ge=1, strict=True)
    action: str = Field(min_length=1, max_length=256)
    destination_id: str = Field(min_length=1, max_length=256)
    handle: str = Field(min_length=1, max_length=256)
    channel: Literal["foundry-responses"]
    decision: Literal["approved", "rejected"]
    conversation_id: str = Field(min_length=1, max_length=256)


class Services(Protocol):
    async def read_case(self, case_id: str, conversation_id: str) -> dict[str, Any]: ...
    async def read_summary(
        self, case_id: str, conversation_id: str, order_id: str, intent: str
    ) -> None: ...
    async def commit_resolution(
        self, case_id: str, conversation_id: str, candidate: dict[str, Any]
    ) -> dict[str, Any]: ...
    async def apply_automatic(self, case_id: str, conversation_id: str) -> dict[str, Any]: ...
    async def finish_automatic(self, case_id: str, conversation_id: str) -> dict[str, Any]: ...
    async def apply_review(self, decision: ReviewDecision) -> dict[str, Any]: ...
    async def finish_review(self, decision: ReviewDecision) -> dict[str, Any]: ...


@dataclass(frozen=True)
class RunContext:
    services: Services
    # Set only after delegated Toolbox verification and an app-only claim.
    review: ReviewDecision | None = None


class State(TypedDict, total=False):
    case_id: str
    conversation_id: str
    source: dict[str, Any]
    triage: dict[str, str]
    policy: dict[str, Any]
    candidate: dict[str, Any]
    outcome: str
    self_review: bool


def observed(node: str):
    def decorate(function):
        @wraps(function)
        async def run(state, *args, **kwargs):
            tracer = trace.get_tracer("order_resolution.langgraph")
            with tracer.start_as_current_span(
                "order_resolution.graph",
                attributes={"order_resolution.case_id": str(UUID(state["case_id"])),
                            "order_resolution.node": node},
                record_exception=False,
                set_status_on_exception=False,
            ) as span:
                observation = current_observations.get()
                instance = observation.begin(node, span) if observation else None
                try:
                    result = await function(state, *args, **kwargs)
                except GraphInterrupt:
                    if observation:
                        observation.end(instance, node, span)
                    raise
                except Exception as error:
                    if observation:
                        observation.end(instance, node, span, error)
                    span.set_status(Status(StatusCode.ERROR))
                    raise
                if observation:
                    observation.end(instance, node, span)
                return result
        return run
    return decorate


@observed("triage")
async def triage(state: State, runtime: Runtime[RunContext]) -> dict[str, Any]:
    case = await runtime.context.services.read_case(state["case_id"], state["conversation_id"])
    if str(case.get("id")) != state["case_id"] or case.get("status") not in ("created", "pending"):
        raise PermissionError("The case is not authorized for a new workflow.")
    owner = case.get("owner_id")
    reviewer = case.get("reviewer_id")
    if not isinstance(owner, str) or not owner:
        raise ValueError("The case owner is missing.")
    if reviewer is not None and (not isinstance(reviewer, str) or not reviewer):
        raise ValueError("The case reviewer is invalid.")
    source = rules.normalize(case["payload"])
    return {"source": source, "triage": rules.triage(source), "self_review": owner == reviewer}


@observed("tool_stage")
async def tool_stage(state: State, runtime: Runtime[RunContext]) -> dict[str, Any]:
    intent = state["source"].get("summary_intent")
    if intent is not None:
        tool_name = {"order_summary": "get_order_summary", "payment_summary": "get_payment_summary"}[intent]
        with trace.get_tracer("order_resolution.langgraph").start_as_current_span(
            "order_resolution.tool",
            attributes={"order_resolution.case_id": state["case_id"], "order_resolution.tool.name": tool_name},
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            try:
                await runtime.context.services.read_summary(
                    state["case_id"], state["conversation_id"], state["source"]["order"]["id"], intent
                )
            except PermissionError:
                span.set_attribute("order_resolution.tool.outcome", "denied")
                span.set_status(Status(StatusCode.ERROR))
                raise
            except Exception:
                span.set_attribute("order_resolution.tool.outcome", "failed")
                span.set_status(Status(StatusCode.ERROR))
                raise
            span.set_attribute("order_resolution.tool.outcome", "allowed")
    return {}


@observed("policy")
async def policy(state: State) -> dict[str, Any]:
    return {"policy": rules.evaluate_policy(state["source"], state["triage"])}


@observed("resolution")
async def resolution(state: State, runtime: Runtime[RunContext]) -> dict[str, Any]:
    candidate = rules.resolve(state["source"], state["triage"], state["policy"])
    case = await runtime.context.services.commit_resolution(
        state["case_id"], state["conversation_id"], candidate
    )
    if str(case.get("id")) != state["case_id"] or case.get("payload") != candidate:
        raise RuntimeError("The resolution acknowledgment is not authoritative.")
    failure = candidate.get("resolution_failure")
    if failure is not None:
        if case.get("status") != "failed" or case.get("failure_code") != failure:
            raise RuntimeError("The policy failure was not durably recorded.")
        return {"candidate": candidate, "outcome": "failed"}
    if case.get("status") not in ("created", "pending"):
        raise RuntimeError("The case is not eligible for workflow resolution.")
    return {"candidate": candidate}


def after_resolution(state: State) -> str:
    return END if state.get("outcome") == "failed" else "hitl"


@observed("hitl")
async def hitl(state: State, runtime: Runtime[RunContext]) -> dict[str, Any]:
    proposal = state["candidate"]["proposal"]
    if not proposal["approval_required"]:
        if state["self_review"]:
            raise PermissionError("Self-review cannot authorize an automatic effect.")
        return {"outcome": "automatic"}
    value = interrupt({"kind": "review", "case_id": state["case_id"]})
    decision = runtime.context.review
    if decision is None:
        raise PermissionError("A delegated and claimed review is required.")
    if (
        str(decision.case_id) != state["case_id"]
        or decision.conversation_id != state["conversation_id"]
        or decision.proposal_version != proposal["version"]
        or decision.action != proposal["action"]
        or decision.destination_id != proposal["destination_id"]
        or value != {"decision": decision.decision}
    ):
        raise PermissionError("The decision does not match the waiting proposal.")
    return {"outcome": decision.decision}


def _validate_effect(case: dict[str, Any], case_id: str, outcome: str, *, finished: bool) -> None:
    status = "rejected" if outcome == "rejected" else "completed"
    if (
        str(case.get("id")) != case_id
        or case.get("status") != status
        or (outcome != "automatic" and case.get("decision") != outcome)
        or (finished and case.get("execution_complete") is not True)
    ):
        raise RuntimeError("The effect acknowledgment is not authoritative.")


@observed("effect")
async def effect(state: State, runtime: Runtime[RunContext]) -> dict[str, Any]:
    with trace.get_tracer("order_resolution.langgraph").start_as_current_span(
        "order_resolution.effect",
        attributes={"order_resolution.case_id": state["case_id"]},
        record_exception=False,
        set_status_on_exception=False,
    ) as span:
        try:
            result = await _effect(state, runtime)
        except Exception:
            span.set_attribute("order_resolution.effect.outcome", "unknown")
            span.set_status(Status(StatusCode.ERROR))
            raise
        span.set_attribute(
            "order_resolution.effect.outcome",
            "not_applied" if state["outcome"] == "rejected" else "applied",
        )
        return result


async def _effect(state: State, runtime: Runtime[RunContext]) -> dict[str, Any]:
    services = runtime.context.services
    outcome = state["outcome"]
    case_id, conversation = state["case_id"], state["conversation_id"]
    if outcome == "automatic":
        applied = await services.apply_automatic(case_id, conversation)
        _validate_effect(applied, case_id, outcome, finished=False)
        finished = await services.finish_automatic(case_id, conversation)
    else:
        decision = runtime.context.review
        proposal = state["candidate"]["proposal"]
        if (
            decision is None
            or str(decision.case_id) != case_id
            or decision.conversation_id != conversation
            or decision.proposal_version != proposal["version"]
            or decision.action != proposal["action"]
            or decision.destination_id != proposal["destination_id"]
            or decision.decision != outcome
        ):
            raise PermissionError("The effect is not bound to the claimed review.")
        applied = await services.apply_review(decision)
        _validate_effect(applied, case_id, outcome, finished=False)
        finished = await services.finish_review(decision)
    _validate_effect(finished, case_id, outcome, finished=True)
    return {}


def build_graph(checkpointer):
    builder = StateGraph(State, context_schema=RunContext)
    for name, node in (
        ("triage", triage),
        ("tool_stage", tool_stage),
        ("policy", policy),
        ("resolution", resolution),
        ("hitl", hitl),
        ("effect", effect),
    ):
        builder.add_node(name, node)
    builder.add_edge(START, "triage")
    builder.add_edge("triage", "tool_stage")
    builder.add_edge("tool_stage", "policy")
    builder.add_edge("policy", "resolution")
    builder.add_conditional_edges("resolution", after_resolution)
    builder.add_edge("hitl", "effect")
    builder.add_edge("effect", END)
    return builder.compile(checkpointer=checkpointer)
