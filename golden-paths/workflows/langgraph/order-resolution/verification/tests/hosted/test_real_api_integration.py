"""Exercise the actual API fixture from a separate locked dependency environment."""

import asyncio
import json
import os
import subprocess
import sys
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

import httpx
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from order_resolution_langgraph.business import BusinessClient, Caller
from order_resolution_langgraph.graph import ReviewDecision, build_graph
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

        def call(command):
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
                "op": "request", "path": request.url.path,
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
                        continue
                    reviewer = Caller("fresh-reviewer", "review-session", "review-call")
                    resumer = OrderResolutionRuntime(services(reviewer), saver, verified_review, observe=True)
                    result = await resumer.review(decision)
                    self.assertEqual(result["decision"], outcome)
                    final = await asyncio.to_thread(call, {"op": "inspect", "case_id": setup["case_id"]})
                    self.assertEqual(final["effects"], int(outcome == "approved"))
                    self.assertTrue(final["complete"])
        finally:
            if bridge.poll() is None:
                await asyncio.to_thread(call, {"op": "close"})
            bridge.wait(timeout=30)
            bridge.stdin.close()
            bridge.stdout.close()
