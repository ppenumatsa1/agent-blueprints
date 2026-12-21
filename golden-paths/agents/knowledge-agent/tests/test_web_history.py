import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx2
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from openai import OpenAI, PermissionDeniedError

from knowledge_agent.preflight import ReadFailure
from knowledge_agent.web.history import (
    MAX_HISTORY_ITEMS,
    HistoryMessage,
    conversation_history,
    history_messages,
)
from knowledge_agent.web.identity import SignInRequired


def message(role: str, text: str, annotations: list | None = None) -> dict:
    return {
        "type": "message",
        "role": role,
        "status": "completed",
        "content": [
            {
                "type": "input_text" if role == "user" else "output_text",
                "text": text,
                "annotations": annotations or [],
            }
        ],
    }


def retrieval(original: str, title: str | None = None) -> dict:
    return {
        "type": "mcp_call",
        "name": "knowledge_base_retrieve",
        "server_label": "knowledge",
        "status": "completed",
        "error": None,
        "output": json.dumps(
            {
                "documents": [
                    {
                        "id": "native-record",
                        "url": "https://synthetic.search.windows.net/document",
                        "content": json.dumps(
                            {
                                "chunk_id": "not-a-join",
                                "chunk": "Private tool text must not be shown",
                                "item_url": original,
                                **({"title": title} if title is not None else {}),
                            }
                        ),
                    }
                ]
            }
        ),
    }


def annotation() -> dict:
    return {
        "type": "url_citation",
        "title": "<script>unsafe title</script>",
        "url": "https://synthetic.search.windows.net/document",
        "start_index": 0,
        "end_index": 1,
    }


@override_settings(
    PROJECT_ENDPOINT="https://synthetic.services.ai.azure.com/api/projects/test",
    AGENT_NAME="synthetic",
    AGENT_VERSION="1",
    SHAREPOINT_HOST="synthetic.sharepoint.com",
)
class WebHistoryTests(TestCase):
    def setUp(self) -> None:
        self.user = get_user_model().objects.create_user(username="synthetic-user-a")
        self.client.force_login(self.user)

    def test_native_messages_keep_order_and_bind_citations_only_within_their_turn(self) -> None:
        original = {**annotation(), "url": "https://synthetic.sharepoint.com/first"}
        kb = {
            **annotation(),
            "url": "https://synthetic.search.windows.net/knowledgebases/kb/mcp?api-version=preview",
        }
        items = [
            message("user", "First question"),
            retrieval("https://synthetic.sharepoint.com/first"),
            {"type": "reasoning", "summary": "Hidden reasoning must not be shown"},
            message("assistant", "First answer", [annotation()]),
            message("user", "Follow-up"),
            message("assistant", "Second answer", [annotation(), original, kb]),
        ]
        with self.settings(KB_MCP_ENDPOINT=kb["url"]):
            result = history_messages(items)
        self.assertEqual(
            [entry.text for entry in result],
            [
                "First question",
                "First answer",
                "Follow-up",
                "Second answer",
            ],
        )
        self.assertEqual(result[1].citations[0].url, "https://synthetic.sharepoint.com/first")
        self.assertEqual(result[3].citations, ())
        self.assertNotIn("Private tool", repr(result))
        self.assertNotIn("Hidden reasoning", repr(result))

    @patch("knowledge_agent.web.views.conversation_history")
    def test_url_labels_use_escaped_native_names_only_from_the_current_turn(
        self, history: Mock
    ) -> None:
        url_annotation = annotation()
        url_annotation["title"] = url_annotation["url"]
        result = history_messages(
            [
                message("user", "First question"),
                retrieval("https://synthetic.sharepoint.com/first", "<script>First.pdf</script>"),
                message("assistant", "First answer", [url_annotation]),
                message("user", "Second question"),
                retrieval("https://synthetic.sharepoint.com/second", "Second.pdf"),
                message("assistant", "Second answer", [url_annotation]),
                message("user", "Third question"),
                message("assistant", "Third answer", [url_annotation]),
            ]
        )
        self.assertEqual(result[1].citations[0].name, "<script>First.pdf</script>")
        self.assertEqual(result[1].citations[0].url, "https://synthetic.sharepoint.com/first")
        self.assertEqual(result[3].citations[0].name, "Second.pdf")
        self.assertEqual(result[3].citations[0].url, "https://synthetic.sharepoint.com/second")
        self.assertEqual(result[5].citations, ())
        history.return_value = result
        response = self.client.get("/history")
        self.assertContains(response, "&lt;script&gt;First.pdf&lt;/script&gt;")
        self.assertContains(response, "Second.pdf")
        self.assertNotContains(response, "<script>First.pdf</script>")
        self.assertNotContains(response, "synthetic.search.windows.net")

    @patch("knowledge_agent.web.history.token")
    @patch("knowledge_agent.web.history.AIProjectClient")
    def test_items_use_only_session_conversation_same_delegation_and_native_pagination(
        self, project: Mock, token: Mock
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        runtime.conversations.items.list.return_value = iter(
            [
                Mock(model_dump=Mock(return_value=message("user", "Earlier"))),
                Mock(model_dump=Mock(return_value=message("assistant", "Later"))),
            ]
        )
        request = SimpleNamespace(session={"agent_conversation_id": "owned-native"})
        result = conversation_history(request)
        self.assertEqual([entry.text for entry in result], ["Earlier", "Later"])
        runtime.conversations.items.list.assert_called_once_with(
            "owned-native",
            order="asc",
            limit=100,
            extra_headers={"x-agent-version-override": "1"},
        )
        self.assertEqual(token.call_count, 2)
        self.assertIs(project.call_args.kwargs["credential"].request, request)
        runtime.responses.create.assert_not_called()
        runtime.conversations.create.assert_not_called()

    @patch("knowledge_agent.web.history.token")
    @patch("knowledge_agent.web.history.AIProjectClient")
    def test_empty_session_does_not_read_or_create_native_history(
        self, project: Mock, token: Mock
    ) -> None:
        self.assertEqual(conversation_history(SimpleNamespace(session={})), ())
        project.assert_not_called()
        token.assert_not_called()

    @patch("knowledge_agent.web.history.token", side_effect=SignInRequired("Expired delegation"))
    @patch("knowledge_agent.web.history.AIProjectClient")
    def test_expired_delegation_stops_before_any_history_read(
        self, project: Mock, token: Mock
    ) -> None:
        with self.assertRaises(SignInRequired):
            conversation_history(SimpleNamespace(session={"agent_conversation_id": "owned-native"}))
        project.assert_not_called()

    @patch("knowledge_agent.web.history.token")
    @patch("knowledge_agent.web.history.AIProjectClient")
    def test_pinned_sdk_follows_native_pages_in_ascending_order(
        self, project: Mock, token: Mock
    ) -> None:
        requests: list[httpx2.Request] = []

        def transport(request: httpx2.Request) -> httpx2.Response:
            requests.append(request)
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.url.params["order"], "asc")
            self.assertEqual(request.headers["x-agent-version-override"], "1")
            after = request.url.params.get("after")
            if after is None:
                body = {
                    "data": [{"id": "native-user-item", **message("user", "First")}],
                    "has_more": True,
                    "last_id": "native-user-item",
                }
            else:
                self.assertEqual(after, "native-user-item")
                body = {
                    "data": [{"id": "native-answer-item", **message("assistant", "Second")}],
                    "has_more": False,
                    "last_id": "native-answer-item",
                }
            return httpx2.Response(200, json=body)

        with OpenAI(
            api_key="synthetic",
            base_url="https://synthetic.invalid/",
            http_client=httpx2.Client(transport=httpx2.MockTransport(transport)),
            max_retries=0,
        ) as runtime:
            project.return_value.__enter__.return_value.get_openai_client.return_value = runtime
            result = conversation_history(
                SimpleNamespace(session={"agent_conversation_id": "owned-native"})
            )
        self.assertEqual([entry.text for entry in result], ["First", "Second"])
        self.assertEqual(len(requests), 2)

    @patch("knowledge_agent.web.history.token")
    @patch("knowledge_agent.web.history.AIProjectClient")
    def test_items_iterator_limit_is_explicit_not_partial_history(
        self, project: Mock, token: Mock
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        runtime.conversations.items.list.return_value = (
            Mock(model_dump=Mock(return_value=message("user", "Question")))
            for _ in range(MAX_HISTORY_ITEMS + 1)
        )
        with self.assertRaises(ReadFailure) as failure:
            conversation_history(SimpleNamespace(session={"agent_conversation_id": "owned-native"}))
        self.assertEqual(failure.exception.code, "ConversationHistoryTooLarge")

    @patch("knowledge_agent.web.views.conversation_history")
    def test_history_requires_signin_and_rejects_all_caller_targets(self, history: Mock) -> None:
        self.assertEqual(Client().get("/history").status_code, 401)
        self.assertEqual(self.client.post("/history", {}).status_code, 405)
        for field in ("conversation_id", "after", "user"):
            self.assertEqual(self.client.get("/history", {field: "foreign"}).status_code, 400)
        history.assert_not_called()

    @patch("knowledge_agent.web.views.conversation_history")
    def test_visible_history_is_ordered_escaped_and_not_stored_in_session(
        self, history: Mock
    ) -> None:
        history.return_value = history_messages(
            [
                message("user", "Earlier <img src=x>"),
                retrieval("https://synthetic.sharepoint.com/first"),
                message("assistant", "Later <script>body</script>", [annotation()]),
            ]
        )
        response = self.client.get("/history")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Current conversation history")
        self.assertContains(response, "&lt;img src=x&gt;")
        self.assertContains(response, "&lt;script&gt;body&lt;/script&gt;")
        self.assertContains(response, "&lt;script&gt;unsafe title&lt;/script&gt;")
        self.assertContains(response, 'href="https://synthetic.sharepoint.com/first"')
        self.assertLess(response.content.index(b"Earlier"), response.content.index(b"Later"))
        self.assertNotContains(response, "Private tool text")
        self.assertNotIn("history", self.client.session)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertContains(response, '<form action="/" method="post">', count=2)

    @patch("knowledge_agent.web.history.token")
    @patch("knowledge_agent.web.history.AIProjectClient")
    @patch("knowledge_agent.web.views.documents", return_value=[])
    def test_two_users_get_only_their_native_session_history_and_reset_detaches_one(
        self, documents: Mock, project: Mock, token: Mock
    ) -> None:
        second = Client()
        second.force_login(get_user_model().objects.create_user(username="synthetic-user-b"))
        for client, conversation in ((self.client, "native-a"), (second, "native-b")):
            session = client.session
            session["agent_conversation_id"] = conversation
            session.save()
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        runtime.conversations.items.list.side_effect = lambda conversation, **kwargs: iter(
            [
                Mock(model_dump=Mock(return_value=message("assistant", conversation + " answer"))),
            ]
        )
        a = self.client.get("/history")
        b = second.get("/history")
        self.assertContains(a, "native-a answer")
        self.assertNotContains(a, "native-b answer")
        self.assertContains(b, "native-b answer")
        self.assertNotContains(b, "native-a answer")
        self.client.post("/", {"action": "reset"})
        empty = self.client.get("/history")
        self.assertContains(empty, "No messages in the current conversation.")
        self.assertNotIn("agent_conversation_id", self.client.session)
        self.assertEqual(second.session["agent_conversation_id"], "native-b")
        self.assertEqual(runtime.conversations.items.list.call_count, 2)

    @patch("knowledge_agent.web.views.conversation_history")
    def test_history_errors_are_explicit_and_never_leak_provider_text(self, history: Mock) -> None:
        error = PermissionDeniedError(
            "Private provider detail",
            response=httpx2.Response(
                403, request=httpx2.Request("GET", "https://synthetic.invalid")
            ),
            body=None,
        )
        for failure in (ReadFailure(None, "Private-code"), error):
            with self.subTest(failure=type(failure).__name__):
                history.side_effect = failure
                with self.assertLogs("knowledge_agent.web.views", level="WARNING") as logs:
                    response = self.client.get("/history")
                self.assertEqual(response.status_code, 503)
                self.assertContains(
                    response, "Conversation history is unavailable.", status_code=503
                )
                self.assertNotIn("Private", response.content.decode() + "\n".join(logs.output))
        history.side_effect = SignInRequired("Private credential detail")
        response = self.client.get("/history")
        self.assertEqual(response.status_code, 401)
        self.assertContains(response, "No history is available.", status_code=401)

    def test_invalid_incomplete_or_oversized_history_never_returns_partial_text(self) -> None:
        for bad in (
            {**message("assistant", "Partial"), "status": "in_progress"},
            {**message("assistant", "Missing status"), "status": None},
            {**message("assistant", "Malformed"), "content": "not blocks"},
            {**message("assistant", "Empty"), "content": []},
            message("assistant", "x" * (64 * 1024 + 1)),
            {
                **message("assistant", "Wrong role content"),
                "content": [{"type": "input_text", "text": "wrong"}],
            },
            {**retrieval("https://synthetic.sharepoint.com/first"), "status": "failed"},
        ):
            with self.subTest(bad_type=bad["type"]), self.assertRaises(ReadFailure):
                history_messages([message("user", "Earlier"), bad, message("assistant", "Later")])
        with self.assertRaises(ReadFailure):
            history_messages([message("assistant", "x" * (64 * 1024))] * 5)
        with self.assertRaises(ReadFailure):
            history_messages(
                [
                    message("user", "Earlier"),
                    {
                        **retrieval("https://synthetic.sharepoint.com/first"),
                        "status": "failed",
                    },
                ]
            )

    def test_whitespace_native_result_uses_same_neutral_answer_not_unverified_native_text(
        self,
    ) -> None:
        blank = {**retrieval("https://synthetic.sharepoint.com/first"), "output": " "}
        result = history_messages(
            [
                message("user", "Restricted?"),
                blank,
                message("assistant", "Must not display ungrounded text", [annotation()]),
            ]
        )
        self.assertEqual(
            result[-1],
            HistoryMessage(
                "assistant",
                "I couldn't find accessible information for that question.",
            ),
        )
