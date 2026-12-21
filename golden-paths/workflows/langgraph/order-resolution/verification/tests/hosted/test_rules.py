import unittest

from order_resolution_langgraph.rules import evaluate_policy, normalize, resolve, triage


def candidate(amount="100.00", issue="late_delivery", evidence=True):
    order = {"id": "order-1", "amount": amount, "currency": "USD", "issue": issue}
    if issue == "late_delivery":
        order["delay_days"] = 4
    policy_id = "POLICY-LATE@1" if issue == "late_delivery" else "POLICY-DAMAGED@1"
    payload = {
        "order": order,
        "policy_evidence": (
            [{"policy": policy_id, "current": True, "applicable": True, "digest_valid": True}]
            if evidence
            else []
        ),
    }
    source = normalize(payload)
    category = triage(source)
    return resolve(source, category, evaluate_policy(source, category))


class RulesTest(unittest.TestCase):
    def test_refund_threshold_and_rounding(self):
        automatic = candidate("99.99")
        self.assertEqual(automatic["proposal"]["amount"], "10.00")
        self.assertFalse(automatic["proposal"]["approval_required"])
        self.assertTrue(candidate("100.00")["proposal"]["approval_required"])

    def test_replacement_and_missing_evidence(self):
        replacement = candidate("5.00", "damaged_item")
        self.assertEqual(replacement["proposal"]["action"], "replacement_shipment")
        self.assertTrue(replacement["proposal"]["approval_required"])
        failed = candidate(evidence=False)
        self.assertIsNone(failed["proposal"])
        self.assertEqual(failed["resolution_failure"], "policy_evidence_missing")

    def test_evidence_booleans_and_invalid_amount_are_rejected(self):
        source = normalize({
            "order": {
                "id": "order-1", "amount": "5.00", "currency": "USD",
                "issue": "late_delivery", "delay_days": 4,
            },
            "policy_evidence": [
                {"policy": "POLICY-LATE@1", "current": 1, "applicable": True, "digest_valid": True}
            ],
        })
        self.assertEqual(evaluate_policy(source, triage(source)), {"failure": "policy_evidence_invalid"})
        source["order"]["amount"] = "NaN"
        with self.assertRaises(ValueError):
            normalize(source)


if __name__ == "__main__":
    unittest.main()
