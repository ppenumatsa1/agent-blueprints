"""Invocation orchestration around the native graph and application authority."""

import hashlib
import hmac
import json
import logging
from contextlib import AbstractAsyncContextManager, AsyncExitStack
from typing import Any, Awaitable, Callable
from uuid import NAMESPACE_URL, UUID, uuid5

from langgraph.types import Command

from .business import BusinessClient
from .graph import ReviewDecision, RunContext, build_graph
from .observations import InvocationObservations
from .review_lock import review_lock
from .tracing import review_phase


ReviewVerifier = Callable[[ReviewDecision], Awaitable[None]]
logger = logging.getLogger(__name__)


def _request_id(case_id: str, services: BusinessClient, conversation_id: str) -> str:
    identity = json.dumps(
        [
            "order-resolution-hosted-approval-v1",
            case_id,
            services.caller.user_id,
            services.caller.session_id,
            conversation_id,
            "foundry-responses",
        ],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return f"ordr-delegated-{uuid5(NAMESPACE_URL, identity)}"


def _verify_waiting(snapshot: Any, case_id: str, conversation_id: str) -> None:
    values = snapshot.values
    if (
        not isinstance(values, dict)
        or values.get("case_id") != case_id
        or values.get("conversation_id") != conversation_id
        or snapshot.next != ("hitl",)
        or len(snapshot.interrupts) != 1
        or snapshot.interrupts[0].value != {"kind": "review", "case_id": case_id}
    ):
        raise PermissionError("The checkpoint is not the bound waiting workflow.")


def _verify_review_authority(result: dict[str, Any], decision: ReviewDecision) -> None:
    case = result.get("case")
    proposal = result.get("proposal")
    if not isinstance(case, dict) or not isinstance(proposal, dict):
        raise PermissionError("The authoritative review is invalid.")
    digest = hashlib.sha256(decision.handle.encode("utf-8")).hexdigest()
    recorded_digest = proposal.get("decision_handle_digest")
    if (
        str(case.get("id")) != str(decision.case_id)
        or case.get("request_id") != decision.handle
        or case.get("decision") != decision.decision
        or str(proposal.get("case_id")) != str(decision.case_id)
        or proposal.get("proposal_version") != decision.proposal_version
        or proposal.get("action") != decision.action
        or proposal.get("destination_id") != decision.destination_id
        or proposal.get("decision_channel") != decision.channel
        or not isinstance(recorded_digest, str)
        or not hmac.compare_digest(recorded_digest, digest)
    ):
        raise PermissionError("The review does not match the authoritative proposal.")


class OrderResolutionRuntime:
    def __init__(
        self,
        services: BusinessClient,
        saver_factory: Callable[[], AbstractAsyncContextManager],
        verify_review: ReviewVerifier,
        *,
        observe: bool = False,
        lock_factory=review_lock,
    ):
        self.services = services
        self.saver_factory = saver_factory
        self.verify_review = verify_review
        self.observe = observe
        self.lock_factory = lock_factory

    async def _invoke(self, graph, value, config, context, *, phase):
        observation = (
            InvocationObservations(context["case_id"], context["conversation_id"], phase)
            if self.observe else None
        )
        if observation is None:
            return await graph.ainvoke(value, config, context=context["run"])
        with observation.activate():
            try:
                result = await graph.ainvoke(value, config, context=context["run"])
            except Exception:
                try:
                    await observation.deliver(self.services, incomplete=True)
                except Exception:
                    logger.error("Workflow observation delivery failed.")
                raise
        await observation.deliver(self.services)
        return result

    async def start(self, case_id: str, conversation_id: str) -> dict[str, str]:
        case_id = str(UUID(case_id))
        await self.services.bind_start(case_id, conversation_id)
        thread = await self.services.thread(case_id, conversation_id)
        config = {"configurable": {"thread_id": thread}}
        async with self.saver_factory() as saver:
            graph = build_graph(saver)
            existing = await graph.aget_state(config)
            if existing.values:
                raise RuntimeError("The case already has a checkpoint; reconcile before restarting.")
            result = await self._invoke(
                graph,
                {"case_id": case_id, "conversation_id": conversation_id},
                config,
                {"case_id": case_id, "conversation_id": conversation_id,
                 "run": RunContext(self.services)},
                phase="start",
            )
            if "__interrupt__" in result:
                snapshot = await graph.aget_state(config)
                _verify_waiting(snapshot, case_id, conversation_id)
                await self.services.prepare_approval(
                    case_id, conversation_id, _request_id(case_id, self.services, conversation_id)
                )
                return {"case_id": case_id, "decision": "pending"}
            outcome = result.get("outcome")
            if outcome not in ("automatic", "failed"):
                raise RuntimeError("The workflow did not produce an expected outcome.")
            output = {"case_id": case_id, "decision": outcome}
            if outcome == "failed":
                output["failure_code"] = result["candidate"]["resolution_failure"]
            return output

    async def review(self, decision: ReviewDecision) -> dict[str, str]:
        with review_phase("review_binding"):
            if not decision.handle.startswith("ordr-delegated-"):
                raise PermissionError("The decision requires delegated review.")
        with review_phase("toolbox"):
            await self.verify_review(decision)
        async with AsyncExitStack() as stack:
            with review_phase("saver_connect"):
                saver = await stack.enter_async_context(self.saver_factory())
            with review_phase("review_lock"):
                await stack.enter_async_context(self.lock_factory(saver, str(decision.case_id)))
            with review_phase("claim"):
                thread = await self.services.claim_review(decision)
            with review_phase("continuation"):
                result = await self._resume_claimed(saver, thread, decision)
        with review_phase("complete"):
            return result

    async def _resume_claimed(self, saver, thread, decision):
        _verify_review_authority(await self.services.read_review(decision), decision)
        config = {"configurable": {"thread_id": thread}}
        graph = build_graph(saver)
        snapshot = await graph.aget_state(config)
        _verify_waiting(snapshot, str(decision.case_id), decision.conversation_id)
        result = await self._invoke(
            graph, Command(resume={"decision": decision.decision}), config,
            {"case_id": str(decision.case_id), "conversation_id": decision.conversation_id,
             "run": RunContext(self.services, decision)},
            phase="resume",
        )
        if result.get("outcome") != decision.decision or "__interrupt__" in result:
            raise RuntimeError("The resumed workflow did not produce the bound decision.")
        return {"case_id": str(decision.case_id), "decision": decision.decision}
