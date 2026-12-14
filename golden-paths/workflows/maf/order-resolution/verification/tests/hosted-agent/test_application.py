import asyncio
import hashlib
import json
import os
import shutil
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

from agent_framework import (
    FileCheckpointStorage,
    InMemoryCheckpointStorage,
    WorkflowCheckpointException,
)
from agent_framework_foundry_hosting import CheckpointStoreProvider
from agent_framework_foundry_hosting._workflow_responses import NativeResponsesWorkflow
from azure.ai.agentserver.core import AgentConfig, FoundryAgentRequestContext
from azure.ai.agentserver.responses import ResponseContext
from azure.ai.agentserver.responses._response_context import ResponseModeFlags
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.domain.errors import AccessDenied
from app.domain.models import Case, Principal
from app.domain.policy import CaseAccessPolicy
from app.order_resolution.approval_policy import (
    DELEGATED_APPROVAL_PREFIX,
    OrderResolutionAccessPolicy,
)
from app.order_resolution.checkpoint_codec import (
    decode_checkpoint,
    encode_checkpoint,
    waiting_approval,
)
from app.order_resolution.durability import DecisionRecord, Proposal
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.workflow import (
    OrderResolutionDecision,
    build_legacy_order_resolution_workflow,
    build_order_resolution_workflow,
)
from order_resolution_hosted.application import (
    CallerContext,
    GeneratedOrderResolutionApplication,
    _HostedWorkflowStore,
    build_generated_application,
)
from order_resolution_hosted.bridge import ResponsesWorkflowHost
from order_resolution_hosted.business import (
    AmbiguousBusinessOperation,
    HttpHostedBusinessStore,
    _BoundBusinessStore,
    _encoded,
)
from order_resolution_hosted.checkpoint_store import HostedApprovalCheckpointProvider
from order_resolution_hosted.client import (
    FRESH_REVIEW_OPERATION,
    ConversationBinding,
    MemoryOperationJournal,
    ResponsesClient,
)
from order_resolution_hosted.host import parse_turn


def synthetic_payload(*, approval=True):
    return {
        "order": {
            "id": "SYNTHETIC-ORDER",
            "amount": "185.00" if approval else "79.00",
            "currency": "USD",
            "issue": "late_delivery",
            "delay_days": 4,
        },
        "policy_evidence": [
            {
                "policy": "POLICY-LATE@1",
                "current": True,
                "applicable": True,
                "digest_valid": True,
            }
        ],
    }


class FakeStore:
    def __init__(self, case, proposal):
        self.case = case
        self.proposal = proposal
        self.decisions = []
        self.prepared = []
        self.applied = []
        self.finished = 0

    def get(self, case_id):
        if case_id != self.case.id:
            raise KeyError(case_id)
        return self.case

    def commit_resolution(self, case_id, candidate):
        if case_id != self.case.id or candidate != OrderResolutionRules().validate(
            self.case.payload
        ):
            raise ValueError("The resolution candidate does not match the stored input.")
        failure = candidate.get("resolution_failure")
        self.case = replace(
            self.case,
            payload=candidate,
            status="failed" if failure else self.case.status,
            execution_complete=bool(failure),
            failure_code=failure,
        )
        if not failure:
            proposal = candidate["proposal"]
            self.proposal = replace(
                self.proposal,
                input_digest=proposal["input_digest"],
                policy_evidence_digest=proposal["policy_evidence_digest"],
                policy_version=proposal["policy_id"],
                action=proposal["action"],
                destination_id=proposal["destination_id"],
                approval_required=proposal["approval_required"],
                reason_codes=tuple(proposal["reason_codes"]),
            )
        return self.case

    def prepare_hosted_approval(self, case_id, candidate_request_id, *, channel):
        if self.case.status == "pending":
            return self.proposal
        self.prepared.append((case_id, candidate_request_id, channel))
        self.case = replace(
            self.case,
            status="pending",
            request_id=candidate_request_id,
        )
        self.proposal = replace(
            self.proposal,
            decision_handle_digest=hashlib.sha256(candidate_request_id.encode()).hexdigest(),
            decision_expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
            decision_channel=channel,
        )
        return self.proposal

    def get_current_proposal(self, case_id):
        if case_id != self.proposal.case_id:
            raise KeyError(case_id)
        return self.proposal

    def claim_hosted_decision(self, decision):
        self.decisions.append(decision)
        self.case = replace(
            self.case,
            status=decision.decision.value,
            decision=decision.decision.value,
        )
        return decision

    def apply_automatic(self, _case_id, _action):
        self.applied.append("automatic")
        self.case = replace(self.case, status="completed")

    def apply_once(self, _case_id, approved, _action):
        self.applied.append(approved)
        if approved:
            self.case = replace(self.case, status="completed")

    def finish_hosted(self, _case_id):
        self.finished += 1
        self.case = replace(self.case, execution_complete=True)


class FakeBindings:
    def __init__(self, principal):
        self.principal = principal
        self.started = []
        self.resumed = []

    def resolve_start_principal(self, **binding):
        self.started.append(binding)
        return self.principal

    def authorize_resume(self, **binding):
        self.resumed.append(binding)
        return self.principal


class RejectingBindings:
    def resolve_start_principal(self, **_binding):
        raise PermissionError("No pre-established owner binding exists.")

    def authorize_resume(self, **_binding):
        raise PermissionError("No pre-established reviewer binding exists.")


class MismatchedDecisionStore(FakeStore):
    def for_binding(self, _caller, _conversation_id, _principal_kind):
        return self

    def record_hosted_decision(self, command):
        return DecisionRecord(
            case_id=command.case_id,
            proposal_version=command.proposal_version,
            action=command.action,
            destination_id=command.destination_id,
            decision=command.decision,
            actor_id="different-actor",
            tenant_id="tenant",
            scope=command.scope,
            channel=command.channel,
            decided_at=datetime.now(timezone.utc),
        )


class ApplicationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.case_id = uuid4()
        self.case = Case(
            id=self.case_id,
            tenant_id="tenant",
            owner_id="owner",
            reviewer_id="reviewer",
            payload=OrderResolutionRules().normalize_input(synthetic_payload()),
            status="created",
            decision=None,
            request_id=None,
            checkpoint_id=None,
            terminal_checkpoint_id=None,
            execution_complete=False,
            failure_code=None,
        )
        proposal = OrderResolutionRules().validate(self.case.payload)["proposal"]
        self.proposal = Proposal(
            case_id=str(self.case_id),
            proposal_version=1,
            tenant_id="tenant",
            owner_id="owner",
            reviewer_id="reviewer",
            input_digest=proposal["input_digest"],
            policy_evidence_digest=proposal["policy_evidence_digest"],
            policy_version=proposal["policy_id"],
            action=proposal["action"],
            destination_id=proposal["destination_id"],
            approval_required=proposal["approval_required"],
            reason_codes=tuple(proposal["reason_codes"]),
            decision_handle_digest=None,
            decision_expires_at=None,
            decision_channel=None,
        )
        self.principal = Principal(
            "tenant",
            "reviewer",
            frozenset({"workflow.read", "workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )
        self.store = FakeStore(self.case, self.proposal)
        self.bindings = FakeBindings(self.principal)
        self.application = GeneratedOrderResolutionApplication(
            store=self.store,
            action=object(),
            policy=CaseAccessPolicy(),
            identity_bindings=self.bindings,
            workflow_factory=lambda *_args: object(),
        )
        self.caller = CallerContext("opaque-user", "session-1", "call-1")

    def decision(self, **changes):
        value = {
            "case_id": self.case_id,
            "proposal_version": 1,
            "action": "partial_refund_10",
            "destination_id": "synthetic-refund",
            "handle": "request-1",
            "channel": "foundry-responses",
            "decision": "approved",
            "conversation_id": "conversation-1",
            "session_id": "session-1",
        }
        value.update(changes)
        return OrderResolutionDecision.model_validate(value)

    def test_checkpoint_codec_rejects_unknown_schema_and_request_type(self):
        with self.assertRaises(WorkflowCheckpointException):
            decode_checkpoint('{"version":2,"checkpoint":{}}')
        with self.assertRaises(WorkflowCheckpointException):
            decode_checkpoint(
                '{"version":1,"checkpoint":{"pending_request_info_events":{"approval":'
                '{"$order_resolution_type":"request","value":{"request_type":"builtins.dict",'
                '"response_type":"builtins.str","data":{},"request_id":"approval",'
                '"source_executor_id":"hitl"}}}}}'
            )

    async def test_native_start_pairs_approval_only_after_exact_checkpoint_receipt(self):
        config = AgentConfig(
            agent_name="synthetic",
            agent_version="1",
            agent_id="synthetic",
            is_hosted=False,
            project_endpoint="",
            project_id="",
            session_id="session-1",
            port=0,
            appinsights_connection_string="",
            otlp_endpoint="",
            sse_keepalive_interval=0,
        )
        platform = FoundryAgentRequestContext(
            user_id=self.caller.user_id,
            session_id=self.caller.session_id,
            call_id=self.caller.call_id,
        )
        for outcome, intent in (
            ("acknowledged", "order_summary"),
            ("acknowledged", "payment_summary"),
            ("rejected", "order_summary"),
            ("ack_lost", "order_summary"),
        ):
            with self.subTest(outcome=outcome, intent=intent):
                store = FakeStore(
                    replace(self.case, payload={**self.case.payload, "summary_intent": intent}),
                    self.proposal,
                )
                prepared = []
                callback_bindings = []

                def prepare(case_id, request_id, checkpoint_id, payload):
                    self.assertEqual(store.case.status, "created")
                    checkpoint = decode_checkpoint(payload)
                    self.assertEqual(checkpoint.checkpoint_id, checkpoint_id)
                    self.assertEqual(
                        waiting_approval(checkpoint), (case_id, "conversation-1", request_id)
                    )
                    self.assertTrue(request_id.startswith(DELEGATED_APPROVAL_PREFIX))
                    prepared.append(checkpoint)
                    if outcome == "rejected":
                        raise PermissionError("Synthetic API denial.")
                    store.case = replace(store.case, status="pending", request_id=request_id)
                    if outcome == "ack_lost":
                        raise AmbiguousBusinessOperation("Synthetic lost acknowledgement.")

                def for_binding(caller, conversation_id, binding_kind):
                    callback_bindings.append((caller, conversation_id, binding_kind))
                    return store

                store.prepare_checkpoint_approval = prepare
                store.for_binding = for_binding
                stage = SimpleNamespace(
                    run=AsyncMock(return_value=SimpleNamespace(status="success"))
                )
                application = GeneratedOrderResolutionApplication(
                    store=store,
                    action=object(),
                    policy=CaseAccessPolicy(),
                    identity_bindings=self.bindings,
                    workflow_factory=lambda store, action, storage, **_options: (
                        build_order_resolution_workflow(store, action, storage, tool_stage=stage)
                    ),
                    native_resume_review_enabled=True,
                )
                storage = InMemoryCheckpointStorage()

                async def parse(request):
                    return await parse_turn(application, request)

                native = NativeResponsesWorkflow(
                    lambda request: application.build_workflow(
                        self.caller,
                        "conversation-1"
                        if intent == "payment_summary"
                        else request.conversation_id,
                    ),
                    parse,
                    config=config,
                    checkpoint_store_provider=HostedApprovalCheckpointProvider(
                        application.publish_checkpoint_approval,
                        allowed_checkpoint_types=list(application.checkpoint_types),
                    ),
                    prepare_options=None,
                    resilient_background=True,
                    allowed_oauth_consent_origins=None,
                )
                response_id = f"resp_{uuid4().hex}"
                payload = {
                    "input": json.dumps({"case_id": str(self.case_id)}),
                    "store": True,
                    "background": True,
                    "conversation": {"id": "conversation-1"},
                }
                if intent == "payment_summary":
                    payload = {
                        "input": json.dumps(
                            {"case_id": str(self.case_id), "conversation_id": "conversation-1"}
                        ),
                        "metadata": {"operation": "fresh_start"},
                        "store": True,
                        "background": False,
                    }
                context = ResponseContext(
                    response_id=response_id,
                    mode_flags=ResponseModeFlags(
                        stream=False,
                        store=payload["store"],
                        background=payload["background"],
                    ),
                    request=payload,
                    conversation_id=None if intent == "payment_summary" else "conversation-1",
                )
                with (
                    tempfile.TemporaryDirectory(dir=Path.cwd()) as directory,
                    patch.dict(os.environ, {"AGENTSERVER_STATE_ROOT": directory}),
                    patch.object(
                        CheckpointStoreProvider, "get_store_for_scope", return_value=storage
                    ),
                    patch(
                        "agent_framework_foundry_hosting._workflow_responses.get_request_context",
                        return_value=platform,
                    ),
                ):
                    events = [
                        event
                        async for event in native.response_events(payload, context, asyncio.Event())
                    ]
                self.assertEqual(len(prepared), 1, repr(events))
                self.assertEqual(callback_bindings[-1], (self.caller, "conversation-1", "owner"))
                self.assertEqual(store.prepared, [])
                self.assertEqual(store.applied, [])
                self.assertEqual(
                    store.case.status, "created" if outcome == "rejected" else "pending"
                )
                wire_approvals = [
                    event
                    for event in events
                    if isinstance(event, dict)
                    and event.get("type") == "response.output_item.added"
                    and event["item"].get("type") == "function_call"
                ]
                terminal = [
                    event["response"]
                    for event in events
                    if isinstance(event, dict)
                    and event.get("type") in {"response.completed", "response.failed"}
                ]
                self.assertEqual(len(terminal), 1)
                if outcome == "acknowledged":
                    self.assertEqual(terminal[0]["status"], "completed", terminal[0].get("error"))
                    self.assertEqual(len(wire_approvals), 1)
                    self.assertEqual(
                        waiting_approval(await storage.load(prepared[0].checkpoint_id)),
                        (self.case_id, "conversation-1", store.case.request_id),
                    )
                else:
                    self.assertEqual(terminal[0]["status"], "failed")
                    self.assertEqual(wire_approvals, [])
                    with self.assertRaises(WorkflowCheckpointException):
                        await storage.load(prepared[0].checkpoint_id)

    async def test_stateless_native_review_restores_the_graph_only_after_toolbox(self):
        config = AgentConfig(
            agent_name="synthetic",
            agent_version="1",
            agent_id="synthetic",
            is_hosted=False,
            project_endpoint="",
            project_id="",
            session_id="session-fresh",
            port=0,
            appinsights_connection_string="",
            otlp_endpoint="",
            sse_keepalive_interval=0,
        )
        fresh = CallerContext("reviewer-platform-user", "fresh-session", "fresh-call")
        platform = FoundryAgentRequestContext(
            user_id=fresh.user_id, session_id=fresh.session_id, call_id=fresh.call_id
        )
        conversation = "conversation-1"
        for outcome in ("approved", "rejected", "denied", "effect-ack-lost"):
            with self.subTest(outcome=outcome):
                original = FakeStore(self.case, self.proposal)
                graph = build_order_resolution_workflow(
                    _HostedWorkflowStore(
                        original, self.caller, conversation, native_resume_review_enabled=True
                    ),
                    object(),
                )
                storage = InMemoryCheckpointStorage()
                handle = f"{DELEGATED_APPROVAL_PREFIX}{uuid4().hex}"
                start = {
                    "case_id": str(self.case_id),
                    "conversation_id": conversation,
                    "request_id": handle,
                }
                await graph.run(start, checkpoint_storage=storage)
                checkpoint = await storage.load(graph.get_last_checkpoint_id())
                original.prepare_hosted_approval(self.case_id, handle, channel="foundry-responses")
                decision = "rejected" if outcome == "rejected" else "approved"
                command = self.decision(handle=handle, decision=decision, session_id=None)
                sequence = []

                async def verify(caller, request):
                    self.assertEqual(caller, fresh)
                    self.assertEqual(request, command)
                    sequence.append("toolbox")
                    if outcome == "denied":
                        raise PermissionError("Synthetic Toolbox denial.")

                def post(method, endpoint, *, json, headers, **_options):
                    step = endpoint.rsplit("/", 1)[-1]
                    if step == "observations":
                        return SimpleNamespace(
                            status_code=200,
                            json=lambda: {
                                "schema_version": "workflow-step-receipt/1",
                                "batch_id": json["batch_id"],
                                "accepted": len(json["events"]),
                            },
                        )
                    self.assertEqual(method, "POST")
                    self.assertEqual(headers["Authorization"], "Bearer internal-service-fixture")
                    self.assertEqual(json["platform_user_id"], fresh.user_id)
                    self.assertEqual(json["platform_session_id"], fresh.session_id)
                    self.assertEqual(json["platform_call_id"], fresh.call_id)
                    self.assertEqual(json["conversation_id"], conversation)
                    self.assertEqual(json["handle"], handle)
                    self.assertEqual(json["decision"], decision)
                    sequence.append(step)
                    if step == "claim":
                        original.case = replace(original.case, status=decision, decision=decision)
                        result = {
                            "checkpoint_id": checkpoint.checkpoint_id,
                            "checkpoint": encode_checkpoint(checkpoint),
                        }
                    else:
                        if step == "effect":
                            original.apply_once(self.case_id, decision == "approved", object())
                            if outcome == "effect-ack-lost":
                                raise TimeoutError("Synthetic acknowledgment loss.")
                        elif step == "finish":
                            original.finish_hosted(self.case_id)
                        case = {key: getattr(original.case, key) for key in api._CASE_KEYS}
                        result = (
                            {"case": case, "proposal": vars(original.proposal)}
                            if step == "read"
                            else case
                        )
                    return SimpleNamespace(status_code=200, json=lambda: _encoded(result))

                api = HttpHostedBusinessStore(
                    "https://api.example.test",
                    SimpleNamespace(authorization_header=lambda: "Bearer internal-service-fixture"),
                    request=post,
                )
                app = GeneratedOrderResolutionApplication(
                    store=api,
                    action=object(),
                    policy=CaseAccessPolicy(),
                    identity_bindings=RejectingBindings(),
                    workflow_factory=build_order_resolution_workflow,
                    native_resume_review_enabled=True,
                )
                native = NativeResponsesWorkflow(
                    lambda _request: app.build_review_workflow(fresh),
                    lambda request: parse_turn(app, request),
                    config=config,
                    checkpoint_store_provider=SimpleNamespace(
                        get_store=lambda **_: InMemoryCheckpointStorage()
                    ),
                    prepare_options=None,
                    resilient_background=True,
                    allowed_oauth_consent_origins=None,
                )
                payload = {
                    "input": command.model_dump_json(exclude_none=True),
                    "metadata": {"operation": FRESH_REVIEW_OPERATION},
                    "store": False,
                    "background": False,
                }
                context = ResponseContext(
                    response_id=f"resp_{uuid4().hex}",
                    mode_flags=ResponseModeFlags(stream=False, store=False, background=False),
                    request=payload,
                )
                with (
                    patch.dict(os.environ, {"ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED": "false"}),
                    patch(
                        "order_resolution_hosted.tools.verify_delegated_review", side_effect=verify
                    ),
                    patch(
                        "agent_framework_foundry_hosting._workflow_responses.get_request_context",
                        return_value=platform,
                    ),
                ):
                    events = [
                        event
                        async for event in native.response_events(payload, context, asyncio.Event())
                    ]
                terminal = next(
                    event["response"]
                    for event in reversed(events)
                    if isinstance(event, dict)
                    and event.get("type") in ("response.completed", "response.failed")
                )
                if outcome == "denied":
                    self.assertEqual(sequence, ["toolbox"])
                    self.assertEqual(original.applied, [])
                    self.assertEqual(terminal["status"], "failed")
                elif outcome == "effect-ack-lost":
                    self.assertEqual(sequence, ["toolbox", "claim", "read", "read", "effect"])
                    self.assertEqual(original.applied, [True])
                    self.assertFalse(original.case.execution_complete)
                    self.assertEqual(terminal["status"], "failed")
                else:
                    self.assertEqual(terminal["status"], "completed", terminal.get("error"))
                    self.assertEqual(
                        sequence, ["toolbox", "claim", "read", "read", "effect", "finish"]
                    )
                    self.assertEqual(original.applied, [decision == "approved"])
                    self.assertTrue(original.case.execution_complete)

    def test_enabled_writer_preserves_existing_legacy_approval(self):
        case = replace(self.case, payload={**self.case.payload, "summary_intent": "order_summary"})
        self.store.case = case
        legacy = self.application.authorize_start(self.caller, "conversation-1", self.case_id)
        self.store.case = replace(case, status="pending", request_id=legacy["request_id"])
        candidate = GeneratedOrderResolutionApplication(
            store=self.store,
            action=object(),
            policy=CaseAccessPolicy(),
            identity_bindings=self.bindings,
            workflow_factory=build_order_resolution_workflow,
            native_resume_review_enabled=True,
        )
        retry = candidate.authorize_start(self.caller, "conversation-1", self.case_id)
        self.assertEqual(retry["request_id"], legacy["request_id"])

    async def test_native_responses_bridge_resumes_exact_checkpoint_for_both_decisions(self):
        class JsonCheckpointStorage(InMemoryCheckpointStorage):
            async def save(self, checkpoint):
                return await super().save(decode_checkpoint(encode_checkpoint(checkpoint)))

        config = AgentConfig(
            agent_name="synthetic",
            agent_version="1",
            agent_id="synthetic",
            is_hosted=False,
            project_endpoint="",
            project_id="",
            session_id="session-1",
            port=0,
            appinsights_connection_string="",
            otlp_endpoint="",
            sse_keepalive_interval=0,
        )
        for decision, incorrect_native_id in (
            ("approved", True),
            ("rejected", True),
            ("approved", False),
            ("rejected", False),
        ):
            with self.subTest(decision=decision, incorrect_native_id=incorrect_native_id):
                caller = replace(self.caller, session_id=f"session-{uuid4()}")
                platform = FoundryAgentRequestContext(
                    user_id=caller.user_id, session_id=caller.session_id, call_id="native-call"
                )
                store = FakeStore(self.case, self.proposal)
                application = GeneratedOrderResolutionApplication(
                    store=store,
                    action=object(),
                    policy=CaseAccessPolicy(),
                    identity_bindings=self.bindings,
                    workflow_factory=build_order_resolution_workflow,
                )
                storage = JsonCheckpointStorage()
                provider = SimpleNamespace(get_store=lambda **_kwargs: storage)

                async def parse(request):
                    return await parse_turn(application, request)

                native = NativeResponsesWorkflow(
                    lambda request: application.build_workflow(caller, request.conversation_id),
                    parse,
                    config=config,
                    checkpoint_store_provider=provider,
                    prepare_options=None,
                    resilient_background=True,
                    allowed_oauth_consent_origins=None,
                )
                completed = {}
                submitted = []

                async def dispatch(payload):
                    response_id = f"resp_{len(submitted)}"
                    context = ResponseContext(
                        response_id=response_id,
                        mode_flags=ResponseModeFlags(stream=False, store=True, background=True),
                        request=payload,
                        conversation_id="conversation-1",
                    )
                    events = [
                        event
                        async for event in native.response_events(payload, context, asyncio.Event())
                    ]
                    terminal = next(
                        event["response"]
                        for event in reversed(events)
                        if isinstance(event, dict)
                        and event.get("type") in ("response.completed", "response.failed")
                    )
                    completed[response_id] = terminal
                    return terminal

                loop = asyncio.get_running_loop()

                def post(_endpoint, **values):
                    submitted.append(values["json"])
                    body = asyncio.run_coroutine_threadsafe(dispatch(values["json"]), loop).result(
                        timeout=15
                    )
                    return SimpleNamespace(
                        status_code=200, json=lambda: {"id": body["id"], "status": "queued"}
                    )

                def get(endpoint, **_values):
                    response_id = endpoint.rsplit("/", 1)[-1].split("?")[0]
                    return SimpleNamespace(status_code=200, json=lambda: completed[response_id])

                journal = MemoryOperationJournal()
                responses = ResponsesClient(
                    "https://example.test/responses?api-version=v1",
                    journal,
                    token_provider=SimpleNamespace(authorization_header=lambda: "Bearer synthetic"),
                    post=post,
                    get=get,
                )
                authority = Mock()
                binding = ConversationBinding("conversation-1")
                authority.load_binding.return_value = binding
                bridge = ResponsesWorkflowHost(responses, authority)
                with (
                    tempfile.TemporaryDirectory(dir=Path.cwd()) as directory,
                    patch.dict(os.environ, {"AGENTSERVER_STATE_ROOT": directory}),
                    patch(
                        "agent_framework_foundry_hosting._workflow_responses.get_request_context",
                        return_value=platform,
                    ),
                ):
                    await asyncio.to_thread(
                        responses.start,
                        operation_id=f"case:{self.case_id}:start",
                        binding=binding,
                        case_id=str(self.case_id),
                    )
                    self.assertEqual(store.case.status, "pending")
                    self.assertEqual(store.decisions, [])
                    command = self.decision(
                        handle=store.case.request_id, decision=decision, session_id=None
                    )
                    from app.order_resolution.durability import Decision, DecisionCommand

                    if incorrect_native_id:
                        self.enterContext(
                            patch.object(
                                responses, "_pending_wire_call_id", return_value=command.handle
                            )
                        )
                    decision_command = DecisionCommand(
                        case_id=str(self.case_id),
                        proposal_version=1,
                        action=command.action,
                        destination_id=command.destination_id,
                        handle=command.handle,
                        decision=Decision(decision),
                        scope="workflow.approve",
                        channel="foundry-responses",
                    )
                    await bridge.resume(self.case_id, self.principal, decision_command)
                    await bridge.resume(self.case_id, self.principal, decision_command)
                    self.assertEqual(len(submitted), 2)
                    terminal = completed["resp_2"]
                    if incorrect_native_id:
                        self.assertEqual(terminal["status"], "failed")
                        self.assertIn("wire ID", terminal["error"]["message"])
                        self.assertEqual(store.decisions, [])
                        self.assertEqual(store.applied, [])
                        self.assertEqual(store.case.status, "pending")
                        self.assertFalse(store.case.execution_complete)
                        self.assertEqual(
                            journal.get(f"case:{self.case_id}:decision:1").status.value,
                            "acknowledged",
                        )
                        continue
                    self.assertNotEqual(submitted[1]["input"][0]["call_id"], store.case.request_id)
                    self.assertEqual(len(store.decisions), 1)
                    self.assertEqual(store.decisions[0].actor_id, self.principal.subject)
                    self.assertEqual(store.case.decision, decision)
                    self.assertTrue(store.case.execution_complete)
                    self.assertEqual(store.applied, [decision == "approved"])
                    self.assertEqual(store.finished, 1)
                    self.assertEqual(terminal["status"], "completed", terminal.get("error"))
                    outputs = [
                        item["output"]
                        for item in terminal["output"]
                        if item["type"] == "structured_outputs"
                    ]
                    self.assertEqual(
                        outputs, [{"case_id": str(self.case_id), "decision": decision}]
                    )
                    from app.workflows.workflow import WORKFLOW_NAME

                    checkpoints = await storage.list_checkpoints(workflow_name=WORKFLOW_NAME)
                    self.assertTrue(
                        any(checkpoint.pending_request_info_events for checkpoint in checkpoints)
                    )
                    latest = await storage.get_latest(workflow_name=WORKFLOW_NAME)
                    self.assertIsNotNone(latest)
                    self.assertFalse(latest.pending_request_info_events)

    def test_authorizes_start_and_binds_opaque_caller_context(self):
        value = self.application.authorize_start(
            self.caller,
            "conversation-1",
            self.case_id,
        )
        self.assertEqual(value["case_id"], str(self.case_id))
        self.assertIsNone(self.store.case.request_id)
        self.assertEqual(self.store.prepared, [])
        self.assertIsNone(self.store.case.checkpoint_id)
        self.assertEqual(self.bindings.started[0]["caller"], self.caller)
        self.assertNotEqual(self.caller.user_id, self.principal.subject)

    def test_resume_accepts_platform_managed_session_for_bound_conversation(self):
        started = self.application.authorize_start(
            self.caller,
            "conversation-1",
            self.case_id,
        )
        self.store.prepare_hosted_approval(
            self.case_id, started["request_id"], channel="foundry-responses"
        )
        response = self.application.authorize_resume(
            self.caller,
            "conversation-1",
            started["request_id"],
            self.decision(handle=started["request_id"], session_id=None),
        )
        self.assertTrue(response.approved)

    def test_missing_preestablished_api_binding_rejects_start_and_resume(self):
        application = GeneratedOrderResolutionApplication(
            store=self.store,
            action=object(),
            policy=CaseAccessPolicy(),
            identity_bindings=RejectingBindings(),
            workflow_factory=lambda *_args: object(),
        )
        with self.assertRaisesRegex(PermissionError, "pre-established owner"):
            application.authorize_start(
                CallerContext("wrong-user", "wrong-session", "start-call"),
                "wrong-conversation",
                self.case_id,
            )
        with self.assertRaisesRegex(PermissionError, "pre-established reviewer"):
            application.authorize_resume(
                CallerContext("wrong-user", "wrong-session", "resume-call"),
                "wrong-conversation",
                "request-1",
                self.decision(
                    conversation_id="wrong-conversation",
                    session_id="wrong-session",
                ),
            )
        self.assertEqual(self.store.prepared, [])
        self.assertEqual(self.store.decisions, [])

    def test_structured_resume_records_authoritative_decision(self):
        started = self.application.authorize_start(
            self.caller,
            "conversation-1",
            self.case_id,
        )
        self.store.prepare_hosted_approval(
            self.case_id, started["request_id"], channel="foundry-responses"
        )
        response = self.application.authorize_resume(
            self.caller,
            "conversation-1",
            started["request_id"],
            self.decision(handle=started["request_id"]),
        )
        self.assertTrue(response.approved)
        self.assertEqual(self.store.decisions[0].actor_id, "reviewer")
        self.assertEqual(self.store.decisions[0].channel, "foundry-responses")
        self.assertEqual(self.bindings.resumed[0]["conversation_id"], "conversation-1")

    def test_resume_rejects_mismatched_api_decision_acknowledgment(self):
        store = MismatchedDecisionStore(self.case, self.proposal)
        application = GeneratedOrderResolutionApplication(
            store=store,
            action=object(),
            policy=CaseAccessPolicy(),
            identity_bindings=self.bindings,
            workflow_factory=lambda *_args: object(),
        )
        started = application.authorize_start(
            self.caller,
            "conversation-1",
            self.case_id,
        )
        with self.assertRaisesRegex(RuntimeError, "not authoritative"):
            application.authorize_resume(
                self.caller,
                "conversation-1",
                started["request_id"],
                self.decision(handle=started["request_id"]),
            )

    def test_self_review_uses_only_the_opted_in_bound_api_authority(self):
        case = replace(self.case, reviewer_id="owner", status="pending", request_id="request")
        principal = replace(
            self.principal,
            subject="owner",
            roles=frozenset({"Workflow.Approver", "Acceptance.Operator"}),
        )
        bound = _BoundBusinessStore(Mock(), self.caller, "conversation-1", "reviewer")
        remote = Mock(for_binding=Mock(return_value=bound))
        local = FakeStore(case, self.proposal)
        with (
            patch.object(bound, "get", return_value=case),
            patch.object(
                bound,
                "get_current_proposal",
                return_value=replace(self.proposal, reviewer_id="owner"),
            ),
            patch.object(
                bound,
                "record_hosted_decision",
                side_effect=PermissionError("The protected grant was denied."),
            ) as callback,
        ):
            for enabled, store, error in (
                (False, remote, AccessDenied),
                (True, local, AccessDenied),
                (True, remote, PermissionError),
            ):
                application = GeneratedOrderResolutionApplication(
                    store=store,
                    action=object(),
                    policy=CaseAccessPolicy(),
                    identity_bindings=FakeBindings(principal),
                    workflow_factory=Mock(),
                    protected_self_decision_enabled=enabled,
                )
                with (
                    self.subTest(enabled=enabled, remote=store is remote),
                    self.assertRaises(error),
                ):
                    application.authorize_resume(
                        self.caller, "conversation-1", "request", self.decision(handle="request")
                    )
        callback.assert_called_once()
        self.assertEqual(callback.call_args.args[0].handle, "request")
        self.assertEqual(local.decisions, [])

    def test_shared_mode_bound_owner_and_other_admitted_user_can_decide(self):
        for subject in ("owner", "other-user"):
            for decision in ("approved", "rejected"):
                with self.subTest(subject=subject, decision=decision):
                    case = replace(self.case, approval_mode="app_users", reviewer_id=None)
                    proposal = replace(self.proposal, approval_mode="app_users", reviewer_id=None)
                    store = FakeStore(case, proposal)
                    principal = Principal(
                        "tenant",
                        subject,
                        frozenset({"workflow.read", "workflow.write", "workflow.approve"}),
                        frozenset({"Workflow.User"}),
                    )
                    application = GeneratedOrderResolutionApplication(
                        store=store,
                        action=object(),
                        policy=OrderResolutionAccessPolicy(),
                        identity_bindings=FakeBindings(principal),
                        workflow_factory=Mock(),
                    )
                    store.prepare_hosted_approval(
                        self.case_id, "request-1", channel="foundry-responses"
                    )
                    application.authorize_resume(
                        self.caller,
                        "conversation-1",
                        "request-1",
                        self.decision(decision=decision),
                    )
                    self.assertEqual(store.decisions[0].actor_id, subject)
                    self.assertEqual(store.decisions[0].decision.value, decision)

    def test_shared_mode_denies_unadmitted_or_malformed_bound_humans(self):
        required = frozenset({"workflow.read", "workflow.write", "workflow.approve"})
        for principal in (
            Principal("other-tenant", "owner", required, frozenset({"Workflow.User"})),
            Principal("tenant", "owner", required, frozenset({"Workflow.Approver"})),
            *(
                Principal("tenant", "owner", required - {scope}, frozenset({"Workflow.User"}))
                for scope in sorted(required)
            ),
            Principal("tenant", "", required, frozenset({"Workflow.User"})),
            Principal("", "owner", required, frozenset({"Workflow.User"})),
        ):
            with self.subTest(principal=principal):
                store = FakeStore(
                    replace(self.case, approval_mode="app_users", reviewer_id=None),
                    replace(self.proposal, approval_mode="app_users", reviewer_id=None),
                )
                store.prepare_hosted_approval(
                    self.case_id, "request-1", channel="foundry-responses"
                )
                application = GeneratedOrderResolutionApplication(
                    store=store,
                    action=object(),
                    policy=OrderResolutionAccessPolicy(),
                    identity_bindings=FakeBindings(principal),
                    workflow_factory=Mock(),
                )
                with self.assertRaises((PermissionError, AccessDenied)):
                    application.authorize_resume(
                        self.caller, "conversation-1", "request-1", self.decision()
                    )
                self.assertEqual(store.decisions, [])

    def test_conflicting_case_proposal_policy_fails_before_claim(self):
        for changes in (
            {"approval_mode": "app_users", "reviewer_id": None},
            {"approval_policy_version": 2},
            {"reviewer_id": "different-reviewer"},
            {"owner_id": "different-owner"},
            {"tenant_id": "other-tenant"},
            {"case_id": str(uuid4())},
        ):
            with self.subTest(changes=changes):
                store = FakeStore(self.case, self.proposal)
                store.prepare_hosted_approval(
                    self.case_id, "request-1", channel="foundry-responses"
                )
                store.proposal = SimpleNamespace(**(vars(store.proposal) | changes))
                application = GeneratedOrderResolutionApplication(
                    store=store,
                    action=object(),
                    policy=OrderResolutionAccessPolicy(),
                    identity_bindings=self.bindings,
                    workflow_factory=Mock(),
                )
                with (
                    patch.object(store, "get_current_proposal", return_value=store.proposal),
                    self.assertRaises(PermissionError),
                ):
                    application.authorize_resume(
                        self.caller, "conversation-1", "request-1", self.decision()
                    )
                self.assertEqual(store.decisions, [])

    def test_shared_mode_never_uses_protected_self_decision_bypass(self):
        case = replace(self.case, approval_mode="app_users", reviewer_id="owner")
        principal = replace(
            self.principal, subject="owner", roles=frozenset({"Acceptance.Operator"})
        )
        bound = _BoundBusinessStore(Mock(), self.caller, "conversation-1", "reviewer")
        remote = Mock(for_binding=Mock(return_value=bound))
        application = GeneratedOrderResolutionApplication(
            store=remote,
            action=object(),
            policy=OrderResolutionAccessPolicy(),
            identity_bindings=FakeBindings(principal),
            workflow_factory=Mock(),
            protected_self_decision_enabled=True,
        )
        with (
            patch.object(bound, "get", return_value=case),
            patch.object(bound, "record_hosted_decision") as callback,
            self.assertRaises(PermissionError),
        ):
            application.authorize_resume(
                self.caller, "conversation-1", "request-1", self.decision()
            )
        callback.assert_not_called()

    def test_repeated_start_reuses_business_pending_request(self):
        first = self.application.authorize_start(
            self.caller,
            "conversation-1",
            self.case_id,
        )
        self.store.prepare_hosted_approval(
            self.case_id, first["request_id"], channel="foundry-responses"
        )
        restarted = GeneratedOrderResolutionApplication(
            store=self.store,
            action=object(),
            policy=CaseAccessPolicy(),
            identity_bindings=self.bindings,
            workflow_factory=lambda *_args: object(),
        )
        second = restarted.authorize_start(
            self.caller,
            "conversation-1",
            self.case_id,
        )
        self.assertEqual(second, first)
        self.assertEqual(len(self.store.prepared), 1)

    def test_generated_factory_uses_http_business_port(self):
        with (
            patch.dict("os.environ", {}, clear=True),
            patch(
                "order_resolution_hosted.business.HttpHostedBusinessStore.from_environment",
                return_value=self.store,
            ) as from_environment,
        ):
            application = build_generated_application()
        from_environment.assert_called_once_with()
        self.assertIs(application._store, self.store)
        self.assertIs(application._identity_bindings, self.store)
        self.assertFalse(application._protected_self_decision_enabled)
        self.assertIn(
            f"{OrderResolutionDecision.__module__}:{OrderResolutionDecision.__qualname__}",
            application.checkpoint_types,
        )

    def test_generated_factory_requires_isolated_poc_scope_for_self_decision(self):
        flag = "ORDER_RESOLUTION_POC_SELF_DECISION"
        scope = "ORDER_RESOLUTION_POC_SCOPE"
        with patch(
            "order_resolution_hosted.business.HttpHostedBusinessStore.from_environment",
            return_value=self.store,
        ):
            for environment in (
                {scope: "isolated-development"},
                {flag: "false", scope: "isolated-development"},
            ):
                with (
                    self.subTest(environment=environment),
                    patch.dict("os.environ", environment, clear=True),
                ):
                    self.assertFalse(build_generated_application()._protected_self_decision_enabled)
            for environment in (
                {flag: "true"},
                {flag: "true", scope: "production"},
            ):
                with (
                    self.subTest(environment=environment),
                    patch.dict("os.environ", environment, clear=True),
                    self.assertRaises(ValueError),
                ):
                    build_generated_application()
            with patch.dict(
                "os.environ", {flag: "true", scope: "isolated-development"}, clear=True
            ):
                self.assertTrue(build_generated_application()._protected_self_decision_enabled)

    def test_generated_factory_opens_no_postgresql_connection(self):
        environment = {
            "ORDER_RESOLUTION_API_ENDPOINT": ("https://api.example.test/api/internal/hosted/v1"),
            "ORDER_RESOLUTION_API_SCOPE": "api://order-resolution-api/.default",
            "ORDER_RESOLUTION_API_TIMEOUT_SECONDS": "30",
        }
        with (
            patch.dict("os.environ", environment, clear=True),
            patch("psycopg.connect") as connect,
        ):
            application = build_generated_application()
        connect.assert_not_called()
        self.assertEqual(type(application._store).__name__, "HttpHostedBusinessStore")

    async def test_hosted_cutover_rejects_approval_checkpoint_without_losing_pending_work(self):
        directory = Path.cwd() / ".venv-tmp" / f"hosted-cutover-{uuid4().hex}"
        directory.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, directory)
        storage = FileCheckpointStorage(
            directory,
            allowed_checkpoint_types=["app.order_resolution.workflow:OrderResolutionDecision"],
        )
        conversation = "conversation-1"
        request_id = "synthetic-legacy-approval"
        self.store.case = replace(
            self.store.case, payload=OrderResolutionRules().validate(self.store.case.payload)
        )
        self.store.prepare_hosted_approval(self.case_id, request_id, channel="foundry-responses")
        bound_store = _HostedWorkflowStore(self.store, self.caller, conversation)
        legacy = build_legacy_order_resolution_workflow(bound_store, object(), storage)
        started = [
            event
            async for event in legacy.run(
                {
                    "case_id": str(self.case_id),
                    "conversation_id": conversation,
                    "request_id": request_id,
                },
                stream=True,
            )
        ]
        self.assertEqual(
            [event.request_id for event in started if event.type == "request_info"],
            [request_id],
        )
        checkpoint_id = legacy.get_last_checkpoint_id()
        self.assertIsNotNone(checkpoint_id)
        checkpoint = await storage.load(checkpoint_id)
        self.assertEqual(set(checkpoint.pending_request_info_events), {request_id})
        self.assertEqual(
            checkpoint.pending_request_info_events[request_id].source_executor_id, "approval"
        )

        self.store.authorize_resume = self.bindings.authorize_resume
        with (
            patch.dict("os.environ", {}, clear=True),
            patch(
                "order_resolution_hosted.business.HttpHostedBusinessStore.from_environment",
                return_value=self.store,
            ),
        ):
            hosted = build_generated_application()
        self.assertIs(hosted._workflow_factory, build_order_resolution_workflow)
        response = hosted.authorize_resume(
            self.caller, conversation, request_id, self.decision(handle=request_id)
        )
        with self.assertRaisesRegex(WorkflowCheckpointException, "graph has changed"):
            _ = [
                event
                async for event in hosted.build_workflow(self.caller, conversation).run(
                    checkpoint_id=checkpoint_id,
                    checkpoint_storage=storage,
                    responses={request_id: response},
                    stream=True,
                )
            ]
        self.assertEqual(self.store.case.status, "approved")
        self.assertEqual(len(self.store.decisions), 1)
        self.assertEqual(self.store.applied, [])
        self.assertEqual(self.store.finished, 0)
        self.assertFalse(self.store.case.execution_complete)
        checkpoint = await storage.load(checkpoint_id)
        self.assertEqual(set(checkpoint.pending_request_info_events), {request_id})
        self.assertEqual(
            checkpoint.pending_request_info_events[request_id].source_executor_id, "approval"
        )

        restored = build_legacy_order_resolution_workflow(bound_store, object(), storage)
        completed = [
            event
            async for event in restored.run(
                checkpoint_id=checkpoint_id,
                responses={request_id: response},
                stream=True,
            )
        ]
        self.assertEqual(
            [event.data for event in completed if event.type == "output"],
            [{"case_id": str(self.case_id), "decision": "approved"}],
        )
        self.assertEqual(self.store.applied, [True])
        self.assertEqual(self.store.finished, 1)

    async def test_native_hosted_workflow_finishes_business_state_without_checkpoint_id(self):
        application = GeneratedOrderResolutionApplication(
            store=self.store,
            action=object(),
            policy=CaseAccessPolicy(),
            identity_bindings=self.bindings,
            workflow_factory=build_order_resolution_workflow,
        )
        started = application.authorize_start(
            self.caller,
            "conversation-1",
            self.case_id,
        )
        workflow = application.build_workflow(self.caller, "conversation-1")
        requests = []
        async for event in workflow.run(started, stream=True):
            if event.type == "request_info":
                requests.append(event)
        self.assertEqual([event.request_id for event in requests], [started["request_id"]])
        response = self.decision(handle=started["request_id"])
        application.authorize_resume(
            self.caller,
            "conversation-1",
            started["request_id"],
            response,
        )
        outputs = []
        async for event in workflow.run(
            responses={started["request_id"]: response},
            stream=True,
        ):
            if event.type == "output":
                outputs.append(event.data)
        self.assertEqual(outputs, [{"case_id": str(self.case_id), "decision": "approved"}])
        self.assertEqual(self.store.applied, [True])
        self.assertEqual(self.store.finished, 1)
        self.assertTrue(self.store.case.execution_complete)
        self.assertIsNone(self.store.case.checkpoint_id)

    async def test_hosted_path_emits_stable_deterministic_business_trajectory(self):
        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        tracer = provider.get_tracer("test")
        try:
            application = GeneratedOrderResolutionApplication(
                store=self.store,
                action=object(),
                policy=CaseAccessPolicy(),
                identity_bindings=self.bindings,
                workflow_factory=build_order_resolution_workflow,
            )
            with patch(
                "app.order_resolution.observability.trace.get_tracer",
                return_value=tracer,
            ):
                started = application.authorize_start(
                    self.caller,
                    "conversation-1",
                    self.case_id,
                )
                workflow = application.build_workflow(self.caller, "conversation-1")
                async for _ in workflow.run(started, stream=True):
                    pass
                response = self.decision(handle=started["request_id"])
                application.authorize_resume(
                    self.caller,
                    "conversation-1",
                    started["request_id"],
                    response,
                )
                async for _ in workflow.run(
                    responses={started["request_id"]: response},
                    stream=True,
                ):
                    pass
            names = [span.name for span in exporter.get_finished_spans()]
            for expected in (
                "order_resolution.workflow.start",
                "order_resolution.workflow.resume",
                "workflow.stage.authorization.succeeded",
                "workflow.stage.policy.succeeded",
                "workflow.stage.proposal.succeeded",
                "workflow.stage.approval.succeeded",
                "workflow.stage.persistence.succeeded",
                "workflow.stage.effect.succeeded",
                "workflow.hitl_waiting",
                "workflow.hitl_resume",
            ):
                self.assertIn(expected, names)
            self.assertTrue(
                all(
                    "payload" not in span.attributes
                    and "message" not in span.attributes
                    and "tool.arguments" not in span.attributes
                    for span in exporter.get_finished_spans()
                )
            )
        finally:
            provider.shutdown()

    def test_rejects_cross_channel_and_cross_conversation_resume(self):
        for response, conversation in (
            (self.decision(channel="api"), "conversation-1"),
            (self.decision(conversation_id="other"), "conversation-1"),
            (self.decision(session_id="other"), "conversation-1"),
        ):
            with self.subTest(response=response):
                with self.assertRaises(PermissionError):
                    self.application.authorize_resume(
                        self.caller,
                        conversation,
                        "request-1",
                        response,
                    )


if __name__ == "__main__":
    unittest.main()
