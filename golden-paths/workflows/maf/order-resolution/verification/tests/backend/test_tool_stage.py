import asyncio
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4
from unittest.mock import patch

from agent_framework import (
    Agent,
    BaseChatClient,
    ChatMiddlewareLayer,
    ChatResponse,
    Content,
    FunctionInvocationLayer,
    Message,
)
from agent_framework.observability import OBSERVABILITY_SETTINGS, ChatTelemetryLayer
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from app.domain.errors import ToolReadUnavailable
from app.order_resolution.tool_middleware import (
    DurableToolEventSink,
    EventPersistenceError,
    TrustedPrincipal,
    transactional_tool_observation_writer,
)
from app.order_resolution.tool_policy import load_policy_path
from app.order_resolution.tool_stage import ToolStage, VerifiedToolResult
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.workflow import (
    OrderResolutionDecision,
    build_order_resolution_workflow,
)
from agent_framework import InMemoryCheckpointStorage
from tests.backend.test_order_resolution_graph import GraphStore, collect, source


class ScriptedClient(
    FunctionInvocationLayer, ChatMiddlewareLayer, ChatTelemetryLayer, BaseChatClient
):
    def __init__(self, turns):
        super().__init__()
        self.turns = list(turns)
        self.responses = 0
        self.messages = []

    async def _inner_get_response(self, *, messages, stream, options, **kwargs):
        self.responses += 1
        self.messages.append(list(messages))
        turn = self.turns.pop(0) if self.turns else []
        if isinstance(turn, ChatResponse):
            return turn
        if turn == "wait":
            await asyncio.sleep(10)
        contents = [
            Content.from_function_call(call_id, name, arguments=args)
            for call_id, name, args in turn
        ]
        return ChatResponse(messages=[Message(role="assistant", contents=contents or ["done"])])


def model_response(*contents, finish_reason=None, continuation_token=None):
    return ChatResponse(
        messages=[Message(role="assistant", contents=contents or ["done"])],
        finish_reason=finish_reason,
        continuation_token=continuation_token,
    )


def order_call(call_id):
    return Content.from_function_call(call_id, "get_order_summary", arguments={})


def principal(roles, *, case="case", conversation="conversation", subject="subject", expired=False):
    return TrustedPrincipal(
        tenant_id="tenant",
        subject_id=subject,
        case_id=case,
        conversation_id=conversation,
        roles=roles,
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=-1 if expired else 300),
    )


class ToolStageTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.policy = load_policy_path(
            Path(__file__).resolve().parents[3]
            / "backend"
            / "app/order_resolution/assets/order-tools.yaml"
        )
        self.dispatched = []
        self.dispatch_subjects = []
        self.events = []

    def stage(self, actor, turns, *, transport=None, timeout=1):
        client = ScriptedClient(turns)

        async def resolve(case, conversation):
            return actor

        async def call(name, who, policy, call_id):
            self.dispatched.append((name, who.roles))
            self.dispatch_subjects.append(who.subject_id)
            return VerifiedToolResult({"result": "synthetic"}, "server-1")

        async def emit(event):
            self.events.append(event)

        stage = ToolStage(
            policy=self.policy,
            principal_resolver=resolve,
            transport=transport or call,
            model_factory=lambda: client,
            event_sink_factory=lambda case_id: emit,
            timeout_seconds=timeout,
            transport_timeout_seconds=timeout,
        )
        return stage, client

    async def test_real_native_interception_concurrent_identities(self):
        turns = [[("a", "get_payment_summary", {})], []]
        alice_actor = principal(
            ("Order.Support",),
            case="alice-case",
            conversation="alice-run",
            subject="alice",
        )
        bob_actor = principal(
            ("Order.Supervisor",),
            case="bob-case",
            conversation="bob-run",
            subject="bob",
        )
        alice, _ = self.stage(alice_actor, turns)
        bob, _ = self.stage(bob_actor, turns)
        ready = asyncio.Event()
        entered = 0

        def resolver(actor):
            async def resolve(case, conversation):
                nonlocal entered
                entered += 1
                if entered == 2:
                    ready.set()
                await ready.wait()
                return actor

            return resolve

        alice.principal_resolver = resolver(alice_actor)
        bob.principal_resolver = resolver(bob_actor)
        results = await asyncio.gather(
            alice.run("alice-case", "alice-run", summary_intent="payment_summary"),
            bob.run("bob-case", "bob-run", summary_intent="payment_summary"),
        )
        self.assertEqual([result.status for result in results], ["denied", "success"])
        self.assertEqual(self.dispatched, [("get_payment_summary", ("Order.Supervisor",))])
        self.assertEqual(self.dispatch_subjects, ["bob"])
        self.assertTrue(any(event.get("decision") == "denied" for event in self.events))
        self.assertTrue(any(event.get("state") == "succeeded" for event in self.events))

    async def test_summary_intent_is_model_input_not_authority(self):
        stage, client = self.stage(
            principal(("Order.Support",)), [[("a", "get_payment_summary", {})]]
        )
        result = await stage.run("case", "conversation", summary_intent="payment_summary")
        self.assertEqual(result.status, "denied")
        self.assertEqual(self.dispatched, [])
        self.assertIn("payment summary", client.messages[0][-1].text)

        stage, client = self.stage(principal(("Order.Support",)), [[]])
        result = await stage.run("case", "conversation", summary_intent="order_summary")
        self.assertEqual(result.status, "no_call")
        self.assertIn("order summary", client.messages[0][-1].text)

    async def test_wrong_summary_cannot_unblock_workflow(self):
        rules = OrderResolutionRules()
        request = {**source(amount="79.00"), "summary_intent": "payment_summary"}
        store = GraphStore(rules.normalize_input(request))
        case_id = str(store.case.id)
        actor = principal(("Order.Supervisor",), case=case_id, conversation=f"local:{case_id}")
        stage, _ = self.stage(actor, [[("a", "get_order_summary", {})], []])
        workflow = build_order_resolution_workflow(store, object(), tool_stage=stage)

        with self.assertRaises(ToolReadUnavailable):
            await collect(workflow.run({"case_id": case_id}, stream=True))

        self.assertEqual(self.dispatched, [("get_order_summary", ("Order.Supervisor",))])
        self.assertEqual(store.commits, [])
        self.assertEqual(store.effects, [])
        self.assertEqual(self.events[-1], {"kind": "stage_outcome", "status": "failed"})

    async def test_requested_summary_succeeds_after_other_authorized_read(self):
        stage, _ = self.stage(
            principal(("Order.Supervisor",)),
            [[("a", "get_order_summary", {}), ("b", "get_payment_summary", {})], []],
        )
        outcome = await stage.run("case", "conversation", summary_intent="payment_summary")
        self.assertEqual(outcome.status, "success")
        self.assertEqual(
            [name for name, _ in self.dispatched],
            ["get_order_summary", "get_payment_summary"],
        )

    async def test_model_content_filter_after_read_blocks_graph_resolution_and_effect(
        self,
    ):
        rules = OrderResolutionRules()
        request = {**source(amount="79.00"), "summary_intent": "order_summary"}
        store = GraphStore(rules.normalize_input(request))
        case_id = str(store.case.id)
        actor = principal(("Order.Support",), case=case_id, conversation=f"local:{case_id}")
        stage, client = self.stage(
            actor,
            [
                model_response(order_call("a"), finish_reason="tool_calls"),
                model_response(
                    Content.from_error(
                        message="private model message",
                        error_code="content_filter",
                        error_details="private model details",
                    ),
                    finish_reason="content_filter",
                ),
            ],
        )
        workflow = build_order_resolution_workflow(store, object(), tool_stage=stage)

        with self.assertRaises(ToolReadUnavailable) as failure:
            await collect(workflow.run({"case_id": case_id}, stream=True))

        self.assertEqual(client.responses, 2)
        self.assertEqual(self.dispatched, [("get_order_summary", ("Order.Support",))])
        self.assertTrue(any(event.get("state") == "succeeded" for event in self.events))
        self.assertEqual(self.events[-1], {"kind": "stage_outcome", "status": "failed"})
        self.assertEqual(store.commits, [])
        self.assertEqual(store.effects, [])
        self.assertNotIn("private model", repr(self.events))
        self.assertNotIn("private model", str(failure.exception))

    async def test_model_failure_after_read_fails_closed(self):
        failures = {
            "error": model_response(
                Content.from_error(message="private model message"),
                finish_reason="stop",
            ),
            "error-without-reason": model_response(Content.from_error(error_code="provider_error")),
            "content-filter": model_response(finish_reason="content_filter"),
            "length": model_response(finish_reason="length"),
            "in-progress": model_response(finish_reason="stop", continuation_token={}),
            "unknown": model_response(finish_reason="unknown"),
            "unresolved": model_response(finish_reason="tool_calls"),
        }
        for label, response in failures.items():
            with self.subTest(failure=label):
                self.dispatched.clear()
                self.events.clear()
                stage, client = self.stage(
                    principal(("Order.Support",)),
                    [
                        model_response(order_call("a"), finish_reason="tool_calls"),
                        response,
                    ],
                )
                result = await stage.run("case", "conversation", summary_intent="order_summary")
                self.assertEqual(result.status, "failed")
                self.assertEqual(client.responses, 2)
                self.assertEqual(len(self.dispatched), 1)
                self.assertTrue(any(event.get("state") == "succeeded" for event in self.events))
                self.assertEqual(self.events[-1], {"kind": "stage_outcome", "status": "failed"})
                self.assertNotIn("private model", repr(self.events))

    async def test_bad_intermediate_model_response_cannot_dispatch_another_call(self):
        failures = {
            "error": model_response(
                order_call("b"),
                Content.from_error(message="private model message"),
                finish_reason="tool_calls",
            ),
            "content-filter": model_response(order_call("b"), finish_reason="content_filter"),
            "length": model_response(order_call("b"), finish_reason="length"),
            "in-progress": model_response(order_call("b"), continuation_token={}),
            "function-exception": model_response(
                Content.from_function_call(
                    "b",
                    "get_order_summary",
                    arguments={},
                    exception="private provider error",
                ),
                finish_reason="tool_calls",
            ),
        }
        for label, response in failures.items():
            with self.subTest(failure=label):
                self.dispatched.clear()
                self.events.clear()
                stage, client = self.stage(
                    principal(("Order.Support",)),
                    [
                        model_response(order_call("a"), finish_reason="tool_calls"),
                        response,
                        [],
                    ],
                )
                result = await stage.run("case", "conversation", summary_intent="order_summary")
                self.assertEqual(result.status, "failed")
                self.assertEqual(client.responses, 2)
                self.assertEqual(self.dispatched, [("get_order_summary", ("Order.Support",))])
                self.assertEqual(self.events[-1], {"kind": "stage_outcome", "status": "failed"})
                self.assertNotIn("private", repr(self.events))

    async def test_bad_initial_model_response_cannot_dispatch(self):
        stage, client = self.stage(
            principal(("Order.Support",)),
            [
                model_response(
                    order_call("a"),
                    Content.from_error(error_code="content_filter"),
                    finish_reason="content_filter",
                )
            ],
        )
        result = await stage.run("case", "conversation", summary_intent="order_summary")
        self.assertEqual(result.status, "failed")
        self.assertEqual(client.responses, 1)
        self.assertEqual(self.dispatched, [])
        self.assertEqual(self.events, [{"kind": "stage_outcome", "status": "failed"}])

    async def test_final_agent_response_is_checked_independently_of_chat_turns(self):
        original_run = Agent.run
        for failure in (
            "error",
            "result-exception",
            "content_filter",
            "length",
            "tool_calls",
            "pending",
            "orphan",
            "unknown",
            "invalid",
        ):
            with self.subTest(failure=failure):
                self.dispatched.clear()
                self.events.clear()
                stage, _ = self.stage(
                    principal(("Order.Support",)),
                    [
                        model_response(order_call("a"), finish_reason="tool_calls"),
                        model_response(finish_reason="stop"),
                    ],
                )

                async def altered_run(agent, *args, **kwargs):
                    response = await original_run(agent, *args, **kwargs)
                    if failure == "error":
                        response.messages[-1].contents.append(
                            Content.from_error(message="private model message")
                        )
                    elif failure == "result-exception":
                        response.messages[-1].contents.append(
                            Content.from_function_result("a", exception="private provider error")
                        )
                    elif failure == "pending":
                        response.continuation_token = {}
                    elif failure == "orphan":
                        response.finish_reason = None
                        response.messages[-1].contents.append(order_call("unresolved"))
                    elif failure == "invalid":
                        return None
                    else:
                        response.finish_reason = failure
                    return response

                with patch("app.order_resolution.tool_stage.Agent.run", new=altered_run):
                    result = await stage.run("case", "conversation", summary_intent="order_summary")

                self.assertEqual(result.status, "failed")
                self.assertEqual(len(self.dispatched), 1)
                self.assertEqual(self.events[-1], {"kind": "stage_outcome", "status": "failed"})
                self.assertNotIn("private model", repr(self.events))

    async def test_ordinary_finished_and_tool_call_reasons_succeed(self):
        for first_reason, last_reason in (("tool_calls", "stop"), (None, None)):
            with self.subTest(first=first_reason, last=last_reason):
                self.dispatched.clear()
                stage, client = self.stage(
                    principal(("Order.Support",)),
                    [
                        model_response(order_call("a"), finish_reason=first_reason),
                        model_response(finish_reason=last_reason),
                    ],
                )
                result = await stage.run("case", "conversation", summary_intent="order_summary")
                self.assertEqual(result.status, "success")
                self.assertEqual(client.responses, 2)
                self.assertEqual(len(self.dispatched), 1)

    async def test_extra_call_after_tool_limit_is_not_a_successful_fallback(self):
        stage, client = self.stage(
            principal(("Order.Support",)),
            [
                model_response(order_call("a"), finish_reason="tool_calls"),
                model_response(order_call("b"), finish_reason="tool_calls"),
                model_response(order_call("c")),
            ],
        )
        result = await stage.run("case", "conversation", summary_intent="order_summary")
        self.assertEqual(result.status, "failed")
        self.assertEqual(client.responses, 3)
        self.assertEqual(len(self.dispatched), 2)
        self.assertEqual(self.events[-1], {"kind": "stage_outcome", "status": "failed"})

    async def test_denial_timeout_and_event_failure_keep_their_existing_semantics(self):
        stage, _ = self.stage(
            principal(("Order.Support",)),
            [
                model_response(
                    Content.from_function_call("a", "get_payment_summary", arguments={}),
                    finish_reason="tool_calls",
                )
            ],
        )
        self.assertEqual(
            (await stage.run("case", "conversation", summary_intent="payment_summary")).status,
            "denied",
        )
        self.assertEqual(self.dispatched, [])
        self.assertEqual(self.events[-1], {"kind": "stage_outcome", "status": "denied"})

        stage, _ = self.stage(
            principal(("Order.Support",)),
            [model_response(order_call("a"), finish_reason="tool_calls"), "wait"],
            timeout=0.5,
        )
        self.assertEqual(
            (await stage.run("case", "conversation", summary_intent="order_summary")).status,
            "timeout",
        )
        self.assertEqual(len(self.dispatched), 1)
        self.assertEqual(self.events[-1], {"kind": "stage_outcome", "status": "timeout"})

        stage, _ = self.stage(
            principal(("Order.Support",)),
            [
                model_response(order_call("b"), finish_reason="tool_calls"),
                model_response(Content.from_error(error_code="content_filter")),
            ],
        )
        attempted_events = []

        async def fail_on_outcome(event):
            attempted_events.append(event)
            if event.get("kind") == "stage_outcome":
                raise RuntimeError("private persistence detail")

        stage.event_sink_factory = lambda case_id: fail_on_outcome
        with self.assertRaises(EventPersistenceError) as failure:
            await stage.run("case", "conversation", summary_intent="order_summary")
        self.assertEqual(attempted_events[-1], {"kind": "stage_outcome", "status": "failed"})
        self.assertNotIn("private persistence", str(failure.exception))

    async def test_missing_or_invalid_intent_never_invokes_model_or_tool(self):
        stage, client = self.stage(
            principal(("Order.Supervisor",)), [[("a", "get_payment_summary", {})]]
        )
        self.assertEqual((await stage.run("case", "conversation")).status, "no_call")
        self.assertEqual(
            (await stage.run("case", "conversation", summary_intent="forged")).status,
            "failed",
        )
        self.assertEqual(client.responses, 0)
        self.assertEqual(self.dispatched, [])

    async def test_another_users_case_and_run_binding_never_reaches_model_or_tool(self):
        bob = principal(
            ("Order.Supervisor",),
            case="bob-case",
            conversation="bob-run",
            subject="bob",
        )
        for case, conversation in (
            ("alice-case", "bob-run"),
            ("bob-case", "alice-run"),
            ("alice-case", "alice-run"),
        ):
            with self.subTest(case=case, conversation=conversation):
                stage, client = self.stage(bob, [[("a", "get_payment_summary", {})]])
                result = await stage.run(case, conversation, summary_intent="payment_summary")
                self.assertEqual(result.status, "denied")
                self.assertEqual(client.responses, 0)
        self.assertEqual(self.dispatched, [])

    async def test_forged_roles_unknown_tool_and_invalid_principal_never_dispatch(self):
        for actor, call in [
            (
                principal(("Order.Support",)),
                ("a", "get_payment_summary", {"roles": ["Order.Supervisor"]}),
            ),
            (
                principal(("Order.Supervisor",)),
                ("a", "get_order_summary", {"order_id": "unrelated-order"}),
            ),
            (principal(("Order.Supervisor",)), ("a", "get_unknown", {})),
            (
                principal(("Order.Supervisor",), expired=True),
                ("a", "get_payment_summary", {}),
            ),
            (
                principal(("Order.Supervisor",), case="other"),
                ("a", "get_payment_summary", {}),
            ),
        ]:
            stage, _ = self.stage(actor, [[call]])
            result = await stage.run("case", "conversation", summary_intent="order_summary")
            self.assertIn(result.status, ("failed", "denied"))
        self.assertEqual(self.dispatched, [])

    async def test_no_call_timeout_and_failed_transport_are_distinct(self):
        stage, _ = self.stage(principal(("Order.Support",)), [[]])
        self.assertEqual(
            (await stage.run("case", "conversation", summary_intent="order_summary")).status,
            "no_call",
        )
        stage, _ = self.stage(principal(("Order.Support",)), ["wait"], timeout=0.01)
        self.assertEqual(
            (await stage.run("case", "conversation", summary_intent="order_summary")).status,
            "timeout",
        )

        async def bad_transport(*args):
            raise ValueError("private detail")

        stage, _ = self.stage(
            principal(("Order.Support",)),
            [[("a", "get_order_summary", {})]],
            transport=bad_transport,
        )
        self.assertEqual(
            (await stage.run("case", "conversation", summary_intent="order_summary")).status,
            "failed",
        )
        self.assertFalse(any(event.get("state") == "succeeded" for event in self.events))

        async def slow_transport(*args):
            await asyncio.sleep(10)

        stage, _ = self.stage(
            principal(("Order.Support",)),
            [[("a", "get_order_summary", {})]],
            transport=slow_transport,
            timeout=0.01,
        )
        self.assertEqual(
            (await stage.run("case", "conversation", summary_intent="order_summary")).status,
            "timeout",
        )

    async def test_batch_limit_and_three_model_responses(self):
        stage, client = self.stage(
            principal(("Order.Supervisor",)),
            [
                [
                    ("a", "get_order_summary", {}),
                    ("b", "get_order_summary", {}),
                    ("c", "get_order_summary", {}),
                ],
                [],
                [],
            ],
        )
        result = await stage.run("case", "conversation", summary_intent="order_summary")
        self.assertEqual(result.status, "failed")
        self.assertEqual(len(self.dispatched), 2)
        self.assertLessEqual(client.responses, 3)

        self.dispatched.clear()
        stage, client = self.stage(
            principal(("Order.Supervisor",)),
            [[("a", "get_order_summary", {})], [("b", "get_order_summary", {})], []],
        )
        self.assertEqual(
            (await stage.run("case", "conversation", summary_intent="order_summary")).status,
            "success",
        )
        self.assertEqual(client.responses, 3)
        self.assertEqual(len(self.dispatched), 2)

    async def test_duplicate_call_id_and_malformed_server_result_stop_processing(self):
        stage, _ = self.stage(
            principal(("Order.Supervisor",)),
            [
                [("a", "get_order_summary", {})],
                [("a", "get_order_summary", {})],
            ],
        )
        self.assertEqual(
            (await stage.run("case", "conversation", summary_intent="order_summary")).status,
            "failed",
        )
        self.assertEqual(len(self.dispatched), 1)

        async def malformed(*args):
            return VerifiedToolResult({"value": object()}, "server-1")

        stage, _ = self.stage(
            principal(("Order.Support",)),
            [[("b", "get_order_summary", {})]],
            transport=malformed,
        )
        self.assertEqual(
            (await stage.run("case", "conversation", summary_intent="order_summary")).status,
            "failed",
        )

    async def test_event_sink_failure_denies_before_dispatch(self):
        stage, _ = self.stage(principal(("Order.Support",)), [[("a", "get_order_summary", {})]])

        async def unavailable(event):
            raise RuntimeError("sink unavailable")

        stage.event_sink_factory = lambda case_id: unavailable
        with self.assertRaises(EventPersistenceError):
            await stage.run("case", "conversation", summary_intent="order_summary")
        self.assertEqual(self.dispatched, [])

    async def test_graph_passes_intent_without_granting_tool_access(self):
        rules = OrderResolutionRules()
        for intent in (None, "payment_summary"):
            with self.subTest(intent=intent):
                request = source()
                if intent is not None:
                    request["summary_intent"] = intent
                store = GraphStore(rules.normalize_input(request))
                case_id = str(store.case.id)
                actor = TrustedPrincipal(
                    "tenant",
                    "subject",
                    case_id,
                    f"local:{case_id}",
                    ("Order.Support",),
                    datetime.now(timezone.utc) + timedelta(minutes=5),
                )
                stage, client = self.stage(actor, [[("a", "get_payment_summary", {})]])
                workflow = build_order_resolution_workflow(store, object(), tool_stage=stage)
                if intent:
                    with self.assertRaises(ToolReadUnavailable):
                        await collect(workflow.run({"case_id": case_id}, stream=True))
                    self.assertEqual(store.commits, [])
                    self.assertEqual(store.effects, [])
                else:
                    await collect(workflow.run({"case_id": case_id}, stream=True))
                    self.assertEqual(store.commits, [rules.validate(request)])
                self.assertEqual(client.responses, 0 if intent is None else 1)
                if intent:
                    self.assertIn("payment summary", client.messages[0][-1].text)
                self.assertEqual(self.dispatched, [])
                self.assertEqual(
                    self.events[-1],
                    {
                        "kind": "stage_outcome",
                        "status": "denied" if intent else "no_call",
                    },
                )

    async def test_native_trace_records_reported_usage_without_capture_or_extra_turns(
        self,
    ):
        exporter = InMemorySpanExporter()
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        self.addCleanup(provider.shutdown)
        tracer = provider.get_tracer("test")
        for intent in (None, "order_summary"):
            with (
                self.subTest(intent=intent),
                patch.object(OBSERVABILITY_SETTINGS, "_enable_instrumentation", True),
                patch.object(OBSERVABILITY_SETTINGS, "_enable_sensitive_data", False),
                patch.object(OBSERVABILITY_SETTINGS, "enable_message_events", False),
                patch.object(trace, "get_tracer", return_value=tracer),
            ):
                exporter.clear()
                rules = OrderResolutionRules()
                request = source() if intent is None else {**source(), "summary_intent": intent}
                store = GraphStore(rules.normalize_input(request))
                case_id = str(store.case.id)
                actor = principal(("Order.Support",), case=case_id, conversation=f"local:{case_id}")
                tool_call_id = "private-model-call-id"
                first = model_response(order_call(tool_call_id), finish_reason="tool_calls")
                first.usage_details = {"input_token_count": 20, "output_token_count": 3}
                second = model_response(
                    Content.from_text("private-model-response"), finish_reason="stop"
                )

                async def transport(name, who, policy, call_id):
                    self.assertEqual(call_id, tool_call_id)
                    await asyncio.sleep(0.02)
                    return VerifiedToolResult({"result": "private-tool-result"}, "server-1")

                stage, client = self.stage(actor, [first, second], transport=transport)
                inner_get_response = client._inner_get_response

                async def timed_get_response(*args, **kwargs):
                    await asyncio.sleep(0.02)
                    return await inner_get_response(*args, **kwargs)

                client._inner_get_response = timed_get_response
                workflow = build_order_resolution_workflow(store, object(), tool_stage=stage)
                with (
                    tracer.start_as_current_span("request") as anchor,
                    self.assertLogs("agent_framework", level="DEBUG") as logs,
                ):
                    await collect(workflow.run({"case_id": case_id}, stream=True))

                spans = exporter.get_finished_spans()
                workflows = [span for span in spans if span.name.startswith("invoke_workflow ")]
                executors = [span for span in spans if span.name == "executor.process tool_stage"]
                agents = [
                    span for span in spans if span.name == "invoke_agent order-resolution-tools"
                ]
                model_calls = sorted(
                    (span for span in spans if span.name.startswith("chat ")),
                    key=lambda span: span.start_time,
                )
                tools = [span for span in spans if span.name == "execute_tool get_order_summary"]
                self.assertEqual(len(workflows), 1)
                self.assertEqual(len(executors), 1)
                self.assertEqual(workflows[0].parent.span_id, anchor.get_span_context().span_id)
                self.assertEqual(executors[0].parent.span_id, workflows[0].context.span_id)
                if intent is None:
                    self.assertEqual(client.responses, 0)
                    self.assertFalse(agents or model_calls or tools)
                    continue
                self.assertEqual((len(agents), len(model_calls), len(tools)), (1, 2, 1))
                self.assertEqual(agents[0].parent.span_id, executors[0].context.span_id)
                for span in (*model_calls, *tools):
                    self.assertEqual(span.parent.span_id, agents[0].context.span_id)
                    self.assertGreater(span.end_time, span.start_time)
                    self.assertNotEqual(span.status.status_code, StatusCode.ERROR)
                self.assertEqual(model_calls[0].attributes["gen_ai.usage.input_tokens"], 20)
                self.assertEqual(model_calls[0].attributes["gen_ai.usage.output_tokens"], 3)
                self.assertNotIn("gen_ai.usage.input_tokens", model_calls[1].attributes)
                self.assertNotIn("gen_ai.usage.output_tokens", model_calls[1].attributes)
                self.assertEqual(
                    model_calls[0].attributes["gen_ai.response.finish_reasons"],
                    '["tool_calls"]',
                )
                self.assertEqual(
                    model_calls[1].attributes["gen_ai.response.finish_reasons"],
                    '["stop"]',
                )
                exported = "".join(span.to_json() for span in spans)
                for canary in (
                    "Gather the order summary",
                    tool_call_id,
                    "private-model-response",
                    "private-tool-result",
                ):
                    self.assertNotIn(canary, exported, canary)
                    self.assertNotIn(canary, "\n".join(logs.output), canary)

    async def test_opt_in_graph_keeps_rules_and_does_not_repeat_tools_on_approval_resume(
        self,
    ):
        rules = OrderResolutionRules()
        store = GraphStore(rules.normalize_input({**source(), "summary_intent": "order_summary"}))
        case_id = str(store.case.id)
        actor = principal(("Order.Support",), case=case_id)
        actor = TrustedPrincipal(
            actor.tenant_id,
            actor.subject_id,
            actor.case_id,
            f"local:{case_id}",
            actor.roles,
            actor.expires_at,
        )
        stage, _ = self.stage(actor, [[("a", "get_order_summary", {})], []])
        storage = InMemoryCheckpointStorage()
        workflow = build_order_resolution_workflow(store, object(), storage, tool_stage=stage)
        events = await collect(workflow.run({"case_id": case_id}, stream=True))
        request = next(event for event in events if event.type == "request_info")
        self.assertEqual(
            store.commits,
            [rules.validate({**source(), "summary_intent": "order_summary"})],
        )
        self.assertEqual(len(self.dispatched), 1)
        checkpoint_id = workflow.get_last_checkpoint_id()
        store.bind_decision(request.request_id, "approved")
        restored = build_order_resolution_workflow(store, object(), storage, tool_stage=stage)
        await collect(restored.run(checkpoint_id=checkpoint_id, stream=True))
        proposal = store.proposal
        response = OrderResolutionDecision(
            case_id=store.case.id,
            proposal_version=proposal.proposal_version,
            action=proposal.action,
            destination_id=proposal.destination_id,
            handle=request.request_id,
            channel="api",
            decision="approved",
        )
        await collect(restored.run(responses={request.request_id: response}, stream=True))
        self.assertEqual(len(self.dispatched), 1)
        self.assertEqual(store.effects, ["approved"])

    async def test_legacy_checkpoint_is_not_used_to_invoke_tool_stage(self):
        rules = OrderResolutionRules()
        store = GraphStore(rules.normalize_input(source()))
        case_id = str(store.case.id)
        storage = InMemoryCheckpointStorage()
        original = build_order_resolution_workflow(store, object(), storage)
        events = await collect(original.run({"case_id": case_id}, stream=True))
        request = next(event for event in events if event.type == "request_info")
        checkpoint_id = original.get_last_checkpoint_id()
        store.bind_decision(request.request_id, "approved")
        restored = build_order_resolution_workflow(store, object(), storage)
        await collect(restored.run(checkpoint_id=checkpoint_id, stream=True))
        proposal = store.proposal
        response = OrderResolutionDecision(
            case_id=store.case.id,
            proposal_version=proposal.proposal_version,
            action=proposal.action,
            destination_id=proposal.destination_id,
            handle=request.request_id,
            channel="api",
            decision="approved",
        )
        await collect(restored.run(responses={request.request_id: response}, stream=True))
        self.assertEqual(store.effects, ["approved"])


class DurableToolEventSinkTests(unittest.IsolatedAsyncioTestCase):
    async def test_model_error_after_read_records_sanitized_failed_turn(self):
        case_id = uuid4()
        observed = []

        async def write(case, observation_id, observation):
            observed.append(observation)

        async def resolve(case, conversation):
            return principal(("Order.Support",), case=case)

        async def transport(*args):
            return VerifiedToolResult({"safe": True}, "server-id")

        stage = ToolStage(
            policy=load_policy_path(
                Path(__file__).resolve().parents[3]
                / "backend"
                / "app/order_resolution/assets/order-tools.yaml"
            ),
            principal_resolver=resolve,
            transport=transport,
            model_factory=lambda: ScriptedClient(
                [
                    model_response(order_call("a"), finish_reason="tool_calls"),
                    model_response(
                        Content.from_error(message="private model message"),
                        finish_reason="content_filter",
                    ),
                ]
            ),
            event_sink_factory=lambda case: DurableToolEventSink(UUID(case), write),
        )
        result = await stage.run(str(case_id), "conversation", summary_intent="order_summary")
        self.assertEqual(result.status, "failed")
        self.assertEqual(
            [(item.tool, item.state, item.reason) for item in observed],
            [
                ("get_order_summary", "requested", None),
                ("get_order_summary", "allowed", None),
                ("get_order_summary", "started", None),
                ("get_order_summary", "succeeded", None),
                (None, "failed", "execution_error"),
            ],
        )
        self.assertNotIn("private model", repr([item.model_dump_json() for item in observed]))

    async def test_native_stage_projects_safe_typed_call_and_concurrent_turns(self):
        stored = []

        async def write(case_id, observation_id, observation):
            stored.append((case_id, observation_id, observation))

        case_id = uuid4()
        actor = principal(("Order.Supervisor",), case=str(case_id))
        policy = load_policy_path(
            Path(__file__).resolve().parents[3]
            / "backend"
            / "app/order_resolution/assets/order-tools.yaml"
        )

        async def resolve(case, conversation):
            return actor

        async def transport(name, who, snapshot, call_id):
            return VerifiedToolResult({"safe": True}, "server-id")

        def stage():
            return ToolStage(
                policy=policy,
                principal_resolver=resolve,
                transport=transport,
                model_factory=lambda: ScriptedClient(
                    [[("private-model-call-id", "get_order_summary", {})], []]
                ),
                event_sink_factory=lambda case: DurableToolEventSink(UUID(case), write),
            )

        results = await asyncio.gather(
            stage().run(str(case_id), "conversation", summary_intent="order_summary"),
            stage().run(str(case_id), "conversation", summary_intent="order_summary"),
        )
        self.assertEqual([item.status for item in results], ["success", "success"])
        self.assertEqual(len(stored), 8)
        correlations = {}
        for case, identifier, observation in stored:
            self.assertEqual(case, case_id)
            self.assertEqual(identifier.version, 4)
            self.assertEqual(observation.correlation_id.version, 4)
            correlations.setdefault(observation.correlation_id, []).append(observation.state)
            serialized = observation.model_dump_json()
            self.assertNotIn("private-model-call-id", serialized)
            self.assertNotIn("Order.Supervisor", serialized)
            self.assertNotIn("server-id", serialized)
        self.assertEqual(len(correlations), 2)
        for states in correlations.values():
            self.assertEqual(states, ["requested", "allowed", "started", "succeeded"])

    async def test_retry_reuses_observation_id_and_failure_propagates(self):
        attempts = []

        async def write(case_id, observation_id, observation):
            attempts.append(observation_id)
            if len(attempts) <= 2:
                raise RuntimeError("private database detail")

        sink = DurableToolEventSink(uuid4(), write)
        event = {
            "kind": "requested",
            "tool": "get_order_summary",
            "call_id": "untrusted",
        }
        with self.assertRaises(EventPersistenceError) as error:
            await sink(event)
        self.assertNotIn("private database detail", str(error.exception))
        await sink(event)
        self.assertEqual(len(set(attempts)), 1)

    async def test_turn_failure_timeout_and_no_call_are_not_conflated(self):
        observed = []

        async def write(case_id, observation_id, observation):
            observed.append(observation)

        for status in ("failed", "timeout", "denied", "no_call"):
            sink = DurableToolEventSink(uuid4(), write)
            await sink({"kind": "stage_outcome", "status": status})
        self.assertEqual(
            [(item.tool, item.state, item.reason) for item in observed],
            [
                (None, "failed", "execution_error"),
                (None, "failed", "timeout"),
                (None, "denied", "not_authorized"),
                (None, "no-call", None),
            ],
        )

    async def test_native_failures_project_distinct_durable_outcomes(self):
        case_id = uuid4()
        policy = load_policy_path(
            Path(__file__).resolve().parents[3]
            / "backend"
            / "app/order_resolution/assets/order-tools.yaml"
        )
        observed = []

        async def write(case, observation_id, observation):
            observed.append(observation)

        async def resolve(case, conversation):
            return principal(("Order.Support",), case=case)

        async def malformed(*args):
            return VerifiedToolResult({"not_json": object()}, "server-id")

        def stage(turns, transport=malformed, *, timeout_seconds=2):
            return ToolStage(
                policy=policy,
                principal_resolver=resolve,
                transport=transport,
                model_factory=lambda: ScriptedClient(turns),
                event_sink_factory=lambda case: DurableToolEventSink(UUID(case), write),
                timeout_seconds=timeout_seconds,
                transport_timeout_seconds=min(timeout_seconds, 1),
            )

        self.assertEqual(
            (
                await stage([[]]).run(str(case_id), "conversation", summary_intent="order_summary")
            ).status,
            "no_call",
        )
        self.assertEqual(
            (
                await stage(["wait"], timeout_seconds=0.1).run(
                    str(case_id), "conversation", summary_intent="order_summary"
                )
            ).status,
            "timeout",
        )
        self.assertEqual(
            (
                await stage([[("call", "get_order_summary", {"order_id": "forged"})]]).run(
                    str(case_id), "conversation", summary_intent="order_summary"
                )
            ).status,
            "failed",
        )
        self.assertEqual(
            (
                await stage([[("denied", "get_payment_summary", {})]]).run(
                    str(case_id), "conversation", summary_intent="order_summary"
                )
            ).status,
            "denied",
        )
        self.assertEqual(
            (
                await stage([[("call", "get_order_summary", {})]]).run(
                    str(case_id), "conversation", summary_intent="order_summary"
                )
            ).status,
            "failed",
        )
        self.assertEqual(
            [(item.tool, item.state, item.reason) for item in observed],
            [
                (None, "no-call", None),
                (None, "failed", "timeout"),
                (None, "failed", "execution_error"),
                ("get_payment_summary", "requested", None),
                ("get_payment_summary", "denied", "not_authorized"),
                ("get_order_summary", "requested", None),
                ("get_order_summary", "allowed", None),
                ("get_order_summary", "started", None),
                ("get_order_summary", "failed", "execution_error"),
            ],
        )

    async def test_persistence_failure_prevents_tool_dispatch(self):
        case_id = uuid4()
        dispatched = []

        async def write(*args):
            raise RuntimeError("db unavailable")

        async def resolve(case, conversation):
            return principal(("Order.Support",), case=case)

        async def transport(*args):
            dispatched.append(True)
            return VerifiedToolResult({}, "id")

        stage = ToolStage(
            policy=load_policy_path(
                Path(__file__).resolve().parents[3]
                / "backend"
                / "app/order_resolution/assets/order-tools.yaml"
            ),
            principal_resolver=resolve,
            transport=transport,
            model_factory=lambda: ScriptedClient([[("id", "get_order_summary", {})]]),
            event_sink_factory=lambda case: DurableToolEventSink(UUID(case), write),
        )
        with self.assertRaises(EventPersistenceError):
            await stage.run(str(case_id), "conversation", summary_intent="order_summary")
        self.assertEqual(dispatched, [])

    async def test_cancelled_observation_has_unknown_acknowledgment(self):
        async def stalled(*args):
            await asyncio.sleep(10)

        sink = DurableToolEventSink(uuid4(), stalled)
        event = {"kind": "requested", "tool": "get_order_summary", "call_id": "id"}
        task = asyncio.create_task(sink(event))
        await asyncio.sleep(0)
        task.cancel()
        with self.assertRaises(EventPersistenceError):
            await task

    async def test_transactional_writer_uses_typed_append_and_commits(self):
        state = []
        connection = object()

        @contextmanager
        def connect():
            state.append("begin")
            yield connection
            state.append("commit")

        case_id, observation_id = uuid4(), uuid4()
        from app.api.studio_schemas import ToolObservedEventData

        observation = ToolObservedEventData(tool=None, state="no-call", correlation_id=uuid4())
        with patch("app.order_resolution.events.append_tool_observation") as append:
            await transactional_tool_observation_writer(connect)(
                case_id, observation_id, observation
            )
        append.assert_called_once_with(connection, case_id, observation_id, observation)
        self.assertEqual(state, ["begin", "commit"])
