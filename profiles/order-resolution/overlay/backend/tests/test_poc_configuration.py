import unittest
from dataclasses import replace
from uuid import uuid4

from app.domain.errors import AccessDenied
from app.domain.models import Case, Principal
from app.order_resolution.poc import poc_self_decision_enabled
from app.order_resolution.approval_policy import (
    OrderResolutionAccessPolicy,
    approval_mode,
)


class PocConfigurationTests(unittest.TestCase):
    def test_shared_case_policy_requires_admission_scopes_and_tenant(self):
        policy = OrderResolutionAccessPolicy("app_users")
        case = Case(
            id=uuid4(),
            tenant_id="tenant",
            owner_id="owner",
            reviewer_id=None,
            payload={},
            status="pending",
            decision=None,
            request_id="request",
            checkpoint_id=None,
            terminal_checkpoint_id=None,
            execution_complete=False,
            failure_code=None,
            approval_mode="app_users",
        )
        actor = Principal(
            "tenant",
            "owner",
            frozenset({"workflow.read", "workflow.write", "workflow.approve"}),
            frozenset({"Workflow.User"}),
        )
        policy.authorize_read(actor, case)
        policy.authorize_decision(actor, case)
        for denied in (
            replace(actor, tenant_id="other"),
            replace(actor, roles=frozenset()),
            replace(actor, scopes=frozenset({"workflow.approve"})),
        ):
            with self.subTest(denied=denied):
                with self.assertRaises(AccessDenied):
                    policy.authorize_read(denied, case)
                with self.assertRaises(AccessDenied):
                    policy.authorize_decision(denied, case)
        with self.assertRaises(AccessDenied):
            policy.authorize_read(actor, replace(case, approval_policy_version=2))

    def test_strict_submission_requires_a_separate_reviewer(self):
        policy = OrderResolutionAccessPolicy()
        actor = Principal(
            "tenant",
            "owner",
            frozenset({"workflow.write"}),
            frozenset({"Workflow.User"}),
        )
        with self.assertRaises(AccessDenied):
            policy.authorize_submission(actor, None)
        policy.authorize_submission(actor, "reviewer")

    def test_shared_mode_requires_isolation_and_conflicts_with_poc_self_decision(self):
        self.assertEqual(approval_mode({}), "assigned_reviewer")
        self.assertEqual(
            approval_mode(
                {
                    "ORDER_RESOLUTION_APPROVAL_MODE": "app_users",
                    "ORDER_RESOLUTION_POC_SCOPE": "isolated-development",
                }
            ),
            "app_users",
        )
        for values in (
            {"ORDER_RESOLUTION_APPROVAL_MODE": "app_users"},
            {"ORDER_RESOLUTION_APPROVAL_MODE": "invalid"},
            {
                "ORDER_RESOLUTION_APPROVAL_MODE": "app_users",
                "ORDER_RESOLUTION_POC_SCOPE": "isolated-development",
                "ORDER_RESOLUTION_POC_SELF_DECISION": "true",
            },
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                approval_mode(values)

    def test_self_decisions_are_default_off_and_require_isolated_development_scope(
        self,
    ):
        self.assertFalse(poc_self_decision_enabled({}))
        self.assertFalse(poc_self_decision_enabled({"ORDER_RESOLUTION_POC_SELF_DECISION": "false"}))
        for environment in (
            {"ORDER_RESOLUTION_POC_SELF_DECISION": "true"},
            {
                "ORDER_RESOLUTION_POC_SELF_DECISION": "true",
                "ORDER_RESOLUTION_POC_SCOPE": "production",
            },
            {
                "ORDER_RESOLUTION_POC_SELF_DECISION": "yes",
                "ORDER_RESOLUTION_POC_SCOPE": "isolated-development",
            },
        ):
            with self.subTest(environment=environment), self.assertRaises(ValueError):
                poc_self_decision_enabled(environment)
        self.assertTrue(
            poc_self_decision_enabled(
                {
                    "ORDER_RESOLUTION_POC_SELF_DECISION": "true",
                    "ORDER_RESOLUTION_POC_SCOPE": "isolated-development",
                }
            )
        )


if __name__ == "__main__":
    unittest.main()
