import asyncio
import json
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

import httpx
from agent_framework.observability import enable_instrumentation
from opentelemetry import context, trace
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from app.order_resolution.observability import (
    stage_completion_observer,
    stage_observer,
    workflow_business_stage,
)
from app.order_resolution.workflow import build_order_resolution_workflow
from order_resolution_hosted.application import GeneratedOrderResolutionApplication
from order_resolution_hosted.business import HttpHostedBusinessStore
from order_resolution_hosted.client import (
    AmbiguousCreate,
    ConversationBinding,
    MemoryOperationJournal,
    ResponsesClient,
)
from order_resolution_hosted.httpx_tracing import HttpxPrivacyTracerProvider
from order_resolution_hosted.observability import InvokeAgentSpanHook
from order_resolution_hosted.observations import (
    InvocationObservations,
    ObservationDeliveryError,
    bind_invocation,
    flush_invocation,
)
from order_resolution_hosted.observations import _current
import test_application as fixtures
from test_client import FakeResponse
from app.api.studio_schemas import ObservationBatch, ObservationBatchV2


class ObservationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        fixture = fixtures.ApplicationTests()
        fixture.setUp()
        self.fixture = fixture
        self.store = fixture.store
        self.batches = []
        self.fail_delivery = False

        def append(case_id, batch):
            self.assertEqual(case_id, self.store.case.id)
            schema = (
                ObservationBatchV2
                if batch["schema_version"] == "workflow-step-batch/2"
                else ObservationBatch
            )
            schema.model_validate(batch)
            self.batches.append(json.loads(json.dumps(batch)))
            if self.fail_delivery:
                batch["events"].clear()
                raise ObservationDeliveryError("private callback detail")

        self.store.append_observations = append
        self.application = GeneratedOrderResolutionApplication(
            store=self.store,
            action=object(),
            policy=fixture.application._policy,
            identity_bindings=fixture.bindings,
            workflow_factory=build_order_resolution_workflow,
        )
        self.provider = TracerProvider()
        self.exporter = InMemorySpanExporter()
        self.provider.add_span_processor(SimpleSpanProcessor(self.exporter))
        self.tracer = self.provider.get_tracer("observation-test")
        self.patch = patch("opentelemetry.trace.get_tracer", return_value=self.tracer)
        self.patch.start()
        self.native_patch = patch(
            "agent_framework.observability.get_tracer", return_value=self.tracer
        )
        self.native_patch.start()
        enable_instrumentation(enable_sensitive_data=False, enable_message_events=False, force=True)
        self.hook = InvokeAgentSpanHook({})

    def tearDown(self):
        self.native_patch.stop()
        self.patch.stop()
        self.provider.shutdown()
        self.assertIsNone(stage_observer.get())
        self.assertIsNone(stage_completion_observer.get())

    def events(self):
        return [event for batch in self.batches for event in batch["events"]]

    def business_events(self):
        return [event for event in self.events() if event.get("kind") != "executor"]

    def executor_events(self):
        return [event for event in self.events() if event.get("kind") == "executor"]

    async def start(self, approval=False):
        self.store.case = replace(
            self.store.case, payload=fixtures.synthetic_payload(approval=approval)
        )
        self.hook.on_span_start("create_response", {})
        error = None
        try:
            started = self.application.authorize_start(
                self.fixture.caller, "conversation-1", self.store.case.id
            )
            workflow = self.application.build_workflow(self.fixture.caller, "conversation-1")
            async for _ in workflow.run(started, stream=True):
                pass
            return started, workflow
        except BaseException as caught:
            error = caught
            raise
        finally:
            self.hook.on_span_end("create_response", {}, error)

    async def test_automatic_pairs_use_the_six_existing_real_spans(self):
        await self.start()
        events = self.business_events()
        self.assertEqual(len(self.batches), 2)
        self.assertEqual([b["capture_status"] for b in self.batches], ["recording", "complete"])
        self.assertEqual(len(events), 12)
        self.assertEqual(len({e["event_id"] for e in events}), 12)
        spans = self.exporter.get_finished_spans()
        stages = [s for s in spans if s.name.startswith("workflow.stage.")]
        self.assertEqual(len(stages), 6)
        self.assertEqual(
            {e["stage"] for e in events},
            {"authorization", "policy", "proposal", "approval", "effect", "persistence"},
        )
        epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
        for span in stages:
            pair = [e for e in events if e["span_id"] == f"{span.context.span_id:016x}"]
            self.assertEqual([e["state"] for e in pair], ["started", "succeeded"])
            self.assertEqual(pair[0]["stage_instance_id"], pair[1]["stage_instance_id"])
            self.assertEqual(pair[0]["trace_id"], f"{span.context.trace_id:032x}")
            # Keep microsecond precision without float timestamp rounding.
            started_ns = (
                (datetime.fromisoformat(pair[0]["created_at"]) - epoch)
                // timedelta(microseconds=1)
                * 1000
            )
            finished_ns = (
                (datetime.fromisoformat(pair[1]["created_at"]) - epoch)
                // timedelta(microseconds=1)
                * 1000
            )
            self.assertLessEqual(
                span.start_time,
                started_ns + 1000,
            )
            self.assertLessEqual(
                finished_ns,
                span.end_time + 1000,
            )
        self.assertEqual(self.store.finished, 1)
        self.assertEqual(self.store.applied, ["automatic"])
        self.assertEqual(len([s for s in spans if s.name == "invoke_agent"]), 1)
        self.assertTrue(any(s.name.startswith("invoke_workflow") for s in spans))
        executors = [s for s in spans if s.name.startswith("executor.process")]
        self.assertEqual(
            [s.name for s in executors],
            [
                "executor.process triage",
                "executor.process policy",
                "executor.process resolution",
                "executor.process hitl",
            ],
        )
        self.assertTrue(any(s.name == "message.send" for s in spans))
        self.assertTrue(any(s.name.startswith("edge_group.process") for s in spans))
        hitl = next(s for s in executors if s.name == "executor.process hitl")
        phase = next(s for s in spans if s.name == "order_resolution.workflow.start")
        effect = next(s for s in stages if s.name == "workflow.stage.effect.succeeded")
        persistence = next(s for s in stages if s.name == "workflow.stage.persistence.succeeded")
        self.assertEqual(phase.parent.span_id, hitl.context.span_id)
        self.assertEqual(effect.parent.span_id, phase.context.span_id)
        self.assertEqual(persistence.parent.span_id, effect.context.span_id)
        self.assertLessEqual(hitl.start_time, phase.start_time)
        self.assertLessEqual(phase.end_time, hitl.end_time)
        self.assertLessEqual(effect.start_time, persistence.start_time)
        self.assertLessEqual(persistence.end_time, effect.end_time)
        self.assertFalse(any(s.name.startswith("workflow.hitl_") for s in spans))

    async def test_native_executor_callbacks_match_real_handlers_and_finish_before_delivery(self):
        await self.start()
        events = self.executor_events()
        self.assertEqual(
            [(event["stage"], event["state"]) for event in events],
            [
                (stage, state)
                for stage in ("triage", "policy", "resolution", "hitl")
                for state in ("started", "succeeded")
            ],
        )
        self.assertEqual(
            [batch["schema_version"] for batch in self.batches],
            ["workflow-step-batch/1", "workflow-step-batch/2"],
        )
        self.assertEqual(self.batches[-1]["capture_status"], "complete")
        for index in range(0, len(events), 2):
            start, end = events[index : index + 2]
            self.assertEqual(start["stage_instance_id"], end["stage_instance_id"])
            self.assertEqual(start["invocation_id"], end["invocation_id"])
            span = next(
                span
                for span in self.exporter.get_finished_spans()
                if span.name == f"executor.process {start['stage']}"
            )
            self.assertEqual(start["span_id"], f"{span.context.span_id:016x}")
            self.assertEqual(end["span_id"], start["span_id"])
            self.assertEqual(start["trace_id"], f"{span.context.trace_id:032x}")
        self.assertEqual(len({event["stage_instance_id"] for event in events}), 4)

    async def test_native_graph_spans_do_not_export_order_or_evidence_content(self):
        source = fixtures.synthetic_payload(approval=False)
        source["order"]["id"] = "synthetic-private-order-canary"
        source["policy_evidence"][0]["untrusted_extra"] = "synthetic-private-evidence-canary"
        with patch.object(fixtures, "synthetic_payload", return_value=source):
            await self.start()
        exported = "".join(span.to_json() for span in self.exporter.get_finished_spans())
        observations = json.dumps(self.events())
        for canary in ("synthetic-private-order-canary", "synthetic-private-evidence-canary"):
            self.assertNotIn(canary, exported)
            self.assertNotIn(canary, observations)

    async def test_failed_policy_does_not_fabricate_later_steps(self):
        with (
            patch(
                "app.order_resolution.rules.OrderResolutionRules.evaluate_policy",
                side_effect=RuntimeError("policy evaluation failed"),
            ),
            self.assertRaises(RuntimeError),
        ):
            await self.start()
        self.assertEqual(
            [(e["stage"], e["state"]) for e in self.business_events()],
            [
                ("authorization", "started"),
                ("authorization", "succeeded"),
                ("policy", "started"),
                ("policy", "failed"),
            ],
        )
        self.assertEqual(
            [(e["stage"], e["state"]) for e in self.executor_events()],
            [
                ("triage", "started"),
                ("triage", "succeeded"),
                ("policy", "started"),
                ("policy", "failed"),
            ],
        )
        self.assertEqual(self.executor_events()[-1]["error_type"], "RuntimeError")
        self.assertEqual(self.batches[-1]["capture_status"], "complete")
        root = next(s for s in self.exporter.get_finished_spans() if s.name == "invoke_agent")
        self.assertEqual(root.status.status_code, StatusCode.ERROR)
        self.assertEqual(root.attributes["blueprint.workflow.observations"], "complete")
        self.assertEqual(self.store.applied, [])
        self.assertEqual(self.store.finished, 0)

    async def test_durable_policy_failure_finishes_at_resolution_without_hitl(self):
        source = fixtures.synthetic_payload()
        source["policy_evidence"] = []
        with patch.object(fixtures, "synthetic_payload", return_value=source):
            await self.start()
        self.assertEqual(self.store.case.status, "failed")
        self.assertEqual(self.store.case.failure_code, "policy_evidence_missing")
        self.assertEqual(
            [(e["stage"], e["state"]) for e in self.executor_events()],
            [
                (stage, state)
                for stage in ("triage", "policy", "resolution")
                for state in ("started", "succeeded")
            ],
        )
        self.assertEqual(self.batches[-1]["capture_status"], "complete")
        self.assertEqual(self.store.applied, [])
        self.assertEqual(self.store.finished, 0)

    async def test_effect_failure_has_no_fabricated_persistence(self):
        def fail(*args):
            raise RuntimeError("private effect detail")

        self.store.apply_automatic = fail
        with self.assertRaises(RuntimeError):
            await self.start()
        self.assertNotIn("persistence", {e["stage"] for e in self.business_events()})
        self.assertEqual(
            [(e["stage"], e["state"]) for e in self.business_events()[-2:]],
            [("effect", "started"), ("effect", "failed")],
        )
        self.assertEqual(self.executor_events()[-1]["stage"], "hitl")
        self.assertEqual(self.executor_events()[-1]["state"], "failed")
        self.assertEqual(self.store.finished, 0)
        stages = [
            s
            for s in self.exporter.get_finished_spans()
            if s.name == "workflow.stage.effect.failed"
        ]
        self.assertEqual(stages[0].status.status_code, StatusCode.ERROR)
        self.assertFalse(stages[0].events)
        self.assertNotIn("private effect detail", stages[0].to_json())

    async def test_persistence_failure_flushes_real_tail_without_repeating_effect(self):
        def fail(case_id):
            raise RuntimeError("private finish detail")

        self.store.finish_hosted = fail
        with self.assertRaises(RuntimeError):
            await self.start()
        persistence = [e for e in self.business_events() if e["stage"] == "persistence"]
        self.assertEqual([e["state"] for e in persistence], ["started", "failed"])
        self.assertEqual(persistence[-1]["error_type"], "RuntimeError")
        self.assertEqual(self.batches[-1]["capture_status"], "complete")
        self.assertEqual(self.store.applied, ["automatic"])
        self.assertEqual(self.hook.retry_observations(), 0)
        self.assertEqual(self.store.applied, ["automatic"])

    async def test_waiting_and_human_resume_are_distinct_linked_invocations(self):
        started, workflow = await self.start(approval=True)
        start_events = self.business_events()
        self.assertEqual(
            {e["stage"] for e in start_events}, {"authorization", "policy", "proposal", "approval"}
        )
        self.assertEqual(self.store.applied, [])
        self.assertEqual(self.store.finished, 0)
        self.assertEqual(self.executor_events()[-1]["stage"], "hitl")
        self.assertEqual(self.executor_events()[-1]["state"], "succeeded")
        first_root = next(s for s in self.exporter.get_finished_spans() if s.name == "invoke_agent")
        self.batches.clear()
        self.hook.on_span_start("create_response", {})
        try:
            response = self.fixture.decision(handle=started["request_id"])
            self.application.authorize_resume(
                self.fixture.caller, "conversation-1", started["request_id"], response
            )
            async for _ in workflow.run(responses={started["request_id"]: response}, stream=True):
                pass
        finally:
            self.hook.on_span_end("create_response", {}, None)
        events = self.events()
        self.assertEqual({e["phase"] for e in events}, {"resume"})
        self.assertEqual(
            [(e["stage"], e["state"]) for e in self.executor_events()],
            [("hitl", "started"), ("hitl", "succeeded")],
        )
        self.assertNotEqual(events[0]["invocation_id"], start_events[0]["invocation_id"])
        roots = [s for s in self.exporter.get_finished_spans() if s.name == "invoke_agent"]
        self.assertIsNone(roots[-1].parent)
        self.assertNotEqual(roots[-1].context.trace_id, first_root.context.trace_id)
        resumed = next(
            s
            for s in self.exporter.get_finished_spans()
            if s.name == "order_resolution.workflow.resume"
        )
        self.assertEqual(resumed.context.trace_id, roots[-1].context.trace_id)
        self.assertEqual(resumed.links[0].context.trace_id, first_root.context.trace_id)
        self.assertEqual(resumed.links[0].context.span_id, first_root.context.span_id)
        self.assertEqual(self.store.applied, [True])
        self.assertEqual(self.store.finished, 1)

    async def test_event_retry_is_frozen_and_cannot_replay_acknowledged_effect(self):
        self.fail_delivery = True
        with self.assertLogs("order_resolution_hosted.observations", level="WARNING") as logs:
            await self.start()
        self.assertNotIn("private callback detail", "".join(logs.output))
        self.assertEqual(self.store.applied, ["automatic"])
        self.assertEqual(self.store.finished, 1)
        first_attempt = self.batches[0]
        self.batches.clear()
        self.fail_delivery = False
        self.assertEqual(self.hook.retry_observations(), 0)
        self.assertEqual(self.batches[0], first_attempt)
        self.assertEqual(len(self.business_events()), 12)
        self.assertEqual(len(self.executor_events()), 8)
        self.assertEqual(self.store.applied, ["automatic"])
        self.assertEqual(self.store.finished, 1)
        root = next(s for s in self.exporter.get_finished_spans() if s.name == "invoke_agent")
        self.assertEqual(root.attributes["blueprint.workflow.observations"], "incomplete")
        self.assertNotEqual(root.status.status_code, StatusCode.ERROR)

    async def test_next_invocation_repairs_only_pending_observations(self):
        self.fail_delivery = True
        with self.assertLogs("order_resolution_hosted.observations", level="WARNING"):
            await self.start()
        failed_batch = self.batches[0]
        self.batches.clear()
        self.fail_delivery = False
        self.hook.on_span_start("create_response", {})
        self.hook.on_span_end("create_response", {}, None)
        self.assertEqual(self.batches[0], failed_batch)
        self.assertEqual(len(self.business_events()), 12)
        self.assertEqual(len(self.executor_events()), 8)
        self.assertEqual(self.store.applied, ["automatic"])
        self.assertEqual(self.store.finished, 1)
        self.assertEqual(self.hook.retry_observations(), 0)

    async def test_concurrent_tasks_and_to_thread_keep_local_sink_and_parent(self):
        barrier = asyncio.Event()
        received = []

        async def invocation(label):
            case_id = uuid4()
            store = fixtures.FakeStore(replace(self.store.case, id=case_id), self.store.proposal)
            store.append_observations = lambda case, batch: received.append((case, batch))
            self.hook.on_span_start("create_response", {})
            try:
                bind_invocation(store, case_id, label, "start")
                barrier.set()
                await barrier.wait()
                await asyncio.sleep(0)

                def execute():
                    with workflow_business_stage(
                        "authorization", case_id=case_id, conversation_id=label
                    ):
                        pass

                await asyncio.to_thread(execute)
            finally:
                self.hook.on_span_end("create_response", {}, None)

        await asyncio.gather(invocation("conversation-a"), invocation("conversation-b"))
        self.assertEqual(len(received), 2)
        self.assertEqual(len({batch["invocation_id"] for _, batch in received}), 2)
        self.assertEqual(
            {batch["conversation_id"] for _, batch in received},
            {"conversation-a", "conversation-b"},
        )
        spans = self.exporter.get_finished_spans()
        for case_id, batch in received:
            root = next(
                s
                for s in spans
                if s.name == "workflow.stage.authorization.succeeded"
                and s.attributes["blueprint.case.id"] == str(case_id)
            )
            self.assertEqual(batch["events"][0]["span_id"], f"{root.context.span_id:016x}")
            self.assertIn(
                root.parent.span_id, {s.context.span_id for s in spans if s.name == "invoke_agent"}
            )

    def test_bounded_buffer_retains_incomplete_status(self):
        sink = InvocationObservations()
        sink.bind(self.store, self.store.case.id, "conversation-1", "start")
        try:
            for _ in range(34):
                with workflow_business_stage(
                    "authorization", case_id=self.store.case.id, conversation_id="conversation-1"
                ):
                    pass
        finally:
            sink.finish(None)
        self.assertEqual(len(self.events()), 64)
        self.assertEqual(self.batches[0]["capture_status"], "incomplete")

    def test_append_transport_failure_retries_only_frozen_observation_payload(self):
        for status in (404, 429, 500, None):
            with self.subTest(status=status):
                requests = []
                failing = True

                def request(method, url, **kwargs):
                    requests.append((method, url, json.loads(json.dumps(kwargs["json"]))))
                    if failing:
                        if status is None:
                            raise httpx.ReadTimeout("private timeout detail")
                        return httpx.Response(status, request=httpx.Request(method, url))
                    batch = kwargs["json"]
                    return httpx.Response(
                        200,
                        json={
                            "schema_version": "workflow-step-receipt/1",
                            "batch_id": batch["batch_id"],
                            "accepted": len(batch["events"]),
                        },
                    )

                store = HttpHostedBusinessStore(
                    "https://callback.example.test/internal",
                    type("Token", (), {"authorization_header": lambda self: "Bearer synthetic"})(),
                    request=request,
                )
                sink = InvocationObservations()
                sink.bind(store, self.store.case.id, "conversation-1", "start")
                with self.assertLogs("order_resolution_hosted.observations", level="WARNING"):
                    self.assertFalse(sink.finish(None))
                failing = False
                self.assertTrue(sink.retry())
                self.assertEqual(requests[0], requests[1])
                self.assertTrue(all(url.endswith("/observations") for _, url, _ in requests))
                self.assertEqual(store._unknown_operations, set())

    def test_invalid_receipt_is_not_acknowledged_and_frozen_batch_can_retry(self):
        malformed = True
        requests = []

        def request(method, url, **kwargs):
            batch = kwargs["json"]
            requests.append(batch)
            return httpx.Response(
                200,
                json={
                    "schema_version": "workflow-step-receipt/1",
                    "batch_id": "wrong-batch" if malformed else batch["batch_id"],
                    "accepted": len(batch["events"]),
                },
            )

        store = HttpHostedBusinessStore(
            "https://callback.example.test/internal",
            type("Token", (), {"authorization_header": lambda self: "Bearer synthetic"})(),
            request=request,
        )
        sink = InvocationObservations()
        sink.bind(store, self.store.case.id, "conversation-1", "start")
        with self.assertLogs("order_resolution_hosted.observations", level="WARNING"):
            self.assertFalse(sink.finish(None))
        self.assertEqual(len(sink.pending), 1)
        malformed = False
        self.assertTrue(sink.retry())
        self.assertEqual(requests[0], requests[1])

    def test_short_receipt_does_not_pop_nonempty_batch_or_claim_complete(self):
        for accepted in (0, 1):
            with self.subTest(accepted=accepted):
                short = True
                requests = []

                def request(method, url, **kwargs):
                    batch = kwargs["json"]
                    requests.append(batch)
                    return httpx.Response(
                        200,
                        json={
                            "schema_version": "workflow-step-receipt/1",
                            "batch_id": batch["batch_id"],
                            "accepted": accepted if short else len(batch["events"]),
                        },
                    )

                business = HttpHostedBusinessStore(
                    "https://callback.example.test/internal",
                    type("Token", (), {"authorization_header": lambda self: "Bearer synthetic"})(),
                    request=request,
                )
                self.hook.on_span_start("create_response", {})
                bind_invocation(business, self.store.case.id, "conversation-1", "start")
                sink = _current.get()
                with workflow_business_stage(
                    "authorization", case_id=self.store.case.id, conversation_id="conversation-1"
                ):
                    pass
                with self.assertLogs("order_resolution_hosted.observations", level="WARNING"):
                    self.hook.on_span_end("create_response", {}, None)
                self.assertEqual(len(sink.pending), 1)
                root = [s for s in self.exporter.get_finished_spans() if s.name == "invoke_agent"][
                    -1
                ]
                self.assertEqual(root.attributes["blueprint.workflow.observations"], "incomplete")
                short = False
                self.assertEqual(self.hook.retry_observations(), 0)
                self.assertEqual(requests[0], requests[1])
                self.assertEqual(len(sink.pending), 0)

    def test_unexpected_finish_error_always_cleans_anchor_and_sink(self):
        for mocked_finish in (True, False):
            with self.subTest(mocked_finish=mocked_finish):
                self.hook.on_span_start("create_response", {})
                bind_invocation(self.store, self.store.case.id, "conversation-1", "start")
                sink = _current.get()
                method = "finish" if mocked_finish else "deliver"
                with patch.object(sink, method, side_effect=AssertionError("private finish bug")):
                    with self.assertRaises(AssertionError):
                        self.hook.on_span_end("create_response", {}, None)
                self.assertEqual(self.hook._active.get(), ())
                self.assertIsNone(stage_observer.get())
                self.assertIsNone(stage_completion_observer.get())
                self.assertIsNone(_current.get())
                self.assertFalse(trace.get_current_span().get_span_context().is_valid)
                root = [s for s in self.exporter.get_finished_spans() if s.name == "invoke_agent"][
                    -1
                ]
                self.assertEqual(root.status.status_code, StatusCode.ERROR)
                self.assertFalse(root.events)
                self.assertNotIn("private finish bug", root.to_json())
                self.hook.on_span_start("create_response", {})
                self.assertIsNot(_current.get(), sink)
                self.hook.on_span_end("create_response", {}, None)
                self.assertEqual(self.hook._active.get(), ())

    async def test_retry_programming_failure_restores_incoming_context_before_start(self):
        self.fail_delivery = True
        with self.assertLogs("order_resolution_hosted.observations", level="WARNING"):
            await self.start()
        sink = self.hook._pending[0]
        with self.tracer.start_as_current_span("new.api") as parent:
            with patch.object(sink, "retry", side_effect=AssertionError("private retry bug")):
                with self.assertRaises(AssertionError):
                    self.hook.on_span_start("create_response", {})
            self.assertEqual(trace.get_current_span(), parent)
            self.assertEqual(self.hook._active.get(), ())
            self.assertIsNone(stage_observer.get())
            self.assertIsNone(_current.get())
            self.assertEqual(len(self.hook._pending), 1)
            self.fail_delivery = False
            self.hook.on_span_start("create_response", {})
            self.assertIsNot(_current.get(), sink)
            self.hook.on_span_end("create_response", {}, None)
            self.assertEqual(trace.get_current_span(), parent)
        retries = [
            s for s in self.exporter.get_finished_spans() if s.name == "workflow.observations.retry"
        ]
        self.assertEqual(retries[0].status.status_code, StatusCode.ERROR)
        self.assertIsNone(retries[0].parent)
        self.assertFalse(retries[0].events)
        self.assertNotIn("private retry bug", retries[0].to_json())
        self.assertEqual(self.store.applied, ["automatic"])

    async def test_old_sink_httpx_retry_is_own_linked_transaction_not_new_invocation(self):
        failing = True
        requests = []
        propagator = TraceContextTextMapPropagator()

        def transport(request):
            batch = json.loads(request.content)
            requests.append(batch)
            if not failing:
                self.assertIsNone(stage_observer.get())
                self.assertIsNone(_current.get())
            token = context.attach(propagator.extract(dict(request.headers)))
            try:
                with self.tracer.start_as_current_span("callback.server", kind=SpanKind.SERVER):
                    return httpx.Response(
                        500 if failing else 200,
                        json={
                            "schema_version": "workflow-step-receipt/1",
                            "batch_id": batch["batch_id"],
                            "accepted": len(batch["events"]),
                        },
                    )
            finally:
                context.detach(token)

        client = httpx.Client(transport=httpx.MockTransport(transport))
        HTTPXClientInstrumentor().instrument_client(
            client, tracer_provider=HttpxPrivacyTracerProvider(self.provider)
        )
        business = HttpHostedBusinessStore(
            "https://callback.example.test/internal",
            type("Token", (), {"authorization_header": lambda self: "Bearer synthetic"})(),
            request=client.request,
        )
        self.store.append_observations = business.append_observations
        try:
            with self.assertLogs("order_resolution_hosted.observations", level="WARNING"):
                await self.start()
            original = next(
                s for s in self.exporter.get_finished_spans() if s.name == "invoke_agent"
            )
            first_batch = requests[0]
            requests.clear()
            failing = False
            with self.tracer.start_as_current_span("new.api", kind=SpanKind.SERVER) as parent:
                self.hook.on_span_start("create_response", {})
                new_sink = _current.get()
                self.hook.on_span_end("create_response", {}, None)
                self.assertEqual(trace.get_current_span(), parent)
            spans = self.exporter.get_finished_spans()
            retry = next(s for s in spans if s.name == "workflow.observations.retry")
            self.assertIsNone(retry.parent)
            self.assertEqual(retry.links[0].context.trace_id, original.context.trace_id)
            self.assertEqual(retry.links[0].context.span_id, original.context.span_id)
            self.assertNotEqual(retry.context.trace_id, parent.get_span_context().trace_id)
            self.assertNotEqual(retry.context.trace_id, original.context.trace_id)
            callbacks = [
                s
                for s in spans
                if s.kind == SpanKind.CLIENT and s.context.trace_id == retry.context.trace_id
            ]
            self.assertEqual(len(callbacks), 2)
            self.assertTrue(all(s.parent.span_id == retry.context.span_id for s in callbacks))
            anchor = [s for s in spans if s.name == "invoke_agent"][-1]
            self.assertEqual(anchor.parent.span_id, parent.get_span_context().span_id)
            self.assertNotEqual(str(new_sink.invocation_id), first_batch["invocation_id"])
            self.assertEqual(requests[0], first_batch)
            self.assertEqual(sum(len(b["events"]) for b in requests), 20)
            self.assertEqual(self.store.applied, ["automatic"])
            self.assertEqual(self.store.finished, 1)
        finally:
            HTTPXClientInstrumentor().uninstrument_client(client)
            client.close()

    def test_real_httpx_injection_and_create_span_not_journal_cache(self):
        propagator = TraceContextTextMapPropagator()
        received = []

        def transport(request):
            received.append(dict(request.headers))
            token = context.attach(propagator.extract(dict(request.headers)))
            try:
                with self.tracer.start_as_current_span("callback.server", kind=SpanKind.SERVER):
                    batch = json.loads(request.content)
                    return httpx.Response(
                        200,
                        json={
                            "schema_version": "workflow-step-receipt/1",
                            "batch_id": batch["batch_id"],
                            "accepted": len(batch["events"]),
                        },
                    )
            finally:
                context.detach(token)

        client = httpx.Client(transport=httpx.MockTransport(transport))
        HTTPXClientInstrumentor().instrument_client(
            client, tracer_provider=HttpxPrivacyTracerProvider(self.provider)
        )
        business = HttpHostedBusinessStore(
            "https://callback.example.test/internal",
            type("Token", (), {"authorization_header": lambda self: "Bearer synthetic"})(),
            request=client.request,
        )
        outbound_headers = []

        def post(endpoint, **kwargs):
            outbound_headers.append(kwargs["headers"])
            token = context.attach(propagator.extract(kwargs["headers"]))
            try:
                self.hook.on_span_start("create_response", {})
                bind_invocation(business, self.store.case.id, "conversation-1", "start")
                try:
                    with workflow_business_stage(
                        "authorization",
                        case_id=self.store.case.id,
                        conversation_id="conversation-1",
                    ):
                        flush_invocation()
                finally:
                    self.hook.on_span_end("create_response", {}, None)
            finally:
                context.detach(token)
            return FakeResponse()

        responses = ResponsesClient(
            "https://foundry.example.test/responses",
            MemoryOperationJournal(),
            token_provider=type(
                "Token", (), {"authorization_header": lambda self: "Bearer synthetic"}
            )(),
            post=post,
        )
        try:
            with self.tracer.start_as_current_span("api.server", kind=SpanKind.SERVER):
                for _ in range(2):
                    responses.start(
                        operation_id="create-1",
                        binding=ConversationBinding("conversation-1"),
                        case_id=str(self.store.case.id),
                    )
        finally:
            HTTPXClientInstrumentor().uninstrument_client(client)
            client.close()
        spans = self.exporter.get_finished_spans()
        create = next(s for s in spans if s.name == "foundry.invoke")
        self.assertEqual(create.kind, SpanKind.CLIENT)
        self.assertEqual(len(outbound_headers), 1)
        self.assertEqual(len([s for s in spans if s.name == "foundry.invoke"]), 1)
        anchor = next(s for s in spans if s.name == "invoke_agent")
        self.assertEqual(anchor.parent.span_id, create.context.span_id)
        stage = next(s for s in spans if s.name.startswith("workflow.stage.authorization"))
        callbacks = [s for s in spans if s.name == "callback.server"]
        clients = [s for s in spans if s.kind == SpanKind.CLIENT and s.name != "foundry.invoke"]
        self.assertEqual(len(callbacks), 2)
        self.assertEqual(clients[0].parent.span_id, stage.context.span_id)
        self.assertEqual(clients[1].parent.span_id, anchor.context.span_id)
        for callback in callbacks:
            self.assertIn(callback.parent.span_id, {s.context.span_id for s in clients})
        self.assertEqual(len({(s.context.trace_id, s.context.span_id) for s in spans}), len(spans))
        self.assertEqual(len({s.context.trace_id for s in spans}), 1)
        ids = {s.context.span_id for s in spans}
        self.assertTrue(all(s.parent is None or s.parent.span_id in ids for s in spans))
        self.assertTrue(all("traceparent" in h for h in received))

    def test_remote_http_failures_remain_error_without_private_exception_events(self):
        for status in (404, 429, 500, None):
            with self.subTest(status=status):
                self.exporter.clear()

                def post(*args, **kwargs):
                    if status is None:
                        raise TimeoutError("private timeout url")
                    return FakeResponse(status)

                responses = ResponsesClient(
                    "https://foundry.example.test/responses",
                    MemoryOperationJournal(),
                    token_provider=type(
                        "Token", (), {"authorization_header": lambda self: "Bearer synthetic"}
                    )(),
                    post=post,
                )
                with self.assertRaises((AmbiguousCreate, RuntimeError)):
                    responses.start(
                        operation_id="failed-create",
                        binding=ConversationBinding("c"),
                        case_id=str(self.store.case.id),
                    )
                span = self.exporter.get_finished_spans()[0]
                self.assertEqual(span.status.status_code, StatusCode.ERROR)
                self.assertEqual(
                    span.attributes["error.type"], "TimeoutError" if status is None else str(status)
                )
                if status is not None:
                    self.assertEqual(span.attributes["http.response.status_code"], status)
                self.assertFalse(span.events)
                self.assertNotIn("private timeout", span.to_json())

    async def test_background_task_flushes_all_six_stages_after_early_hook_end(self):
        # Mirrors AgentServer resilient_background=True: on_span_end runs in the HTTP
        # foreground task before the spawned background task binds or runs the workflow.
        self.store.case = replace(
            self.store.case, payload=fixtures.synthetic_payload(approval=False)
        )
        hook_ended = asyncio.Event()

        async def background_runner():
            await hook_ended.wait()
            started = self.application.authorize_start(
                self.fixture.caller, "conversation-1", self.store.case.id
            )
            workflow = self.application.build_workflow(self.fixture.caller, "conversation-1")
            async for _ in workflow.run(started, stream=True):
                pass

        self.hook.on_span_start("create_response", {})
        task = asyncio.create_task(background_runner())
        self.hook.on_span_end("create_response", {}, None)
        self.assertIsNone(stage_observer.get())
        self.assertIsNone(stage_completion_observer.get())
        self.assertIsNone(_current.get())
        hook_ended.set()
        await task

        self.assertEqual([b["capture_status"] for b in self.batches], ["recording", "complete"])
        events = self.business_events()
        self.assertEqual(len(events), 12)
        self.assertEqual(
            {e["stage"] for e in events},
            {"authorization", "policy", "proposal", "approval", "effect", "persistence"},
        )
        self.assertEqual(self.store.finished, 1)
        self.assertEqual(self.store.applied, ["automatic"])

    async def test_background_task_flushes_workflow_stages_when_hook_ends_after_authorize_start(
        self,
    ):
        self.store.case = replace(
            self.store.case, payload=fixtures.synthetic_payload(approval=False)
        )
        authorized = asyncio.Event()
        proceed = asyncio.Event()

        async def background_runner():
            started = self.application.authorize_start(
                self.fixture.caller, "conversation-1", self.store.case.id
            )
            authorized.set()
            await proceed.wait()
            workflow = self.application.build_workflow(self.fixture.caller, "conversation-1")
            async for _ in workflow.run(started, stream=True):
                pass

        self.hook.on_span_start("create_response", {})
        task = asyncio.create_task(background_runner())
        await authorized.wait()
        self.hook.on_span_end("create_response", {}, None)
        self.assertIsNone(stage_observer.get())
        self.assertIsNone(stage_completion_observer.get())
        self.assertIsNone(_current.get())
        proceed.set()
        await task

        self.assertEqual([b["capture_status"] for b in self.batches], ["recording", "complete"])
        self.assertEqual(len(self.business_events()), 12)
        self.assertEqual(len(self.executor_events()), 8)
        root = next(s for s in self.exporter.get_finished_spans() if s.name == "invoke_agent")
        self.assertEqual(root.attributes["blueprint.workflow.observations"], "recording")

    async def test_background_task_flushes_failed_authorize_start_and_cleans_context(self):
        self.store.case = replace(self.store.case, status="completed")
        hook_ended = asyncio.Event()

        async def background_runner():
            await hook_ended.wait()
            with self.assertRaises(ValueError):
                self.application.authorize_start(
                    self.fixture.caller, "conversation-1", self.store.case.id
                )
            self.assertIsNone(stage_observer.get())
            self.assertIsNone(stage_completion_observer.get())
            self.assertIsNone(_current.get())

        self.hook.on_span_start("create_response", {})
        task = asyncio.create_task(background_runner())
        self.hook.on_span_end("create_response", {}, None)
        hook_ended.set()
        await task

        self.assertEqual([b["capture_status"] for b in self.batches], ["complete"])
        self.assertEqual(
            [(e["stage"], e["state"]) for e in self.events()],
            [
                ("authorization", "started"),
                ("authorization", "succeeded"),
            ],
        )

    async def test_background_executor_failure_flushes_only_executed_handlers(self):
        hook_ended = asyncio.Event()

        async def background_runner():
            await hook_ended.wait()
            started = self.application.authorize_start(
                self.fixture.caller, "conversation-1", self.store.case.id
            )
            workflow = self.application.build_workflow(self.fixture.caller, "conversation-1")
            with (
                patch(
                    "app.order_resolution.rules.OrderResolutionRules.evaluate_policy",
                    side_effect=RuntimeError("private policy failure"),
                ),
                self.assertRaises(RuntimeError),
            ):
                async for _ in workflow.run(started, stream=True):
                    pass

        self.hook.on_span_start("create_response", {})
        task = asyncio.create_task(background_runner())
        self.hook.on_span_end("create_response", {}, None)
        hook_ended.set()
        await task

        self.assertEqual(
            [(e["stage"], e["state"]) for e in self.executor_events()],
            [
                ("triage", "started"),
                ("triage", "succeeded"),
                ("policy", "started"),
                ("policy", "failed"),
            ],
        )
        self.assertEqual(self.batches[-1]["capture_status"], "complete")
        self.assertNotIn("private policy failure", json.dumps(self.events()))
        self.assertEqual(self.store.applied, [])

    async def test_background_task_delivery_failure_enqueues_retry_on_hook(self):
        self.store.case = replace(
            self.store.case, payload=fixtures.synthetic_payload(approval=False)
        )
        hook_ended = asyncio.Event()
        calls = 0
        original_append = self.store.append_observations

        def fail_second_batch(case_id, payload):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise ObservationDeliveryError("transient callback outage")
            return original_append(case_id, payload)

        self.store.append_observations = fail_second_batch

        async def background_runner():
            await hook_ended.wait()
            started = self.application.authorize_start(
                self.fixture.caller, "conversation-1", self.store.case.id
            )
            workflow = self.application.build_workflow(self.fixture.caller, "conversation-1")
            async for _ in workflow.run(started, stream=True):
                pass

        self.hook.on_span_start("create_response", {})
        task = asyncio.create_task(background_runner())
        self.hook.on_span_end("create_response", {}, None)
        hook_ended.set()
        with self.assertLogs("order_resolution_hosted.observations", level="WARNING"):
            await task

        self.assertEqual(len(self.batches), 1)
        self.assertEqual(len(self.hook._pending), 1)
        self.assertEqual(self.hook.retry_observations(), 0)
        self.assertEqual([b["capture_status"] for b in self.batches], ["recording", "complete"])
        self.assertEqual(len(self.business_events()), 12)
        self.assertEqual(len(self.executor_events()), 8)
        self.assertEqual(self.store.finished, 1)
        self.assertEqual(self.store.applied, ["automatic"])
