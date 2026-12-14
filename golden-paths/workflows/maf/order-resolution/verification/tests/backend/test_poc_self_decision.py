import asyncio
import hashlib
import json
import os
import shutil
import subprocess
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.errors import InsufficientPrivilege

from app.domain.errors import AccessDenied, ActionError, Conflict
from app.domain.models import Principal
from app.domain.policy import CaseAccessPolicy
from app.order_resolution.action import RecordOrderResolutionAction
from app.order_resolution.durability import Decision, DecisionCommand
from app.order_resolution.migrations import upgrade
from app.order_resolution.persistence import HOSTED_CHANNEL, OrderResolutionStore
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.service import OrderResolutionService


TENANT = str(uuid4())
OPERATOR = str(uuid4())
IDENTITY = str(uuid4())
ACTOR = Principal(
    TENANT,
    OPERATOR,
    frozenset({"workflow.read", "workflow.write", "workflow.approve"}),
    frozenset({"Acceptance.Operator", "Workflow.Approver"}),
)
PAYLOAD = {
    "order": {
        "id": "ORDER-POC-FIXTURE",
        "amount": "185.00",
        "currency": "USD",
        "issue": "late_delivery",
        "delay_days": 5,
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


class PocHostedGraphStore:
    hosted = True

    def __init__(self, store, conversation):
        self.store = store
        self.conversation = conversation

    def get(self, case_id):
        return self.store.get(case_id)

    def get_current_proposal(self, case_id):
        return self.store.get_current_proposal(case_id)

    def commit_resolution(self, case_id, candidate, *, hosted):
        if hosted is not True:
            raise PermissionError("The hosted owner binding is required.")
        return self.store.commit_resolution(
            case_id,
            candidate,
            hosted=True,
            conversation_id=self.conversation,
            channel=HOSTED_CHANNEL,
        )

    def prepare_workflow_approval(self, case_id, request_id):
        self.store.prepare_hosted_approval(case_id, request_id, channel=HOSTED_CHANNEL)

    def apply_automatic(self, case_id, action):
        raise AssertionError("A self-review must never apply automatically.")

    def apply_once(self, case_id, approved, action):
        self.store.apply_once(case_id, approved, action)
        self.store.finish_hosted(case_id)


class PocDatabaseBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = os.environ.get("MAF_TEST_DATABASE_URL")
        if not source:
            raise RuntimeError("The POC boundary tests require isolated MAF_TEST_DATABASE_URL.")
        cls.fixture_cluster = source
        name = f"ors_poc_{uuid4().hex}"
        runtime = f"{name}_api"
        owner = f"{name}_owner"
        password = uuid4().hex
        cls.admin_dsn = make_conninfo(source, dbname=name, user=owner, password=password)
        cls.runtime_dsn = make_conninfo(source, dbname=name, user=runtime, password=password)
        with psycopg.connect(source, autocommit=True) as connection:
            if not connection.execute(
                "SELECT rolsuper FROM pg_roles WHERE rolname = current_user"
            ).fetchone()[0]:
                raise unittest.SkipTest(
                    "The disposable Azure role-mapping fixture needs a superuser."
                )
            for role, label in (
                (runtime, f"aadauth,oid={IDENTITY},type=service"),
                (owner, f"aadauth,oid={OPERATOR},type=user,admin"),
            ):
                connection.execute(
                    sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                        sql.Identifier(role), sql.Literal(password)
                    )
                )
                cls.addClassCleanup(
                    cls.execute_admin, source, sql.SQL("DROP ROLE {}").format(sql.Identifier(role))
                )
                # Only disposable fixture roles receive labels; no provider extension is loaded.
                connection.execute(
                    """
                    INSERT INTO pg_catalog.pg_shseclabel (objoid, classoid, provider, label)
                    SELECT oid, 'pg_catalog.pg_authid'::regclass, 'pgaadauth', %s
                    FROM pg_catalog.pg_roles WHERE rolname = %s
                    """,
                    (label, role),
                )
            connection.execute(
                sql.SQL("CREATE DATABASE {} OWNER {}").format(
                    sql.Identifier(name), sql.Identifier(owner)
                )
            )
            cls.addClassCleanup(
                cls.execute_admin,
                source,
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)),
            )
        upgrade(cls.admin_dsn)
        with psycopg.connect(cls.admin_dsn, autocommit=True) as connection:
            connection.execute(
                sql.SQL(
                    "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}"
                ).format(sql.Identifier(runtime))
            )
            connection.execute(
                sql.SQL("GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {}").format(
                    sql.Identifier(runtime)
                )
            )
            installer = (
                Path(__file__).resolve().parents[3] / "backend" / "poc" / "self-decision.sql"
            ).read_text(encoding="utf-8")
            for variable, value in {
                "database_host": psycopg.conninfo.conninfo_to_dict(source)["host"],
                "runtime_role": runtime,
                "tenant_id": TENANT,
                "identity_oid": IDENTITY,
                "operator_oid": OPERATOR,
            }.items():
                installer = installer.replace(f":'{variable}'", sql.Literal(value).as_string())
                installer = installer.replace(f':"{variable}"', sql.Identifier(value).as_string())
            connection.execute(installer.replace(r"\set ON_ERROR_STOP on", ""))

    @staticmethod
    def execute_admin(dsn, statement):
        with psycopg.connect(dsn, autocommit=True) as connection:
            connection.execute(statement)

    def setUp(self):
        self.store = OrderResolutionStore(self.runtime_dsn)
        self.addCleanup(self.store.close)
        self.store.poc_enabled = True
        self.host = Mock(start=AsyncMock())
        self.service = OrderResolutionService(
            self.store,
            self.host,
            OrderResolutionRules(),
            CaseAccessPolicy(),
            hosted_mode=True,
        )

    def submit(self, actor=ACTOR):
        return asyncio.run(self.service.submit(actor, actor.subject, PAYLOAD, uuid4().hex))

    def pending(self, outcome: Decision):
        case = self.submit()
        conversation = f"conversation:{case.id}"
        handle = f"case:{case.id}:approval:v1"
        self.store.bind_hosted_principal(
            case.id,
            ACTOR,
            conversation_id=conversation,
            principal_kind="owner",
        )
        self.store.commit_resolution(
            case.id,
            case.payload,
            hosted=True,
            conversation_id=conversation,
            channel=HOSTED_CHANNEL,
        )
        proposal = self.store.prepare_hosted_approval(case.id, handle, channel=HOSTED_CHANNEL)
        command = DecisionCommand(
            str(case.id),
            proposal.proposal_version,
            proposal.action,
            proposal.destination_id,
            handle,
            outcome,
            "workflow.approve",
            HOSTED_CHANNEL,
        )
        return case, command, conversation

    def grant(self, case_id, command, *, decision=None, expire=False):
        digest = hashlib.sha256(command.handle.encode()).hexdigest()
        with psycopg.connect(self.admin_dsn) as connection:
            result = connection.execute(
                "SELECT ors_poc.issue_grant(%s, %s, %s, %s, %s, %s, %s)",
                (
                    case_id,
                    command.proposal_version,
                    digest,
                    command.action,
                    command.destination_id,
                    (decision or command.decision).value,
                    connection.info.host,
                ),
            ).fetchone()
            if expire:
                connection.execute(
                    "UPDATE ors_poc.grant_record SET expires_at = now() WHERE case_id = %s",
                    (case_id,),
                )
            return result == (True,)

    def bind(self, case, command, conversation, actor=ACTOR):
        self.store.bind_hosted_resume_authority(
            case.id,
            actor,
            conversation_id=conversation,
            channel=HOSTED_CHANNEL,
            decision_command=command,
        )

    def record(self, case, command):
        return self.service.record_bound_decision(
            ACTOR,
            case.id,
            command.decision.value,
            proposal_version=command.proposal_version,
            action=command.action,
            destination_id=command.destination_id,
            handle=command.handle,
            channel=command.channel,
            hosted_callback=True,
        )

    def audit(self, case):
        with psycopg.connect(self.admin_dsn) as connection:
            return connection.execute(
                """
                SELECT operator_oid::text, decision FROM ors_poc.decision_audit WHERE case_id = %s
            """,
                (case.id,),
            ).fetchall()

    def test_exact_grants_approve_or_reject_and_audit_once(self):
        for outcome in (Decision.APPROVED, Decision.REJECTED):
            with self.subTest(outcome=outcome):
                case, command, conversation = self.pending(outcome)
                with self.assertRaises(AccessDenied):
                    self.bind(case, command, conversation)
                self.assertTrue(self.grant(case.id, command))
                self.assertTrue(self.grant(case.id, command))
                self.bind(case, command, conversation)
                self.assertEqual(self.record(case, command), self.record(case, command))
                action = RecordOrderResolutionAction().bind(self.store)
                self.store.apply_once(case.id, outcome is Decision.APPROVED, action)
                self.store.apply_once(case.id, outcome is Decision.APPROVED, action)
                self.store.finish_hosted(case.id)
                self.assertEqual(self.audit(case), [(OPERATOR, outcome.value)])
                self.assertEqual(
                    self.store.get(case.id).status,
                    "completed" if outcome is Decision.APPROVED else "rejected",
                )
                self.assertEqual(
                    self.store.acceptance_snapshot(case.id)["counts"]["effects"],
                    int(outcome is Decision.APPROVED),
                )

    def test_native_hosted_graph_preserves_protected_self_decision(self):
        from agent_framework import InMemoryCheckpointStorage

        from app.order_resolution.workflow import (
            OrderResolutionDecision,
            build_order_resolution_workflow,
        )

        async def run(outcome, case):
            original_payload = case.payload
            conversation = f"conversation:{case.id}"
            handle = f"case:{case.id}:approval:v1"
            self.store.bind_hosted_principal(
                case.id, ACTOR, conversation_id=conversation, principal_kind="owner"
            )
            workflow = build_order_resolution_workflow(
                PocHostedGraphStore(self.store, conversation),
                RecordOrderResolutionAction().bind(self.store),
                InMemoryCheckpointStorage(),
            )
            events = [
                event
                async for event in workflow.run(
                    {
                        "case_id": str(case.id),
                        "conversation_id": conversation,
                        "request_id": handle,
                    },
                    stream=True,
                )
            ]
            self.assertEqual(
                [event.executor_id for event in events if event.type == "executor_invoked"],
                ["triage", "policy", "resolution", "hitl"],
            )
            self.assertEqual(
                [event.request_id for event in events if event.type == "request_info"],
                [handle],
            )
            self.assertEqual(self.store.get(case.id).payload, original_payload)
            self.assertEqual(self.store.acceptance_snapshot(case.id)["counts"]["effects"], 0)
            proposal = self.store.get_current_proposal(str(case.id))
            command = DecisionCommand(
                str(case.id),
                proposal.proposal_version,
                proposal.action,
                proposal.destination_id,
                handle,
                outcome,
                "workflow.approve",
                HOSTED_CHANNEL,
            )
            with self.assertRaises(AccessDenied):
                self.bind(case, command, conversation)
            self.assertEqual(self.audit(case), [])
            self.assertTrue(self.grant(case.id, command))
            self.bind(case, command, conversation)
            self.record(case, command)
            response = OrderResolutionDecision(
                case_id=case.id,
                proposal_version=proposal.proposal_version,
                action=proposal.action,
                destination_id=proposal.destination_id,
                handle=handle,
                channel=HOSTED_CHANNEL,
                decision=outcome.value,
                conversation_id=conversation,
            )
            resumed = [
                event async for event in workflow.run(responses={handle: response}, stream=True)
            ]
            self.assertEqual(
                [event.executor_id for event in resumed if event.type == "executor_invoked"],
                ["hitl"],
            )
            self.assertEqual(self.audit(case), [(OPERATOR, outcome.value)])
            self.assertTrue(self.store.get(case.id).execution_complete)
            self.assertEqual(
                self.store.acceptance_snapshot(case.id)["counts"]["effects"],
                int(outcome is Decision.APPROVED),
            )

        for outcome in (Decision.APPROVED, Decision.REJECTED):
            with self.subTest(outcome=outcome):
                asyncio.run(run(outcome, self.submit()))

    def test_poc_native_checkpoint_recovers_after_decision_in_new_processes(self):
        from agent_framework import FileCheckpointStorage

        from app.order_resolution.workflow import (
            OrderResolutionDecision,
            build_order_resolution_workflow,
        )

        case = self.submit()
        conversation = f"conversation:{case.id}"
        handle = f"case:{case.id}:approval:v1"
        directory = Path.cwd() / ".venv-tmp" / f"poc-graph-{uuid4().hex}"
        directory.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, directory)
        self.store.bind_hosted_principal(
            case.id, ACTOR, conversation_id=conversation, principal_kind="owner"
        )

        async def start():
            storage = FileCheckpointStorage(
                directory,
                allowed_checkpoint_types=["app.order_resolution.workflow:OrderResolutionDecision"],
            )
            workflow = build_order_resolution_workflow(
                PocHostedGraphStore(self.store, conversation),
                RecordOrderResolutionAction().bind(self.store),
                storage,
            )
            events = [
                event
                async for event in workflow.run(
                    {
                        "case_id": str(case.id),
                        "conversation_id": conversation,
                        "request_id": handle,
                    },
                    stream=True,
                )
            ]
            self.assertEqual(
                [event.request_id for event in events if event.type == "request_info"],
                [handle],
            )
            checkpoint_id = workflow.get_last_checkpoint_id()
            self.assertIsNotNone(checkpoint_id)
            checkpoint = await storage.load(checkpoint_id)
            self.assertEqual(set(checkpoint.pending_request_info_events), {handle})
            return checkpoint_id

        checkpoint_id = asyncio.run(start())
        self.assertIsNotNone(checkpoint_id)
        proposal = self.store.get_current_proposal(str(case.id))
        command = DecisionCommand(
            str(case.id),
            proposal.proposal_version,
            proposal.action,
            proposal.destination_id,
            handle,
            Decision.APPROVED,
            "workflow.approve",
            HOSTED_CHANNEL,
        )
        with self.assertRaises(AccessDenied):
            self.bind(case, command, conversation)
        self.assertEqual(self.audit(case), [])
        counts = self.store.acceptance_snapshot(case.id)["counts"]
        self.assertEqual((counts["approved"], counts["claims"], counts["effects"]), (0, 0, 0))
        self.assertTrue(self.grant(case.id, command))
        self.bind(case, command, conversation)
        response = OrderResolutionDecision(
            case_id=case.id,
            proposal_version=proposal.proposal_version,
            action=proposal.action,
            destination_id=proposal.destination_id,
            handle=handle,
            channel=HOSTED_CHANNEL,
            decision="approved",
            conversation_id=conversation,
        )
        program = """
import asyncio
import json
import os
import sys
from pathlib import Path

import app
root = Path.cwd()
app.__path__[:0] = [
    str(root / "profiles/order-resolution/overlay/backend/app"),
    str(root / "profiles/order-resolution/backend/app"),
]
import app.api
app.api.__path__[:0] = [
    str(root / "profiles/order-resolution/overlay/backend/app/api"),
    str(root / "profiles/order-resolution/backend/app/api"),
]
import app.order_resolution
app.order_resolution.__path__.append(
    str(root / "profiles/order-resolution/backend/app/order_resolution")
)

from agent_framework import FileCheckpointStorage
from app.domain.models import Principal
from app.domain.policy import CaseAccessPolicy
from app.order_resolution.action import RecordOrderResolutionAction
from app.order_resolution.persistence import OrderResolutionStore
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.service import OrderResolutionService
from app.order_resolution.workflow import OrderResolutionDecision, build_order_resolution_workflow
from test_poc_self_decision import PocHostedGraphStore

async def main():
    values = json.load(sys.stdin)
    store = OrderResolutionStore(os.environ["POC_RUNTIME_DSN"])
    store.poc_enabled = True
    try:
        response = OrderResolutionDecision.model_validate(values["response"])
        if values["mode"] == "commit_and_crash":
            actor = Principal(
                values["tenant"],
                values["operator"],
                frozenset({"workflow.read", "workflow.write", "workflow.approve"}),
                frozenset({"Acceptance.Operator", "Workflow.Approver"}),
            )
            service = OrderResolutionService(
                store, None, OrderResolutionRules(), CaseAccessPolicy(), hosted_mode=True
            )
            service.record_bound_decision(
                actor,
                response.case_id,
                response.decision,
                proposal_version=response.proposal_version,
                action=response.action,
                destination_id=response.destination_id,
                handle=response.handle,
                channel=response.channel,
                hosted_callback=True,
            )
            print(json.dumps({"pid": os.getpid()}), flush=True)
            os._exit(73)
        workflow = build_order_resolution_workflow(
            PocHostedGraphStore(store, values["conversation"]),
            RecordOrderResolutionAction().bind(store),
            FileCheckpointStorage(
                Path(values["directory"]),
                allowed_checkpoint_types=["app.order_resolution.workflow:OrderResolutionDecision"],
            ),
        )
        restored = [
            event async for event in workflow.run(
                checkpoint_id=values["checkpoint_id"], stream=True
            )
        ]
        requests = [event.request_id for event in restored if event.type == "request_info"]
        resumed = [
            event async for event in workflow.run(
                responses={response.handle: response}, stream=True
            )
        ]
        print(json.dumps({
            "pid": os.getpid(),
            "requests_match": requests == [response.handle],
            "restore_executors": [
                event.executor_id for event in restored if event.type == "executor_invoked"
            ],
            "executors": [
                event.executor_id for event in resumed if event.type == "executor_invoked"
            ],
            "outputs": [event.data for event in resumed if event.type == "output"],
        }))
    finally:
        store.close()

asyncio.run(main())
"""
        child_env = os.environ.copy()
        child_env.pop("MAF_TEST_DATABASE_URL", None)
        child_env["PYTHONPATH"] = os.pathsep.join(
            (str(Path(__file__).resolve().parent), child_env.get("PYTHONPATH", ""))
        )
        child_env["POC_RUNTIME_DSN"] = self.runtime_dsn
        child_env["PYTHONDONTWRITEBYTECODE"] = "1"
        data = {
            "checkpoint_id": checkpoint_id,
            "conversation": conversation,
            "directory": str(directory),
            "response": response.model_dump(mode="json"),
            "tenant": TENANT,
            "operator": OPERATOR,
            "mode": "commit_and_crash",
        }
        crashed = subprocess.run(
            [sys.executable, "-c", program],
            input=json.dumps(data),
            text=True,
            capture_output=True,
            check=False,
            timeout=60,
            env=child_env,
        )
        self.assertEqual(crashed.returncode, 73, crashed.stderr)
        crashed_pid = json.loads(crashed.stdout)["pid"]
        self.assertNotEqual(crashed_pid, os.getpid())
        self.assertEqual(self.audit(case), [(OPERATOR, "approved")])
        self.assertEqual(self.store.get(case.id).status, "approved")
        counts = self.store.acceptance_snapshot(case.id)["counts"]
        self.assertEqual((counts["approved"], counts["claims"], counts["effects"]), (1, 0, 0))
        data["mode"] = "resume"
        processes = []
        for _ in range(2):
            process = subprocess.run(
                [sys.executable, "-c", program],
                input=json.dumps(data),
                text=True,
                capture_output=True,
                check=False,
                timeout=60,
                env=child_env,
            )
            self.assertEqual(process.returncode, 0, process.stderr)
            result = json.loads(process.stdout)
            processes.append(result["pid"])
            self.assertNotEqual(result["pid"], os.getpid())
            self.assertNotEqual(result["pid"], crashed_pid)
            self.assertTrue(result["requests_match"])
            self.assertEqual(result["restore_executors"], [])
            self.assertEqual(result["executors"], ["hitl"])
            self.assertEqual(result["outputs"], [{"case_id": str(case.id), "decision": "approved"}])
            self.assertEqual(self.audit(case), [(OPERATOR, "approved")])
            self.assertTrue(self.store.get(case.id).execution_complete)
            snapshot = self.store.acceptance_snapshot(case.id)
            counts = snapshot["counts"]
            self.assertEqual(
                (counts["approved"], counts["claims"], counts["effects"], counts["terminal"]),
                (1, 1, 1, 1),
            )
            self.assertEqual(len(snapshot["verified_actions"]), 1)
        self.assertNotEqual(*processes)

    def test_disabled_wrong_identity_expired_or_wrong_outcome_do_not_audit(self):
        impostor = Principal(TENANT, str(uuid4()), ACTOR.scopes, ACTOR.roles)
        self.store.poc_enabled = False
        with self.assertRaises(AccessDenied):
            self.submit()
        self.store.poc_enabled = True
        with self.assertRaises(AccessDenied):
            self.submit(impostor)
        with self.assertRaises(AccessDenied):
            self.submit(replace(ACTOR, tenant_id=str(uuid4())))
        with self.assertRaises(AccessDenied):
            self.submit(replace(ACTOR, roles=frozenset({"Workflow.Approver"})))
        case, command, conversation = self.pending(Decision.APPROVED)
        self.assertTrue(self.grant(case.id, command, decision=Decision.REJECTED))
        self.assertFalse(self.grant(case.id, command))
        with self.assertRaises(AccessDenied):
            self.bind(case, command, conversation)
        expired, command, conversation = self.pending(Decision.APPROVED)
        self.assertTrue(self.grant(expired.id, command, expire=True))
        with self.assertRaises(AccessDenied):
            self.bind(expired, command, conversation)
        self.assertEqual(self.audit(case), [])
        self.assertEqual(self.audit(expired), [])

    def test_runtime_cannot_change_granted_payload_or_write_protected_records(self):
        case, command, conversation = self.pending(Decision.APPROVED)
        self.assertTrue(self.grant(case.id, command))
        for statement in (
            "DELETE FROM ors_poc.grant_record WHERE case_id = %s",
            "DELETE FROM ors_poc.decision_audit WHERE case_id = %s",
            "SELECT ors_poc.issue_grant(%s, 1, 'a', 'a', 'a', 'approved', 'other-host')",
            "UPDATE public.wf_cases SET payload = '{}'::jsonb WHERE id = %s",
            "UPDATE public.order_resolution_proposals SET is_current = false WHERE case_id = %s",
        ):
            with (
                self.subTest(statement=statement),
                self.assertRaises(InsufficientPrivilege),
            ):
                with self.store.connect() as connection:
                    connection.execute(statement, (case.id,))
        self.bind(case, command, conversation)
        self.assertEqual(self.audit(case), [])

    def test_decision_and_audit_roll_back_together_on_failed_projection(self):
        case, command, conversation = self.pending(Decision.APPROVED)
        self.assertFalse(self.grant(case.id, replace(command, handle="different-request")))
        self.assertTrue(self.grant(case.id, command))
        with self.assertRaises(AccessDenied):
            self.bind(case, replace(command, handle="different-request"), conversation)
        self.bind(case, command, conversation)
        with psycopg.connect(self.admin_dsn) as connection:
            connection.execute(
                "INSERT INTO public.wf_decisions (case_id, decision, actor_id) "
                "VALUES (%s, 'rejected', %s)",
                (case.id, OPERATOR),
            )
        with self.assertRaises(Conflict):
            self.record(case, command)
        self.assertIsNone(self.store.get_decision(case.id))
        self.assertEqual(self.audit(case), [])

    def test_grant_does_not_authorize_if_runtime_can_write_its_audit(self):
        with psycopg.connect(self.admin_dsn) as connection:
            runtime = sql.Identifier(psycopg.conninfo.conninfo_to_dict(self.runtime_dsn)["user"])
            connection.execute(
                sql.SQL("GRANT INSERT ON ors_poc.decision_audit TO {}").format(runtime)
            )
        try:
            with self.assertRaises(AccessDenied):
                self.submit()
        finally:
            with psycopg.connect(self.admin_dsn) as connection:
                connection.execute(
                    sql.SQL("REVOKE INSERT ON ors_poc.decision_audit FROM {}").format(runtime)
                )

    def test_existing_approval_without_protected_audit_cannot_apply(self):
        case, command, conversation = self.pending(Decision.APPROVED)
        self.assertTrue(self.grant(case.id, command))
        self.bind(case, command, conversation)
        self.record(case, command)
        with psycopg.connect(self.admin_dsn) as owner:
            owner.execute("DELETE FROM ors_poc.decision_audit WHERE case_id = %s", (case.id,))
        self.assertEqual(self.store.get(case.id).status, "approved")
        with self.assertRaises(ActionError):
            self.store.apply_once(case.id, True, RecordOrderResolutionAction().bind(self.store))
        self.assertEqual(self.store.acceptance_snapshot(case.id)["counts"]["effects"], 0)

    def test_role_rebound_to_a_different_entra_identity_is_denied(self):
        runtime = psycopg.conninfo.conninfo_to_dict(self.runtime_dsn)["user"]
        update_label = """
            UPDATE pg_catalog.pg_shseclabel AS mapping SET label = %s
            FROM pg_catalog.pg_roles AS r
            WHERE mapping.objoid = r.oid AND r.rolname = %s
                AND mapping.provider = 'pgaadauth'
                AND mapping.classoid = 'pg_catalog.pg_authid'::regclass
        """
        with psycopg.connect(self.fixture_cluster, autocommit=True) as connection:
            connection.execute(update_label, (f"aadauth,oid={uuid4()},type=service", runtime))
            try:
                with self.assertRaises(AccessDenied):
                    self.submit()
            finally:
                connection.execute(update_label, (f"aadauth,oid={IDENTITY},type=service", runtime))
