import argparse
import hashlib
import json
import os
from pathlib import Path

import psycopg

from app.infrastructure.migrations import upgrade as upgrade_base
from app.infrastructure.migrations import validate as validate_base
from app.infrastructure.migrations import _snapshot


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
APPROVAL_POLICY_MIGRATION = ROOT / "0009_order_resolution_approval_policy.sql"
APPROVAL_POLICY_MIGRATION_SHA256 = (
    "f3581c06b02de24abf17c12773c7dd91b356b72d915d44a9e102ff468af5000c"
)
DEMO_DATA_MIGRATION = ROOT / "0010_order_resolution_demo_data.sql"
DEMO_DATA_MIGRATION_SHA256 = "28ea8ced9e7892beb3fa125d143475346a84876f55ca2ef70ded46a9c9df2994"
DEMO_DATA_MANIFEST = ROOT / "manifests" / "0010_demo_data.json"
DEMO_DATA_MANIFEST_SHA256 = "f0f34cfc0a77a27cedb451493cebd3a9e44cacf03da0f47dac331de8a563f9a6"
TOOL_EVENTS_MIGRATION = ROOT / "0011_order_resolution_tool_events.sql"
TOOL_EVENTS_MIGRATION_SHA256 = "4f08efd013e328925e84c5779bc651dc547a10316ef3788c90b76d6ed3cca142"
HOSTED_TOOLS_MIGRATION = ROOT / "0012_order_resolution_hosted_tools.sql"
HOSTED_TOOLS_MIGRATION_SHA256 = "24f4d02cac06a5bbc49002d759e228e6f5e51e9981f599a8879790d3d753a1ee"
HOSTED_TOOLS_MANIFEST = ROOT / "manifests" / "0012_hosted_tools.json"
HOSTED_TOOLS_MANIFEST_SHA256 = "f873b2b6b3da33c6712ca9286267fbc7f12e14f942dbe36dd3b8a29e011f7790"
CHECKPOINT_MIGRATION = ROOT / "0013_order_resolution_checkpoints.sql"
CHECKPOINT_MIGRATION_SHA256 = "ba8d6954b81b7b73b3e2f23a674ec85dc30bb69263fd78f89c09664b9bc01a72"
HOSTED_TOOLS_TABLES = (
    "order_resolution_hosted_tool_runs",
    "order_resolution_tool_executions",
)
HOSTED_TOOLS_FUNCTIONS = (
    "order_resolution_guard_tool_execution",
    "order_resolution_guard_tool_run",
)
DEMO_TABLES = (
    "order_demo_customers",
    "order_demo_orders",
    "order_demo_payments",
    "order_demo_case_orders",
)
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


def _checkpoint_sql() -> str:
    value = CHECKPOINT_MIGRATION.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode("utf-8")).hexdigest() != CHECKPOINT_MIGRATION_SHA256:
        raise OrderResolutionSchemaError("The Order Resolution checkpoint migration has changed.")
    return value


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


def _approval_policy_sql() -> str:
    value = APPROVAL_POLICY_MIGRATION.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode("utf-8")).hexdigest() != APPROVAL_POLICY_MIGRATION_SHA256:
        raise OrderResolutionSchemaError("The approval policy migration has changed.")
    return value


def _demo_data_sql() -> str:
    value = DEMO_DATA_MIGRATION.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode("utf-8")).hexdigest() != DEMO_DATA_MIGRATION_SHA256:
        raise OrderResolutionSchemaError("The demo data migration has changed.")
    return value


def _tool_events_sql() -> str:
    value = TOOL_EVENTS_MIGRATION.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode("utf-8")).hexdigest() != TOOL_EVENTS_MIGRATION_SHA256:
        raise OrderResolutionSchemaError("The tool event migration has changed.")
    return value


def _hosted_tools_sql() -> str:
    value = HOSTED_TOOLS_MIGRATION.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode("utf-8")).hexdigest() != HOSTED_TOOLS_MIGRATION_SHA256:
        raise OrderResolutionSchemaError("The hosted tool authority migration has changed.")
    return value


class _SnapshotConnection:
    def __init__(self, connection):
        self.connection = connection

    def exec_driver_sql(self, query, parameters):
        cursor = self.connection.execute(query, parameters)

        class Result:
            def all(self):
                rows = cursor.fetchall()
                return [tuple(row.values()) if isinstance(row, dict) else row for row in rows]

        return Result()


def _validate_demo_shape(connection) -> None:
    text = DEMO_DATA_MANIFEST.read_text(encoding="utf-8")
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != DEMO_DATA_MANIFEST_SHA256:
        raise OrderResolutionSchemaError("The demo data schema manifest has changed.")
    manifest = json.loads(text)
    if manifest.get("tables") != list(DEMO_TABLES):
        raise OrderResolutionSchemaError("The demo data schema manifest is invalid.")
    schema = _scalar(connection.execute("SELECT current_schema() AS schema").fetchone(), "schema")
    if not schema:
        raise OrderResolutionSchemaError("The database search path has no current schema.")
    snapshot = _snapshot(_SnapshotConnection(connection), schema, DEMO_TABLES)
    quoted = _scalar(
        connection.execute("SELECT quote_ident(%s) AS name", (schema,)).fetchone(), "name"
    )
    for trigger in snapshot[4]:
        trigger[3] = trigger[3].replace(f" ON {quoted}.", " ON ")
    if snapshot != manifest.get("snapshot"):
        raise OrderResolutionSchemaError("The demo data schema has drifted.")
    cursor = connection.execute(
        """
        SELECT l.lanname, p.prosrc, p.prosecdef, p.proconfig,
               p.pronargs, p.prorettype = 'trigger'::regtype AS returns_trigger,
               p.provolatile, p.proparallel, p.proisstrict, p.proleakproof,
               p.prokind, p.proretset, p.provariadic = 0 AS no_variadic
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        JOIN pg_language l ON l.oid = p.prolang
        WHERE n.nspname = current_schema() AND p.proname = 'order_demo_check_case_tenant'
        """
    )
    rows = cursor.fetchall()
    actual = [tuple(row.values()) if isinstance(row, dict) else tuple(row) for row in rows]
    body = (
        "BEGIN\n"
        "    PERFORM 1 FROM wf_cases WHERE id = NEW.case_id AND tenant_id = NEW.tenant_id;\n"
        "    IF NOT FOUND THEN\n"
        "        RAISE EXCEPTION 'Case and tenant do not match' USING ERRCODE = '23503';\n"
        "    END IF;\n"
        "    RETURN NEW;\n"
        "END;"
    )
    if len(actual) != 1 or (
        actual[0][0] != "plpgsql"
        or actual[0][1].strip() != body
        or actual[0][2:] != (False, None, 0, True, "v", "u", False, False, "f", False, True)
    ):
        raise OrderResolutionSchemaError("The demo data tenant trigger function has drifted.")


def _demo_data_present(connection) -> bool:
    present = [
        _scalar(
            connection.execute("SELECT to_regclass(%s) AS relation", (table,)).fetchone(),
            "relation",
        )
        is not None
        for table in DEMO_TABLES
    ]
    if any(present) and not all(present):
        raise OrderResolutionSchemaError("The demo data schema is incomplete.")
    return all(present)


def _hosted_tool_functions(connection) -> list:
    rows = connection.execute(
        """
        SELECT p.proname, l.lanname, p.prosrc, p.prosecdef, p.proconfig,
               p.pronargs, p.prorettype = 'trigger'::regtype AS returns_trigger, p.provolatile,
               p.proparallel, p.proisstrict, p.proleakproof, p.prokind,
               p.proretset, p.provariadic = 0 AS no_variadic
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        JOIN pg_language l ON l.oid = p.prolang
        WHERE n.nspname = current_schema() AND p.proname = ANY(%s)
        ORDER BY p.proname, p.oid
        """,
        (list(HOSTED_TOOLS_FUNCTIONS),),
    ).fetchall()
    result = [list(row.values()) if isinstance(row, dict) else list(row) for row in rows]
    for row in result:
        row[2] = row[2].strip()
    return result


def _hosted_tool_snapshot(connection) -> list:
    schema = _scalar(connection.execute("SELECT current_schema() AS schema").fetchone(), "schema")
    if not schema:
        raise OrderResolutionSchemaError("The database search path has no current schema.")
    snapshot = _snapshot(_SnapshotConnection(connection), schema, HOSTED_TOOLS_TABLES)
    quoted = _scalar(
        connection.execute("SELECT quote_ident(%s) AS name", (schema,)).fetchone(), "name"
    )
    for trigger in snapshot[4]:
        trigger[3] = trigger[3].replace(f" ON {quoted}.", " ON ")
    return snapshot


def _hosted_tools_present(connection) -> bool:
    present = [
        _scalar(
            connection.execute("SELECT to_regclass(%s) AS relation", (table,)).fetchone(),
            "relation",
        )
        is not None
        for table in HOSTED_TOOLS_TABLES
    ]
    if any(present) and not all(present):
        raise OrderResolutionSchemaError("The hosted tool authority schema is incomplete.")
    if not any(present) and _hosted_tool_functions(connection):
        raise OrderResolutionSchemaError("The hosted tool authority schema is incomplete.")
    return all(present)


def validate_hosted_tools_connection(connection, *, runtime_role: str | None = None) -> None:
    _hosted_tools_sql()
    text = HOSTED_TOOLS_MANIFEST.read_text(encoding="utf-8")
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != HOSTED_TOOLS_MANIFEST_SHA256:
        raise OrderResolutionSchemaError("The hosted tool authority manifest has changed.")
    manifest = json.loads(text)
    if (
        manifest.get("tables") != list(HOSTED_TOOLS_TABLES)
        or not _hosted_tools_present(connection)
        or _hosted_tool_snapshot(connection) != manifest.get("snapshot")
        or _hosted_tool_functions(connection) != manifest.get("functions")
    ):
        raise OrderResolutionSchemaError("The hosted tool authority schema has drifted.")
    if runtime_role is not None:
        _validate_runtime_access(connection, runtime_role)
        for table, privileges in (
            ("order_resolution_hosted_tool_runs", ("SELECT", "INSERT", "UPDATE")),
            ("order_resolution_tool_executions", ("SELECT", "INSERT")),
        ):
            for privilege in privileges:
                row = connection.execute(
                    "SELECT has_table_privilege(%s, to_regclass(%s), %s) AS permitted",
                    (runtime_role, table, privilege),
                ).fetchone()
                if not _scalar(row, "permitted"):
                    raise OrderResolutionSchemaError(
                        "The runtime database role lacks hosted tool authority privileges."
                    )


def _apply_hosted_tools(connection) -> bool:
    migration_sql = _hosted_tools_sql()
    present = _hosted_tools_present(connection)
    if not present:
        connection.execute(migration_sql)
    validate_hosted_tools_connection(connection)
    return not present


def validate_demo_connection(connection, *, runtime_role: str | None = None) -> None:
    """Validate the optional 0010 schema and, when supplied, runtime-role privileges."""
    _demo_data_sql()
    if not _demo_data_present(connection):
        raise OrderResolutionSchemaError("The demo data migration is required.")
    _validate_demo_shape(connection)
    if runtime_role is not None:
        _validate_demo_runtime_access(connection, runtime_role)


def _apply_demo_data(connection) -> bool:
    migration_sql = _demo_data_sql()
    if _demo_data_present(connection):
        validate_demo_connection(connection)
        return False
    connection.execute(migration_sql)
    validate_demo_connection(connection)
    return True


def _validate_prior_connection(connection) -> None:
    missing = []
    for table in TABLES[:-3]:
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


def validate_connection(connection) -> None:
    _validate_prior_connection(connection)
    missing = []
    for table in TABLES[-3:]:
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
    if not _approval_policy_state(connection):
        raise OrderResolutionSchemaError("The approval policy migration is required.")


def _scalar(row, key):
    return row[key] if isinstance(row, dict) else row[0]


def _named_row(cursor, row):
    if row is None or isinstance(row, dict):
        return row
    return dict(zip((column.name for column in cursor.description), row))


def _constraint(connection, table: str, name: str) -> str | None:
    row = connection.execute(
        """
        SELECT pg_get_constraintdef(oid) AS definition
        FROM pg_constraint
        WHERE conrelid = to_regclass(%s) AND conname = %s
            AND contype = 'c' AND convalidated
        """,
        (table, name),
    ).fetchone()
    return _scalar(row, "definition") if row else None


def _allowed_values(column: str, values: tuple[str, ...]) -> str:
    rendered = ", ".join(f"'{value}'::text" for value in values)
    return f"CHECK (({column} = ANY (ARRAY[{rendered}])))"


_EVENTS_V2 = (
    "case.created",
    "case.status",
    "decision.recorded",
    "effect.status",
    "step.observed",
    "executor.observed",
    "decision.denied",
)


def _tool_events_state(connection) -> bool:
    event_type = _constraint(
        connection, "order_resolution_events", "order_resolution_events_event_type_v2_check"
    )
    if event_type == _allowed_values("event_type", _EVENTS_V2):
        return False
    if event_type == _allowed_values("event_type", (*_EVENTS_V2, "tool.observed")):
        return True
    raise OrderResolutionSchemaError("The tool event constraint has drifted.")


def validate_tool_events_connection(connection) -> None:
    _tool_events_sql()
    if _existing_state(connection) != (True, True, True):
        raise OrderResolutionSchemaError("Earlier Order Resolution migrations are required.")
    if not _tool_events_state(connection):
        raise OrderResolutionSchemaError("The tool event migration is required.")


def _apply_tool_events(connection) -> bool:
    migration_sql = _tool_events_sql()
    if _tool_events_state(connection):
        return False
    connection.execute(migration_sql)
    validate_tool_events_connection(connection)
    return True


def _approval_policy_state(connection) -> bool:
    column_cursor = connection.execute(
        """
        SELECT attname, format_type(atttypid, atttypmod) AS type, attnotnull,
            pg_get_expr(d.adbin, d.adrelid) AS default_value
        FROM pg_attribute a
        LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
        WHERE attrelid = 'order_resolution_proposals'::regclass
            AND attname IN ('reviewer_id', 'approval_mode', 'approval_policy_version')
            AND attnum > 0 AND NOT attisdropped
        """
    )
    columns = [_named_row(column_cursor, row) for row in column_cursor.fetchall()]
    actual_columns = {
        row["attname"]: (row["type"], row["attnotnull"], row["default_value"]) for row in columns
    }
    constraint_cursor = connection.execute(
        """
        SELECT conname, convalidated, pg_get_constraintdef(oid) AS definition
        FROM pg_constraint
        WHERE conrelid = 'order_resolution_proposals'::regclass
            AND conname IN (
                'order_resolution_proposals_approval_mode_check',
                'order_resolution_proposals_approval_policy_version_check',
                'order_resolution_proposals_reviewer_policy_check'
            )
        """
    )
    constraints = [_named_row(constraint_cursor, row) for row in constraint_cursor.fetchall()]
    actual_constraints = {
        row["conname"]: row["definition"] for row in constraints if row["convalidated"]
    }
    principal_cursor = connection.execute(
        """
        SELECT convalidated, pg_get_constraintdef(oid) AS definition
        FROM pg_constraint
        WHERE conrelid = 'order_resolution_hosted_bindings'::regclass
            AND conname = 'order_resolution_hosted_bindings_principal_kind_check'
        """
    )
    principal_kind = _named_row(principal_cursor, principal_cursor.fetchone())
    policy_names = {
        "order_resolution_proposals_approval_mode_check",
        "order_resolution_proposals_approval_policy_version_check",
        "order_resolution_proposals_reviewer_policy_check",
    }
    if not any(name in actual_columns for name in ("approval_mode", "approval_policy_version")):
        if (
            set(actual_columns) != {"reviewer_id"}
            or actual_columns["reviewer_id"] != ("text", True, None)
            or actual_constraints
            or principal_kind is None
            or not principal_kind["convalidated"]
            or principal_kind["definition"]
            != "CHECK ((principal_kind = ANY (ARRAY['owner'::text, 'reviewer'::text])))"
        ):
            raise OrderResolutionSchemaError("The prior approval policy schema has drifted.")
        return False
    expected_columns = {
        "reviewer_id": ("text", False, None),
        "approval_mode": ("text", True, "'assigned_reviewer'::text"),
        "approval_policy_version": ("integer", True, "1"),
    }
    expected_constraints = {
        "order_resolution_proposals_approval_mode_check": "CHECK ((approval_mode = ANY (ARRAY['assigned_reviewer'::text, 'app_users'::text])))",
        "order_resolution_proposals_approval_policy_version_check": "CHECK ((approval_policy_version = 1))",
        "order_resolution_proposals_reviewer_policy_check": "CHECK ((((approval_mode = 'assigned_reviewer'::text) AND (reviewer_id IS NOT NULL)) "
        "OR ((approval_mode = 'app_users'::text) AND (reviewer_id IS NULL))))",
    }
    if (
        actual_columns != expected_columns
        or set(actual_constraints) != policy_names
        or actual_constraints != expected_constraints
        or principal_kind is None
        or not principal_kind["convalidated"]
        or principal_kind["definition"]
        != "CHECK ((principal_kind = ANY (ARRAY['owner'::text, 'reviewer'::text, 'approver'::text])))"
    ):
        raise OrderResolutionSchemaError("The approval policy schema has drifted.")
    return True


def _validate_event_shape(connection) -> None:
    columns = {
        "order_resolution_event_schema": [
            ("version", "integer", True, None),
            ("enabled_at", "timestamp with time zone", True, "clock_timestamp()"),
        ],
        "order_resolution_event_heads": [
            ("case_id", "uuid", True, None),
            ("last_position", "bigint", True, "0"),
        ],
        "order_resolution_events": [
            ("case_id", "uuid", True, None),
            ("position", "bigint", True, None),
            ("event_id", "uuid", True, None),
            ("source_key", "text", True, None),
            ("event_type", "text", True, None),
            ("body", "jsonb", True, None),
            ("recorded_at", "timestamp with time zone", True, "clock_timestamp()"),
        ],
    }
    for table, expected in columns.items():
        relation = connection.execute(
            """
            SELECT relkind, relpersistence, relrowsecurity, relforcerowsecurity, relispartition
            FROM pg_class WHERE oid = to_regclass(%s)
            """,
            (table,),
        ).fetchone()
        if isinstance(relation, dict):
            relation = tuple(
                relation[key]
                for key in (
                    "relkind",
                    "relpersistence",
                    "relrowsecurity",
                    "relforcerowsecurity",
                    "relispartition",
                )
            )
        if relation != ("r", "p", False, False, False):
            raise OrderResolutionSchemaError("The existing event schema relation has drifted.")
        rows = connection.execute(
            """
            SELECT a.attname AS name, format_type(a.atttypid, a.atttypmod) AS type,
                a.attnotnull AS required, pg_get_expr(d.adbin, d.adrelid) AS default_value,
                a.attidentity AS identity, a.attgenerated AS generated
            FROM pg_attribute a
            LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
            WHERE a.attrelid = to_regclass(%s) AND a.attnum > 0 AND NOT a.attisdropped
            ORDER BY a.attnum
            """,
            (table,),
        ).fetchall()
        actual = [
            tuple(
                row[key]
                for key in (
                    "name",
                    "type",
                    "required",
                    "default_value",
                    "identity",
                    "generated",
                )
            )
            if isinstance(row, dict)
            else tuple(row)
            for row in rows
        ]
        if actual != [(*column, "", "") for column in expected]:
            raise OrderResolutionSchemaError("The existing event schema columns have drifted.")

    trigger = connection.execute(
        """
        SELECT t.tgtype, t.tgenabled, t.tgisinternal, p.proname, l.lanname, p.prosrc,
            p.prosecdef, p.proconfig
        FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid
        JOIN pg_language l ON l.oid = p.prolang
        WHERE t.tgrelid = 'order_resolution_events'::regclass
            AND t.tgname = 'order_resolution_events_immutable'
        """
    ).fetchone()
    if isinstance(trigger, dict):
        trigger = tuple(
            trigger[key]
            for key in (
                "tgtype",
                "tgenabled",
                "tgisinternal",
                "proname",
                "lanname",
                "prosrc",
                "prosecdef",
                "proconfig",
            )
        )
    expected_body = "BEGIN\n    RAISE EXCEPTION 'Workflow events are append-only';\nEND;"
    if (
        trigger is None
        or trigger[:5] != (27, "O", False, "order_resolution_event_immutable", "plpgsql")
        or not isinstance(trigger[5], str)
        or trigger[5].strip() != expected_body
        or trigger[6:] != (False, None)
    ):
        raise OrderResolutionSchemaError("The existing event schema trigger has drifted.")
    triggers = connection.execute(
        """
        SELECT count(*) AS total FROM pg_trigger
        WHERE tgrelid = 'order_resolution_events'::regclass AND NOT tgisinternal
        """
    ).fetchone()
    if _scalar(triggers, "total") != 1:
        raise OrderResolutionSchemaError("The existing event schema has unexpected triggers.")

    constraints = {
        "order_resolution_event_schema": {
            "order_resolution_event_schema_pkey": "PRIMARY KEY (version)",
            "order_resolution_event_schema_version_check": "CHECK ((version = 1))",
        },
        "order_resolution_event_heads": {
            "order_resolution_event_heads_last_position_check": "CHECK ((last_position >= 0))",
            "order_resolution_event_heads_pkey": "PRIMARY KEY (case_id)",
        },
        "order_resolution_events": {
            "order_resolution_events_body_check": (
                "CHECK (((jsonb_typeof(body) = 'object'::text) "
                "AND (octet_length((body)::text) <= 2048)))"
            ),
            "order_resolution_events_case_id_fkey": (
                "FOREIGN KEY (case_id) REFERENCES order_resolution_event_heads(case_id)"
            ),
            "order_resolution_events_case_id_source_key_key": "UNIQUE (case_id, source_key)",
            "order_resolution_events_event_id_key": "UNIQUE (event_id)",
            "order_resolution_events_pkey": 'PRIMARY KEY (case_id, "position")',
            "order_resolution_events_position_check": 'CHECK (("position" > 0))',
            "order_resolution_events_source_key_check": (
                "CHECK (((length(source_key) >= 1) AND (length(source_key) <= 256)))"
            ),
        },
    }
    for table, expected in constraints.items():
        rows = connection.execute(
            """
            SELECT conname, convalidated, pg_get_constraintdef(oid) AS definition
            FROM pg_constraint WHERE conrelid = to_regclass(%s)
            """,
            (table,),
        ).fetchall()
        actual = {}
        for row in rows:
            name, valid, definition = (
                (row["conname"], row["convalidated"], row["definition"])
                if isinstance(row, dict)
                else row
            )
            if not valid:
                raise OrderResolutionSchemaError(
                    "The existing event schema has an unvalidated constraint."
                )
            if table == "order_resolution_events" and name in {
                "order_resolution_events_event_type_check",
                "order_resolution_events_event_type_v2_check",
            }:
                continue
            actual[name] = definition
        if actual != expected:
            raise OrderResolutionSchemaError("The existing event schema constraints have drifted.")

    unique_indexes = {
        "order_resolution_event_schema": {"order_resolution_event_schema_pkey"},
        "order_resolution_event_heads": {"order_resolution_event_heads_pkey"},
        "order_resolution_events": {
            "order_resolution_events_pkey",
            "order_resolution_events_event_id_key",
            "order_resolution_events_case_id_source_key_key",
        },
    }
    for table, expected in unique_indexes.items():
        rows = connection.execute(
            """
            SELECT i.relname AS name, x.indisvalid, x.indisready
            FROM pg_index x JOIN pg_class i ON i.oid = x.indexrelid
            WHERE x.indrelid = to_regclass(%s) AND x.indisunique
            """,
            (table,),
        ).fetchall()
        found = set()
        for row in rows:
            name, valid, ready = (
                (row["name"], row["indisvalid"], row["indisready"])
                if isinstance(row, dict)
                else row
            )
            if not valid or not ready:
                raise OrderResolutionSchemaError("The existing event schema index is invalid.")
            found.add(name)
        if found != expected:
            raise OrderResolutionSchemaError("The existing event schema indexes have drifted.")


def _existing_state(connection) -> tuple[bool, bool, bool]:
    _validate_prior_connection(connection)
    observation = connection.execute(
        """
        SELECT 1 FROM order_resolution_observation_schema s
        JOIN pg_trigger t ON t.tgrelid = 'order_resolution_observations'::regclass
        WHERE s.version = 1 AND t.tgname = 'order_resolution_observations_immutable'
            AND t.tgenabled IN ('O', 'A') AND NOT t.tgisinternal
        """
    ).fetchone()
    if observation is None:
        raise OrderResolutionSchemaError("The prior observation schema is incomplete.")

    existing = [
        _scalar(
            connection.execute("SELECT to_regclass(%s) AS relation", (table,)).fetchone(),
            "relation",
        )
        is not None
        for table in TABLES[-3:]
    ]
    if any(existing) and not all(existing):
        raise OrderResolutionSchemaError("The existing event schema is incomplete.")
    event_present = all(existing)
    if event_present:
        event = connection.execute(
            """
            SELECT 1 FROM order_resolution_event_schema s
            JOIN pg_trigger t ON t.tgrelid = 'order_resolution_events'::regclass
            WHERE s.version = 1 AND t.tgname = 'order_resolution_events_immutable'
                AND t.tgenabled IN ('O', 'A') AND NOT t.tgisinternal
            """
        ).fetchone()
        if event is None:
            raise OrderResolutionSchemaError("The existing event schema is incomplete.")
        _validate_event_shape(connection)

    stages_v1 = (
        "authorization",
        "policy",
        "proposal",
        "approval",
        "effect",
        "persistence",
    )
    events_v1 = (
        "case.created",
        "case.status",
        "decision.recorded",
        "effect.status",
        "step.observed",
    )
    stage_old = _constraint(
        connection,
        "order_resolution_observations",
        "order_resolution_observations_stage_check",
    )
    stage_new = _constraint(
        connection,
        "order_resolution_observations",
        "order_resolution_observations_stage_v2_check",
    )
    event_old = _constraint(
        connection,
        "order_resolution_events",
        "order_resolution_events_event_type_check",
    )
    event_new = _constraint(
        connection,
        "order_resolution_events",
        "order_resolution_events_event_type_v2_check",
    )
    if stage_new is None and event_new is None:
        if stage_old != _allowed_values("stage", stages_v1) or (
            event_present and event_old != _allowed_values("event_type", events_v1)
        ):
            raise OrderResolutionSchemaError("The prior stage or event constraint has drifted.")
        return event_present, False, _approval_policy_state(connection)
    if (
        not event_present
        or stage_old is not None
        or event_old is not None
        or stage_new != _allowed_values("stage", (*stages_v1, "triage", "resolution", "hitl"))
        or event_new
        not in (
            _allowed_values("event_type", _EVENTS_V2),
            _allowed_values("event_type", (*_EVENTS_V2, "tool.observed")),
        )
    ):
        raise OrderResolutionSchemaError("The native stage or event constraint has drifted.")
    return True, True, _approval_policy_state(connection)


def _lock_existing(connection, *, read_only: bool) -> str:
    if read_only:
        connection.execute("SET TRANSACTION READ ONLY")
    connection.execute("SET LOCAL lock_timeout = '10s'")
    connection.execute("SET LOCAL statement_timeout = '60s'")
    row = connection.execute("SELECT current_schema() AS schema").fetchone()
    schema = _scalar(row, "schema")
    if not schema:
        raise OrderResolutionSchemaError("The database search path has no current schema.")
    connection.execute("SELECT set_config('search_path', quote_ident(%s), true)", (schema,))
    lock = "pg_advisory_xact_lock_shared" if read_only else "pg_advisory_xact_lock"
    connection.execute(
        f"SELECT {lock}(hashtextextended(current_database() || ':' || %s, 1))",
        (schema,),
    )
    return schema


def _bounded_factory(dsn: str, connect):
    def open_connection():
        connection = (connect or (lambda: psycopg.connect(dsn)))()
        try:
            connection.autocommit = True
            connection.execute("SET lock_timeout = '10s'")
            connection.execute("SET statement_timeout = '60s'")
            connection.autocommit = False
        except (psycopg.Error, ValueError, TypeError):
            connection.close()
            raise
        return connection

    return open_connection


def _lock_base_guard(connection) -> str:
    connection.execute("SET TRANSACTION READ ONLY")
    row = connection.execute("SELECT current_schema() AS schema").fetchone()
    schema = _scalar(row, "schema")
    if not schema:
        raise OrderResolutionSchemaError("The database search path has no current schema.")
    connection.execute(
        "SELECT pg_advisory_xact_lock_shared(hashtextextended(current_database() || ':' || %s, 0))",
        (schema,),
    )
    return schema


def inspect_existing(dsn: str, *, connect=None) -> dict[str, str]:
    bounded_connect = _bounded_factory(dsn, connect)
    _event_sql()
    _native_stages_sql()
    _approval_policy_sql()
    with bounded_connect() as guard:
        schema = _lock_base_guard(guard)
        validate_base(dsn, connect=bounded_connect)
        with bounded_connect() as connection:
            if _lock_existing(connection, read_only=True) != schema:
                raise OrderResolutionSchemaError("The database schema changed during inspection.")
            events, native, approval_policy = _existing_state(connection)
    return {
        "0007": "already_present" if events else "needed",
        "0008": "already_present" if native else "needed",
        "0009": "already_present" if approval_policy else "needed",
    }


def inspect_tooling(dsn: str, *, connect=None) -> dict[str, str]:
    """Inspect the separately authorized synthetic-tool migrations without writes."""
    bounded_connect = _bounded_factory(dsn, connect)
    _demo_data_sql()
    _tool_events_sql()
    with bounded_connect() as guard:
        schema = _lock_base_guard(guard)
        validate_base(dsn, connect=bounded_connect)
        with bounded_connect() as connection:
            if _lock_existing(connection, read_only=True) != schema:
                raise OrderResolutionSchemaError("The database schema changed during inspection.")
            if _existing_state(connection) != (True, True, True):
                raise OrderResolutionSchemaError(
                    "Earlier Order Resolution migrations are required."
                )
            validate_connection(connection)
            demo_present = _demo_data_present(connection)
            if demo_present:
                validate_demo_connection(connection)
            elif _scalar(
                connection.execute(
                    "SELECT to_regprocedure('order_demo_check_case_tenant()') AS routine"
                ).fetchone(),
                "routine",
            ):
                raise OrderResolutionSchemaError("The demo data schema is incomplete.")
            events_present = _tool_events_state(connection)
            if events_present and not demo_present:
                raise OrderResolutionSchemaError(
                    "The tool event migration requires the demo data migration."
                )
    return {
        "0010": "already_present" if demo_present else "needed",
        "0011": "already_present" if events_present else "needed",
    }


def _validate_runtime_access(connection, runtime_role: str) -> None:
    if not isinstance(runtime_role, str) or not runtime_role.strip():
        raise OrderResolutionSchemaError("The existing runtime database role is required.")
    exists = connection.execute(
        "SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname = %s) AS present",
        (runtime_role,),
    ).fetchone()
    if not _scalar(exists, "present"):
        raise OrderResolutionSchemaError("The existing runtime database role was not found.")
    grants = {
        "order_resolution_event_schema": ("SELECT",),
        "order_resolution_event_heads": ("SELECT", "INSERT", "UPDATE"),
        "order_resolution_events": ("SELECT", "INSERT"),
    }
    for table, privileges in grants.items():
        for privilege in privileges:
            row = connection.execute(
                "SELECT has_table_privilege(%s, to_regclass(%s), %s) AS permitted",
                (runtime_role, table, privilege),
            ).fetchone()
            if not _scalar(row, "permitted"):
                raise OrderResolutionSchemaError(
                    "The existing runtime database role lacks event-table privileges."
                )
    row = connection.execute(
        "SELECT has_schema_privilege(%s, current_schema(), 'USAGE') AS permitted",
        (runtime_role,),
    ).fetchone()
    if not _scalar(row, "permitted"):
        raise OrderResolutionSchemaError("The existing runtime database role lacks schema usage.")


def _validate_demo_runtime_access(connection, runtime_role: str) -> None:
    if not isinstance(runtime_role, str) or not runtime_role.strip():
        raise OrderResolutionSchemaError("The existing runtime database role is required.")
    row = connection.execute(
        "SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname = %s) AS present",
        (runtime_role,),
    ).fetchone()
    if not _scalar(row, "present"):
        raise OrderResolutionSchemaError("The existing runtime database role was not found.")
    row = connection.execute(
        "SELECT has_schema_privilege(%s, current_schema(), 'USAGE') AS permitted",
        (runtime_role,),
    ).fetchone()
    if not _scalar(row, "permitted"):
        raise OrderResolutionSchemaError("The runtime database role lacks demo schema usage.")
    for table in (*DEMO_TABLES, "wf_cases"):
        privileges = ("SELECT", "INSERT") if table == "order_demo_case_orders" else ("SELECT",)
        for privilege in privileges:
            row = connection.execute(
                "SELECT has_table_privilege(%s, to_regclass(%s), %s) AS permitted",
                (runtime_role, table, privilege),
            ).fetchone()
            if not _scalar(row, "permitted"):
                raise OrderResolutionSchemaError(
                    "The runtime database role lacks demo data privileges."
                )


def upgrade_existing(dsn: str, *, runtime_role: str, connect=None) -> dict[str, str]:
    bounded_connect = _bounded_factory(dsn, connect)
    event_sql = _event_sql()
    native_sql = _native_stages_sql()
    approval_policy_sql = _approval_policy_sql()
    with bounded_connect() as guard:
        schema = _lock_base_guard(guard)
        validate_base(dsn, connect=bounded_connect)
        with bounded_connect() as connection:
            if _lock_existing(connection, read_only=False) != schema:
                raise OrderResolutionSchemaError("The database schema changed during migration.")
            events, native, approval_policy = _existing_state(connection)
            if not events:
                connection.execute(event_sql)
            if not native:
                connection.execute(native_sql)
            if not approval_policy:
                connection.execute(approval_policy_sql)
            validate_connection(connection)
            _existing_state(connection)
            _validate_runtime_access(connection, runtime_role)
    return {
        "0007": "already_present" if events else "applied",
        "0008": "already_present" if native else "applied",
        "0009": "already_present" if approval_policy else "applied",
    }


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
        connection.execute(_approval_policy_sql())
        validate_connection(connection)
        _apply_demo_data(connection)
        _apply_tool_events(connection)
        _apply_hosted_tools(connection)


def upgrade_demo(dsn: str, *, connect=None) -> bool:
    """Apply 0010 only after the existing profile schema has been validated."""
    bounded_connect = _bounded_factory(dsn, connect)
    with bounded_connect() as guard:
        schema = _lock_base_guard(guard)
        validate_base(dsn, connect=bounded_connect)
        with bounded_connect() as connection:
            if _lock_existing(connection, read_only=False) != schema:
                raise OrderResolutionSchemaError("The database schema changed during migration.")
            validate_connection(connection)
            return _apply_demo_data(connection)


def validate_demo(dsn: str, *, runtime_role: str, connect=None) -> None:
    """Read-only 0010 and runtime privilege check, separate from migration."""
    bounded_connect = _bounded_factory(dsn, connect)
    with bounded_connect() as guard:
        schema = _lock_base_guard(guard)
        validate_base(dsn, connect=bounded_connect)
        with bounded_connect() as connection:
            if _lock_existing(connection, read_only=True) != schema:
                raise OrderResolutionSchemaError("The database schema changed during validation.")
            validate_connection(connection)
            validate_demo_connection(connection, runtime_role=runtime_role)


def upgrade_tool_events(dsn: str, *, runtime_role: str, connect=None) -> bool:
    """Apply 0011 after validating all earlier profile migrations."""
    bounded_connect = _bounded_factory(dsn, connect)
    with bounded_connect() as guard:
        schema = _lock_base_guard(guard)
        validate_base(dsn, connect=bounded_connect)
        with bounded_connect() as connection:
            if _lock_existing(connection, read_only=False) != schema:
                raise OrderResolutionSchemaError("The database schema changed during migration.")
            if _existing_state(connection) != (True, True, True):
                raise OrderResolutionSchemaError(
                    "Earlier Order Resolution migrations are required."
                )
            validate_connection(connection)
            validate_demo_connection(connection)
            applied = _apply_tool_events(connection)
            _validate_runtime_access(connection, runtime_role)
            return applied


def _hosted_tools_operation(dsn: str, *, runtime_role: str | None, apply: bool, connect):
    bounded_connect = _bounded_factory(dsn, connect)
    _hosted_tools_sql()
    with bounded_connect() as guard:
        schema = _lock_base_guard(guard)
        validate_base(dsn, connect=bounded_connect)
        with bounded_connect() as connection:
            if _lock_existing(connection, read_only=not apply) != schema:
                raise OrderResolutionSchemaError("The database schema changed during validation.")
            validate_connection(connection)
            validate_demo_connection(connection)
            validate_tool_events_connection(connection)
            present = _hosted_tools_present(connection)
            if apply:
                _apply_hosted_tools(connection)
                validate_hosted_tools_connection(connection, runtime_role=runtime_role)
            elif present:
                validate_hosted_tools_connection(connection)
    return present


def inspect_hosted_tools(dsn: str, *, connect=None) -> dict[str, str]:
    present = _hosted_tools_operation(dsn, runtime_role=None, apply=False, connect=connect)
    return {"0012": "already_present" if present else "needed"}


def upgrade_hosted_tools(dsn: str, *, runtime_role: str, connect=None) -> bool:
    if not isinstance(runtime_role, str) or not runtime_role.strip():
        raise OrderResolutionSchemaError("The existing runtime database role is required.")
    present = _hosted_tools_operation(dsn, runtime_role=runtime_role, apply=True, connect=connect)
    return not present


def _checkpoint_operation(dsn: str, *, runtime_role: str | None, connect) -> bool:
    migration = _checkpoint_sql()
    bounded_connect = _bounded_factory(dsn, connect)
    with bounded_connect() as guard:
        schema = _lock_base_guard(guard)
        validate_base(dsn, connect=bounded_connect)
        with bounded_connect() as connection:
            if _lock_existing(connection, read_only=runtime_role is None) != schema:
                raise OrderResolutionSchemaError("The database schema changed during validation.")
            validate_connection(connection)
            table = "order_resolution_checkpoints"
            snapshot = _snapshot(_SnapshotConnection(connection), schema, (table,))
            present = bool(snapshot[0])
            if not present and runtime_role is not None:
                connection.execute(migration)
                snapshot = _snapshot(_SnapshotConnection(connection), schema, (table,))
            if present or runtime_role is not None:
                expected = [
                    [[table, "r", "p", False, False, False, "d", None]],
                    [
                        [table, 1, "case_id", "uuid", True, "", "", None, "-"],
                        [table, 2, "checkpoint_id", "text", True, "", "", None, '"default"'],
                        [table, 3, "workflow_name", "text", True, "", "", None, '"default"'],
                        [table, 4, "payload", "text", True, "", "", None, '"default"'],
                        [table, 5, "hosted_request_id", "text", False, "", "", None, '"default"'],
                        [
                            table,
                            6,
                            "review_invocation_digest",
                            "text",
                            False,
                            "",
                            "",
                            None,
                            '"default"',
                        ],
                    ],
                    [
                        [
                            table,
                            f"{table}_case_id_fkey",
                            "f",
                            True,
                            "FOREIGN KEY (case_id) REFERENCES wf_cases(id)",
                        ],
                        [
                            table,
                            f"{table}_case_id_hosted_request_id_key",
                            "u",
                            True,
                            "UNIQUE (case_id, hosted_request_id)",
                        ],
                        [table, f"{table}_pkey", "p", True, "PRIMARY KEY (case_id, checkpoint_id)"],
                    ],
                    [
                        [
                            table,
                            f"{table}_case_id_hosted_request_id_key",
                            True,
                            True,
                            f"CREATE UNIQUE INDEX {table}_case_id_hosted_request_id_key "
                            f"ON {table} USING btree (case_id, hosted_request_id)",
                        ],
                        [
                            table,
                            f"{table}_pkey",
                            True,
                            True,
                            f"CREATE UNIQUE INDEX {table}_pkey ON {table} USING btree (case_id, checkpoint_id)",
                        ],
                        [
                            table,
                            f"{table}_workflow",
                            True,
                            True,
                            f"CREATE INDEX {table}_workflow ON {table} USING btree (case_id, workflow_name, checkpoint_id)",
                        ],
                    ],
                    [],
                    [],
                    [],
                    [],
                    [],
                    [],
                ]
                if snapshot != expected:
                    raise OrderResolutionSchemaError(
                        "The Order Resolution checkpoint schema has drifted."
                    )
            if runtime_role is not None:
                for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                    row = connection.execute(
                        "SELECT has_table_privilege(%s, to_regclass(%s), %s) AS permitted",
                        (runtime_role, table, privilege),
                    ).fetchone()
                    if not _scalar(row, "permitted"):
                        raise OrderResolutionSchemaError(
                            "The runtime database role lacks checkpoint privileges."
                        )
            return present


def inspect_checkpoints(dsn: str, *, connect=None) -> dict[str, str]:
    present = _checkpoint_operation(dsn, runtime_role=None, connect=connect)
    return {"0013": "already_present" if present else "needed"}


def upgrade_checkpoints(dsn: str, *, runtime_role: str, connect=None) -> bool:
    if not isinstance(runtime_role, str) or not runtime_role.strip():
        raise OrderResolutionSchemaError("The existing runtime database role is required.")
    return not _checkpoint_operation(dsn, runtime_role=runtime_role, connect=connect)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=(
            "upgrade",
            "inspect-existing",
            "inspect-tooling",
            "upgrade-existing",
            "upgrade-demo",
            "validate-demo",
            "upgrade-tool-events",
            "inspect-hosted-tools",
            "upgrade-hosted-tools",
            "inspect-checkpoints",
            "upgrade-checkpoints",
        ),
    )
    parser.add_argument("--confirm-authorized", action="store_true")
    args = parser.parse_args()
    dsn = os.environ.get("MIGRATION_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not dsn:
        parser.error("MIGRATION_DATABASE_URL or DATABASE_URL is required.")
    from app.infrastructure.database import connector_from_environment

    connector = connector_from_environment(dsn)

    def connect():
        return connector.connect(dict_rows=False)

    if args.action == "upgrade":
        upgrade(dsn, connect=connect)
    elif args.action == "inspect-existing":
        print(json.dumps(inspect_existing(dsn, connect=connect)))
    elif args.action == "inspect-tooling":
        print(json.dumps(inspect_tooling(dsn, connect=connect)))
    elif args.action == "inspect-hosted-tools":
        print(json.dumps(inspect_hosted_tools(dsn, connect=connect)))
    elif args.action == "inspect-checkpoints":
        print(json.dumps(inspect_checkpoints(dsn, connect=connect)))
    elif args.action == "upgrade-checkpoints":
        if not args.confirm_authorized:
            parser.error("upgrade-checkpoints requires --confirm-authorized.")
        role = os.environ.get("ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE")
        if not role or not role.strip():
            parser.error("ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE is required.")
        applied = upgrade_checkpoints(dsn, runtime_role=role, connect=connect)
        print(json.dumps({"0013": "applied" if applied else "already_present"}))
    elif args.action == "upgrade-demo":
        if not args.confirm_authorized:
            parser.error("upgrade-demo requires --confirm-authorized.")
        print(
            json.dumps(
                {"0010": "applied" if upgrade_demo(dsn, connect=connect) else "already_present"}
            )
        )
    elif args.action == "validate-demo":
        role = os.environ.get("ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE")
        if not role:
            parser.error("ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE is required.")
        validate_demo(dsn, runtime_role=role, connect=connect)
        print(json.dumps({"0010": "validated"}))
    elif args.action == "upgrade-tool-events":
        if not args.confirm_authorized:
            parser.error("upgrade-tool-events requires --confirm-authorized.")
        role = os.environ.get("ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE")
        if not role:
            parser.error("ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE is required.")
        applied = upgrade_tool_events(dsn, runtime_role=role, connect=connect)
        print(json.dumps({"0011": "applied" if applied else "already_present"}))
    elif args.action == "upgrade-hosted-tools":
        if not args.confirm_authorized:
            parser.error("upgrade-hosted-tools requires --confirm-authorized.")
        role = os.environ.get("ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE")
        if not role:
            parser.error("ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE is required.")
        applied = upgrade_hosted_tools(dsn, runtime_role=role, connect=connect)
        print(json.dumps({"0012": "applied" if applied else "already_present"}))
    else:
        if not args.confirm_authorized:
            parser.error("upgrade-existing requires --confirm-authorized.")
        role = os.environ.get("ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE")
        if not role:
            parser.error("ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE is required.")
        print(json.dumps(upgrade_existing(dsn, runtime_role=role, connect=connect)))


if __name__ == "__main__":
    main()
