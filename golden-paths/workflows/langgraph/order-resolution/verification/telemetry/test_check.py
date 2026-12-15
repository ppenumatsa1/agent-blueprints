import unittest

from check import correlate

TRACE = "1" * 32


def span(span_id, parent, name="", **attributes):
    return {
        "OperationId": TRACE,
        "Id": span_id,
        "ParentId": parent,
        "Name": name,
        "tableName": "AppRequests" if span_id == "api" else "AppDependencies",
        "caseId": "case-fixture",
        **attributes,
    }


def check(rows, tool="get_payment_summary", outcome="denied", effect=None):
    return correlate(
        rows, TRACE, "api", "response", "case-fixture", tool, outcome, effect
    )


class CorrelationTests(unittest.TestCase):
    def setUp(self):
        self.chain = [
            span("api", ""),
            span("client", "api"),
            span("response", "client"),
            span("graph", "response", "order_resolution.graph"),
        ]

    def test_denial_and_effect_match_their_observed_parent_chain(self):
        rows = self.chain + [
            span(
                "tool",
                "graph",
                "order_resolution.tool",
                toolName="get_payment_summary",
                toolOutcome="denied",
            ),
            span(
                "effect",
                "graph",
                "order_resolution.effect",
                effectOutcome="not_applied",
            ),
        ]
        self.assertEqual(set(check(rows, effect="not_applied").values()), {"passed"})
        self.assertEqual(check(rows, effect="applied")["effect_outcome"], "failed")

    def test_tool_no_call_cannot_pass_as_denied(self):
        self.assertEqual(check(self.chain)["tool_outcome"], "unverified")
        unauthorized = span(
            "tool",
            "api",
            "order_resolution.tool",
            toolName="get_payment_summary",
            toolOutcome="denied",
        )
        self.assertEqual(check(self.chain + [unauthorized])["tool_outcome"], "failed")

    def test_response_with_missing_parent_is_not_correlated_by_case_id(self):
        self.chain[2]["ParentId"] = "missing"
        self.assertEqual(check(self.chain)["responses_parentage"], "failed")
        self.assertEqual(check(self.chain)["graph_parentage"], "failed")


if __name__ == "__main__":
    unittest.main()
