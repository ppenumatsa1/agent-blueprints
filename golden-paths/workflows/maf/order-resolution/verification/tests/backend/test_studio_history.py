import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from app.domain.errors import AccessDenied
from app.domain.models import Case, HistoryCandidate, Principal
from app.order_resolution.approval_policy import OrderResolutionAccessPolicy
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.service import OrderResolutionService
from app.order_resolution.studio import StudioProjection


class HistoryStore:
    def __init__(self, candidates):
        self.candidates = candidates
        self.finish_hosted_policy_failure = Mock()
        self.get_current_proposal = Mock(return_value=None)
        self.projections = {}

    def list_history(self, actor, status, cursor, limit):
        rows = [
            row
            for row in self.candidates
            if (status is None or row.case.status == status)
            and (
                cursor is None or (row.created_at, row.case.id) < (cursor.created_at, cursor.row_id)
            )
        ]
        return rows[:limit], len(rows) > limit

    def get(self, case_id):
        return next(row.case for row in self.candidates if row.case.id == case_id)

    def get_history_projection(self, actor, case_ids):
        return {
            case_id: self.projections[case_id]
            for case_id in case_ids
            if case_id in self.projections
        }


class StudioHistoryTests(unittest.TestCase):
    def setUp(self):
        self.actor = Principal("tenant", "owner", frozenset({"workflow.read"}), frozenset())
        self.rules = OrderResolutionRules()
        payload = {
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
        self.case = Case(
            id=uuid4(),
            tenant_id="tenant",
            owner_id="owner",
            reviewer_id="reviewer",
            payload=payload,
            status="failed",
            decision=None,
            request_id=None,
            checkpoint_id=None,
            terminal_checkpoint_id=None,
            execution_complete=False,
            failure_code="policy_evidence_missing",
        )
        self.now = datetime.now(timezone.utc)
        self.release = Event()
        self.addCleanup(self.release.set)
        self.host = Mock()

        def stalled(*_args):
            self.release.wait(0.2)
            raise TimeoutError("simulated stalled Foundry response read")

        self.host.completed_policy_failure.side_effect = stalled

    def make_projection(self, cases):
        candidates = [
            HistoryCandidate(case, self.now - timedelta(seconds=i), self.now)
            for i, case in enumerate(cases)
        ]
        self.store = HistoryStore(candidates)
        self.store.projections = {case.id: (case, None) for case in cases}
        self.service = OrderResolutionService(
            self.store, self.host, self.rules, OrderResolutionAccessPolicy(), hosted_mode=True
        )
        return StudioProjection(self.service)

    def test_incomplete_failure_does_not_wait_for_foundry_or_write(self):
        projection = self.make_projection([self.case])
        page = projection.history(self.actor, status="failed", cursor=None, limit=1)
        self.assertEqual(len(page.items), 1)
        self.assertEqual(page.items[0].id, self.case.id)
        self.assertFalse(page.items[0].execution_complete)
        self.assertEqual(page.items[0].input_summary, "Late delivery · 5 days late")
        self.host.completed_policy_failure.assert_not_called()
        self.store.finish_hosted_policy_failure.assert_not_called()
        self.store.get_current_proposal.assert_not_called()

    def test_non_list_read_still_reconciles_authorized_policy_failure(self):
        self.make_projection([self.case])
        self.host.completed_policy_failure.side_effect = None
        self.host.completed_policy_failure.return_value = ("conversation", "response")
        completed = replace(self.case, execution_complete=True)
        self.store.get = Mock(side_effect=[self.case, completed])
        with self.assertRaises(AccessDenied):
            self.service.read(replace(self.actor, tenant_id="other"), self.case.id)
        self.host.completed_policy_failure.assert_not_called()
        self.store.get = Mock(side_effect=[self.case, completed])
        self.assertTrue(self.service.read(self.actor, self.case.id).execution_complete)
        self.host.completed_policy_failure.assert_called_once_with(
            self.case.id, "policy_evidence_missing"
        )
        self.store.finish_hosted_policy_failure.assert_called_once_with(
            self.case.id, "conversation", "response"
        )

    def test_pagination_policy_filter_and_shared_approval(self):
        second = replace(self.case, id=uuid4(), status="pending", failure_code=None)
        foreign = replace(self.case, id=uuid4(), tenant_id="other")
        unrelated = replace(self.case, id=uuid4(), owner_id="other", reviewer_id="other")
        shared = replace(
            self.case, id=uuid4(), owner_id="other", reviewer_id=None, approval_mode="app_users"
        )
        projection = self.make_projection([foreign, self.case, unrelated, second, shared])
        first = projection.history(self.actor, status=None, cursor=None, limit=1)
        self.assertEqual([item.id for item in first.items], [self.case.id])
        self.assertIsNotNone(first.next_cursor)
        page = projection.history(self.actor, status=None, cursor=first.next_cursor, limit=1)
        self.assertEqual([item.id for item in page.items], [second.id])
        self.assertIsNone(page.next_cursor)
        shared_actor = Principal(
            "tenant",
            "someone",
            frozenset({"workflow.read", "workflow.write", "workflow.approve"}),
            frozenset({"Workflow.User"}),
        )
        page = projection.history(shared_actor, status=None, cursor=None, limit=10)
        self.assertEqual([item.id for item in page.items], [shared.id])
        with self.assertRaises(AccessDenied):
            projection.history(
                replace(self.actor, scopes=frozenset()), status=None, cursor=None, limit=1
            )

    def test_proposal_binding_and_reauthorization_after_page_selection(self):
        second = replace(self.case, id=uuid4(), status="pending", failure_code=None)
        projection = self.make_projection([self.case, second])
        expected = self.rules.validate(self.case.payload)["proposal"]
        proposal = SimpleNamespace(
            case_id=str(self.case.id),
            tenant_id=self.case.tenant_id,
            owner_id=self.case.owner_id,
            reviewer_id=self.case.reviewer_id,
            proposal_version=expected["version"],
            action=expected["action"],
            destination_id=expected["destination_id"],
            input_digest=expected["input_digest"],
            policy_evidence_digest=expected["policy_evidence_digest"],
            policy_version=expected["policy_id"],
            approval_required=expected["approval_required"],
        )
        self.store.projections[self.case.id] = (self.case, proposal)
        self.store.projections[second.id] = (replace(second, tenant_id="other"), None)
        page = projection.history(self.actor, status=None, cursor=None, limit=10)
        self.assertEqual([item.id for item in page.items], [self.case.id])
        self.assertEqual(page.items[0].approval_required, expected["approval_required"])
        proposal.input_digest = "f" * 64
        page = projection.history(self.actor, status=None, cursor=None, limit=10)
        self.assertIsNone(page.items[0].approval_required)


if __name__ == "__main__":
    unittest.main()
