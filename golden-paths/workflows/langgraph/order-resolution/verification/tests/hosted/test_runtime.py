import asyncio
import hashlib
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver

from order_resolution_langgraph.graph import ReviewDecision
from order_resolution_langgraph.runtime import OrderResolutionRuntime
from order_resolution_langgraph.toolbox import verify_delegated_review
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
        with self.assertLogs("order_resolution_langgraph.tracing", level="WARNING") as logs:
            result = await runtime.review(decision)
        self.assertEqual(result, {"case_id": case_id, "decision": "approved"})
        events = [record.getMessage().split(" trace_id=")[0] for record in logs.records]
        self.assertEqual(events, [
            f"review_boundary phase={phase} state={state} error=none"
            for phase in (
                "review_binding", "toolbox", "saver_connect", "review_lock",
                "claim", "continuation", "complete",
            )
            for state in ("started", "succeeded")
        ])
        self.assertNotIn(case_id, " ".join(events))
        self.assertNotIn(services.request_id, " ".join(events))
        self.assertEqual(services.calls[-3:], ["verify", "claim", "read"])
        self.assertEqual(services.effects, ["approved"])

    async def test_boundary_failures_are_attributed_without_leaking_details(self):
        case_id = str(uuid4())
        decision = ReviewDecision(
            case_id=case_id, proposal_version=1, action="partial_refund_10",
            destination_id="synthetic-destination-secret", handle="ordr-delegated-private-handle",
            channel="foundry-responses", decision="rejected", conversation_id="private-conversation",
        )
        for failing in ("toolbox", "saver_connect", "review_lock", "claim", "continuation"):
            with self.subTest(failing=failing):
                services = RuntimeServices(case_id)
                error = PermissionError("private-token-and-raw-payload")
                verify = AsyncMock(side_effect=error if failing == "toolbox" else None)

                @asynccontextmanager
                async def open_saver():
                    if failing == "saver_connect":
                        raise error
                    yield InMemorySaver()

                @asynccontextmanager
                async def lock(_saver, _case_id):
                    if failing == "review_lock":
                        raise error
                    yield

                if failing == "claim":
                    services.claim_review = AsyncMock(side_effect=error)
                runtime = OrderResolutionRuntime(services, open_saver, verify, lock_factory=lock)
                resume = AsyncMock(side_effect=error) if failing == "continuation" else AsyncMock()
                with patch.object(runtime, "_resume_claimed", resume):
                    with self.assertLogs("order_resolution_langgraph.tracing", level="WARNING") as logs:
                        with self.assertRaises(PermissionError) as raised:
                            await runtime.review(decision)
                self.assertIs(raised.exception, error)
                text = "\n".join(record.getMessage() for record in logs.records)
                self.assertIn(f"phase={failing} state=failed error=permission_denied", text)
                self.assertNotIn("phase=complete", text)
                for secret in (
                    "private-token-and-raw-payload", "private-handle",
                    "private-conversation", "synthetic-destination-secret", case_id,
                ):
                    self.assertNotIn(secret, text)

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

    async def test_indeterminate_tool_results_never_claim_or_apply(self):
        case_id = str(uuid4())
        services = SimpleNamespace(claim_review=AsyncMock(), apply_review=AsyncMock())
        saver_factory = Mock()

        async def verify(decision):
            await verify_delegated_review(
                case_id=str(decision.case_id), handle=decision.handle,
                proposal_version=decision.proposal_version, decision=decision.decision,
                caller_user_id="user", caller_session_id="session", caller_call_id="call",
            )

        runtime = OrderResolutionRuntime(services, saver_factory, verify)
        for result in (
            SimpleNamespace(isError=True, structuredContent={"authorized": True}),
            SimpleNamespace(isError=False, structuredContent={"authorized": False}),
            SimpleNamespace(isError=False, structuredContent=None),
        ):
            for value in ("approved", "rejected"):
                with self.subTest(result=result, decision=value):
                    decision = ReviewDecision(
                        case_id=case_id, proposal_version=1, action="partial_refund_10",
                        destination_id="synthetic", handle="ordr-delegated-private",
                        channel="foundry-responses", decision=value, conversation_id="conversation",
                    )
                    with (
                        patch("order_resolution_langgraph.toolbox._call_tool", new=AsyncMock(
                            return_value=result
                        )),
                        self.assertLogs("order_resolution_langgraph.tracing", level="WARNING") as logs,
                        self.assertRaisesRegex(
                            RuntimeError, r"^The delegated review verification failed\.$"
                        ),
                    ):
                        await runtime.review(decision)
                    text = "\n".join(record.getMessage() for record in logs.records)
                    self.assertIn("phase=toolbox_result state=failed error=runtime_error", text)
                    self.assertIn("phase=toolbox state=failed error=runtime_error", text)
                    self.assertNotIn("ordr-delegated-private", text)
                    saver_factory.assert_not_called()
                    services.claim_review.assert_not_awaited()
                    services.apply_review.assert_not_awaited()

    async def test_cancellation_is_attributed_and_propagated(self):
        case_id = str(uuid4())
        services = RuntimeServices(case_id)
        decision = ReviewDecision(
            case_id=case_id, proposal_version=1, action="partial_refund_10",
            destination_id="synthetic", handle="ordr-delegated-private",
            channel="foundry-responses", decision="rejected", conversation_id="conversation",
        )
        error = asyncio.CancelledError("private cancellation details")
        runtime = OrderResolutionRuntime(
            services, lambda: None, AsyncMock(side_effect=error), lock_factory=in_memory_lock,
        )
        with self.assertLogs("order_resolution_langgraph.tracing", level="WARNING") as logs:
            with self.assertRaises(asyncio.CancelledError) as raised:
                await runtime.review(decision)
        self.assertIs(raised.exception, error)
        text = "\n".join(record.getMessage() for record in logs.records)
        self.assertIn("phase=toolbox state=failed error=cancelled", text)
        self.assertNotIn("private cancellation details", text)
        self.assertNotIn("claim", services.calls)

    async def test_failed_claim_releases_lock_before_saver(self):
        case_id = str(uuid4())
        services = RuntimeServices(case_id)
        decision = ReviewDecision(
            case_id=case_id, proposal_version=1, action="partial_refund_10",
            destination_id="synthetic", handle="ordr-delegated-private",
            channel="foundry-responses", decision="rejected", conversation_id="conversation",
        )
        exits = []

        @asynccontextmanager
        async def open_saver():
            try:
                yield InMemorySaver()
            finally:
                exits.append("saver")

        @asynccontextmanager
        async def lock(_saver, _case_id):
            try:
                yield
            finally:
                exits.append("lock")

        services.claim_review = AsyncMock(side_effect=RuntimeError("unconfirmed"))
        runtime = OrderResolutionRuntime(services, open_saver, AsyncMock(), lock_factory=lock)
        with self.assertLogs("order_resolution_langgraph.tracing", level="WARNING"):
            with self.assertRaisesRegex(RuntimeError, "unconfirmed"):
                await runtime.review(decision)
        self.assertEqual(exits, ["lock", "saver"])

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
