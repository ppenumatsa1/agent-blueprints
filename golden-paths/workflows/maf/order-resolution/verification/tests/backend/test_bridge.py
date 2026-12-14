import asyncio
import json
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.errors import install_exception_handlers
from app.domain.errors import (
    HostedAccessDenied,
    HostedAuthenticationFailed,
    HostedExecutionFailed,
    HostedOutcomeUnknown,
    HostedWorkflowError,
)
from app.domain.models import Principal
from app.infrastructure.identity import AuthenticatedRequest
from app.order_resolution.approval_policy import DELEGATED_APPROVAL_PREFIX
from app.order_resolution.durability import Decision, DecisionCommand
from order_resolution_hosted.bridge import (
    HOSTED_CHANNEL,
    ResponsesWorkflowHost,
    build_workflow_host,
)
from order_resolution_hosted.client import (
    FOUNDRY_SCOPE,
    AmbiguousCreate,
    ConversationBinding,
    HostedRequestRejected,
    HostedResponseFailed,
    MemoryOperationJournal,
    ResponsesClient,
    TokenProvider,
)


class FakeResponses:
    def __init__(self, events):
        self.events = events

    def create_conversation(self, **values):
        self.events.append(("conversation", values))
        return ConversationBinding("conversation-server-selected")

    def start(self, **values):
        self.events.append(("start", values))
        return "response-start"

    def resume(self, **values):
        self.events.append(("resume", values))
        return "response-resume"


class FakeAuthority:
    def __init__(self, events, binding=None):
        self.events = events
        self.binding = binding

    def bind_start(self, case_id, principal, **values):
        self.events.append(("bind-start", case_id, principal, values))
        self.binding = ConversationBinding(values["conversation_id"])

    def load_binding(self, case_id):
        self.events.append(("load-binding", case_id))
        return self.binding

    def bind_resume(self, case_id, principal, **values):
        self.events.append(("bind-resume", case_id, principal, values))


class HostedErrorEnvelopeTests(unittest.TestCase):
    def test_only_bounded_hosted_categories_are_returned(self):
        app = FastAPI()
        install_exception_handlers(app)
        failures = {
            "authn": HostedAuthenticationFailed,
            "authz": HostedAccessDenied,
            "execution": HostedExecutionFailed,
            "unknown": HostedOutcomeUnknown,
        }

        @app.get("/{kind}")
        def fail(kind: str):
            raise failures[kind]("private-canary")

        for kind, code in (
            ("authn", "hosted_authentication_failed"),
            ("authz", "hosted_access_denied"),
            ("execution", "hosted_execution_failed"),
            ("unknown", "hosted_outcome_unknown"),
        ):
            with self.subTest(kind=kind):
                response = TestClient(app).get(f"/{kind}")
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()["code"], code)
                self.assertNotIn("private-canary", response.text)

    def test_client_bridge_api_preserve_bounded_failure_without_replaying(self):
        for operation in ("conversation", "start"):
            with self.subTest(operation=operation):
                self.assert_rejected_operation_not_resent(operation)

    def assert_rejected_operation_not_resent(self, operation):
        app = FastAPI()
        install_exception_handlers(app)
        denied = SimpleNamespace(status_code=403)
        accepted = SimpleNamespace(status_code=200, json=lambda: {"id": "conversation"})
        replies = [denied] if operation == "conversation" else [accepted, denied]
        post = Mock(side_effect=replies)
        token = TokenProvider(Mock(get_token=Mock(return_value=SimpleNamespace(token="synthetic"))))
        responses = ResponsesClient(
            "https://example.test/responses",
            MemoryOperationJournal(),
            conversation_endpoint="https://example.test/conversations",
            token_provider=token,
            post=post,
        )
        host = ResponsesWorkflowHost(responses, FakeAuthority([]))
        case_id = uuid4()

        @app.post("/start")
        async def start():
            await host.start(case_id, SimpleNamespace(subject="owner"))

        with TestClient(app) as client:
            first = client.post("/start")
            second = client.post("/start")
        self.assertEqual((first.status_code, first.json()["code"]), (503, "hosted_access_denied"))
        self.assertEqual(second.status_code, 503)
        self.assertEqual(
            second.json(),
            {
                "code": "hosted_previously_rejected",
                "detail": "The hosted request was previously rejected and was not re-sent.",
            },
        )
        self.assertEqual(post.call_count, len(replies))


class BridgeTests(unittest.IsolatedAsyncioTestCase):
    def test_initialize_prewarms_the_app_owned_foundry_credential(self):
        responses = Mock()
        host = ResponsesWorkflowHost(responses, Mock())
        host.initialize()
        responses.prewarm.assert_called_once_with()

    def setUp(self):
        self.case_id = uuid4()
        self.owner = Principal(
            "tenant",
            "owner",
            frozenset({"workflow.read"}),
            frozenset(),
        )
        self.reviewer = Principal(
            "tenant",
            "reviewer",
            frozenset({"workflow.read", "workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )

    def command(self, **changes):
        values = {
            "case_id": str(self.case_id),
            "proposal_version": 2,
            "action": "partial_refund_10",
            "destination_id": "synthetic-refund",
            "handle": "approval-request",
            "decision": Decision.APPROVED,
            "scope": "workflow.approve",
            "channel": HOSTED_CHANNEL,
        }
        values.update(changes)
        return DecisionCommand(**values)

    async def test_start_creates_conversation_then_prebinds_before_responses_dispatch(self):
        events = []
        authority = FakeAuthority(events)
        host = ResponsesWorkflowHost(FakeResponses(events), authority)

        await host.start(self.case_id, self.owner)

        self.assertEqual([event[0] for event in events], ["conversation", "bind-start", "start"])
        conversation = events[0][1]
        self.assertEqual(conversation["operation_id"], f"case:{self.case_id}:conversation")
        self.assertNotIn("caller_id", conversation)
        self.assertNotIn("session_id", conversation)
        binding = events[1][3]
        self.assertEqual(binding["conversation_id"], "conversation-server-selected")
        self.assertNotIn("caller_id", binding)
        self.assertNotIn("session_id", binding)
        self.assertEqual(events[2][1]["operation_id"], f"case:{self.case_id}:start")
        self.assertNotIn("agent_session_id", events[2][1])

    async def test_start_and_resume_surface_explicit_responses_failure(self):
        binding = ConversationBinding("conversation-server-selected")
        responses = Mock()
        responses.create_conversation.return_value = binding
        responses.start.side_effect = HostedResponseFailed
        responses.resume.side_effect = HostedResponseFailed
        host = ResponsesWorkflowHost(responses, FakeAuthority([], binding))

        with self.assertRaisesRegex(HostedWorkflowError, "Foundry returned a failed response"):
            await host.start(self.case_id, self.owner)
        with self.assertRaisesRegex(HostedWorkflowError, "Foundry returned a failed response"):
            await host.resume(self.case_id, self.reviewer, self.command())

    async def test_typed_hosted_outcomes_propagate_from_conversation_and_dispatch(self):
        binding = ConversationBinding("conversation-server-selected")
        for source in ("create_conversation", "start"):
            for failure, expected in (
                (HostedRequestRejected(401), HostedAuthenticationFailed),
                (HostedRequestRejected(403), HostedAccessDenied),
                (AmbiguousCreate("private"), HostedOutcomeUnknown),
            ):
                with self.subTest(source=source, expected=expected):
                    responses = Mock()
                    responses.create_conversation.return_value = binding
                    getattr(responses, source).side_effect = failure
                    host = ResponsesWorkflowHost(responses, FakeAuthority([], binding))
                    with self.assertRaises(expected):
                        await host.start(self.case_id, self.owner)
        responses = Mock()
        responses.create_conversation.return_value = binding
        responses.start.side_effect = HostedResponseFailed()
        with self.assertRaises(HostedExecutionFailed):
            await ResponsesWorkflowHost(responses, FakeAuthority([], binding)).start(
                self.case_id, self.owner
            )

    async def test_cancelled_dispatch_does_not_cancel_or_replay_inflight_create(self):
        started = threading.Event()
        release = threading.Event()
        finished = threading.Event()
        journal = MemoryOperationJournal()
        calls = []

        def post(*args, **kwargs):
            calls.append(1)
            started.set()
            if not release.wait(5):
                raise TimeoutError("fixture wait expired")
            return SimpleNamespace(status_code=200, json=lambda: {"id": "response"})

        client = ResponsesClient(
            "https://example.test/responses",
            journal,
            token_provider=TokenProvider(
                Mock(get_token=Mock(return_value=SimpleNamespace(token="synthetic")))
            ),
            post=post,
        )
        original_update = journal.update

        def update(record):
            result = original_update(record)
            finished.set()
            return result

        journal.update = update
        args = {
            "operation_id": "start-cancelled",
            "binding": ConversationBinding("conversation"),
            "case_id": "case",
        }
        task = asyncio.create_task(ResponsesWorkflowHost._dispatch(client.start, **args))
        try:
            self.assertTrue(await asyncio.to_thread(started.wait, 5))
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        finally:
            release.set()
        self.assertTrue(await asyncio.to_thread(finished.wait, 5))
        self.assertEqual(client.start(**args), "response")
        self.assertEqual(journal.get("start-cancelled").remote_id, "response")
        self.assertEqual(len(calls), 1)

    async def test_delegated_start_prebinds_then_sends_fresh_user_request_once(self):
        events = []
        requests = []
        identity = AuthenticatedRequest(
            Principal(
                "tenant",
                "owner",
                frozenset({"workflow.read", "workflow.write"}),
                frozenset({"Workflow.User"}),
            ),
            "validated-user-token-fixture",
        )
        delegate = Mock(return_value="blueprint-user-token-fixture")
        workload = Mock()
        conversation_token = Mock()
        conversation_token.authorization_header.return_value = "Bearer conversation-workload"

        def post(_endpoint, *, json, headers, **_options):
            requests.append((json, headers["Authorization"]))
            if len(requests) == 1:
                return SimpleNamespace(
                    status_code=200, json=lambda: {"id": "conversation-server-selected"}
                )
            self.assertEqual(events[-1][0], "bind-start")
            return SimpleNamespace(
                status_code=200, json=lambda: {"id": "response-start", "status": "completed"}
            )

        client = ResponsesClient(
            "https://agent.example.test/responses",
            MemoryOperationJournal(),
            conversation_endpoint="https://project.example.test/conversations",
            conversation_token_provider=conversation_token,
            token_provider=workload,
            post=post,
        )
        host = ResponsesWorkflowHost(client, FakeAuthority(events), delegate_review=delegate)
        await host.start_delegated(self.case_id, identity)
        await host.start_delegated(self.case_id, identity)

        self.assertEqual(len(requests), 2)
        payload, authorization = requests[1]
        self.assertEqual(authorization, "Bearer blueprint-user-token-fixture")
        self.assertTrue(payload["store"])
        self.assertFalse(payload["background"])
        self.assertNotIn("conversation", payload)
        self.assertNotIn("previous_response_id", payload)
        self.assertEqual(payload["metadata"]["operation"], "fresh_start")
        self.assertEqual(
            json.loads(payload["input"]),
            {
                "case_id": str(self.case_id),
                "conversation_id": "conversation-server-selected",
            },
        )
        self.assertNotIn(identity.access_token, str(payload))
        delegate.assert_called_once_with(identity)
        workload.authorization_header.assert_not_called()

    async def test_delegated_start_without_request_authority_never_creates_state(self):
        responses = Mock()
        host = ResponsesWorkflowHost(responses, Mock(), delegate_review=Mock())
        with self.assertRaises(PermissionError):
            await host.start_delegated(
                self.case_id, AuthenticatedRequest(self.reviewer, "user-token-fixture")
            )
        responses.create_conversation.assert_not_called()

    async def test_resume_loads_and_prebinds_reviewer_intent_before_function_output(self):
        events = []
        authority = FakeAuthority(
            events,
            ConversationBinding("conversation-server-selected"),
        )
        host = ResponsesWorkflowHost(FakeResponses(events), authority)
        command = self.command()

        await host.resume(self.case_id, self.reviewer, command)

        self.assertEqual(
            [event[0] for event in events],
            ["load-binding", "bind-resume", "resume"],
        )
        resume_binding = events[1][3]
        self.assertEqual(resume_binding["conversation_id"], "conversation-server-selected")
        self.assertNotIn("caller_id", resume_binding)
        self.assertNotIn("session_id", resume_binding)
        self.assertIs(resume_binding["decision_command"], command)
        request = events[2][1]
        self.assertEqual(
            request["operation_id"],
            f"case:{self.case_id}:decision:2",
        )
        self.assertEqual(request["request_id"], "approval-request")
        self.assertEqual(
            request["decision"]["conversation_id"],
            "conversation-server-selected",
        )
        self.assertNotIn("session_id", request["decision"])
        self.assertNotIn("agent_session_id", request)

    async def test_fresh_review_uses_only_request_delegation_and_never_reposts(self):
        for status in ("completed", "failed", "queued"):
            with self.subTest(status=status):
                events = []
                posts = []
                authority = FakeAuthority(
                    events, ConversationBinding("conversation-server-selected")
                )
                identity = AuthenticatedRequest(self.reviewer, "validated-user-token-fixture")
                command = self.command(handle=f"{DELEGATED_APPROVAL_PREFIX}request")
                delegate = Mock(return_value="blueprint-obo-token-fixture")

                def post(_endpoint, *, json, headers, **_options):
                    self.assertEqual(events[-1][0], "bind-resume")
                    self.assertEqual(headers["Authorization"], "Bearer blueprint-obo-token-fixture")
                    posts.append(json)
                    return SimpleNamespace(
                        status_code=200, json=lambda: {"id": "response-review", "status": status}
                    )

                workload = Mock()
                client = ResponsesClient(
                    "https://agent.example.test/responses",
                    MemoryOperationJournal(),
                    token_provider=workload,
                    post=post,
                    get=Mock(side_effect=AssertionError("Fresh review retrieved native lineage.")),
                )
                host = ResponsesWorkflowHost(client, authority, delegate_review=delegate)
                with self.assertRaises(PermissionError):
                    await host.resume(self.case_id, self.reviewer, command)
                self.assertEqual(events, [])
                for _ in range(2):
                    if status == "completed":
                        await host.resume_review(self.case_id, identity, command)
                    else:
                        with self.assertRaises(HostedWorkflowError):
                            await host.resume_review(self.case_id, identity, command)
                delegate.assert_called_once_with(identity)
                workload.authorization_header.assert_not_called()
                self.assertEqual(len(posts), 1)
                request = posts[0]
                self.assertFalse(request["store"])
                self.assertFalse(request["background"])
                self.assertNotIn("conversation", request)
                self.assertNotIn("previous_response_id", request)
                self.assertEqual(request["metadata"]["operation"], "fresh_review")
                self.assertEqual(json.loads(request["input"])["handle"], command.handle)
                self.assertNotIn(identity.access_token, str(request))

    async def test_terminal_resume_uses_acknowledged_journal_without_redispatch(self):
        requests = []

        class Credential:
            @staticmethod
            def get_token(scope):
                return SimpleNamespace(token="token")

        class Response:
            status_code = 200

            @staticmethod
            def json():
                return {"id": "response-terminal"}

        def post(*args, **kwargs):
            requests.append((args, kwargs))
            return Response()

        authority = FakeAuthority(
            [],
            ConversationBinding("conversation-server-selected"),
        )
        responses = ResponsesClient(
            "https://project.services.ai.azure.com/responses?api-version=v1",
            MemoryOperationJournal(),
            token_provider=TokenProvider(Credential()),
            post=post,
        )
        self.enterContext(
            patch.object(responses, "_pending_wire_call_id", return_value="call-native-projection")
        )
        host = ResponsesWorkflowHost(responses, authority)
        command = self.command()

        await host.resume(self.case_id, self.reviewer, command)
        await host.resume(self.case_id, self.reviewer, command)

        self.assertEqual(len(requests), 1)

        with self.assertRaises(ValueError):
            await host.resume(
                self.case_id,
                self.reviewer,
                self.command(action="different-valid-action"),
            )
        self.assertEqual(len(requests), 1)

    async def test_resume_uses_native_host_wire_alias_not_business_approval_handle(self):
        requests = []
        operation_id = f"case:{self.case_id}:start"
        binding = ConversationBinding("conversation-server-selected")

        class Credential:
            @staticmethod
            def get_token(_scope):
                return SimpleNamespace(token="token")

        class Response:
            status_code = 200

            def __init__(self, body):
                self.body = body

            def json(self):
                return self.body

        def post(_endpoint, **values):
            requests.append(values["json"])
            return Response({"id": "response-start" if len(requests) == 1 else "response-resume"})

        def get(_endpoint, **_values):
            return Response(
                {
                    "id": "response-start",
                    "status": "completed",
                    "error": None,
                    "conversation": {"id": binding.conversation_id},
                    "metadata": {"operation_id": operation_id},
                    "output": [
                        {
                            "type": "function_call",
                            "name": "request_info",
                            "call_id": "call-native-projection",
                            "arguments": json.dumps(
                                {
                                    "request_id": "call-native-projection",
                                    "request": {
                                        "case_id": str(self.case_id),
                                        "conversation_id": binding.conversation_id,
                                    },
                                }
                            ),
                        }
                    ],
                }
            )

        responses = ResponsesClient(
            "https://example.test/responses?api-version=v1",
            MemoryOperationJournal(),
            token_provider=TokenProvider(Credential()),
            post=post,
            get=get,
        )
        responses.start(operation_id=operation_id, binding=binding, case_id=str(self.case_id))
        host = ResponsesWorkflowHost(responses, FakeAuthority([], binding))

        await host.resume(self.case_id, self.reviewer, self.command())

        reply = requests[1]["input"][0]
        self.assertEqual(reply["call_id"], "call-native-projection")
        self.assertEqual(json.loads(reply["output"])["handle"], "approval-request")
        responses._get = Mock(side_effect=RuntimeError("retrieval unavailable"))
        await host.resume(self.case_id, self.reviewer, self.command())
        self.assertEqual(len(requests), 2)
        with self.assertRaises(ValueError):
            await host.resume(self.case_id, self.reviewer, self.command(decision=Decision.REJECTED))
        self.assertEqual(len(requests), 2)
        responses._get.assert_not_called()

    async def test_invalid_decision_never_prebinds_or_dispatches(self):
        events = []
        authority = FakeAuthority(
            events,
            ConversationBinding("conversation"),
        )
        host = ResponsesWorkflowHost(FakeResponses(events), authority)

        with self.assertRaises(PermissionError):
            await host.resume(
                self.case_id,
                self.reviewer,
                self.command(scope="different.scope"),
            )

        self.assertEqual([event[0] for event in events], ["load-binding"])

    def test_factory_uses_explicit_foundry_endpoints_scope_and_api_identity(self):
        settings = SimpleNamespace(
            hosted_workflow_endpoint="https://project.services.ai.azure.com/responses?api-version=v1",
            hosted_conversation_endpoint=(
                "https://project.services.ai.azure.com/conversations?api-version=v1"
            ),
            hosted_workflow_scope=FOUNDRY_SCOPE,
            api_managed_identity_client_id="api-uami-client-id",
        )
        responses = object()
        with (
            patch("order_resolution_hosted.bridge.ManagedIdentityCredential") as credential_type,
            patch(
                "order_resolution_hosted.bridge.ResponsesClient", return_value=responses
            ) as client,
        ):
            host = build_workflow_host(
                settings,
                object(),
                FakeAuthority([]),
                MemoryOperationJournal(),
            )

        credential_type.assert_called_once_with(client_id="api-uami-client-id")
        self.assertIs(host._responses, responses)
        self.assertEqual(client.call_args.args[0], settings.hosted_workflow_endpoint)
        self.assertEqual(
            client.call_args.kwargs["conversation_endpoint"],
            settings.hosted_conversation_endpoint,
        )

    def test_factory_fails_closed_without_supported_scope_or_store(self):
        settings = SimpleNamespace(
            hosted_workflow_endpoint="https://project.test/responses?api-version=v1",
            hosted_conversation_endpoint="https://project.test/conversations?api-version=v1",
            hosted_workflow_scope="api://wrong/.default",
            api_managed_identity_client_id="client-id",
        )
        with self.assertRaises(ValueError):
            build_workflow_host(
                settings,
                object(),
                FakeAuthority([]),
                MemoryOperationJournal(),
            )
        settings.hosted_workflow_scope = FOUNDRY_SCOPE
        with self.assertRaises(TypeError):
            build_workflow_host(
                settings,
                None,
                FakeAuthority([]),
                MemoryOperationJournal(),
            )


if __name__ == "__main__":
    unittest.main()
