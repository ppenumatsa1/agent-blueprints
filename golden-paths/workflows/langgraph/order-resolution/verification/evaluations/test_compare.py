import copy
import unittest

from compare import compare, load_dataset


class CompareTests(unittest.TestCase):
    def test_dataset_ids_are_qualified_and_differ(self):
        evaluation = load_dataset("evaluation-v1")
        scenario = load_dataset("scenario-v1")
        self.assertNotEqual(
            evaluation["ORS-007"]["title"], scenario["ORS-007"]["title"]
        )
        self.assertNotEqual(
            evaluation["ORS-009"]["title"], scenario["ORS-009"]["title"]
        )

    def test_denial_requires_real_invocation_and_zero_projection(self):
        case = load_dataset("evaluation-v1")["ORS-009"]
        observed = {"id": case["id"], **copy.deepcopy(case["expected"])}
        self.assertEqual(
            compare("evaluation-v1", [observed])[0]["checks"]["protected_read"],
            "unverified",
        )
        observed["protected_read"] = {
            "invoked": True,
            "tool": "get_payment_summary",
            "authorization": "denied",
            "projection_calls": 0,
        }
        self.assertEqual(
            compare("evaluation-v1", [observed])[0]["checks"]["protected_read"],
            "passed",
        )
        observed["protected_read"]["invoked"] = False
        self.assertEqual(
            compare("evaluation-v1", [observed])[0]["checks"]["protected_read"],
            "failed",
        )
        observed["protected_read"]["invoked"] = True
        observed["protected_read"]["projection_calls"] = 1
        self.assertEqual(
            compare("evaluation-v1", [observed])[0]["checks"]["protected_read"],
            "failed",
        )
        observed["protected_read"]["projection_calls"] = False
        self.assertEqual(
            compare("evaluation-v1", [observed])[0]["checks"]["protected_read"],
            "failed",
        )

    def test_mismatch_and_absent_dimensions_do_not_pass(self):
        result = compare("scenario-v1", [{"id": "ORS-001", "business_outcome": {}}])[0]
        self.assertEqual(result["checks"]["business_outcome"], "failed")
        self.assertEqual(result["checks"]["technical_execution"], "unverified")
        self.assertEqual(result["model_quality"], "unverified")

    def test_unknown_duplicate_and_empty_results_rejected(self):
        for observations in ([], [{"id": "not-a-case"}], [{"id": "ORS-001"}] * 2):
            with self.assertRaises(ValueError):
                compare("evaluation-v1", observations)


if __name__ == "__main__":
    unittest.main()
