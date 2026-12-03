import asyncio
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

from agent_framework import (
    Executor,
    InMemoryCheckpointStorage,
    WorkflowBuilder,
    WorkflowCheckpointException,
    WorkflowContext,
    handler,
    response_handler,
)
from agent_framework_foundry_hosting import FoundryRequestScope, WorkflowTurn
from agent_framework_foundry_hosting._workflow_responses import NativeResponsesWorkflow
from agent_framework_foundry_hosting._workflow_state import FoundryWorkflowBindingStore
from azure.ai.agentserver.core import AgentConfig, FoundryAgentRequestContext
from azure.ai.agentserver.responses import ResponseContext
from azure.ai.agentserver.responses._response_context import ResponseModeFlags


class Stage(Executor):
    def __init__(self, executor_id, calls):
        super().__init__(id=executor_id)
        self.calls = calls

    @handler
    async def work(self, message: dict[str, Any], ctx: WorkflowContext[dict[str, Any]]) -> None:
        self.calls.append(self.id)
        await ctx.send_message(message)


class Approval(Executor):
    def __init__(self, calls):
        super().__init__(id="approval")
        self.calls = calls

    @handler
    async def request(
        self, message: dict[str, Any], ctx: WorkflowContext[None, dict[str, Any]]
    ) -> None:
        self.calls.append("request")
        await ctx.request_info(
            request_data={"case_id": message["case_id"]},
            response_type=dict,
            request_id="bound-handle",
        )

    @response_handler
    async def respond(
        self,
        original_request: dict[str, Any],
        response: dict[str, Any],
        ctx: WorkflowContext[None, dict[str, Any]],
    ) -> None:
        self.calls.append("response")
        await ctx.yield_output(
            {"case_id": original_request["case_id"], "decision": response["decision"]}
        )


def build_graph(storage, calls, *, legacy=False):
    approval = Approval(calls)
    if legacy:
        return WorkflowBuilder(
            name="sdk-graph-proof", start_executor=approval, checkpoint_storage=storage
        ).build()
    triage, policy, resolution = (Stage(name, calls) for name in ("triage", "policy", "resolution"))
    return (
        WorkflowBuilder(name="sdk-graph-proof", start_executor=triage, checkpoint_storage=storage)
        .add_edge(triage, policy)
        .add_edge(policy, resolution)
        .add_edge(resolution, approval)
        .build()
    )


async def collect(stream):
    return [event async for event in stream]


class NativeGraphSdkTests(unittest.IsolatedAsyncioTestCase):
    async def test_native_response_completion_is_not_terminal_checkpoint_proof(self):
        class Failure(Executor):
            def __init__(self, calls):
                super().__init__(id="failure")
                self.calls = calls

            @handler
            async def fail(
                self, message: dict[str, Any], ctx: WorkflowContext[None, dict[str, Any]]
            ) -> None:
                self.calls.append(self.id)
                output = {
                    "case_id": message["case_id"],
                    "decision": "failed",
                    "failure_code": "policy_evidence_missing",
                }
                ctx.set_state("failure-marker", output)
                await ctx.yield_output(output)

        class Checkpoints(InMemoryCheckpointStorage):
            def __init__(self, fail_terminal):
                super().__init__()
                self.fail_terminal = fail_terminal
                self.failed_saves = 0

            async def save(self, checkpoint):
                if self.fail_terminal and "failure-marker" in checkpoint.state:
                    self.failed_saves += 1
                    raise OSError("synthetic terminal checkpoint write failure")
                return await super().save(checkpoint)

        class Provider:
            def __init__(self, storage):
                self.storage = storage

            def get_store(self, **_kwargs):
                return self.storage

        expected = {
            "case_id": "synthetic-case",
            "decision": "failed",
            "failure_code": "policy_evidence_missing",
        }
        for fail_terminal in (False, True):
            with self.subTest(fail_terminal=fail_terminal):
                storage = Checkpoints(fail_terminal)
                calls = []

                def workflow(_request):
                    triage, policy = Stage("triage", calls), Stage("policy", calls)
                    failure = Failure(calls)
                    return (
                        WorkflowBuilder(name="response-completion-proof", start_executor=triage)
                        .add_edge(triage, policy)
                        .add_edge(policy, failure)
                        .build()
                    )

                async def parse(_request):
                    return WorkflowTurn(input={"case_id": "synthetic-case"})

                config = AgentConfig(
                    agent_name="synthetic",
                    agent_version="1",
                    agent_id="synthetic",
                    is_hosted=False,
                    project_endpoint="",
                    project_id="",
                    session_id="session",
                    port=0,
                    appinsights_connection_string="",
                    otlp_endpoint="",
                    sse_keepalive_interval=0,
                )
                host = NativeResponsesWorkflow(
                    workflow,
                    parse,
                    config=config,
                    checkpoint_store_provider=Provider(storage),
                    prepare_options=None,
                    resilient_background=True,
                    allowed_oauth_consent_origins=None,
                )
                request = {
                    "input": "synthetic",
                    "store": True,
                    "background": True,
                    "conversation": {"id": "conversation"},
                    "metadata": {"operation_id": "operation"},
                }
                context = ResponseContext(
                    response_id="resp_synthetic",
                    mode_flags=ResponseModeFlags(stream=False, store=True, background=True),
                    request=request,
                    conversation_id="conversation",
                )
                platform = FoundryAgentRequestContext(
                    user_id="user", session_id="session", call_id="call"
                )
                with (
                    tempfile.TemporaryDirectory() as directory,
                    patch.dict(
                        os.environ,
                        {"AGENTSERVER_STATE_ROOT": directory, "FOUNDRY_HOSTING_ENVIRONMENT": ""},
                    ),
                    patch(
                        "agent_framework_foundry_hosting._workflow_responses.get_request_context",
                        return_value=platform,
                    ),
                ):
                    events = [
                        event
                        async for event in host.response_events(request, context, asyncio.Event())
                    ]
                    scope = FoundryRequestScope.from_context(
                        config, platform, local_session_id=context.response_id
                    )
                    record, _ = await FoundryWorkflowBindingStore(scope).get_response(
                        "resp_synthetic"
                    )
                terminal = [
                    event
                    for event in events
                    if isinstance(event, dict) and event.get("type") == "response.completed"
                ]
                self.assertEqual(len(terminal), 1)
                self.assertEqual(calls, ["triage", "policy", "failure"])
                response = terminal[0]["response"]
                self.assertEqual(response["id"], context.response_id)
                self.assertEqual(response["status"], "completed")
                self.assertIsNone(response.get("error"))
                self.assertEqual(response["conversation"], {"id": "conversation"})
                self.assertEqual(response["metadata"], {"operation_id": "operation"})
                self.assertEqual(
                    [(item["type"], item["output"]) for item in response["output"]],
                    [("structured_outputs", expected)],
                )
                self.assertEqual(record.status, "completed")
                checkpoint = await storage.load(record.binding.checkpoint_id)
                if fail_terminal:
                    self.assertGreater(storage.failed_saves, 0)
                    self.assertNotIn("failure-marker", checkpoint.state)
                    self.assertTrue(checkpoint.messages)
                else:
                    self.assertEqual(checkpoint.state["failure-marker"], expected)
                    self.assertFalse(checkpoint.messages)

    async def test_graph_executes_in_order_and_rehydrates_pending_response(self):
        storage = InMemoryCheckpointStorage()
        calls = []
        workflow = build_graph(storage, calls)
        events = await collect(workflow.run({"case_id": "synthetic-case"}, stream=True))
        self.assertEqual(
            [event.executor_id for event in events if event.type == "executor_invoked"],
            ["triage", "policy", "resolution", "approval"],
        )
        self.assertEqual(calls, ["triage", "policy", "resolution", "request"])
        requests = [event for event in events if event.type == "request_info"]
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].request_id, "bound-handle")
        self.assertEqual(requests[0].data, {"case_id": "synthetic-case"})

        checkpoint_id = workflow.get_last_checkpoint_id()
        self.assertIsNotNone(checkpoint_id)
        restored_calls = []
        restored = build_graph(storage, restored_calls)
        events = await collect(restored.run(checkpoint_id=checkpoint_id, stream=True))
        self.assertEqual(
            [event.request_id for event in events if event.type == "request_info"],
            ["bound-handle"],
        )
        events = await collect(
            restored.run(responses={"bound-handle": {"decision": "approved"}}, stream=True)
        )
        self.assertEqual(restored_calls, ["response"])
        self.assertEqual(
            [event.data for event in events if event.type == "output"],
            [{"case_id": "synthetic-case", "decision": "approved"}],
        )

    async def test_legacy_checkpoint_requires_its_original_topology(self):
        storage = InMemoryCheckpointStorage()
        legacy = build_graph(storage, [], legacy=True)
        await collect(legacy.run({"case_id": "synthetic-case"}, stream=True))
        checkpoint_id = legacy.get_last_checkpoint_id()

        incompatible = build_graph(storage, [])
        with self.assertRaisesRegex(WorkflowCheckpointException, "graph has changed"):
            await collect(incompatible.run(checkpoint_id=checkpoint_id, stream=True))

        legacy_calls = []
        restored = build_graph(storage, legacy_calls, legacy=True)
        events = await collect(restored.run(checkpoint_id=checkpoint_id, stream=True))
        self.assertEqual(
            [event.request_id for event in events if event.type == "request_info"],
            ["bound-handle"],
        )
        events = await collect(
            restored.run(responses={"bound-handle": {"decision": "rejected"}}, stream=True)
        )
        self.assertEqual(legacy_calls, ["response"])
        self.assertEqual(
            [event.data for event in events if event.type == "output"],
            [{"case_id": "synthetic-case", "decision": "rejected"}],
        )

    async def test_file_checkpoint_resumes_in_a_new_process(self):
        program = """
import asyncio
import json
import os
import sys
from pathlib import Path
from agent_framework import FileCheckpointStorage
from test_native_graph_sdk import build_graph, collect

async def main():
    calls = []
    storage = FileCheckpointStorage(Path(sys.argv[1]))
    workflow = build_graph(storage, calls)
    if sys.argv[2] == "start":
        events = await collect(workflow.run({"case_id": "synthetic-case"}, stream=True))
        request = next(event for event in events if event.type == "request_info")
        result = {
            "checkpoint": workflow.get_last_checkpoint_id(),
            "request": request.request_id,
            "calls": calls,
        }
    else:
        events = await collect(workflow.run(checkpoint_id=sys.argv[3], stream=True))
        requests = [event.request_id for event in events if event.type == "request_info"]
        events = await collect(
            workflow.run(responses={"bound-handle": {"decision": "approved"}}, stream=True)
        )
        result = {
            "requests": requests,
            "calls": calls,
            "outputs": [event.data for event in events if event.type == "output"],
        }
    print(json.dumps({"pid": os.getpid(), **result}))

asyncio.run(main())
"""
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(
            [str(Path(__file__).resolve().parent), env.get("PYTHONPATH", "")]
        )

        def run_child(directory, phase, checkpoint=""):
            result = subprocess.run(
                [sys.executable, "-c", program, directory, phase, checkpoint],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
                env=env,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        with tempfile.TemporaryDirectory() as directory:
            started = await asyncio.to_thread(run_child, directory, "start")
            self.assertEqual(started["calls"], ["triage", "policy", "resolution", "request"])
            self.assertEqual(started["request"], "bound-handle")
            self.assertTrue((Path(directory) / f"{started['checkpoint']}.json").is_file())
            resumed = await asyncio.to_thread(run_child, directory, "resume", started["checkpoint"])
        self.assertNotEqual(started["pid"], resumed["pid"])
        self.assertNotEqual(resumed["pid"], os.getpid())
        self.assertEqual(resumed["requests"], ["bound-handle"])
        self.assertEqual(resumed["calls"], ["response"])
        self.assertEqual(
            resumed["outputs"], [{"case_id": "synthetic-case", "decision": "approved"}]
        )


if __name__ == "__main__":
    unittest.main()
