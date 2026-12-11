"""Read-only existing-table projections. No schema creation, seed writes or migrations."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from threading import Lock
from typing import Any
from uuid import UUID

import psycopg
from azure.core.exceptions import AzureError
from azure.identity import ManagedIdentityCredential
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row

POSTGRES_SCOPE = "https://ossrdbms-aad.database.windows.net/.default"
Row = dict[str, Any]
Connection = psycopg.Connection[Row]


@dataclass(frozen=True)
class DatabaseSettings:
    """DSN must be passwordless. MI only; TLS options are not overridable."""

    dsn: str
    managed_identity_client_id: str | None = None

    def __post_init__(self) -> None:
        parameters = conninfo_to_dict(self.dsn)
        allowed = {"host", "port", "dbname", "user", "sslmode", "sslrootcert"}
        if (
            set(parameters) - allowed
            or not all(parameters.get(key) for key in ("host", "dbname", "user"))
            or parameters.get("sslmode", "verify-full") != "verify-full"
            or parameters.get("sslrootcert", "system") != "system"
        ):
            raise ValueError("A passwordless MI DSN with verify-full/system TLS is required.")


class Database:
    def __init__(self, settings: DatabaseSettings) -> None:
        self.settings = settings
        # Construct lazily; importing/creating the ASGI app performs no cloud operation.
        self._credential: ManagedIdentityCredential | None = None
        self._credential_lock = Lock()

    @contextmanager
    def open_read(self) -> Iterator[Connection]:
        if self._credential is None:
            with self._credential_lock:
                if self._credential is None:
                    self._credential = ManagedIdentityCredential(
                        client_id=self.settings.managed_identity_client_id
                    )
        try:
            token = self._credential.get_token(POSTGRES_SCOPE)
            with psycopg.connect(
                self.settings.dsn,
                password=token.token,
                sslmode="verify-full",
                sslrootcert="system",
                connect_timeout=5,
                options="-cdefault_transaction_read_only=on -cstatement_timeout=5000 "
                "-clock_timeout=5000",
                row_factory=dict_row,
            ) as connection:
                # Keep policy and projection on one consistent, read-only snapshot.
                connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                yield connection
        except (psycopg.Error, AzureError):
            # Driver/Azure exceptions can contain connection details. Do not propagate/log them.
            raise RuntimeError("Business data temporarily unavailable.") from None

    def close(self) -> None:
        if self._credential is not None:
            self._credential.close()
            self._credential = None

    def get_case(self, connection: Connection, tenant_id: str, case_id: UUID) -> Row | None:
        return connection.execute(
            """
            SELECT tenant_id, id, owner_id, reviewer_id, approval_mode, approval_policy_version
            FROM wf_cases WHERE tenant_id = %s AND id = %s
            """,
            (tenant_id, case_id),
        ).fetchone()

    def get_pending_hosted_review(
        self,
        connection: Connection,
        *,
        tenant_id: str,
        case_id: UUID,
        subject_id: str,
        handle: str,
        handle_digest: str,
        proposal_version: int,
        decision: str,
    ) -> Row | None:
        return connection.execute(
            """
            SELECT c.payload->'order'->>'id' AS order_id, c.approval_mode
            FROM wf_cases AS c
            JOIN order_resolution_proposals AS p ON p.case_id = c.id AND p.is_current
            JOIN order_resolution_hosted_decision_intents AS i ON i.case_id = c.id
            JOIN order_resolution_hosted_bindings AS b ON b.case_id = c.id
            WHERE c.tenant_id = %(tenant)s AND c.id = %(case)s
                AND c.approval_policy_version = 1 AND c.status = 'pending'
                AND NOT c.execution_complete AND c.failure_code IS NULL
                AND c.request_id = %(handle)s
                AND p.tenant_id = c.tenant_id AND p.owner_id = c.owner_id
                AND p.reviewer_id IS NOT DISTINCT FROM c.reviewer_id
                AND p.approval_mode = c.approval_mode
                AND p.approval_policy_version = c.approval_policy_version
                AND p.proposal_version = %(version)s AND p.approval_required
                AND p.decision_expires_at > clock_timestamp()
                AND p.decision_handle_digest = %(digest)s
                AND p.decision_channel = 'foundry-responses'
                AND i.tenant_id = c.tenant_id AND i.actor_id = %(actor)s
                AND i.proposal_version = p.proposal_version
                AND i.action = p.action AND i.destination_id = p.destination_id
                AND i.handle_digest = p.decision_handle_digest AND i.decision = %(decision)s
                AND i.decision_scope = 'workflow.approve'
                AND i.decision_channel = p.decision_channel
                AND b.tenant_id = c.tenant_id AND b.subject_id = i.actor_id
                AND b.channel = p.decision_channel
                AND b.hosted_status = 'pending' AND b.pending_request_id = c.request_id
                AND (
                    (c.approval_mode = 'assigned_reviewer' AND c.reviewer_id = i.actor_id
                        AND b.principal_kind = 'reviewer')
                    OR (c.approval_mode = 'app_users' AND c.reviewer_id IS NULL
                        AND b.principal_kind = 'approver')
                )
            """,
            {
                "tenant": tenant_id,
                "case": case_id,
                "actor": subject_id,
                "handle": handle,
                "digest": handle_digest,
                "version": proposal_version,
                "decision": decision,
            },
        ).fetchone()

    def get_order_summary(
        self, connection: Connection, tenant_id: str, case_id: UUID, order_id: str
    ) -> Row | None:
        return connection.execute(
            """
            SELECT o.order_id, o.status, c.display_name AS customer_name
            FROM order_demo_case_orders b
            JOIN wf_cases w ON w.id = b.case_id AND w.tenant_id = b.tenant_id
            JOIN order_demo_orders o ON o.tenant_id = b.tenant_id AND o.order_id = b.order_id
            JOIN order_demo_customers c
                ON c.tenant_id = o.tenant_id AND c.customer_id = o.customer_id
            WHERE b.tenant_id = %s AND b.case_id = %s AND b.order_id = %s
            """,
            (tenant_id, case_id, order_id),
        ).fetchone()

    def get_payment_summary(
        self, connection: Connection, tenant_id: str, case_id: UUID, order_id: str
    ) -> Row | None:
        return connection.execute(
            """
            SELECT p.order_id, p.status, p.captured_minor, p.refunded_minor,
                p.currency, p.fake_reference
            FROM order_demo_case_orders b
            JOIN wf_cases w ON w.id = b.case_id AND w.tenant_id = b.tenant_id
            JOIN order_demo_payments p ON p.tenant_id = b.tenant_id AND p.order_id = b.order_id
            WHERE b.tenant_id = %s AND b.case_id = %s AND b.order_id = %s
            """,
            (tenant_id, case_id, order_id),
        ).fetchone()
