"""Exercise the actual API fixture from a separate locked dependency environment."""

import asyncio
import json
import os
import subprocess
import sys
import threading
import unittest
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import httpx
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from order_resolution_langgraph.business import BusinessClient, Caller
from order_resolution_langgraph.graph import ReviewDecision, build_graph
from order_resolution_langgraph.recovery import RecoveryClient, RecoveryWorker
from order_resolution_langgraph.review_lock import review_lock
from order_resolution_langgraph.runtime import OrderResolutionRuntime

_previous_policy = None


def setUpModule():
    global _previous_policy
    if sys.platform == "win32":
        _previous_policy = asyncio.get_event_loop_policy()
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def tearDownModule():
    if _previous_policy is not None:
        asyncio.set_event_loop_policy(_previous_policy)


@unittest.skipUnless(
    all(os.environ.get(key) for key in (
        "PROBE_DATABASE_URL", "LANGGRAPH_API_FIXTURE_ROOT", "LANGGRAPH_API_PYTHON",
    )),
    "isolated PostgreSQL and immutable API fixture required",
)
class RealApiIntegrationTest(unittest.IsolatedAsyncioTestCase):
    def assert_studio_milestones(self, result, *, resumed):
        self.assertFalse(result["more"])
        self.assertEqual(result["coverage"], "since_enabled")
        observed = [
            event for event in result["events"] if event["type"] == "executor.observed"
        ]
        expected = [
            ("start", stage, state)
            for stage in ("triage", "policy", "resolution", "hitl")
            for state in ("started", "succeeded")
        ]
        if resumed:
            expected += [("resume", "hitl", "started"), ("resume", "hitl", "succeeded")]
        self.assertEqual(
            [(event["data"]["phase"], event["data"]["executor_id"], event["data"]["state"])
             for event in observed],
            expected,
        )
        for event in observed:
            self.assertEqual(event["schema_version"], "workflow-event/2")
            data = event["data"]
            self.assertEqual(data["provenance"], "executor_callback")
            UUID(data["invocation_id"])
            UUID(data["executor_instance_id"])
            self.assertIsNotNone(datetime.fromisoformat(data["observed_at"]).utcoffset())
        for started, succeeded in zip(observed[::2], observed[1::2]):
            self.assertEqual(
                started["data"]["executor_instance_id"],
                succeeded["data"]["executor_instance_id"],
            )
            self.assertEqual(started["data"]["invocation_id"], succeeded["data"]["invocation_id"])

    async def test_real_callbacks_and_postgres_checkpoints(self):
        root = Path(os.environ["LANGGRAPH_API_FIXTURE_ROOT"])
        env = {
            **os.environ,
            "LANGGRAPH_TEST_DATABASE_URL": os.environ["PROBE_DATABASE_URL"],
            "PYTHONPATH": str(root / "backend"),
        }
        bridge = subprocess.Popen(
            [os.environ["LANGGRAPH_API_PYTHON"], "-u", str(Path(__file__).parent / "fixtures" / "api_bridge.py")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, env=env,
        )
        bridge_lock = threading.Lock()

        def call(command):
            with bridge_lock:
                bridge.stdin.write(json.dumps(command) + "\n")
                bridge.stdin.flush()
                line = bridge.stdout.readline()
            if not line:
                raise RuntimeError(f"API fixture exited unexpectedly: {bridge.poll()}")
            result = json.loads(line)
            if "error" in result:
                raise RuntimeError(result["error"])
            return result["result"]

        async def send(request):
            result = await asyncio.to_thread(call, {
                "op": "request", "method": request.method, "path": request.url.raw_path.decode(),
                "headers": dict(request.headers), "body": request.content.decode(),
            })
            return httpx.Response(result["status"], text=result["body"], request=request)

        @asynccontextmanager
        async def saver():
            async with AsyncPostgresSaver.from_conn_string(os.environ["PROBE_DATABASE_URL"]) as store:
                await store.setup()
                yield store

        try:
            async with httpx.AsyncClient(transport=httpx.MockTransport(send)) as client:
                for scenario in ("approved", "rejected", "crash"):
                    outcome = "approved" if scenario == "crash" else scenario
                    setup = await asyncio.to_thread(call, {"op": "create"})
                    binding = setup["binding"]
                    credential = SimpleNamespace(
                        get_token=lambda _: asyncio.sleep(0, result=SimpleNamespace(token=setup["token"]))
                    )

                    async def no_summary(*args):
                        raise AssertionError("This case does not request Toolbox summary.")

                    async def verified_review(_):
                        pass  # The fixture seeds verified delegation; real Toolbox is not exercised.

                    def services(caller):
                        return BusinessClient(
                            "https://synthetic.example/api/internal/hosted/v1",
                            "api://00000000-0000-0000-0000-000000000002/.default",
                            credential, caller, client, no_summary,
                        )

                    start_caller = Caller(
                        binding["platform_user_id"], binding["platform_session_id"],
                        binding["platform_call_id"],
                    )
                    starter = OrderResolutionRuntime(services(start_caller), saver, verified_review, observe=True)
                    result = await starter.start(setup["case_id"], binding["conversation_id"])
                    self.assertEqual(result["decision"], "pending")
                    self.assert_studio_milestones(
                        await asyncio.to_thread(call, {
                            "op": "studio_events", "case_id": setup["case_id"],
                        }),
                        resumed=False,
                    )
                    thread_id = await services(start_caller).thread(
                        setup["case_id"], binding["conversation_id"]
                    )
                    authority = await asyncio.to_thread(call, {
                        "op": "authorize", "case_id": setup["case_id"],
                        "conversation_id": binding["conversation_id"], "decision": outcome,
                    })
                    decision = ReviewDecision(
                        case_id=setup["case_id"], conversation_id=binding["conversation_id"],
                        channel="foundry-responses", decision=outcome, **authority,
                    )
                    if scenario == "crash":
                        claimed_token = None
                        worker = subprocess.Popen(
                            [sys.executable, "-u", str(Path(__file__).parent / "fixtures" / "crash_review_probe.py")],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, env=os.environ.copy(),
                        )
                        try:
                            worker.stdin.write(json.dumps({
                                "token": setup["token"], "decision": decision.model_dump(mode="json"),
                            }) + "\n")
                            worker.stdin.flush()
                            while True:
                                line = await asyncio.to_thread(worker.stdout.readline)
                                if not line:
                                    raise RuntimeError(f"Crash probe exited unexpectedly: {worker.poll()}")
                                message = json.loads(line)
                                if message["kind"] == "claim_committed":
                                    break
                                self.assertEqual(message.pop("kind"), "request")
                                response = await asyncio.to_thread(call, {"op": "request", **message})
                                if message["path"].endswith("/review/claim"):
                                    claimed_token = json.loads(response["body"])["continuation_id"]
                                worker.stdin.write(json.dumps(response) + "\n")
                                worker.stdin.flush()
                            worker.kill()
                            worker.wait(timeout=30)
                        finally:
                            if worker.poll() is None:
                                worker.kill()
                                worker.wait(timeout=30)
                            worker.stdin.close()
                            worker.stdout.close()
                        final = await asyncio.to_thread(call, {"op": "inspect", "case_id": setup["case_id"]})
                        self.assertEqual(final["decision"], "approved")
                        self.assertEqual(final["effects"], 0)
                        self.assertFalse(final["complete"])
                        async with saver() as store:
                            snapshot = await build_graph(store).aget_state(
                                {"configurable": {"thread_id": thread_id}}
                            )
                        self.assertEqual(snapshot.next, ("hitl",))
                        self.assertEqual(snapshot.values["case_id"], setup["case_id"])
                        self.assertIsNotNone(claimed_token)
                        self.assertNotIn(claimed_token, repr(snapshot.values))
                        self.assertNotIn(authority["handle"], repr(snapshot.values))
                        reviewer = Caller("fresh-reviewer", "review-session", "review-call")
                        wrong = decision.model_copy(update={"conversation_id": "wrong-conversation"})
                        invalid_runtime = OrderResolutionRuntime(
                            services(reviewer), saver, verified_review, observe=True
                        )
                        async with saver() as store:
                            async with review_lock(store, setup["case_id"]):
                                with self.assertRaises(PermissionError):
                                    await invalid_runtime._resume_claimed(store, thread_id, wrong)
                        final = await asyncio.to_thread(call, {
                            "op": "inspect", "case_id": setup["case_id"],
                        })
                        self.assertEqual(final["effects"], 0)
                        recovery_client = RecoveryClient(
                            "https://synthetic.example/api/internal/hosted/v1",
                            "api://00000000-0000-0000-0000-000000000002/.default",
                            credential, client,
                        )
                        candidates, _ = await recovery_client.list_cases(None)
                        self.assertIn(setup["case_id"], candidates)
                        workers = [
                            RecoveryWorker(recovery_client, saver),
                            RecoveryWorker(recovery_client, saver),
                        ]
                        attempts = await asyncio.gather(
                            *(worker.recover_case(setup["case_id"]) for worker in workers),
                            return_exceptions=True,
                        )
                        self.assertEqual(sum(item is None for item in attempts), 1)
                        final = await asyncio.to_thread(call, {
                            "op": "inspect", "case_id": setup["case_id"],
                        })
                        self.assertTrue(final["complete"])
                        self.assertEqual(final["effects"], 1)
                        self.assertEqual(final["terminal_events"], 1)
                        self.assertEqual(final["decision_events"], 1)
                        self.assert_studio_milestones(
                            await asyncio.to_thread(call, {
                                "op": "studio_events", "case_id": setup["case_id"],
                            }),
                            resumed=True,
                        )
                        continue
                    reviewer = Caller("fresh-reviewer", "review-session", "review-call")
                    resumer = OrderResolutionRuntime(services(reviewer), saver, verified_review, observe=True)
                    result = await resumer.review(decision)
                    self.assertEqual(result["decision"], outcome)
                    final = await asyncio.to_thread(call, {"op": "inspect", "case_id": setup["case_id"]})
                    self.assertEqual(final["effects"], int(outcome == "approved"))
                    self.assertTrue(final["complete"])
                    self.assert_studio_milestones(
                        await asyncio.to_thread(call, {
                            "op": "studio_events", "case_id": setup["case_id"],
                        }),
                        resumed=True,
                    )
        finally:
            if bridge.poll() is None:
                await asyncio.to_thread(call, {"op": "close"})
            bridge.wait(timeout=30)
            bridge.stdin.close()
            bridge.stdout.close()
