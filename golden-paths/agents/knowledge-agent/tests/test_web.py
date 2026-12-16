import time
from types import SimpleNamespace
from unittest.mock import Mock, patch

import msal
from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from knowledge_agent.preflight import ReadFailure
from knowledge_agent.web.identity import SignInRequired, principal
from knowledge_agent.web.identity import token as delegated_token
from knowledge_agent.web.services import Document, source_url
from knowledge_agent.web.services import answer as native_answer


class WebBoundaryTests(TestCase):
    def setUp(self) -> None:
        self.user = get_user_model().objects.create_user(username="synthetic-user-a")
        self.client.force_login(self.user)

    @patch("knowledge_agent.web.views.answer")
    def test_anonymous_post_cannot_invoke_agent(self, answer: Mock) -> None:
        response = Client().post("/", {"question": "Restricted invoice?"})
        self.assertEqual(response.status_code, 401)
        answer.assert_not_called()

    @patch("knowledge_agent.web.views.answer")
    def test_caller_cannot_select_conversation_or_actor(self, answer: Mock) -> None:
        for field in ("conversation_id", "actor", "tenant_id"):
            response = self.client.post("/", {"question": "hello", field: "another-user"})
            self.assertEqual(response.status_code, 400)
        answer.assert_not_called()

    @patch("knowledge_agent.web.views.documents", return_value=[])
    @patch("knowledge_agent.web.views.answer")
    def test_expired_delegation_fails_without_fallback(self, answer: Mock, documents: Mock) -> None:
        answer.side_effect = SignInRequired("expired")
        response = self.client.post("/", {"question": "invoice?"})
        self.assertEqual(response.status_code, 401)
        documents.assert_not_called()
        self.assertNotContains(response, "invoice?", status_code=401)

    @patch("knowledge_agent.web.views.documents", return_value=[])
    @patch("knowledge_agent.web.views.answer")
    def test_native_error_does_not_expose_partial_content(
        self, answer: Mock, documents: Mock
    ) -> None:
        answer.side_effect = ReadFailure(403, "Restricted-source-canary")
        response = self.client.post("/", {"question": "invoice?"})
        self.assertEqual(response.status_code, 503)
        self.assertNotContains(response, "Restricted-source-canary", status_code=503)
        documents.assert_not_called()

    @patch("knowledge_agent.web.views.documents", return_value=[])
    def test_reset_cannot_smuggle_another_conversation(self, documents: Mock) -> None:
        session = self.client.session
        session["conversation_id"] = "native-private-a"
        session.save()
        response = self.client.post("/", {"action": "reset", "conversation_id": "native-private-b"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.session["conversation_id"], "native-private-a")
        documents.assert_not_called()

    @patch("knowledge_agent.web.views.documents")
    @patch("knowledge_agent.web.views.answer")
    def test_model_and_filename_html_are_escaped(self, answer: Mock, documents: Mock) -> None:
        answer.return_value = '<script>alert("model")</script>'
        documents.return_value = [
            Document("<img src=x onerror=alert(1)>", "https://synthetic.sharepoint.com/file")
        ]
        response = self.client.post("/", {"question": "hello"})
        self.assertContains(response, "&lt;script&gt;")
        self.assertContains(response, "&lt;img")
        self.assertNotContains(response, '<script>alert("model")</script>')
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertIn("frame-ancestors 'none'", response["Content-Security-Policy"])

    @patch("knowledge_agent.web.views.documents", return_value=[])
    def test_two_users_do_not_share_native_conversation_session(self, documents: Mock) -> None:
        session = self.client.session
        session["conversation_id"] = "native-private-a"
        session.save()
        second = Client()
        user_b = get_user_model().objects.create_user(username="synthetic-user-b")
        second.force_login(user_b)
        response = second.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("conversation_id", second.session)
        self.assertEqual(self.client.session["conversation_id"], "native-private-a")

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
        with self.assertRaises(SignInRequired):
            native_answer(Mock(), "protected question")
        project.assert_not_called()

    @patch("knowledge_agent.web.identity.time.time", return_value=1700000000)
    @patch("knowledge_agent.web.identity.client")
    def test_msal_relative_expiry_is_used_without_an_expires_on_field(
        self, client: Mock, clock: Mock
    ) -> None:
        request = Mock()
        request.user = self.user
        request.session = {"home_account_id": "synthetic-home"}
        app = client.return_value
        app.get_accounts.return_value = [{"home_account_id": "synthetic-home"}]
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
        ):
            self.assertIsNone(source_url(url))
