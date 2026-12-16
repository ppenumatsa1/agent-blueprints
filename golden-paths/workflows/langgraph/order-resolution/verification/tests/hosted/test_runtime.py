import hashlib
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver

from order_resolution_langgraph.graph import ReviewDecision
from order_resolution_langgraph.runtime import OrderResolutionRuntime
from test_graph import FakeServices


@asynccontextmanager
async def in_memory_lock(_saver, _case_id):
    yield


class RuntimeServices(FakeServices):
    def __init__(self, case_id):
        super().__init__(case_id)
        self.caller = SimpleNamespace(user_id="user", session_id="session")
        self.calls = []
        self.thread_id = str(uuid4())
        self.observations = []

    async def bind_start(self, case_id, conversation):
        self.calls.append("bind")

    async def thread(self, case_id, conversation):
        self.calls.append("thread")
        return self.thread_id

    async def prepare_approval(self, case_id, conversation, request_id):
        self.calls.append("prepare")
        self.request_id = request_id

    async def claim_review(self, decision):
        self.calls.append("claim")
        return self.thread_id

    async def read_review(self, decision):
        self.calls.append("read")
        return {
            "case": {
                "id": str(decision.case_id), "request_id": decision.handle,
                "decision": decision.decision,
            },
            "proposal": {
                "case_id": str(decision.case_id), "proposal_version": decision.proposal_version,
                "action": decision.action, "destination_id": decision.destination_id,
                "decision_channel": decision.channel,
                "decision_handle_digest": hashlib.sha256(decision.handle.encode()).hexdigest(),
            },
        }

    async def append_observations(self, case_id, batch):
        self.observations.append((case_id, batch))


class RuntimeTest(unittest.IsolatedAsyncioTestCase):
    async def test_checkpoint_then_prepare_and_verify_before_claim(self):
        case_id = str(uuid4())
        services = RuntimeServices(case_id)
        saver = InMemorySaver()

        @asynccontextmanager
        async def open_saver():
            yield saver

        async def verify(decision):
            services.calls.append("verify")

        runtime = OrderResolutionRuntime(services, open_saver, verify, lock_factory=in_memory_lock)
        self.assertEqual(await runtime.start(case_id, "conversation"), {
            "case_id": case_id, "decision": "pending"
        })
        self.assertEqual(services.calls, ["bind", "thread", "prepare"])
        decision = ReviewDecision(
            case_id=case_id, proposal_version=1, action="partial_refund_10",
            destination_id="synthetic-refund", handle=services.request_id,
            channel="foundry-responses", decision="approved", conversation_id="conversation",
        )
        self.assertEqual(await runtime.review(decision), {"case_id": case_id, "decision": "approved"})
        self.assertEqual(services.calls[-3:], ["verify", "claim", "read"])
        self.assertEqual(services.effects, ["approved"])

    async def test_denied_verifier_never_claims_or_applies(self):
        case_id = str(uuid4())
        services = RuntimeServices(case_id)
        saver = InMemorySaver()

        @asynccontextmanager
        async def open_saver():
            yield saver

        async def deny(decision):
            raise PermissionError("Denied")

        runtime = OrderResolutionRuntime(services, open_saver, deny, lock_factory=in_memory_lock)
        await runtime.start(case_id, "conversation")
        decision = ReviewDecision(
            case_id=case_id, proposal_version=1, action="partial_refund_10",
            destination_id="synthetic-refund", handle=services.request_id,
            channel="foundry-responses", decision="rejected", conversation_id="conversation",
        )
        with self.assertRaises(PermissionError):
            await runtime.review(decision)
        self.assertNotIn("claim", services.calls)
        self.assertEqual(services.effects, [])

    async def test_stale_authoritative_review_cannot_apply(self):
        case_id = str(uuid4())

        class StaleServices(RuntimeServices):
            async def read_review(self, decision):
                result = await super().read_review(decision)
                result["proposal"]["proposal_version"] += 1
                return result

        services = StaleServices(case_id)
        saver = InMemorySaver()

        @asynccontextmanager
        async def open_saver():
            yield saver

        async def verify(decision):
            pass

        runtime = OrderResolutionRuntime(services, open_saver, verify, lock_factory=in_memory_lock)
        await runtime.start(case_id, "conversation")
        decision = ReviewDecision(
            case_id=case_id, proposal_version=1, action="partial_refund_10",
            destination_id="synthetic-refund", handle=services.request_id,
            channel="foundry-responses", decision="approved", conversation_id="conversation",
        )
        with self.assertRaises(PermissionError):
            await runtime.review(decision)
        self.assertEqual(services.effects, [])

    async def test_observations_match_executed_graph_turns(self):
        case_id = str(uuid4())
        services = RuntimeServices(case_id)
        saver = InMemorySaver()

        @asynccontextmanager
        async def open_saver():
            yield saver

        async def verify(decision):
            pass

        runtime = OrderResolutionRuntime(
            services, open_saver, verify, observe=True, lock_factory=in_memory_lock
        )
        await runtime.start(case_id, "conversation")
        decision = ReviewDecision(
            case_id=case_id, proposal_version=1, action="partial_refund_10",
            destination_id="synthetic-refund", handle=services.request_id,
            channel="foundry-responses", decision="approved", conversation_id="conversation",
        )
        await runtime.review(decision)
        self.assertEqual([batch["phase"] for _, batch in services.observations], ["start", "resume"])
        start, resume = [batch for _, batch in services.observations]
        self.assertEqual(
            [(event["stage"], event["state"]) for event in start["events"]],
            [(stage, state) for stage in ("triage", "policy", "resolution", "hitl")
             for state in ("started", "succeeded")],
        )
        self.assertEqual(
            [(event["stage"], event["state"]) for event in resume["events"]],
            [("hitl", "started"), ("hitl", "succeeded")],
        )
        self.assertTrue(all(
            event["invocation_id"] == batch["invocation_id"]
            for batch in (start, resume) for event in batch["events"]
        ))

    async def test_observation_failure_is_not_reported_as_success(self):
        class FailingObservations(RuntimeServices):
            async def append_observations(self, case_id, batch):
                raise RuntimeError("Observation delivery was not confirmed.")

        services = FailingObservations(str(uuid4()))
        saver = InMemorySaver()

        @asynccontextmanager
        async def open_saver():
            yield saver

        async def verify(decision):
            pass

        runtime = OrderResolutionRuntime(services, open_saver, verify, observe=True)
        with self.assertRaisesRegex(RuntimeError, "not confirmed"):
            await runtime.start(services.case_id, "conversation")
        self.assertNotIn("prepare", services.calls)
        self.assertEqual(services.effects, [])


if __name__ == "__main__":
    unittest.main()
