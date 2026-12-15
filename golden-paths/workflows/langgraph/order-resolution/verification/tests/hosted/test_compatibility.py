"""Exercise the actual Responses adapter and PostgreSQL saver in separate processes."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from uuid import uuid4

import httpx


class CompatibilityTest(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("PROBE_DATABASE_URL"), "PROBE_DATABASE_URL is required")
    def test_interrupted_thread_survives_restart_and_caller_changes(self):
        thread_id = str(uuid4())
        with tempfile.TemporaryDirectory(prefix="langgraph-responses-probe-") as directory:
            env = dict(os.environ)
            env["PROBE_THREAD_ID"] = thread_id
            env["AGENTSERVER_STATE_ROOT"] = directory

            def turn(command, caller, *, invalid=False):
                with socket.socket() as sock:
                    sock.bind(("127.0.0.1", 0))
                    port = sock.getsockname()[1]
                process = subprocess.Popen(
                    [sys.executable, str(Path(__file__).with_name("compatibility_host.py")), str(port)],
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                try:
                    base = f"http://127.0.0.1:{port}"
                    with httpx.Client(timeout=60) as client:
                        for _ in range(120):
                            if process.poll() is not None:
                                self.fail("Synthetic Responses host exited before readiness")
                            try:
                                if client.get(base + "/readiness", timeout=1).status_code == 200:
                                    break
                            except httpx.TransportError:
                                pass
                            time.sleep(0.5)
                        else:
                            self.fail("Synthetic Responses host did not become ready")
                        response = client.post(
                            base + "/responses",
                            headers={
                                "x-agent-user-id": caller,
                                "x-agent-session-id": f"session-{caller}",
                                "x-agent-foundry-call-id": f"call-{caller}",
                            },
                            json={"input": json.dumps(command), "stream": False, "store": False},
                        )
                        if invalid:
                            self.assertGreaterEqual(response.status_code, 400)
                            return None
                        response.raise_for_status()
                        body = response.json()
                        self.assertEqual(body["status"], "completed")
                        return json.loads(body["output"][0]["content"][0]["text"])
                finally:
                    process.terminate()
                    try:
                        process.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=15)

            start = {"case_id": "synthetic-case", "operation": "start"}
            self.assertEqual(
                turn(start, "submitter"),
                {"results": [], "paused": True, "caller": "submitter"},
            )
            turn(
                {
                    "case_id": "synthetic-case",
                    "operation": "review",
                    "decision": {"decision": "invalid"},
                },
                "invalid-reviewer",
                invalid=True,
            )
            for decision, caller, expected in (
                ("approved", "approver", {"results": ["approved"], "paused": True}),
                ("rejected", "reviewer", {"results": ["approved", "rejected"], "paused": False}),
            ):
                command = {
                    "case_id": "synthetic-case",
                    "operation": "review",
                    "decision": {"decision": decision},
                }
                self.assertEqual(turn(command, caller), {**expected, "caller": caller})


if __name__ == "__main__":
    unittest.main()
