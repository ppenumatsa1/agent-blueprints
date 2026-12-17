import json
import unittest
from types import SimpleNamespace

from knowledge_agent.iq_diagnostics import MAX_ITEMS, MAX_JSON_LENGTH, summarize_mcp_calls


def call(output: str = "[]", **overrides: object) -> SimpleNamespace:
    return SimpleNamespace(
        **(
            {
                "type": "mcp_call",
                "status": "completed",
                "server_label": "knowledge",
                "name": "knowledge_base_retrieve",
                "error": None,
                "arguments": json.dumps({"query_variants": ["private question"]}),
                "output": output,
            }
            | overrides
        )
    )


class McpDiagnosticsTests(unittest.TestCase):
    def test_recognizes_examples_without_disclosing_values(self) -> None:
        output = json.dumps(
            [{"ref_id": "private", "title": "private", "terms": "", "content": "secret"}]
        )
        summary = summarize_mcp_calls([call(output)])[0]
        self.assertEqual(summary["arguments_schema"], "valid")
        self.assertEqual(summary["output_shape"], "grounding_example_array")
        self.assertEqual(summary["array_length"], 1)
        self.assertNotIn("private", str(summary))
        self.assertNotIn("secret", str(summary))
        self.assertEqual(summarize_mcp_calls([call()])[0]["output_shape"], "empty_array")

    def test_errors_unknown_and_unexpected_arrays_never_look_empty(self) -> None:
        for item in (
            call("\n"),
            call("[]", status="failed"),
            call("[]", error={"message": "secret"}),
            call("[]", server_label="other"),
            call("[]", name="other"),
            call("x" * (MAX_JSON_LENGTH + 1)),
        ):
            with self.subTest(item=item):
                summary = summarize_mcp_calls([item])[0]
                self.assertEqual(summary["output_shape"], "unknown")
                self.assertIsNone(summary["array_length"])
        malformed = summarize_mcp_calls([call('[{"error":"private"},1]')])[0]
        self.assertEqual(malformed["output_shape"], "other_array")
        self.assertEqual(malformed["array_length"], 2)

    def test_arguments_and_inspection_are_bounded(self) -> None:
        bad = call(arguments='{"query_variants":["a"],"secret":"value"}')
        self.assertEqual(summarize_mcp_calls([bad])[0]["arguments_schema"], "invalid")
        large = call(arguments="x" * 4097)
        self.assertEqual(summarize_mcp_calls([large])[0]["arguments_schema"], "unknown")
        items = [SimpleNamespace(type="message")] * MAX_ITEMS + [call()]
        self.assertEqual(summarize_mcp_calls(items)[0]["kind"], "truncated")
        self.assertEqual(summarize_mcp_calls([]), [])


if __name__ == "__main__":
    unittest.main()
