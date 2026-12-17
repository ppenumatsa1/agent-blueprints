import json
import unittest
from types import SimpleNamespace

from knowledge_agent.iq_diagnostics import (
    MAX_ITEMS,
    MAX_JSON_LENGTH,
    MAX_RECORDS,
    MAX_STRUCTURE_ITEMS,
    native_mcp_error_present,
    summarize_mcp_calls,
)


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
    def test_adapter_counts_are_exact_bounded_and_do_not_export_native_values(self) -> None:
        expected = {
            "hr": ["private-handbook.pdf"],
            "finance": ["private-invoice.pdf"],
            "operations": ["private-procedure.docx"],
        }
        records = [
            {
                "id": "private-record-id",
                "content": "private body",
                "title": title,
                "url": "https://private.invalid/document",
                "metadata": '{"private-key":"private-value"}',
                "knowledgeSourceIndex": index,
            }
            for title, index in (
                ("private-handbook.pdf", 0),
                ("private-invoice.pdf", 1),
                ("private-procedure.docx", 9),
                ("private-invoice.pdf.extra", True),
                ("PRIVATE-HANDBOOK.PDF", 10),
                ("private-other.pdf", "private-index"),
            )
        ]
        summary = summarize_mcp_calls(
            [call(json.dumps({"documents": records}))], expected_titles=expected
        )[0]
        self.assertEqual(summary["parsed_contract"], "named_agent_documents")
        self.assertEqual(summary["grounding_record_count"], 6)
        self.assertEqual(
            summary["records_by_source_index"],
            {**dict.fromkeys(map(str, range(10)), 0), "0": 1, "1": 1, "9": 1, "other": 3},
        )
        self.assertEqual(
            summary["records_by_title_group"],
            {"finance": 1, "hr": 1, "operations": 1, "other": 3},
        )
        self.assertIs(summary["embedded_error_present"], False)
        self.assertIs(summary["output_whitespace_only"], False)
        self.assertIsNone(summary["reference_count"])
        self.assertNotIn("private", json.dumps(summary).lower())

    def test_adapter_empty_is_distinct_from_unknown_and_error_results(self) -> None:
        empty = summarize_mcp_calls([call('{"documents":[]}')])[0]
        self.assertEqual(empty["grounding_record_count"], 0)
        self.assertEqual(sum(empty["records_by_source_index"].values()), 0)
        for item in (
            call("\n"),
            call('{"documents":null}'),
            call('{"documents":[{"id":"private","content":null}]}'),
            call('{"documents":[{"id":"private","content":"body","error":"private"}]}'),
            call('{"documents":[]} trailing'),
            call('{"documents":[]}', status="failed"),
            call('{"documents":[]}', arguments='{"wrong":"private"}'),
            call('{"documents":[]}', name="private"),
            call(json.dumps({"documents": [{"id": "x", "content": "x"}] * (MAX_RECORDS + 1)})),
        ):
            with self.subTest(item=item):
                summary = summarize_mcp_calls([item])[0]
                self.assertIsNone(summary["grounding_record_count"])
                self.assertIsNone(summary["records_by_source_index"])
                self.assertIsNone(summary["records_by_title_group"])
        self.assertTrue(summarize_mcp_calls([call("\n")])[0]["output_whitespace_only"])
        self.assertTrue(
            summarize_mcp_calls([call('{"documents":[{"id":"x","content":"x","isError":true}]}')])[
                0
            ]["embedded_error_present"]
        )

    def test_adapter_groups_require_complete_unambiguous_configuration_and_titles(self) -> None:
        record = {"id": "private", "content": "private", "title": "same.pdf"}
        for expected in (
            None,
            {"hr": ["same.pdf"], "finance": ["other.pdf"]},
            {"hr": ["same.pdf"], "finance": ["same.pdf"], "operations": ["third.docx"]},
        ):
            summary = summarize_mcp_calls(
                [call(json.dumps({"documents": [record]}))], expected_titles=expected
            )[0]
            self.assertEqual(summary["grounding_record_count"], 1)
            self.assertIsNone(summary["records_by_title_group"])
        record.pop("title")
        summary = summarize_mcp_calls(
            [call(json.dumps({"documents": [record]}))],
            expected_titles={"hr": ["a.pdf"], "finance": ["b.pdf"], "operations": ["c.docx"]},
        )[0]
        self.assertIsNone(summary["records_by_title_group"])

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

    def test_native_content_wrapper_matches_only_fixed_metadata_titles(self) -> None:
        records = [
            {"ref_id": "private", "metadata_spo_item_name": "finance.pdf"},
            {"ref_id": "different", "metadata_spo_item_name": "finance.pdf"},
            {"ref_id": "unknown", "metadata_spo_item_name": "other.pdf"},
        ]
        result = {"result": {"content": [{"type": "text", "text": json.dumps(records)}]}}
        items = [call(json.dumps(result))]
        summary = summarize_mcp_calls(
            items, expected_titles={"finance": ["finance.pdf"], "hr": ["hr.pdf"]}
        )[0]
        self.assertEqual(summary["output_shape"], "non_array")
        self.assertIsNone(summary["array_length"])
        self.assertEqual(summary["payload_path"], "result_content_text")
        self.assertEqual(summary["grounding_record_count"], 3)
        self.assertEqual(summary["finance_title_matches"], 2)
        self.assertEqual(summary["hr_title_matches"], 0)
        self.assertEqual(summary["unmatched_title_records"], 1)
        self.assertIsNone(summary["reference_count"])
        self.assertIs(native_mcp_error_present(items), False)
        for value in ("private", "finance.pdf", "other.pdf", "different", "unknown"):
            if value != "unknown":
                self.assertNotIn(value, str(summary))

    def test_documented_retrieve_shape_inside_structured_content(self) -> None:
        records = [{"ref_id": "private", "title": "finance.pdf"}]
        payload = {
            "response": [
                {"role": "assistant", "content": [{"type": "text", "text": json.dumps(records)}]}
            ],
            "activity": [{"id": 7, "type": "searchIndex", "knowledgeSourceName": "private"}],
            "references": [
                {
                    "id": "private",
                    "type": "searchIndex",
                    "activitySource": 7,
                    "docKey": "private",
                    "sourceData": None,
                }
            ],
        }
        wrapped = {
            "structuredContent": payload,
            "content": [{"type": "text", "text": json.dumps(payload)}],
        }
        summary = summarize_mcp_calls([call(json.dumps(wrapped))])[0]
        self.assertEqual(summary["payload_path"], "structured_content")
        self.assertEqual(summary["parsed_contract"], "retrieve_response")
        self.assertEqual(summary["grounding_record_count"], 1)
        self.assertEqual(summary["activity_count"], 1)
        self.assertEqual(summary["reference_count"], 1)
        self.assertIsNone(summary["finance_title_matches"])
        self.assertNotIn("private", str(summary))

    def test_embedded_errors_dominate_completed_outer_call(self) -> None:
        for payload, category in (
            (
                {
                    "result": {
                        "isError": True,
                        "content": [{"type": "text", "text": "private error"}],
                    }
                },
                "tool_error",
            ),
            (
                {"content": [{"type": "text", "text": '{"error":{"message":"private"}}'}]},
                "explicit_error",
            ),
            (
                {
                    "structuredContent": {
                        "response": [],
                        "activity": [
                            {"id": 0, "type": "searchIndex", "error": {"message": "private"}}
                        ],
                    }
                },
                "activity_error",
            ),
            ({"error": {"code": -32602, "message": "private"}}, "explicit_error"),
            (
                {
                    "content": [
                        {"type": "text", "text": "[]"},
                        {"type": "text", "text": '{"isError":true}'},
                    ]
                },
                "tool_error",
            ),
        ):
            with self.subTest(category=category):
                items = [call(json.dumps(payload))]
                summary = summarize_mcp_calls(items)[0]
                self.assertIs(native_mcp_error_present(items), True)
                self.assertIs(summary["embedded_error_present"], True)
                self.assertEqual(summary["error_category"], category)
                self.assertEqual(summary["parsed_contract"], "unknown")
                self.assertIsNone(summary["grounding_record_count"])
                self.assertIsNone(summary["reference_count"])
                self.assertNotIn("private", str(summary))

    def test_ambiguous_malformed_or_unsupported_wrappers_stay_unknown(self) -> None:
        for output in (
            '{"result":{"content":[]},"content":[]}',
            '{"content":[{"type":"text","text":"[]"}],"isError":"false"}',
            '{"content":[{"type":"image","data":"private"}]}',
            '{"structuredContent":{"response":[]},"content":[{"type":"text","text":"[]"}]}',
            '{"result":{"content":[{"type":"text","text":"[]"}]},"error":null}',
            '{"content":[{"type":"text","text":"[]"}],"isError":0}',
            '{"data":[]}',
            '{"error":null,"error":{"message":"private"}}',
            "[NaN]",
            json.dumps([{"ref_id": "x", "content": "x"}] * (MAX_RECORDS + 1)),
        ):
            with self.subTest(output=output):
                items = [call(output)]
                summary = summarize_mcp_calls(items)[0]
                self.assertIsNone(native_mcp_error_present(items))
                self.assertEqual(summary["parsed_contract"], "unknown")
                self.assertIsNone(summary["grounding_record_count"])
                self.assertIsNone(summary["reference_count"])

    def test_origin_requires_exact_native_title_not_content_or_ref_id(self) -> None:
        for records in (
            [{"ref_id": "finance.pdf", "content": "finance.pdf"}],
            [{"ref_id": "0", "title": "FINANCE.PDF"}],
            [{"ref_id": "0", "title": "finance.pdf", "metadata_spo_item_name": "hr.pdf"}],
        ):
            summary = summarize_mcp_calls(
                [call(json.dumps(records))],
                expected_titles={"finance": ["finance.pdf"], "hr": ["hr.pdf"]},
            )[0]
            self.assertNotEqual(summary["finance_title_matches"], 1)
        overlap = summarize_mcp_calls(
            [call('[{"ref_id":"0","title":"same.pdf"}]')],
            expected_titles={"finance": ["same.pdf"], "hr": ["same.pdf"]},
        )[0]
        self.assertIsNone(overlap["finance_title_matches"])
        self.assertIsNone(overlap["hr_title_matches"])

    def test_known_error_detection_preserves_unknown_and_inspection_bounds(self) -> None:
        self.assertIsNone(native_mcp_error_present([call("\n")]))
        self.assertIsNone(native_mcp_error_present([call(status="in_progress")]))
        self.assertIs(native_mcp_error_present([call(error={"message": "private"})]), True)
        self.assertIs(native_mcp_error_present([call(status="failed")]), True)
        self.assertIs(
            native_mcp_error_present([call(status="failed", server_label="other")]), False
        )
        self.assertIsNone(native_mcp_error_present([call()] * MAX_ITEMS + [call(status="failed")]))
        self.assertIsNone(native_mcp_error_present([call("x" * (MAX_JSON_LENGTH + 1))]))
        self.assertIs(native_mcp_error_present([]), False)

    def test_exact_text_content_observes_only_fixed_types_without_admitting_grounding(self) -> None:
        records = [
            {
                "ref_id": "private-reference",
                "chunk": "private body",
                "item_url": "https://private.invalid/document",
                "metadata_spo_item_weburi": "https://private.invalid/original",
                "page_from": 1,
                "private-key": "private value",
            },
            {"ref_id": "another-private-reference", "chunk": None},
        ]
        payload = {"type": "text", "text": json.dumps(records), "annotations": {}, "_meta": {}}
        items = [call(json.dumps(payload))]
        summary = summarize_mcp_calls(items)[0]
        self.assertIs(summary["root_is_exact_text_content"], True)
        self.assertEqual(summary["text_json_root_type"], "array")
        self.assertEqual(summary["text_array_length"], 2)
        self.assertEqual(summary["text_array_object_count"], 2)
        fields = summary["text_array_field_types"]
        self.assertEqual(fields["ref_id"], {"string": 2})
        self.assertEqual(fields["chunk"], {"string": 1, "null": 1})
        self.assertEqual(fields["item_url"], {"string": 1, "missing": 1})
        self.assertEqual(fields["metadata_spo_item_weburi"], {"string": 1, "missing": 1})
        self.assertEqual(fields["page_from"], {"other": 1, "missing": 1})
        self.assertEqual(summary["parsed_contract"], "unknown")
        self.assertIsNone(summary["grounding_record_count"])
        self.assertIsNone(native_mcp_error_present(items))
        self.assertNotIn("private", str(summary))

    def test_text_content_observation_rejects_ambiguous_shape_and_bounds_records(self) -> None:
        for payload in (
            {"type": "text", "text": "[]", "result": []},
            {"type": "text", "text": "[]", "annotations": "private"},
            {"type": "image", "text": "[]"},
        ):
            summary = summarize_mcp_calls([call(json.dumps(payload))])[0]
            self.assertIs(summary["root_is_exact_text_content"], False)
            self.assertEqual(summary["text_json_root_type"], "missing")
            self.assertEqual(summary["text_array_field_types"], {})
        large = {"type": "text", "text": json.dumps([{}] * (MAX_RECORDS + 1))}
        summary = summarize_mcp_calls([call(json.dumps(large))])[0]
        self.assertTrue(summary["inspection_truncated"])
        self.assertEqual(summary["text_array_length"], MAX_RECORDS + 1)
        self.assertIsNone(summary["text_array_object_count"])
        self.assertEqual(summary["text_array_field_types"], {})

    def test_structure_exposes_only_fixed_protocol_keys_not_dynamic_keys_or_values(self) -> None:
        payload = {
            "documents": [
                {
                    "content": "confidential value",
                    "https://private.invalid": 7,
                    "SyntheticSensitiveIdentifierCanary": {
                        "nestedCanary_SyntheticPrivateName": "confidential identifier"
                    },
                }
            ],
            "request_id": "confidential identifier",
        }
        summary = summarize_mcp_calls([call(json.dumps(payload))])[0]
        self.assertIn("$.documents:array[1]", summary["output_structure"])
        self.assertIn("$.documents[*].content:string", summary["output_structure"])
        self.assertIn("$.documents[*].redacted_key:other", summary["output_structure"])
        self.assertIn(
            "$.documents[*].redacted_key.redacted_key:string", summary["output_structure"]
        )
        for canary in (
            "confidential",
            "private.invalid",
            "SyntheticSensitiveIdentifierCanary",
            "nestedCanary_SyntheticPrivateName",
            "request_id",
        ):
            self.assertNotIn(canary, str(summary))
        self.assertEqual(summary["parsed_contract"], "unknown")
        broad = {f"level_{i}": {f"field_{j}": [] for j in range(16)} for i in range(16)}
        bounded = summarize_mcp_calls([call(json.dumps(broad))])[0]
        self.assertLessEqual(len(bounded["output_structure"]), MAX_STRUCTURE_ITEMS)
        self.assertTrue(bounded["structure_truncated"])


if __name__ == "__main__":
    unittest.main()
