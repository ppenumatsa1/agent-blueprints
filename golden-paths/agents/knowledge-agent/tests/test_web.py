import json
import time
from runpy import run_module
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx2
import msal
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.test import Client, TestCase
from django.test.utils import override_settings
from openai import BadRequestError, PermissionDeniedError, RateLimitError
from openai.types.responses.response_output_item import McpCall
from openai.types.responses.response_output_message import ResponseOutputMessage

from knowledge_agent.iq_diagnostics import native_query_matches, summarize_mcp_calls
from knowledge_agent.preflight import ReadFailure
from knowledge_agent.web.diagnostics import (
    NativeDiagnostic,
    record_unverified,
    summarize_answer,
    summarize_native_annotations,
    summarize_native_source_references,
)
from knowledge_agent.web.identity import (
    DownstreamConsentRequired,
    SignInRequired,
    managed_identity_assertion,
    principal,
)
from knowledge_agent.web.identity import token as delegated_token
from knowledge_agent.web.services import (
    Answer,
    Document,
    annotation_url_observation,
    read_agent,
    source_url,
)
from knowledge_agent.web.services import answer as native_answer
from knowledge_agent.web.services import documents as native_documents


class WebBoundaryTests(TestCase):
    def setUp(self) -> None:
        self.user = get_user_model().objects.create_user(username="synthetic-user-a")
        self.client.force_login(self.user)

    @patch("knowledge_agent.web.identity.ManagedIdentityCredential")
    def test_managed_identity_only_authenticates_the_confidential_client(
        self, credential: Mock
    ) -> None:
        managed = credential.return_value.__enter__.return_value
        managed.get_token.return_value.token = "synthetic-assertion"  # noqa: S105
        self.assertEqual(managed_identity_assertion(), "synthetic-assertion")
        managed.get_token.assert_called_once_with("api://AzureADTokenExchange/.default")

    @override_settings(PROJECT_ENDPOINT="")
    @patch("knowledge_agent.web.services.token")
    def test_unconfigured_agent_fails_without_fabricated_answer(self, token: Mock) -> None:
        with self.assertRaises(ReadFailure) as failure:
            native_answer(Mock(), "question")
        self.assertEqual(failure.exception.code, "AgentNotConfigured")
        token.assert_not_called()

    @override_settings(DRIVE_IDS=[])
    @patch("knowledge_agent.web.services.token")
    def test_unconfigured_listing_is_not_a_successful_empty_catalog(self, token: Mock) -> None:
        with self.assertRaises(ReadFailure) as failure:
            native_documents(Mock())
        self.assertEqual(failure.exception.code, "SourcesNotConfigured")
        token.assert_not_called()

    @override_settings(DRIVE_IDS=[], SITE_PATH="/sites/Synthetic", LIST_IDS=["allowed", "denied"])
    @patch("knowledge_agent.web.services.AzureReader")
    @patch("knowledge_agent.web.services.collect")
    @patch("knowledge_agent.web.services.token")
    def test_list_drives_are_resolved_by_the_same_delegated_user(
        self, token: Mock, collect: Mock, reader: Mock
    ) -> None:
        reader.return_value.get.side_effect = [
            {"id": "native-drive-readback"},
            ReadFailure(403, "HttpError"),
        ]
        collect.return_value = [
            {"name": "Allowed", "file": {}, "webUrl": "https://synthetic.sharepoint.com/a"}
        ]
        self.assertEqual(
            native_documents(Mock()), [Document("Allowed", "https://synthetic.sharepoint.com/a")]
        )
        self.assertIn(
            "/sites/synthetic.sharepoint.com:/sites/Synthetic:/lists/allowed/drive",
            reader.return_value.get.call_args_list[0].args[0],
        )
        self.assertIn("/drives/native-drive-readback/root/children", collect.call_args.args[1])
        token.assert_called_once()

    @patch("knowledge_agent.web.views.answer")
    def test_anonymous_post_cannot_invoke_agent(self, answer: Mock) -> None:
        response = Client().post("/", {"question": "Restricted invoice?"})
        self.assertEqual(response.status_code, 401)
        answer.assert_not_called()

    @patch("knowledge_agent.web.views.read_agent")
    def test_native_read_probe_is_disabled_by_default(self, read: Mock) -> None:
        self.assertEqual(self.client.get("/diagnostics/agent-read").status_code, 404)
        read.assert_not_called()

    @override_settings(TELEMETRY_ENABLED=True, NATIVE_READ_PROBE_ENABLED=True)
    @patch("knowledge_agent.web.views.native_read_trace")
    @patch("knowledge_agent.web.views.read_agent")
    def test_native_read_probe_requires_sign_in_and_rejects_caller_targets(
        self, read: Mock, tracing: Mock
    ) -> None:
        self.assertEqual(Client().get("/diagnostics/agent-read").status_code, 401)
        self.assertEqual(
            self.client.get("/diagnostics/agent-read", {"agent_name": "other"}).status_code, 400
        )
        self.assertEqual(self.client.post("/diagnostics/agent-read").status_code, 405)
        read.assert_not_called()
        response = self.client.get("/diagnostics/agent-read")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"Native agent read completed.")
        read.assert_called_once()

    @override_settings(TELEMETRY_ENABLED=True, NATIVE_READ_PROBE_ENABLED=True)
    @patch("knowledge_agent.web.views.native_read_trace")
    @patch("knowledge_agent.web.views.read_agent")
    def test_native_read_probe_reports_fixed_failures_without_service_metadata(
        self, read: Mock, tracing: Mock
    ) -> None:
        read.side_effect = SignInRequired("private-account-canary")
        self.assertEqual(self.client.get("/diagnostics/agent-read").status_code, 401)
        read.side_effect = ReadFailure(403, "private-native-metadata-canary")
        with self.assertLogs("knowledge_agent.web.views", level="WARNING") as logs:
            response = self.client.get("/diagnostics/agent-read")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.content, b"Native agent read unavailable.")
        self.assertNotIn("private", logs.records[0].getMessage())

    @override_settings(TELEMETRY_ENABLED=True, NATIVE_READ_PROBE_ENABLED=True)
    @patch("knowledge_agent.web.tracing._handle", None)
    @patch("knowledge_agent.web.views.read_agent")
    def test_native_read_probe_fails_without_initialized_tracing(self, read: Mock) -> None:
        with self.assertLogs("knowledge_agent.web.views", level="WARNING"):
            response = self.client.get("/diagnostics/agent-read")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.content, b"Native agent read unavailable.")
        read.assert_not_called()

    @patch("knowledge_agent.web.services.DelegatedCredential")
    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    def test_native_read_uses_fixed_agent_and_same_user_without_model_execution(
        self, token: Mock, project: Mock, credential: Mock
    ) -> None:
        request = Mock()
        read_agent(request)
        token.assert_called_once_with(request, ["https://ai.azure.com/.default"])
        credential.assert_called_once_with(request)
        project.assert_called_once_with(
            endpoint="https://synthetic.services.ai.azure.com/api/projects/synthetic",
            credential=credential.return_value,
            logging_enable=False,
            allow_preview=True,
            retry_total=0,
            connection_timeout=10,
            read_timeout=20,
        )
        project.return_value.__enter__.return_value.agents.get_version.assert_called_once_with(
            agent_name="synthetic-agent", agent_version="1"
        )
        project.return_value.__enter__.return_value.get_openai_client.assert_not_called()

    @patch("knowledge_agent.web.views.answer")
    def test_caller_cannot_select_conversation_or_actor(self, answer: Mock) -> None:
        for field in ("conversation_id", "agent_conversation_id", "actor", "tenant_id"):
            response = self.client.post("/", {"question": "hello", field: "another-user"})
            self.assertEqual(response.status_code, 400)
        answer.assert_not_called()

    @patch("knowledge_agent.web.views.record_unverified")
    @patch("knowledge_agent.web.views.documents", return_value=[])
    @patch("knowledge_agent.web.views.answer", return_value=Answer("Synthetic", ()))
    def test_diagnostic_is_off_by_default(
        self, answer: Mock, documents: Mock, record: Mock
    ) -> None:
        response = self.client.post("/", {"question": "hello"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("X-Knowledge-Diagnostic", response)
        self.assertNotContains(response, "data-diagnostic-correlation")
        record.assert_not_called()

    @override_settings(MCP_DIAGNOSTIC_ENABLED=True)
    @patch("knowledge_agent.web.views.documents", return_value=[])
    @patch("knowledge_agent.web.views.answer")
    def test_diagnostic_is_correlated_allowlisted_and_never_treats_unknown_as_zero(
        self, answer: Mock, documents: Mock
    ) -> None:
        answer.side_effect = ReadFailure(503, "private-error-canary")
        with self.assertLogs("knowledge_agent.web.diagnostics", level="INFO") as logs:
            response = self.client.post("/", {"question": "private-question-canary"})
        self.assertEqual(response.status_code, 503)
        correlation = response["X-Knowledge-Diagnostic"]
        self.assertRegex(correlation, r"^[0-9a-f]{32}$")
        self.assertContains(
            response, f'data-diagnostic-correlation="{correlation}"', status_code=503
        )
        self.assertEqual(len(logs.records), 1)
        record = json.loads(logs.records[0].getMessage())
        self.assertEqual(
            record,
            {
                "event": "mcp_diagnostic",
                "correlation": correlation,
                "revision": "synthetic-revision",
                "tool_type": "unknown",
                "tool_status": "unknown",
                "parse_valid": False,
                "result_count": None,
                "reference_count": None,
                "error_category": "not_inspected",
                "mcp_calls": None,
                "answer": None,
                "annotations": None,
                "source_references": None,
                "query_matches": None,
                "conversation_reused": None,
                "native_answer_text_length": None,
                "zero_grounding_suppression_applied": None,
                "provider_error_code": None,
                "retry_after_seconds": None,
                "native_stage": "not_started",
                "upstream_status": None,
                "required_action": "unknown",
            },
        )
        self.assertNotIn("private", logs.records[0].getMessage())
        self.assertNotIn(self.user.username, logs.records[0].getMessage())

    @override_settings(MCP_DIAGNOSTIC_ENABLED=True, MCP_DIAGNOSTIC_REVISION="bad\nprivate")
    @patch("knowledge_agent.web.views.documents", return_value=[])
    @patch("knowledge_agent.web.views.answer", side_effect=SignInRequired())
    def test_diagnostic_fails_closed_for_invalid_revision_and_auth_failure(
        self, answer: Mock, documents: Mock
    ) -> None:
        with self.assertLogs("knowledge_agent.web.diagnostics", level="INFO") as logs:
            response = self.client.post("/", {"question": "hello"})
        self.assertEqual(response.status_code, 401)
        self.assertContains(
            response,
            f'data-diagnostic-correlation="{response["X-Knowledge-Diagnostic"]}"',
            status_code=401,
        )
        record = json.loads(logs.records[0].getMessage())
        self.assertEqual(record["revision"], "unknown")
        self.assertFalse(record["parse_valid"])
        self.assertIsNone(record["result_count"])

    @override_settings(MCP_DIAGNOSTIC_ENABLED=True)
    @patch("knowledge_agent.web.views.record_unverified")
    @patch("knowledge_agent.web.views.documents", return_value=[])
    def test_diagnostic_not_issued_for_anonymous_invalid_or_reset_requests(
        self, documents: Mock, record: Mock
    ) -> None:
        responses = [
            Client().post("/", {"question": "hello"}),
            self.client.post("/", {"question": ""}),
            self.client.post("/", {"action": "reset"}),
        ]
        self.assertEqual([response.status_code for response in responses], [401, 400, 200])
        for response in responses:
            self.assertNotIn("X-Knowledge-Diagnostic", response)
        record.assert_not_called()

    @override_settings(MCP_DIAGNOSTIC_ENABLED=True)
    @patch("knowledge_agent.web.views.documents", return_value=[])
    @patch("knowledge_agent.web.views.answer", return_value=Answer("Synthetic", ()))
    def test_diagnostic_correlations_are_fresh_per_authenticated_turn(
        self, answer: Mock, documents: Mock
    ) -> None:
        with self.assertLogs("knowledge_agent.web.diagnostics", level="INFO") as logs:
            first = self.client.post("/", {"question": "first"})
            second = self.client.post("/", {"question": "second"})
        first_id = first["X-Knowledge-Diagnostic"]
        second_id = second["X-Knowledge-Diagnostic"]
        self.assertNotEqual(first_id, second_id)
        self.assertEqual(
            [json.loads(record.getMessage())["correlation"] for record in logs.records],
            [first_id, second_id],
        )

    @patch("knowledge_agent.web.views.documents", return_value=[])
    @patch("knowledge_agent.web.views.answer")
    def test_expired_delegation_fails_without_fallback(self, answer: Mock, documents: Mock) -> None:
        answer.side_effect = SignInRequired("expired")
        response = self.client.post("/", {"question": "invoice?"})
        self.assertEqual(response.status_code, 401)
        documents.assert_not_called()
        self.assertNotContains(response, "invoice?", status_code=401)
        self.assertContains(response, "Document listing is unavailable.", status_code=401)
        self.assertContains(response, "/auth/source-access", status_code=401)
        self.assertNotContains(response, "No accessible documents", status_code=401)

    @patch(
        "knowledge_agent.web.views.documents",
        return_value=[Document("Accessible file", "https://synthetic.sharepoint.com/source")],
    )
    @patch("knowledge_agent.web.views.answer")
    def test_native_error_preserves_independent_listing_without_leaking_error(
        self, answer: Mock, documents: Mock
    ) -> None:
        answer.side_effect = ReadFailure(403, "Restricted-source-canary")
        with self.assertLogs("knowledge_agent.web.views", level="WARNING") as logs:
            response = self.client.post("/", {"question": "invoice?"})
        self.assertEqual(response.status_code, 503)
        self.assertNotContains(response, "Restricted-source-canary", status_code=503)
        self.assertNotIn("Restricted-source-canary", "\n".join(logs.output))
        self.assertNotIn("invoice?", "\n".join(logs.output))
        self.assertContains(response, "The agent is unavailable.", status_code=503)
        self.assertContains(response, "Accessible file", status_code=503)
        answer.assert_called_once()
        documents.assert_called_once()

    @patch("knowledge_agent.web.views.documents", side_effect=ReadFailure(500, "private-error"))
    @patch("knowledge_agent.web.views.answer")
    def test_listing_error_preserves_completed_answer_without_retry(
        self, answer: Mock, documents: Mock
    ) -> None:
        answer.return_value = Answer("Completed answer", ())
        response = self.client.post("/", {"question": "hello"})
        self.assertContains(response, "Completed answer", status_code=503)
        self.assertContains(response, "Document listing is unavailable.", status_code=503)
        self.assertNotContains(response, "private-error", status_code=503)
        answer.assert_called_once()
        documents.assert_called_once()

    @patch("knowledge_agent.web.views.documents", return_value=[])
    def test_reset_cannot_smuggle_another_conversation(self, documents: Mock) -> None:
        session = self.client.session
        session["agent_conversation_id"] = "native-private-a"
        session.save()
        response = self.client.post("/", {"action": "reset", "conversation_id": "native-private-b"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.session["agent_conversation_id"], "native-private-a")
        documents.assert_not_called()

    @patch("knowledge_agent.web.views.documents")
    @patch("knowledge_agent.web.views.answer")
    def test_model_and_filename_html_are_escaped(self, answer: Mock, documents: Mock) -> None:
        answer.return_value = Answer(
            '<script>alert("model")</script>',
            (Document("<script>source</script>", "https://synthetic.sharepoint.com/source"),),
        )
        documents.return_value = [
            Document("<img src=x onerror=alert(1)>", "https://synthetic.sharepoint.com/file")
        ]
        response = self.client.post("/", {"question": "hello"})
        self.assertContains(response, "&lt;script&gt;")
        self.assertContains(response, "&lt;img")
        self.assertNotContains(response, '<script>alert("model")</script>')
        self.assertContains(response, "&lt;script&gt;source&lt;/script&gt;")
        self.assertContains(response, 'href="https://synthetic.sharepoint.com/source"')
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(response["Referrer-Policy"], "same-origin")
        self.assertIn("frame-ancestors 'none'", response["Content-Security-Policy"])

    @patch("knowledge_agent.web.views.documents", return_value=[])
    def test_two_users_do_not_share_native_conversation_session(self, documents: Mock) -> None:
        session = self.client.session
        session["agent_conversation_id"] = "native-private-a"
        session.save()
        second = Client()
        user_b = get_user_model().objects.create_user(username="synthetic-user-b")
        second.force_login(user_b)
        response = second.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("agent_conversation_id", second.session)
        self.assertEqual(self.client.session["agent_conversation_id"], "native-private-a")

    @patch("knowledge_agent.web.views.documents", return_value=[])
    @patch("knowledge_agent.web.views.client")
    def test_signed_in_labels_are_session_bound_escaped_and_not_shown_signed_out(
        self, client: Mock, documents: Mock
    ) -> None:
        tenant = "10000000-0000-4000-8000-000000000001"
        app = client.return_value
        app.token_cache.serialize.return_value = "{}"
        clients = [Client(), Client()]
        identities = [
            ("40000000-0000-4000-8000-000000000004", "<script>Person A</script>", "a@example.test"),
            ("50000000-0000-4000-8000-000000000005", "", "b@example.test"),
        ]
        for browser, (oid, name, username) in zip(clients, identities, strict=True):
            session = browser.session
            session["auth_flow"] = {"state": "synthetic"}
            session["auth_purpose"] = "sign_in"
            session.save()
            app.acquire_token_by_auth_code_flow.return_value = {
                "id_token_claims": {
                    "tid": tenant,
                    "oid": oid,
                    "name": name,
                    "preferred_username": username,
                }
            }
            app.get_accounts.return_value = [
                {"local_account_id": oid, "realm": tenant, "home_account_id": f"home-{oid}"}
            ]
            self.assertEqual(browser.get("/auth/callback").status_code, 302)
        first = clients[0].get("/")
        second = clients[1].get("/")
        self.assertContains(first, "&lt;script&gt;Person A&lt;/script&gt;")
        self.assertNotContains(first, "<script>Person A</script>")
        self.assertContains(first, "a@example.test")
        self.assertNotContains(first, "b@example.test")
        self.assertContains(second, "Signed in as: b@example.test")
        self.assertNotContains(second, "a@example.test")
        self.assertNotContains(Client().get("/"), "Signed in as:")

    @patch("knowledge_agent.web.views.documents", return_value=[])
    @patch("knowledge_agent.web.views.client")
    def test_missing_display_and_account_name_fall_back_to_validated_actor(
        self, client: Mock, documents: Mock
    ) -> None:
        tenant = "10000000-0000-4000-8000-000000000001"
        oid = "40000000-0000-4000-8000-000000000004"
        browser = Client()
        session = browser.session
        session["auth_flow"] = {"state": "synthetic"}
        session["auth_purpose"] = "sign_in"
        session.save()
        app = client.return_value
        app.acquire_token_by_auth_code_flow.return_value = {
            "id_token_claims": {"tid": tenant, "oid": oid}
        }
        app.get_accounts.return_value = [
            {"local_account_id": oid, "realm": tenant, "home_account_id": "home-a"}
        ]
        app.token_cache.serialize.return_value = "{}"
        self.assertEqual(browser.get("/auth/callback").status_code, 302)
        self.assertContains(browser.get("/"), f"Signed in as: {tenant}:{oid}")

    def test_csrf_required_for_mutations(self) -> None:
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post("/", {"question": "hello"}).status_code, 403)
        self.assertEqual(client.post("/auth/sign-out").status_code, 403)

    def test_public_assets_resolve_only_exact_server_owned_files(self) -> None:
        client = Client()
        for name in ("app.css", "theme.js"):
            with self.subTest(asset=name):
                response = client.get(f"/assets/{name}")
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.content)
        with patch("knowledge_agent.web.views.Path.read_bytes") as read:
            for name in ("settings.py", "app.css.bak", "..%2fsettings.py", "..%5csettings.py"):
                with self.subTest(rejected=name):
                    self.assertEqual(client.get(f"/assets/{name}").status_code, 404)
            read.assert_not_called()

    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    def test_missing_source_consent_stops_before_native_runtime(
        self, token: Mock, project: Mock
    ) -> None:
        token.side_effect = [Mock(), SignInRequired("Graph consent absent")]
        diagnostic = NativeDiagnostic()
        with self.assertRaises(SignInRequired):
            native_answer(Mock(), "protected question", diagnostic)
        project.assert_not_called()
        self.assertIsNone(diagnostic.conversation_reused)
        self.assertIsNone(diagnostic.native_answer_text_length)
        self.assertIsNone(diagnostic.zero_grounding_suppression_applied)

    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    def test_native_diagnostic_records_state_and_typed_status_without_payload(
        self, token: Mock, project: Mock
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        error = PermissionDeniedError(
            "private-message-canary",
            response=httpx2.Response(
                403, request=httpx2.Request("POST", "https://private.invalid")
            ),
            body={"message": "private-body-canary", "token": "private-token-canary"},
        )
        for stage in ("conversations_create", "responses_create"):
            with self.subTest(stage=stage):
                request = Mock()
                request.session = (
                    {}
                    if stage == "conversations_create"
                    else {"agent_conversation_id": "private-conversation-canary"}
                )
                runtime.conversations.create.side_effect = error
                runtime.responses.create.side_effect = error
                diagnostic = NativeDiagnostic()
                with self.assertRaises(PermissionDeniedError):
                    native_answer(request, "private-question-canary", diagnostic)
                self.assertEqual(diagnostic.stage, stage)
                self.assertEqual(diagnostic.status, 403)
                with self.assertLogs("knowledge_agent.web.diagnostics", level="INFO") as logs:
                    record_unverified("synthetic-correlation", diagnostic)
                self.assertEqual(len(logs.records), 1)
                record = json.loads(logs.records[0].getMessage())
                self.assertEqual(record["native_stage"], stage)
                self.assertEqual(record["upstream_status"], 403)
                self.assertEqual(record["error_category"], "permission_denied")
                self.assertEqual(record["conversation_reused"], stage == "responses_create")
                self.assertIsNone(record["native_answer_text_length"])
                self.assertIsNone(record["zero_grounding_suppression_applied"])
                self.assertFalse(record["parse_valid"])
                self.assertIsNone(record["reference_count"])
                self.assertNotIn("private", logs.records[0].getMessage())

    def test_projection_diagnostic_values_are_nullable_strict_and_bounded(self) -> None:
        for reused, suppressed, length, expected in (
            (None, None, None, (None, None, None)),
            (True, False, 0, (True, False, 0)),
            (False, True, 65536, (False, True, 65536)),
            (0, 1, True, (None, None, None)),
            ("private-value", {"private": "value"}, "private-text", (None, None, None)),
            (True, False, -1, (True, False, None)),
            (False, True, 65537, (False, True, None)),
            (None, None, 1.5, (None, None, None)),
        ):
            with self.subTest(expected=expected):
                diagnostic = NativeDiagnostic()
                diagnostic.conversation_reused = reused
                diagnostic.zero_grounding_suppression_applied = suppressed
                diagnostic.native_answer_text_length = length
                with self.assertLogs("knowledge_agent.web.diagnostics", level="INFO") as logs:
                    record_unverified("synthetic-correlation", diagnostic)
                record = json.loads(logs.records[0].getMessage())
                self.assertEqual(
                    (
                        record["conversation_reused"],
                        record["zero_grounding_suppression_applied"],
                        record["native_answer_text_length"],
                    ),
                    expected,
                )
                self.assertNotIn("private", logs.records[0].getMessage())

    def test_native_diagnostic_allowlists_action_names_without_logging_error_body(self) -> None:
        action = "Microsoft.CognitiveServices/accounts/AIServices/agents/write"
        messages = [
            (f"private-principal lacks '{action}' on private-resource", action),
            ("private-principal lacks an undocumented/action", "unknown"),
            (f"private {action}/private-extension", "unknown"),
            (
                f"private {action} or Microsoft.CognitiveServices/accounts/AIServices/agents/read",
                "unknown",
            ),
        ]
        for message, expected in messages:
            with self.subTest(expected=expected, message=message):
                diagnostic = NativeDiagnostic(stage="responses_create")
                diagnostic.capture(
                    PermissionDeniedError(
                        "private-exception-canary",
                        response=httpx2.Response(
                            403, request=httpx2.Request("POST", "https://private.invalid")
                        ),
                        body={"error": {"message": message, "secret": "private-token"}},
                    )
                )
                with self.assertLogs("knowledge_agent.web.diagnostics", level="INFO") as logs:
                    record_unverified("synthetic-correlation", diagnostic)
                record = json.loads(logs.records[0].getMessage())
                self.assertEqual(record["required_action"], expected)
                self.assertNotIn("private", logs.records[0].getMessage())

    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    @patch("knowledge_agent.web.views.documents", return_value=[])
    def test_native_serialized_source_data_renders_only_exact_sdk_bound_original_links(
        self, documents: Mock, token: Mock, project: Mock
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        runtime.conversations.create.return_value.id = "synthetic-conversation"
        markers = [
            "\u30100:1\u2020source\u3011",
            "\u30100:2\u2020source\u3011",
            "\u30100:3\u2020source\u3011",
        ]
        text = f"First claim {markers[0]}. Second claim {markers[1]}. Third claim {markers[2]}."
        rows = []
        annotations = []
        for index, marker in enumerate(markers):
            lookup = (
                "https://synthetic.search.windows.net/indexes/hr/docs/"
                f"chunk%3D{index}?$select=id%2Ccontent%2Cmetadata_spo_item_weburi"
                "&api-version=2026-11-01-preview"
            )
            rows.append(
                {
                    "id": f"native-{index}",
                    "url": lookup,
                    "metadata": "opaque",
                    "content": json.dumps(
                        {
                            "chunk_id": f"chunk-{index}",
                            "title": f"Synthetic extracted source {index}.pdf",
                            "chunk": "Synthetic supporting source passage.",
                            "item_url": f"https://synthetic.sharepoint.com/HR/Policy{index}.pdf",
                        }
                        if index == 2
                        else {
                            "id": f"source-{index}",
                            "content": "Synthetic supporting source passage.",
                            "metadata_spo_item_name": f"Synthetic policy {index}.pdf",
                            "metadata_spo_item_weburi": (
                                f"https://synthetic.sharepoint.com/HR/Policy{index}.pdf"
                            ),
                        }
                    ),
                }
            )
            annotations.append(
                {
                    "type": "url_citation",
                    "title": f"<em>Native title {index}</em>",
                    "url": lookup,
                    "start_index": text.index(marker),
                    "end_index": text.index(marker) + len(marker),
                }
            )
        tool = McpCall.model_validate(
            {
                "type": "mcp_call",
                "id": "native-call",
                "server_label": "knowledge",
                "name": "knowledge_base_retrieve",
                "arguments": '{"query_variants":["Question"]}',
                "status": "completed",
                "output": json.dumps({"documents": rows}),
            }
        )
        message = ResponseOutputMessage.model_validate(
            {
                "id": "message",
                "role": "assistant",
                "type": "message",
                "status": "completed",
                "content": [{"type": "output_text", "text": text, "annotations": annotations}],
            }
        )
        runtime.responses.create.return_value = SimpleNamespace(
            status="completed", output_text=text, output=[tool, message]
        )
        with self.assertLogs("knowledge_agent.web.grounding", level="INFO") as logs:
            response = self.client.post("/", {"question": "Question"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, text)
        for index in range(3):
            self.assertContains(
                response, f'href="https://synthetic.sharepoint.com/HR/Policy{index}.pdf"'
            )
            self.assertContains(response, f"&lt;em&gt;Native title {index}&lt;/em&gt;")
        self.assertNotContains(response, "synthetic.search.windows.net")
        self.assertNotContains(response, "Synthetic supporting source passage")
        self.assertNotIn("Policy", "".join(logs.output))
        self.assertNotIn("sharepoint", "".join(logs.output))
        runtime.responses.create.assert_called_once()

    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    @override_settings(
        KB_MCP_ENDPOINT="https://synthetic.search.windows.net/knowledgebases/kb/mcp?api-version=preview"
    )
    def test_no_retrieval_keeps_answer_but_rejects_unbound_citations(
        self, token: Mock, project: Mock
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        runtime.conversations.create.return_value.id = "synthetic-conversation"
        message = ResponseOutputMessage.model_validate(
            {
                "id": "message",
                "role": "assistant",
                "type": "message",
                "status": "completed",
                "content": [
                    {
                        "type": "output_text",
                        "text": "Synthetic answer",
                        "annotations": [
                            {
                                "type": "url_citation",
                                "title": "Authorized source",
                                "url": "https://synthetic.sharepoint.com/source",
                                "start_index": 0,
                                "end_index": 1,
                            },
                            {
                                "type": "url_citation",
                                "title": "Invented knowledge base",
                                "url": settings.KB_MCP_ENDPOINT,
                                "start_index": 0,
                                "end_index": 1,
                            },
                            {
                                "type": "url_citation",
                                "title": "Untrusted",
                                "url": "https://attacker.invalid/source",
                                "start_index": 0,
                                "end_index": 1,
                            },
                            {
                                "type": "file_citation",
                                "filename": "unresolved",
                                "file_id": "id",
                                "index": 0,
                            },
                        ],
                    }
                ],
            }
        )
        runtime.responses.create.return_value = SimpleNamespace(
            status="completed", output_text="Synthetic answer", output=[message]
        )
        request = Mock()
        request.session = {}
        diagnostic = NativeDiagnostic()
        result = native_answer(request, "Question", diagnostic)
        self.assertEqual(result.text, "Synthetic answer")
        self.assertEqual(result.citations, ())
        self.assertEqual(request.session["agent_conversation_id"], "synthetic-conversation")
        self.assertIs(diagnostic.conversation_reused, False)
        self.assertEqual(diagnostic.native_answer_text_length, len("Synthetic answer"))
        self.assertIs(diagnostic.zero_grounding_suppression_applied, False)
        self.assertIsNotNone(diagnostic.annotations)
        assert diagnostic.annotations is not None
        self.assertEqual(diagnostic.annotations["annotation_type_counts"]["url_citation"], 3)
        self.assertEqual(diagnostic.annotations["url_policy_accepted_count"], 2)
        self.assertEqual(token.call_count, 2)
        self.assertEqual(
            runtime.responses.create.call_args.kwargs["extra_headers"],
            {"x-agent-version-override": "1"},
        )
        self.assertNotIn("extra_body", runtime.responses.create.call_args.kwargs)
        self.assertTrue(project.call_args.kwargs["allow_preview"])
        project.return_value.__enter__.return_value.get_openai_client.assert_called_once_with(
            agent_name="synthetic-agent", timeout=60, max_retries=0
        )

    @patch("knowledge_agent.web.views.documents", return_value=[])
    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    def test_unexpected_completed_tool_discards_model_text(
        self, token: Mock, project: Mock, documents: Mock
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        runtime.conversations.create.return_value.id = "synthetic-conversation"
        unexpected = McpCall.model_validate(
            {
                "type": "mcp_call",
                "id": "synthetic-call",
                "server_label": "unexpected",
                "name": "unknown_tool",
                "arguments": "{}",
                "status": "completed",
                "output": "{}",
            }
        )
        runtime.responses.create.return_value = SimpleNamespace(
            status="completed", output_text="private-model-canary", output=[unexpected]
        )
        with self.assertLogs("knowledge_agent.web.views", level="WARNING"):
            response = self.client.post("/", {"question": "Synthetic question"})
        self.assertContains(response, "The agent is unavailable.", status_code=503)
        self.assertNotContains(response, "private-model-canary", status_code=503)
        runtime.responses.create.assert_called_once()

    @override_settings(
        KB_MCP_ENDPOINT="https://synthetic.search.windows.net/knowledgebases/kb/mcp?api-version=preview",
        MCP_DIAGNOSTIC_ENABLED=True,
    )
    @patch("knowledge_agent.web.views.documents", return_value=[])
    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    def test_sdk_citations_escape_titles_and_empty_result_suppresses_model_text(
        self, token: Mock, project: Mock, documents: Mock
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        runtime.conversations.create.return_value.id = "synthetic-conversation"
        row = {
            "id": "native-record",
            "content": "Supporting body.",
            "title": "<script>Source</script>",
            "url": "https://synthetic.sharepoint.com/source.pdf",
            "metadata": "{}",
            "knowledgeSourceIndex": 0,
        }
        for index, (raw, include_annotations) in enumerate(
            (
                (json.dumps({"documents": [row]}), False),
                (json.dumps({"documents": [row]}), True),
                ("\n", True),
                ("[]", True),
                ('{"documents":[]}', True),
            )
        ):
            sdk_messages = (
                [
                    ResponseOutputMessage.model_validate(
                        {
                            "id": "message",
                            "role": "assistant",
                            "type": "message",
                            "status": "completed",
                            "content": [
                                {
                                    "type": "output_text",
                                    "text": "private-model-canary \u30105:0\u2020source\u3011",
                                    "annotations": [
                                        {
                                            "type": "url_citation",
                                            "title": "<script>Source</script>",
                                            "url": "https://synthetic.sharepoint.com/source.pdf",
                                            "start_index": 0,
                                            "end_index": 1,
                                        },
                                        {
                                            "type": "url_citation",
                                            "title": "Knowledge base",
                                            "url": settings.KB_MCP_ENDPOINT,
                                            "start_index": 0,
                                            "end_index": 1,
                                        },
                                    ],
                                }
                            ],
                        }
                    )
                ]
                if include_annotations
                else []
            )
            runtime.responses.create.return_value = SimpleNamespace(
                status="completed",
                output_text="private-model-canary \u30105:0\u2020source\u3011",
                output=[
                    McpCall.model_validate(
                        {
                            "type": "mcp_call",
                            "id": "native-call",
                            "server_label": "knowledge",
                            "name": "knowledge_base_retrieve",
                            "arguments": '{"query_variants":["Question"]}',
                            "status": "completed",
                            "output": raw,
                        }
                    ),
                    *sdk_messages,
                ],
            )
            with self.assertLogs("knowledge_agent.web.diagnostics", level="INFO") as logs:
                response = self.client.post("/", {"question": "Question"})
            self.assertEqual(response.status_code, 200)
            diagnostic = json.loads(logs.records[0].getMessage())
            suppressed = index >= 2
            self.assertIs(diagnostic["conversation_reused"], index > 0)
            self.assertEqual(
                diagnostic["native_answer_text_length"],
                len("private-model-canary \u30105:0\u2020source\u3011"),
            )
            self.assertIs(diagnostic["zero_grounding_suppression_applied"], suppressed)
            self.assertEqual(
                diagnostic["answer"]["text_length"],
                57 if suppressed else diagnostic["native_answer_text_length"],
            )
            self.assertNotIn("private", logs.records[0].getMessage())
            if not suppressed and include_annotations:
                self.assertContains(response, "&lt;script&gt;Source&lt;/script&gt;")
                self.assertNotContains(response, "<script>Source</script>")
                self.assertContains(response, 'rel="noopener noreferrer"')
                self.assertContains(response, "\u30105:0\u2020source\u3011")
                self.assertContains(
                    response, "Inline reference markers are preserved, not remapped."
                )
                self.assertContains(
                    response, "Knowledge-base-native citation (not an original-file link)"
                )
            elif not suppressed:
                self.assertContains(response, "private-model-canary")
                self.assertContains(response, "No supported source links")
                self.assertNotContains(response, "https://synthetic.sharepoint.com/source.pdf")
            else:
                self.assertContains(response, "couldn&#x27;t find accessible information")
                self.assertNotContains(response, "private-model-canary")
                self.assertNotContains(response, "https://synthetic.sharepoint.com/source.pdf")

    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    def test_native_agent_conversation_is_fresh_then_reused_not_legacy_project_id(
        self, token: Mock, project: Mock
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        runtime.conversations.create.return_value.id = "synthetic-agent-conversation"
        runtime.responses.create.return_value = SimpleNamespace(
            status="completed", output_text="Synthetic response", output=[]
        )
        request = Mock()
        request.session = {"conversation_id": "legacy-project-conversation"}
        first = NativeDiagnostic()
        second = NativeDiagnostic()
        native_answer(request, "First question", first)
        native_answer(request, "Follow-up", second)
        self.assertIs(first.conversation_reused, False)
        self.assertIs(second.conversation_reused, True)
        for diagnostic in (first, second):
            self.assertEqual(diagnostic.native_answer_text_length, len("Synthetic response"))
            self.assertIs(diagnostic.zero_grounding_suppression_applied, False)
        runtime.conversations.create.assert_called_once_with()
        self.assertEqual(request.session["agent_conversation_id"], "synthetic-agent-conversation")
        for call in runtime.responses.create.call_args_list:
            self.assertEqual(call.kwargs["conversation"], "synthetic-agent-conversation")
            self.assertEqual(call.kwargs["extra_headers"], {"x-agent-version-override": "1"})
            self.assertNotIn("extra_body", call.kwargs)

    @override_settings(
        MCP_DIAGNOSTIC_ENABLED=True,
        MCP_DIAGNOSTIC_EXPECTATIONS={"finance": ["private-finance-canary.pdf"]},
    )
    @patch("knowledge_agent.web.views.documents", return_value=[])
    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    def test_native_diagnostic_logs_inspected_metadata_without_payload(
        self, token: Mock, project: Mock, documents: Mock
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        runtime.conversations.create.return_value.id = "private-conversation-canary"
        malformed = McpCall.model_validate(
            {
                "type": "mcp_call",
                "id": "private-call-id-canary",
                "server_label": "knowledge",
                "name": "knowledge_base_retrieve",
                "arguments": '{"query_variants":["private-argument-canary"]}',
                "status": "completed",
                "output": "private-non-json-output-canary",
            }
        )
        native_metadata = McpCall.model_validate(
            {
                **malformed.model_dump(),
                "output": json.dumps(
                    {
                        "isError": False,
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(
                                    [
                                        {
                                            "ref_id": "private-reference-canary",
                                            "metadata_spo_item_name": "private-finance-canary.pdf",
                                        }
                                    ]
                                ),
                            }
                        ],
                    }
                ),
            }
        )
        for output in ([], [malformed], [native_metadata]):
            with self.subTest(call_count=len(output)):
                runtime.responses.create.return_value = SimpleNamespace(
                    status="completed",
                    output_text=(
                        "private-finance-canary.pdf \u30100:1\u2020private-title-canary\u3011"
                    ),
                    output=output,
                )
                with self.assertLogs("knowledge_agent.web.diagnostics", level="INFO") as logs:
                    response = self.client.post("/", {"question": "private-question-canary"})
                self.assertEqual(response.status_code, 503 if output else 200)
                self.assertEqual(len(logs.records), 1)
                message = logs.records[0].getMessage()
                record = json.loads(message)
                self.assertEqual(record["correlation"], response["X-Knowledge-Diagnostic"])
                self.assertEqual(len(record["mcp_calls"]), len(output))
                if output:
                    call = record["mcp_calls"][0]
                    self.assertEqual(call["kind"], "mcp_call")
                    self.assertIsNone(call["array_length"])
                    if output[0] is native_metadata:
                        self.assertEqual(call["parsed_contract"], "grounding_array")
                        self.assertEqual(call["grounding_record_count"], 1)
                        self.assertEqual(call["finance_title_matches"], 1)
                        self.assertIsNone(call["hr_title_matches"])
                    else:
                        self.assertEqual(call["output_shape"], "unknown")
                        self.assertIsNone(call["grounding_record_count"])
                self.assertFalse(record["parse_valid"])
                self.assertIsNone(record["result_count"])
                self.assertIsNone(record["reference_count"])
                if output:
                    self.assertIsNone(record["answer"])
                    self.assertIsNone(record["native_answer_text_length"])
                    self.assertIsNone(record["zero_grounding_suppression_applied"])
                else:
                    self.assertEqual(
                        record["native_answer_text_length"],
                        len(runtime.responses.create.return_value.output_text),
                    )
                    self.assertIs(record["zero_grounding_suppression_applied"], False)
                    self.assertEqual(record["answer"]["finance_filename_matches"], 1)
                    self.assertIsNone(record["answer"]["hr_filename_matches"])
                    self.assertEqual(record["answer"]["native_citation_marker_count"], 1)
                    self.assertEqual(record["answer"]["rendered_url_citation_count"], 0)
                self.assertNotIn("private", message)

    @override_settings(
        MCP_DIAGNOSTIC_ENABLED=True,
        MCP_DIAGNOSTIC_EXPECTATIONS={
            "finance": ["private-finance.pdf"],
            "hr": ["private-hr.pdf"],
            "operations": ["private-operations.docx"],
        },
    )
    @patch("knowledge_agent.web.views.documents", return_value=[])
    @patch(
        "knowledge_agent.web.services.native_grounding",
        side_effect=ReadFailure(None, "InvalidNativeGrounding"),
    )
    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    def test_native_source_counts_are_correlated_before_answer_filtering(
        self, token: Mock, project: Mock, grounding: Mock, documents: Mock
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        runtime.responses.create.return_value = SimpleNamespace(
            status="completed",
            output_text="private-answer-canary",
            output=[
                McpCall.model_validate(
                    {
                        "type": "mcp_call",
                        "id": "private-call-id",
                        "server_label": "knowledge",
                        "name": "knowledge_base_retrieve",
                        "arguments": '{"query_variants":["private-question"]}',
                        "status": "completed",
                        "output": json.dumps(
                            {
                                "documents": [
                                    {
                                        "id": "private-record-id",
                                        "content": "private-body-canary",
                                        "title": "private-hr.pdf",
                                        "knowledgeSourceIndex": 2,
                                    }
                                ]
                            }
                        ),
                    }
                ),
                ResponseOutputMessage.model_validate(
                    {
                        "type": "message",
                        "id": "private-message-id",
                        "role": "assistant",
                        "status": "completed",
                        "content": [
                            {
                                "type": "output_text",
                                "text": "private-answer-canary",
                                "annotations": [
                                    {
                                        "type": "url_citation",
                                        "title": "private-title-canary",
                                        "url": "https://synthetic.sharepoint.com/private-source",
                                        "start_index": 0,
                                        "end_index": 1,
                                    }
                                ],
                            }
                        ],
                    }
                ),
            ],
        )
        with self.assertLogs("knowledge_agent.web.diagnostics", level="INFO") as logs:
            response = self.client.post("/", {"question": "private-question-canary"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(len(logs.records), 1)
        record = json.loads(logs.records[0].getMessage())
        self.assertEqual(record["correlation"], response["X-Knowledge-Diagnostic"])
        self.assertEqual(record["mcp_calls"][0]["records_by_source_index"]["2"], 1)
        self.assertEqual(
            record["mcp_calls"][0]["records_by_title_group"],
            {"finance": 0, "hr": 1, "operations": 0, "other": 0},
        )
        self.assertIsNone(record["answer"])
        self.assertEqual(record["annotations"]["annotation_type_counts"]["url_citation"], 1)
        self.assertEqual(
            record["annotations"]["url_host_class_counts"]["sharepoint_allowlisted"], 1
        )
        self.assertNotIn("private", logs.records[0].getMessage())

    @override_settings(KB_MCP_ENDPOINT="https://synthetic.search.windows.net/private-kb/mcp")
    def test_native_annotation_categories_distinguish_host_from_renderer_policy(self) -> None:
        marker = "\u30100:1\u2020private-title\u3011"
        text = f"Answer {marker}"
        urls = [
            "https://synthetic.sharepoint.com/private-source",
            "https://synthetic.sharepoint.com/private-source#page=1",
            "https://synthetic.search.windows.net/private-kb/mcp",
            "https://synthetic.search.windows.net/private-other",
            "https://private-other.invalid/source",
            "http://synthetic.sharepoint.com/private-source",
        ]
        annotations: list[dict[str, object]] = [
            {
                "type": "url_citation",
                "url": url,
                "title": "" if index == 2 else "private-title",
                "start_index": len("Answer ") if index == 0 else 0,
                "end_index": len(text) if index == 0 else 1,
            }
            for index, url in enumerate(urls)
        ]
        annotations[4]["start_index"] = True
        annotations[5]["end_index"] = len(text) + 1
        annotations.extend(
            {"type": kind, "private-metadata": "private-canary"}
            for kind in ("file_citation", "container_file_citation", "file_path", "private-kind")
        )
        summary = summarize_native_annotations(
            [
                {
                    "type": "message",
                    "status": "completed",
                    "content": [{"type": "output_text", "text": text, "annotations": annotations}],
                }
            ],
            classify_url=annotation_url_observation,
            kb_endpoint_configured=True,
        )
        self.assertTrue(summary["inspected"])
        self.assertEqual(
            summary["annotation_type_counts"],
            {
                "url_citation": 6,
                "file_citation": 1,
                "container_file_citation": 1,
                "file_path": 1,
                "other": 1,
            },
        )
        self.assertEqual(
            summary["url_host_class_counts"],
            {
                "sharepoint_allowlisted": 2,
                "kb_mcp_endpoint_exact": 1,
                "search_service_https_other": 1,
                "other_https": 1,
                "invalid_or_non_https": 1,
            },
        )
        self.assertEqual(summary["url_policy_accepted_count"], 2)
        self.assertEqual(summary["title_present_count"], 5)
        self.assertEqual(summary["policy_accepted_with_title_count"], 1)
        self.assertEqual(summary["span_valid_count"], 4)
        self.assertEqual(summary["span_marker_count"], 1)
        self.assertNotIn("private", json.dumps(summary))
        self.assertNotIn("https:", json.dumps(summary))

    def test_native_annotation_absence_is_distinct_from_uninspected_output(self) -> None:
        def summarize(content: object) -> dict[str, object]:
            return dict(
                summarize_native_annotations(
                    [{"type": "message", "status": "completed", "content": content}],
                    classify_url=annotation_url_observation,
                    kb_endpoint_configured=False,
                )
            )

        empty = summarize([{"type": "output_text", "text": "Answer", "annotations": []}])
        self.assertTrue(empty["inspected"])
        self.assertEqual(empty["completed_text_blocks"], 1)
        self.assertEqual(empty["annotation_type_counts"]["url_citation"], 0)
        for content in (
            None,
            [{"type": "output_text", "text": "Answer"}],
            [{"type": "output_text", "text": "x" * (64 * 1024 + 1), "annotations": []}],
            [{"type": "output_text", "text": "Answer", "annotations": [{}] * 129}],
            [{"type": "output_text", "text": "Answer", "annotations": ["private-malformed"]}],
        ):
            with self.subTest(content_type=type(content).__name__):
                unknown = summarize(content)
                self.assertFalse(unknown["inspected"])
                self.assertIsNone(unknown["annotation_type_counts"])
                self.assertIsNone(unknown["url_host_class_counts"])
                self.assertIsNone(unknown["url_policy_accepted_count"])
                self.assertNotIn("private", json.dumps(unknown))

    def test_answer_metadata_does_not_infer_sources_from_text_or_partial_filenames(self) -> None:
        expected = {"finance": ["invoice.pdf"], "hr": ["handbook.pdf"]}
        summary = summarize_answer("not-invoice.pdf invoice.pdf.extra \u3010bad\u3011", 0, expected)
        self.assertEqual(summary["finance_filename_matches"], 0)
        self.assertEqual(summary["hr_filename_matches"], 0)
        self.assertEqual(summary["native_citation_marker_count"], 0)
        unknown = summarize_answer("invoice.pdf", 0, {})
        self.assertIsNone(unknown["finance_filename_matches"])
        oversized = summarize_answer("invoice.pdf" + " " * (64 * 1024), 0, expected)
        self.assertFalse(oversized["inspected"])
        self.assertIsNone(oversized["finance_filename_matches"])
        self.assertIsNone(oversized["native_citation_marker_count"])

    def test_diagnostic_filename_configuration_is_bounded_and_errors_do_not_echo_values(
        self,
    ) -> None:
        environment = dict.fromkeys(
            (
                "KNOWLEDGE_SESSION_SECRET",
                "KNOWLEDGE_ALLOWED_HOSTS",
                "KNOWLEDGE_DATA_DIR",
                "KNOWLEDGE_TENANT_ID",
                "KNOWLEDGE_CLIENT_ID",
                "KNOWLEDGE_MANAGED_IDENTITY_CLIENT_ID",
                "KNOWLEDGE_REDIRECT_URI",
                "KNOWLEDGE_SHAREPOINT_HOST",
            ),
            "synthetic",
        )
        environment["KNOWLEDGE_MCP_DIAGNOSTIC"] = "1"
        invalid = (
            "private-invalid-json",
            "[]",
            '{"private-key":[]}',
            '{"finance":"private-value"}',
            '{"finance":["private/path.pdf"]}',
            json.dumps({"finance": ["private-" + "x" * 256]}),
            json.dumps({"finance": ["private.pdf"] * 9}),
            json.dumps({"finance": ["private\nname.pdf"]}),
            "[" * 2000,
            "[" * (16 * 1024 + 1),
        )
        for raw in invalid:
            with (
                self.subTest(raw_length=len(raw)),
                patch.dict(
                    "os.environ", {**environment, "KNOWLEDGE_MCP_DIAGNOSTIC_EXPECTATIONS": raw}
                ),
            ):
                with self.assertRaisesMessage(
                    ImproperlyConfigured, "Invalid diagnostic filename expectations."
                ) as error:
                    run_module("knowledge_agent.web.settings")
                self.assertNotIn("private", str(error.exception))
        with patch.dict(
            "os.environ",
            {
                **environment,
                "KNOWLEDGE_MCP_DIAGNOSTIC_EXPECTATIONS": (
                    '{"finance":["synthetic.pdf"],"hr":[],"operations":["synthetic.docx"]}'
                ),
            },
        ):
            configured = run_module("knowledge_agent.web.settings")
        self.assertEqual(
            configured["MCP_DIAGNOSTIC_EXPECTATIONS"],
            {"finance": ["synthetic.pdf"], "hr": [], "operations": ["synthetic.docx"]},
        )
        with patch.dict(
            "os.environ",
            {
                **environment,
                "KNOWLEDGE_MCP_DIAGNOSTIC": "0",
                "KNOWLEDGE_MCP_DIAGNOSTIC_EXPECTATIONS": "private-invalid-json",
            },
        ):
            configured = run_module("knowledge_agent.web.settings")
        self.assertEqual(configured["MCP_DIAGNOSTIC_EXPECTATIONS"], {})

    @patch("knowledge_agent.web.services.summarize_native_source_references")
    @patch("knowledge_agent.web.services.summarize_native_annotations")
    @patch("knowledge_agent.web.services.summarize_answer")
    @patch("knowledge_agent.web.services.summarize_mcp_calls")
    @patch("knowledge_agent.web.services.native_query_matches")
    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    def test_native_response_is_not_inspected_without_diagnostic(
        self,
        token: Mock,
        project: Mock,
        query_matches: Mock,
        summarize: Mock,
        summarize_text: Mock,
        summarize_annotations: Mock,
        summarize_references: Mock,
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        runtime.responses.create.return_value = SimpleNamespace(
            status="completed", output_text="Synthetic response", output=[]
        )
        request = Mock()
        request.session = {"agent_conversation_id": "synthetic-conversation"}
        self.assertEqual(native_answer(request, "Question").text, "Synthetic response")
        summarize.assert_not_called()
        query_matches.assert_not_called()
        summarize_text.assert_not_called()
        summarize_annotations.assert_not_called()
        summarize_references.assert_not_called()

    def test_native_source_reference_observation_uses_exact_ids_and_native_urls_only(self) -> None:
        original = "https://synthetic.sharepoint.com/private-source"
        records = [
            {"id": "0:1", "metadata": json.dumps({"item_url": original, "ref_id": "0:1"})},
            {
                "id": "private-file-id",
                "metadata": json.dumps({"metadata_spo_item_weburi": original}),
            },
            {"id": "1", "url": original, "metadata": "{}"},
            {"id": "private-other", "metadata": '{"item_url":"private-invalid"}'},
            {
                "id": "private-ambiguous",
                "url": original,
                "metadata": json.dumps({"item_url": original + "-other"}),
            },
        ]
        output = [
            {
                "type": "mcp_call",
                "server_label": "knowledge",
                "name": "knowledge_base_retrieve",
                "status": "completed",
                "error": None,
                "output": json.dumps({"documents": records}),
            },
            {
                "type": "message",
                "status": "completed",
                "content": [
                    {
                        "type": "output_text",
                        "text": "\u30100:1\u2020private-title\u3011",
                        "annotations": [{"type": "file_citation", "file_id": "private-file-id"}],
                    }
                ],
            },
        ]
        result = summarize_native_source_references(
            output, original_url=source_url, classify_url=annotation_url_observation
        )
        self.assertTrue(result["inspected"])
        self.assertEqual(result["counts"]["documents"], 5)
        self.assertEqual(result["counts"]["document_id_marker_exact"], 1)
        self.assertEqual(result["counts"]["metadata_ref_id_marker_original_url"], 1)
        self.assertEqual(result["counts"]["document_id_sdk_file_original_url"], 1)
        self.assertEqual(result["counts"]["ambiguous_original_url_records"], 1)
        self.assertEqual(result["counts"]["distinct_document_ids"], 5)
        self.assertEqual(result["counts"]["duplicate_document_ids"], 0)
        self.assertEqual(result["counts"]["distinct_marker_references"], 1)
        self.assertEqual(result["original_url_fields"]["item_url"], 2)
        self.assertEqual(result["url_host_class_counts"]["sharepoint_allowlisted"], 5)
        self.assertNotIn("private", json.dumps(result))
        self.assertNotIn("https:", json.dumps(result))
        records.append(records[0])
        output[0]["output"] = json.dumps({"documents": records})
        duplicate = summarize_native_source_references(
            output, original_url=source_url, classify_url=annotation_url_observation
        )
        self.assertEqual(duplicate["counts"]["document_id_marker_exact"], 2)
        self.assertEqual(duplicate["counts"]["distinct_document_ids"], 5)
        self.assertEqual(duplicate["counts"]["duplicate_document_ids"], 1)
        self.assertEqual(duplicate["counts"]["duplicate_metadata_ref_ids"], 1)
        for raw in ('{"documents":', "\n", '{"documents":[],"documents":[{}]}'):
            output[0]["output"] = raw
            unknown = summarize_native_source_references(
                output, original_url=source_url, classify_url=annotation_url_observation
            )
            self.assertFalse(unknown["inspected"])
            self.assertIsNone(unknown["counts"])

    def test_metadata_shape_and_marker_components_are_bounded_and_content_free(self) -> None:
        values = [
            "",
            "  ",
            '{"private":"secret"}',
            "[]",
            json.dumps('{"private":"secret"}'),
            '"private"',
            '{"duplicate":1,"duplicate":2}',
            "[" * 1000,
            None,
        ]
        records = [
            {"id": identity, "metadata": value}
            for identity, value in zip(
                ("01", "2", "01:2", "1", "other", "x", "y", "z", "null"), values, strict=True
            )
        ]
        records.append({"id": "missing"})
        output = [
            {
                "type": "mcp_call",
                "server_label": "knowledge",
                "name": "knowledge_base_retrieve",
                "status": "completed",
                "error": None,
                "output": json.dumps({"documents": records}),
            },
            {
                "type": "message",
                "status": "completed",
                "content": [
                    {
                        "type": "output_text",
                        "text": "\u301001:2\u2020private-title\u3011",
                        "annotations": [],
                    }
                ],
            },
        ]
        result = summarize_native_source_references(
            output, original_url=source_url, classify_url=annotation_url_observation
        )
        shape = result["metadata_shape"]
        counts = result["counts"]
        self.assertIsNotNone(shape)
        self.assertIsNotNone(counts)
        assert shape is not None and counts is not None
        self.assertEqual((shape["empty"], shape["whitespace"], shape["nonempty"]), (1, 1, 6))
        self.assertEqual((shape["null"], shape["missing"]), (1, 1))
        self.assertEqual(
            (shape["root_object"], shape["root_array"], shape["root_string"]), (1, 1, 2)
        )
        self.assertEqual((shape["second_root_object"], shape["second_root_rejected"]), (1, 1))
        self.assertEqual(
            (
                counts["document_id_marker_exact"],
                counts["document_id_marker_left_exact"],
                counts["document_id_marker_right_exact"],
            ),
            (1, 1, 1),
        )
        self.assertEqual(
            (counts["document_id_ascii_decimal"], counts["document_id_decimal_pair"]), (3, 1)
        )
        self.assertNotIn("private", json.dumps(result))
        self.assertNotIn("01:2", json.dumps(result))

    def test_native_query_match_is_exact_and_unknown_for_uninspected_calls(self) -> None:
        call = {
            "type": "mcp_call",
            "server_label": "knowledge",
            "name": "knowledge_base_retrieve",
            "status": "completed",
            "error": None,
            "arguments": json.dumps({"query_variants": ["private question"]}),
        }
        self.assertTrue(native_query_matches([call], "private question"))
        self.assertFalse(native_query_matches([call], "private question "))
        self.assertIsNone(native_query_matches([], "private question"))
        self.assertIsNone(
            native_query_matches(
                [{**call, "arguments": '{"query_variants":["x"],"query_variants":["x"]}'}], "x"
            )
        )
        self.assertIsNone(native_query_matches([{**call, "status": "failed"}], "private question"))
        self.assertIsNone(native_query_matches([call] * 33, "private question"))

    def test_metadata_depth_and_oversize_are_explicitly_bounded(self) -> None:
        from knowledge_agent.web.diagnostics import _metadata_shape

        counts = dict.fromkeys(
            (
                "nonempty",
                "length_1_64",
                "length_over_limit",
                "decode_rejected",
                "root_array",
                "depth_limit",
            ),
            0,
        )
        _metadata_shape("[" * 10 + "0" + "]" * 10, True, counts)
        _metadata_shape("x" * 65537, True, counts)
        self.assertEqual(counts["depth_limit"], 1)
        self.assertEqual(counts["length_over_limit"], 1)
        self.assertEqual(counts["decode_rejected"], 1)

    def test_retrieve_field_presence_only_for_recognized_contract(self) -> None:
        payload = {
            "response": [{"role": "assistant", "content": [{"type": "text", "text": "[]"}]}],
            "references": [
                {
                    "type": "searchIndex",
                    "id": "private",
                    "activitySource": 1,
                    "docKey": "private",
                    "citationUrl": "https://private.invalid",
                    "sourceData": {"item_url": "private", "metadata_spo_item_weburi": "private"},
                }
            ],
        }
        call = {
            "type": "mcp_call",
            "server_label": "knowledge",
            "name": "knowledge_base_retrieve",
            "status": "completed",
            "error": None,
            "arguments": '{"query_variants":["synthetic"]}',
            "output": json.dumps(payload),
        }
        summary = summarize_mcp_calls([call])[0]
        self.assertEqual(summary["parsed_contract"], "retrieve_response")
        self.assertEqual(
            summary["retrieve_url_field_presence"],
            {
                "citationUrl": 1,
                "sourceData.item_url": 1,
                "sourceData.metadata_spo_item_weburi": 1,
            },
        )
        self.assertNotIn("private", json.dumps(summary))
        invalid_arguments = {**call, "arguments": "{}"}
        invalid_summary = summarize_mcp_calls([invalid_arguments])[0]
        self.assertEqual(invalid_summary["parsed_contract"], "unknown")
        self.assertIsNone(invalid_summary["retrieve_url_field_presence"])
        payload["extra"] = "private"
        call["output"] = json.dumps(payload)
        self.assertIsNone(summarize_mcp_calls([call])[0]["retrieve_url_field_presence"])

    def test_bad_request_code_is_closed_allowlist_only(self) -> None:
        for code, expected in (
            ("content_filter", "content_filter"),
            ("ResponsibleAIPolicyViolation", "ResponsibleAIPolicyViolation"),
            ("invalid_request_error", "invalid_request_error"),
            ("private-provider-code", "unknown"),
        ):
            diagnostic = NativeDiagnostic(stage="responses_create")
            diagnostic.capture(
                BadRequestError(
                    "private-error",
                    body={"error": {"code": code, "message": "private-message"}},
                    response=httpx2.Response(
                        400, request=httpx2.Request("POST", "https://private.invalid")
                    ),
                )
            )
            with self.assertLogs("knowledge_agent.web.diagnostics", level="INFO") as logs:
                record_unverified("synthetic-correlation", diagnostic)
            self.assertEqual(
                json.loads(logs.records[0].getMessage())["provider_error_code"], expected
            )
            self.assertNotIn("private", logs.records[0].getMessage())

    def test_rate_limit_metadata_is_allowlisted_numeric_and_excludes_untrusted_values(self) -> None:
        for code, retry, expected_code, seconds in (
            ("429", "17.5", "429", 17.5),
            ("private-provider-value", "private-header", "unknown", None),
            ("RateLimitExceeded", "900000", "RateLimitExceeded", None),
            ("rate_limit_exceeded", "NaN", "rate_limit_exceeded", None),
        ):
            diagnostic = NativeDiagnostic(stage="responses_create")
            diagnostic.capture(
                RateLimitError(
                    "private-error",
                    body={"error": {"code": code, "message": "private-body"}},
                    response=httpx2.Response(
                        429,
                        headers={"retry-after": retry},
                        request=httpx2.Request("POST", "https://private.invalid"),
                    ),
                )
            )
            with self.assertLogs("knowledge_agent.web.diagnostics", level="INFO") as logs:
                record_unverified("synthetic-correlation", diagnostic)
            record = json.loads(logs.records[0].getMessage())
            self.assertEqual(record["provider_error_code"], expected_code)
            self.assertEqual(record["retry_after_seconds"], seconds)
            self.assertNotIn("private", logs.records[0].getMessage())

    @patch("knowledge_agent.web.views.documents", return_value=[])
    def test_reset_discards_only_current_session_native_agent_conversation(
        self, documents: Mock
    ) -> None:
        session = self.client.session
        session["agent_conversation_id"] = "synthetic-agent-conversation"
        session["home_account_id"] = "synthetic-bound-account"
        session.save()
        self.assertEqual(self.client.post("/", {"action": "reset"}).status_code, 200)
        self.assertNotIn("agent_conversation_id", self.client.session)
        self.assertEqual(self.client.session["home_account_id"], "synthetic-bound-account")

    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    def test_native_consent_and_incomplete_responses_discard_text(
        self, token: Mock, project: Mock
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        runtime.conversations.create.return_value.id = "synthetic-conversation"
        request = Mock()
        request.session = {}
        output = Mock()
        output.model_dump.return_value = {"type": "oauth_consent_request"}
        runtime.responses.create.return_value = SimpleNamespace(
            status="completed", output_text="must not be shown", output=[output]
        )
        diagnostic = NativeDiagnostic()
        with self.assertRaises(DownstreamConsentRequired):
            native_answer(request, "Question", diagnostic)
        self.assertIs(diagnostic.conversation_reused, False)
        self.assertIsNone(diagnostic.native_answer_text_length)
        self.assertIsNone(diagnostic.zero_grounding_suppression_applied)
        output.model_dump.return_value = {"type": "message"}
        runtime.responses.create.return_value.status = "incomplete"
        diagnostic = NativeDiagnostic()
        with self.assertRaises(ReadFailure):
            native_answer(request, "Question", diagnostic)
        self.assertIs(diagnostic.conversation_reused, True)
        self.assertIsNone(diagnostic.native_answer_text_length)
        self.assertIsNone(diagnostic.zero_grounding_suppression_applied)

    @patch("knowledge_agent.web.views.answer", side_effect=DownstreamConsentRequired())
    def test_downstream_consent_is_not_misrepresented_as_graph_consent(self, answer: Mock) -> None:
        response = self.client.post("/", {"question": "Question"})
        self.assertContains(response, "cannot complete yet", status_code=401)
        self.assertNotContains(response, "/auth/source-access", status_code=401)

    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    def test_explicit_native_tool_failure_discards_completed_model_text(
        self, token: Mock, project: Mock
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        successful = McpCall.model_validate(
            {
                "type": "mcp_call",
                "id": "synthetic-call",
                "server_label": "knowledge",
                "name": "knowledge_base_retrieve",
                "arguments": "{}",
                "status": "completed",
                "output": "\n",
            }
        )
        variants = [
            {"status": status}
            for status in ("failed", "incomplete", "in_progress", "calling", None)
        ] + [
            {"error": error}
            for error in (
                {"type": "http_error", "code": 403, "message": "private-error-canary"},
                {"type": "mcp_protocol_error", "code": -32603, "message": "private-canary"},
                {"type": "mcp_tool_execution_error", "content": "private-content-canary"},
            )
        ]
        request = Mock()
        request.session = {"agent_conversation_id": "synthetic-conversation"}
        for variant in variants:
            with self.subTest(variant=variant):
                failed = McpCall.model_validate({**successful.model_dump(), **variant})
                runtime.responses.create.return_value = SimpleNamespace(
                    status="completed",
                    output_text="must not be shown",
                    output=[successful, failed],
                )
                diagnostic = NativeDiagnostic()
                with self.assertRaises(ReadFailure) as failure:
                    native_answer(request, "Question", diagnostic)
                self.assertEqual(failure.exception.code, "UnsuccessfulNativeToolCall")
                self.assertIs(diagnostic.conversation_reused, True)
                self.assertIsNone(diagnostic.native_answer_text_length)
                self.assertIsNone(diagnostic.zero_grounding_suppression_applied)
                self.assertNotIn("private", str(failure.exception))
        runtime.conversations.create.assert_not_called()

    @patch("knowledge_agent.web.services.AIProjectClient")
    @patch("knowledge_agent.web.services.token")
    def test_completed_native_tool_with_embedded_error_discards_model_text_without_diagnostic(
        self, token: Mock, project: Mock
    ) -> None:
        runtime = project.return_value.__enter__.return_value.get_openai_client.return_value
        runtime = runtime.__enter__.return_value
        request = Mock()
        request.session = {"agent_conversation_id": "synthetic-conversation"}
        for payload in (
            {"isError": True, "content": [{"type": "text", "text": "private-error-canary"}]},
            {"result": {"isError": True}},
            {"structuredContent": {"error": {"message": "private-error-canary"}}},
            {"content": [{"type": "text", "text": '{"error":{"message":"private-error-canary"}}'}]},
        ):
            with self.subTest(payload_shape=len(payload)):
                call = McpCall.model_validate(
                    {
                        "type": "mcp_call",
                        "id": "private-call-canary",
                        "server_label": "knowledge",
                        "name": "knowledge_base_retrieve",
                        "arguments": '{"query_variants":["synthetic query"]}',
                        "status": "completed",
                        "output": json.dumps(payload),
                    }
                )
                runtime.responses.create.return_value = SimpleNamespace(
                    status="completed", output_text="must not be shown", output=[call]
                )
                with self.assertRaises(ReadFailure) as failure:
                    native_answer(request, "Question")
                self.assertEqual(failure.exception.code, "UnsuccessfulNativeToolCall")
                self.assertNotIn("private", str(failure.exception))

    @override_settings(DRIVE_IDS=["permitted", "denied"])
    @patch("knowledge_agent.web.services.collect")
    @patch("knowledge_agent.web.services.token")
    def test_listing_uses_delegation_and_omits_inaccessible_collections(
        self, token: Mock, collect: Mock
    ) -> None:
        collect.side_effect = [
            [
                {"name": "Allowed", "file": {}, "webUrl": "https://synthetic.sharepoint.com/a"},
                {"name": "Folder", "webUrl": "https://synthetic.sharepoint.com/folder"},
                {"name": "Spoof", "file": {}, "webUrl": "https://attacker.invalid/a"},
            ],
            ReadFailure(403, "HttpError"),
        ]
        result = native_documents(Mock())
        self.assertEqual(result, [Document("Allowed", "https://synthetic.sharepoint.com/a")])
        token.assert_called_once()
        collect.side_effect = ReadFailure(500, "HttpError")
        with self.assertRaises(ReadFailure):
            native_documents(Mock())

    @patch("knowledge_agent.web.views.client")
    def test_source_consent_binds_to_existing_actor_and_preserves_conversation(
        self, client: Mock
    ) -> None:
        oid = "40000000-0000-4000-8000-000000000004"
        self.user.username = f"10000000-0000-4000-8000-000000000001:{oid}"
        self.user.save()
        session = self.client.session
        session["home_account_id"] = "home-a"
        session["agent_conversation_id"] = "private-a"
        session["auth_flow"] = {"state": "synthetic"}
        session["auth_purpose"] = "source_access"
        session.save()
        app = client.return_value
        app.acquire_token_by_auth_code_flow.return_value = {
            "id_token_claims": {"tid": "10000000-0000-4000-8000-000000000001", "oid": oid},
            "access_token": "synthetic",
        }
        app.get_accounts.return_value = [
            {
                "local_account_id": oid,
                "realm": "10000000-0000-4000-8000-000000000001",
                "home_account_id": "home-a",
            }
        ]
        app.token_cache.serialize.return_value = "updated-cache"
        response = self.client.get("/auth/callback")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session["agent_conversation_id"], "private-a")
        self.assertEqual(self.client.session["token_cache"], "updated-cache")

        session = self.client.session
        session["auth_flow"] = {"state": "synthetic"}
        session["auth_purpose"] = "source_access"
        session.save()
        app.get_accounts.return_value[0]["home_account_id"] = "home-b"
        app.token_cache.serialize.return_value = "wrong-account-cache"
        response = self.client.get("/auth/callback")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.client.session["token_cache"], "updated-cache")
        self.assertEqual(self.client.session["agent_conversation_id"], "private-a")

    @patch("knowledge_agent.web.views.client")
    def test_source_consent_requires_sign_in_and_requests_graph_scopes(self, client: Mock) -> None:
        self.assertEqual(Client().get("/auth/source-access").status_code, 401)
        app = client.return_value
        app.initiate_auth_code_flow.return_value = {
            "auth_uri": "https://login.microsoftonline.com/"
        }
        app.token_cache.serialize.return_value = "{}"
        response = self.client.get("/auth/source-access")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            app.initiate_auth_code_flow.call_args.args[0],
            ["https://graph.microsoft.com/Files.Read.All"],
        )
        self.assertEqual(self.client.session["auth_purpose"], "source_access")

    @patch("knowledge_agent.web.identity.time.time", return_value=1700000000)
    @patch("knowledge_agent.web.identity.client")
    def test_msal_relative_expiry_is_used_without_an_expires_on_field(
        self, client: Mock, clock: Mock
    ) -> None:
        oid = "40000000-0000-4000-8000-000000000004"
        self.user.username = f"10000000-0000-4000-8000-000000000001:{oid}"
        request = Mock()
        request.user = self.user
        request.session = {"home_account_id": "synthetic-home"}
        app = client.return_value
        app.get_accounts.return_value = [
            {
                "home_account_id": "synthetic-home",
                "realm": "10000000-0000-4000-8000-000000000001",
                "local_account_id": oid,
            }
        ]
        app.token_cache.serialize.return_value = "{}"
        scopes = ["https://graph.microsoft.com/Files.Read.All"]
        cache = msal.SerializableTokenCache()
        entry = {
            "home_account_id": "synthetic-home",
            "environment": "login.microsoftonline.com",
            "client_id": "offline-client",
            "realm": "offline-tenant",
            "target": " ".join(scopes),
            "secret": "synthetic-not-a-real-token",  # noqa: S105
            "token_type": "Bearer",
            "expires_on": str(int(time.time()) + 3600),
        }
        cache.modify(cache.CredentialType.ACCESS_TOKEN, entry, entry)
        # Native pinned-MSAL cache lookup, without constructor/network discovery.
        native_app = object.__new__(msal.ConfidentialClientApplication)
        native_app.client_id = "offline-client"
        native_app.token_cache = cache
        native_app._build_telemetry_context = Mock()
        native_result = native_app._acquire_token_silent_from_cache_and_possibly_refresh_it(
            scopes,
            {"home_account_id": "synthetic-home"},
            SimpleNamespace(instance="login.microsoftonline.com", tenant="offline-tenant"),
        )
        self.assertNotIn("expires_on", native_result)
        app.acquire_token_silent.return_value = native_result
        result = delegated_token(request, scopes)
        self.assertEqual(result.expires_on, 1700003600)
        for invalid in (None, "invalid", True, 29):
            app.acquire_token_silent.return_value["expires_in"] = invalid
            with self.subTest(lifetime=invalid), self.assertRaises(SignInRequired):
                delegated_token(request, ["https://graph.microsoft.com/Files.Read.All"])

    @patch("knowledge_agent.web.identity.client")
    def test_delegated_token_requires_session_account_to_match_authenticated_user(
        self, client: Mock
    ) -> None:
        request = Mock()
        request.user = self.user
        request.session = {"home_account_id": "home-a"}
        app = client.return_value
        account = {
            "home_account_id": "home-a",
            "realm": "10000000-0000-4000-8000-000000000001",
            "local_account_id": "40000000-0000-4000-8000-000000000004",
        }
        app.get_accounts.return_value = [account]
        for actor, changes in (
            ("another-actor", {}),
            (
                "10000000-0000-4000-8000-000000000001:40000000-0000-4000-8000-000000000004",
                {"realm": "30000000-0000-4000-8000-000000000003"},
            ),
            (
                "10000000-0000-4000-8000-000000000001:40000000-0000-4000-8000-000000000004",
                {"local_account_id": None},
            ),
        ):
            self.user.username = actor
            app.get_accounts.return_value = [{**account, **changes}]
            with self.subTest(actor=actor, changes=changes), self.assertRaises(SignInRequired):
                delegated_token(request, ["https://graph.microsoft.com/Files.Read.All"])
            app.acquire_token_silent.assert_not_called()

    def test_cross_tenant_identity_and_non_source_urls_rejected(self) -> None:
        with self.assertRaises(SignInRequired):
            principal(
                {
                    "tid": "30000000-0000-4000-8000-000000000003",
                    "oid": "40000000-0000-4000-8000-000000000004",
                }
            )
        for url in (
            "javascript:alert(1)",
            "https://synthetic.sharepoint.com.attacker.invalid/a",
            "https://user:token@synthetic.sharepoint.com/a",
            "https://synthetic.sharepoint.com:8443/a",
            "https://[invalid/a",
        ):
            self.assertIsNone(source_url(url))
