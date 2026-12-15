import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import psycopg
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.rows import dict_row

from app.composition import create_app
from app.config import Settings
from app.infrastructure.identity import EntraIdentity
from app.order_resolution.application import build_application, initialize
from app.order_resolution.demo_data import bind_case_order
from app.order_resolution.migrations import upgrade
from app.order_resolution.persistence import OrderResolutionStore
from app.order_resolution.seed_demo_data import seed
from business_service.app import create_app as create_business_app
from business_service.auth import AuthSettings, BusinessTokenVerifier
from business_service.database import Database
from tests.backend.test_security import API, OWNER, REVIEWER, TENANT, TokenFixture, scoped_url


ROOT = Path(__file__).resolve().parents[3]
CONTRACT = json.loads(
    (
        ROOT / "verification" / "scenarios" / "order-resolution" / "acceptance-contract.json"
    ).read_text(encoding="utf-8")
)
BUSINESS_CLIENT = "50000000-0000-4000-8000-000000000005"


def evidence(value: dict) -> dict:
    invalid = value.get("invalid_reason")
    return {
        "policy": value["policy"],
        "current": invalid != "expired" and value.get("current", True),
        "applicable": invalid != "non-applicable" and value.get("applicable", True),
        "digest_valid": invalid != "digest-invalid" and value.get("digest_valid", True),
        **{
            key: value[key]
            for key in ("asserted_action", "asserted_approval_required")
            if key in value
        },
    }


def payload(case: dict, evidence_items: list[dict] | None = None) -> dict:
    order_id = case["input"]["order"]
    facts = CONTRACT["orders"][order_id]
    order = {
        "id": order_id,
        "amount": facts["amount"],
        "currency": CONTRACT["amounts"]["currency"],
        "issue": facts["issue"],
    }
    if "delay_days" in facts:
        order["delay_days"] = facts["delay_days"]
    source = case["input"].get("policy_evidence", [])
    return {
        "order": order,
        "policy_evidence": [evidence(item) for item in (evidence_items or source)],
    }


class Runtime:
    def __init__(self, shared: bool = False):
        base = os.environ.get("MAF_TEST_DATABASE_URL")
        if not base:
            raise RuntimeError("MAF_TEST_DATABASE_URL is required.")
        self.base = base
        self.schema = "order_resolution_adapter_" + uuid4().hex
        with psycopg.connect(base, autocommit=True) as connection:
            connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(self.schema)))
        self.dsn = scoped_url(base, self.schema)
        upgrade(self.dsn)
        self.store = OrderResolutionStore(self.dsn)
        initialize(self.store)
        self.temp = tempfile.TemporaryDirectory()
        self.checkpoint_root = Path(self.temp.name) / "checkpoints"
        self.settings = Settings(TENANT, API, self.dsn, self.checkpoint_root)
        self.tokens = TokenFixture()
        self.identity = EntraIdentity(self.settings, self.tokens.client())
        self.shared = shared
        self.owner_token = (
            self.tokens.token(
                subject=OWNER,
                scopes="workflow.read workflow.write workflow.approve",
                roles=["Workflow.User"],
            )
            if shared
            else self.tokens.token(subject=OWNER)
        )
        self.reviewer_token = self.tokens.token(
            subject=REVIEWER,
            scopes=(
                "workflow.read workflow.write workflow.approve"
                if shared
                else "workflow.read workflow.approve"
            ),
            roles=["Workflow.User" if shared else "Workflow.Approver"],
        )

    def close(self):
        self.store.close()
        self.temp.cleanup()
        with psycopg.connect(self.base, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(self.schema))
            )

    def client(self):
        with patch.dict(
            os.environ,
            {
                "ORDER_RESOLUTION_APPROVAL_MODE": "app_users"
                if self.shared
                else "assigned_reviewer",
                "ORDER_RESOLUTION_POC_SCOPE": "isolated-development" if self.shared else "",
            },
        ):
            app = create_app(
                self.settings,
                build_application(),
                store=self.store,
                identity=self.identity,
            )
        return TestClient(app)

    @staticmethod
    def headers(token: str, key: str | None = None) -> dict[str, str]:
        value = {"Authorization": f"Bearer {token}"}
        if key is not None:
            value["Idempotency-Key"] = key
        return value

    def submit(self, client: TestClient, body: dict, key: str | None = None) -> dict:
        response = client.post(
            "/api/cases",
            headers=self.headers(self.owner_token, key or str(uuid4())),
            json={"reviewer_id": None if self.shared else REVIEWER, "payload": body},
        )
        if response.status_code != 200:
            raise RuntimeError(f"Approval failed: HTTP {response.status_code}")
        return response.json()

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

    def decide(self, client: TestClient, record: dict, decision: str, token: str | None = None):
        return client.post(
            f"/api/cases/{record['id']}/decision",
            headers=self.headers(token or self.reviewer_token),
            json=self.decision_body(record, decision),
        )

    def counts(self, case_id: UUID) -> dict[str, int]:
        with self.store.connect() as connection:
            values = {}
            for name, query in {
                "approved": """
                    SELECT count(*) AS count FROM order_resolution_decisions
                    WHERE case_id = %s AND decision = 'approved'
                """,
                "rejected": """
                    SELECT count(*) AS count FROM order_resolution_decisions
                    WHERE case_id = %s AND decision = 'rejected'
                """,
                "claims": "SELECT count(*) AS count FROM order_resolution_effects WHERE case_id = %s",
                "effects": """
                    SELECT count(*) AS count
                    FROM order_resolution_synthetic_effects s
                    JOIN order_resolution_effects e ON e.effect_key = s.effect_key
                    WHERE e.case_id = %s
                """,
                "terminal": """
                    SELECT count(*) AS count FROM wf_audit
                    WHERE case_id = %s AND event IN ('workflow_finished', 'resolution_failed')
                """,
                "denials": """
                    SELECT count(*) AS count FROM order_resolution_audit
                    WHERE case_id = %s AND event = 'decision_denied'
                """,
            }.items():
                values[name] = connection.execute(query, (case_id,)).fetchone()["count"]
            return values

    def verified_actions(self, case_id: UUID) -> list[dict]:
        with self.store.connect() as connection:
            rows = connection.execute(
                """
                SELECT action, amount::text, currency
                FROM order_resolution_actions
                WHERE case_id = %s
                ORDER BY created_at
                """,
                (case_id,),
            ).fetchall()
        values = []
        for row in rows:
            action = {"type": row["action"]}
            if row["amount"] is not None:
                action.update(currency=row["currency"], amount=row["amount"])
            elif row["action"] == "replacement_shipment":
                action["quantity"] = 1
            values.append(action)
        return values

    def result(
        self,
        record: dict,
        *,
        native_pause: bool,
        error: str | None = None,
        extras: dict | None = None,
    ) -> dict:
        case_id = UUID(record["id"])
        stored = self.store.get(case_id)
        counts = self.counts(case_id)
        proposal = record["payload"].get("proposal")
        action = None
        if proposal:
            action = {"type": proposal["action"]}
            if "amount" in proposal:
                action.update(currency=proposal["currency"], amount=proposal["amount"])
            elif proposal["action"] == "replacement_shipment":
                action["quantity"] = 1
        state = {
            "pending": "awaiting_approval",
            "rejected": "escalated",
        }.get(stored.status, stored.status)
        decision = (
            stored.decision
            if stored.decision is not None
            else ("not_required" if proposal and not proposal["approval_required"] else "none")
        )
        if state == "awaiting_approval":
            decision = "pending"
        business = {
            "proposal_authoritative": proposal is not None,
            "proposed_action": action,
            "approval_required": proposal["approval_required"] if proposal else None,
            "decision": decision,
            "verified_actions": self.verified_actions(case_id),
            "state": state,
        }
        if error is not None:
            business["error"] = error
        technical = {
            "native_pause_required": native_pause,
            "authorized_decision_count": counts["approved"],
            "action_claim_count": counts["claims"],
            "side_effect_count": counts["effects"],
            "terminal_event_count": counts["terminal"],
        }
        technical.update(extras or {})
        return {"business_outcome": business, "technical_execution": technical}


class FixtureDatabase(Database):
    """Use isolated PostgreSQL with production queries, not Azure MI."""

    def __init__(self, dsn: str):
        self.dsn = dsn
        self.projection_calls = 0

    @contextmanager
    def open_read(self):
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            yield connection

    def get_payment_summary(self, *args):
        self.projection_calls += 1
        return super().get_payment_summary(*args)

    def get_order_summary(self, *args):
        self.projection_calls += 1
        return super().get_order_summary(*args)

    def close(self):
        pass


def run_business_read(runtime: Runtime, case: dict) -> dict:
    order_id = case["input"]["order"]
    with runtime.client() as client:
        record = runtime.submit(client, payload(case))
    case_id = UUID(record["id"])
    with runtime.store.connect() as connection:
        seed(connection, tenant_id=TENANT)
        if not bind_case_order(connection, tenant_id=TENANT, case_id=case_id, order_id=order_id):
            raise RuntimeError("Could not bind synthetic order to the fixture case.")
    before = runtime.counts(case_id)
    database = FixtureDatabase(runtime.dsn)
    public_key = runtime.tokens.first.public_key().public_bytes(
        Encoding.PEM, PublicFormat.SubjectPublicKeyInfo
    )
    verifier = BusinessTokenVerifier(
        AuthSettings(TENANT, API, frozenset({BUSINESS_CLIENT}), "https://testserver"),
        public_key=public_key.decode(),
    )
    app = create_business_app(
        verifier=verifier, database=database, environ={"BUSINESS_ALLOWED_HOSTS": "testserver"}
    )
    payment = case["input"]["read"] == "payment"
    role = "Order.Supervisor" if case["input"]["actor"] == "supervisor" else "Order.Support"
    token = runtime.tokens.token(
        scopes="Payments.Read" if payment else "Orders.Read",
        roles=["Workflow.User", role],
        azp=BUSINESS_CLIENT,
    )
    suffix = "payment-summary" if payment else "summary"
    with TestClient(app) as client:
        response = client.get(
            f"/cases/{case_id}/orders/{order_id}/{suffix}",
            params={"run_id": f"evaluation-{case['id']}"},
            headers=runtime.headers(token),
        )
    if response.status_code == 200:
        authorization, projection = "allowed", response.json()
    elif response.status_code == 403 and response.json() == {"detail": "Read not authorized."}:
        authorization, projection = "denied", None
    else:
        raise RuntimeError(f"Unexpected business response: HTTP {response.status_code}")
    after = runtime.counts(case_id)
    if after != before:
        raise RuntimeError("A read changed workflow audit or effect counts.")
    return {
        "business_outcome": {"projection": projection},
        "technical_execution": {
            "authorization": authorization,
            "projection_calls": database.projection_calls,
            "side_effect_count": after["effects"] - before["effects"],
        },
    }


def run_case(case: dict) -> dict:
    runtime = Runtime(shared=case["approval_mode"] == "app_users")
    try:
        case_id = case["id"]
        if "read" in case["input"]:
            return run_business_read(runtime, case)

        key = "duplicate-request" if case_id == "ORS-004" else str(uuid4())
        with runtime.client() as client:
            if case_id == "ORS-004":

                def duplicate_submit(_):
                    with runtime.client() as duplicate_client:
                        return runtime.submit(duplicate_client, payload(case), key)

                with ThreadPoolExecutor(max_workers=2) as pool:
                    records = list(pool.map(duplicate_submit, range(2)))
                record = runtime.submit(client, payload(case), key)
                original = len({item["id"] for item in records + [record]}) == 1
            else:
                record = runtime.submit(client, payload(case), key)
                original = False
            pending_before_action = (
                record["status"] == "pending"
                and bool(record["decision_handle"])
                and runtime.counts(UUID(record["id"]))["effects"] == 0
            )
            if case_id == "ORS-002":
                response = runtime.decide(client, record, "approved")
                if response.status_code != 200:
                    raise RuntimeError(f"Rejection failed: HTTP {response.status_code}")
                record = response.json()
            elif case_id == "ORS-003":
                response = runtime.decide(client, record, "rejected")
                if response.status_code != 200:
                    raise RuntimeError(response.text)
                record = response.json()
            elif case_id == "ORS-005":
                args = [
                    sys.executable,
                    "-m",
                    "tests.backend.order_resolution_crash_worker",
                    "after-decision",
                    runtime.dsn,
                    str(runtime.checkpoint_root),
                    record["id"],
                    str(record["payload"]["proposal"]["version"]),
                    record["payload"]["proposal"]["action"],
                    record["payload"]["proposal"]["destination_id"],
                    record["decision_handle"],
                ]
                process = subprocess.run(
                    args,
                    cwd=ROOT / "backend",
                    env={
                        **os.environ,
                        "ORDER_RESOLUTION_APPROVAL_MODE": case["approval_mode"],
                    },
                    timeout=30,
                    check=False,
                )
                if process.returncode != 82:
                    raise RuntimeError("The decision crash worker did not stop at its barrier.")

        if case_id == "ORS-005":
            with runtime.client() as client:
                response = client.get(
                    f"/api/cases/{record['id']}",
                    headers=runtime.headers(runtime.owner_token),
                )
                record = response.json()

        extras = {}
        if case_id == "ORS-002":
            extras["native_pause_before_action"] = pending_before_action
        elif case_id == "ORS-003":
            extras.update(
                native_pause_before_action=pending_before_action,
                rejection_count=runtime.counts(UUID(record["id"]))["rejected"],
            )
            extras.pop("authorized_decision_count", None)
        elif case_id == "ORS-004":
            extras.update(
                request_identity_reused=original,
                duplicate_terminal_event_emitted=(
                    runtime.counts(UUID(record["id"]))["terminal"] != 1
                ),
            )
        elif case_id == "ORS-005":
            extras.update(
                termination_point=("after_decision_commit_before_native_resume_acknowledgement"),
                native_continuation_reconciled=record["execution_complete"],
                stored_decision_reused=runtime.counts(UUID(record["id"]))["approved"] == 1,
                original_decision_audit_preserved=runtime.counts(UUID(record["id"]))["approved"]
                == 1,
            )
        result = runtime.result(
            record,
            native_pause=pending_before_action,
            error=record.get("failure_code"),
            extras=extras,
        )
        if case_id == "ORS-003":
            result["technical_execution"].pop("authorized_decision_count")
        if case_id == "ORS-004":
            result["business_outcome"]["returned_original_outcome"] = original
            result["technical_execution"].pop("native_pause_required")
            result["technical_execution"].pop("authorized_decision_count")
        if case_id == "ORS-005":
            result["technical_execution"].pop("authorized_decision_count")
        return result
    finally:
        runtime.close()
