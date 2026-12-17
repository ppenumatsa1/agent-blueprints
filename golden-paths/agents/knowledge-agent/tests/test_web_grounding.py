import json

from django.test import SimpleTestCase

from knowledge_agent.preflight import ReadFailure
from knowledge_agent.web.grounding import native_grounding
from knowledge_agent.web.services import citation_url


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
