import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from pydantic import ValidationError

from app.api.studio_schemas import ObservationBatch, StepEvent
from app.domain.errors import AccessDenied
from app.domain.models import Case, Principal
from app.domain.policy import CaseAccessPolicy
from app.order_resolution.durability import Proposal
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.studio import StudioProjection, _input_summary


def event(**changes):
    return {
        "event_id": uuid4(),
        "stage_instance_id": uuid4(),
        "invocation_id": uuid4(),
        "phase": "start",
        "stage": "authorization",
        "state": "started",
        "created_at": datetime.now(timezone.utc),
        **changes,
    }


class StudioContractsTests(unittest.TestCase):
    def test_events_reject_sensitive_fields_fake_identifiers_and_unbound_batches(self):
        for changes in (
            {"payload": {"secret": "not-allowed"}},
            {"trace_id": "0" * 32, "span_id": "0" * 16},
            {"trace_id": "1" * 32},
            {"error_type": "https://unsafe.example/query?secret=value", "state": "failed"},
            {"error_type": "RuntimeError"},
            {"created_at": datetime.now()},
            {"stage": "rag"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                StepEvent.model_validate(event(**changes))
        item = StepEvent.model_validate(event())
        with self.assertRaises(ValidationError):
            ObservationBatch(
                batch_id=uuid4(),
                conversation_id="bound",
                invocation_id=uuid4(),
                phase="start",
                capture_status="complete",
                events=[item],
            )
        with self.assertRaises(ValidationError):
            ObservationBatch(
                batch_id=uuid4(),
                conversation_id="bound",
                invocation_id=item.invocation_id,
                phase="start",
                capture_status="complete",
                events=[item, item],
            )

    def test_summary_never_projects_identifiers_evidence_or_extra_input(self):
        self.assertEqual(
            _input_summary(
                {
                    "order": {"id": "private-id", "issue": "late_delivery", "delay_days": 5},
                    "policy_evidence": [{"private": "evidence"}],
                    "secret": "hidden",
                }
            ),
            "Late delivery · 5 days late",
        )
        self.assertEqual(
            _input_summary({"order": {"issue": "late_delivery", "delay_days": 10**100}}),
            "Late delivery",
        )

    def fixture(self, *, status="pending", decision=None):
        rules = OrderResolutionRules()
        payload = rules.validate(
            {
                "order": {
                    "id": "private-order",
                    "amount": "150.00",
                    "currency": "USD",
                    "issue": "late_delivery",
                    "delay_days": 5,
                },
                "policy_evidence": [
                    {
                        "policy": "POLICY-LATE@1",
                        "current": True,
                        "applicable": True,
                        "digest_valid": True,
                    }
                ],
            }
        )
        case = Case(
            id=uuid4(),
            tenant_id="tenant",
            owner_id="owner",
            reviewer_id="reviewer",
            payload=payload,
            status=status,
            decision=decision,
            request_id="native-handle",
            checkpoint_id=None,
            terminal_checkpoint_id=None,
            execution_complete=False,
            failure_code=None,
        )
        value = payload["proposal"]
        import hashlib

        proposal = Proposal(
            case_id=str(case.id),
            proposal_version=value["version"],
            tenant_id=case.tenant_id,
            owner_id=case.owner_id,
            reviewer_id=case.reviewer_id,
            input_digest=value["input_digest"],
            policy_evidence_digest=value["policy_evidence_digest"],
            policy_version=value["policy_id"],
            action=value["action"],
            destination_id=value["destination_id"],
            approval_required=value["approval_required"],
            reason_codes=tuple(value["reason_codes"]),
            decision_handle_digest=hashlib.sha256(case.request_id.encode()).hexdigest(),
            decision_expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
            decision_channel="api",
        )
        store = Mock()
        store.get_current_proposal.return_value = proposal
        store.verified_studio_actions.return_value = []
        policy = CaseAccessPolicy()

        def read(actor, case_id):
            self.assertEqual(case_id, case.id)
            policy.authorize_read(actor, case)
            return case

        service = SimpleNamespace(
            store=store, rules=rules, policy=policy, read=read, hosted_mode=False
        )
        actor = Principal(
            "tenant",
            "reviewer",
            frozenset({"workflow.read", "workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )
        return StudioProjection(service), case, proposal, actor

    def test_proposals_are_not_receipts_and_decisions_require_current_actor_and_binding(self):
        projection, case, proposal, actor = self.fixture()
        view = projection.view(actor, case.id)
        self.assertEqual(view.latest_output.state, "awaiting_review")
        self.assertEqual(view.latest_output.verified_actions, [])
        self.assertTrue(view.decision_availability.allowed)
        self.assertNotIn("private-order", view.model_dump_json())
        projection.store.acceptance_snapshot.assert_not_called()
        owner = replace(actor, subject="owner")
        self.assertEqual(
            projection.view(owner, case.id).decision_availability.reason, "not_authorized"
        )
        projection.store.get_current_proposal.return_value = replace(
            proposal, decision_expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)
        )
        self.assertEqual(
            projection.view(actor, case.id).decision_availability.reason, "proposal_expired"
        )
        projection.store.get_current_proposal.return_value = replace(
            proposal, input_digest="f" * 64
        )
        view = projection.view(actor, case.id)
        self.assertEqual(view.latest_output.state, "unavailable")
        self.assertFalse(view.decision_availability.allowed)

    def test_denied_reads_cannot_fetch_proposals_or_verified_actions(self):
        projection, case, _, actor = self.fixture()
        with self.assertRaises(AccessDenied):
            projection.view(replace(actor, tenant_id="other"), case.id)
        projection.store.get_current_proposal.assert_not_called()
        projection.store.verified_studio_actions.assert_not_called()

    def test_verified_action_rejection_and_failure_states_remain_distinct(self):
        projection, case, _, actor = self.fixture(status="completed", decision="approved")
        projection.store.verified_studio_actions.return_value = [
            {"type": "partial_refund_10", "amount": "15.00", "currency": "USD", "quantity": None}
        ]
        self.assertEqual(projection.view(actor, case.id).latest_output.state, "applied")
        self.assertFalse(projection.view(actor, case.id).decision_availability.allowed)
        projection, case, _, actor = self.fixture(status="completed", decision="rejected")
        self.assertEqual(projection.view(actor, case.id).latest_output.state, "rejected")
        projection, case, _, actor = self.fixture(status="failed")
        self.assertEqual(projection.view(actor, case.id).latest_output.state, "failed")


if __name__ == "__main__":
    unittest.main()
