import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase
from openai.types.evals.runs.output_item_list_response import OutputItemListResponse, Result
from openai.types.responses.response_output_item import McpCall
from openai.types.responses.response_output_message import ResponseOutputMessage

from knowledge_agent.web.identity import SignInRequired
from knowledge_agent.web.services import Document
from tools.prepare_evaluation import evaluation_definition
from tools.run_native_evaluation import HarnessError, _review, _rows, _target

SOURCE = "https://synthetic.sharepoint.com/retrieved.pdf"
LISTED = "https://synthetic.sharepoint.com/listed.pdf"
KB = "https://synthetic.search.windows.net/knowledgebases/kb/mcp?api-version=preview"


def native_response(
    *,
    text: str = "Synthetic supported answer.",
    payload: dict[str, object] | None = None,
    citations: tuple[Document, ...] = (),
) -> SimpleNamespace:
    output: list[McpCall | ResponseOutputMessage] = []
    if payload is not None:
        output.append(
            McpCall.model_validate(
                {
                    "type": "mcp_call",
                    "id": "synthetic-call",
                    "server_label": "knowledge",
                    "name": "knowledge_base_retrieve",
                    "arguments": '{"query_variants":["Synthetic question"]}',
                    "status": "completed",
                    "output": json.dumps(payload),
                }
            )
        )
    output.append(
        ResponseOutputMessage.model_validate(
            {
                "type": "message",
                "id": "synthetic-message",
                "role": "assistant",
                "status": "completed",
                "content": [
                    {
                        "type": "output_text",
                        "text": text,
                        "annotations": [
                            {
                                "type": "url_citation",
                                "title": item.name,
                                "url": item.url,
                                "start_index": 0,
                                "end_index": 1,
                            }
                            for item in citations
                        ],
                    }
                ],
            }
        )
    )
    return SimpleNamespace(status="completed", output_text=text, output=output)


class CoreWebBoundaryTests(TestCase):
    """Compose the real views/services; only delegated and provider exits are fixtures."""

    def setUp(self) -> None:
        self.user = get_user_model().objects.create_user(username="synthetic-core-user-a")
        self.client.force_login(self.user)
        project = patch("knowledge_agent.web.services.AIProjectClient")
        self.project = project.start()
        self.addCleanup(project.stop)
        self.runtime = (
            self.project.return_value.__enter__.return_value.get_openai_client.return_value
        ).__enter__.return_value
        self.runtime.conversations.create.return_value.id = "synthetic-conversation-a"
        token = patch("knowledge_agent.web.services.token")
        self.token = token.start()
        self.addCleanup(token.stop)
        graph = patch("knowledge_agent.web.services.AzureReader.get")
        self.graph = graph.start()
        self.addCleanup(graph.stop)
        self.graph.return_value = {
            "value": [{"name": "Listing-only fixture", "file": {}, "webUrl": LISTED}]
        }
        self.payload: dict[str, object] = {
            "documents": [
                {
                    "id": "synthetic-record",
                    "content": "Synthetic supporting passage.",
                    "url": SOURCE,
                }
            ]
        }

    def test_allowed_sdk_shaped_citations_stay_separate_from_graph_listing(self) -> None:
        citations = (
            Document("Retrieved fixture", SOURCE),
            Document("Knowledge base", KB, "knowledge_base"),
        )
        self.runtime.responses.create.return_value = native_response(
            payload=self.payload, citations=citations
        )
        with self.settings(KB_MCP_ENDPOINT=KB):
            response = self.client.post("/", {"question": "Synthetic question"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["answer"].citations, citations)
        self.assertEqual(response.context["documents"], [Document("Listing-only fixture", LISTED)])
        self.assertContains(response, f'href="{SOURCE}"')
        self.assertContains(response, "Knowledge-base-native citation (not an original-file link)")
        calls = self.token.call_args_list
        self.assertEqual(
            [call.args[1] for call in calls],
            [settings.AI_SCOPES, settings.GRAPH_SCOPES, settings.GRAPH_SCOPES],
        )
        request = self.project.call_args.kwargs["credential"].request
        self.assertEqual(request.user, self.user)
        self.assertTrue(all(call.args[0] is request for call in calls))
        self.runtime.responses.create.assert_called_once()

    def test_listing_records_and_markers_do_not_supply_missing_answer_citations(self) -> None:
        self.runtime.responses.create.return_value = native_response(
            text="Synthetic answer \u30101:0\u2020source\u3011", payload=self.payload
        )
        response = self.client.post("/", {"question": "Synthetic question"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["answer"].citations, ())
        self.assertContains(response, f'href="{LISTED}"')
        self.assertNotContains(response, SOURCE)
        self.assertContains(response, "No supported source links")
        self.assertContains(response, "\u30101:0\u2020source\u3011")

    def test_empty_retrieval_overrides_text_and_annotations_but_not_independent_listing(
        self,
    ) -> None:
        self.runtime.responses.create.return_value = native_response(
            text="restricted-answer-canary",
            payload={"documents": []},
            citations=(Document("restricted-title-canary", SOURCE),),
        )
        response = self.client.post("/", {"question": "Synthetic negative question"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["answer"].text,
            "I couldn't find accessible information for that question.",
        )
        self.assertEqual(response.context["answer"].citations, ())
        self.assertNotContains(response, "restricted-")
        self.assertNotContains(response, SOURCE)
        self.assertContains(response, f'href="{LISTED}"')
        self.runtime.responses.create.assert_called_once()

    def test_failed_tool_discards_partial_answer_without_retry_or_sensitive_logs(self) -> None:
        self.runtime.responses.create.return_value = native_response(
            text="restricted-answer-canary",
            payload={"error": {"code": 403, "message": "restricted-tool-error-canary"}},
            citations=(Document("restricted-title-canary", SOURCE),),
        )
        with self.assertLogs("knowledge_agent", level="INFO") as logs:
            response = self.client.post("/", {"question": "restricted-question-canary"})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("answer", response.context)
        self.assertNotContains(response, "restricted-", status_code=503)
        self.assertNotContains(response, SOURCE, status_code=503)
        self.assertContains(response, f'href="{LISTED}"', status_code=503)
        self.assertContains(response, "No fallback or automatic retry", status_code=503)
        self.assertNotIn("restricted-", "\n".join(logs.output))
        self.assertNotIn(SOURCE, "\n".join(logs.output))
        self.assertNotIn("X-Knowledge-Diagnostic", response)
        self.runtime.responses.create.assert_called_once()
        client = self.project.return_value.__enter__.return_value.get_openai_client
        self.assertEqual(client.call_args.kwargs["max_retries"], 0)
        self.graph.assert_called_once()

    def test_lost_source_delegation_on_followup_prevents_another_native_call(self) -> None:
        self.runtime.responses.create.return_value = native_response(
            text="previous-answer-canary",
            payload=self.payload,
            citations=(Document("Retrieved fixture", SOURCE),),
        )
        self.assertEqual(self.client.post("/", {"question": "First turn"}).status_code, 200)

        def consent(request: object, scopes: list[str]) -> Mock:
            if scopes == settings.GRAPH_SCOPES:
                raise SignInRequired("restricted-consent-canary")
            return Mock()

        self.token.side_effect = consent
        response = self.client.post("/", {"question": "Follow-up"})
        self.assertEqual(response.status_code, 401)
        self.assertNotContains(response, "previous-answer-canary", status_code=401)
        self.assertNotContains(response, "restricted-consent-canary", status_code=401)
        self.assertNotContains(response, SOURCE, status_code=401)
        self.assertContains(response, "/auth/source-access", status_code=401)
        self.project.assert_called_once()
        self.runtime.responses.create.assert_called_once()
        self.graph.assert_called_once()

    def test_conversation_routing_survives_followup_and_isolates_reset_and_signout(self) -> None:
        second = Client()
        user_b = get_user_model().objects.create_user(username="synthetic-core-user-b")
        second.force_login(user_b)
        self.runtime.conversations.create.side_effect = [
            SimpleNamespace(id="synthetic-conversation-a"),
            SimpleNamespace(id="synthetic-conversation-b"),
            SimpleNamespace(id="synthetic-conversation-a-new"),
        ]
        self.runtime.responses.create.return_value = native_response()
        for browser, question in (
            (self.client, "First turn"),
            (self.client, "Follow-up"),
            (second, "Independent turn"),
        ):
            self.assertEqual(browser.post("/", {"question": question}).status_code, 200)
        self.assertEqual(self.client.post("/", {"action": "reset"}).status_code, 200)
        self.assertNotIn("agent_conversation_id", self.client.session)
        self.assertEqual(second.session["agent_conversation_id"], "synthetic-conversation-b")
        self.assertEqual(self.runtime.responses.create.call_count, 3)
        self.assertEqual(self.client.post("/", {"question": "New turn"}).status_code, 200)
        self.assertEqual(self.client.post("/auth/sign-out").status_code, 302)
        self.assertNotIn("agent_conversation_id", self.client.session)
        self.assertEqual(self.client.post("/", {"question": "Signed out"}).status_code, 401)
        self.assertEqual(second.post("/", {"question": "Own follow-up"}).status_code, 200)
        self.assertEqual(
            [call.kwargs["conversation"] for call in self.runtime.responses.create.call_args_list],
            [
                "synthetic-conversation-a",
                "synthetic-conversation-a",
                "synthetic-conversation-b",
                "synthetic-conversation-a-new",
                "synthetic-conversation-b",
            ],
        )
        self.assertEqual(self.runtime.conversations.create.call_count, 3)
        self.runtime.conversations.delete.assert_not_called()


class CoreWebEvaluationTests(SimpleTestCase):
    def test_quality_judges_cannot_replace_security_surface_memory_or_trace_cases(self) -> None:
        target = _target(
            {
                "endpoint": "https://synthetic.services.ai.azure.com/api/projects/synthetic",
                "tenant_id": "10000000-0000-4000-8000-000000000001",
                "agent_name": "synthetic-agent",
                "agent_version": "1",
                "source_revision": "a" * 40,
            }
        )
        definition = evaluation_definition("quality", judge_deployment="synthetic-judge")
        for case in ("K05", "K06", "K07", "K08", "K09"):
            with self.subTest(case=case), self.assertRaises(HarnessError):
                _rows(
                    "quality",
                    target,
                    {
                        "target": target,
                        "approved_synthetic_only": True,
                        "items": [
                            {
                                "case_id": f"{case}-01",
                                "query": "Synthetic question",
                                "response": "Synthetic answer",
                                "context": "Synthetic context",
                                "ground_truth": "Synthetic reference",
                            }
                        ],
                    },
                    definition,
                )

    def test_partial_or_ambiguous_scores_cannot_complete_the_persona_observations(self) -> None:
        definition = evaluation_definition("quality", judge_deployment="synthetic-judge")
        names = {item["name"] for item in definition["testing_criteria"]}
        scores = [Result(name=name, score=5, passed=True) for name in sorted(names)]

        def output(label: str, metrics: list[Result]) -> OutputItemListResponse:
            return OutputItemListResponse.model_construct(
                datasource_item={"case_id": label}, status="pass", results=metrics
            )

        labels = {"K04-01", "K04-02", "K04-03"}
        observed = _review(
            [output("K04-01", scores), output("K04-02", scores)], labels, "quality", names
        )
        self.assertEqual(observed["K04-03"], "unverified")
        for metrics in (
            scores[:-1],
            [*scores[:-1], scores[0]],
            [*scores[:-1], Result(name="unexpected", score=5, passed=True)],
        ):
            with self.subTest(criteria=[metric.name for metric in metrics]):
                result = _review([output("K04-01", metrics)], labels, "quality", names)
                self.assertEqual(result["K04-01"], "unverified")
        with self.assertRaises(HarnessError):
            _review(
                [output("K04-01", scores), output("K04-01", scores)],
                labels,
                "quality",
                names,
            )
