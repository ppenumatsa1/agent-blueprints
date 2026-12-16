import hashlib
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver

from order_resolution_langgraph.graph import ReviewDecision
from order_resolution_langgraph.runtime import OrderResolutionRuntime
from test_graph import FakeServices


class RuntimeServices(FakeServices):
    def __init__(self, case_id):
        super().__init__(case_id)
        self.caller = SimpleNamespace(user_id="user", session_id="session")
        self.calls = []
        self.thread_id = str(uuid4())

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

        runtime = OrderResolutionRuntime(services, open_saver, verify)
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

        runtime = OrderResolutionRuntime(services, open_saver, deny)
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

        runtime = OrderResolutionRuntime(services, open_saver, verify)
        await runtime.start(case_id, "conversation")
        decision = ReviewDecision(
            case_id=case_id, proposal_version=1, action="partial_refund_10",
            destination_id="synthetic-refund", handle=services.request_id,
            channel="foundry-responses", decision="approved", conversation_id="conversation",
        )
        with self.assertRaises(PermissionError):
            await runtime.review(decision)
        self.assertEqual(services.effects, [])


if __name__ == "__main__":
    unittest.main()
