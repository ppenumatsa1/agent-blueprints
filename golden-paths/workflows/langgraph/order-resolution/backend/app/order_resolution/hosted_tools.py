"""Server-owned human grants and atomic synthetic-read receipts.

Platform identifiers are selectors asserted by the authenticated hosted workload,
never credentials. Only the authenticated owner's API start can issue a grant.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from psycopg.types.json import Jsonb

from app.domain.errors import AccessDenied
from app.order_resolution import demo_data
from app.order_resolution.tool_contracts import OrderSummary, PaymentSummary


def enabled() -> bool:
    return os.environ.get("ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED") == "true"


def issue_grant(connection, case_id, principal, conversation_id) -> None:
    if not enabled():
        return
    mapping = connection.execute(
        "SELECT order_id FROM order_demo_case_orders WHERE tenant_id=%s AND case_id=%s",
        (principal.tenant_id, case_id),
    ).fetchone()
    if mapping is None:
        return
    now = datetime.now(timezone.utc)
    expiry = principal.token_expires_at
    if (
        not isinstance(expiry, datetime)
        or expiry.tzinfo is None
        or expiry <= now
        or "workflow.read" not in principal.scopes
        or "Workflow.User" not in principal.roles
    ):
        raise AccessDenied("A current authenticated human start is required.")
    existing = connection.execute(
        "SELECT * FROM order_resolution_hosted_tool_runs WHERE case_id=%s FOR UPDATE",
        (case_id,),
    ).fetchone()
    if existing is not None:
        if (
            existing["tenant_id"] != principal.tenant_id
            or existing["subject_id"] != principal.subject
            or existing["conversation_id"] != conversation_id
            or frozenset(existing["scopes"]) != principal.scopes
            or frozenset(existing["roles"]) != principal.roles
        ):
            raise AccessDenied("The tool start grant cannot change identity.")
        return
    connection.execute(
        """
        INSERT INTO order_resolution_hosted_tool_runs
          (binding_id,run_id,case_id,tenant_id,subject_id,conversation_id,channel,
           purpose,scopes,roles,issued_at,expires_at)
        VALUES (%s,%s,%s,%s,%s,%s,'foundry-responses','order-tool-read',%s,%s,%s,%s)
        """,
        (
            uuid4(),
            uuid4(),
            case_id,
            principal.tenant_id,
            principal.subject,
            conversation_id,
            Jsonb(sorted(principal.scopes)),
            Jsonb(sorted(principal.roles)),
            now,
            min(expiry, now + timedelta(minutes=5)),
        ),
    )


class HostedToolRepository:
    RECONCILIATION_WINDOW = timedelta(minutes=15)

    def __init__(self, store):
        self.store = store

    @staticmethod
    def _platform(body):
        return tuple(
            body[key] for key in ("platform_user_id", "platform_session_id", "platform_call_id")
        )

    def _load(self, connection, case_id, body, *, claim=False):
        connection.execute("SELECT id FROM wf_cases WHERE id=%s FOR UPDATE", (case_id,))
        row = connection.execute(
            """
            SELECT r.*, m.order_id, c.owner_id, c.tenant_id AS case_tenant_id,
                   c.payload->'order'->>'id' AS payload_order_id
            FROM order_resolution_hosted_tool_runs r
            JOIN wf_cases c ON c.id=r.case_id
            JOIN order_demo_case_orders m ON m.case_id=r.case_id AND m.tenant_id=r.tenant_id
            WHERE r.case_id=%s FOR UPDATE OF r
            """,
            (case_id,),
        ).fetchone()
        now = datetime.now(timezone.utc)
        if (
            row is None
            or row["revoked_at"] is not None
            or row["tenant_id"] != row["case_tenant_id"]
            or row["subject_id"] != row["owner_id"]
            or row["order_id"] != row["payload_order_id"]
            or row["conversation_id"] != body["conversation_id"]
            or body["channel"] != row["channel"]
            or body["channel"] != "foundry-responses"
            or row["purpose"] != "order-tool-read"
            or not row["issued_at"] <= now < row["expires_at"] + self.RECONCILIATION_WINDOW
        ):
            raise AccessDenied("Tool authority is unavailable.")
        current = tuple(
            row[key] for key in ("platform_user_id", "platform_session_id", "platform_call_id")
        )
        requested = self._platform(body)
        if not all(isinstance(value, str) and 0 < len(value) <= 512 for value in requested):
            raise AccessDenied("The platform binding is invalid.")
        if claim and current == (None, None, None) and now < row["expires_at"]:
            connection.execute(
                """
                UPDATE order_resolution_hosted_tool_runs
                SET platform_user_id=%s,platform_session_id=%s,platform_call_id=%s
                WHERE binding_id=%s
                """,
                (*requested, row["binding_id"]),
            )
        elif current != requested:
            raise AccessDenied("The platform binding does not match.")
        return row

    def claim(self, case_id, body):
        with self.store.connect() as connection:
            return self._output(self._load(connection, case_id, body, claim=True))

    def claim_if_present(self, case_id, body):
        with self.store.connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM order_resolution_hosted_tool_runs WHERE case_id=%s",
                (case_id,),
            ).fetchone()
            if row is not None:
                self._load(connection, case_id, body, claim=True)

    def authority(self, case_id, body):
        with self.store.connect() as connection:
            return self._output(self._load(connection, case_id, body))

    @staticmethod
    def _output(row):
        return {
            key: row[key]
            for key in (
                "binding_id",
                "run_id",
                "case_id",
                "tenant_id",
                "subject_id",
                "conversation_id",
                "channel",
                "purpose",
                "scopes",
                "roles",
                "issued_at",
                "expires_at",
                "order_id",
            )
        }

    @staticmethod
    def _receipt(row):
        payload = row["payload"]
        digest = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest()
        if digest != row["payload_digest"]:
            raise AccessDenied("The durable tool receipt is invalid.")
        return {
            "payload": payload,
            "execution_id": str(row["execution_id"]),
            "run_id": str(row["run_id"]),
            "tool_name": row["tool_name"],
        }

    def read(self, case_id, body, tool, *, request=None, binding_id=None, cached_only=False):
        if tool not in ("get_order_summary", "get_payment_summary"):
            raise AccessDenied("Read not authorized.")
        with self.store.connect() as connection:
            row = self._load(connection, case_id, body)
            if binding_id is not None and str(row["binding_id"]) != binding_id:
                raise AccessDenied("Read not authorized.")
            if request is not None and (
                request.order_id != row["order_id"] or request.run_id != str(row["run_id"])
            ):
                raise AccessDenied("Read not authorized.")
            from pathlib import Path
            from app.order_resolution.tool_policy import load_policy_path

            policy = load_policy_path(Path(__file__).parent / "assets" / "order-tools.yaml")
            if (
                "workflow.read" not in row["scopes"]
                or "Workflow.User" not in row["roles"]
                or not policy.authorize(tool, row["roles"])
            ):
                raise AccessDenied("Read not authorized.")
            receipt = connection.execute(
                "SELECT * FROM order_resolution_tool_executions WHERE run_id=%s AND tool_name=%s",
                (row["run_id"], tool),
            ).fetchone()
            if receipt is not None:
                return self._receipt(receipt)
            if cached_only:
                return None
            if datetime.now(timezone.utc) >= row["expires_at"]:
                raise AccessDenied("The human tool grant has expired.")
            result = getattr(demo_data, tool)(
                connection,
                tenant_id=row["tenant_id"],
                case_id=case_id,
                order_id=row["order_id"],
            )
            result_type = OrderSummary if tool == "get_order_summary" else PaymentSummary
            payload = result_type.model_validate(result).model_dump()
            if payload["order_id"] != row["order_id"]:
                raise AccessDenied("Read not authorized.")
            digest = hashlib.sha256(
                json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
            ).hexdigest()
            execution = {
                "execution_id": uuid4(),
                "run_id": row["run_id"],
                "tool_name": tool,
                "payload": payload,
                "payload_digest": digest,
            }
            connection.execute(
                """
                INSERT INTO order_resolution_tool_executions
                  (execution_id,run_id,tool_name,payload,payload_digest,completed_at)
                VALUES (%s,%s,%s,%s,%s,now())
                """,
                (
                    execution["execution_id"],
                    execution["run_id"],
                    tool,
                    Jsonb(payload),
                    digest,
                ),
            )
            from app.api.studio_schemas import ToolObservedEventData
            from app.order_resolution.events import append_tool_observation

            append_tool_observation(
                connection,
                case_id,
                execution["execution_id"],
                ToolObservedEventData(
                    tool=tool, state="succeeded", correlation_id=execution["execution_id"]
                ),
            )
            return self._receipt(execution)
