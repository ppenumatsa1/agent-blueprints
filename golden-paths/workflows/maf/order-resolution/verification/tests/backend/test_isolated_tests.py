import unittest
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.errors import install_exception_handlers
from app.api.routes.isolated_tests import router
from app.domain.models import Principal
from app.infrastructure.identity import AuthenticatedRequest
from app.order_resolution.isolated_tests import IsolatedCatalog, run_case


def catalog():
    return IsolatedCatalog.model_validate(
        {
            "schema_version": "workflow-isolated-tests/1",
            "status": "available",
            "scope": "proposal_rules",
            "scenario_set": "order-resolution-spec/0.1.0",
            "cases": [
                {
                    "id": "ORS-001",
                    "title": "synthetic proposal rule",
                    "payload": {
                        "order": {
                            "id": "ORDER-FIXTURE",
                            "amount": "79.00",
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
                    },
                    "fields": [],
                    "expected": {
                        "proposal_authoritative": True,
                        "proposed_action": {
                            "type": "partial_refund_10",
                            "currency": "USD",
                            "amount": "7.90",
                        },
                        "approval_required": False,
                        "failure_code": None,
                    },
                    "runnable": True,
                    "not_covered": ["Foundry/Azure execution", "durable effects"],
                }
            ],
        }
    )


class IsolatedTests(unittest.TestCase):
    def test_real_rule_check_is_repeatable_without_network_or_persistence(self):
        with patch("socket.create_connection", side_effect=AssertionError("Network forbidden")):
            first = run_case(catalog(), "ORS-001")
            second = run_case(catalog(), "ORS-001")
        self.assertEqual(first, second)
        self.assertEqual(first.status, "passed")
        self.assertEqual(first.scope, "proposal_rules")
        self.assertTrue(first.not_covered)
        self.assertEqual(len(first.checks), 4)

    def test_wrong_oracle_fails_instead_of_replacing_observed_output(self):
        fixtures = catalog()
        fixtures.cases[0].expected.proposed_action["amount"] = "99.00"
        result = run_case(fixtures, "ORS-001")
        self.assertEqual(result.status, "failed")
        action = next(check for check in result.checks if check.name == "proposed_action")
        self.assertEqual(action.observed["amount"], "7.90")
        self.assertFalse(action.passed)

    def test_unsupported_integration_case_is_not_passed(self):
        fixtures = catalog()
        fixtures.cases[0].runnable = False
        result = run_case(fixtures, "ORS-001")
        self.assertEqual(result.status, "not_covered")
        self.assertEqual(result.checks, [])

    def test_missing_policy_matches_real_failure(self):
        fixtures = catalog()
        case = fixtures.cases[0]
        case.payload["policy_evidence"] = []
        case.expected.proposal_authoritative = False
        case.expected.proposed_action = None
        case.expected.approval_required = None
        case.expected.failure_code = "policy_evidence_missing"
        result = run_case(fixtures, "ORS-001")
        self.assertEqual(result.status, "passed")
        self.assertEqual(result.checks[-1].observed, "policy_evidence_missing")


class IsolatedApiTests(unittest.TestCase):
    def setUp(self):
        self.app = FastAPI()
        install_exception_handlers(self.app)
        self.app.include_router(router, prefix="/api")
        self.app.state.identity = Mock()
        self.app.state.identity.authenticate.return_value = AuthenticatedRequest(
            Principal(
                "fixture-tenant", "fixture-reader", frozenset({"workflow.read"}), frozenset()
            ),
            "fixture-token",
        )
        self.client = TestClient(self.app)
        self.headers = {"Authorization": "Bearer fixture-token"}

    def test_no_auth_or_read_scope_cannot_load_or_run_fixtures(self):
        path = "/api/studio/tests/ORS-001/run"
        with patch("app.api.routes.isolated_tests.load_catalog") as load:
            self.assertEqual(self.client.post(path).status_code, 401)
            self.app.state.identity.authenticate.return_value = AuthenticatedRequest(
                Principal("fixture-tenant", "fixture-reader", frozenset(), frozenset()),
                "fixture-token",
            )
            self.assertEqual(self.client.post(path, headers=self.headers).status_code, 403)
            self.assertEqual(
                self.client.get("/api/studio/tests", headers=self.headers).status_code, 403
            )
            load.assert_not_called()

    def test_authorized_run_requires_no_workflow_service(self):
        with patch("app.api.routes.isolated_tests.load_catalog", return_value=catalog()):
            response = self.client.post("/api/studio/tests/ORS-001/run", headers=self.headers)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["scope"], "proposal_rules")
            self.assertEqual(response.json()["status"], "passed")
            self.assertTrue(response.json()["not_covered"])
            self.assertEqual(
                self.client.post("/api/studio/tests/ORS-099/run", headers=self.headers).status_code,
                404,
            )

    def test_catalog_failure_is_explicit_without_private_error_content(self):
        with (
            patch(
                "app.api.routes.isolated_tests.load_catalog",
                side_effect=OSError("PRIVATE-FILE-CANARY"),
            ),
            self.assertLogs("app.api.routes.isolated_tests", level="WARNING") as logs,
        ):
            response = self.client.get("/api/studio/tests", headers=self.headers)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("PRIVATE-FILE-CANARY", response.text + str(logs.output))
