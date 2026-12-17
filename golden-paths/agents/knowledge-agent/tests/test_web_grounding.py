import json

from django.test import SimpleTestCase

from knowledge_agent.preflight import ReadFailure
from knowledge_agent.web.grounding import native_grounding
from knowledge_agent.web.services import source_url


def call(payload: str) -> dict[str, object]:
    return {
        "type": "mcp_call",
        "server_label": "knowledge",
        "name": "knowledge_base_retrieve",
        "status": "completed",
        "error": None,
        "output": payload,
    }


def record(**changes: object) -> dict[str, object]:
    return {
        "id": "native-0",
        "content": "Synthetic supporting passage.",
        "title": "<script>Native title</script>",
        "url": "https://synthetic.sharepoint.com/source.pdf",
        "metadata": "{}",
        "knowledgeSourceIndex": 0,
    } | changes


class NativeGroundingTests(SimpleTestCase):
    def test_native_record_binds_body_and_actual_uri_without_remapping_marker(self) -> None:
        rows = [record(), record(id="native-1", content="Second chunk.")]
        with self.assertLogs("knowledge_agent.web.grounding", level="INFO") as logs:
            result = native_grounding([call(json.dumps({"documents": rows}))], source_url)
        assert result is not None
        self.assertEqual(result.record_count, 2)
        self.assertEqual(
            result.sources,
            (("<script>Native title</script>", "https://synthetic.sharepoint.com/source.pdf"),),
        )
        self.assertNotIn("Synthetic", logs.output[0])
        self.assertNotIn("sharepoint", logs.output[0])
        self.assertNotIn("native-0", logs.output[0])
        self.assertNotIn("Native title", logs.output[0])

    def test_only_exact_native_source_metadata_keys_can_replace_backing_index_url(self) -> None:
        for metadata in (
            {"metadata_spo_item_weburi": "https://synthetic.sharepoint.com/hr.pdf"},
            {"item_url": "https://synthetic.sharepoint.com/hr.pdf"},
            {"sourceData": {"item_url": "https://synthetic.sharepoint.com/hr.pdf"}},
        ):
            with self.subTest(path=list(metadata)):
                result = native_grounding(
                    [
                        call(
                            json.dumps(
                                {
                                    "documents": [
                                        record(
                                            url="https://synthetic.search.windows.net/mcp",
                                            metadata=json.dumps(metadata),
                                        )
                                    ]
                                }
                            )
                        )
                    ],
                    source_url,
                )
                assert result is not None
                self.assertEqual(result.sources[0][1], "https://synthetic.sharepoint.com/hr.pdf")

    def test_empty_native_result_is_explicit_but_unknown_payload_is_not_empty(self) -> None:
        for payload in ("\n", " ", "[]", '{"documents":[]}'):
            with self.subTest(payload=repr(payload)):
                result = native_grounding([call(payload)], source_url)
                assert result is not None
                self.assertEqual(result.record_count, 0)
                self.assertEqual(result.sources, ())
        for payload in ("{}", "private-unparseable-canary", '{"documents":null}', "[NaN]"):
            with self.subTest(payload=payload), self.assertRaises(ReadFailure):
                native_grounding([call(payload)], source_url)

    def test_invalid_or_conflicting_sources_do_not_become_a_successful_empty_answer(self) -> None:
        bad_rows = (
            record(content=""),
            record(id=""),
            record(url="javascript:alert(1)"),
            record(url="https://synthetic.sharepoint.com.attacker.invalid/a"),
            record(url="https://synthetic.sharepoint.com:8443/a"),
            record(url="https://user@synthetic.sharepoint.com/a"),
            record(metadata='{"item_url":"https://synthetic.sharepoint.com/different.pdf"}'),
            record(metadata='{"item_url":"https://synthetic.sharepoint.com/source.pdf",'),
            record(metadata='{"item_url":null,"item_url":null}'),
            record(
                url="https://synthetic.search.windows.net/mcp",
                metadata='{"content":"https://synthetic.sharepoint.com/fabricated.pdf"}',
            ),
        )
        for row in bad_rows:
            with self.subTest(row=list(row)), self.assertRaises(ReadFailure):
                native_grounding([call(json.dumps({"documents": [row]}))], source_url)

    def test_duplicate_json_members_and_conflicting_native_ids_are_rejected(self) -> None:
        for payload in (
            '{"documents":[],"documents":[]}',
            json.dumps(
                {"documents": [record(), record(content="Conflicting passage with same ID.")]}
            ),
        ):
            with self.subTest(payload_length=len(payload)), self.assertRaises(ReadFailure):
                native_grounding([call(payload)], source_url)

    def test_source_rejection_receipt_contains_only_fixed_fields_and_counts(self) -> None:
        payload = json.dumps(
            {
                "documents": [
                    record(
                        url="https://private-url-canary.invalid/source",
                        metadata=json.dumps(
                            {
                                "private_identifier_key_canary": "private-value-canary",
                                "sourceData": {"private_nested_identifier_key_canary": "private"},
                            }
                        ),
                    )
                ]
            }
        )
        with (
            self.assertLogs("knowledge_agent.web.grounding", level="WARNING") as logs,
            self.assertRaises(ReadFailure),
        ):
            native_grounding([call(payload)], source_url)
        self.assertNotIn("private", logs.output[0])
        receipt = json.loads(logs.records[0].getMessage())
        self.assertEqual(receipt["candidate_count"], 0)
        self.assertEqual(receipt["metadata_uri_string_count"], 0)
        self.assertEqual(receipt["source_data_uri_string_count"], 0)

    def test_failed_or_nonstring_native_call_is_not_an_empty_retrieval(self) -> None:
        for change in (
            {"status": "failed"},
            {"error": {"message": "private-canary"}},
            {"output": []},
        ):
            with self.subTest(change=list(change)), self.assertRaises(ReadFailure):
                native_grounding([call("[]") | change], source_url)
