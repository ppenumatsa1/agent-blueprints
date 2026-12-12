import hashlib
import os
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

from app.domain.errors import AccessDenied, Conflict, InvalidInput, ToolReadUnavailable
from app.domain.models import Case, Principal
from app.domain.policy import CaseAccessPolicy
from app.order_resolution.persistence import IdempotencyDigestConflict
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.service import OrderResolutionService
from app.order_resolution.workflow import (
    OrderResolutionDecision,
    build_order_resolution_workflow,
)


def payload(
    *,
    order_id: str = "ORDER-LOW",
    amount: str = "79.00",
    issue: str = "late_delivery",
    delay_days: int | None = 4,
    policy_id: str = "POLICY-LATE@1",
) -> dict:
    order = {"id": order_id, "amount": amount, "currency": "USD", "issue": issue}
    if delay_days is not None:
        order["delay_days"] = delay_days
    return {
        "order": order,
        "policy_evidence": [
            {
                "policy": policy_id,
                "current": True,
                "applicable": True,
                "digest_valid": True,
            }
        ],
    }


class FakeStore:
    def __init__(self, case):
        self.case = case
        self.automatic = 0
        self.decisions = []
        self.proposal = None

    def get(self, _case_id):
        return self.case

    def commit_resolution(self, _case_id, candidate, *, hosted):
        if hosted or candidate != OrderResolutionRules().validate(self.case.payload):
            raise ValueError("Invalid resolution candidate.")
        self.case = replace(self.case, payload=candidate)
        proposal = candidate["proposal"]
        self.proposal = SimpleNamespace(
            proposal_version=proposal["version"],
            action=proposal["action"],
            destination_id=proposal["destination_id"],
            decision_handle_digest=None,
            decision_channel=None,
        )
        return self.case

    def bind_decision(self, handle):
        self.case = replace(self.case, request_id=handle, status="approved", decision="approved")
        self.proposal.decision_handle_digest = hashlib.sha256(handle.encode()).hexdigest()
        self.proposal.decision_channel = "api"

    def get_current_proposal(self, _case_id):
        return self.proposal

    def apply_automatic(self, _case_id, _action):
        self.automatic += 1

    def apply_once(self, _case_id, _approved, _action):
        self.decisions.append(_approved)


class OrderResolutionRulesTests(unittest.TestCase):
    def test_summary_intent_is_validated_without_changing_resolution(self):
        rules = OrderResolutionRules()
        original = payload()
        baseline = rules.validate(original)
        for intent in ("order_summary", "payment_summary"):
            with self.subTest(intent=intent):
                source = rules.normalize_input({**original, "summary_intent": intent})
                self.assertEqual(source["summary_intent"], intent)
                self.assertEqual(rules.validate(source), {**baseline, "summary_intent": intent})
                missing = {**source, "policy_evidence": []}
                failure = rules.validate({**original, "policy_evidence": []})
                self.assertEqual(rules.validate(missing), {**failure, "summary_intent": intent})
        for intent in (None, "both", {"role": "Order.Supervisor"}, ["order_summary"]):
            with (
                self.subTest(intent=intent),
                self.assertRaisesRegex(InvalidInput, "summary_intent"),
            ):
                rules.normalize_input({**original, "summary_intent": intent})
        source = rules.normalize_input(original)
        triage = rules.triage(source)
        policy = rules.evaluate_policy(source, triage)
        with self.assertRaisesRegex(InvalidInput, "summary_intent"):
            rules.resolve(
                {**source, "summary_intent": {"role": "Order.Supervisor"}}, triage, policy
            )

    def setUp(self):
        self.rules = OrderResolutionRules()

    def test_low_and_high_refunds_are_deterministic(self):
        low = self.rules.validate(payload())
        high = self.rules.validate(payload(order_id="ORDER-HIGH", amount="185.00", delay_days=5))
        self.assertEqual(
            (
                low["proposal"]["action"],
                low["proposal"]["amount"],
                low["proposal"]["approval_required"],
            ),
            ("partial_refund_10", "7.90", False),
        )
        self.assertEqual(
            (
                high["proposal"]["action"],
                high["proposal"]["amount"],
                high["proposal"]["approval_required"],
            ),
            ("partial_refund_10", "18.50", True),
        )

    def test_damaged_item_proposes_one_approval_gated_replacement(self):
        result = self.rules.validate(
            payload(
                order_id="ORDER-DAMAGED",
                issue="damaged_item",
                delay_days=None,
                policy_id="POLICY-DAMAGED@1",
            )
        )
        self.assertEqual(result["proposal"]["action"], "replacement_shipment")
        self.assertTrue(result["proposal"]["approval_required"])
        self.assertNotIn("amount", result["proposal"])

    def test_missing_conflicting_and_invalid_evidence_fail_explicitly(self):
        cases = []
        missing = payload()
        missing["policy_evidence"] = []
        cases.append((missing, "policy_evidence_missing"))
        conflict = payload()
        conflict["policy_evidence"].append(dict(conflict["policy_evidence"][0]))
        cases.append((conflict, "policy_evidence_conflict"))
        invalid = payload()
        invalid["policy_evidence"][0]["digest_valid"] = False
        cases.append((invalid, "policy_evidence_invalid"))
        for value, code in cases:
            with self.subTest(code=code):
                result = self.rules.validate(value)
                self.assertEqual(result["resolution_failure"], code)
                self.assertIsNone(result["proposal"])


class OrderResolutionServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_summary_intent_cannot_replay_a_legacy_request(self):
        body = {**payload(), "summary_intent": "payment_summary"}
        actor = Principal("tenant", "owner", frozenset({"workflow.write"}), frozenset())
        store = Mock()
        store.create.side_effect = IdempotencyDigestConflict("request digest differs")
        host = SimpleNamespace(start=AsyncMock(), supports_summary_intent=True)
        with patch.dict(os.environ, {"ORDER_RESOLUTION_TOOL_MCP_ENABLED": "true"}):
            service = OrderResolutionService(
                store, host, OrderResolutionRules(), CaseAccessPolicy()
            )
        with self.assertRaises(IdempotencyDigestConflict):
            await service.submit(actor, "reviewer", body, "identity-test")
        store.create.assert_called_once()
        self.assertEqual(store.create.call_args.args[2]["summary_intent"], "payment_summary")
        host.start.assert_not_awaited()

    async def test_unavailable_summary_is_rejected_before_case_creation(self):
        body = {**payload(), "summary_intent": "payment_summary"}
        actor = Principal("tenant", "owner", frozenset({"workflow.write"}), frozenset())
        for enabled in ("false", "true"):
            with self.subTest(enabled=enabled):
                store = Mock(approval_mode="assigned_reviewer")
                host = SimpleNamespace(start=AsyncMock())
                with patch.dict(os.environ, {"ORDER_RESOLUTION_TOOL_MCP_ENABLED": enabled}):
                    service = OrderResolutionService(
                        store, host, OrderResolutionRules(), CaseAccessPolicy()
                    )
                with self.assertRaises(ToolReadUnavailable):
                    await service.submit(actor, "reviewer", body, "summary-test")
                with self.assertRaises(AccessDenied):
                    await service.submit(actor, actor.subject, body, "self-review")
                store.create.assert_not_called()
                host.start.assert_not_awaited()

    async def test_enabled_tools_do_not_bind_a_request_without_summary_intent(self):
        actor = Principal("tenant", "owner", frozenset({"workflow.write"}), frozenset())
        case = SimpleNamespace(id=uuid4(), status="created")
        store = Mock(approval_mode="assigned_reviewer")
        store.create.return_value = store.get.return_value = case
        host = SimpleNamespace(start=AsyncMock())
        with patch.dict(os.environ, {"ORDER_RESOLUTION_TOOL_MCP_ENABLED": "true"}):
            service = OrderResolutionService(
                store, host, OrderResolutionRules(), CaseAccessPolicy()
            )
        self.assertIs(await service.submit(actor, "reviewer", payload(), "ordinary-test"), case)
        self.assertEqual(store.create.call_args.kwargs, {})
        host.start.assert_awaited_once_with(case.id, actor)

    async def test_unrelated_create_conflicts_do_not_trigger_fallback(self):
        body = payload()
        body["policy_evidence"][0]["note"] = "ignored for valid evidence"
        actor = Principal("tenant", "owner", frozenset({"workflow.write"}), frozenset())
        for preceding_digest_mismatch in (False, True):
            with self.subTest(preceding_digest_mismatch=preceding_digest_mismatch):
                store = Mock()
                host = SimpleNamespace(start=AsyncMock())
                fake_case = SimpleNamespace(id=uuid4(), status="completed")
                errors = [Conflict("request claim differs"), fake_case]
                if preceding_digest_mismatch:
                    errors.insert(0, IdempotencyDigestConflict("request digest differs"))
                store.create.side_effect = errors
                store.get.return_value = fake_case
                service = OrderResolutionService(
                    store, host, OrderResolutionRules(), CaseAccessPolicy()
                )
                with self.assertRaisesRegex(Conflict, "request claim differs"):
                    await service.submit(actor, "reviewer", body, "identity-test")
                self.assertEqual(store.create.call_count, 2 if preceding_digest_mismatch else 1)
                host.start.assert_not_awaited()

    async def test_legacy_digest_fallback_does_not_store_a_precomputed_proposal(self):
        body = payload()
        body["policy_evidence"][0]["note"] = "ignored for valid evidence"
        actor = Principal("tenant", "owner", frozenset({"workflow.write"}), frozenset())
        store = Mock()
        host = SimpleNamespace(start=AsyncMock())
        fake_case = SimpleNamespace(id=uuid4(), status="created")
        store.create.side_effect = [
            IdempotencyDigestConflict("canonical mismatch"),
            IdempotencyDigestConflict("source mismatch"),
            fake_case,
        ]
        store.get.return_value = fake_case
        service = OrderResolutionService(store, host, OrderResolutionRules(), CaseAccessPolicy())
        self.assertIs(await service.submit(actor, "reviewer", body, "legacy-test"), fake_case)
        self.assertEqual(store.create.call_count, 3)
        for call in store.create.call_args_list:
            self.assertNotIn("proposal", call.args[2])
            self.assertEqual(call.args[2]["policy_evidence"], body["policy_evidence"])
        host.start.assert_awaited_once_with(fake_case.id, actor)


class OrderResolutionWorkflowTests(unittest.IsolatedAsyncioTestCase):
    async def test_native_workflow_auto_completes_low_risk_proposal(self):
        normalized = OrderResolutionRules().validate(payload())
        case_id = uuid4()
        case = Case(
            id=case_id,
            tenant_id="tenant",
            owner_id="owner",
            reviewer_id="reviewer",
            payload=normalized,
            status="created",
            decision=None,
            request_id=None,
            checkpoint_id=None,
            terminal_checkpoint_id=None,
            execution_complete=False,
            failure_code=None,
        )
        store = FakeStore(case)
        workflow = build_order_resolution_workflow(store, object())
        outputs = []
        async for event in workflow.run({"case_id": str(case_id)}, stream=True):
            if event.type == "output":
                outputs.append(event.data)
        self.assertEqual(outputs, [{"case_id": str(case_id), "decision": "automatic"}])
        self.assertEqual(store.automatic, 1)

    async def test_native_workflow_resumes_with_structured_decision(self):
        normalized = OrderResolutionRules().validate(
            payload(order_id="ORDER-HIGH", amount="185.00", delay_days=5)
        )
        case_id = uuid4()
        case = Case(
            id=case_id,
            tenant_id="tenant",
            owner_id="owner",
            reviewer_id="reviewer",
            payload=normalized,
            status="created",
            decision=None,
            request_id=None,
            checkpoint_id=None,
            terminal_checkpoint_id=None,
            execution_complete=False,
            failure_code=None,
        )
        store = FakeStore(case)
        workflow = build_order_resolution_workflow(store, object())
        request_id = None
        async for event in workflow.run({"case_id": str(case_id)}, stream=True):
            if event.type == "request_info":
                request_id = event.request_id
        self.assertIsNotNone(request_id)
        store.bind_decision(request_id)
        response = OrderResolutionDecision(
            case_id=case_id,
            proposal_version=1,
            action="partial_refund_10",
            destination_id="synthetic-refund",
            handle=request_id,
            channel="api",
            decision="approved",
        )
        outputs = []
        async for event in workflow.run(
            responses={request_id: response},
            stream=True,
        ):
            if event.type == "output":
                outputs.append(event.data)
        self.assertEqual(outputs, [{"case_id": str(case_id), "decision": "approved"}])
        self.assertEqual(store.decisions, [True])

    async def test_native_workflow_uses_injected_hosted_request_identity(self):
        normalized = OrderResolutionRules().validate(
            payload(order_id="ORDER-HIGH", amount="185.00", delay_days=5)
        )
        case_id = uuid4()
        case = Case(
            id=case_id,
            tenant_id="tenant",
            owner_id="owner",
            reviewer_id="reviewer",
            payload=normalized,
            status="created",
            decision=None,
            request_id=None,
            checkpoint_id=None,
            terminal_checkpoint_id=None,
            execution_complete=False,
            failure_code=None,
        )
        workflow = build_order_resolution_workflow(FakeStore(case), object())
        events = []
        async for event in workflow.run(
            {
                "case_id": str(case_id),
                "request_id": "hosted-request-1",
                "conversation_id": "hosted-conversation-1",
            },
            stream=True,
        ):
            if event.type == "request_info":
                events.append(event)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].request_id, "hosted-request-1")
        self.assertEqual(
            events[0].data,
            {
                "case_id": str(case_id),
                "conversation_id": "hosted-conversation-1",
            },
        )


if __name__ == "__main__":
    unittest.main()
