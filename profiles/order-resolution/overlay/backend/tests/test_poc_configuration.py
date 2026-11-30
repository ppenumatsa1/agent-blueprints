import unittest

from app.order_resolution.poc import poc_self_decision_enabled


class PocConfigurationTests(unittest.TestCase):
    def test_self_decisions_are_default_off_and_require_isolated_development_scope(self):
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
