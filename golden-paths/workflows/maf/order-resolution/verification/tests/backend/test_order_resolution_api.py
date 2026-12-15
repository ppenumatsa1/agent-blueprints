import asyncio
import hashlib
import importlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import psycopg
from agent_framework import FileCheckpointStorage, WorkflowCheckpoint, WorkflowEvent
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.rows import dict_row

from app.composition import create_app
from app.config import Settings
from app.infrastructure.identity import EntraIdentity
from app.domain.errors import AccessDenied, ActionError, CheckpointError, Conflict, NotFound
from app.domain.models import Principal
from app.order_resolution import demo_data, seed_demo_data
from app.order_resolution.action import RecordOrderResolutionAction
from app.order_resolution.application import build_application
from app.order_resolution.approval_policy import DELEGATED_APPROVAL_PREFIX
from app.order_resolution.checkpoint_codec import encode_checkpoint
from app.order_resolution.durability import (
    Actor,
    Decision,
    DecisionCommand,
    record_decision,
)
from app.order_resolution.effects import EffectIdentity
from app.order_resolution.host import OrderResolutionWorkflowHost
from app.order_resolution.hosted_authority import PostgresHostedAuthorityBindings
from app.order_resolution.migrations import (
    OrderResolutionSchemaError,
    upgrade,
    upgrade_checkpoints,
    validate_connection,
)
from app.order_resolution.persistence import (
    HOSTED_CHANNEL,
    OrderResolutionStore,
    PostgresSyntheticDestination,
)
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.service import OrderResolutionService
from app.order_resolution.workflow import (
    POLICY_FAILURE_OUTPUT_STATE,
    OrderResolutionDecision,
    build_order_resolution_workflow,
)
from app.workflows.workflow import WORKFLOW_NAME
from tests.backend.test_security import API, OWNER, REVIEWER, TENANT, TokenFixture, scoped_url

HOSTED_SERVICE = "60000000-0000-4000-8000-000000000006"
HOSTED_SERVICE_ROLE = "Hosted.Workflow.Invoke"


def payload(order_id: str, amount: str, delay_days: int, evidence: list[dict]) -> dict:
    return {
        "order": {
            "id": order_id,
            "amount": amount,
            "currency": "USD",
            "issue": "late_delivery",
            "delay_days": delay_days,
        },
        "policy_evidence": evidence,
    }


def late_policy() -> dict:
    return {
        "policy": "POLICY-LATE@1",
        "current": True,
        "applicable": True,
        "digest_valid": True,
    }


def pending_hosted_response(
    case_id: UUID, conversation_id: str, response_id: str, wire_call_id: str
) -> dict:
    return {
        "id": response_id,
        "status": "completed",
        "error": None,
        "conversation": {"id": conversation_id},
        "metadata": {"operation_id": f"case:{case_id}:start"},
        "output": [
            {
                "type": "function_call",
                "name": "request_info",
                "call_id": wire_call_id,
                "arguments": json.dumps(
                    {
                        "request_id": wire_call_id,
                        "request": {
                            "case_id": str(case_id),
                            "conversation_id": conversation_id,
                        },
                    }
                ),
            }
        ],
    }


class OrderResolutionApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = os.environ.get("MAF_TEST_DATABASE_URL")
        if not cls.dsn:
            raise RuntimeError(
                "MAF_TEST_DATABASE_URL must point to an isolated PostgreSQL test database."
            )
        cls.tokens = TokenFixture()

    def setUp(self):
        self.schema = "order_resolution_" + uuid4().hex
        with psycopg.connect(self.dsn, autocommit=True) as connection:
            connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(self.schema)))
        self.addCleanup(self._drop_schema)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(
            TENANT,
            API,
            scoped_url(self.dsn, self.schema),
            Path(self.temp.name) / "checkpoints",
            hosted_service_principal_id=HOSTED_SERVICE,
            hosted_service_app_role=HOSTED_SERVICE_ROLE,
        )
        upgrade(self.settings.database_url)
        self.store = OrderResolutionStore(self.settings.database_url)
        self.identity = EntraIdentity(self.settings, self.tokens.client())
        self.owner_token = self.tokens.token(subject=OWNER)
        self.reviewer_token = self.tokens.token(
            subject=REVIEWER,
            scopes="workflow.read workflow.approve",
            roles=["Workflow.Approver"],
        )
        self.service_token = self.tokens.token(
            subject=HOSTED_SERVICE,
            scopes=None,
            roles=[HOSTED_SERVICE_ROLE],
        )

    def _drop_schema(self):
        with psycopg.connect(self.dsn, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(self.schema))
            )

    def client(self):
        return TestClient(
            create_app(
                self.settings,
                build_application(),
                store=self.store,
                identity=self.identity,
            )
        )

    def canonical_writer(self) -> OrderResolutionStore:
        grants_path = (
            Path(__file__).resolve().parents[3] / "deployment" / "azure" / "database-grants.sql"
        )
        # Skip the psql directive and apply the deployment grants to the isolated schema.
        grants = grants_path.read_text(encoding="utf-8").split("\n", 1)[1]
        writer, reader = f"{self.schema}_writer", f"{self.schema}_reader"

        def drop_roles():
            with psycopg.connect(self.dsn) as connection:
                roles = sql.SQL(", ").join(map(sql.Identifier, (writer, reader)))
                connection.execute(sql.SQL("DROP OWNED BY {}").format(roles))
                connection.execute(sql.SQL("DROP ROLE {}").format(roles))

        with psycopg.connect(self.settings.database_url) as connection:
            connection.execute(sql.SQL("CREATE ROLE {}").format(sql.Identifier(writer)))
            connection.execute(sql.SQL("CREATE ROLE {} LOGIN").format(sql.Identifier(reader)))
        self.addCleanup(drop_roles)
        with psycopg.connect(self.settings.database_url, autocommit=True) as connection:
            schema = sql.Identifier(self.schema).as_string(connection)
            grants = grants.replace("public.", f"{schema}.").replace(
                "SCHEMA public", f"SCHEMA {schema}"
            )
            grants = grants.replace("'public'", sql.Literal(self.schema).as_string(connection))
            for name, value in (("writer_role", writer), ("reader_role", reader)):
                grants = grants.replace(f":'{name}'", sql.Literal(value).as_string(connection))
                grants = grants.replace(f':"{name}"', sql.Identifier(value).as_string(connection))
            database = sql.Identifier(connection.info.dbname).as_string(connection)
            connection.execute(grants.replace(':"database_name"', database))

        dsn = psycopg.conninfo.make_conninfo(
            self.settings.database_url, options=f"-csearch_path={self.schema} -crole={writer}"
        )
        return OrderResolutionStore(dsn)

    def test_hosted_start_claim_migration_is_required_and_idempotent(self):
        upgrade(self.settings.database_url)
        with self.store.connect() as connection:
            connection.execute(
                "ALTER TABLE order_resolution_hosted_operations DROP COLUMN first_request_id"
            )
            with self.assertRaisesRegex(OrderResolutionSchemaError, "start claim migration"):
                validate_connection(connection)
        upgrade(self.settings.database_url)
        with self.store.connect() as connection:
            validate_connection(connection)
            connection.execute(
                """
                ALTER TABLE order_resolution_hosted_operations
                ALTER COLUMN first_request_id TYPE text USING first_request_id::text
                """
            )
            with self.assertRaisesRegex(OrderResolutionSchemaError, "start claim migration"):
                validate_connection(connection)

    def test_api_bridge_imports_canonical_sources(self):
        from order_resolution_hosted import bridge, client, credentials

        package_root = (
            Path(__file__).resolve().parents[3] / "hosted-agent/src/order_resolution_hosted"
        ).resolve()
        for module in (bridge, client, credentials):
            with self.subTest(module=module.__name__):
                self.assertEqual(Path(module.__file__).resolve().parent, package_root)

    @staticmethod
    def headers(token: str, key: str | None = None) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {token}"}
        if key is not None:
            headers["Idempotency-Key"] = key
        return headers

    def submit(self, client: TestClient, body: dict) -> dict:
        response = client.post(
            "/api/cases",
            headers=self.headers(self.owner_token, str(uuid4())),
            json={"reviewer_id": REVIEWER, "payload": body},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_summary_unavailable_is_visible_and_ordinary_orders_still_submit(self):
        body = payload("ORDER-LOW", "79.00", 4, [late_policy()])
        for enabled in ("false", "true"):
            with (
                self.subTest(enabled=enabled),
                patch.dict(
                    os.environ,
                    {
                        "ORDER_RESOLUTION_TOOL_MCP_ENABLED": enabled,
                        "ORDER_RESOLUTION_APPROVAL_MODE": "assigned_reviewer",
                    },
                ),
            ):
                with self.client() as client:
                    summary_key = str(uuid4())
                    summary = {**body, "summary_intent": "payment_summary"}
                    response = client.post(
                        "/api/cases",
                        headers=self.headers(self.owner_token, summary_key),
                        json={"reviewer_id": REVIEWER, "payload": summary},
                    )
                    self.assertEqual(response.status_code, 503)
                    self.assertEqual(
                        response.json(), {"detail": "Requested summary is unavailable."}
                    )
                    denied = client.post(
                        "/api/cases",
                        headers=self.headers(self.owner_token, str(uuid4())),
                        json={"reviewer_id": OWNER, "payload": summary},
                    )
                    self.assertEqual(denied.status_code, 403)
                    ordinary = self.submit(client, body)
                    self.assertEqual(ordinary["status"], "completed")
                    with self.store.connect() as connection:
                        self.assertIsNone(
                            connection.execute(
                                "SELECT id FROM wf_cases WHERE idempotency_key = %s",
                                (summary_key,),
                            ).fetchone()
                        )

    def test_mcp_enabled_startup_recovers_legacy_unbound_pending_case(self):
        with patch.dict(
            os.environ,
            {
                "ORDER_RESOLUTION_TOOL_MCP_ENABLED": "false",
                "ORDER_RESOLUTION_APPROVAL_MODE": "assigned_reviewer",
            },
        ):
            with self.client() as client:
                pending = self.submit(
                    client, payload("ORDER-UNSEEDED", "185.00", 5, [late_policy()])
                )
                case_id = UUID(pending["id"])
                self.assertEqual(pending["status"], "pending")
                self.assertFalse(self.store.has_matching_tool_binding(case_id))

        with patch.dict(
            os.environ,
            {
                "ORDER_RESOLUTION_TOOL_MCP_ENABLED": "true",
                "ORDER_RESOLUTION_APPROVAL_MODE": "assigned_reviewer",
            },
        ):
            with self.client() as client:
                recovered = client.get(
                    f"/api/cases/{case_id}", headers=self.headers(self.owner_token)
                )
                self.assertEqual(recovered.status_code, 200, recovered.text)
                self.assertEqual(recovered.json()["status"], "pending")
                denied = client.post(
                    f"/api/cases/{case_id}/decision",
                    headers=self.headers(self.owner_token),
                    json=self.decision_body(pending, "approved"),
                )
                self.assertEqual(denied.status_code, 403)
                approved = client.post(
                    f"/api/cases/{case_id}/decision",
                    headers=self.headers(self.reviewer_token),
                    json=self.decision_body(pending, "approved"),
                )
                self.assertEqual(approved.status_code, 200, approved.text)
                self.assertTrue(approved.json()["execution_complete"])
        self.assertFalse(self.store.has_matching_tool_binding(case_id))
        self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 1)

    def test_healthy_poll_reads_at_minimum_pool_size(self):
        self.store.close()
        self.store = OrderResolutionStore(
            self.settings.database_url, pool_max_size=2, pool_timeout_seconds=1
        )
        self.addCleanup(self.store.close)
        with self.client() as client:
            record = self.submit(client, payload("POLL-MIN", "185.00", 5, [late_policy()]))
            service = client.app.state.service
            self.assertIsInstance(service, OrderResolutionService)
            case_id = record["id"]
            paths = (
                "/api/cases",
                f"/api/cases/{case_id}",
                f"/api/cases/{case_id}/activity",
            )
            self.assertEqual(
                client.get(
                    paths[2] + "/stream", headers=self.headers(self.owner_token)
                ).status_code,
                503,
            )
            for path in paths:
                with self.subTest(path=path):
                    response = client.get(path, headers=self.headers(self.owner_token))
                    self.assertEqual(response.status_code, 200, response.text)
            stranger = self.tokens.token(subject=str(uuid4()), scopes="workflow.read")
            self.assertEqual(client.get(paths[1], headers=self.headers(stranger)).status_code, 403)

    def test_poll_stalls_leave_order_resolution_business_capacity(self):
        self.store.close()
        self.store = OrderResolutionStore(
            self.settings.database_url,
            pool_min_size=0,
            pool_max_size=4,
            pool_timeout_seconds=1,
        )
        self.addCleanup(self.store.close)
        with self.client() as client:
            record = self.submit(client, payload("POLL-READ", "185.00", 5, [late_policy()]))
            service = client.app.state.service
            self.assertIsInstance(service, OrderResolutionService)
            path = f"/api/cases/{record['id']}/activity"
            self.assertEqual(
                client.get(path + "/stream", headers=self.headers(self.owner_token)).status_code,
                503,
            )
            entered, release = threading.Event(), threading.Event()
            lock = threading.Lock()
            active = 0
            original = service.activity

            def stalled(*args, **kwargs):
                nonlocal active
                with self.store.connect() as connection:
                    connection.execute("SELECT 1")
                    with lock:
                        active += 1
                        if active == 2:
                            entered.set()
                    if not release.wait(10):
                        raise TimeoutError("Test worker was not released.")
                return original(*args, **kwargs)

            with patch.object(service, "activity", side_effect=stalled):
                with ThreadPoolExecutor(max_workers=2) as executor:
                    futures = [
                        executor.submit(client.get, path, headers=self.headers(self.owner_token))
                        for _ in range(2)
                    ]
                    try:
                        self.assertTrue(entered.wait(5))
                        for _ in range(3):
                            self.assertEqual(
                                client.get(
                                    path, headers=self.headers(self.owner_token)
                                ).status_code,
                                503,
                            )
                        business = self.submit(
                            client,
                            payload("POLL-BUSINESS", "185.00", 5, [late_policy()]),
                        )
                        decision = client.post(
                            f"/api/cases/{business['id']}/decision",
                            headers=self.headers(self.reviewer_token),
                            json=self.decision_body(business, "rejected"),
                        )
                        self.assertEqual(decision.status_code, 200, decision.text)
                        self.assertEqual(decision.json()["status"], "rejected")
                        counts = self.durability_counts(UUID(business["id"]))
                        self.assertEqual(counts["proposal_decisions"], 1)
                        self.assertEqual(counts["effect_claims"], 0)
                        self.assertEqual(counts["synthetic_effects"], 0)
                    finally:
                        release.set()
                    for future in futures:
                        self.assertEqual(future.result(timeout=10).status_code, 200)
            self.assertEqual(
                client.get(path, headers=self.headers(self.owner_token)).status_code,
                200,
            )

    def hosted_case(self, order_id: str, amount: str):
        owner = Principal(
            TENANT,
            OWNER,
            frozenset({"workflow.read"}),
            frozenset(),
        )
        validated = OrderResolutionRules().validate(payload(order_id, amount, 5, [late_policy()]))
        case = self.store.create(
            owner,
            REVIEWER,
            validated,
            order_id.lower(),
            hashlib.sha256(order_id.encode("ascii")).hexdigest(),
        )
        return owner, case, self.store.persist_proposal(case.id)

    def hosted_shared_case(self, order_id: str, amount: str):
        owner = Principal(
            TENANT,
            OWNER,
            frozenset({"workflow.read", "workflow.write", "workflow.approve"}),
            frozenset({"Workflow.User"}),
        )
        validated = OrderResolutionRules().validate(payload(order_id, amount, 5, [late_policy()]))
        original_mode = self.store.approval_mode
        self.store.approval_mode = "app_users"
        try:
            case = self.store.create(
                owner,
                None,
                validated,
                order_id.lower(),
                hashlib.sha256(order_id.encode("ascii")).hexdigest(),
            )
        finally:
            self.store.approval_mode = original_mode
        return owner, case, self.store.persist_proposal(case.id)

    @staticmethod
    def decision_body(record: dict, decision: str) -> dict:
        proposal = record["payload"]["proposal"]
        return {
            "decision": decision,
            "proposal_version": proposal["version"],
            "action": proposal["action"],
            "destination_id": proposal["destination_id"],
            "handle": record["decision_handle"],
            "channel": "api",
        }

    def database_counts(self, case_id: UUID) -> dict[str, int]:
        with self.store.connect() as connection:
            return {
                "actions": connection.execute(
                    "SELECT count(*) AS count FROM order_resolution_actions WHERE case_id = %s",
                    (case_id,),
                ).fetchone()["count"],
                "claims": connection.execute(
                    "SELECT count(*) AS count FROM wf_action_ledger WHERE case_id = %s",
                    (case_id,),
                ).fetchone()["count"],
                "decisions": connection.execute(
                    "SELECT count(*) AS count FROM wf_decisions WHERE case_id = %s",
                    (case_id,),
                ).fetchone()["count"],
                "failures": connection.execute(
                    """
                    SELECT count(*) AS count FROM wf_audit
                    WHERE case_id = %s AND event = 'resolution_failed'
                    """,
                    (case_id,),
                ).fetchone()["count"],
            }

    def durability_counts(self, case_id: UUID) -> dict[str, int]:
        with self.store.connect() as connection:
            return {
                "proposal_decisions": connection.execute(
                    "SELECT count(*) AS count FROM order_resolution_decisions WHERE case_id = %s",
                    (case_id,),
                ).fetchone()["count"],
                "effect_claims": connection.execute(
                    "SELECT count(*) AS count FROM order_resolution_effects WHERE case_id = %s",
                    (case_id,),
                ).fetchone()["count"],
                "synthetic_effects": connection.execute(
                    """
                    SELECT count(*) AS count
                    FROM order_resolution_synthetic_effects s
                    JOIN order_resolution_effects e ON e.effect_key = s.effect_key
                    WHERE e.case_id = %s
                    """,
                    (case_id,),
                ).fetchone()["count"],
                "denials": connection.execute(
                    """
                    SELECT count(*) AS count FROM order_resolution_audit
                    WHERE case_id = %s AND event = 'decision_denied'
                    """,
                    (case_id,),
                ).fetchone()["count"],
            }

    def crash_worker(self, mode: str, pending: dict) -> subprocess.CompletedProcess:
        proposal = pending["payload"]["proposal"]
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "tests.backend.order_resolution_crash_worker",
                mode,
                self.settings.database_url,
                str(self.settings.checkpoint_root),
                pending["id"],
                str(proposal["version"]),
                proposal["action"],
                proposal["destination_id"],
                pending["decision_handle"],
            ],
            cwd=Path(__file__).resolve().parents[3] / "backend",
            timeout=30,
            check=False,
        )

    def action(self, case_id: UUID):
        with self.store.connect() as connection:
            return connection.execute(
                """
                SELECT proposal_version, order_id, action, destination_id,
                    effect_key, amount::text, currency
                FROM order_resolution_actions WHERE case_id = %s
                """,
                (case_id,),
            ).fetchone()

    def test_ors_001_auto_refund_runs_through_api_maf_and_postgres(self):
        with self.client() as client:
            record = self.submit(client, payload("ORDER-LOW", "79.00", 4, [late_policy()]))

        case_id = UUID(record["id"])
        stored = self.store.get(case_id)
        self.assertEqual((record["status"], record["execution_complete"]), ("completed", True))
        self.assertIsNone(stored.decision)
        self.assertTrue(stored.terminal_checkpoint_id)
        self.assertIsNone(stored.checkpoint_id)
        self.assertEqual(
            dict(self.action(case_id)),
            {
                "proposal_version": 1,
                "order_id": "ORDER-LOW",
                "action": "partial_refund_10",
                "destination_id": "synthetic-refund",
                "effect_key": EffectIdentity.from_proposal(
                    self.store.get_current_proposal(str(case_id))
                ).key,
                "amount": "7.90",
                "currency": "USD",
            },
        )
        self.assertEqual(
            self.database_counts(case_id),
            {"actions": 1, "claims": 1, "decisions": 0, "failures": 0},
        )
        checkpoints = list((self.settings.checkpoint_root / str(case_id)).glob("*.json"))
        self.assertTrue(checkpoints)

    def test_concurrent_duplicate_requests_reuse_one_case_and_effect(self):
        body = payload("ORDER-DUPLICATE", "79.00", 4, [late_policy()])
        key = str(uuid4())

        def submit_duplicate(index: int):
            candidate = {
                **body,
                "policy_evidence": [{**body["policy_evidence"][0], "note": f"ignored-{index}"}],
            }
            with self.client() as client:
                return client.post(
                    "/api/cases",
                    headers=self.headers(self.owner_token, key),
                    json={"reviewer_id": REVIEWER, "payload": candidate},
                )

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(submit_duplicate, range(2)))

        self.assertEqual([response.status_code for response in responses], [200, 200])
        records = [response.json() for response in responses]
        self.assertEqual(len({record["id"] for record in records}), 1)
        case_id = UUID(records[0]["id"])
        self.assertTrue(all(record["status"] in {"created", "completed"} for record in records))
        self.assertEqual(self.store.get(case_id).status, "completed")
        self.assertEqual(self.database_counts(case_id)["actions"], 1)
        self.assertEqual(self.durability_counts(case_id)["effect_claims"], 1)
        self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 1)
        with self.store.connect() as connection:
            count = connection.execute(
                "SELECT count(*) AS count FROM order_resolution_requests WHERE case_id = %s",
                (case_id,),
            ).fetchone()["count"]
        self.assertEqual(count, 1)

    def test_pending_submission_replay_preserves_claim_and_returns_original_case(self):
        body = payload("ORDER-LOST-ACK", "185.00", 5, [late_policy()])
        key = str(uuid4())
        with self.client() as client:
            first = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json={"reviewer_id": REVIEWER, "payload": body},
            )
            replay = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json={"reviewer_id": REVIEWER, "payload": body},
            )

        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertEqual(replay.json(), first.json())
        case_id = UUID(first.json()["id"])
        self.assertEqual(self.store.get(case_id).status, "pending")
        self.assertEqual(self.database_counts(case_id)["actions"], 0)
        self.assertEqual(self.durability_counts(case_id)["effect_claims"], 0)
        self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 0)
        self.assertEqual(self.store.acceptance_snapshot(case_id)["counts"]["approval_requests"], 1)
        with self.store.connect() as connection:
            claim_count = connection.execute(
                "SELECT count(*) AS count FROM order_resolution_requests WHERE case_id = %s",
                (case_id,),
            ).fetchone()["count"]
        self.assertEqual(claim_count, 1)
        proposal = self.store.get_current_proposal(str(case_id))
        self.assertIsNotNone(proposal.decision_handle_digest)
        self.assertIsNotNone(proposal.decision_expires_at)
        self.assertEqual(proposal.decision_channel, "api")

    def test_valid_evidence_extras_replay_one_graph_result_and_effect(self):
        body = payload("ORDER-EXTRA-IDENTITY", "79.00", 4, [{**late_policy(), "note": "first"}])
        body["proposal"] = {"action": "untrusted"}
        revised = payload(
            "ORDER-EXTRA-IDENTITY", "79.00", 4, [{**late_policy(), "note": {"other": True}}]
        )
        without_extra = payload("ORDER-EXTRA-IDENTITY", "79.00", 4, [late_policy()])
        invalid = payload(
            "ORDER-EXTRA-IDENTITY",
            "79.00",
            4,
            [{**late_policy(), "current": False, "note": "first"}],
        )
        oversized = payload(
            "ORDER-EXTRA-IDENTITY", "79.00", 4, [{**late_policy(), "note": "x" * 16_384}]
        )
        key = str(uuid4())

        with self.client() as client:
            with patch.object(self.store, "create", wraps=self.store.create) as create:
                first = client.post(
                    "/api/cases",
                    headers=self.headers(self.owner_token, key),
                    json={"reviewer_id": REVIEWER, "payload": body},
                )
            created_source = create.call_args.args[2]
            replay = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json={"reviewer_id": REVIEWER, "payload": revised},
            )
            replay_without_extra = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json={"reviewer_id": REVIEWER, "payload": without_extra},
            )
            changed_evidence = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json={"reviewer_id": REVIEWER, "payload": invalid},
            )
            changed_reviewer = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json={"reviewer_id": str(uuid4()), "payload": revised},
            )
            excessive = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json={"reviewer_id": REVIEWER, "payload": oversized},
            )

        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.json()["status"], "completed")
        self.assertNotIn("proposal", created_source)
        self.assertEqual(created_source["policy_evidence"][0]["note"], "first")
        self.assertEqual(first.json()["payload"], OrderResolutionRules().validate(without_extra))
        for response in (replay, replay_without_extra):
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json(), first.json())
        self.assertEqual(changed_evidence.status_code, 409, changed_evidence.text)
        self.assertEqual(changed_reviewer.status_code, 409, changed_reviewer.text)
        self.assertEqual(excessive.status_code, 422, excessive.text)
        case_id = UUID(first.json()["id"])
        self.assertEqual(self.database_counts(case_id)["actions"], 1)
        self.assertEqual(self.durability_counts(case_id)["effect_claims"], 1)
        self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 1)
        with self.store.connect() as connection:
            claim_count = connection.execute(
                "SELECT count(*) AS count FROM order_resolution_requests WHERE case_id = %s",
                (case_id,),
            ).fetchone()["count"]
        self.assertEqual(claim_count, 1)

    def test_damaged_evidence_extras_replay_pending_and_approved_case(self):
        body = {
            "order": {
                "id": "ORDER-DAMAGED-EXTRA",
                "amount": "79.00",
                "currency": "USD",
                "issue": "damaged_item",
            },
            "policy_evidence": [{**late_policy(), "policy": "POLICY-DAMAGED@1", "note": "first"}],
        }
        revised = {
            "order": dict(body["order"]),
            "policy_evidence": [{**body["policy_evidence"][0], "note": "revised"}],
        }
        key = str(uuid4())
        with self.client() as client:
            first = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json={"reviewer_id": REVIEWER, "payload": body},
            )
            replay = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json={"reviewer_id": REVIEWER, "payload": revised},
            )
            self.assertEqual(first.status_code, 200, first.text)
            self.assertEqual(first.json()["status"], "pending")
            self.assertEqual(replay.status_code, 200, replay.text)
            self.assertEqual(replay.json(), first.json())
            case_id = UUID(first.json()["id"])
            self.assertEqual(self.durability_counts(case_id)["effect_claims"], 0)
            self.assertEqual(
                self.store.acceptance_snapshot(case_id)["counts"]["approval_requests"], 1
            )

            decided = client.post(
                f"/api/cases/{case_id}/decision",
                headers=self.headers(self.reviewer_token),
                json=self.decision_body(first.json(), "approved"),
            )
            after_decision = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json={"reviewer_id": REVIEWER, "payload": revised},
            )
        self.assertEqual(decided.status_code, 200, decided.text)
        self.assertEqual(decided.json()["status"], "completed")
        self.assertEqual(after_decision.status_code, 200, after_decision.text)
        self.assertEqual(after_decision.json(), decided.json())
        self.assertEqual(self.database_counts(case_id)["actions"], 1)
        self.assertEqual(self.durability_counts(case_id)["proposal_decisions"], 1)
        self.assertEqual(self.durability_counts(case_id)["effect_claims"], 1)
        self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 1)

    def test_invalid_and_conflicting_evidence_extras_are_not_equivalent(self):
        cases = (
            ([{**late_policy(), "current": False, "note": "first"}], "policy_evidence_invalid"),
            ([{**late_policy(), "current": 1, "note": "first"}], "policy_evidence_invalid"),
            (
                [{**late_policy(), "policy": "POLICY-WRONG@1", "note": "first"}],
                "policy_evidence_invalid",
            ),
            ([late_policy(), {**late_policy(), "note": "first"}], "policy_evidence_conflict"),
        )
        with self.client() as client:
            for index, (evidence, failure) in enumerate(cases):
                with self.subTest(failure=failure, evidence=evidence):
                    key = str(uuid4())
                    body = payload(f"ORDER-EXTRA-INVALID-{index}", "79.00", 4, evidence)
                    changed = payload(
                        f"ORDER-EXTRA-INVALID-{index}",
                        "79.00",
                        4,
                        [
                            {**item, "note": "changed"} if item.get("note") else item
                            for item in evidence
                        ],
                    )
                    first = client.post(
                        "/api/cases",
                        headers=self.headers(self.owner_token, key),
                        json={"reviewer_id": REVIEWER, "payload": body},
                    )
                    replay = client.post(
                        "/api/cases",
                        headers=self.headers(self.owner_token, key),
                        json={"reviewer_id": REVIEWER, "payload": body},
                    )
                    conflict = client.post(
                        "/api/cases",
                        headers=self.headers(self.owner_token, key),
                        json={"reviewer_id": REVIEWER, "payload": changed},
                    )
                    self.assertEqual(first.status_code, 200, first.text)
                    self.assertEqual(first.json()["status"], "failed")
                    self.assertEqual(first.json()["failure_code"], failure)
                    self.assertEqual(replay.status_code, 200, replay.text)
                    self.assertEqual(replay.json(), first.json())
                    self.assertEqual(conflict.status_code, 409, conflict.text)
                    case_id = UUID(first.json()["id"])
                    self.assertEqual(self.database_counts(case_id)["actions"], 0)
                    self.assertEqual(self.durability_counts(case_id)["effect_claims"], 0)
                    self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 0)
                    self.assertIsNone(self.store.get(case_id).payload["proposal"])

    def test_legacy_invalid_and_conflicting_evidence_extras_remain_distinct(self):
        cases = (
            ([{**late_policy(), "applicable": False, "note": "first"}], "policy_evidence_invalid"),
            ([late_policy(), {**late_policy(), "note": "first"}], "policy_evidence_conflict"),
        )
        owner = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        with self.client() as client:
            for index, (evidence, failure) in enumerate(cases):
                with self.subTest(failure=failure):
                    body = payload(f"ORDER-LEGACY-EXTRA-{index}", "79.00", 4, evidence)
                    changed = payload(
                        f"ORDER-LEGACY-EXTRA-{index}",
                        "79.00",
                        4,
                        [
                            {**item, "note": "changed"} if item.get("note") else item
                            for item in evidence
                        ],
                    )
                    legacy = OrderResolutionRules().validate(body)
                    digest = hashlib.sha256(
                        json.dumps(
                            {"reviewer_id": REVIEWER, "payload": legacy},
                            ensure_ascii=False,
                            sort_keys=True,
                            separators=(",", ":"),
                            allow_nan=False,
                        ).encode()
                    ).hexdigest()
                    key = str(uuid4())
                    case = self.store.create(owner, REVIEWER, legacy, key, digest)
                    self.store.fail_resolution(case.id, failure)
                    replay = client.post(
                        "/api/cases",
                        headers=self.headers(self.owner_token, key),
                        json={"reviewer_id": REVIEWER, "payload": body},
                    )
                    conflict = client.post(
                        "/api/cases",
                        headers=self.headers(self.owner_token, key),
                        json={"reviewer_id": REVIEWER, "payload": changed},
                    )
                    self.assertEqual(replay.status_code, 200, replay.text)
                    self.assertEqual(replay.json()["id"], str(case.id))
                    self.assertEqual(replay.json()["failure_code"], failure)
                    self.assertEqual(conflict.status_code, 409, conflict.text)
                    self.assertEqual(self.database_counts(case.id)["actions"], 0)
                    self.assertEqual(self.durability_counts(case.id)["effect_claims"], 0)
                    self.assertEqual(self.durability_counts(case.id)["synthetic_effects"], 0)

    def test_exact_replay_of_previous_source_digest_remains_usable(self):
        body = payload("ORDER-SOURCE-DIGEST", "79.00", 4, [{**late_policy(), "note": "first"}])
        source = OrderResolutionRules().normalize_input(body)
        digest = hashlib.sha256(
            json.dumps(
                {"reviewer_id": REVIEWER, "payload": source},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode()
        ).hexdigest()
        key = str(uuid4())
        owner = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        case = self.store.create(owner, REVIEWER, source, key, digest)
        self.assertNotIn("proposal", case.payload)

        with self.client() as client:
            first = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json={"reviewer_id": REVIEWER, "payload": body},
            )
            replay = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json={"reviewer_id": REVIEWER, "payload": body},
            )
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertEqual(first.json()["id"], str(case.id))
        self.assertEqual(replay.json(), first.json())
        self.assertEqual(first.json()["status"], "completed")
        self.assertEqual(self.durability_counts(case.id)["effect_claims"], 1)
        self.assertEqual(self.durability_counts(case.id)["synthetic_effects"], 1)

    def test_durable_request_claim_conflict_is_not_retried(self):
        body = payload("ORDER-CLAIM-CONFLICT", "79.00", 4, [{**late_policy(), "note": "first"}])
        rules = OrderResolutionRules()
        source = rules.normalize_input(body)
        digest = hashlib.sha256(
            json.dumps(
                {"reviewer_id": REVIEWER, "payload": rules.request_identity(source)},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode()
        ).hexdigest()
        key = str(uuid4())
        owner = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        with self.client() as client:
            case = self.store.create(owner, REVIEWER, source, key, digest)
            with self.store.connect() as connection:
                connection.execute(
                    "UPDATE order_resolution_requests SET request_digest = %s WHERE case_id = %s",
                    ("0" * 64, case.id),
                )
            with patch.object(self.store, "create", wraps=self.store.create) as create:
                response = client.post(
                    "/api/cases",
                    headers=self.headers(self.owner_token, key),
                    json={"reviewer_id": REVIEWER, "payload": body},
                )
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(create.call_count, 1)
        self.assertEqual(self.store.get(case.id).status, "created")
        self.assertEqual(self.database_counts(case.id)["actions"], 0)
        self.assertEqual(self.durability_counts(case.id)["effect_claims"], 0)

    def test_legacy_request_replay_and_pending_checkpoint_remain_usable(self):
        from app.order_resolution.workflow import build_legacy_order_resolution_workflow

        body = payload("ORDER-LEGACY-GRAPH", "185.00", 5, [{**late_policy(), "note": "original"}])
        replay_body = payload(
            "ORDER-LEGACY-GRAPH", "185.00", 5, [{**late_policy(), "note": "revised"}]
        )
        validated = OrderResolutionRules().validate(body)
        key = str(uuid4())
        digest = hashlib.sha256(
            json.dumps(
                {"reviewer_id": REVIEWER, "payload": validated},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode()
        ).hexdigest()
        owner = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        case = self.store.create(owner, REVIEWER, validated, key, digest)
        self.store.persist_proposal(case.id)
        legacy_host = OrderResolutionWorkflowHost(
            self.store,
            RecordOrderResolutionAction().bind(self.store),
            self.settings.checkpoint_root,
            build_legacy_order_resolution_workflow,
        )
        asyncio.run(legacy_host.start(case.id, owner))
        checkpoint_id = self.store.get(case.id).checkpoint_id
        self.assertIsNotNone(checkpoint_id)

        with self.client() as client:
            replay = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json={"reviewer_id": REVIEWER, "payload": replay_body},
            )
            self.assertEqual(replay.status_code, 200, replay.text)
            self.assertEqual(replay.json()["id"], str(case.id))
            self.assertEqual(self.store.get(case.id).checkpoint_id, checkpoint_id)
            decided = client.post(
                f"/api/cases/{case.id}/decision",
                headers=self.headers(self.reviewer_token),
                json=self.decision_body(replay.json(), "approved"),
            )
            self.assertEqual(decided.status_code, 200, decided.text)
        self.assertEqual(decided.json()["status"], "completed")
        self.assertEqual(self.durability_counts(case.id)["effect_claims"], 1)
        self.assertEqual(self.durability_counts(case.id)["synthetic_effects"], 1)

    def test_hosted_pending_transition_and_decision_handle_are_atomic(self):
        owner, case, _ = self.hosted_case("ORDER-HOSTED-ATOMIC-PENDING", "185.00")
        request_id = f"case:{case.id}:approval:v1"
        conversation_id = "conversation-hosted-atomic-pending"
        PostgresHostedAuthorityBindings(self.store).bind_start(
            case.id,
            owner,
            conversation_id=conversation_id,
            channel=HOSTED_CHANNEL,
        )
        with self.store.connect() as connection:
            connection.execute(
                """
                CREATE FUNCTION reject_decision_handle_update()
                RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF OLD.decision_handle_digest IS NULL
                       AND NEW.decision_handle_digest IS NOT NULL THEN
                        RAISE EXCEPTION 'simulated crash before decision binding';
                    END IF;
                    RETURN NEW;
                END
                $$
                """
            )
            connection.execute(
                """
                CREATE TRIGGER reject_decision_handle_update
                BEFORE UPDATE OF decision_handle_digest
                ON order_resolution_proposals
                FOR EACH ROW EXECUTE FUNCTION reject_decision_handle_update()
                """
            )

        with self.assertRaises(psycopg.errors.RaiseException):
            self.store.prepare_hosted_approval(
                case.id,
                request_id,
                channel=HOSTED_CHANNEL,
            )

        stored = self.store.get(case.id)
        self.assertEqual(stored.status, "created")
        self.assertIsNone(stored.request_id)
        proposal = self.store.get_current_proposal(str(case.id))
        self.assertIsNone(proposal.decision_handle_digest)
        with self.store.connect() as connection:
            binding = connection.execute(
                """
                SELECT hosted_status, pending_request_id
                FROM order_resolution_hosted_bindings
                WHERE case_id = %s
                """,
                (case.id,),
            ).fetchone()
            saved_events = connection.execute(
                """
                SELECT count(*) AS count FROM wf_audit
                WHERE case_id = %s AND event = 'hosted_request_saved'
                """,
                (case.id,),
            ).fetchone()["count"]
            connection.execute(
                "DROP TRIGGER reject_decision_handle_update ON order_resolution_proposals"
            )
            connection.execute("DROP FUNCTION reject_decision_handle_update()")
        self.assertEqual(
            (binding["hosted_status"], binding["pending_request_id"]),
            ("bound", None),
        )
        self.assertEqual(saved_events, 0)

        prepared = self.store.prepare_hosted_approval(
            case.id,
            request_id,
            channel=HOSTED_CHANNEL,
        )
        replayed = self.store.prepare_hosted_approval(
            case.id,
            request_id,
            channel=HOSTED_CHANNEL,
        )
        self.assertEqual(replayed, prepared)
        self.assertIsNotNone(prepared.decision_handle_digest)
        self.assertIsNotNone(prepared.decision_expires_at)
        self.assertEqual(prepared.decision_channel, HOSTED_CHANNEL)
        with self.store.connect() as connection:
            final = connection.execute(
                """
                SELECT c.status, c.request_id, b.hosted_status,
                    b.pending_request_id,
                    (SELECT count(*) FROM wf_audit
                     WHERE case_id = c.id AND event = 'hosted_request_saved')
                        AS saved_events
                FROM wf_cases AS c
                JOIN order_resolution_hosted_bindings AS b ON b.case_id = c.id
                WHERE c.id = %s
                """,
                (case.id,),
            ).fetchone()
        self.assertEqual(
            (
                final["status"],
                final["request_id"],
                final["hosted_status"],
                final["pending_request_id"],
                final["saved_events"],
            ),
            ("pending", request_id, "pending", request_id, 1),
        )
        self.assertEqual(self.store.acceptance_snapshot(case.id)["counts"]["approval_requests"], 1)

    def test_hosted_token_failure_does_not_create_durable_operation_claim(self):
        from order_resolution_hosted.client import (
            ConversationBinding,
            ResponsesClient,
        )

        from app.order_resolution.hosted_journal import PostgresOperationJournal

        _, case, _ = self.hosted_case("ORDER-HOSTED-TOKEN-RETRY", "79.00")
        requests = []

        class FlakyTokenProvider:
            def __init__(self):
                self.calls = 0

            def authorization_header(self):
                self.calls += 1
                if self.calls == 1:
                    raise RuntimeError("token unavailable")
                return "Bearer recovered-token"

        class Response:
            status_code = 200

            @staticmethod
            def json():
                return {"id": "response-after-token-retry"}

        token_provider = FlakyTokenProvider()
        operation_id = f"case:{case.id}:start"

        def post(*args, **kwargs):
            requests.append((args, kwargs))
            return Response()

        responses = ResponsesClient(
            "http://127.0.0.1:1/responses?api-version=v1",
            PostgresOperationJournal(self.store),
            token_provider=token_provider,
            post=post,
        )

        with self.assertRaisesRegex(RuntimeError, "token unavailable"):
            responses.start(
                operation_id=operation_id,
                binding=ConversationBinding("conversation-token-retry"),
                case_id=str(case.id),
            )
        with self.store.connect() as connection:
            claim_count = connection.execute(
                """
                SELECT count(*) AS count
                FROM order_resolution_hosted_operations
                WHERE operation_id = %s
                """,
                (operation_id,),
            ).fetchone()["count"]
        self.assertEqual(claim_count, 0)
        self.assertEqual(requests, [])

        for _ in range(2):
            self.assertEqual(
                responses.start(
                    operation_id=operation_id,
                    binding=ConversationBinding("conversation-token-retry"),
                    case_id=str(case.id),
                ),
                "response-after-token-retry",
            )
        with self.store.connect() as connection:
            claim = connection.execute(
                """
                SELECT status, remote_id
                FROM order_resolution_hosted_operations
                WHERE operation_id = %s
                """,
                (operation_id,),
            ).fetchone()
        self.assertEqual(
            (claim["status"], claim["remote_id"]),
            ("acknowledged", "response-after-token-retry"),
        )
        self.assertEqual(token_provider.calls, 2)
        self.assertEqual(len(requests), 1)

    def test_hosted_start_claim_records_the_original_http_request_not_a_replay(self):
        from order_resolution_hosted.client import ConversationBinding, ResponsesClient

        from app.order_resolution.acceptance import AcceptanceFaults
        from app.order_resolution.hosted_journal import PostgresOperationJournal

        class Token:
            def authorization_header(self):
                return "Bearer synthetic"

        class Response:
            status_code = 200

            def json(self):
                return {"id": "response-synthetic"}

        sent = []

        def post(*_args, **_kwargs):
            sent.append(True)
            return Response()

        responses = ResponsesClient(
            "http://127.0.0.1:1/responses",
            PostgresOperationJournal(self.store),
            token_provider=Token(),
            post=post,
        )

        class Host:
            async def start(self, case_id, _actor):
                await asyncio.to_thread(
                    responses.start,
                    operation_id=f"case:{case_id}:start",
                    binding=ConversationBinding("conversation-synthetic"),
                    case_id=str(case_id),
                )

        app = create_app(
            self.settings,
            build_application(),
            store=self.store,
            identity=self.identity,
        )
        app.state.service.host = Host()
        revision = "a" * 40
        self.store.acceptance_faults = AcceptanceFaults(enabled=True, deployment_revision=revision)
        operator_token = self.tokens.token(
            subject=str(uuid4()),
            scopes="workflow.read",
            roles=["Acceptance.Operator"],
        )
        body = {
            "reviewer_id": REVIEWER,
            "payload": payload("ORDER-START-CLAIM", "79.00", 5, [late_policy()]),
        }
        with TestClient(app) as client:
            first = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, "claim-replay"),
                json=body,
            )
            replay = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, "claim-replay"),
                json=body,
            )
            self.assertEqual(first.status_code, 200, first.text)
            self.assertEqual(replay.status_code, 200, replay.text)
            case_id = first.json()["id"]
            self.assertEqual(replay.json()["id"], case_id)
            first_request_id = first.headers["x-correlation-id"]
            self.assertNotEqual(first_request_id, replay.headers["x-correlation-id"])
            control_path = (
                f"/api/internal/hosted/v1/acceptance/cases/{case_id}?deployment_revision={revision}"
            )
            self.assertEqual(
                client.get(control_path, headers=self.headers(self.owner_token)).status_code,
                403,
            )
            control = client.get(control_path, headers=self.headers(operator_token))
            self.assertEqual(control.status_code, 200, control.text)
            self.assertEqual(control.json()["start_claim_request_id"], first_request_id)
            self.assertEqual(sent, [True])

            with self.store.connect() as connection:
                connection.execute(
                    """
                    UPDATE order_resolution_hosted_operations
                    SET first_request_id = NULL WHERE operation_id = %s
                    """,
                    (f"case:{case_id}:start",),
                )
            legacy = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, "claim-replay"),
                json=body,
            )
            self.assertEqual(legacy.status_code, 200, legacy.text)
            control = client.get(control_path, headers=self.headers(operator_token))
            self.assertIsNone(control.json()["start_claim_request_id"])
            self.assertEqual(sent, [True])

    def test_hosted_failed_start_is_visible_without_redispatch(self):
        from order_resolution_hosted.client import (
            ConversationBinding,
            HostedResponseFailed,
            ResponsesClient,
        )

        from app.order_resolution.hosted_journal import PostgresOperationJournal

        _, case, _ = self.hosted_case("ORDER-JOURNAL-FAILED-START", "79.00")
        sent = []

        class Token:
            def authorization_header(self):
                return "Bearer test"

        class FailedResponse:
            status_code = 200

            def json(self):
                return {"id": "response-failed-start", "status": "failed"}

        def post(*_args, **kwargs):
            sent.append(kwargs["json"])
            return FailedResponse()

        responses = ResponsesClient(
            "http://127.0.0.1:1/responses",
            PostgresOperationJournal(self.store),
            token_provider=Token(),
            post=post,
        )
        values = {
            "operation_id": f"case:{case.id}:start",
            "binding": ConversationBinding("conversation-failed-start"),
            "case_id": str(case.id),
        }
        for _ in range(2):
            with self.assertRaises(HostedResponseFailed):
                responses.start(**values)
        self.assertEqual(len(sent), 1)

        result = self.client().get(
            f"/api/cases/{case.id}",
            headers=self.headers(self.owner_token),
        )
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["status"], "created")
        self.assertFalse(result.json()["execution_complete"])
        self.assertEqual(result.json()["failure_code"], "hosted_response_failed")
        with self.store.connect() as connection:
            events = connection.execute(
                "SELECT event FROM wf_audit WHERE case_id = %s AND event = %s",
                (case.id, "hosted_response_failed"),
            ).fetchall()
        self.assertEqual(len(events), 1)

    def test_failed_response_does_not_replace_a_completed_business_outcome(self):
        with self.client() as client:
            record = self.submit(
                client,
                payload("ORDER-ALREADY-COMPLETED", "79.00", 5, [late_policy()]),
            )
        case_id = UUID(record["id"])
        operation_id = f"case:{case_id}:start"
        self.store.claim_hosted_operation(case_id, operation_id, "start", "a" * 64)
        self.store.update_hosted_operation(operation_id, "a" * 64, "failed", "response-failed")
        observed = self.store.get(case_id)
        self.assertEqual(observed.status, "completed")
        self.assertTrue(observed.execution_complete)
        self.assertIsNone(observed.failure_code)

    def test_failed_response_remains_visible_until_hosted_completion(self):
        for existing_failure in (None, "recovery_failed"):
            with self.subTest(existing_failure=existing_failure):
                owner, case, _ = self.hosted_case(
                    f"ORDER-FAILED-THEN-FINISHED-{existing_failure}", "79.00"
                )
                self.store.bind_hosted_principal(
                    case.id,
                    owner,
                    conversation_id=f"conversation-failed-then-finished-{existing_failure}",
                    principal_kind="owner",
                )
                if existing_failure:
                    with self.store.connect() as connection:
                        connection.execute(
                            "UPDATE wf_cases SET failure_code = %s WHERE id = %s",
                            (existing_failure, case.id),
                        )
                operation_id = f"case:{case.id}:start"
                self.store.claim_hosted_operation(case.id, operation_id, "start", "a" * 64)
                self.store.update_hosted_operation(
                    operation_id, "a" * 64, "failed", "response-failed"
                )
                self.store.apply_automatic(case.id, RecordOrderResolutionAction().bind(self.store))
                observed = self.store.get(case.id)
                self.assertEqual(observed.status, "completed")
                self.assertFalse(observed.execution_complete)
                self.assertEqual(
                    observed.failure_code, existing_failure or "hosted_response_failed"
                )
                self.store.finish_hosted(case.id)
                finished = self.store.get(case.id)
                self.assertTrue(finished.execution_complete)
                self.assertIsNone(finished.failure_code)

    def test_failed_response_and_case_marker_commit_atomically(self):
        _, case, _ = self.hosted_case("ORDER-FAILED-ATOMIC", "79.00")
        operation_id = f"case:{case.id}:start"
        self.store.claim_hosted_operation(case.id, operation_id, "start", "a" * 64)
        with self.store.connect() as connection:
            connection.execute(
                """
                CREATE FUNCTION reject_hosted_failure_audit() RETURNS trigger AS $$
                BEGIN
                    IF NEW.event = 'hosted_response_failed' THEN
                        RAISE EXCEPTION 'synthetic audit failure';
                    END IF;
                    RETURN NEW;
                END;
                $$ LANGUAGE plpgsql
                """
            )
            connection.execute(
                """
                CREATE TRIGGER reject_hosted_failure_audit
                BEFORE INSERT ON wf_audit FOR EACH ROW
                EXECUTE FUNCTION reject_hosted_failure_audit()
                """
            )
        with self.assertRaises(psycopg.Error):
            self.store.update_hosted_operation(operation_id, "a" * 64, "failed", "response-failed")
        self.assertEqual(self.store.get_hosted_operation(operation_id).status, "pending")
        self.assertIsNone(self.store.get(case.id).failure_code)

    def test_delayed_pending_callback_does_not_clear_failed_response_or_allow_decision(
        self,
    ):
        owner, case, proposal = self.hosted_case("ORDER-FAILED-PENDING", "185.00")
        authority = PostgresHostedAuthorityBindings(self.store)
        authority.bind_start(
            case.id,
            owner,
            conversation_id="conversation-failed",
            channel=HOSTED_CHANNEL,
        )
        operation_id = f"case:{case.id}:start"
        self.store.claim_hosted_operation(case.id, operation_id, "start", "a" * 64)
        self.store.update_hosted_operation(operation_id, "a" * 64, "failed", "response-failed")
        request_id = f"case:{case.id}:approval:v1"
        self.store.prepare_hosted_approval(case.id, request_id, channel=HOSTED_CHANNEL)
        self.assertEqual(self.store.get(case.id).failure_code, "hosted_response_failed")
        reviewer = Principal(
            TENANT,
            REVIEWER,
            frozenset({"workflow.read", "workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )
        command = DecisionCommand(
            case_id=str(case.id),
            proposal_version=proposal.proposal_version,
            action=proposal.action,
            destination_id=proposal.destination_id,
            handle=request_id,
            decision=Decision.APPROVED,
            scope="workflow.approve",
            channel=HOSTED_CHANNEL,
        )
        with self.assertRaises(AccessDenied):
            authority.bind_resume(
                case.id,
                reviewer,
                conversation_id="conversation-failed",
                channel=HOSTED_CHANNEL,
                decision_command=command,
            )
        self.assertIsNone(self.store.get_decision(case.id))

    def test_existing_failure_survives_failed_response_and_delayed_pending_callback(
        self,
    ):
        owner, case, proposal = self.hosted_case("ORDER-EXISTING-FAILURE", "185.00")
        authority = PostgresHostedAuthorityBindings(self.store)
        authority.bind_start(
            case.id,
            owner,
            conversation_id="conversation-existing-failure",
            channel=HOSTED_CHANNEL,
        )
        with self.store.connect() as connection:
            connection.execute(
                "UPDATE wf_cases SET failure_code = 'recovery_failed' WHERE id = %s",
                (case.id,),
            )
        operation_id = f"case:{case.id}:start"
        self.store.claim_hosted_operation(case.id, operation_id, "start", "a" * 64)
        self.store.update_hosted_operation(operation_id, "a" * 64, "failed", "response-failed")
        self.assertEqual(self.store.get(case.id).failure_code, "recovery_failed")
        request_id = f"case:{case.id}:approval:v1"
        self.store.prepare_hosted_approval(case.id, request_id, channel=HOSTED_CHANNEL)
        self.assertEqual(self.store.get(case.id).failure_code, "recovery_failed")
        reviewer = Principal(
            TENANT,
            REVIEWER,
            frozenset({"workflow.read", "workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )
        command = DecisionCommand(
            case_id=str(case.id),
            proposal_version=proposal.proposal_version,
            action=proposal.action,
            destination_id=proposal.destination_id,
            handle=request_id,
            decision=Decision.APPROVED,
            scope="workflow.approve",
            channel=HOSTED_CHANNEL,
        )
        with self.assertRaises(AccessDenied):
            authority.bind_resume(
                case.id,
                reviewer,
                conversation_id="conversation-existing-failure",
                channel=HOSTED_CHANNEL,
                decision_command=command,
            )
        self.assertIsNone(self.store.get_decision(case.id))

    def test_existing_failure_survives_callback_before_failed_response(self):
        for callback in ("pending", "action"):
            with self.subTest(callback=callback):
                amount = "185.00" if callback == "pending" else "79.00"
                owner, case, _ = self.hosted_case(f"ORDER-FAILURE-FIRST-{callback}", amount)
                self.store.bind_hosted_principal(
                    case.id,
                    owner,
                    conversation_id=f"conversation-failure-first-{callback}",
                    principal_kind="owner",
                )
                with self.store.connect() as connection:
                    connection.execute(
                        "UPDATE wf_cases SET failure_code = 'recovery_failed' WHERE id = %s",
                        (case.id,),
                    )
                operation_id = f"case:{case.id}:start"
                self.store.claim_hosted_operation(case.id, operation_id, "start", "a" * 64)
                if callback == "pending":
                    self.store.prepare_hosted_approval(
                        case.id, f"case:{case.id}:approval:v1", channel=HOSTED_CHANNEL
                    )
                else:
                    self.store.apply_automatic(
                        case.id, RecordOrderResolutionAction().bind(self.store)
                    )
                self.assertEqual(self.store.get(case.id).failure_code, "recovery_failed")
                self.store.update_hosted_operation(
                    operation_id, "a" * 64, "failed", "response-failed"
                )
                self.assertEqual(self.store.get(case.id).failure_code, "recovery_failed")

    def test_hosted_failed_resume_survives_restart_without_redispatch(self):
        from order_resolution_hosted.client import (
            ConversationBinding,
            HostedResponseFailed,
            OperationStatus,
            ResponsesClient,
        )

        from app.order_resolution.hosted_journal import PostgresOperationJournal

        _, case, _ = self.hosted_case("ORDER-JOURNAL-FAILED-RESPONSE", "79.00")
        operation_id = f"case:{case.id}:decision:1"
        binding = ConversationBinding("conversation-failed-response")
        sent = []
        starts = []
        retrieved = []

        class Token:
            def authorization_header(self):
                return "Bearer test"

        class FailedResponse:
            status_code = 200

            def __init__(self, body):
                self.body = body

            def json(self):
                return self.body

        def post(*_args, **kwargs):
            if isinstance(kwargs["json"]["input"], str):
                starts.append(kwargs["json"])
                return FailedResponse({"id": "response-start"})
            sent.append(kwargs["json"])
            return FailedResponse({"id": "response-failed", "status": "failed"})

        def get(endpoint, **_kwargs):
            retrieved.append(endpoint)
            self.assertEqual(endpoint, "http://127.0.0.1:1/responses/response-start")
            return FailedResponse(
                pending_hosted_response(
                    case.id, binding.conversation_id, "response-start", "call-failed-resume"
                )
            )

        def resume(store):
            client = ResponsesClient(
                "http://127.0.0.1:1/responses",
                PostgresOperationJournal(store),
                token_provider=Token(),
                post=post,
                get=get,
            )
            client.start(
                operation_id=f"case:{case.id}:start",
                binding=binding,
                case_id=str(case.id),
            )
            return client.resume(
                operation_id=operation_id,
                binding=binding,
                request_id="request-1",
                decision={
                    "case_id": str(case.id),
                    "conversation_id": binding.conversation_id,
                    "channel": HOSTED_CHANNEL,
                    "handle": "request-1",
                    "decision": "approved",
                },
            )

        with self.assertRaises(HostedResponseFailed):
            resume(self.store)
        upgrade(self.settings.database_url)
        restarted = OrderResolutionStore(self.settings.database_url)
        self.addCleanup(restarted.close)
        record = PostgresOperationJournal(restarted).get(operation_id)
        self.assertEqual(
            (record.status, record.remote_id),
            (OperationStatus.FAILED, "response-failed"),
        )
        case_after_restart = restarted.get(case.id)
        self.assertEqual(case_after_restart.status, "created")
        self.assertFalse(case_after_restart.execution_complete)
        self.assertEqual(case_after_restart.failure_code, "hosted_response_failed")
        unchanged = restarted.update_hosted_operation(
            operation_id, record.request_digest, "unknown", None
        )
        self.assertEqual((unchanged.status, unchanged.remote_id), ("failed", "response-failed"))
        with self.assertRaises(Conflict):
            restarted.update_hosted_operation(
                operation_id, record.request_digest, "acknowledged", record.remote_id
            )
        with self.assertRaises(HostedResponseFailed):
            resume(restarted)
        self.assertEqual(len(sent), 1)
        self.assertEqual(len(starts), 1)
        self.assertEqual(len(retrieved), 1)
        self.assertEqual(sent[0]["input"][0]["call_id"], "call-failed-resume")
        self.assertEqual(json.loads(sent[0]["input"][0]["output"])["handle"], "request-1")

    def test_hosted_resume_retries_lock_under_one_durable_claim(self):
        from order_resolution_hosted.client import (
            ConversationBinding,
            OperationStatus,
            ResponsesClient,
        )

        from app.order_resolution.hosted_journal import PostgresOperationJournal

        _, case, _ = self.hosted_case("ORDER-JOURNAL-LOCK", "185.00")
        operation_id = f"case:{case.id}:decision:1"
        binding = ConversationBinding("conversation-lock")
        sent = []
        starts = []
        retrieved = []

        class Token:
            def authorization_header(self):
                return "Bearer test"

        class Response:
            def __init__(self, status_code, body):
                self.status_code = status_code
                self.body = body

            def json(self):
                return self.body

        def post(*_args, **kwargs):
            if isinstance(kwargs["json"]["input"], str):
                starts.append(kwargs["json"])
                return Response(200, {"id": "response-start"})
            sent.append(kwargs["json"])
            if len(sent) == 1:
                return Response(
                    409,
                    {
                        "error": {
                            "type": "conflict",
                            "code": "conversation_locked",
                            "message": "Conversation is locked \u2014 task is in_progress",
                        }
                    },
                )
            return Response(200, {"id": "response-after-lock"})

        def get(endpoint, **_kwargs):
            retrieved.append(endpoint)
            self.assertEqual(endpoint, "http://127.0.0.1:1/responses/response-start")
            return Response(
                200,
                pending_hosted_response(
                    case.id, binding.conversation_id, "response-start", "call-lock-resume"
                ),
            )

        journal = PostgresOperationJournal(self.store)
        client = ResponsesClient(
            "http://127.0.0.1:1/responses",
            journal,
            token_provider=Token(),
            post=post,
            get=get,
        )
        client.start(operation_id=f"case:{case.id}:start", binding=binding, case_id=str(case.id))
        arguments = {
            "operation_id": operation_id,
            "binding": binding,
            "request_id": "request-1",
            "decision": {
                "case_id": str(case.id),
                "conversation_id": binding.conversation_id,
                "channel": HOSTED_CHANNEL,
                "handle": "request-1",
                "decision": "approved",
            },
        }
        with patch("order_resolution_hosted.client.time.sleep"):
            self.assertEqual(client.resume(**arguments), "response-after-lock")
            self.assertEqual(client.resume(**arguments), "response-after-lock")
        self.assertEqual(len(sent), 2)
        self.assertEqual(len(starts), 1)
        self.assertEqual(len(retrieved), 1)
        self.assertEqual(sent[0], sent[1])
        self.assertEqual(sent[0]["input"][0]["call_id"], "call-lock-resume")
        self.assertEqual(json.loads(sent[0]["input"][0]["output"])["handle"], "request-1")
        record = journal.get(operation_id)
        self.assertEqual(
            (record.status, record.remote_id),
            (OperationStatus.ACKNOWLEDGED, "response-after-lock"),
        )
        with self.store.connect() as connection:
            count = connection.execute(
                "SELECT count(*) AS count FROM order_resolution_hosted_operations "
                "WHERE operation_id = %s",
                (operation_id,),
            ).fetchone()["count"]
        self.assertEqual(count, 1)

    def test_hosted_lost_ack_survives_restart_and_requires_reconciliation(self):
        from order_resolution_hosted.client import (
            AmbiguousCreate,
            ConversationBinding,
            OperationStatus,
            ResponsesClient,
        )

        from app.order_resolution.hosted_journal import PostgresOperationJournal

        _, case, _ = self.hosted_case("ORDER-JOURNAL-LOST-ACK", "79.00")
        operation_id = f"case:{case.id}:start"
        binding = ConversationBinding("conversation-lost-ack")
        sent = []

        class Token:
            def authorization_header(self):
                return "Bearer test"

        def lost_ack(*_args, **kwargs):
            sent.append(kwargs["json"])
            raise TimeoutError("ack lost after remote acceptance")

        def make_client(store):
            return ResponsesClient(
                "http://127.0.0.1:1/responses",
                PostgresOperationJournal(store),
                token_provider=Token(),
                post=lost_ack,
            )

        with self.assertRaises(AmbiguousCreate):
            make_client(self.store).start(
                operation_id=operation_id, binding=binding, case_id=str(case.id)
            )
        restarted = OrderResolutionStore(self.settings.database_url)
        self.addCleanup(restarted.close)
        client = make_client(restarted)
        journal = PostgresOperationJournal(restarted)
        self.assertEqual(journal.get(operation_id).status, OperationStatus.UNKNOWN)
        with self.assertRaises(AmbiguousCreate):
            client.start(operation_id=operation_id, binding=binding, case_id=str(case.id))
        self.assertEqual(len(sent), 1)
        self.assertEqual(
            client.reconcile_acknowledgment(operation_id, []).status,
            OperationStatus.UNKNOWN,
        )
        with self.assertRaises(AmbiguousCreate):
            client.start(operation_id=operation_id, binding=binding, case_id=str(case.id))
        reconciled = client.reconcile_acknowledgment(operation_id, ["remote-confirmed"])
        self.assertEqual(
            (reconciled.status, reconciled.remote_id),
            (OperationStatus.ACKNOWLEDGED, "remote-confirmed"),
        )
        self.assertEqual(
            client.start(operation_id=operation_id, binding=binding, case_id=str(case.id)),
            "remote-confirmed",
        )
        self.assertEqual(len(sent), 1)
        with self.store.connect() as connection:
            rows = connection.execute(
                "SELECT status, remote_id FROM order_resolution_hosted_operations "
                "WHERE operation_id = %s",
                (operation_id,),
            ).fetchall()
        self.assertEqual(
            [(row["status"], row["remote_id"]) for row in rows],
            [("acknowledged", "remote-confirmed")],
        )

    def test_hosted_concurrent_first_use_claim_sends_at_most_once(self):
        from order_resolution_hosted.client import (
            AmbiguousCreate,
            ConversationBinding,
            OperationStatus,
            ResponsesClient,
        )

        from app.order_resolution.hosted_journal import PostgresOperationJournal

        _, case, _ = self.hosted_case("ORDER-JOURNAL-RACE", "79.00")
        operation_id = f"case:{case.id}:start"
        barrier = threading.Barrier(2)
        entered = threading.Event()
        release = threading.Event()
        calls = []

        class RacingJournal(PostgresOperationJournal):
            def get(self, operation_id):
                result = super().get(operation_id)
                barrier.wait(timeout=10)
                return result

        class Token:
            def authorization_header(self):
                return "Bearer test"

        class Response:
            status_code = 200

            def json(self):
                return {"id": "race-response"}

        def post(*_args, **_kwargs):
            calls.append(1)
            entered.set()
            if not release.wait(timeout=10):
                raise TimeoutError("test release timed out")
            return Response()

        def attempt():
            store = OrderResolutionStore(self.settings.database_url)
            try:
                client = ResponsesClient(
                    "http://127.0.0.1:1/responses",
                    RacingJournal(store),
                    token_provider=Token(),
                    post=post,
                )
                try:
                    return client.start(
                        operation_id=operation_id,
                        binding=ConversationBinding("race-conversation"),
                        case_id=str(case.id),
                    )
                except AmbiguousCreate:
                    return "unknown"
            finally:
                store.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(attempt) for _ in range(2)]
            try:
                self.assertTrue(entered.wait(timeout=10))
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline:
                    if (
                        PostgresOperationJournal(self.store).get(operation_id).status
                        is OperationStatus.UNKNOWN
                    ):
                        break
                    time.sleep(0.01)
                else:
                    self.fail("Concurrent loser did not mark the pending claim unknown")
            finally:
                release.set()
            results = [future.result(timeout=10) for future in futures]
        self.assertCountEqual(results, ["unknown", "race-response"])
        self.assertEqual(len(calls), 1)
        record = PostgresOperationJournal(self.store).get(operation_id)
        self.assertEqual(
            (record.status, record.remote_id),
            (OperationStatus.ACKNOWLEDGED, "race-response"),
        )
        with self.store.connect() as connection:
            count = connection.execute(
                "SELECT count(*) AS count FROM order_resolution_hosted_operations "
                "WHERE operation_id = %s",
                (operation_id,),
            ).fetchone()["count"]
        self.assertEqual(count, 1)

    def test_legacy_hosted_unbound_pending_approval_is_repaired_once(self):
        owner, case, _ = self.hosted_case("ORDER-LEGACY-HOSTED", "185.00")
        request_id = f"case:{case.id}:approval:v1"
        PostgresHostedAuthorityBindings(self.store).bind_start(
            case.id,
            owner,
            conversation_id="legacy-conversation",
            channel=HOSTED_CHANNEL,
        )
        with self.store.connect() as connection:
            connection.execute(
                "UPDATE wf_cases SET status = 'pending', request_id = %s WHERE id = %s",
                (request_id, case.id),
            )
            connection.execute(
                "UPDATE order_resolution_hosted_bindings SET hosted_status = 'pending', "
                "pending_request_id = %s WHERE case_id = %s",
                (request_id, case.id),
            )
        self.assertIsNone(self.store.get_current_proposal(str(case.id)).decision_handle_digest)
        with self.assertRaises(Conflict):
            self.store.prepare_hosted_approval(
                case.id, request_id + "-wrong", channel=HOSTED_CHANNEL
            )
        self.assertIsNone(self.store.get_current_proposal(str(case.id)).decision_handle_digest)
        restarted = OrderResolutionStore(self.settings.database_url)
        self.addCleanup(restarted.close)
        repaired = restarted.prepare_hosted_approval(case.id, request_id, channel=HOSTED_CHANNEL)
        self.assertEqual(
            repaired.decision_handle_digest,
            hashlib.sha256(request_id.encode()).hexdigest(),
        )
        self.assertEqual(repaired.decision_channel, HOSTED_CHANNEL)
        self.assertIsNotNone(repaired.decision_expires_at)
        self.assertEqual(
            restarted.prepare_hosted_approval(case.id, request_id, channel=HOSTED_CHANNEL),
            repaired,
        )
        with self.store.connect() as connection:
            events = connection.execute(
                "SELECT count(*) AS count FROM wf_audit "
                "WHERE case_id = %s AND event = 'hosted_request_saved'",
                (case.id,),
            ).fetchone()["count"]
        self.assertEqual(events, 0)

    def test_hosted_graph_commit_requires_auth_and_authoritative_exact_result(self):
        source = OrderResolutionRules().normalize_input(
            payload("ORDER-GRAPH-COMMIT", "185.00", 5, [late_policy()])
        )
        owner = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        case = self.store.create(
            owner,
            REVIEWER,
            source,
            "graph-commit",
            hashlib.sha256(b"graph-commit").hexdigest(),
        )
        conversation_id = "conversation-graph-commit"
        PostgresHostedAuthorityBindings(self.store).bind_start(
            case.id, owner, conversation_id=conversation_id, channel=HOSTED_CHANNEL
        )
        candidate = OrderResolutionRules().validate(source)
        binding = {
            "platform_user_id": "synthetic-platform-user",
            "platform_session_id": "synthetic-platform-session",
            "platform_call_id": "synthetic-platform-call",
            "conversation_id": conversation_id,
            "channel": HOSTED_CHANNEL,
        }
        url = f"/api/internal/hosted/v1/cases/{case.id}/resolution/commit"
        headers = self.headers(self.service_token, f"case:{case.id}:resolution")
        with self.client() as client:
            unauthenticated = client.post(
                url,
                headers=self.headers(self.owner_token, f"case:{case.id}:resolution"),
                json={**binding, "candidate": candidate},
            )
            self.assertEqual(unauthenticated.status_code, 401, unauthenticated.text)
            wrong_binding = client.post(
                url,
                headers=headers,
                json={**binding, "conversation_id": "other", "candidate": candidate},
            )
            self.assertEqual(wrong_binding.status_code, 403, wrong_binding.text)
            altered = {
                **candidate,
                "proposal": {**candidate["proposal"], "approval_required": False},
            }
            tampered = client.post(
                url,
                headers=self.headers(self.service_token, f"case:{case.id}:tampered"),
                json={**binding, "candidate": altered},
            )
            self.assertEqual(tampered.status_code, 409, tampered.text)
            committed = client.post(url, headers=headers, json={**binding, "candidate": candidate})
            replay = client.post(url, headers=headers, json={**binding, "candidate": candidate})
            self.assertEqual(committed.status_code, 200, committed.text)
            self.assertEqual(replay.status_code, 200, replay.text)
            self.assertEqual(committed.json(), replay.json())
            self.assertEqual(committed.json()["payload"], candidate)
            conflict = client.post(url, headers=headers, json={**binding, "candidate": altered})
            self.assertEqual(conflict.status_code, 409, conflict.text)
        self.assertTrue(self.store.get_current_proposal(str(case.id)).approval_required)
        self.assertEqual(self.durability_counts(case.id)["effect_claims"], 0)
        self.assertEqual(self.durability_counts(case.id)["synthetic_effects"], 0)

    def test_hosted_graph_failure_commits_without_approval_or_effect(self):
        source = OrderResolutionRules().normalize_input(payload("ORDER-GRAPH-FAIL", "79.00", 4, []))
        owner = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        case = self.store.create(
            owner,
            REVIEWER,
            source,
            "graph-failure",
            hashlib.sha256(b"graph-failure").hexdigest(),
        )
        conversation_id = "conversation-graph-failure"
        PostgresHostedAuthorityBindings(self.store).bind_start(
            case.id, owner, conversation_id=conversation_id, channel=HOSTED_CHANNEL
        )
        body = {
            "platform_user_id": "synthetic-platform-user",
            "platform_session_id": "synthetic-platform-session",
            "platform_call_id": "synthetic-platform-call",
            "conversation_id": conversation_id,
            "channel": HOSTED_CHANNEL,
            "candidate": OrderResolutionRules().validate(source),
        }
        url = f"/api/internal/hosted/v1/cases/{case.id}/resolution/commit"
        headers = self.headers(self.service_token, f"case:{case.id}:resolution")
        with self.client() as client:
            result = client.post(url, headers=headers, json=body)
            replay = client.post(url, headers=headers, json=body)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertEqual(result.json()["failure_code"], "policy_evidence_missing")
        self.assertEqual(result.json()["status"], "failed")
        self.assertEqual(self.durability_counts(case.id)["effect_claims"], 0)
        self.assertEqual(self.durability_counts(case.id)["synthetic_effects"], 0)
        self.assertIsNone(self.store.get(case.id).request_id)

    def test_hosted_native_graph_over_authenticated_api_and_postgres(self):
        from urllib.parse import urlsplit

        from agent_framework import InMemoryCheckpointStorage

        from app.domain.policy import CaseAccessPolicy
        from app.order_resolution.events import decode_event_cursor
        from app.order_resolution.hosted_journal import PostgresOperationJournal
        from app.order_resolution.workflow import OrderResolutionDecision
        from order_resolution_hosted.bridge import ResponsesWorkflowHost
        from order_resolution_hosted.client import ConversationBinding, ResponsesClient

        configured_source = os.environ.get("ORDER_RESOLUTION_AGENT_A_SOURCE")
        candidates = (
            [Path(configured_source)]
            if configured_source
            else [
                Path(__file__).resolve().parents[2] / "hosted-agent" / "src",
                Path(__file__).resolve().parents[3] / "hosted-agent" / "src",
            ]
        )
        source = next(
            (
                path / "order_resolution_hosted"
                for path in candidates
                if (path / "order_resolution_hosted" / "application.py").is_file()
            ),
            None,
        )
        self.assertIsNotNone(source, "The hosted-agent source is required for this graph test.")
        name = f"_hosted_graph_test_{uuid4().hex}"
        spec = importlib.util.spec_from_file_location(
            name,
            source / "__init__.py",
            submodule_search_locations=[str(source)],
        )
        self.assertIsNotNone(spec)
        package = importlib.util.module_from_spec(spec)
        sys.modules[name] = package

        def unload_hosted_test_package():
            for module in list(sys.modules):
                if module == name or module.startswith(name + "."):
                    del sys.modules[module]

        self.addCleanup(unload_hosted_test_package)
        spec.loader.exec_module(package)
        application_module = importlib.import_module(f"{name}.application")
        business_module = importlib.import_module(f"{name}.business")
        observability_module = importlib.import_module(f"{name}.observability")
        observations_module = importlib.import_module(f"{name}.observations")
        CallerContext = application_module.CallerContext
        GeneratedOrderResolutionApplication = application_module.GeneratedOrderResolutionApplication
        HttpHostedBusinessStore = business_module.HttpHostedBusinessStore

        owner = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        reviewer = Principal(
            TENANT,
            REVIEWER,
            frozenset({"workflow.read", "workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )
        token = self.service_token

        class StaticTokenProvider:
            @staticmethod
            def authorization_header():
                return f"Bearer {token}"

        async def collect(stream):
            return [event async for event in stream]

        with self.client() as client:

            def request(method, url, *, headers, json, timeout):
                return client.request(method, urlsplit(url).path, headers=headers, json=json)

            with self.store.connect() as connection:
                connection.execute(
                    """
                    CREATE TABLE test_graph_projection_transactions (
                        case_id uuid NOT NULL, kind text NOT NULL, transaction_id bigint NOT NULL
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE FUNCTION test_capture_graph_projection_transaction()
                    RETURNS trigger LANGUAGE plpgsql AS $$
                    DECLARE kind text;
                    BEGIN
                        IF TG_TABLE_NAME = 'order_resolution_decisions' THEN
                            kind := 'decision:row';
                        ELSIF TG_TABLE_NAME = 'order_resolution_effects' THEN
                            kind := 'effect:row:' || NEW.status;
                        ELSIF NEW.event_type = 'decision.recorded' THEN
                            kind := 'decision:event';
                        ELSIF NEW.event_type = 'effect.status' THEN
                            kind := 'effect:event:' || (NEW.body->>'status');
                        END IF;
                        IF kind IS NOT NULL THEN
                            INSERT INTO test_graph_projection_transactions
                            VALUES (NEW.case_id, kind, txid_current());
                        END IF;
                        RETURN NEW;
                    END;
                    $$
                    """
                )
                for statement in (
                    """
                    CREATE TRIGGER test_graph_decision_transaction
                    AFTER INSERT ON order_resolution_decisions
                    FOR EACH ROW EXECUTE FUNCTION test_capture_graph_projection_transaction()
                    """,
                    """
                    CREATE TRIGGER test_graph_effect_insert_transaction
                    AFTER INSERT ON order_resolution_effects
                    FOR EACH ROW EXECUTE FUNCTION test_capture_graph_projection_transaction()
                    """,
                    """
                    CREATE TRIGGER test_graph_effect_update_transaction
                    AFTER UPDATE OF status ON order_resolution_effects
                    FOR EACH ROW WHEN (OLD.status IS DISTINCT FROM NEW.status)
                    EXECUTE FUNCTION test_capture_graph_projection_transaction()
                    """,
                    """
                    CREATE TRIGGER test_graph_event_transaction
                    AFTER INSERT ON order_resolution_events
                    FOR EACH ROW EXECUTE FUNCTION test_capture_graph_projection_transaction()
                    """,
                ):
                    connection.execute(statement)

            previous_cursor = None
            stranger_token = self.tokens.token(subject=str(uuid4()), scopes="workflow.read")
            failure_evidence = {
                "failed": ([], "policy_evidence_missing"),
                "failed_conflict": ([late_policy(), late_policy()], "policy_evidence_conflict"),
                "failed_invalid": (
                    [{**late_policy(), "current": False}],
                    "policy_evidence_invalid",
                ),
            }
            for outcome in (
                "automatic",
                "approved",
                "rejected",
                "failed",
                "failed_conflict",
                "failed_invalid",
            ):
                with self.subTest(outcome=outcome):
                    failed = outcome in failure_evidence
                    source = OrderResolutionRules().normalize_input(
                        payload(
                            f"ORDER-HOSTED-GRAPH-{outcome.upper()}",
                            "79.00" if outcome == "automatic" or failed else "185.00",
                            4,
                            failure_evidence[outcome][0] if failed else [late_policy()],
                        )
                    )
                    case = self.store.create(
                        owner,
                        REVIEWER,
                        source,
                        f"hosted-graph-{outcome}",
                        hashlib.sha256(outcome.encode()).hexdigest(),
                    )
                    conversation_id = f"synthetic-conversation-{outcome}"
                    authority = PostgresHostedAuthorityBindings(self.store)
                    authority.bind_start(
                        case.id,
                        owner,
                        conversation_id=conversation_id,
                        channel=HOSTED_CHANNEL,
                    )
                    storage = InMemoryCheckpointStorage()
                    api = HttpHostedBusinessStore(
                        "http://127.0.0.1/api/internal/hosted/v1",
                        StaticTokenProvider(),
                        request=request,
                    )
                    app = GeneratedOrderResolutionApplication(
                        store=api,
                        action=object(),
                        policy=CaseAccessPolicy(),
                        identity_bindings=api,
                        workflow_factory=lambda store, action, _: (
                            build_order_resolution_workflow(store, action, storage)
                        ),
                    )
                    caller = CallerContext("synthetic-workload", "session", "start")
                    workflow = app.build_workflow(caller, conversation_id)
                    hook = observability_module.InvokeAgentSpanHook({})

                    @contextmanager
                    def observe_invocation():
                        hook.on_span_start("create_response", {})
                        try:
                            yield
                        except BaseException as error:
                            hook.on_span_end("create_response", {}, error)
                            raise
                        else:
                            hook.on_span_end("create_response", {}, None)

                    with observe_invocation():
                        message = app.authorize_start(caller, conversation_id, case.id)
                        events = asyncio.run(collect(workflow.run(message, stream=True)))
                    invoked = [
                        event.executor_id for event in events if event.type == "executor_invoked"
                    ]
                    self.assertEqual(
                        invoked,
                        ["triage", "policy", "resolution"] + ([] if failed else ["hitl"]),
                    )
                    requests = [event for event in events if event.type == "request_info"]

                    pending_cursor = None
                    if outcome in ("approved", "rejected"):
                        self.assertEqual(len(requests), 1)
                        request_id = requests[0].request_id
                        checkpoint_id = workflow.get_last_checkpoint_id()
                        self.assertEqual(self.store.get(case.id).status, "pending")
                        self.assertEqual(self.durability_counts(case.id)["effect_claims"], 0)
                        pending = client.get(
                            f"/api/studio/cases/{case.id}/events",
                            headers=self.headers(self.owner_token),
                            params={"schema_version": 2},
                        )
                        self.assertEqual(pending.status_code, 200, pending.text)
                        pending_body = pending.json()
                        self.assertFalse(pending_body["has_more"])
                        pending_cursor = pending_body["next_cursor"]
                        self.assertIsNotNone(pending_cursor)
                        self.assertFalse(
                            any(
                                event["type"] in ("decision.recorded", "effect.status")
                                for event in pending_body["items"]
                            )
                        )
                        self.assertEqual(
                            [
                                event["data"]["status"]
                                for event in pending_body["items"]
                                if event["type"] == "case.status"
                            ][-1],
                            "pending",
                        )
                        proposal = self.store.get_current_proposal(str(case.id))
                        command = DecisionCommand(
                            case_id=str(case.id),
                            proposal_version=proposal.proposal_version,
                            action=proposal.action,
                            destination_id=proposal.destination_id,
                            handle=request_id,
                            decision=Decision(outcome),
                            scope="workflow.approve",
                            channel=HOSTED_CHANNEL,
                        )
                        authority.bind_resume(
                            case.id,
                            reviewer,
                            conversation_id=conversation_id,
                            channel=HOSTED_CHANNEL,
                            decision_command=command,
                        )
                        resume_caller = CallerContext("synthetic-workload", "session", "resume")
                        response = OrderResolutionDecision(
                            case_id=case.id,
                            proposal_version=proposal.proposal_version,
                            action=proposal.action,
                            destination_id=proposal.destination_id,
                            handle=request_id,
                            channel=HOSTED_CHANNEL,
                            decision=outcome,
                            conversation_id=conversation_id,
                            session_id=resume_caller.session_id,
                        )
                        with self.assertRaises(PermissionError), observe_invocation():
                            authorized = app.authorize_resume(
                                resume_caller, conversation_id, request_id, response
                            )
                            restored = app.build_workflow(resume_caller, conversation_id)
                            restored_events = asyncio.run(
                                collect(restored.run(checkpoint_id=checkpoint_id, stream=True))
                            )
                            self.assertEqual(
                                [
                                    event.request_id
                                    for event in restored_events
                                    if event.type == "request_info"
                                ],
                                [request_id],
                            )
                            invalid = authorized.model_copy(
                                update={"destination_id": "different-destination"}
                            )
                            asyncio.run(
                                collect(restored.run(responses={request_id: invalid}, stream=True))
                            )
                        self.assertEqual(self.durability_counts(case.id)["effect_claims"], 0)
                        for attempt in range(2):
                            with observe_invocation():
                                if attempt == 0:
                                    authorized = app.authorize_resume(
                                        resume_caller, conversation_id, request_id, response
                                    )
                                else:
                                    observations_module.bind_invocation(
                                        api, case.id, conversation_id, "resume"
                                    )
                                restored = app.build_workflow(resume_caller, conversation_id)
                                asyncio.run(
                                    collect(restored.run(checkpoint_id=checkpoint_id, stream=True))
                                )
                                resumed = asyncio.run(
                                    collect(
                                        restored.run(
                                            responses={request_id: authorized}, stream=True
                                        )
                                    )
                                )
                            self.assertEqual(
                                [
                                    event.executor_id
                                    for event in resumed
                                    if event.type == "executor_invoked"
                                ],
                                ["hitl"],
                            )
                    else:
                        self.assertEqual(requests, [])

                    if failed:
                        operation_id = f"case:{case.id}:start"
                        response_id = f"resp_synthetic_graph_{outcome}"
                        outputs = [event.data for event in events if event.type == "output"]
                        self.assertEqual(
                            outputs,
                            [
                                {
                                    "case_id": str(case.id),
                                    "decision": "failed",
                                    "failure_code": failure_evidence[outcome][1],
                                }
                            ],
                        )
                        self.assertFalse(self.store.get(case.id).execution_complete)
                        # The pinned hosted SDK suite verifies this response envelope separately.
                        response_body = {
                            "id": response_id,
                            "status": "completed",
                            "conversation": {"id": conversation_id},
                            "metadata": {"operation_id": operation_id},
                            "output": [{"type": "structured_outputs", "output": outputs[0]}],
                        }

                        class Response:
                            status_code = 200

                            def __init__(self, value):
                                self.value = value

                            def json(self):
                                return self.value

                        responses = ResponsesClient(
                            "https://example.test/agents/order/endpoint/responses?api-version=v1",
                            PostgresOperationJournal(self.store),
                            token_provider=StaticTokenProvider(),
                            post=lambda *_args, **_kwargs: Response({"id": response_id}),
                            get=lambda *_args, **_kwargs: Response(response_body),
                        )
                        responses.start(
                            operation_id=operation_id,
                            binding=ConversationBinding(conversation_id),
                            case_id=str(case.id),
                        )
                        client.app.state.service = OrderResolutionService(
                            self.store,
                            ResponsesWorkflowHost(responses, authority),
                            OrderResolutionRules(),
                            CaseAccessPolicy(),
                            hosted_mode=True,
                        )
                        read = client.get(
                            f"/api/cases/{case.id}", headers=self.headers(self.owner_token)
                        )
                        self.assertEqual(read.status_code, 200, read.text)
                        self.assertTrue(read.json()["execution_complete"])

                    stored = self.store.get(case.id)
                    self.assertTrue(stored.execution_complete)
                    self.assertIsNone(stored.checkpoint_id)
                    self.assertIsNone(stored.terminal_checkpoint_id)
                    self.assertEqual(
                        stored.status,
                        "completed"
                        if outcome in ("automatic", "approved")
                        else "failed"
                        if failed
                        else outcome,
                    )
                    if failed:
                        self.assertEqual(stored.failure_code, failure_evidence[outcome][1])
                    expected_effects = 1 if outcome in ("automatic", "approved") else 0
                    counts = self.durability_counts(case.id)
                    self.assertEqual(counts["effect_claims"], expected_effects)
                    self.assertEqual(counts["synthetic_effects"], expected_effects)
                    replay = client.get(
                        f"/api/studio/cases/{case.id}/events",
                        headers=self.headers(self.owner_token),
                        params={"schema_version": 2},
                    )
                    self.assertEqual(replay.status_code, 200, replay.text)
                    replay_body = replay.json()
                    self.assertEqual(replay_body["schema_version"], "workflow-events/2")
                    self.assertFalse(replay_body["has_more"])
                    replay_items = replay_body["items"]
                    positions = [
                        decode_event_cursor(case.id, event["cursor"]) for event in replay_items
                    ]
                    self.assertEqual(positions, list(range(1, len(replay_items) + 1)))
                    self.assertEqual(
                        len({event["event_id"] for event in replay_items}), len(replay_items)
                    )
                    self.assertEqual(replay_items[0]["type"], "case.created")
                    with self.store.connect() as connection:
                        persisted = connection.execute(
                            """
                            SELECT position, event_id, event_type, body
                            FROM order_resolution_events WHERE case_id = %s ORDER BY position
                            """,
                            (case.id,),
                        ).fetchall()
                        decisions = connection.execute(
                            """
                            SELECT decision FROM order_resolution_decisions WHERE case_id = %s
                            """,
                            (case.id,),
                        ).fetchall()
                        effects = connection.execute(
                            """
                            SELECT status, action, proposal_version
                            FROM order_resolution_effects WHERE case_id = %s
                            """,
                            (case.id,),
                        ).fetchall()
                        transactions = connection.execute(
                            """
                            SELECT kind, transaction_id FROM test_graph_projection_transactions
                            WHERE case_id = %s
                            """,
                            (case.id,),
                        ).fetchall()
                    self.assertEqual(
                        [
                            (position, event["event_id"], event["type"], event["data"])
                            for position, event in zip(positions, replay_items, strict=True)
                        ],
                        [
                            (row["position"], str(row["event_id"]), row["event_type"], row["body"])
                            for row in persisted
                        ],
                    )
                    expected_decisions = [outcome] if outcome in ("approved", "rejected") else []
                    self.assertEqual([row["decision"] for row in decisions], expected_decisions)
                    projected_decisions = [
                        event for event in replay_items if event["type"] == "decision.recorded"
                    ]
                    self.assertEqual(
                        [event["data"]["decision"] for event in projected_decisions],
                        expected_decisions,
                    )
                    projected_effects = [
                        event for event in replay_items if event["type"] == "effect.status"
                    ]
                    self.assertEqual(
                        [event["data"]["status"] for event in projected_effects],
                        ["claimed", "verified"] if expected_effects else [],
                    )
                    self.assertEqual(len(effects), expected_effects)
                    if effects:
                        self.assertEqual(projected_effects[-1]["data"], effects[0])
                    transaction_ids = {row["kind"]: row["transaction_id"] for row in transactions}
                    expected_pairs = []
                    if expected_decisions:
                        expected_pairs.append(("decision:row", "decision:event"))
                    if expected_effects:
                        expected_pairs.extend(
                            [
                                ("effect:row:claimed", "effect:event:claimed"),
                                ("effect:row:verified", "effect:event:verified"),
                            ]
                        )
                    self.assertEqual(len(transactions), len(expected_pairs) * 2)
                    self.assertEqual(len(transaction_ids), len(transactions))
                    for row_kind, event_kind in expected_pairs:
                        self.assertEqual(transaction_ids[row_kind], transaction_ids[event_kind])
                    statuses = [
                        event["data"] for event in replay_items if event["type"] == "case.status"
                    ]
                    self.assertEqual(
                        statuses[-1],
                        {
                            "status": stored.status,
                            "execution_complete": stored.execution_complete,
                            "failure_code": stored.failure_code,
                        },
                    )
                    if pending_cursor is not None:
                        pending_position = decode_event_cursor(case.id, pending_cursor)
                        self.assertGreater(
                            decode_event_cursor(case.id, projected_decisions[0]["cursor"]),
                            pending_position,
                        )
                        if projected_effects:
                            self.assertGreater(
                                decode_event_cursor(case.id, projected_effects[0]["cursor"]),
                                decode_event_cursor(case.id, projected_decisions[0]["cursor"]),
                            )
                        resumed_page = client.get(
                            f"/api/studio/cases/{case.id}/events",
                            headers=self.headers(self.owner_token),
                            params={"schema_version": 2, "after": pending_cursor},
                        )
                        self.assertEqual(resumed_page.status_code, 200, resumed_page.text)
                        self.assertEqual(
                            resumed_page.json()["items"],
                            [
                                event
                                for position, event in zip(positions, replay_items, strict=True)
                                if position > pending_position
                            ],
                        )
                    self.assertEqual(
                        client.get(
                            f"/api/studio/cases/{case.id}/events",
                            params={"schema_version": 2},
                        ).status_code,
                        401,
                    )
                    self.assertEqual(
                        client.get(
                            f"/api/studio/cases/{case.id}/events",
                            headers=self.headers(stranger_token),
                            params={"schema_version": 2},
                        ).status_code,
                        403,
                    )
                    if previous_cursor is not None:
                        self.assertEqual(
                            client.get(
                                f"/api/studio/cases/{case.id}/events",
                                headers=self.headers(self.owner_token),
                                params={"schema_version": 2, "after": previous_cursor},
                            ).status_code,
                            422,
                        )
                    previous_cursor = replay_body["next_cursor"]
                    executor_events = [
                        event["data"]
                        for event in replay_body["items"]
                        if event["type"] == "executor.observed"
                    ]
                    expected = [
                        (stage, state)
                        for stage in (
                            ["triage", "policy", "resolution"] + ([] if failed else ["hitl"])
                        )
                        for state in ("started", "succeeded")
                    ]
                    if outcome in ("approved", "rejected"):
                        expected += [
                            ("hitl", "started"),
                            ("hitl", "failed"),
                            ("hitl", "started"),
                            ("hitl", "succeeded"),
                            ("hitl", "started"),
                            ("hitl", "succeeded"),
                        ]
                    self.assertEqual(
                        [(event["executor_id"], event["state"]) for event in executor_events],
                        expected,
                    )
                    self.assertTrue(
                        all(event["provenance"] == "executor_callback" for event in executor_events)
                    )
                    for index in range(0, len(executor_events), 2):
                        started, finished = executor_events[index : index + 2]
                        self.assertEqual(
                            started["executor_instance_id"], finished["executor_instance_id"]
                        )
                        self.assertEqual(started["invocation_id"], finished["invocation_id"])
                    legacy = client.get(
                        f"/api/studio/cases/{case.id}/events",
                        headers=self.headers(self.owner_token),
                    )
                    self.assertEqual(legacy.status_code, 200, legacy.text)
                    self.assertNotIn(
                        "executor.observed", {event["type"] for event in legacy.json()["items"]}
                    )

    def test_hosted_shared_approval_uses_case_policy_and_authenticated_human_binding(self):
        owner, case, proposal = self.hosted_shared_case("ORDER-HOSTED-SHARED", "185.00")
        case_id = case.id
        conversation_id = "conversation-hosted-shared"
        request_id = f"case:{case_id}:approval:v1"
        binding = {
            "platform_user_id": "platform-user",
            "platform_session_id": f"case:{case_id}",
            "platform_call_id": "platform-call",
            "conversation_id": conversation_id,
            "channel": HOSTED_CHANNEL,
        }
        base = f"/api/internal/hosted/v1/cases/{case_id}"
        client = self.client()
        self.addCleanup(client.close)
        headers = self.headers(self.service_token)
        authority = PostgresHostedAuthorityBindings(self.store)
        authority.bind_start(
            case_id,
            owner,
            conversation_id=conversation_id,
            channel=HOSTED_CHANNEL,
        )
        started = client.post(
            f"{base}/bindings/start",
            headers=self.headers(self.service_token, f"case:{case_id}:bind-start"),
            json=binding,
        )
        self.assertEqual(started.status_code, 200, started.text)
        self.assertEqual(started.json()["subject"], OWNER)

        read_binding = {**binding, "binding_kind": "owner"}
        read = client.post(f"{base}/read", headers=headers, json=read_binding)
        self.assertEqual(read.status_code, 200, read.text)
        self.assertEqual(
            (read.json()["approval_mode"], read.json()["reviewer_id"]),
            ("app_users", None),
        )
        persisted_proposal = client.post(
            f"{base}/proposal/read",
            headers=headers,
            json=read_binding,
        )
        self.assertEqual(persisted_proposal.status_code, 200, persisted_proposal.text)
        self.assertEqual(persisted_proposal.json()["approval_mode"], "app_users")
        self.assertEqual(persisted_proposal.json()["reviewer_id"], None)

        prepared = client.post(
            f"{base}/approvals/prepare",
            headers=self.headers(self.service_token, f"case:{case_id}:approval:{request_id}"),
            json={**binding, "request_id": request_id},
        )
        self.assertEqual(prepared.status_code, 200, prepared.text)
        proposal = self.store.get_current_proposal(str(case_id))
        command = DecisionCommand(
            case_id=str(case_id),
            proposal_version=proposal.proposal_version,
            action=proposal.action,
            destination_id=proposal.destination_id,
            handle=request_id,
            decision=Decision.APPROVED,
            scope="workflow.approve",
            channel=HOSTED_CHANNEL,
        )
        with self.assertRaises(AccessDenied):
            authority.bind_resume(
                case_id,
                Principal(
                    "other-tenant",
                    OWNER,
                    owner.scopes,
                    owner.roles,
                ),
                conversation_id=conversation_id,
                channel=HOSTED_CHANNEL,
                decision_command=command,
            )
        with self.assertRaises(AccessDenied):
            authority.bind_resume(
                case_id,
                Principal(
                    TENANT,
                    OWNER,
                    frozenset({"workflow.read", "workflow.approve"}),
                    frozenset({"Workflow.User"}),
                ),
                conversation_id=conversation_id,
                channel=HOSTED_CHANNEL,
                decision_command=command,
            )
        for stale_command in (
            DecisionCommand(
                case_id=str(case_id),
                proposal_version=command.proposal_version,
                action=command.action,
                destination_id=command.destination_id,
                handle="stale-request",
                decision=command.decision,
                scope=command.scope,
                channel=command.channel,
            ),
            DecisionCommand(
                case_id=str(case_id),
                proposal_version=command.proposal_version + 1,
                action=command.action,
                destination_id=command.destination_id,
                handle=command.handle,
                decision=command.decision,
                scope=command.scope,
                channel=command.channel,
            ),
        ):
            with self.assertRaises(AccessDenied):
                authority.bind_resume(
                    case_id,
                    owner,
                    conversation_id=conversation_id,
                    channel=HOSTED_CHANNEL,
                    decision_command=stale_command,
                )
        with self.assertRaises(AccessDenied):
            authority.bind_resume(
                case_id,
                owner,
                conversation_id="different-conversation",
                channel=HOSTED_CHANNEL,
                decision_command=command,
            )
        self.assertEqual(self.store.get(case_id).status, "pending")
        with self.assertRaises(Conflict):
            self.store.apply_once(case_id, True, object())

        authority.bind_resume(
            case_id,
            owner,
            conversation_id=conversation_id,
            channel=HOSTED_CHANNEL,
            decision_command=command,
        )
        with self.store.connect() as connection:
            row = connection.execute(
                """
                SELECT subject_id, principal_kind FROM order_resolution_hosted_bindings
                WHERE case_id = %s
                """,
                (case_id,),
            ).fetchone()
        self.assertEqual((row["subject_id"], row["principal_kind"]), (OWNER, "approver"))
        resume_binding = client.post(
            f"{base}/bindings/resume",
            headers=self.headers(self.service_token, f"case:{case_id}:bind-resume"),
            json=binding,
        )
        self.assertEqual(resume_binding.status_code, 200, resume_binding.text)
        self.assertEqual(resume_binding.json()["subject"], OWNER)

        decision_body = {
            **binding,
            "proposal_version": proposal.proposal_version,
            "action": proposal.action,
            "destination_id": proposal.destination_id,
            "handle": request_id,
            "decision": "approved",
        }
        decision_key = f"case:{case_id}:decision:{proposal.proposal_version}:approved"
        decided = client.post(
            f"{base}/decisions/claim",
            headers=self.headers(self.service_token, decision_key),
            json=decision_body,
        )
        replay = client.post(
            f"{base}/decisions/claim",
            headers=self.headers(self.service_token, decision_key),
            json={**decision_body, "platform_call_id": "decision-replay"},
        )
        self.assertEqual(decided.status_code, 200, decided.text)
        self.assertEqual(replay.json(), decided.json())
        with self.assertRaises(Conflict):
            self.store.bind_hosted_resume_authority(
                case_id,
                Principal(
                    TENANT,
                    "another-user",
                    owner.scopes,
                    owner.roles,
                ),
                conversation_id=conversation_id,
                channel=HOSTED_CHANNEL,
                decision_command=command,
            )

        effect_body = {**binding, "mode": "approved"}
        effect_key = f"case:{case_id}:action:approved"
        effect = client.post(
            f"{base}/effects/apply",
            headers=self.headers(self.service_token, effect_key),
            json=effect_body,
        )
        effect_replay = client.post(
            f"{base}/effects/apply",
            headers=self.headers(self.service_token, effect_key),
            json={**effect_body, "platform_call_id": "effect-replay"},
        )
        self.assertEqual(effect.status_code, 200, effect.text)
        self.assertEqual(effect_replay.status_code, 200, effect_replay.text)
        finish = client.post(
            f"{base}/finish",
            headers=self.headers(self.service_token, f"case:{case_id}:completion:approved"),
            json=effect_body,
        )
        self.assertEqual(finish.status_code, 200, finish.text)
        self.assertEqual(self.database_counts(case_id)["actions"], 1)
        self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 1)

    def test_hosted_checkpoint_prepare_is_atomic_scoped_and_immutable(self):
        owner, case, _ = self.hosted_case("ORDER-CHECKPOINT", "185.00")
        case_id = case.id
        base = f"/api/internal/hosted/v1/cases/{case_id}"
        client = self.client()
        self.addCleanup(client.close)
        headers = self.headers(self.service_token)
        binding = {
            "platform_user_id": "start-user",
            "platform_session_id": "start-session",
            "platform_call_id": "start-call",
            "conversation_id": "checkpoint-conversation",
        }
        PostgresHostedAuthorityBindings(self.store).bind_start(
            case_id, owner, conversation_id=binding["conversation_id"], channel=HOSTED_CHANNEL
        )
        self.assertEqual(
            client.post(f"{base}/bindings/start", headers=headers, json=binding).status_code,
            200,
        )
        request_id = f"{DELEGATED_APPROVAL_PREFIX}{uuid4().hex}"
        checkpoint = WorkflowCheckpoint(
            WORKFLOW_NAME,
            "synthetic-graph",
            pending_request_info_events={
                request_id: WorkflowEvent.request_info(
                    request_id,
                    "approval",
                    {"case_id": str(case_id), "conversation_id": binding["conversation_id"]},
                    OrderResolutionDecision,
                ),
            },
        )
        body = {
            **binding,
            "request_id": request_id,
            "checkpoint": encode_checkpoint(checkpoint),
        }
        path = f"{base}/checkpoints/prepare"
        with patch.dict(os.environ, {"ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED": "false"}):
            self.assertEqual(client.post(path, headers=headers, json=body).status_code, 403)
        with self.store.connect() as connection:
            role = connection.execute("SELECT current_user AS role").fetchone()["role"]
        self.assertTrue(upgrade_checkpoints(self.settings.database_url, runtime_role=role))

        with patch.dict(os.environ, {"ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED": "true"}):
            self.assertEqual(
                client.post(path, headers=self.headers(self.owner_token), json=body).status_code,
                401,
            )
            for override in (
                {"platform_user_id": "other-user"},
                {"platform_session_id": "other-session"},
                {"conversation_id": "other-conversation"},
                {"request_id": "other-request"},
            ):
                with self.subTest(override=override):
                    denial = client.post(path, headers=headers, json={**body, **override})
                    self.assertEqual(denial.status_code, 403)
            self.assertEqual(
                client.post(path, headers=headers, json={**body, "checkpoint": "{}"}).status_code,
                422,
            )
            with patch.object(self.store, "_bind_decision_handle", side_effect=Conflict("test")):
                self.assertEqual(client.post(path, headers=headers, json=body).status_code, 409)
            with self.store.connect() as connection:
                self.assertIsNone(
                    connection.execute(
                        "SELECT 1 FROM order_resolution_checkpoints WHERE case_id = %s", (case_id,)
                    ).fetchone()
                )
            self.assertEqual(self.store.get(case_id).status, "created")
            self.assertIsNone(self.store.get_current_proposal(str(case_id)).decision_handle_digest)

            with ThreadPoolExecutor(max_workers=2) as pool:
                first, replay = list(
                    pool.map(
                        lambda call: client.post(
                            path, headers=headers, json={**body, "platform_call_id": call}
                        ),
                        ("first-save", "repeated-save"),
                    )
                )
            self.assertEqual(first.status_code, 200, first.text)
            self.assertEqual(first.json(), {"checkpoint_id": checkpoint.checkpoint_id})
            self.assertEqual(replay.json(), first.json())
            for conflicting in (
                replace(checkpoint, checkpoint_id=str(uuid4())),
                replace(checkpoint, state={"modified": True}),
            ):
                duplicate = client.post(
                    path,
                    headers=headers,
                    json={**body, "checkpoint": encode_checkpoint(conflicting)},
                )
                self.assertEqual(duplicate.status_code, 409, duplicate.text)

        pending = self.store.get(case_id)
        self.assertEqual(
            (pending.status, pending.request_id, pending.checkpoint_id),
            ("pending", request_id, None),
        )
        proposal = self.store.get_current_proposal(str(case_id))
        self.assertEqual(
            proposal.decision_handle_digest, hashlib.sha256(request_id.encode()).hexdigest()
        )
        with self.store.connect() as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT checkpoint_id, hosted_request_id FROM order_resolution_checkpoints
                    WHERE case_id = %s
                    """,
                    (case_id,),
                ).fetchall(),
                [{"checkpoint_id": checkpoint.checkpoint_id, "hosted_request_id": request_id}],
            )

        reviewer = Principal(
            TENANT,
            REVIEWER,
            frozenset({"workflow.read", "workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )
        command = DecisionCommand(
            case_id=str(case_id),
            proposal_version=proposal.proposal_version,
            action=proposal.action,
            destination_id=proposal.destination_id,
            handle=request_id,
            decision=Decision.APPROVED,
            scope="workflow.approve",
            channel=HOSTED_CHANNEL,
        )
        self.store.bind_hosted_resume_authority(
            case_id,
            reviewer,
            conversation_id=binding["conversation_id"],
            channel=HOSTED_CHANNEL,
            decision_command=command,
        )
        self.assertEqual(
            client.post(f"{base}/bindings/resume", headers=headers, json=binding).status_code, 403
        )
        legacy = client.post(
            f"{base}/decisions/claim",
            headers=self.headers(self.service_token, f"case:{case_id}:legacy-claim"),
            json={
                **binding,
                "proposal_version": command.proposal_version,
                "action": command.action,
                "destination_id": command.destination_id,
                "handle": request_id,
                "decision": "approved",
            },
        )
        self.assertEqual(legacy.status_code, 403, legacy.text)
        self.assertIsNone(self.store.get(case_id).decision)

        fresh = {
            "conversation_id": binding["conversation_id"],
            "caller_id": "review-user",
            "session_id": "review-session",
            "call_id": "review-call",
        }
        claim = self.store.claim_hosted_review_checkpoint
        for other in (
            replace(command, case_id=str(uuid4())),
            replace(command, handle=f"{DELEGATED_APPROVAL_PREFIX}other"),
            replace(command, proposal_version=command.proposal_version + 1),
            replace(command, decision=Decision.REJECTED),
        ):
            with self.assertRaises(AccessDenied):
                claim(case_id, other, **fresh)
        with self.assertRaises(AccessDenied):
            claim(case_id, command, **{**fresh, "conversation_id": "crossed-conversation"})

        with self.store.connect() as connection:
            connection.execute(
                """
                UPDATE order_resolution_proposals SET decision_expires_at = now() - interval '1 s'
                WHERE case_id = %s AND is_current
                """,
                (case_id,),
            )
        with self.assertRaisesRegex(AccessDenied, "decision is not authorized"):
            claim(case_id, command, **fresh)
        with self.store.connect() as connection:
            connection.execute(
                """
                UPDATE order_resolution_proposals SET decision_expires_at = %s
                WHERE case_id = %s AND is_current
                """,
                (proposal.decision_expires_at, case_id),
            )
            connection.execute(
                "UPDATE order_resolution_checkpoints SET payload = '{}' WHERE case_id = %s",
                (case_id,),
            )
        with self.assertRaisesRegex(Conflict, "checkpoint is invalid"):
            claim(case_id, command, **fresh)
        self.assertIsNone(self.store.get_decision(case_id))
        self.assertEqual(self.store.get(case_id).status, "pending")
        with self.store.connect() as connection:
            connection.execute(
                "UPDATE order_resolution_checkpoints SET payload = %s WHERE case_id = %s",
                (body["checkpoint"], case_id),
            )

        review = {
            "conversation_id": fresh["conversation_id"],
            "platform_user_id": fresh["caller_id"],
            "platform_session_id": fresh["session_id"],
            "platform_call_id": fresh["call_id"],
            "proposal_version": command.proposal_version,
            "action": command.action,
            "destination_id": command.destination_id,
            "handle": command.handle,
            "decision": command.decision.value,
        }
        claim_path = f"{base}/review/claim"
        writer = self.canonical_writer()
        with writer.connect() as connection:
            self.assertFalse(
                connection.execute(
                    "SELECT has_any_column_privilege("
                    "'order_resolution_hosted_decision_intents', 'UPDATE') AS can_update"
                ).fetchone()["can_update"]
            )
        with patch.dict(os.environ, {"ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED": "false"}):
            self.assertEqual(client.post(claim_path, headers=headers, json=review).status_code, 403)
        with patch.dict(os.environ, {"ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED": "true"}):
            self.assertEqual(
                client.post(
                    claim_path, headers=self.headers(self.reviewer_token), json=review
                ).status_code,
                401,
            )
            self.assertEqual(
                client.post(f"{base}/review/read", headers=headers, json=review).status_code, 403
            )
            with (
                patch.object(self.store, "connect", writer.connect),
                ThreadPoolExecutor(max_workers=2) as pool,
            ):
                calls = [review, {**review, "platform_call_id": "concurrent-call"}]
                attempts = list(
                    pool.map(
                        lambda payload: client.post(claim_path, headers=headers, json=payload),
                        calls,
                    )
                )
            self.assertEqual(sorted(result.status_code for result in attempts), [200, 403])
            winner = next(i for i, result in enumerate(attempts) if result.status_code == 200)
            receipt = attempts[winner]
            self.assertEqual(receipt.headers["Cache-Control"], "no-store")
            self.assertEqual(
                receipt.json(),
                {"checkpoint_id": checkpoint.checkpoint_id, "checkpoint": body["checkpoint"]},
            )
            review = calls[winner]
            fresh["call_id"] = review["platform_call_id"]
        self.assertEqual(self.store.get_decision(case_id).actor_id, REVIEWER)
        self.assertEqual(self.store.get(case_id).status, "approved")
        self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 0)

        authorize_execution = self.store.authorize_hosted_review_execution
        for different in (
            {"caller_id": "different-platform-user"},
            {"session_id": "different-platform-session"},
            {"call_id": "different-platform-call"},
            {"conversation_id": "different-conversation"},
        ):
            with self.assertRaises(AccessDenied):
                authorize_execution(case_id, command, **{**fresh, **different})
        with self.assertRaises(AccessDenied):
            authorize_execution(case_id, replace(command, decision=Decision.REJECTED), **fresh)
        authorized_case, authorized_proposal = authorize_execution(case_id, command, **fresh)
        self.assertEqual(authorized_case.decision, "approved")
        self.assertEqual(authorized_proposal, proposal)

        with patch.dict(os.environ, {"ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED": "true"}):
            for step in ("claim", "read", "effect", "finish"):
                step_headers = self.headers(self.service_token, f"case:{case_id}:review:{step}")
                for override in (
                    {"platform_user_id": "different-user"},
                    {"platform_session_id": "different-session"},
                    {"platform_call_id": "different-call"},
                    {"conversation_id": "different-conversation"},
                    {"decision": "rejected"},
                ):
                    with self.subTest(step=step, override=override):
                        denied = client.post(
                            f"{base}/review/{step}",
                            headers=step_headers,
                            json={**review, **override},
                        )
                        self.assertEqual(denied.status_code, 403, denied.text)
            repeat = client.post(claim_path, headers=headers, json=review)
            self.assertEqual(repeat.status_code, 403, repeat.text)
            read = client.post(f"{base}/review/read", headers=headers, json=review)
            self.assertEqual(read.status_code, 200, read.text)
            self.assertEqual(read.json()["proposal"]["proposal_version"], proposal.proposal_version)
            effect_headers = self.headers(self.service_token, f"case:{case_id}:review:effect")
            finish_headers = self.headers(self.service_token, f"case:{case_id}:review:finish")
            for step, step_headers in (
                ("effects/apply", effect_headers),
                ("finish", finish_headers),
            ):
                legacy_effect = client.post(
                    f"{base}/{step}", headers=step_headers, json={**binding, "mode": "approved"}
                )
                self.assertEqual(legacy_effect.status_code, 403, legacy_effect.text)
            early_finish = client.post(f"{base}/review/finish", headers=finish_headers, json=review)
            self.assertEqual(early_finish.status_code, 409, early_finish.text)
            self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 0)

            for _ in range(2):
                effect = client.post(f"{base}/review/effect", headers=effect_headers, json=review)
                self.assertEqual(effect.status_code, 200, effect.text)
                self.assertFalse(effect.json()["execution_complete"])
            self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 1)
            finish = client.post(f"{base}/review/finish", headers=finish_headers, json=review)
            self.assertEqual(finish.status_code, 200, finish.text)
            self.assertTrue(finish.json()["execution_complete"])
            self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 1)

    def test_hosted_service_endpoints_are_authorized_durable_and_idempotent(self):
        owner, case, proposal = self.hosted_case("ORDER-HOSTED-SERVICE", "185.00")
        case_id = case.id
        caller_id = "00000000-0000-0000-0000-000000000123"
        session_id = f"case:{case_id}"
        conversation_id = "conversation-hosted-service"
        binding = {
            "platform_user_id": caller_id,
            "platform_session_id": session_id,
            "platform_call_id": "platform-call-start",
            "conversation_id": conversation_id,
            "channel": HOSTED_CHANNEL,
        }
        headers = self.headers(self.service_token)
        base = f"/api/internal/hosted/v1/cases/{case_id}"
        client = self.client()
        self.addCleanup(client.close)
        start_headers = self.headers(
            self.service_token,
            f"case:{case_id}:bind-start:test",
        )

        invalid = client.post(
            f"{base}/bindings/start",
            headers=self.headers(self.owner_token, f"case:{case_id}:bind-start:test"),
            json=binding,
        )
        self.assertEqual(invalid.status_code, 401, invalid.text)
        missing_binding = client.post(
            f"{base}/bindings/start",
            headers=headers,
            json=binding,
        )
        self.assertEqual(missing_binding.status_code, 404, missing_binding.text)

        authority = PostgresHostedAuthorityBindings(self.store)
        with self.assertRaises(AccessDenied):
            authority.bind_start(
                case_id,
                Principal(TENANT, REVIEWER, frozenset({"workflow.read"}), frozenset()),
                conversation_id=conversation_id,
                channel=HOSTED_CHANNEL,
            )
        with self.assertRaises(NotFound):
            authority.load_binding(case_id)
        authority.bind_start(
            case_id,
            owner,
            conversation_id=conversation_id,
            channel=HOSTED_CHANNEL,
        )
        bound = client.post(f"{base}/bindings/start", headers=start_headers, json=binding)
        self.assertEqual(bound.status_code, 200, bound.text)
        self.assertEqual(bound.json()["subject"], OWNER)

        opaque_platform_repeat = client.post(
            f"{base}/bindings/start",
            headers=start_headers,
            json={
                **binding,
                "platform_user_id": "different-platform-user",
                "platform_session_id": "different-platform-session",
                "platform_call_id": "different-platform-call",
            },
        )
        self.assertEqual(opaque_platform_repeat.status_code, 200, opaque_platform_repeat.text)
        self.assertEqual(opaque_platform_repeat.json()["subject"], OWNER)

        cross_conversation = {
            **binding,
            "conversation_id": "different-conversation",
            "binding_kind": "owner",
        }
        denied = client.post(f"{base}/read", headers=headers, json=cross_conversation)
        self.assertEqual(denied.status_code, 403, denied.text)

        read_binding = {**binding, "binding_kind": "owner"}
        read = client.post(f"{base}/read", headers=headers, json=read_binding)
        self.assertEqual(read.status_code, 200, read.text)
        self.assertEqual(read.json()["approval_mode"], "assigned_reviewer")
        self.assertEqual(read.json()["approval_policy_version"], 1)
        self.assertNotIn("checkpoint_id", read.json())
        current = client.post(f"{base}/proposal/read", headers=headers, json=read_binding)
        self.assertEqual(current.status_code, 200, current.text)
        self.assertEqual(current.json()["proposal_version"], proposal.proposal_version)
        self.assertEqual(current.json()["approval_mode"], "assigned_reviewer")
        self.assertEqual(current.json()["approval_policy_version"], 1)

        request_id = f"case:{case_id}:approval:v1"
        prepare_body = {**binding, "request_id": request_id}
        prepare_headers = self.headers(
            self.service_token,
            f"case:{case_id}:approval:{request_id}",
        )
        prepared = client.post(
            f"{base}/approvals/prepare",
            headers=prepare_headers,
            json=prepare_body,
        )
        repeated_prepare = client.post(
            f"{base}/approvals/prepare",
            headers=prepare_headers,
            json={**prepare_body, "platform_call_id": "platform-call-prepare-replay"},
        )
        self.assertEqual(prepared.status_code, 200, prepared.text)
        self.assertEqual(repeated_prepare.json(), prepared.json())
        self.assertIsNone(self.store.get(case_id).checkpoint_id)

        proposal = self.store.get_current_proposal(str(case_id))
        decision_command = DecisionCommand(
            case_id=str(case_id),
            proposal_version=proposal.proposal_version,
            action=proposal.action,
            destination_id=proposal.destination_id,
            handle=request_id,
            decision=Decision.APPROVED,
            scope="workflow.approve",
            channel=HOSTED_CHANNEL,
        )
        reviewer = Principal(
            TENANT,
            REVIEWER,
            frozenset({"workflow.read", "workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )
        resume_headers = self.headers(
            self.service_token,
            f"case:{case_id}:bind-resume:test",
        )
        reviewer_binding = {
            **binding,
        }
        with self.assertRaises(AccessDenied):
            authority.bind_resume(
                case_id,
                Principal(
                    TENANT,
                    OWNER,
                    frozenset({"workflow.read", "workflow.approve"}),
                    frozenset({"Workflow.Approver"}),
                ),
                conversation_id=conversation_id,
                channel=HOSTED_CHANNEL,
                decision_command=decision_command,
            )
            with self.assertRaises(Conflict):
                authority.bind_resume(
                    case_id,
                    reviewer,
                    conversation_id=conversation_id,
                    channel=HOSTED_CHANNEL,
                    decision_command=DecisionCommand(
                        case_id=str(case_id),
                        proposal_version=proposal.proposal_version,
                        action=proposal.action,
                        destination_id=proposal.destination_id,
                        handle=request_id,
                        decision=Decision.REJECTED,
                        scope="workflow.approve",
                        channel=HOSTED_CHANNEL,
                    ),
                )
        with self.assertRaises(AccessDenied):
            authority.bind_resume(
                case_id,
                reviewer,
                conversation_id="wrong-conversation",
                channel=HOSTED_CHANNEL,
                decision_command=decision_command,
            )
        authority.bind_resume(
            case_id,
            reviewer,
            conversation_id=conversation_id,
            channel=HOSTED_CHANNEL,
            decision_command=decision_command,
        )
        self.assertEqual(self.store.get(case_id).status, "pending")
        self.assertIsNone(self.store.get_decision(case_id))
        resumed = client.post(
            f"{base}/bindings/resume",
            headers=resume_headers,
            json=reviewer_binding,
        )
        self.assertEqual(resumed.status_code, 200, resumed.text)
        self.assertEqual(resumed.json()["subject"], REVIEWER)
        self.assertEqual(self.store.get(case_id).status, "pending")
        self.assertIsNone(self.store.get_decision(case_id))
        opaque_platform_resume = client.post(
            f"{base}/bindings/resume",
            headers=resume_headers,
            json={
                **reviewer_binding,
                "platform_user_id": "different-platform-user",
                "platform_session_id": "different-platform-session",
                "platform_call_id": "different-platform-call",
            },
        )
        self.assertEqual(opaque_platform_resume.status_code, 200, opaque_platform_resume.text)
        self.assertEqual(opaque_platform_resume.json()["subject"], REVIEWER)
        revoked_owner = client.post(
            f"{base}/bindings/start",
            headers=start_headers,
            json={**binding, "platform_call_id": "platform-call-after-resume"},
        )
        self.assertEqual(revoked_owner.status_code, 403, revoked_owner.text)
        decision_body = {
            **reviewer_binding,
            "proposal_version": proposal.proposal_version,
            "action": proposal.action,
            "destination_id": proposal.destination_id,
            "handle": request_id,
            "decision": "approved",
        }
        decision_headers = self.headers(
            self.service_token,
            f"case:{case_id}:decision:{proposal.proposal_version}:approved",
        )
        decided = client.post(
            f"{base}/decisions/claim",
            headers=decision_headers,
            json=decision_body,
        )
        repeated_decision = client.post(
            f"{base}/decisions/claim",
            headers=decision_headers,
            json={**decision_body, "platform_call_id": "platform-call-decision-replay"},
        )
        self.assertEqual(decided.status_code, 200, decided.text)
        self.assertEqual(repeated_decision.json(), decided.json())
        conflict = client.post(
            f"{base}/decisions/claim",
            headers=decision_headers,
            json={
                **decision_body,
                "decision": "rejected",
                "platform_call_id": "platform-call-decision-conflict",
            },
        )
        self.assertEqual(conflict.status_code, 409, conflict.text)

        effect_body = {**reviewer_binding, "mode": "approved"}
        effect_headers = self.headers(
            self.service_token,
            f"case:{case_id}:action:approved",
        )
        first_effect = client.post(
            f"{base}/effects/apply",
            headers=effect_headers,
            json=effect_body,
        )
        repeated_effect = client.post(
            f"{base}/effects/apply",
            headers=effect_headers,
            json={**effect_body, "platform_call_id": "platform-call-effect-replay"},
        )
        self.assertEqual(first_effect.status_code, 200, first_effect.text)
        self.assertEqual(repeated_effect.status_code, 200, repeated_effect.text)

        finish_body = {**reviewer_binding, "mode": "approved"}
        finish_headers = self.headers(
            self.service_token,
            f"case:{case_id}:completion:approved",
        )
        first_finish = client.post(
            f"{base}/finish",
            headers=finish_headers,
            json=finish_body,
        )
        client.close()
        client = self.client()
        self.addCleanup(client.close)
        repeated_finish = client.post(
            f"{base}/finish",
            headers=finish_headers,
            json={**finish_body, "platform_call_id": "platform-call-finish-replay"},
        )
        self.assertEqual(first_finish.status_code, 200, first_finish.text)
        self.assertEqual(repeated_finish.json(), first_finish.json())
        completed = self.store.get(case_id)
        self.assertEqual((completed.status, completed.execution_complete), ("completed", True))
        self.assertIsNone(completed.checkpoint_id)
        self.assertIsNone(completed.terminal_checkpoint_id)
        self.assertEqual(self.database_counts(case_id)["actions"], 1)
        self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 1)

        restarted = OrderResolutionStore(self.settings.database_url)
        self.addCleanup(restarted.close)
        restart_client = TestClient(
            create_app(
                self.settings,
                build_application(),
                store=restarted,
                identity=self.identity,
            )
        )
        self.addCleanup(restart_client.close)
        restarted_effect = restart_client.post(
            f"{base}/effects/apply",
            headers=effect_headers,
            json={
                **effect_body,
                "platform_call_id": "platform-call-effect-after-restart",
            },
        )
        self.assertEqual(restarted_effect.status_code, 200, restarted_effect.text)
        components = build_application()

        class ReplayAuthorityHost:
            async def start(self, case_id, actor):
                raise AssertionError("start was not expected")

            async def resume(self, case_id, actor, decision_command):
                PostgresHostedAuthorityBindings(restarted).bind_resume(
                    case_id,
                    actor,
                    conversation_id=conversation_id,
                    channel=HOSTED_CHANNEL,
                    decision_command=decision_command,
                )

        replay_service = OrderResolutionService(
            restarted,
            ReplayAuthorityHost(),
            components.rules,
            components.policy,
            hosted_mode=True,
        )
        replayed = asyncio.run(
            replay_service.decide_bound(
                reviewer,
                case_id,
                "approved",
                proposal_version=proposal.proposal_version,
                action=proposal.action,
                destination_id=proposal.destination_id,
                handle=request_id,
                channel=HOSTED_CHANNEL,
            )
        )
        self.assertEqual((replayed.status, replayed.execution_complete), ("completed", True))
        with self.assertRaises(Conflict):
            asyncio.run(
                replay_service.decide_bound(
                    reviewer,
                    case_id,
                    "rejected",
                    proposal_version=proposal.proposal_version,
                    action=proposal.action,
                    destination_id=proposal.destination_id,
                    handle=request_id,
                    channel=HOSTED_CHANNEL,
                )
            )
        with self.assertRaises(AccessDenied):
            asyncio.run(
                replay_service.decide_bound(
                    owner,
                    case_id,
                    "approved",
                    proposal_version=proposal.proposal_version,
                    action=proposal.action,
                    destination_id=proposal.destination_id,
                    handle=request_id,
                    channel=HOSTED_CHANNEL,
                )
            )
        self.assertEqual(self.durability_counts(case_id)["denials"], 1)
        restarted_read = restart_client.post(
            f"{base}/read",
            headers=headers,
            json={**reviewer_binding, "binding_kind": "decision"},
        )
        self.assertEqual(restarted_read.status_code, 200, restarted_read.text)
        self.assertTrue(restarted_read.json()["execution_complete"])

    def test_hosted_rejection_and_automatic_completion_keep_checkpoints_external(self):
        reviewer = Principal(
            TENANT,
            REVIEWER,
            frozenset({"workflow.read", "workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )
        owner, rejected_case, rejected_proposal = self.hosted_case("ORDER-HOSTED-REJECT", "185.00")
        rejected_conversation = "conversation-hosted-rejection"
        self.store.bind_hosted_principal(
            rejected_case.id,
            owner,
            conversation_id=rejected_conversation,
            principal_kind="owner",
        )
        request_id = f"case:{rejected_case.id}:approval:v1"
        self.store.prepare_hosted_approval(
            rejected_case.id,
            request_id,
            channel=HOSTED_CHANNEL,
        )

        restarted = OrderResolutionStore(self.settings.database_url)
        self.addCleanup(restarted.close)
        action = RecordOrderResolutionAction().bind(restarted)

        class HostedDecisionStore:
            get_current_proposal = restarted.get_current_proposal
            claim_decision = restarted.claim_hosted_decision

        command = DecisionCommand(
            case_id=str(rejected_case.id),
            proposal_version=rejected_proposal.proposal_version,
            action=rejected_proposal.action,
            destination_id=rejected_proposal.destination_id,
            handle=request_id,
            decision=Decision.REJECTED,
            scope="workflow.approve",
            channel=HOSTED_CHANNEL,
        )
        PostgresHostedAuthorityBindings(restarted).bind_resume(
            rejected_case.id,
            reviewer,
            conversation_id=rejected_conversation,
            channel=HOSTED_CHANNEL,
            decision_command=command,
        )
        decision = record_decision(
            HostedDecisionStore(),
            proposal=restarted.get_current_proposal(str(rejected_case.id)),
            actor=Actor(
                reviewer.tenant_id,
                reviewer.subject,
                reviewer.scopes,
                reviewer.roles,
            ),
            command=command,
            now=datetime.now(timezone.utc),
        )
        self.assertEqual(restarted.claim_hosted_decision(decision), decision)
        restarted.apply_once(rejected_case.id, False, action)
        restarted.finish_hosted(rejected_case.id)
        restarted.finish_hosted(rejected_case.id)
        rejected = restarted.get(rejected_case.id)
        self.assertEqual((rejected.status, rejected.execution_complete), ("rejected", True))
        self.assertIsNone(rejected.checkpoint_id)
        self.assertIsNone(rejected.terminal_checkpoint_id)
        self.assertEqual(
            restarted.acceptance_snapshot(rejected_case.id)["counts"]["terminal"],
            1,
        )
        components = build_application()

        class RejectedReplayAuthorityHost:
            async def start(self, case_id, actor):
                raise AssertionError("start was not expected")

            async def resume(self, case_id, actor, decision_command):
                PostgresHostedAuthorityBindings(restarted).bind_resume(
                    case_id,
                    actor,
                    conversation_id=rejected_conversation,
                    channel=HOSTED_CHANNEL,
                    decision_command=decision_command,
                )

        replayed_rejection = asyncio.run(
            OrderResolutionService(
                restarted,
                RejectedReplayAuthorityHost(),
                components.rules,
                components.policy,
                hosted_mode=True,
            ).decide_bound(
                reviewer,
                rejected_case.id,
                "rejected",
                proposal_version=rejected_proposal.proposal_version,
                action=rejected_proposal.action,
                destination_id=rejected_proposal.destination_id,
                handle=request_id,
                channel=HOSTED_CHANNEL,
            )
        )
        self.assertEqual(
            (replayed_rejection.status, replayed_rejection.execution_complete),
            ("rejected", True),
        )

        owner, automatic_case, _ = self.hosted_case("ORDER-HOSTED-AUTOMATIC", "8.00")
        restarted.bind_hosted_principal(
            automatic_case.id,
            owner,
            conversation_id="conversation-hosted-automatic",
            principal_kind="owner",
        )
        restarted.apply_automatic(automatic_case.id, action)
        restarted.apply_automatic(automatic_case.id, action)
        restarted.finish_hosted(automatic_case.id)
        automatic = restarted.get(automatic_case.id)
        self.assertEqual((automatic.status, automatic.execution_complete), ("completed", True))
        self.assertIsNone(automatic.checkpoint_id)
        self.assertIsNone(automatic.terminal_checkpoint_id)
        self.assertEqual(
            restarted.acceptance_snapshot(automatic_case.id)["counts"]["terminal"],
            1,
        )

    def test_hosted_service_effect_modes_preserve_rejection_and_automatic_outcomes(
        self,
    ):
        client = self.client()
        self.addCleanup(client.close)

        for mode, amount, expected_status, expected_actions in (
            ("automatic", "8.00", "completed", 1),
            ("rejected", "185.00", "rejected", 0),
        ):
            with self.subTest(mode=mode):
                owner, case, proposal = self.hosted_case(
                    f"ORDER-HOSTED-{mode.upper()}",
                    amount,
                )
                case_id = case.id
                binding = {
                    "platform_user_id": "platform-api-workload",
                    "platform_session_id": f"platform-session:{case_id}",
                    "platform_call_id": f"platform-call:{mode}",
                    "conversation_id": f"conversation-{mode}",
                    "channel": HOSTED_CHANNEL,
                }
                base = f"/api/internal/hosted/v1/cases/{case_id}"
                authority = PostgresHostedAuthorityBindings(self.store)
                authority.bind_start(
                    case_id,
                    owner,
                    conversation_id=binding["conversation_id"],
                    channel=HOSTED_CHANNEL,
                )
                self.assertEqual(
                    client.post(
                        f"{base}/bindings/start",
                        headers=self.headers(
                            self.service_token,
                            f"case:{case_id}:bind-start:{mode}",
                        ),
                        json=binding,
                    ).status_code,
                    200,
                )
                active_binding = binding
                if mode == "rejected":
                    request_id = f"case:{case_id}:approval:v1"
                    self.assertEqual(
                        client.post(
                            f"{base}/approvals/prepare",
                            headers=self.headers(
                                self.service_token,
                                f"case:{case_id}:approval:{request_id}",
                            ),
                            json={**binding, "request_id": request_id},
                        ).status_code,
                        200,
                    )
                    proposal = self.store.get_current_proposal(str(case_id))
                    command = DecisionCommand(
                        case_id=str(case_id),
                        proposal_version=proposal.proposal_version,
                        action=proposal.action,
                        destination_id=proposal.destination_id,
                        handle=request_id,
                        decision=Decision.REJECTED,
                        scope="workflow.approve",
                        channel=HOSTED_CHANNEL,
                    )
                    reviewer = Principal(
                        TENANT,
                        REVIEWER,
                        frozenset({"workflow.read", "workflow.approve"}),
                        frozenset({"Workflow.Approver"}),
                    )
                    active_binding = binding
                    authority.bind_resume(
                        case_id,
                        reviewer,
                        conversation_id=active_binding["conversation_id"],
                        channel=HOSTED_CHANNEL,
                        decision_command=command,
                    )
                    self.assertEqual(
                        client.post(
                            f"{base}/bindings/resume",
                            headers=self.headers(
                                self.service_token,
                                f"case:{case_id}:bind-resume:{mode}",
                            ),
                            json=active_binding,
                        ).status_code,
                        200,
                    )
                    self.assertEqual(
                        client.post(
                            f"{base}/decisions/claim",
                            headers=self.headers(
                                self.service_token,
                                f"case:{case_id}:decision:{proposal.proposal_version}:rejected",
                            ),
                            json={
                                **active_binding,
                                "proposal_version": proposal.proposal_version,
                                "action": proposal.action,
                                "destination_id": proposal.destination_id,
                                "handle": request_id,
                                "decision": "rejected",
                            },
                        ).status_code,
                        200,
                    )
                effect = client.post(
                    f"{base}/effects/apply",
                    headers=self.headers(
                        self.service_token,
                        f"case:{case_id}:action:{mode}",
                    ),
                    json={**active_binding, "mode": mode},
                )
                finish = client.post(
                    f"{base}/finish",
                    headers=self.headers(
                        self.service_token,
                        f"case:{case_id}:completion:{mode}",
                    ),
                    json={**active_binding, "mode": mode},
                )
                self.assertEqual(effect.status_code, 200, effect.text)
                self.assertEqual(finish.status_code, 200, finish.text)
                stored = self.store.get(case_id)
                self.assertEqual(stored.status, expected_status)
                self.assertTrue(stored.execution_complete)
                self.assertIsNone(stored.checkpoint_id)
                self.assertIsNone(stored.terminal_checkpoint_id)
                self.assertEqual(self.database_counts(case_id)["actions"], expected_actions)

    def test_hosted_human_command_persists_intent_before_callback_decision(self):
        owner, case, proposal = self.hosted_case("ORDER-HOSTED-INTENT", "185.00")
        request_id = f"case:{case.id}:approval:v1"
        conversation_id = "conversation-hosted-intent"
        authority = PostgresHostedAuthorityBindings(self.store)
        authority.bind_start(
            case.id,
            owner,
            conversation_id=conversation_id,
            channel=HOSTED_CHANNEL,
        )
        self.store.prepare_hosted_approval(case.id, request_id, channel=HOSTED_CHANNEL)

        class IntentOnlyHost:
            async def start(self, case_id, actor):
                raise AssertionError("start was not expected")

            async def resume(self, case_id, actor, decision_command):
                authority.bind_resume(
                    case_id,
                    actor,
                    conversation_id=conversation_id,
                    channel=HOSTED_CHANNEL,
                    decision_command=decision_command,
                )

        components = build_application()
        service = OrderResolutionService(
            self.store,
            IntentOnlyHost(),
            components.rules,
            components.policy,
            hosted_mode=True,
        )
        reviewer = Principal(
            TENANT,
            REVIEWER,
            frozenset({"workflow.read", "workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )
        result = asyncio.run(
            service.decide_bound(
                reviewer,
                case.id,
                "approved",
                proposal_version=proposal.proposal_version,
                action=proposal.action,
                destination_id=proposal.destination_id,
                handle=request_id,
                channel=HOSTED_CHANNEL,
            )
        )
        self.assertEqual(result.status, "pending")
        self.assertIsNone(self.store.get_decision(case.id))
        verified = self.store.authorize_hosted_resume(
            case.id,
            conversation_id=conversation_id,
            channel=HOSTED_CHANNEL,
        )
        self.assertEqual(verified.subject, REVIEWER)

    def test_delegated_review_requires_the_exact_pending_case_and_payment(self):
        self._verify_exact_delegated_review(shared=False)

    def test_delegated_review_shared_mode_requires_the_exact_actor(self):
        self._verify_exact_delegated_review(shared=True)

    def _verify_exact_delegated_review(self, *, shared):
        from business_service.auth import AccessDenied as BusinessAccessDenied
        from business_service.auth import Principal as BusinessPrincipal
        from business_service.business_api import BusinessAPI
        from business_service.contracts import ResumeReviewRequest
        from business_service.database import Database

        self.addCleanup(self.store.close)
        order_id = "ORDER-HIGH"
        create_case = self.hosted_shared_case if shared else self.hosted_case
        owner, case, proposal = create_case(order_id, "185.00")
        handle = f"case:{case.id}:approval:v1"
        conversation_id = "synthetic-review-conversation"
        authority = PostgresHostedAuthorityBindings(self.store)
        authority.bind_start(
            case.id, owner, conversation_id=conversation_id, channel=HOSTED_CHANNEL
        )
        self.store.prepare_hosted_approval(case.id, handle, channel=HOSTED_CHANNEL)
        scopes = frozenset({"workflow.approve", "Payments.Read"})
        role = "Workflow.User" if shared else "Workflow.Approver"
        roles = frozenset({role, "Order.Supervisor"})
        subject = OWNER if shared else REVIEWER

        @contextmanager
        def open_fixture_read():
            with psycopg.connect(self.settings.database_url, row_factory=dict_row) as connection:
                connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                yield connection

        database = object.__new__(Database)
        api = BusinessAPI(database)
        request = {
            "case_id": case.id,
            "handle": handle,
            "proposal_version": proposal.proposal_version,
            "decision": "approved",
        }

        def verify(actor=subject, **overrides):
            return api.verify_resume_review(
                BusinessPrincipal(TENANT, actor, API, scopes, roles, int(time.time()) + 60),
                ResumeReviewRequest.model_validate({**request, **overrides}),
            )

        with patch.object(database, "open_read", side_effect=open_fixture_read):
            with self.assertRaises(BusinessAccessDenied):
                verify()
            authority.bind_resume(
                case.id,
                Principal(TENANT, subject, scopes | {"workflow.read", "workflow.write"}, roles),
                conversation_id=conversation_id,
                channel=HOSTED_CHANNEL,
                decision_command=DecisionCommand(
                    case_id=str(case.id),
                    proposal_version=proposal.proposal_version,
                    action=proposal.action,
                    destination_id=proposal.destination_id,
                    handle=handle,
                    decision=Decision.APPROVED,
                    scope="workflow.approve",
                    channel=HOSTED_CHANNEL,
                ),
            )
            with self.store.connect() as connection:
                seed_demo_data.seed(connection, tenant_id=TENANT)
            with self.assertRaises(BusinessAccessDenied):
                verify()
            with self.store.connect() as connection:
                self.assertTrue(
                    demo_data.bind_case_order(
                        connection, tenant_id=TENANT, case_id=case.id, order_id=order_id
                    )
                )
            self.assertEqual(verify().model_dump(), {"authorized": True})
            for override in (
                {"actor": REVIEWER if shared else OWNER},
                {"case_id": uuid4()},
                {"handle": "different-approval"},
                {"proposal_version": proposal.proposal_version + 1},
                {"decision": "rejected"},
            ):
                with (
                    self.subTest(override=override),
                    self.assertRaises(BusinessAccessDenied),
                ):
                    verify(**override)
            with self.store.connect() as connection:
                connection.execute(
                    "UPDATE order_resolution_proposals "
                    "SET decision_expires_at = clock_timestamp() - interval '1 second' "
                    "WHERE case_id = %s AND is_current",
                    (case.id,),
                )
            with self.assertRaises(BusinessAccessDenied):
                verify()
        self.assertEqual(self.store.get(case.id).status, "pending")
        self.assertIsNone(self.store.get_decision(case.id))
        self.assertEqual(self.database_counts(case.id)["actions"], 0)

    def test_agent_a_http_business_store_composes_over_loopback_and_postgres(self):
        agent_a_source = os.environ.get("ORDER_RESOLUTION_AGENT_A_SOURCE")
        if not agent_a_source:
            self.skipTest("ORDER_RESOLUTION_AGENT_A_SOURCE does not select Agent A source.")

        import uvicorn

        source_root = Path(agent_a_source) / "order_resolution_hosted"
        package_temp = tempfile.TemporaryDirectory()
        self.addCleanup(package_temp.cleanup)
        package_root = Path(package_temp.name) / "order_resolution_hosted"
        package_root.mkdir()
        (package_root / "__init__.py").write_text("", encoding="utf-8")
        for module_name in (
            "application",
            "business",
            "client",
            "credentials",
            "bridge",
        ):
            shutil.copy2(source_root / f"{module_name}.py", package_root)
        sys.path.insert(0, package_temp.name)
        importlib.invalidate_caches()
        loaded_modules = [
            "order_resolution_hosted",
            "order_resolution_hosted.application",
            "order_resolution_hosted.business",
            "order_resolution_hosted.client",
            "order_resolution_hosted.credentials",
            "order_resolution_hosted.bridge",
        ]
        for module_name in loaded_modules:
            sys.modules.pop(module_name, None)

        def unload_backend_bridge():
            for module_name in loaded_modules:
                sys.modules.pop(module_name, None)
            sys.path.remove(package_temp.name)

        self.addCleanup(unload_backend_bridge)
        from order_resolution_hosted.application import CallerContext
        from order_resolution_hosted.bridge import ResponsesWorkflowHost
        from order_resolution_hosted.business import HttpHostedBusinessStore
        from order_resolution_hosted.client import (
            OperationClaim,
            OperationRecord,
            OperationStatus,
            ResponsesClient,
        )

        from app.order_resolution.hosted_journal import PostgresOperationJournal

        hosted_settings = Settings(
            TENANT,
            API,
            ("postgresql://runtime@database.postgres.database.azure.com/app?sslmode=verify-full"),
            None,
            host_mode="hosted",
            hosted_workflow_endpoint=(
                "https://example.test/agents/order/endpoint/responses?api-version=v1"
            ),
            hosted_conversation_endpoint=(
                "https://example.test/agents/order/endpoint/conversations?api-version=v1"
            ),
            hosted_workflow_scope="https://ai.azure.com/.default",
            api_managed_identity_client_id="50000000-0000-4000-8000-000000000005",
            hosted_service_principal_id=HOSTED_SERVICE,
            hosted_service_app_role=HOSTED_SERVICE_ROLE,
            database_auth_mode="managed-identity",
            database_managed_identity_client_id="50000000-0000-4000-8000-000000000005",
            database_tls_mode="verify-full",
            database_tls_root_cert="system",
        )
        hosted_application = create_app(
            hosted_settings,
            build_application(),
            store=self.store,
            identity=self.identity,
        )
        self.assertIsInstance(hosted_application.state.service.host, ResponsesWorkflowHost)

        owner_actor, case, proposal = self.hosted_case("ORDER-HOSTED-AGENT-A", "185.00")
        application = create_app(
            self.settings,
            build_application(),
            store=self.store,
            identity=self.identity,
        )
        foundry_calls: list[tuple[str, dict]] = []
        foundry_retrievals: list[str] = []

        @application.post("/conversations")
        def create_conversation(payload: dict) -> dict:
            foundry_calls.append(("conversation", payload))
            return {"id": "conversation-agent-a"}

        @application.post("/responses")
        def create_response(payload: dict) -> dict:
            foundry_calls.append(("response", payload))
            return {"id": f"response-{len(foundry_calls)}"}

        @application.get("/responses/{response_id}")
        def retrieve_response(response_id: str) -> dict:
            foundry_retrievals.append(response_id)
            self.assertEqual(response_id, "response-2")
            return pending_hosted_response(
                case.id, "conversation-agent-a", response_id, "call-agent-a-approval"
            )

        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        server = uvicorn.Server(
            uvicorn.Config(
                application,
                host="127.0.0.1",
                port=port,
                log_level="error",
                lifespan="off",
            )
        )
        thread = threading.Thread(
            target=server.run,
            kwargs={"sockets": [listener]},
            daemon=True,
        )
        thread.start()

        def stop_server():
            server.should_exit = True
            thread.join(timeout=10)
            listener.close()

        self.addCleanup(stop_server)
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.01)
        self.assertTrue(server.started)

        token = self.service_token

        class StaticTokenProvider:
            @staticmethod
            def authorization_header() -> str:
                return f"Bearer {token}"

        endpoint = f"http://127.0.0.1:{port}/api/internal/hosted/v1"
        api = HttpHostedBusinessStore(endpoint, StaticTokenProvider())
        conversation_id = "conversation-agent-a"
        session_id = "platform-session-agent-a"
        owner = CallerContext("platform-api-workload", session_id, "call-start")
        reviewer = CallerContext("platform-api-workload", session_id, "call-resume")
        authority = PostgresHostedAuthorityBindings(self.store)

        authority.bind_start(
            case.id,
            owner_actor,
            conversation_id=conversation_id,
            channel=HOSTED_CHANNEL,
        )
        owner_principal = api.resolve_start_principal(
            case_id=case.id,
            caller=owner,
            conversation_id=conversation_id,
        )
        owner_store = api.for_binding(owner, conversation_id, "owner")
        prepared = owner_store.prepare_hosted_approval(
            case.id,
            f"case:{case.id}:approval:v1",
            channel=HOSTED_CHANNEL,
        )
        decision_command = DecisionCommand(
            case_id=str(case.id),
            proposal_version=proposal.proposal_version,
            action=proposal.action,
            destination_id=proposal.destination_id,
            handle=f"case:{case.id}:approval:v1",
            decision=Decision.APPROVED,
            scope="workflow.approve",
            channel=HOSTED_CHANNEL,
        )
        reviewer_actor = Principal(
            TENANT,
            REVIEWER,
            frozenset({"workflow.read", "workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )
        authority.bind_resume(
            case.id,
            reviewer_actor,
            conversation_id=conversation_id,
            channel=HOSTED_CHANNEL,
            decision_command=decision_command,
        )
        reviewer_principal = api.authorize_resume(
            case_id=case.id,
            caller=reviewer,
            conversation_id=conversation_id,
            channel=HOSTED_CHANNEL,
        )
        reviewer_store = api.for_binding(reviewer, conversation_id, "reviewer")
        decision = reviewer_store.record_hosted_decision(decision_command)
        reviewer_store.apply_once(case.id, True, object())
        reviewer_store.finish_hosted(case.id)

        restarted_api = HttpHostedBusinessStore(endpoint, StaticTokenProvider())
        restarted_store = restarted_api.for_binding(
            CallerContext(
                "platform-api-workload",
                session_id,
                "call-resume-after-restart",
            ),
            conversation_id,
            "reviewer",
        )
        restarted_store.apply_once(case.id, True, object())
        restarted_store.finish_hosted(case.id)

        journal = PostgresOperationJournal(
            self.store,
            record_type=OperationRecord,
            claim_type=OperationClaim,
            status_type=OperationStatus,
        )
        probe = journal.claim(
            f"case:{case.id}:decision:journal-probe",
            hashlib.sha256(b"journal-probe").hexdigest(),
        )
        duplicate_probe = journal.claim(
            f"case:{case.id}:decision:journal-probe",
            hashlib.sha256(b"journal-probe").hexdigest(),
        )
        self.assertIsInstance(probe, OperationClaim)
        self.assertIs(type(probe.record.status), OperationStatus)
        self.assertTrue(probe.acquired)
        self.assertFalse(duplicate_probe.acquired)

        responses = ResponsesClient(
            f"http://127.0.0.1:{port}/responses?api-version=v1",
            journal,
            conversation_endpoint=(f"http://127.0.0.1:{port}/conversations?api-version=v1"),
            token_provider=StaticTokenProvider(),
        )
        conversation_operation = f"case:{case.id}:conversation"
        start_operation = f"case:{case.id}:start"
        decision_operation = f"case:{case.id}:decision:{proposal.proposal_version}"
        responses_binding = responses.create_conversation(
            operation_id=conversation_operation,
        )
        start_id = responses.start(
            operation_id=start_operation,
            binding=responses_binding,
            case_id=str(case.id),
        )
        repeated_start_id = responses.start(
            operation_id=start_operation,
            binding=responses_binding,
            case_id=str(case.id),
        )
        request_id = f"case:{case.id}:approval:v1"
        decision_payload = {
            "case_id": str(case.id),
            "proposal_version": proposal.proposal_version,
            "action": proposal.action,
            "destination_id": proposal.destination_id,
            "handle": request_id,
            "decision": "approved",
            "conversation_id": responses_binding.conversation_id,
            "channel": HOSTED_CHANNEL,
        }
        response_id = responses.resume(
            operation_id=decision_operation,
            binding=responses_binding,
            request_id=request_id,
            decision=decision_payload,
        )
        restarted_responses = ResponsesClient(
            f"http://127.0.0.1:{port}/responses?api-version=v1",
            PostgresOperationJournal(self.store),
            conversation_endpoint=(f"http://127.0.0.1:{port}/conversations?api-version=v1"),
            token_provider=StaticTokenProvider(),
        )
        self.assertEqual(
            restarted_responses.create_conversation(
                operation_id=conversation_operation,
            ).conversation_id,
            responses_binding.conversation_id,
        )
        self.assertEqual(
            restarted_responses.start(
                operation_id=start_operation,
                binding=responses_binding,
                case_id=str(case.id),
            ),
            start_id,
        )
        self.assertEqual(
            restarted_responses.resume(
                operation_id=decision_operation,
                binding=responses_binding,
                request_id=request_id,
                decision=decision_payload,
            ),
            response_id,
        )
        composed_host = ResponsesWorkflowHost(restarted_responses, authority)
        responses_before_terminal_replay = len(foundry_calls)
        asyncio.run(composed_host.resume(case.id, reviewer_actor, decision_command))
        self.assertEqual(len(foundry_calls), responses_before_terminal_replay)
        with self.assertRaises(Conflict):
            asyncio.run(
                composed_host.resume(
                    case.id,
                    reviewer_actor,
                    DecisionCommand(
                        case_id=str(case.id),
                        proposal_version=proposal.proposal_version,
                        action=proposal.action,
                        destination_id=proposal.destination_id,
                        handle=request_id,
                        decision=Decision.REJECTED,
                        scope="workflow.approve",
                        channel=HOSTED_CHANNEL,
                    ),
                )
            )
        with self.assertRaises(AccessDenied):
            asyncio.run(composed_host.resume(case.id, owner_actor, decision_command))

        self.assertEqual(owner_principal.subject, OWNER)
        self.assertEqual(reviewer_principal.subject, REVIEWER)
        self.assertEqual(prepared.proposal_version, proposal.proposal_version)
        self.assertEqual(decision.actor_id, REVIEWER)
        self.assertEqual(start_id, repeated_start_id)
        self.assertEqual(
            [kind for kind, _ in foundry_calls],
            ["conversation", "response", "response"],
        )
        self.assertEqual(
            foundry_calls[1][1]["input"],
            f'{{"case_id":"{case.id}"}}',
        )
        self.assertNotIn("agent_session_id", foundry_calls[1][1])
        self.assertNotIn("agent_session_id", foundry_calls[2][1])
        self.assertEqual(foundry_calls[1][1]["metadata"], {"operation_id": start_operation})
        self.assertEqual(foundry_calls[2][1]["metadata"], {"operation_id": decision_operation})
        self.assertEqual(foundry_calls[2][1]["input"][0]["type"], "function_call_output")
        self.assertEqual(foundry_calls[2][1]["input"][0]["call_id"], "call-agent-a-approval")
        decision_reply = json.loads(foundry_calls[2][1]["input"][0]["output"])
        self.assertEqual(decision_reply["handle"], request_id)
        self.assertEqual(decision_reply["case_id"], str(case.id))
        self.assertEqual(foundry_retrievals, ["response-2"])
        stored = self.store.get(case.id)
        self.assertEqual((stored.status, stored.execution_complete), ("completed", True))
        self.assertIsNone(stored.checkpoint_id)
        self.assertIsNone(stored.terminal_checkpoint_id)
        self.assertEqual(self.database_counts(case.id)["actions"], 1)
        self.assertEqual(self.database_counts(case.id)["decisions"], 1)

    def test_ors_002_approval_pauses_before_usd_18_50_refund(self):
        with self.client() as client:
            pending = self.submit(client, payload("ORDER-HIGH", "185.00", 5, [late_policy()]))
            case_id = UUID(pending["id"])
            paused = self.store.get(case_id)
            self.assertEqual((pending["status"], pending["execution_complete"]), ("pending", False))
            self.assertTrue(paused.checkpoint_id)
            self.assertTrue(paused.request_id)
            self.assertIsNone(self.action(case_id))
            self.assertEqual(self.database_counts(case_id)["claims"], 0)
            checkpoint = (
                self.settings.checkpoint_root / str(case_id) / f"{paused.checkpoint_id}.json"
            )
            self.assertTrue(checkpoint.is_file())

            response = client.post(
                f"/api/cases/{case_id}/decision",
                headers=self.headers(self.reviewer_token),
                json=self.decision_body(pending, "approved"),
            )
            self.assertEqual(response.status_code, 200, response.text)
            completed = response.json()

        stored = self.store.get(case_id)
        self.assertEqual(
            (
                completed["status"],
                completed["decision"],
                completed["execution_complete"],
            ),
            ("completed", "approved", True),
        )
        self.assertTrue(stored.terminal_checkpoint_id)
        self.assertEqual(
            dict(self.action(case_id)),
            {
                "proposal_version": 1,
                "order_id": "ORDER-HIGH",
                "action": "partial_refund_10",
                "destination_id": "synthetic-refund",
                "effect_key": EffectIdentity.from_proposal(
                    self.store.get_current_proposal(str(case_id))
                ).key,
                "amount": "18.50",
                "currency": "USD",
            },
        )
        self.assertEqual(
            self.database_counts(case_id),
            {"actions": 1, "claims": 1, "decisions": 1, "failures": 0},
        )

    def test_ors_006_missing_policy_evidence_persists_failed_closed(self):
        with self.client() as client:
            record = self.submit(client, payload("ORDER-LOW", "79.00", 4, []))

        case_id = UUID(record["id"])
        stored = self.store.get(case_id)
        self.assertEqual(
            (
                record["status"],
                record["execution_complete"],
                record["failure_code"],
            ),
            ("failed", True, "policy_evidence_missing"),
        )
        self.assertIsNone(record["payload"]["proposal"])
        self.assertEqual(record["payload"]["resolution_failure"], "policy_evidence_missing")
        self.assertIsNone(stored.checkpoint_id)
        self.assertIsNotNone(stored.terminal_checkpoint_id)
        self.assertTrue(
            (
                self.settings.checkpoint_root
                / str(case_id)
                / f"{stored.terminal_checkpoint_id}.json"
            ).is_file()
        )
        self.assertEqual(
            self.database_counts(case_id),
            {"actions": 0, "claims": 0, "decisions": 0, "failures": 1},
        )

    def test_policy_failure_commit_ack_loss_retries_to_a_native_terminal_checkpoint(self):
        body = {"reviewer_id": REVIEWER, "payload": payload("ORDER-FAIL-ACK", "79.00", 4, [])}
        key = "policy-failure-commit-ack"
        commit = self.store.commit_resolution

        def lose_acknowledgment(*args, **kwargs):
            commit(*args, **kwargs)
            raise RuntimeError("synthetic commit acknowledgment lost")

        with self.client() as client:
            with patch.object(self.store, "commit_resolution", side_effect=lose_acknowledgment):
                first = client.post(
                    "/api/cases",
                    headers=self.headers(self.owner_token, key),
                    json=body,
                )
            self.assertNotEqual(first.status_code, 200, first.text)

            with self.store.connect() as connection:
                row = connection.execute(
                    "SELECT id FROM wf_cases WHERE idempotency_key = %s", (key,)
                ).fetchone()
            case_id = row["id"]
            incomplete = self.store.get(case_id)
            self.assertEqual(
                (incomplete.status, incomplete.failure_code),
                (
                    "failed",
                    "policy_evidence_missing",
                ),
            )
            self.assertFalse(incomplete.execution_complete)
            self.assertIsNone(incomplete.terminal_checkpoint_id)

            host = client.app.state.service.host
            collect_events = host._events
            observed_outputs = []

            async def observe_events(stream, current_case_id):
                requests, outputs = await collect_events(stream, current_case_id)
                observed_outputs.extend(outputs)
                return requests, outputs

            with patch.object(host, "_events", side_effect=observe_events):
                retry = client.post(
                    "/api/cases",
                    headers=self.headers(self.owner_token, key),
                    json=body,
                )
            replay = client.post(
                "/api/cases",
                headers=self.headers(self.owner_token, key),
                json=body,
            )

        self.assertEqual(retry.status_code, 200, retry.text)
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertEqual(retry.json()["id"], str(case_id))
        self.assertEqual(replay.json(), retry.json())
        self.assertEqual(
            observed_outputs,
            [
                {
                    "case_id": str(case_id),
                    "decision": "failed",
                    "failure_code": "policy_evidence_missing",
                }
            ],
        )
        finished = self.store.get(case_id)
        self.assertTrue(finished.execution_complete)
        self.assertIsNotNone(finished.terminal_checkpoint_id)
        storage = host._storage(case_id)
        checkpoint = asyncio.run(storage.load(finished.terminal_checkpoint_id))
        self.assertTrue(host._is_terminal(checkpoint, None))
        self.assertEqual(
            self.database_counts(case_id),
            {"actions": 0, "claims": 0, "decisions": 0, "failures": 1},
        )
        with self.store.connect() as connection:
            statuses = connection.execute(
                """
                SELECT body FROM order_resolution_events
                WHERE case_id = %s AND event_type = 'case.status' ORDER BY position
                """,
                (case_id,),
            ).fetchall()
        self.assertEqual(
            [(item["body"]["status"], item["body"]["execution_complete"]) for item in statuses],
            [("failed", False), ("failed", True)],
        )

    def test_incomplete_policy_failures_recover_on_local_startup(self):
        save = FileCheckpointStorage.save

        async def fail_terminal_save(storage, checkpoint):
            if POLICY_FAILURE_OUTPUT_STATE in checkpoint.state:
                raise OSError("synthetic terminal checkpoint write failure")
            return await save(storage, checkpoint)

        keys = ("failed-checkpoint-write", "failed-completion-commit")
        with self.client() as client:
            with patch.object(FileCheckpointStorage, "save", new=fail_terminal_save):
                first = client.post(
                    "/api/cases",
                    headers=self.headers(self.owner_token, keys[0]),
                    json={
                        "reviewer_id": REVIEWER,
                        "payload": payload("ORDER-CKPT", "79.00", 4, []),
                    },
                )
            with patch.object(
                self.store,
                "finish_resolution_failure",
                side_effect=CheckpointError("synthetic completion commit failure"),
            ):
                second = client.post(
                    "/api/cases",
                    headers=self.headers(self.owner_token, keys[1]),
                    json={
                        "reviewer_id": REVIEWER,
                        "payload": payload("ORDER-COMMIT", "79.00", 4, []),
                    },
                )
            self.assertEqual((first.status_code, second.status_code), (503, 503))

            with self.store.connect() as connection:
                rows = connection.execute(
                    "SELECT id, idempotency_key FROM wf_cases WHERE idempotency_key = ANY(%s)",
                    (list(keys),),
                ).fetchall()
            case_ids = {row["idempotency_key"]: row["id"] for row in rows}
            self.assertEqual(set(case_ids), set(keys))
            for case_id in case_ids.values():
                case = self.store.get(case_id)
                self.assertEqual(
                    (case.status, case.failure_code), ("failed", "policy_evidence_missing")
                )
                self.assertFalse(case.execution_complete)
                self.assertIsNone(case.terminal_checkpoint_id)
            self.assertTrue(
                set(case_ids.values()).issubset(
                    {case_id for case_id, _ in self.store.recoverable()}
                )
            )

        with self.client() as restarted:
            host = restarted.app.state.service.host
            for case_id in case_ids.values():
                case = self.store.get(case_id)
                self.assertTrue(case.execution_complete)
                checkpoint = asyncio.run(host._storage(case_id).load(case.terminal_checkpoint_id))
                self.assertTrue(host._is_terminal(checkpoint, None))
                self.assertEqual(
                    checkpoint.state[POLICY_FAILURE_OUTPUT_STATE],
                    {
                        "case_id": str(case_id),
                        "decision": "failed",
                        "failure_code": case.failure_code,
                    },
                )
                self.assertEqual(
                    self.database_counts(case_id),
                    {"actions": 0, "claims": 0, "decisions": 0, "failures": 1},
                )

    def test_policy_failure_completion_ack_loss_replays_without_duplicate_events(self):
        body = {"reviewer_id": REVIEWER, "payload": payload("ORDER-FINISH-ACK", "79.00", 4, [])}
        key = "policy-failure-finish-ack"
        finish = self.store.finish_resolution_failure

        def lose_acknowledgment(*args, **kwargs):
            finish(*args, **kwargs)
            raise CheckpointError("synthetic completion acknowledgment lost")

        with self.client() as client:
            with patch.object(
                self.store, "finish_resolution_failure", side_effect=lose_acknowledgment
            ):
                first = client.post(
                    "/api/cases", headers=self.headers(self.owner_token, key), json=body
                )
            self.assertEqual(first.status_code, 503)
            with self.store.connect() as connection:
                row = connection.execute(
                    "SELECT id FROM wf_cases WHERE idempotency_key = %s", (key,)
                ).fetchone()
            case_id = row["id"]
            finished = self.store.get(case_id)
            self.assertTrue(finished.execution_complete)
            self.assertIsNotNone(finished.terminal_checkpoint_id)
            replay = client.post(
                "/api/cases", headers=self.headers(self.owner_token, key), json=body
            )
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertEqual(replay.json()["id"], str(case_id))
        with self.store.connect() as connection:
            statuses = connection.execute(
                """
                SELECT body FROM order_resolution_events
                WHERE case_id = %s AND event_type = 'case.status' ORDER BY position
                """,
                (case_id,),
            ).fetchall()
        self.assertEqual(
            [(item["body"]["status"], item["body"]["execution_complete"]) for item in statuses],
            [("failed", False), ("failed", True)],
        )
        self.assertEqual(
            self.database_counts(case_id),
            {"actions": 0, "claims": 0, "decisions": 0, "failures": 1},
        )

    def test_hosted_policy_failure_without_completion_evidence_stays_incomplete(self):
        source = OrderResolutionRules().normalize_input(
            payload("ORDER-HOSTED-FAIL", "79.00", 4, [])
        )
        owner = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        case = self.store.create(
            owner,
            REVIEWER,
            source,
            "hosted-failure-unverified",
            hashlib.sha256(b"hosted-failure-unverified").hexdigest(),
        )
        conversation_id = "synthetic-failure-conversation"
        PostgresHostedAuthorityBindings(self.store).bind_start(
            case.id, owner, conversation_id=conversation_id, channel=HOSTED_CHANNEL
        )
        candidate = OrderResolutionRules().validate(source)
        for _ in range(2):
            committed = self.store.commit_resolution(
                case.id,
                candidate,
                hosted=True,
                conversation_id=conversation_id,
                channel=HOSTED_CHANNEL,
            )
            self.assertEqual(
                (committed.status, committed.failure_code, committed.execution_complete),
                ("failed", "policy_evidence_missing", False),
            )
        self.assertIsNone(committed.checkpoint_id)
        self.assertIsNone(committed.terminal_checkpoint_id)
        self.assertNotIn(case.id, {case_id for case_id, _ in self.store.recoverable()})
        self.assertEqual(
            self.database_counts(case.id),
            {"actions": 0, "claims": 0, "decisions": 0, "failures": 1},
        )
        with self.client() as client:
            owner_read = client.get(f"/api/cases/{case.id}", headers=self.headers(self.owner_token))
            unauthorized = client.get(
                f"/api/cases/{case.id}",
                headers=self.headers(self.tokens.token(subject=str(uuid4()))),
            )
        self.assertEqual(owner_read.status_code, 200, owner_read.text)
        self.assertFalse(owner_read.json()["execution_complete"])
        self.assertEqual(unauthorized.status_code, 403)

    def test_hosted_policy_failure_reconciles_only_exact_completed_response(self):
        from app.domain.policy import CaseAccessPolicy
        from app.order_resolution.hosted_journal import PostgresOperationJournal
        from order_resolution_hosted.bridge import ResponsesWorkflowHost
        from order_resolution_hosted.client import ConversationBinding, ResponsesClient

        source = OrderResolutionRules().normalize_input(
            payload("ORDER-HOSTED-POLL", "79.00", 4, [])
        )
        owner = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        case = self.store.create(
            owner,
            REVIEWER,
            source,
            "hosted-failure-poll",
            hashlib.sha256(b"hosted-failure-poll").hexdigest(),
        )
        authority = PostgresHostedAuthorityBindings(self.store)
        binding = ConversationBinding("synthetic-poll-conversation")
        authority.bind_start(
            case.id, owner, conversation_id=binding.conversation_id, channel=HOSTED_CHANNEL
        )
        operation_id = f"case:{case.id}:start"
        response_body = {
            "id": "resp_failure_1",
            "status": "in_progress",
            "conversation": {"id": binding.conversation_id},
            "metadata": {"operation_id": operation_id},
            "output": [
                {
                    "type": "structured_outputs",
                    "output": {
                        "case_id": str(case.id),
                        "decision": "failed",
                        "failure_code": "policy_evidence_missing",
                    },
                }
            ],
        }
        gets = []
        barrier = threading.Barrier(2)
        concurrent = False

        class Token:
            @staticmethod
            def authorization_header():
                return "Bearer synthetic"

        class Response:
            status_code = 200

            def __init__(self, value):
                self.value = value

            def json(self):
                return self.value

        def get(endpoint, **kwargs):
            gets.append((endpoint, kwargs))
            if concurrent:
                barrier.wait(timeout=10)
            return Response(response_body)

        responses = ResponsesClient(
            "https://example.test/agents/order/endpoint/responses?api-version=v1",
            PostgresOperationJournal(self.store),
            token_provider=Token(),
            post=lambda *_args, **_kwargs: Response({"id": "resp_failure_1"}),
            get=get,
        )
        responses.start(operation_id=operation_id, binding=binding, case_id=str(case.id))
        self.store.commit_resolution(
            case.id,
            OrderResolutionRules().validate(source),
            hosted=True,
            conversation_id=binding.conversation_id,
            channel=HOSTED_CHANNEL,
        )
        hosted = OrderResolutionService(
            self.store,
            ResponsesWorkflowHost(responses, authority),
            OrderResolutionRules(),
            CaseAccessPolicy(),
            hosted_mode=True,
        )
        with self.client() as client:
            client.app.state.service = hosted
            unauthorized = client.get(
                f"/api/cases/{case.id}",
                headers=self.headers(self.tokens.token(subject=str(uuid4()))),
            )
            self.assertEqual(unauthorized.status_code, 403)
            self.assertEqual(gets, [])
            history = client.get("/api/studio/cases", headers=self.headers(self.owner_token))
            self.assertEqual(history.status_code, 200, history.text)
            self.assertEqual([item["id"] for item in history.json()["items"]], [str(case.id)])
            self.assertFalse(history.json()["items"][0]["execution_complete"])
            self.assertEqual(gets, [])
            self.assertFalse(self.store.get(case.id).execution_complete)
            pending = client.get(f"/api/cases/{case.id}", headers=self.headers(self.owner_token))
            self.assertFalse(pending.json()["execution_complete"])
            response_body["status"] = "completed"
            response_body["conversation"] = {"id": "another-conversation"}
            mismatch = client.get(f"/api/cases/{case.id}", headers=self.headers(self.owner_token))
            self.assertFalse(mismatch.json()["execution_complete"])
            response_body["conversation"] = {"id": binding.conversation_id}
            concurrent = True
            with ThreadPoolExecutor(max_workers=2) as pool:
                finished, also_finished = list(
                    pool.map(
                        lambda _: client.get(
                            f"/api/cases/{case.id}", headers=self.headers(self.owner_token)
                        ),
                        range(2),
                    )
                )
            concurrent = False
            repeated = client.get(f"/api/cases/{case.id}", headers=self.headers(self.owner_token))
        self.assertEqual(finished.status_code, 200, finished.text)
        self.assertEqual(also_finished.json(), finished.json())
        self.assertEqual(repeated.json(), finished.json())
        self.assertTrue(finished.json()["execution_complete"])
        self.assertEqual(
            (finished.json()["status"], finished.json()["failure_code"]),
            (
                "failed",
                "policy_evidence_missing",
            ),
        )
        self.assertEqual(len(gets), 4)
        stored = self.store.get(case.id)
        self.assertIsNone(stored.checkpoint_id)
        self.assertIsNone(stored.terminal_checkpoint_id)
        self.assertEqual(
            self.database_counts(case.id),
            {"actions": 0, "claims": 0, "decisions": 0, "failures": 1},
        )
        with self.store.connect() as connection:
            statuses = connection.execute(
                """
                SELECT body FROM order_resolution_events
                WHERE case_id = %s AND event_type = 'case.status' ORDER BY position
                """,
                (case.id,),
            ).fetchall()
        self.assertEqual(
            [(item["body"]["status"], item["body"]["execution_complete"]) for item in statuses],
            [("failed", False), ("failed", True)],
        )

    def test_derived_policy_failure_size_is_rejected_before_case_creation(self):
        evidence = {**late_policy(), "current": False, "padding": ""}
        source = payload("ORDER-FAIL-SIZE", "79.00", 4, [evidence])
        rules = OrderResolutionRules()

        def encoded_size(value):
            return len(
                json.dumps(
                    value,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                    allow_nan=False,
                ).encode("utf-8")
            )

        evidence["padding"] = "x" * (16_322 - encoded_size(rules.normalize_input(source)))
        self.assertEqual(encoded_size(rules.normalize_input(source)), 16_322)
        key = "policy-failure-size"
        body = {"reviewer_id": REVIEWER, "payload": source}
        with self.client() as client:
            rejected = client.post(
                "/api/cases", headers=self.headers(self.owner_token, key), json=body
            )
            self.assertEqual(rejected.status_code, 422, rejected.text)
            with self.store.connect() as connection:
                row = connection.execute(
                    "SELECT count(*) AS count FROM wf_cases WHERE idempotency_key = %s",
                    (key,),
                ).fetchone()
            self.assertEqual(row["count"], 0)

            evidence["padding"] = evidence["padding"][:-128]
            accepted = client.post(
                "/api/cases", headers=self.headers(self.owner_token, key), json=body
            )
            repeated = client.post(
                "/api/cases", headers=self.headers(self.owner_token, key), json=body
            )
            evidence["padding"] += "changed"
            different = client.post(
                "/api/cases", headers=self.headers(self.owner_token, key), json=body
            )
        self.assertEqual(accepted.status_code, 200, accepted.text)
        self.assertEqual(repeated.status_code, 200, repeated.text)
        self.assertEqual(repeated.json(), accepted.json())
        self.assertEqual(different.status_code, 409, different.text)
        self.assertEqual(
            (accepted.json()["status"], accepted.json()["failure_code"]),
            ("failed", "policy_evidence_invalid"),
        )
        self.assertEqual(self.database_counts(UUID(accepted.json()["id"]))["actions"], 0)

    def test_valid_evidence_extras_at_size_limit_remain_replayable(self):
        evidence = {**late_policy(), "padding": ""}
        source = payload("ORDER-VALID-SIZE", "79.00", 4, [evidence])
        normalized = OrderResolutionRules().normalize_input(source)
        size = len(
            json.dumps(
                normalized,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        )
        evidence["padding"] = "x" * (16_384 - size)
        body = {"reviewer_id": REVIEWER, "payload": source}
        key = "valid-evidence-size"
        with self.client() as client:
            accepted = client.post(
                "/api/cases", headers=self.headers(self.owner_token, key), json=body
            )
            evidence["padding"] = "y" + evidence["padding"][1:]
            replay = client.post(
                "/api/cases", headers=self.headers(self.owner_token, key), json=body
            )
            evidence["padding"] += "z"
            oversized = client.post(
                "/api/cases", headers=self.headers(self.owner_token, key), json=body
            )
        self.assertEqual(accepted.status_code, 200, accepted.text)
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertEqual(replay.json(), accepted.json())
        self.assertEqual(oversized.status_code, 422, oversized.text)
        self.assertEqual(accepted.json()["status"], "completed")
        self.assertEqual(self.database_counts(UUID(accepted.json()["id"]))["actions"], 1)

    def test_invalid_policy_evidence_snapshot_records_failure_without_approval(self):
        for field in ("digest_valid", "current", "applicable"):
            with self.subTest(field=field):
                evidence = late_policy()
                evidence[field] = False
                with self.client() as client:
                    record = self.submit(
                        client,
                        payload("ORDER-LOW", "79.00", 4, [evidence]),
                    )
                snapshot = self.store.acceptance_snapshot(UUID(record["id"]))
                self.assertEqual(
                    (
                        snapshot["status"],
                        snapshot["execution_complete"],
                        snapshot["failure_code"],
                    ),
                    ("failed", True, "policy_evidence_invalid"),
                )
                self.assertIsNone(snapshot["proposal"])
                self.assertIsNone(snapshot["decision"])
                self.assertEqual(snapshot["verified_actions"], [])
                for name in (
                    "approval_requests",
                    "approved",
                    "rejected",
                    "claims",
                    "effects",
                ):
                    self.assertEqual(snapshot["counts"][name], 0)
                self.assertEqual(snapshot["counts"]["terminal"], 1)

    def test_decision_process_death_before_and_after_persistence_recovers_safely(self):
        for mode, return_code, persisted in (
            ("before-decision", 81, 0),
            ("after-decision", 82, 1),
        ):
            with self.subTest(mode=mode):
                with self.client() as client:
                    pending = self.submit(
                        client,
                        payload("ORDER-HIGH", "185.00", 5, [late_policy()]),
                    )
                case_id = UUID(pending["id"])
                self.assertEqual(self.crash_worker(mode, pending).returncode, return_code)
                self.assertEqual(
                    self.durability_counts(case_id)["proposal_decisions"],
                    persisted,
                )
                self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 0)

                if mode == "before-decision":
                    with self.client() as client:
                        response = client.post(
                            f"/api/cases/{case_id}/decision",
                            headers=self.headers(self.reviewer_token),
                            json=self.decision_body(pending, "approved"),
                        )
                        self.assertEqual(response.status_code, 200, response.text)
                else:
                    with self.client() as client:
                        response = client.get(
                            f"/api/cases/{case_id}",
                            headers=self.headers(self.owner_token),
                        )
                        self.assertEqual(response.status_code, 200, response.text)

                completed = self.store.get(case_id)
                self.assertEqual(
                    (
                        completed.status,
                        completed.decision,
                        completed.execution_complete,
                    ),
                    ("completed", "approved", True),
                )
                self.assertEqual(
                    self.durability_counts(case_id),
                    {
                        "proposal_decisions": 1,
                        "effect_claims": 1,
                        "synthetic_effects": 1,
                        "denials": 0,
                    },
                )

    def test_legacy_local_pending_repair_then_crash_resume_is_idempotent(self):
        with self.client() as client:
            pending = self.submit(
                client, payload("ORDER-LEGACY-LOCAL", "185.00", 5, [late_policy()])
            )
        case_id = UUID(pending["id"])
        with self.store.connect() as connection:
            connection.execute(
                """
                UPDATE order_resolution_proposals
                SET decision_handle_digest = NULL, decision_expires_at = NULL,
                    decision_channel = NULL
                WHERE case_id = %s AND is_current
                """,
                (case_id,),
            )
        self.assertIsNone(self.store.get_current_proposal(str(case_id)).decision_handle_digest)

        restarted = OrderResolutionStore(self.settings.database_url)
        self.addCleanup(restarted.close)
        with TestClient(
            create_app(
                self.settings,
                build_application(),
                store=restarted,
                identity=self.identity,
            )
        ) as client:
            stranger = self.tokens.token(
                subject=str(uuid4()),
                scopes="workflow.read workflow.approve",
                roles=["Workflow.Approver"],
            )
            unauthorized = client.post(
                f"/api/cases/{case_id}/decision",
                headers=self.headers(stranger),
                json=self.decision_body(pending, "approved"),
            )
            self.assertEqual(unauthorized.status_code, 403, unauthorized.text)
            self.assertIsNone(restarted.get_current_proposal(str(case_id)).decision_handle_digest)
            denied = client.post(
                f"/api/cases/{case_id}/decision",
                headers=self.headers(self.reviewer_token),
                json={**self.decision_body(pending, "approved"), "handle": "forged"},
            )
            self.assertEqual(denied.status_code, 403, denied.text)
        repaired = restarted.get_current_proposal(str(case_id))
        self.assertEqual(
            repaired.decision_handle_digest,
            hashlib.sha256(pending["decision_handle"].encode()).hexdigest(),
        )
        self.assertEqual(repaired.decision_channel, "api")
        self.assertIsNotNone(repaired.decision_expires_at)
        self.assertEqual(self.crash_worker("after-decision", pending).returncode, 82)
        self.assertEqual(self.crash_worker("after-effect", pending).returncode, 84)
        self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 1)
        self.assertIsNone(self.action(case_id))

        with TestClient(
            create_app(
                self.settings,
                build_application(),
                store=restarted,
                identity=self.identity,
            )
        ) as client:
            for _ in range(2):
                response = client.get(
                    f"/api/cases/{case_id}", headers=self.headers(self.owner_token)
                )
                self.assertEqual(response.status_code, 200, response.text)
                self.assertTrue(response.json()["execution_complete"])
        self.assertEqual(
            self.durability_counts(case_id),
            {
                "proposal_decisions": 1,
                "effect_claims": 1,
                "synthetic_effects": 1,
                "denials": 2,
            },
        )
        self.assertEqual(self.database_counts(case_id)["actions"], 1)
        self.assertEqual(restarted.get_current_proposal(str(case_id)), repaired)

    def test_legacy_local_unbound_approval_can_be_decided(self):
        with self.client() as client:
            pending = self.submit(
                client, payload("ORDER-LEGACY-DECIDE", "185.00", 5, [late_policy()])
            )
            case_id = UUID(pending["id"])
            with self.store.connect() as connection:
                connection.execute(
                    """
                    UPDATE order_resolution_proposals
                    SET decision_handle_digest = NULL, decision_expires_at = NULL,
                        decision_channel = NULL
                    WHERE case_id = %s AND is_current
                    """,
                    (case_id,),
                )
            response = client.post(
                f"/api/cases/{case_id}/decision",
                headers=self.headers(self.reviewer_token),
                json=self.decision_body(pending, "approved"),
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(response.json()["execution_complete"])
        self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 1)
        self.assertEqual(self.durability_counts(case_id)["proposal_decisions"], 1)

    def test_effect_process_death_before_and_after_send_reconciles_once(self):
        for mode, return_code, effects_after_crash in (
            ("before-effect", 83, 0),
            ("after-effect", 84, 1),
        ):
            with self.subTest(mode=mode):
                with self.client() as client:
                    pending = self.submit(
                        client,
                        payload("ORDER-HIGH", "185.00", 5, [late_policy()]),
                    )
                case_id = UUID(pending["id"])
                self.assertEqual(
                    self.crash_worker("after-decision", pending).returncode,
                    82,
                )
                self.assertEqual(self.crash_worker(mode, pending).returncode, return_code)
                self.assertEqual(
                    self.durability_counts(case_id)["synthetic_effects"],
                    effects_after_crash,
                )
                self.assertIsNone(self.action(case_id))

                with self.client() as client:
                    response = client.get(
                        f"/api/cases/{case_id}",
                        headers=self.headers(self.owner_token),
                    )
                    self.assertEqual(response.status_code, 200, response.text)

                completed = self.store.get(case_id)
                self.assertTrue(completed.execution_complete)
                self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 1)
                self.assertEqual(self.durability_counts(case_id)["effect_claims"], 1)
                self.assertIsNotNone(self.action(case_id))

    def test_timeout_after_send_is_unknown_then_authoritatively_reconciled(self):
        with self.client() as client:
            pending = self.submit(
                client,
                payload("ORDER-HIGH", "185.00", 5, [late_policy()]),
            )
        case_id = UUID(pending["id"])
        self.assertEqual(self.crash_worker("after-decision", pending).returncode, 82)

        destination = PostgresSyntheticDestination(self.store)
        destination.timeout_after_send_once = True
        host = OrderResolutionWorkflowHost(
            self.store,
            RecordOrderResolutionAction(self.store, destination),
            self.settings.checkpoint_root,
            build_order_resolution_workflow,
        )
        with self.assertRaises(ActionError):
            asyncio.run(host.resume(case_id))
        self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 1)
        with self.store.connect() as connection:
            status = connection.execute(
                "SELECT status FROM order_resolution_effects WHERE case_id = %s",
                (case_id,),
            ).fetchone()["status"]
        self.assertEqual(status, "unknown")

        asyncio.run(host.resume(case_id))
        self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 1)
        self.assertEqual(self.store.get(case_id).status, "completed")
        self.assertEqual(len(destination.timeouts), 3)
        self.assertTrue(all(0 < value <= 5.0 for value in destination.timeouts))

    def test_unauthorized_stale_conflicting_and_concurrent_decisions_fail_closed(self):
        with self.client() as client:
            pending = self.submit(
                client,
                payload("ORDER-HIGH", "185.00", 5, [late_policy()]),
            )
            case_id = UUID(pending["id"])
            stranger = self.tokens.token(
                subject=str(uuid4()),
                scopes="workflow.read workflow.approve",
                roles=["Workflow.Approver"],
            )
            denied = client.post(
                f"/api/cases/{case_id}/decision",
                headers=self.headers(stranger),
                json=self.decision_body(pending, "approved"),
            )
            self.assertEqual(denied.status_code, 403)
            stale = self.decision_body(pending, "approved")
            stale["proposal_version"] = 2
            denied = client.post(
                f"/api/cases/{case_id}/decision",
                headers=self.headers(self.reviewer_token),
                json=stale,
            )
            self.assertEqual(denied.status_code, 403)
        self.assertEqual(self.durability_counts(case_id)["denials"], 2)
        self.assertEqual(self.durability_counts(case_id)["synthetic_effects"], 0)

        def decide(value):
            with self.client() as client:
                return client.post(
                    f"/api/cases/{case_id}/decision",
                    headers=self.headers(self.reviewer_token),
                    json=self.decision_body(pending, value),
                ).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(decide, ("approved", "rejected")))
        self.assertEqual(sorted(statuses), [200, 409])
        final = self.store.get(case_id)
        self.assertIn(final.status, ("completed", "rejected"))
        self.assertEqual(
            self.durability_counts(case_id)["synthetic_effects"],
            int(final.status == "completed"),
        )


if __name__ == "__main__":
    unittest.main()
