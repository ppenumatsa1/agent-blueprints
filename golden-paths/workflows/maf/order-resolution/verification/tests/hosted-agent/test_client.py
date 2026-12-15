import copy
import io
import json
import threading
import unittest
import urllib.request
import urllib.response
from email.message import Message
from types import SimpleNamespace

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind
from opentelemetry.trace import StatusCode
from unittest.mock import Mock, patch

from order_resolution_hosted.client import (
    AmbiguousCreate,
    ConversationBinding,
    HostedContinuationUnavailable,
    HostedRequestRejected,
    HostedResponseFailed,
    MemoryOperationJournal,
    OperationStatus,
    ResponsesClient,
    TokenProvider,
    _post_json,
    _RejectRedirects,
)


class FakeCredential:
    def __init__(self):
        self.scopes = []

    def get_token(self, scope):
        self.scopes.append(scope)
        return SimpleNamespace(token="managed-identity-token")


class FakeResponse:
    def __init__(self, status_code=200, body=None):
        self.status_code = status_code
        self._body = body or {"id": "resp-1"}

    def json(self):
        return self._body

    def raise_for_status(self):
        raise RuntimeError(f"HTTP {self.status_code}")


class MalformedResponse(FakeResponse):
    def json(self):
        raise ValueError("private-response-body")


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.journal = MemoryOperationJournal()
        self.credential = FakeCredential()
        self.binding = ConversationBinding("conversation")

    def client(self, post):
        client = ResponsesClient(
            "https://example.test/agents/order/endpoint/responses?api-version=v1",
            self.journal,
            conversation_endpoint="https://example.test/openai/conversations?api-version=v1",
            token_provider=TokenProvider(self.credential),
            post=post,
        )
        client._pending_wire_call_id = Mock(return_value="call-native-projection")
        return client

    def test_request_scoped_oauth_provider_is_fresh_and_not_persisted(self):
        requests = []

        def post(_endpoint, **kwargs):
            requests.append(kwargs)
            return FakeResponse(body={"id": f"resp-{len(requests)}"})

        endpoint = "https://example.test/agents/order/endpoint/responses?api-version=v1"
        owner_auth = SimpleNamespace(
            authorization_header=Mock(return_value="Bearer offline-owner-marker"),
            prewarm=Mock(),
        )
        reviewer_auth = SimpleNamespace(
            authorization_header=Mock(return_value="Bearer offline-reviewer-marker"),
            prewarm=Mock(),
        )
        owner = ResponsesClient(
            endpoint,
            self.journal,
            token_provider=owner_auth,
            post=post,
        )
        reviewer = ResponsesClient(
            endpoint,
            self.journal,
            token_provider=reviewer_auth,
            post=post,
        )
        reviewer._pending_wire_call_id = Mock(return_value="call-native-projection")
        owner.start(operation_id="start", binding=self.binding, case_id="case")
        reviewer.resume(
            operation_id="resume",
            binding=self.binding,
            request_id="business-handle",
            decision={
                "case_id": "case",
                "conversation_id": "conversation",
                "channel": "foundry-responses",
                "handle": "business-handle",
                "decision": "approved",
            },
        )
        owner_auth.authorization_header.assert_called_once_with()
        reviewer_auth.authorization_header.assert_called_once_with()
        self.assertEqual(
            [request["headers"]["Authorization"] for request in requests],
            ["Bearer offline-owner-marker", "Bearer offline-reviewer-marker"],
        )
        for request in requests:
            self.assertTrue(request["json"]["background"])
            self.assertTrue(request["json"]["store"])
            self.assertNotIn("-marker", json.dumps(request["json"]))
            self.assertFalse(any(key.lower().startswith("x-client-") for key in request["headers"]))
        self.assertNotIn("-marker", repr(self.journal._records))

    def test_request_oauth_failure_does_not_claim_or_fall_back_to_workload_identity(self):
        post = Mock(return_value=FakeResponse())
        authorization = Mock(side_effect=PermissionError("offline authentication expired"))

        class RequestAuthorization:
            authorization_header = authorization
            prewarm = Mock()

            def __bool__(self):
                return False

        with patch(
            "order_resolution_hosted.client.DefaultAzureCredential",
            side_effect=AssertionError("Workload fallback is not permitted."),
        ):
            client = ResponsesClient(
                "https://example.test/responses",
                self.journal,
                token_provider=RequestAuthorization(),
                post=post,
            )
            with self.assertRaises(PermissionError):
                client.start(operation_id="start", binding=self.binding, case_id="case")
            post.assert_not_called()
            self.assertIsNone(self.journal.get("start"))
            authorization.side_effect = None
            authorization.return_value = "Bearer offline-fresh-auth-marker"
            self.assertEqual(
                client.start(operation_id="start", binding=self.binding, case_id="case"),
                "resp-1",
            )
        self.assertEqual(
            post.call_args.kwargs["headers"]["Authorization"], "Bearer offline-fresh-auth-marker"
        )

    def test_project_conversations_and_runtime_use_explicit_separate_token_providers(self):
        requests = []
        retrievals = []
        runtime = SimpleNamespace(
            authorization_header=Mock(return_value="Bearer offline-blueprint-marker"),
            prewarm=Mock(),
        )
        conversations = SimpleNamespace(
            authorization_header=Mock(return_value="Bearer offline-foundry-marker"),
            prewarm=Mock(),
        )

        def post(endpoint, **kwargs):
            requests.append((endpoint, kwargs))
            return FakeResponse(
                body={"id": "conversation" if endpoint.endswith("/conversations") else "resp-1"}
            )

        def get(_endpoint, **kwargs):
            retrievals.append(kwargs)
            return FakeResponse(
                body={
                    "id": "resp-1",
                    "status": "completed",
                    "error": None,
                    "conversation": {"id": "conversation"},
                    "metadata": {"operation_id": "case:case:start"},
                    "output": [
                        {
                            "type": "function_call",
                            "name": "request_info",
                            "call_id": "wire-call",
                            "arguments": json.dumps(
                                {
                                    "request_id": "wire-call",
                                    "request": {
                                        "case_id": "case",
                                        "conversation_id": "conversation",
                                    },
                                }
                            ),
                        }
                    ],
                }
            )

        client = ResponsesClient(
            "https://example.test/agents/order/endpoint/protocols/openai/responses",
            self.journal,
            conversation_endpoint="https://example.test/openai/v1/conversations",
            token_provider=runtime,
            conversation_token_provider=conversations,
            post=post,
            get=get,
        )
        client.prewarm()
        runtime.prewarm.assert_called_once_with()
        conversations.prewarm.assert_called_once_with()
        binding = client.create_conversation(operation_id="conversation-create")
        client.start(operation_id="case:case:start", binding=binding, case_id="case")
        client.resume(
            operation_id="resume",
            binding=binding,
            request_id="business-handle",
            decision={
                "case_id": "case",
                "conversation_id": "conversation",
                "channel": "foundry-responses",
                "handle": "business-handle",
                "decision": "approved",
            },
        )
        self.assertEqual(
            [request["headers"]["Authorization"] for _, request in requests],
            [
                "Bearer offline-foundry-marker",
                "Bearer offline-blueprint-marker",
                "Bearer offline-blueprint-marker",
            ],
        )
        self.assertEqual(
            retrievals[0]["headers"]["Authorization"], "Bearer offline-blueprint-marker"
        )
        self.assertEqual(runtime.authorization_header.call_count, 3)
        conversations.authorization_header.assert_called_once_with()
        self.assertEqual(binding, self.binding)
        for _, request in requests:
            self.assertNotIn("-marker", json.dumps(request["json"]))
        self.assertNotIn("-marker", repr(self.journal._records))

    def test_conversation_provider_failure_never_uses_runtime_credentials(self):
        runtime = SimpleNamespace(authorization_header=Mock(), prewarm=Mock())
        conversations = SimpleNamespace(
            authorization_header=Mock(side_effect=PermissionError("offline denied")),
            prewarm=Mock(),
        )
        post = Mock()
        client = ResponsesClient(
            "https://example.test/responses",
            self.journal,
            conversation_endpoint="https://example.test/conversations",
            token_provider=runtime,
            conversation_token_provider=conversations,
            post=post,
        )
        with self.assertRaises(PermissionError):
            client.create_conversation(operation_id="conversation-create")
        runtime.authorization_header.assert_not_called()
        post.assert_not_called()
        self.assertIsNone(self.journal.get("conversation-create"))

    def test_redirect_never_forwards_bearer_and_create_remains_unknown(self):
        observed = []
        code = 302
        location = ""

        class FakeHTTPS(urllib.request.BaseHandler):
            handler_order = 100

            def https_open(self, request):
                observed.append((request.full_url, request.get_header("Authorization")))
                headers = Message()
                headers["Location"] = location
                response = urllib.response.addinfourl(
                    io.BytesIO(b""), headers, request.full_url, code
                )
                response.msg = "Redirect"
                return response

        for code, location in (
            (302, "https://attacker.example/steal"),
            (307, "http://example.test/steal"),
            (308, "https://example.test/other"),
        ):
            with self.subTest(code=code, location=location):
                observed.clear()
                journal = MemoryOperationJournal()
                client = ResponsesClient(
                    "https://example.test/responses",
                    journal,
                    token_provider=TokenProvider(self.credential),
                    post=_post_json,
                )
                opener = urllib.request.build_opener(
                    urllib.request.ProxyHandler({}), _RejectRedirects(), FakeHTTPS()
                )
                with patch("order_resolution_hosted.client.build_opener", return_value=opener):
                    for _ in range(2):
                        with self.assertRaises(AmbiguousCreate):
                            client.start(
                                operation_id="redirected-create",
                                binding=self.binding,
                                case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
                            )
                self.assertEqual(
                    observed, [("https://example.test/responses", "Bearer managed-identity-token")]
                )
                self.assertEqual(journal.get("redirected-create").status, OperationStatus.UNKNOWN)

    def test_injected_transport_redirect_is_unknown_even_if_it_returns_an_id(self):
        client = self.client(lambda *_args, **_kwargs: FakeResponse(status_code=302))
        with self.assertRaises(AmbiguousCreate):
            client.start(
                operation_id="redirect-response",
                binding=self.binding,
                case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
            )
        self.assertEqual(self.journal.get("redirect-response").status, OperationStatus.UNKNOWN)

    def test_managed_identity_token_and_duplicate_acknowledgment(self):
        requests = []

        def post(*args, **kwargs):
            requests.append((args, kwargs))
            return FakeResponse()

        client = self.client(post)
        first = client.start(
            operation_id="start-1",
            binding=self.binding,
            case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
        )
        duplicate = client.start(
            operation_id="start-1",
            binding=self.binding,
            case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
        )
        self.assertEqual((first, duplicate), ("resp-1", "resp-1"))
        self.assertEqual(len(requests), 1)
        self.assertEqual(self.credential.scopes, ["https://ai.azure.com/.default"])
        self.assertEqual(
            requests[0][1]["headers"]["Authorization"],
            "Bearer managed-identity-token",
        )
        payload = requests[0][1]["json"]
        self.assertTrue(payload["background"])
        self.assertNotIn("agent_session_id", payload)
        self.assertEqual(payload["metadata"], {"operation_id": "start-1"})

    def test_completed_policy_failure_requires_exact_acknowledged_response(self):
        case_id = "c3dc94c3-7772-4249-bf63-95597591f49c"
        operation_id = f"case:{case_id}:start"
        output = {
            "case_id": case_id,
            "decision": "failed",
            "failure_code": "policy_evidence_missing",
        }
        body = {
            "id": "resp-1",
            "status": "completed",
            "conversation": {"id": self.binding.conversation_id},
            "metadata": {"operation_id": operation_id},
            "output": [{"type": "structured_outputs", "output": output}],
        }
        gets = []

        def get(endpoint, **kwargs):
            gets.append((endpoint, kwargs))
            return FakeResponse(body=body)

        client = ResponsesClient(
            "https://example.test/agents/order/endpoint/responses?api-version=v1",
            self.journal,
            token_provider=TokenProvider(self.credential),
            post=lambda *_args, **_kwargs: FakeResponse(),
            get=get,
        )

        def verify(binding=self.binding):
            return client.completed_policy_failure(
                operation_id=operation_id,
                binding=binding,
                case_id=case_id,
                failure_code="policy_evidence_missing",
            )

        self.assertIsNone(verify())
        self.assertEqual(gets, [])
        client.start(operation_id=operation_id, binding=self.binding, case_id=case_id)
        self.assertEqual(verify(), "resp-1")
        self.assertEqual(
            gets[-1][0],
            "https://example.test/agents/order/endpoint/responses/resp-1?api-version=v1",
        )
        self.assertEqual(gets[-1][1]["headers"]["Authorization"], "Bearer managed-identity-token")
        variants = [
            {"id": "resp-other"},
            {"status": "in_progress"},
            {"status": "failed"},
            {"conversation": {"id": "other"}},
            {"metadata": {"operation_id": "other"}},
            {"output": []},
            {"output": [{"type": "message", "output": output}]},
            {"output": [{"type": "structured_outputs", "output": {**output, "case_id": "other"}}]},
            {
                "output": [
                    {"type": "structured_outputs", "output": {**output, "failure_code": "other"}}
                ]
            },
            {"output": [{"type": "structured_outputs", "output": output}] * 2},
        ]
        original = dict(body)
        for change in variants:
            with self.subTest(change=change):
                body.clear()
                body.update(original | change)
                self.assertIsNone(verify())
        body.clear()
        body.update(original)
        before = len(gets)
        self.assertIsNone(verify(ConversationBinding("another-conversation")))
        self.assertEqual(len(gets), before)

    def test_prewarm_populates_only_the_foundry_scope_without_sending_a_request(self):
        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        tracer = provider.get_tracer("test")

        class TracedCredential(FakeCredential):
            def get_token(self, scope):
                with tracer.start_as_current_span("GET /msi/token", kind=SpanKind.CLIENT):
                    return super().get_token(scope)

        requests = []
        credential = TracedCredential()
        client = ResponsesClient(
            "https://example.test/agents/order/endpoint/responses?api-version=v1",
            self.journal,
            token_provider=TokenProvider(credential),
            post=lambda *args, **kwargs: requests.append((args, kwargs)),
        )
        try:
            with patch(
                "order_resolution_hosted.credentials.trace.get_tracer",
                return_value=tracer,
            ):
                client.prewarm()
            spans = {span.name: span for span in exporter.get_finished_spans()}
            boundary = spans["application.credentials.prewarm"]
            token = spans["GET /msi/token"]
            self.assertEqual(credential.scopes, ["https://ai.azure.com/.default"])
            self.assertEqual(requests, [])
            self.assertEqual(token.parent.span_id, boundary.context.span_id)
            self.assertEqual(
                boundary.attributes["blueprint.credential.owner"],
                "application",
            )
            self.assertEqual(
                boundary.attributes["blueprint.credential.audience"],
                "foundry",
            )
        finally:
            provider.shutdown()

    def test_prewarm_failure_is_visible_without_exception_content(self):
        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))

        class FailingCredential:
            @staticmethod
            def get_token(_scope):
                raise RuntimeError("private credential detail")

        client = ResponsesClient(
            "https://example.test/agents/order/endpoint/responses?api-version=v1",
            self.journal,
            token_provider=TokenProvider(FailingCredential()),
            post=lambda *_args, **_kwargs: None,
        )
        try:
            with (
                patch(
                    "order_resolution_hosted.credentials.trace.get_tracer",
                    return_value=provider.get_tracer("test"),
                ),
                self.assertRaisesRegex(RuntimeError, "private credential detail"),
            ):
                client.prewarm()
            span = exporter.get_finished_spans()[-1]
            self.assertEqual(span.name, "application.credentials.prewarm")
            self.assertEqual(span.status.status_code, StatusCode.ERROR)
            self.assertEqual(span.attributes["error.type"], "RuntimeError")
            self.assertFalse(span.events)
            self.assertNotIn("private credential detail", span.to_json())
        finally:
            provider.shutdown()

    def test_current_w3c_context_is_injected_without_sensitive_headers(self):
        requests = []
        provider = TracerProvider()
        tracer = provider.get_tracer("test")

        def post(*args, **kwargs):
            requests.append((args, kwargs))
            return FakeResponse()

        with tracer.start_as_current_span("api.foundry", kind=SpanKind.CLIENT) as span:
            expected_trace_id = f"{span.get_span_context().trace_id:032x}"
            self.client(post).start(
                operation_id="start-traced",
                binding=self.binding,
                case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
            )
        headers = requests[0][1]["headers"]
        self.assertRegex(
            headers["traceparent"],
            rf"^00-{expected_trace_id}-[0-9a-f]{{16}}-[0-9a-f]{{2}}$",
        )
        self.assertNotIn("baggage", {name.casefold() for name in headers})
        self.assertNotIn("tracestate", {name.casefold() for name in headers})

    def test_conversation_create_returns_bound_identity(self):
        requests = []

        def post(*args, **kwargs):
            requests.append((args, kwargs))
            return FakeResponse(body={"id": "conversation-created"})

        binding = self.client(post).create_conversation(
            operation_id="conversation-1",
        )
        self.assertEqual(
            binding,
            ConversationBinding("conversation-created"),
        )
        self.assertIn("/conversations", requests[0][0][0])
        self.assertEqual(
            requests[0][1]["json"],
            {"metadata": {"operation_id": "conversation-1"}},
        )

    def test_rejects_insecure_conversation_endpoint(self):
        for endpoint in (
            "http://example.test/conversations",
            "http://localhost.example/conversations",
            "https://user:password@example.test/conversations",
        ):
            with self.subTest(endpoint=endpoint):
                with self.assertRaises(ValueError):
                    ResponsesClient(
                        "https://example.test/responses",
                        self.journal,
                        conversation_endpoint=endpoint,
                        token_provider=TokenProvider(self.credential),
                    )

    def test_accepts_exact_loopback_http_endpoint(self):
        for endpoint in (
            "http://localhost:8080/responses",
            "http://127.0.0.1:8080/responses",
            "http://[::1]:8080/responses",
        ):
            with self.subTest(endpoint=endpoint):
                ResponsesClient(
                    endpoint,
                    self.journal,
                    token_provider=TokenProvider(self.credential),
                )

    def test_lost_acknowledgment_is_unknown_and_never_replayed(self):
        calls = 0

        def post(*_args, **_kwargs):
            nonlocal calls
            calls += 1
            raise TimeoutError("ack lost")

        client = self.client(post)
        for _ in range(2):
            with self.assertRaises(AmbiguousCreate):
                client.start(
                    operation_id="start-unknown",
                    binding=self.binding,
                    case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
                )
        self.assertEqual(calls, 1)
        self.assertEqual(
            self.journal.get("start-unknown").status,
            OperationStatus.UNKNOWN,
        )

    def test_token_failure_does_not_claim_and_later_retry_posts_once(self):
        requests = []

        class FlakyTokenProvider:
            def __init__(self):
                self.calls = 0

            def authorization_header(self):
                self.calls += 1
                if self.calls == 1:
                    raise RuntimeError("token unavailable")
                return "Bearer recovered-token"

        token_provider = FlakyTokenProvider()

        def post(*args, **kwargs):
            requests.append((args, kwargs))
            return FakeResponse()

        client = ResponsesClient(
            "https://example.test/agents/order/endpoint/responses?api-version=v1",
            self.journal,
            token_provider=token_provider,
            post=post,
        )

        with self.assertRaisesRegex(RuntimeError, "token unavailable"):
            client.start(
                operation_id="start-token-retry",
                binding=self.binding,
                case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
            )
        self.assertIsNone(self.journal.get("start-token-retry"))
        self.assertEqual(requests, [])

        for _ in range(2):
            self.assertEqual(
                client.start(
                    operation_id="start-token-retry",
                    binding=self.binding,
                    case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
                ),
                "resp-1",
            )
        self.assertEqual(token_provider.calls, 2)
        self.assertEqual(len(requests), 1)
        self.assertEqual(
            self.journal.get("start-token-retry").status,
            OperationStatus.ACKNOWLEDGED,
        )

    def test_existing_pending_claim_is_unknown_and_never_sent(self):
        case_id = "c3dc94c3-7772-4249-bf63-95597591f49c"
        client = self.client(lambda *_args, **_kwargs: self.fail("POST must not run"))
        payload = {
            "background": True,
            "conversation": {"id": self.binding.conversation_id},
            "input": '{"case_id":"' + case_id + '"}',
            "metadata": {"operation_id": "start-pending"},
            "store": True,
        }
        claim = self.journal.claim(
            "start-pending",
            client._digest(client._endpoint, payload),
        )
        self.assertTrue(claim.acquired)
        with self.assertRaises(AmbiguousCreate):
            client.start(
                operation_id="start-pending",
                binding=self.binding,
                case_id=case_id,
            )
        self.assertEqual(
            self.journal.get("start-pending").status,
            OperationStatus.UNKNOWN,
        )

    def test_concurrent_pending_claim_does_not_duplicate_post(self):
        entered = threading.Event()
        release = threading.Event()
        calls = 0

        def post(*_args, **_kwargs):
            nonlocal calls
            calls += 1
            entered.set()
            release.wait(timeout=5)
            return FakeResponse()

        client = self.client(post)
        errors = []

        def first():
            try:
                client.start(
                    operation_id="start-concurrent",
                    binding=self.binding,
                    case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
                )
            except Exception as exc:
                errors.append(exc)

        thread = threading.Thread(target=first)
        thread.start()
        self.assertTrue(entered.wait(timeout=5))
        with self.assertRaises(AmbiguousCreate):
            client.start(
                operation_id="start-concurrent",
                binding=self.binding,
                case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
            )
        release.set()
        thread.join(timeout=5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(calls, 1)
        self.assertEqual(
            self.journal.get("start-concurrent").status,
            OperationStatus.ACKNOWLEDGED,
        )

    def test_resume_retries_only_the_in_progress_conversation_lock(self):
        requests = []
        locked = FakeResponse(
            status_code=409,
            body={
                "error": {
                    "type": "conflict",
                    "code": "conversation_locked",
                    "message": "Conversation is locked \u2014 task is in_progress",
                }
            },
        )
        responses = iter((locked, FakeResponse(body={"id": "resume-response"})))

        def post(*args, **kwargs):
            requests.append((args, kwargs))
            return next(responses)

        client = self.client(post)
        arguments = {
            "operation_id": "resume-lock",
            "binding": self.binding,
            "request_id": "request-1",
            "decision": {
                "handle": "request-1",
                "channel": "foundry-responses",
                "conversation_id": "conversation",
                "decision": "approved",
            },
        }
        with patch("order_resolution_hosted.client.time.sleep") as sleep:
            self.assertEqual(client.resume(**arguments), "resume-response")
        sleep.assert_called_once()
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[0][1]["json"], requests[1][1]["json"])
        self.assertGreater(requests[1][1]["timeout"], 0)
        self.assertLessEqual(requests[1][1]["timeout"], requests[0][1]["timeout"])
        self.assertEqual(self.journal.get("resume-lock").status, OperationStatus.ACKNOWLEDGED)
        self.assertEqual(client.resume(**arguments), "resume-response")
        self.assertEqual(len(requests), 2)

    def test_resume_does_not_retry_other_rejections_or_an_exhausted_lock(self):
        lock_error = {
            "type": "conflict",
            "code": "conversation_locked",
            "message": "Conversation is locked \u2014 task is in_progress",
        }
        cases = (
            (409, {**lock_error, "message": "Conversation is locked \u2014 task is completed"}, 10),
            (409, {**lock_error, "code": "conversation_fork_not_supported"}, 10),
            (409, {**lock_error, "type": "other"}, 10),
            (400, lock_error, 10),
            (409, lock_error, 0),
        )
        for index, (status, error, wait) in enumerate(cases):
            with self.subTest(status=status, error=error, wait=wait):
                requests = []

                def post(*_args, **kwargs):
                    requests.append(kwargs)
                    return FakeResponse(status_code=status, body={"error": error})

                operation_id = f"resume-rejected-{index}"
                client = self.client(post)
                arguments = {
                    "operation_id": operation_id,
                    "binding": self.binding,
                    "request_id": "request-1",
                    "decision": {
                        "handle": "request-1",
                        "channel": "foundry-responses",
                        "conversation_id": "conversation",
                    },
                }
                with (
                    patch("order_resolution_hosted.client._CONVERSATION_LOCK_WAIT_SECONDS", wait),
                    patch("order_resolution_hosted.client.time.sleep") as sleep,
                    self.assertRaises(RuntimeError),
                ):
                    client.resume(**arguments)
                sleep.assert_not_called()
                self.assertEqual(len(requests), 1)
                self.assertEqual(self.journal.get(operation_id).status, OperationStatus.REJECTED)
                with self.assertRaisesRegex(RuntimeError, "previously rejected"):
                    client.resume(**arguments)
                self.assertEqual(len(requests), 1)

    def test_resume_lock_followed_by_lost_acknowledgment_is_not_replayed(self):
        calls = 0

        def post(*_args, **_kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                return FakeResponse(
                    status_code=409,
                    body={
                        "error": {
                            "type": "conflict",
                            "code": "conversation_locked",
                            "message": "Conversation is locked \u2014 task is in_progress",
                        }
                    },
                )
            raise TimeoutError("ack lost")

        client = self.client(post)
        arguments = {
            "operation_id": "resume-lock-unknown",
            "binding": self.binding,
            "request_id": "request-1",
            "decision": {
                "handle": "request-1",
                "channel": "foundry-responses",
                "conversation_id": "conversation",
            },
        }
        with patch("order_resolution_hosted.client.time.sleep"):
            for _ in range(2):
                with self.assertRaises(AmbiguousCreate):
                    client.resume(**arguments)
        self.assertEqual(calls, 2)
        self.assertEqual(self.journal.get("resume-lock-unknown").status, OperationStatus.UNKNOWN)

    def test_start_does_not_retry_a_conversation_lock(self):
        requests = []

        def post(*_args, **kwargs):
            requests.append(kwargs)
            return FakeResponse(
                status_code=409,
                body={
                    "error": {
                        "type": "conflict",
                        "code": "conversation_locked",
                        "message": "Conversation is locked \u2014 task is in_progress",
                    }
                },
            )

        with patch("order_resolution_hosted.client.time.sleep") as sleep:
            with self.assertRaises(RuntimeError):
                self.client(post).start(
                    operation_id="start-lock",
                    binding=self.binding,
                    case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
                )
        sleep.assert_not_called()
        self.assertEqual(len(requests), 1)
        self.assertEqual(self.journal.get("start-lock").status, OperationStatus.REJECTED)

    def test_malformed_success_is_unknown_without_private_response_evidence(self):
        client = self.client(lambda *_args, **_kwargs: MalformedResponse())
        with self.assertRaises(AmbiguousCreate) as captured:
            client.start(
                operation_id="start-malformed",
                binding=self.binding,
                case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
            )
        self.assertNotIn("private-response-body", str(captured.exception))
        self.assertIsNone(captured.exception.__cause__)
        self.assertIsNone(captured.exception.__context__)
        self.assertEqual(
            self.journal.get("start-malformed").status,
            OperationStatus.UNKNOWN,
        )
        with self.assertRaises(AmbiguousCreate):
            client.start(
                operation_id="start-malformed",
                binding=self.binding,
                case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
            )

    def test_authoritative_reconciliation_requires_one_remote_id(self):
        client = self.client(lambda *_args, **_kwargs: (_ for _ in ()).throw(TimeoutError()))
        with self.assertRaises(AmbiguousCreate):
            client.start(
                operation_id="start-reconcile",
                binding=self.binding,
                case_id="c3dc94c3-7772-4249-bf63-95597591f49c",
            )
        unchanged = client.reconcile_acknowledgment("start-reconcile", [])
        self.assertEqual(unchanged.status, OperationStatus.UNKNOWN)
        reconciled = client.reconcile_acknowledgment(
            "start-reconcile",
            ["resp-authoritative"],
        )
        self.assertEqual(reconciled.status, OperationStatus.ACKNOWLEDGED)
        self.assertEqual(reconciled.remote_id, "resp-authoritative")

    def test_explicit_response_failure_is_terminal_and_retains_remote_id(self):
        requests = []

        def post(*args, **kwargs):
            requests.append((args, kwargs))
            return FakeResponse(
                body={"id": "resp-failed", "status": "failed", "error": {"message": "private"}}
            )

        arguments = {
            "operation_id": "start-failed",
            "binding": self.binding,
            "case_id": "c3dc94c3-7772-4249-bf63-95597591f49c",
        }
        client = self.client(post)
        with self.assertRaises(HostedResponseFailed) as captured:
            client.start(**arguments)
        self.assertNotIn("private", str(captured.exception))
        record = self.journal.get("start-failed")
        self.assertEqual((record.status, record.remote_id), (OperationStatus.FAILED, "resp-failed"))
        self.assertEqual(client.reconcile_acknowledgment("start-failed", ["resp-failed"]), record)
        with self.assertRaises(HostedResponseFailed):
            self.client(post).start(**arguments)
        with self.assertRaisesRegex(ValueError, "different request content"):
            client.start(**{**arguments, "case_id": "different-case"})
        self.assertEqual(len(requests), 1)

    def test_delegated_start_retains_known_failure_and_never_replays(self):
        post = Mock(
            return_value=FakeResponse(
                body={"id": "resp-denied", "status": "failed", "error": {"message": "private"}}
            )
        )
        arguments = {
            "operation_id": "start-delegated-failed",
            "binding": self.binding,
            "case_id": "c3dc94c3-7772-4249-bf63-95597591f49c",
            "authorization_header": Mock(return_value="Bearer private-user-marker"),
        }
        client = self.client(post)
        for _ in range(2):
            with self.assertRaises(HostedResponseFailed) as captured:
                client.start_delegated(**arguments)
            self.assertNotIn("private", str(captured.exception))
        record = self.journal.get(arguments["operation_id"])
        self.assertEqual((record.status, record.remote_id), (OperationStatus.FAILED, "resp-denied"))
        post.assert_called_once()
        arguments["authorization_header"].assert_called_once()
        self.assertNotIn("private", repr(self.journal._records))

    def test_authentication_and_authorization_rejections_are_distinct_and_not_replayed(self):
        for status in (401, 403):
            with self.subTest(status=status):
                post = Mock(
                    return_value=FakeResponse(status_code=status, body={"private": "secret"})
                )
                client = self.client(post)
                arguments = {
                    "operation_id": f"start-{status}",
                    "binding": self.binding,
                    "case_id": "case",
                }
                with self.assertRaises(HostedRequestRejected) as captured:
                    client.start(**arguments)
                self.assertEqual(captured.exception.status_code, status)
                self.assertNotIn("secret", str(captured.exception))
                with self.assertRaisesRegex(RuntimeError, "previously rejected"):
                    client.start(**arguments)
                self.assertEqual(
                    self.journal.get(arguments["operation_id"]).status, OperationStatus.REJECTED
                )
                post.assert_called_once()

    def test_delegated_start_nonterminal_response_remains_unknown_without_replay(self):
        post = Mock(return_value=FakeResponse(body={"id": "resp-running", "status": "in_progress"}))
        arguments = {
            "operation_id": "start-delegated-unknown",
            "binding": self.binding,
            "case_id": "c3dc94c3-7772-4249-bf63-95597591f49c",
            "authorization_header": Mock(return_value="Bearer private-user-marker"),
        }
        client = self.client(post)
        for _ in range(2):
            with self.assertRaises(AmbiguousCreate):
                client.start_delegated(**arguments)
        self.assertEqual(
            self.journal.get(arguments["operation_id"]).status, OperationStatus.UNKNOWN
        )
        post.assert_called_once()
        arguments["authorization_header"].assert_called_once()

    def test_resume_rejects_cross_channel_or_conversation(self):
        client = self.client(lambda *_args, **_kwargs: FakeResponse())
        decision = {
            "handle": "request-1",
            "channel": "api",
            "conversation_id": "conversation",
        }
        with self.assertRaises(PermissionError):
            client.resume(
                operation_id="resume-1",
                binding=self.binding,
                request_id="request-1",
                decision=decision,
            )

    def test_resume_serializes_structured_function_output(self):
        requests = []

        def post(*args, **kwargs):
            requests.append((args, kwargs))
            return FakeResponse()

        decision = {
            "handle": "request-1",
            "channel": "foundry-responses",
            "conversation_id": "conversation",
            "decision": "approved",
        }
        self.client(post).resume(
            operation_id="resume-structured",
            binding=self.binding,
            request_id="request-1",
            decision=decision,
        )
        output = requests[0][1]["json"]["input"][0]["output"]
        self.assertIsInstance(output, str)
        self.assertEqual(__import__("json").loads(output), decision)
        self.assertNotIn("agent_session_id", requests[0][1]["json"])

    def test_pending_wire_alias_requires_exact_authoritative_response(self):
        case_id = "synthetic-case"
        operation_id = f"case:{case_id}:start"
        arguments = {
            "request_id": "call-wire",
            "request": {"case_id": case_id, "conversation_id": "conversation"},
        }
        expected = {
            "id": "resp-start",
            "status": "completed",
            "error": None,
            "conversation": {"id": "conversation"},
            "metadata": {"operation_id": operation_id},
            "output": [
                {
                    "type": "function_call",
                    "name": "request_info",
                    "call_id": "call-wire",
                    "arguments": json.dumps(arguments),
                }
            ],
        }
        variants = [expected]
        for field, value in (
            ("id", "resp-other"),
            ("status", "incomplete"),
            ("conversation", {"id": "other"}),
            ("metadata", {"operation_id": "other"}),
            ("error", {"message": "synthetic"}),
            ("output", []),
            ("output", expected["output"] * 2),
        ):
            variants.append({**expected, field: value})
        for field, value in (("call_id", "../unsafe"), ("arguments", "malformed")):
            variants.append({**expected, "output": [{**expected["output"][0], field: value}]})
        for value in (
            {**arguments, "request_id": "other"},
            {**arguments, "request": {**arguments["request"], "case_id": "other"}},
            {**arguments, "request": {**arguments["request"], "conversation_id": "other"}},
        ):
            variants.append(
                {
                    **expected,
                    "output": [{**expected["output"][0], "arguments": json.dumps(value)}],
                }
            )
        for index, body in enumerate(variants):
            with self.subTest(index=index):
                journal = MemoryOperationJournal()
                posted = []

                def post(_endpoint, **values):
                    posted.append(values["json"])
                    return FakeResponse(body={"id": "resp-start"})

                client = ResponsesClient(
                    "https://example.test/responses?api-version=v1",
                    journal,
                    token_provider=TokenProvider(self.credential),
                    post=post,
                    get=lambda *_args, **_kwargs: FakeResponse(body=copy.deepcopy(body)),
                )
                client.start(operation_id=operation_id, binding=self.binding, case_id=case_id)
                decision = {
                    "case_id": case_id,
                    "handle": "native-handle",
                    "channel": "foundry-responses",
                    "conversation_id": "conversation",
                }
                if index == 0:
                    client.resume(
                        operation_id="resume",
                        binding=self.binding,
                        request_id="native-handle",
                        decision=decision,
                    )
                    self.assertEqual(posted[1]["input"][0]["call_id"], "call-wire")
                else:
                    with self.assertRaises(HostedContinuationUnavailable):
                        client.resume(
                            operation_id="resume",
                            binding=self.binding,
                            request_id="native-handle",
                            decision=decision,
                        )
                    self.assertEqual(len(posted), 1)
                    self.assertIsNone(journal.get("resume"))
                self.assertEqual(journal.get(operation_id).status, OperationStatus.ACKNOWLEDGED)

        for states in (
            ("queued", "completed"),
            ("in_progress", "in_progress"),
            ("failed",),
        ):
            with self.subTest(states=states):
                client = ResponsesClient(
                    "https://example.test/responses?api-version=v1",
                    self.journal,
                    token_provider=TokenProvider(self.credential),
                    post=lambda *_args, **_kwargs: FakeResponse(body={"id": "resp-start"}),
                    get=Mock(
                        side_effect=[
                            FakeResponse(body={**expected, "status": state}) for state in states
                        ]
                    ),
                )
                client.start(operation_id=operation_id, binding=self.binding, case_id=case_id)
                with (
                    patch("order_resolution_hosted.client.time.sleep") as sleep,
                    patch(
                        "order_resolution_hosted.client.time.monotonic",
                        side_effect=[0, 0, 0, 0, 10],
                    ),
                ):
                    if states[-1] == "completed":
                        self.assertEqual(
                            client._pending_wire_call_id(self.binding, case_id), "call-wire"
                        )
                    else:
                        error = (
                            HostedResponseFailed
                            if states[-1] == "failed"
                            else HostedContinuationUnavailable
                        )
                        with self.assertRaises(error):
                            client._pending_wire_call_id(self.binding, case_id)
                self.assertEqual(client._get.call_count, len(states))
                self.assertEqual(sleep.call_count, len(states) - 1)
                self.assertEqual(
                    self.journal.get(operation_id).status, OperationStatus.ACKNOWLEDGED
                )

    def test_unavailable_start_cannot_claim_or_dispatch_a_resume(self):
        for status in (None, OperationStatus.UNKNOWN):
            with self.subTest(status=status):
                journal = MemoryOperationJournal()
                post = Mock()
                client = ResponsesClient(
                    "https://example.test/responses?api-version=v1",
                    journal,
                    token_provider=TokenProvider(self.credential),
                    post=post,
                    get=Mock(),
                )
                if status is not None:
                    digest = client._digest(
                        client._endpoint,
                        client._start_payload("case:synthetic:start", self.binding, "synthetic"),
                    )
                    record = journal.claim("case:synthetic:start", digest).record
                    from dataclasses import replace

                    journal.update(replace(record, status=status))
                with self.assertRaises(HostedContinuationUnavailable):
                    client.resume(
                        operation_id="resume",
                        binding=self.binding,
                        request_id="native-handle",
                        decision={
                            "case_id": "synthetic",
                            "handle": "native-handle",
                            "conversation_id": "conversation",
                            "channel": "foundry-responses",
                        },
                    )
                post.assert_not_called()
                client._get.assert_not_called()
                self.assertIsNone(journal.get("resume"))


if __name__ == "__main__":
    unittest.main()
