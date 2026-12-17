import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from order_resolution_langgraph.graph import ReviewDecision, RunContext, build_graph


class FakeServices:
    def __init__(self, case_id, amount="100.00", evidence=True):
        self.case_id = case_id
        self.effects = []
        self.payload = {
            "order": {
                "id": "order-1", "amount": amount, "currency": "USD",
                "issue": "late_delivery", "delay_days": 4,
            },
            "policy_evidence": (
                [{"policy": "POLICY-LATE@1", "current": True, "applicable": True, "digest_valid": True}]
                if evidence else []
            ),
        }

    async def read_case(self, case_id, conversation):
        return {
            "id": case_id, "status": "created", "payload": self.payload,
            "owner_id": "owner", "reviewer_id": None,
        }

    async def read_summary(self, case_id, conversation, order_id, intent):
        raise AssertionError("Unexpected summary read")

    async def commit_resolution(self, case_id, conversation, candidate):
        failure = candidate.get("resolution_failure")
        return {
            "id": case_id, "payload": candidate,
            "status": "failed" if failure else "created", "failure_code": failure,
        }

    async def apply_automatic(self, case_id, conversation):
        self.effects.append("automatic")
        return {"id": case_id, "status": "completed"}

    async def finish_automatic(self, case_id, conversation):
        return {"id": case_id, "status": "completed", "execution_complete": True}

    async def apply_review(self, decision):
        self.effects.append(decision.decision)
        return {
            "id": str(decision.case_id), "decision": decision.decision,
            "status": "completed" if decision.decision == "approved" else "rejected",
        }

    async def finish_review(self, decision):
        return {
            "id": str(decision.case_id), "decision": decision.decision,
            "status": "completed" if decision.decision == "approved" else "rejected",
            "execution_complete": True,
        }


class GraphTest(unittest.IsolatedAsyncioTestCase):
    async def test_denied_summary_never_reaches_generation_or_effect(self):
        for intent in ("order_summary", "payment_summary"):
            with self.subTest(intent=intent):
                case_id = str(uuid4())
                services = FakeServices(case_id)
                services.payload["summary_intent"] = intent
                services.read_summary = AsyncMock(side_effect=PermissionError("Denied"))
                services.commit_resolution = AsyncMock(wraps=services.commit_resolution)
                with patch("order_resolution_langgraph.model.explain", new_callable=AsyncMock) as explain:
                    with self.assertRaises(PermissionError):
                        await build_graph(InMemorySaver()).ainvoke(
                            {"case_id": case_id, "conversation_id": "conversation"},
                            {"configurable": {"thread_id": str(uuid4())}},
                            context=RunContext(services),
                        )
                services.read_summary.assert_awaited_once_with(
                    case_id, "conversation", "order-1", intent
                )
                services.commit_resolution.assert_not_awaited()
                explain.assert_not_awaited()
                self.assertEqual(services.effects, [])

    async def test_allowed_summaries_preserve_automatic_and_review_paths(self):
        for intent in ("order_summary", "payment_summary"):
            for amount, outcome in (("5.00", "automatic"), ("100.00", "approved")):
                with self.subTest(intent=intent, outcome=outcome):
                    case_id = str(uuid4())
                    services = FakeServices(case_id, amount=amount)
                    services.payload["summary_intent"] = intent
                    services.read_summary = AsyncMock()
                    graph = build_graph(InMemorySaver())
                    config = {"configurable": {"thread_id": str(uuid4())}}
                    state = await graph.ainvoke(
                        {"case_id": case_id, "conversation_id": "conversation"},
                        config, context=RunContext(services),
                    )
                    if outcome == "approved":
                        self.assertIn("__interrupt__", state)
                        self.assertEqual(services.effects, [])
                        review = ReviewDecision(
                            case_id=case_id, proposal_version=1, action="partial_refund_10",
                            destination_id="synthetic-refund", handle="opaque-handle",
                            channel="foundry-responses", decision=outcome,
                            conversation_id="conversation",
                        )
                        state = await graph.ainvoke(
                            Command(resume={"decision": outcome}), config,
                            context=RunContext(services, review),
                        )
                    self.assertEqual(state["outcome"], outcome)
                    self.assertEqual(services.effects, [outcome])
                    services.read_summary.assert_awaited_once_with(
                        case_id, "conversation", "order-1", intent
                    )

    async def test_authorized_approve_and_reject(self):
        for outcome in ("approved", "rejected"):
            case_id = str(uuid4())
            services = FakeServices(case_id)
            graph = build_graph(InMemorySaver())
            config = {"configurable": {"thread_id": str(uuid4())}}
            state = await graph.ainvoke(
                {"case_id": case_id, "conversation_id": "conversation"},
                config, context=RunContext(services),
            )
            self.assertIn("__interrupt__", state)
            self.assertEqual(services.effects, [])
            review = ReviewDecision(
                case_id=case_id, proposal_version=1, action="partial_refund_10",
                destination_id="synthetic-refund", handle="opaque-handle",
                channel="foundry-responses", decision=outcome, conversation_id="conversation",
            )
            result = await graph.ainvoke(
                Command(resume={"decision": outcome}), config,
                context=RunContext(services, review),
            )
            self.assertEqual(result["outcome"], outcome)
            self.assertEqual(services.effects, [outcome])
            self.assertNotIn("opaque-handle", str((await graph.aget_state(config)).values))

    async def test_review_cannot_resume_without_claimed_context(self):
        case_id = str(uuid4())
        services = FakeServices(case_id)
        graph = build_graph(InMemorySaver())
        config = {"configurable": {"thread_id": str(uuid4())}}
        await graph.ainvoke(
            {"case_id": case_id, "conversation_id": "conversation"},
            config, context=RunContext(services),
        )
        with self.assertRaises(PermissionError):
            await graph.ainvoke(
                Command(resume={"decision": "approved"}), config,
                context=RunContext(services),
            )
        self.assertEqual(services.effects, [])

    async def test_automatic_and_failed_policy_paths(self):
        for amount, evidence, outcome, expected in (
            ("5.00", True, "automatic", ["automatic"]),
            ("5.00", False, "failed", []),
        ):
            case_id = str(uuid4())
            services = FakeServices(case_id, amount=amount, evidence=evidence)
            graph = build_graph(InMemorySaver())
            result = await graph.ainvoke(
                {"case_id": case_id, "conversation_id": "conversation"},
                {"configurable": {"thread_id": str(uuid4())}},
                context=RunContext(services),
            )
            self.assertEqual(result["outcome"], outcome)
            self.assertEqual(services.effects, expected)

    async def test_automatic_effect_refuses_self_review(self):
        case_id = str(uuid4())

        class SelfReviewServices(FakeServices):
            async def read_case(self, case_id, conversation):
                case = await super().read_case(case_id, conversation)
                case["reviewer_id"] = case["owner_id"]
                return case

        services = SelfReviewServices(case_id, amount="5.00")
        graph = build_graph(InMemorySaver())
        with self.assertRaises(PermissionError):
            await graph.ainvoke(
                {"case_id": case_id, "conversation_id": "conversation"},
                {"configurable": {"thread_id": str(uuid4())}},
                context=RunContext(services),
            )
        self.assertEqual(services.effects, [])


if __name__ == "__main__":
    unittest.main()
