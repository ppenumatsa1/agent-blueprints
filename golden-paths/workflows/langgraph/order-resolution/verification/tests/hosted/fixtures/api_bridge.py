"""Test-only subprocess bridge to the immutable FastAPI fixture."""

import json
import os
import sys
from pathlib import Path
from uuid import UUID

output = sys.stdout
sys.stdout = sys.stderr
root = Path(os.environ["LANGGRAPH_API_FIXTURE_ROOT"])
sys.path.insert(0, str(root / "verification" / "tests" / "backend"))

from test_hosted_thread_claim import (  # noqa: E402
    HOSTED_CHANNEL,
    Decision,
    DecisionCommand,
    HostedThreadClaimTests,
)

HostedThreadClaimTests.setUpClass()
fixture = HostedThreadClaimTests(methodName="test_api_thread_requires_workload_and_case_bound_start")
fixture.setUp()
cases = {}
try:
    for line in sys.stdin:
        command = json.loads(line)
        try:
            if command["op"] == "create":
                case, proposal, binding, _ = fixture.create_case()
                cases[str(case.id)] = proposal
                result = {
                    "case_id": str(case.id),
                    "binding": binding,
                    "token": fixture.headers()["Authorization"].removeprefix("Bearer "),
                }
            elif command["op"] == "request":
                response = fixture.client.request(
                    command["method"], command["path"],
                    headers=command["headers"], content=command["body"]
                )
                result = {"status": response.status_code, "body": response.text}
            elif command["op"] == "authorize":
                case_id = UUID(command["case_id"])
                case = fixture.store.get(case_id)
                proposal = cases[str(case_id)]
                decision = Decision(command["decision"])
                fixture.store.bind_hosted_resume_authority(
                    case_id,
                    fixture.reviewer,
                    conversation_id=command["conversation_id"],
                    channel=HOSTED_CHANNEL,
                    decision_command=DecisionCommand(
                        case_id=str(case_id),
                        proposal_version=proposal.proposal_version,
                        action=proposal.action,
                        destination_id=proposal.destination_id,
                        handle=case.request_id,
                        decision=decision,
                        scope="workflow.approve",
                        channel=HOSTED_CHANNEL,
                    ),
                )
                result = {
                    "handle": case.request_id,
                    "proposal_version": proposal.proposal_version,
                    "action": proposal.action,
                    "destination_id": proposal.destination_id,
                }
            elif command["op"] == "inspect":
                case_id = UUID(command["case_id"])
                case = fixture.store.get(case_id)
                with fixture.store.connect() as connection:
                    count = connection.execute(
                        "SELECT count(*) AS total FROM order_resolution_actions WHERE case_id = %s",
                        (case_id,),
                    ).fetchone()["total"]
                    terminal = connection.execute(
                        """SELECT count(*) AS total FROM order_resolution_events
                        WHERE case_id = %s AND event_type = 'case.status'
                        AND body->>'execution_complete' = 'true'""",
                        (case_id,),
                    ).fetchone()["total"]
                    decisions = connection.execute(
                        """SELECT count(*) AS total FROM order_resolution_events
                        WHERE case_id = %s AND event_type = 'decision.recorded'""",
                        (case_id,),
                    ).fetchone()["total"]
                decision = fixture.store.get_decision(case_id)
                result = {
                    "status": case.status,
                    "complete": case.execution_complete,
                    "effects": count,
                    "terminal_events": terminal,
                    "decision_events": decisions,
                    "decision": decision.decision.value if decision else None,
                }
            elif command["op"] == "studio_events":
                events, more, coverage = fixture.store.list_workflow_events(
                    fixture.owner, UUID(command["case_id"]), 0, 100, schema_version=2
                )
                result = {
                    "events": [event.model_dump(mode="json") for event in events],
                    "more": more,
                    "coverage": coverage,
                }
            elif command["op"] == "close":
                print(json.dumps({"result": {}}), file=output, flush=True)
                break
            else:
                raise ValueError("Unknown fixture operation.")
            print(json.dumps({"result": result}), file=output, flush=True)
        except Exception as exc:
            print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}), file=output, flush=True)
finally:
    fixture.doCleanups()
    HostedThreadClaimTests.doClassCleanups()
