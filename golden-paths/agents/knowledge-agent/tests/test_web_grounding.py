import json

from django.test import SimpleTestCase

from knowledge_agent.iq_diagnostics import MAX_JSON_LENGTH
from knowledge_agent.preflight import ReadFailure
from knowledge_agent.web.grounding import NativeGrounding, native_grounding
from knowledge_agent.web.services import (
    Document,
    citation_url,
    native_citations,
    native_original_url,
)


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
    def test_url_labels_use_only_valid_unambiguous_names_from_exact_bound_sources(self) -> None:
        lookup = "https://synthetic.search.windows.net/document"
        original = "https://synthetic.sharepoint.com/Finance/Statement.pdf"
        source = {"chunk_id": "chunk", "chunk": "Body", "item_url": original}
        output = [
            {
                "type": "message",
                "status": "completed",
                "content": [
                    {
                        "type": "output_text",
                        "text": "A",
                        "annotations": [
                            {
                                "type": "url_citation",
                                "url": lookup,
                                "title": lookup,
                                "start_index": 0,
                                "end_index": 1,
                            }
                        ],
                    }
                ],
            }
        ]
        for fields, expected in (
            ([{"title": "Statement.pdf"}], "Statement.pdf"),
            ([{"metadata_spo_item_name": "Statement.pdf"}], "Statement.pdf"),
            ([{"title": "Statement.pdf"}, {"title": "Statement.pdf"}], "Statement.pdf"),
            ([{}], "Open source document"),
            ([{"title": None}], "Open source document"),
            ([{"title": lookup}], "Open source document"),
            ([{"title": "bad\nname"}], "Open source document"),
            ([{"title": "x" * 513}], "Open source document"),
            ([{"title": "One.pdf", "metadata_spo_item_name": "Other.pdf"}], "Open source document"),
            ([{"title": "One.pdf"}, {"title": "Other.pdf"}], "Open source document"),
            ([{"title": "One.pdf"}, {}], "Open source document"),
        ):
            with self.subTest(fields=fields):
                grounding = NativeGrounding(
                    len(fields),
                    tuple(
                        record(url=lookup, content=json.dumps(source | values)) for values in fields
                    ),
                )
                self.assertEqual(
                    native_citations(output, grounding), (Document(expected, original),)
                )
        output[0]["content"][0]["annotations"][0]["title"] = "Ordinary native title"
        grounding = NativeGrounding(
            1, (record(url=lookup, content=json.dumps(source | {"title": "Other title"})),)
        )
        self.assertEqual(
            native_citations(output, grounding), (Document("Ordinary native title", original),)
        )

    def test_friendly_labels_deduplicate_chunks_of_the_same_original_document(self) -> None:
        original = "https://synthetic.sharepoint.com/Finance/Statement.pdf"
        records = []
        annotations = []
        for index in range(2):
            lookup = f"https://synthetic.search.windows.net/document-{index}"
            records.append(
                record(
                    url=lookup,
                    content=json.dumps(
                        {
                            "chunk_id": f"chunk-{index}",
                            "chunk": "Body",
                            "title": "Statement.pdf",
                            "item_url": original,
                        }
                    ),
                )
            )
            annotations.append(
                {
                    "type": "url_citation",
                    "title": lookup,
                    "url": lookup,
                    "start_index": index,
                    "end_index": index + 1,
                }
            )
        output = [
            {
                "type": "message",
                "status": "completed",
                "content": [{"type": "output_text", "text": "AB", "annotations": annotations}],
            }
        ]
        self.assertEqual(
            native_citations(output, NativeGrounding(2, tuple(records))),
            (Document("Statement.pdf", original),),
        )

    def test_native_source_data_requires_exact_unique_annotation_document_url_binding(self) -> None:
        lookup = (
            "https://synthetic.search.windows.net/indexes/hr/docs/chunk%3Done?api-version=preview"
        )
        original = "https://synthetic.sharepoint.com/HR/Policy.pdf"
        row = record(
            url=lookup,
            content=json.dumps(
                {"id": "source-item", "content": "Supporting body.", "item_url": original}
            ),
        )
        grounding = native_grounding([call(json.dumps({"documents": [row]}))])
        annotation = {"url": lookup, "start_index": 0, "end_index": 1}
        self.assertEqual(native_original_url(grounding, annotation, "A"), original)
        for changed in (
            lookup.replace("%3D", "%3d"),
            lookup + "&extra=1",
            lookup.replace("chunk%3Done", "source-item"),
        ):
            self.assertIsNone(native_original_url(grounding, annotation | {"url": changed}, "A"))
        duplicate = native_grounding(
            [call(json.dumps({"documents": [row]})), call(json.dumps({"documents": [row]}))]
        )
        self.assertEqual(native_original_url(duplicate, annotation, "A"), original)
        conflicting_row = record(
            url=lookup,
            content=json.dumps(
                {"id": "other-item", "content": "Other body.", "item_url": original + "-other"}
            ),
        )
        conflicting = native_grounding([call(json.dumps({"documents": [row, conflicting_row]}))])
        with self.assertLogs("knowledge_agent.web.services", level="WARNING") as logs:
            self.assertIsNone(native_original_url(conflicting, annotation, "A"))
        self.assertNotIn(original, "".join(logs.output))
        for indices in (
            {"start_index": -1},
            {"end_index": 2},
            {"start_index": True},
            {"end_index": 0},
            {"end_index": None},
        ):
            self.assertIsNone(native_original_url(grounding, annotation | indices, "A"))

    def test_native_source_data_rejects_malformed_oversized_and_nested_wrappers(self) -> None:
        lookup = "https://synthetic.search.windows.net/indexes/hr/docs/chunk?api-version=preview"
        original = "https://synthetic.sharepoint.com/HR/Policy.pdf"
        valid = {"id": "item", "content": "Body", "metadata_spo_item_weburi": original}
        for content in (
            "{broken",
            json.dumps([valid]),
            json.dumps(json.dumps(valid)),
            json.dumps({"sourceData": valid}),
            json.dumps(valid | {"id": ""}),
            json.dumps(valid | {"content": None}),
            json.dumps({"id": "item", "chunk": "Body", "item_url": original}),
            json.dumps({"chunk_id": "item", "chunk": "", "item_url": original}),
            '{"id":"item","content":"Body","content":"other","item_url":"private-canary"}',
            '{"id":"item","content":NaN}',
            "[" * 1000 + "0" + "]" * 1000,
            "x" * (MAX_JSON_LENGTH + 1),
        ):
            with self.subTest(length=len(content)):
                grounding = NativeGrounding(1, (record(url=lookup, content=content),))
                with self.assertLogs("knowledge_agent.web.grounding", level="WARNING") as logs:
                    self.assertIsNone(
                        native_original_url(
                            grounding, {"url": lookup, "start_index": 0, "end_index": 1}, "A"
                        )
                    )
                self.assertNotIn(original, "".join(logs.output))
                self.assertNotIn("private-canary", "".join(logs.output))

    def test_native_source_data_rejects_untrusted_or_conflicting_original_urls(self) -> None:
        lookup = "https://synthetic.search.windows.net/indexes/hr/docs/chunk?api-version=preview"
        original = "https://synthetic.sharepoint.com/HR/Policy.pdf"
        valid = {"id": "item", "content": "Body", "metadata_spo_item_weburi": original}
        for fields in (
            {"metadata_spo_item_weburi": "https://attacker.invalid/Policy.pdf"},
            {"metadata_spo_item_weburi": original.replace("https:", "http:")},
            {"metadata_spo_item_weburi": original.replace("https://", "https://user@")},
            {"metadata_spo_item_weburi": original.replace(".com/", ".com:443/")},
            {"metadata_spo_item_weburi": original + "#fragment"},
            {"metadata_spo_item_weburi": original + "\n"},
            {"item_url": original + "-other"},
            {"item_url": None},
        ):
            with self.subTest(fields=fields):
                grounding = NativeGrounding(
                    1, (record(url=lookup, content=json.dumps(valid | fields)),)
                )
                self.assertIsNone(
                    native_original_url(
                        grounding, {"url": lookup, "start_index": 0, "end_index": 1}, "A"
                    )
                )
        grounding = NativeGrounding(
            1, (record(url=lookup, content=json.dumps(valid | {"item_url": original})),)
        )
        self.assertEqual(
            native_original_url(grounding, {"url": lookup, "start_index": 0, "end_index": 1}, "A"),
            original,
        )
        chunk_source = {
            "chunk_id": "chunk",
            "title": "Source",
            "chunk": "Body",
            "item_url": original,
        }
        chunk = NativeGrounding(1, (record(url=lookup, content=json.dumps(chunk_source)),))
        self.assertEqual(
            native_original_url(chunk, {"url": lookup, "start_index": 0, "end_index": 1}, "A"),
            original,
        )

    def test_native_records_do_not_require_original_file_uris(self) -> None:
        rows = [record(), record(id="native-1", content="Second chunk.")]
        with self.assertLogs("knowledge_agent.web.grounding", level="INFO") as logs:
            result = native_grounding([call(json.dumps({"documents": rows}))])
        assert result is not None
        self.assertEqual(result.record_count, 2)
        self.assertNotIn("Synthetic", logs.output[0])
        self.assertNotIn("sharepoint", logs.output[0])
        self.assertNotIn("native-0", logs.output[0])
        self.assertNotIn("Native title", logs.output[0])

    def test_missing_or_untrusted_document_urls_are_not_an_answer_gate(self) -> None:
        for row in (
            {"id": "native", "content": "Supporting body."},
            record(url="https://synthetic.search.windows.net/mcp", metadata="opaque"),
            record(url="javascript:alert(1)", metadata='{"malformed":'),
        ):
            with self.subTest(fields=list(row)):
                result = native_grounding([call(json.dumps({"documents": [row]}))])
                assert result is not None
                self.assertEqual(result.record_count, 1)

    def test_empty_native_result_is_explicit_but_unknown_payload_is_not_empty(self) -> None:
        for payload in ("\n", " ", "[]", '{"documents":[]}'):
            with self.subTest(payload=repr(payload)):
                result = native_grounding([call(payload)])
                assert result is not None
                self.assertEqual(result.record_count, 0)
        for payload in ("{}", "private-unparseable-canary", '{"documents":null}', "[NaN]"):
            with self.subTest(payload=payload), self.assertRaises(ReadFailure):
                native_grounding([call(payload)])

    def test_invalid_native_records_do_not_become_a_successful_empty_answer(self) -> None:
        bad_rows = (
            record(content=""),
            record(id=""),
            record(isError=True),
            record(error={"message": "private-canary"}),
        )
        for row in bad_rows:
            with self.subTest(row=list(row)), self.assertRaises(ReadFailure):
                native_grounding([call(json.dumps({"documents": [row]}))])

    def test_duplicate_json_members_and_embedded_native_errors_are_rejected(self) -> None:
        for payload in (
            '{"documents":[],"documents":[]}',
            '{"documents":[],"error":{"message":"private-canary"}}',
            '{"documents":[],"isError":true}',
        ):
            with self.subTest(payload_length=len(payload)), self.assertRaises(ReadFailure):
                native_grounding([call(payload)])

    def test_native_receipt_contains_only_fixed_fields_and_counts(self) -> None:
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
        with self.assertLogs("knowledge_agent.web.grounding", level="INFO") as logs:
            native_grounding([call(payload)])
        self.assertNotIn("private", logs.output[0])
        receipt = json.loads(logs.records[0].getMessage())
        self.assertEqual(
            receipt,
            {"event": "native_grounding", "completed_calls": 1, "record_count": 1},
        )

    def test_failed_or_nonstring_native_call_is_not_an_empty_retrieval(self) -> None:
        for change in (
            {"status": "failed"},
            {"error": {"message": "private-canary"}},
            {"output": []},
        ):
            with self.subTest(change=list(change)), self.assertRaises(ReadFailure):
                native_grounding([call("[]") | change])

    def test_unexpected_mcp_call_is_not_silently_accepted(self) -> None:
        valid = call(json.dumps({"documents": [record()]}))
        for change in ({"server_label": "other"}, {"name": "other_tool"}):
            with self.subTest(change=change):
                with self.assertRaises(ReadFailure) as failure:
                    native_grounding([valid, call("[]") | change])
                self.assertEqual(failure.exception.code, "UnsupportedNativeGrounding")
        self.assertIsNone(native_grounding([{"type": "message"}]))

    def test_knowledge_base_citation_requires_exact_configured_endpoint(self) -> None:
        endpoint = "https://synthetic.search.windows.net/knowledgebases/kb/mcp?api-version=preview"
        with self.settings(KB_MCP_ENDPOINT=endpoint):
            self.assertEqual(citation_url(endpoint), (endpoint, "knowledge_base"))
            for value in (
                endpoint + "&other=1",
                endpoint.replace("/mcp?", "/mcp/other?"),
                endpoint.replace("synthetic.search.windows.net", "attacker.invalid"),
                endpoint.replace("https:", "http:"),
                endpoint.replace("https://", "https://user@"),
                endpoint.replace(".net/", ".net:443/"),
                endpoint.replace(
                    "synthetic.search", "synthetic.search.windows.net.attacker.search"
                ),
                endpoint + "#fragment",
                "https://synthetic.sharepoint.com/source\n.pdf",
                "https://synthetic.sharepoint.com.attacker.invalid/source",
                "https://user@synthetic.sharepoint.com/source",
                "https://synthetic.sharepoint.com:8443/source",
            ):
                with self.subTest(value=value):
                    self.assertIsNone(citation_url(value))
        with self.settings(KB_MCP_ENDPOINT=""):
            self.assertIsNone(citation_url(endpoint))
        for configured in (
            endpoint.replace("https://", "https://user@"),
            endpoint.replace(".net/", ".net:443/"),
            endpoint + "#",
            endpoint + "\x7f",
        ):
            with self.settings(KB_MCP_ENDPOINT=configured):
                self.assertIsNone(citation_url(configured))
