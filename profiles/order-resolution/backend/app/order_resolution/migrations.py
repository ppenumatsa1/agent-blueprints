import argparse
import hashlib
import os
from pathlib import Path

import psycopg

from app.infrastructure.migrations import upgrade as upgrade_base


ROOT = Path(__file__).resolve().parents[2] / "migrations"
MIGRATION = ROOT / "0001_order_resolution_durability.sql"
MIGRATION_SHA256 = "09cf3a6023b6070828ba82ce8ab71a7ad966933ab0414ea2980b7eb5a06c32cf"
HOSTED_MIGRATION = ROOT / "0002_order_resolution_hosted_identity.sql"
HOSTED_MIGRATION_SHA256 = "b68932f657dc13a771a399acecedac7840378b3e8bf1c51c13a8f58db9415b6f"
HOSTED_DECISION_MIGRATION = ROOT / "0003_order_resolution_hosted_decision_intents.sql"
HOSTED_DECISION_MIGRATION_SHA256 = (
    "92eceac225f5369ef207ef23c0dd4f350bce30a58dbe2b42d70389700157d247"
)
HOSTED_RESPONSE_MIGRATION = ROOT / "0004_order_resolution_hosted_response_outcomes.sql"
HOSTED_RESPONSE_MIGRATION_SHA256 = (
    "8ef850de0f196d738eee64219aa160dc7ec3719b67c07cb81bd1b687afabc876"
)
HOSTED_START_CLAIM_MIGRATION = ROOT / "0005_order_resolution_hosted_start_claim.sql"
HOSTED_START_CLAIM_MIGRATION_SHA256 = (
    "ba35f595998c24696e5b7aea4a7beccfc826e4f9218d2fcdf11e05fdabf29b4f"
)
OBSERVATION_MIGRATION = ROOT / "0006_order_resolution_observations.sql"
OBSERVATION_MIGRATION_SHA256 = "c12a189351203e912eb20214bc6f51dda8bd047964490ffbae7d2311ac6d3781"
EVENT_MIGRATION = ROOT / "0007_order_resolution_workflow_events.sql"
EVENT_MIGRATION_SHA256 = "7eee176ebc88f3981f9d9f373726c2eeb3aa6d0d3ee1f6da6afa1f4426350ca9"
NATIVE_STAGES_MIGRATION = ROOT / "0008_order_resolution_native_stages.sql"
NATIVE_STAGES_MIGRATION_SHA256 = "82cfaef455cdef1886dd036163e218acb4138c7d9d67a8ee73b76cf67ae902fb"
TABLES = (
    "order_resolution_requests",
    "order_resolution_proposals",
    "order_resolution_decisions",
    "order_resolution_effects",
    "order_resolution_synthetic_effects",
    "order_resolution_actions",
    "order_resolution_audit",
    "order_resolution_hosted_operations",
    "order_resolution_hosted_bindings",
    "order_resolution_hosted_decision_intents",
    "order_resolution_observations",
    "order_resolution_observation_batches",
    "order_resolution_observation_schema",
    "order_resolution_event_schema",
    "order_resolution_event_heads",
    "order_resolution_events",
)


class OrderResolutionSchemaError(RuntimeError):
    pass


def _sql() -> str:
    value = MIGRATION.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode("utf-8")).hexdigest() != MIGRATION_SHA256:
        raise OrderResolutionSchemaError("The Order Resolution migration has changed.")
    return value


def _hosted_sql() -> str:
    value = HOSTED_MIGRATION.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode("utf-8")).hexdigest() != HOSTED_MIGRATION_SHA256:
        raise OrderResolutionSchemaError("The hosted identity migration has changed.")
    return value


def _hosted_decision_sql() -> str:
    value = HOSTED_DECISION_MIGRATION.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode("utf-8")).hexdigest() != HOSTED_DECISION_MIGRATION_SHA256:
        raise OrderResolutionSchemaError("The hosted decision migration has changed.")
    return value


def _hosted_response_sql() -> str:
    value = HOSTED_RESPONSE_MIGRATION.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode("utf-8")).hexdigest() != HOSTED_RESPONSE_MIGRATION_SHA256:
        raise OrderResolutionSchemaError("The hosted response outcome migration has changed.")
    return value


def _hosted_start_claim_sql() -> str:
    value = HOSTED_START_CLAIM_MIGRATION.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode("utf-8")).hexdigest() != HOSTED_START_CLAIM_MIGRATION_SHA256:
        raise OrderResolutionSchemaError("The hosted start claim migration has changed.")
    return value


def _observation_sql() -> str:
    value = OBSERVATION_MIGRATION.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode("utf-8")).hexdigest() != OBSERVATION_MIGRATION_SHA256:
        raise OrderResolutionSchemaError("The observation migration has changed.")
    return value


def _event_sql() -> str:
    value = EVENT_MIGRATION.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode("utf-8")).hexdigest() != EVENT_MIGRATION_SHA256:
        raise OrderResolutionSchemaError("The workflow event migration has changed.")
    return value


def _native_stages_sql() -> str:
    value = NATIVE_STAGES_MIGRATION.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode("utf-8")).hexdigest() != NATIVE_STAGES_MIGRATION_SHA256:
        raise OrderResolutionSchemaError("The native stage migration has changed.")
    return value


def validate_connection(connection) -> None:
    missing = []
    for table in TABLES:
        row = connection.execute("SELECT to_regclass(%s) AS relation", (table,)).fetchone()
        relation = row["relation"] if isinstance(row, dict) else row[0]
        if relation is None:
            missing.append(table)
    if missing:
        raise OrderResolutionSchemaError(
            "The Order Resolution schema is not migrated: " + ", ".join(missing)
        )
    if (
        connection.execute(
            """
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'order_resolution_hosted_operations'::regclass
            AND conname = 'order_resolution_hosted_operations_outcome_check'
        """
        ).fetchone()
        is None
    ):
        raise OrderResolutionSchemaError("The hosted response outcome migration is required.")
    if (
        connection.execute(
            """
        SELECT 1 FROM pg_attribute
        WHERE attrelid = 'order_resolution_hosted_operations'::regclass
            AND attname = 'first_request_id' AND NOT attisdropped
            AND atttypid = 'uuid'::regtype AND NOT attnotnull
        """
        ).fetchone()
        is None
    ):
        raise OrderResolutionSchemaError("The hosted start claim migration is required.")
    if (
        connection.execute(
            """
            SELECT 1 FROM order_resolution_event_schema s
            JOIN pg_trigger t ON t.tgrelid = 'order_resolution_events'::regclass
            WHERE s.version = 1 AND t.tgname = 'order_resolution_events_immutable'
                AND t.tgenabled <> 'D' AND NOT t.tgisinternal
            """
        ).fetchone()
        is None
    ):
        raise OrderResolutionSchemaError("The workflow event migration is required.")
    if (
        connection.execute(
            """
            SELECT 1 FROM pg_constraint
            WHERE conrelid = 'order_resolution_observations'::regclass
                AND conname = 'order_resolution_observations_stage_v2_check'
                AND contype = 'c' AND convalidated
            """
        ).fetchone()
        is None
    ):
        raise OrderResolutionSchemaError("The native stage migration is required.")
    if (
        connection.execute(
            """
            SELECT 1 FROM pg_constraint
            WHERE conrelid = 'order_resolution_events'::regclass
                AND conname = 'order_resolution_events_event_type_v2_check'
                AND contype = 'c' AND convalidated
            """
        ).fetchone()
        is None
    ):
        raise OrderResolutionSchemaError("The native event migration is required.")


def upgrade(dsn: str, *, connect=None) -> None:
    upgrade_base(dsn, connect=connect)
    with (connect or (lambda: psycopg.connect(dsn)))() as connection:
        schema = connection.execute("SELECT current_schema()").fetchone()[0]
        if not schema:
            raise OrderResolutionSchemaError("The database search path has no current schema.")
        connection.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(current_database() || ':' || %s, 1))",
            (schema,),
        )
        connection.execute(_sql())
        connection.execute(_hosted_sql())
        connection.execute(_hosted_decision_sql())
        connection.execute(_hosted_response_sql())
        connection.execute(_hosted_start_claim_sql())
        connection.execute(_observation_sql())
        connection.execute(_event_sql())
        connection.execute(_native_stages_sql())
        validate_connection(connection)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("upgrade",))
    parser.parse_args()
    dsn = os.environ.get("MIGRATION_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not dsn:
        parser.error("MIGRATION_DATABASE_URL or DATABASE_URL is required.")
    from app.infrastructure.database import connector_from_environment

    connector = connector_from_environment(dsn)
    upgrade(dsn, connect=lambda: connector.connect(dict_rows=False))


if __name__ == "__main__":
    main()
