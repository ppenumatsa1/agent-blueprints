import hashlib
import unittest
from dataclasses import replace
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

from agent_framework import InMemoryCheckpointStorage, WorkflowBuilder, WorkflowCheckpointException

from app.domain.errors import CheckpointError, ToolReadUnavailable
from app.domain.models import Case
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.workflow import (
    OrderResolutionDecision,
    OrderResolutionExecutor,
    TOOL_STAGE_WORKFLOW_NAME,
    build_order_resolution_workflow,
)


def source(amount="185.00", evidence=True):
    return {
        "order": {
            "id": "SYNTHETIC-ORDER",
            "amount": amount,
            "currency": "USD",
            "issue": "late_delivery",
            "delay_days": 4,
        },
        "policy_evidence": (
            [
                {
                    "policy": "POLICY-LATE@1",
                    "current": True,
                    "applicable": True,
                    "digest_valid": True,
                }
            ]
            if evidence
            else []
        ),
    }


class GraphStore:
    def __init__(self, value):
        self.case = Case(
            id=uuid4(),
            tenant_id="synthetic-tenant",
            owner_id="synthetic-owner",
            reviewer_id="synthetic-reviewer",
            payload=value,
            status="created",
            decision=None,
            request_id=None,
            checkpoint_id=None,
            terminal_checkpoint_id=None,
            execution_complete=False,
            failure_code=None,
        )
        self.commits = []
        self.effects = []
        self.proposal = None

    def get(self, case_id):
        if case_id != self.case.id:
            raise KeyError(case_id)
        return self.case

    def commit_resolution(self, case_id, candidate, *, hosted, **binding):
        self.assert_local(case_id, hosted, binding)
        expected = OrderResolutionRules().validate(self.case.payload)
        if candidate != expected:
            raise ValueError("The computed result is not authoritative.")
        self.commits.append(candidate)
        failure = candidate.get("resolution_failure")
        self.case = replace(
            self.case,
            payload=candidate,
            status="failed" if failure else "created",
            execution_complete=bool(failure),
            failure_code=failure,
        )
        if not failure:
            proposal = candidate["proposal"]
            self.proposal = SimpleNamespace(
                proposal_version=proposal["version"],
                action=proposal["action"],
                destination_id=proposal["destination_id"],
                decision_handle_digest=None,
                decision_channel=None,
            )
        return self.case

    def assert_local(self, case_id, hosted, binding):
        if case_id != self.case.id or hosted or binding:
            raise PermissionError("The fake accepts only its local case.")

    def bind_decision(self, handle, decision, channel="api"):
        self.proposal.decision_handle_digest = hashlib.sha256(handle.encode()).hexdigest()
        self.proposal.decision_channel = channel
        self.case = replace(
            self.case,
            status=decision,
            decision=decision,
            request_id=handle,
        )

    def get_current_proposal(self, case_id):
        if case_id != str(self.case.id) or self.proposal is None:
            raise KeyError(case_id)
        return self.proposal

    def apply_automatic(self, case_id, _action):
        if case_id != self.case.id or self.case.payload["proposal"]["approval_required"]:
            raise PermissionError("The automatic effect is not authorized.")
        if not self.effects:
            self.effects.append("automatic")

    def apply_once(self, case_id, approved, _action):
        decision = "approved" if approved else "rejected"
        if case_id != self.case.id or self.case.decision != decision:
            raise PermissionError("The decision was not recorded.")
        if approved and not self.effects:
            self.effects.append("approved")


async def collect(stream):
    return [event async for event in stream]


class OrderResolutionGraphTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.rules = OrderResolutionRules()

    async def test_real_graph_stages_produce_and_commit_the_automatic_proposal(self):
        store = GraphStore(self.rules.normalize_input(source(amount="79.00")))
        workflow = build_order_resolution_workflow(store, object())
        events = await collect(workflow.run({"case_id": str(store.case.id)}, stream=True))
        self.assertEqual(
            [event.executor_id for event in events if event.type == "executor_invoked"],
            ["triage", "policy", "resolution", "hitl"],
        )
        self.assertEqual(store.commits, [self.rules.validate(source(amount="79.00"))])
        self.assertEqual(store.effects, ["automatic"])
        self.assertEqual(
            [event.data for event in events if event.type == "output"],
            [{"case_id": str(store.case.id), "decision": "automatic"}],
        )

    async def test_summary_is_not_silently_ignored_without_a_tool_stage(self):
        store = GraphStore(
            self.rules.normalize_input({**source(), "summary_intent": "order_summary"})
        )
        workflow = build_order_resolution_workflow(store, object())
        with self.assertRaises(ToolReadUnavailable):
            await collect(workflow.run({"case_id": str(store.case.id)}, stream=True))
        self.assertEqual(store.commits, [])
        self.assertEqual(store.effects, [])

    async def test_unsuccessful_summary_stage_never_reaches_resolution(self):
        for status in ("denied", "failed", "timeout", "no_call"):
            with self.subTest(status=status):
                store = GraphStore(
                    self.rules.normalize_input({**source(), "summary_intent": "order_summary"})
                )
                stage = SimpleNamespace(run=AsyncMock(return_value=SimpleNamespace(status=status)))
                workflow = build_order_resolution_workflow(store, object(), tool_stage=stage)
                with self.assertRaises(ToolReadUnavailable):
                    await collect(workflow.run({"case_id": str(store.case.id)}, stream=True))
                self.assertEqual(store.commits, [])
                self.assertEqual(store.effects, [])

    async def test_successful_summary_stage_can_continue(self):
        store = GraphStore(
            self.rules.normalize_input(
                {**source(amount="79.00"), "summary_intent": "order_summary"}
            )
        )
        stage = SimpleNamespace(run=AsyncMock(return_value=SimpleNamespace(status="success")))
        workflow = build_order_resolution_workflow(store, object(), tool_stage=stage)
        await collect(workflow.run({"case_id": str(store.case.id)}, stream=True))
        stage.run.assert_awaited_once()
        self.assertEqual(store.effects, ["automatic"])

    async def test_failed_policy_is_recorded_without_approval_or_effect(self):
        store = GraphStore(self.rules.normalize_input(source(evidence=False)))
        workflow = build_order_resolution_workflow(store, object())
        events = await collect(workflow.run({"case_id": str(store.case.id)}, stream=True))
        self.assertEqual(store.case.failure_code, "policy_evidence_missing")
        self.assertEqual(store.case.status, "failed")
        self.assertEqual(store.effects, [])
        self.assertFalse(any(event.type == "request_info" for event in events))
        self.assertNotIn(
            "hitl",
            [event.executor_id for event in events if event.type == "executor_invoked"],
        )

    async def test_self_review_cannot_take_an_automatic_effect(self):
        store = GraphStore(self.rules.normalize_input(source(amount="79.00")))
        store.case = replace(store.case, reviewer_id=store.case.owner_id)
        workflow = build_order_resolution_workflow(store, object())
        with self.assertRaises(PermissionError):
            await collect(workflow.run({"case_id": str(store.case.id)}, stream=True))
        self.assertEqual(store.effects, [])

    async def test_pending_checkpoint_restores_and_resume_checks_exact_binding(self):
        storage = InMemoryCheckpointStorage()
        store = GraphStore(self.rules.normalize_input(source()))
        workflow = build_order_resolution_workflow(store, object(), storage)
        events = await collect(workflow.run({"case_id": str(store.case.id)}, stream=True))
        request = next(event for event in events if event.type == "request_info")
        checkpoint_id = workflow.get_last_checkpoint_id()
        store.bind_decision(request.request_id, "approved")

        restored = build_order_resolution_workflow(store, object(), storage)
        restored_events = await collect(restored.run(checkpoint_id=checkpoint_id, stream=True))
        self.assertEqual(
            [event.request_id for event in restored_events if event.type == "request_info"],
            [request.request_id],
        )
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
        events = await collect(restored.run(responses={request.request_id: response}, stream=True))
        self.assertEqual(
            [event.executor_id for event in events if event.type == "executor_invoked"],
            ["hitl"],
        )
        self.assertEqual(store.effects, ["approved"])
        self.assertEqual(len(store.commits), 1)

    async def test_rejected_and_mismatched_decisions_never_acquire_effects(self):
        for rejected, mutation in (
            (True, {}),
            (False, {"handle": "different-handle"}),
            (False, {"action": "replacement_shipment"}),
            (False, {"proposal_version": 2}),
            (False, {"channel": "foundry-responses"}),
        ):
            with self.subTest(rejected=rejected, mutation=mutation):
                store = GraphStore(self.rules.normalize_input(source()))
                workflow = build_order_resolution_workflow(store, object())
                events = await collect(workflow.run({"case_id": str(store.case.id)}, stream=True))
                request = next(event for event in events if event.type == "request_info")
                decision = "rejected" if rejected else "approved"
                store.bind_decision(request.request_id, decision)
                response = OrderResolutionDecision(
                    case_id=store.case.id,
                    proposal_version=store.proposal.proposal_version,
                    action=store.proposal.action,
                    destination_id=store.proposal.destination_id,
                    handle=request.request_id,
                    channel="api",
                    decision=decision,
                ).model_copy(update=mutation)
                if mutation:
                    with self.assertRaises((ValueError, PermissionError)):
                        await collect(
                            workflow.run(responses={request.request_id: response}, stream=True)
                        )
                else:
                    await collect(
                        workflow.run(responses={request.request_id: response}, stream=True)
                    )
                self.assertEqual(store.effects, [])

    async def test_legacy_pending_checkpoint_is_not_relabelled_as_new_graph(self):
        from app.order_resolution.host import OrderResolutionWorkflowHost
        from app.order_resolution.workflow import build_legacy_order_resolution_workflow

        storage = InMemoryCheckpointStorage()
        store = GraphStore(self.rules.validate(source()))
        store.commit_resolution(store.case.id, self.rules.validate(source()), hosted=False)
        legacy = build_legacy_order_resolution_workflow(store, object(), storage)
        events = await collect(legacy.run({"case_id": str(store.case.id)}, stream=True))
        request = next(event for event in events if event.type == "request_info")
        checkpoint_id = legacy.get_last_checkpoint_id()
        with self.assertRaisesRegex(WorkflowCheckpointException, "graph has changed"):
            await collect(
                build_order_resolution_workflow(store, object(), storage).run(
                    checkpoint_id=checkpoint_id, stream=True
                )
            )
        host = object.__new__(OrderResolutionWorkflowHost)
        host.store = store
        host.action = object()
        stage = SimpleNamespace(run=AsyncMock())
        host.workflow_factory = partial(build_order_resolution_workflow, tool_stage=stage)
        restored, requests, outputs = await host._restore(storage, checkpoint_id, store.case.id)
        self.assertEqual(requests, [request.request_id])
        self.assertEqual(outputs, [])
        store.bind_decision(request.request_id, "approved")
        response = OrderResolutionDecision(
            case_id=store.case.id,
            proposal_version=store.proposal.proposal_version,
            action=store.proposal.action,
            destination_id=store.proposal.destination_id,
            handle=request.request_id,
            channel="api",
            decision="approved",
        )
        events = await collect(restored.run(responses={request.request_id: response}, stream=True))
        self.assertEqual(
            [event.data for event in events if event.type == "output"],
            [{"case_id": str(store.case.id), "decision": "approved"}],
        )
        self.assertEqual(store.effects, ["approved"])
        stage.run.assert_not_awaited()

    async def test_tool_stage_checkpoint_restores_only_with_its_own_graph(self):
        from app.order_resolution.host import OrderResolutionWorkflowHost

        store = GraphStore(self.rules.normalize_input(source()))
        stage = SimpleNamespace(run=AsyncMock())
        with TemporaryDirectory() as directory:
            root = Path(directory) / "checkpoints"
            host = OrderResolutionWorkflowHost(
                store,
                object(),
                root,
                partial(build_order_resolution_workflow, tool_stage=stage),
            )
            storage = host._storage(store.case.id)
            workflow = host._workflow(storage)
            events = await collect(workflow.run({"case_id": str(store.case.id)}, stream=True))
            request = next(event for event in events if event.type == "request_info")
            checkpoint_id = workflow.get_last_checkpoint_id()
            checkpoints = await host._checkpoints(storage)
            self.assertTrue(checkpoints)
            self.assertEqual(
                {item.workflow_name for item in checkpoints}, {TOOL_STAGE_WORKFLOW_NAME}
            )

            unavailable = OrderResolutionWorkflowHost(
                store, object(), root, build_order_resolution_workflow
            )
            with self.assertRaises(CheckpointError):
                await unavailable._restore(storage, checkpoint_id, store.case.id)
            restored, requests, outputs = await host._restore(storage, checkpoint_id, store.case.id)
            self.assertEqual((requests, outputs), ([request.request_id], []))
            store.bind_decision(request.request_id, "approved")
            response = OrderResolutionDecision(
                case_id=store.case.id,
                proposal_version=store.proposal.proposal_version,
                action=store.proposal.action,
                destination_id=store.proposal.destination_id,
                handle=request.request_id,
                channel="api",
                decision="approved",
            )
            await collect(restored.run(responses={request.request_id: response}, stream=True))
            self.assertEqual(store.effects, ["approved"])
            stage.run.assert_awaited_once()

    async def test_unknown_and_mixed_checkpoint_versions_are_rejected(self):
        from app.order_resolution.host import OrderResolutionWorkflowHost

        for mixed in (False, True):
            with self.subTest(mixed=mixed), TemporaryDirectory() as directory:
                store = GraphStore(self.rules.normalize_input(source()))
                stage = SimpleNamespace(run=AsyncMock())
                host = OrderResolutionWorkflowHost(
                    store,
                    object(),
                    Path(directory) / "checkpoints",
                    partial(build_order_resolution_workflow, tool_stage=stage),
                )
                storage = host._storage(store.case.id)
                if mixed:
                    old = build_order_resolution_workflow(store, object(), storage)
                    await collect(old.run({"case_id": str(store.case.id)}, stream=True))
                    other = host._workflow(storage)
                else:
                    store.case = replace(store.case, payload=self.rules.validate(source()))
                    other = WorkflowBuilder(
                        name="unrelated-workflow",
                        start_executor=OrderResolutionExecutor(store, object()),
                        checkpoint_storage=storage,
                    ).build()
                await collect(other.run({"case_id": str(store.case.id)}, stream=True))
                with self.assertRaises(CheckpointError):
                    await host._checkpoints(storage)
                if not mixed:
                    with self.assertRaises(CheckpointError):
                        await host._restore(storage, other.get_last_checkpoint_id(), store.case.id)


if __name__ == "__main__":
    unittest.main()
