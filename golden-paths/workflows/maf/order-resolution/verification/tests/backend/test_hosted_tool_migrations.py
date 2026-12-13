import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.order_resolution import migrations, seed_demo_data
from tests.backend.test_security import scoped_url


@unittest.skipUnless(os.environ.get("MAF_TEST_DATABASE_URL"), "isolated PostgreSQL required")
class HostedToolMigrationTests(unittest.TestCase):
    def setUp(self):
        self.base_dsn = os.environ["MAF_TEST_DATABASE_URL"]
        self.schema = f"hosted_tools_{uuid4().hex}"
        with psycopg.connect(self.base_dsn, autocommit=True) as connection:
            connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(self.schema)))
        self.roles = []
        self.addCleanup(self.drop_schema)
        self.dsn = scoped_url(self.base_dsn, self.schema)
        with patch.object(migrations, "_apply_hosted_tools", return_value=False):
            migrations.upgrade(self.dsn)

    def drop_schema(self):
        with psycopg.connect(self.base_dsn, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(self.schema))
            )
            for role in self.roles:
                connection.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))

    def migrate(self):
        with psycopg.connect(self.dsn) as connection:
            role = connection.execute("SELECT current_user").fetchone()[0]
        self.assertTrue(migrations.upgrade_hosted_tools(self.dsn, runtime_role=role))
        return role

    def create_grant(self, connection):
        tenant = f"synthetic-{uuid4()}"
        case, binding, run = uuid4(), uuid4(), uuid4()
        issued = datetime.now(timezone.utc)
        connection.execute(
            """
            INSERT INTO wf_cases
                (id, tenant_id, owner_id, reviewer_id, idempotency_key,
                 input_digest, payload, status)
            VALUES (%s, %s, 'synthetic-owner', 'synthetic-reviewer',
                    %s, 'synthetic-digest', '{}', 'created')
            """,
            (case, tenant, str(case)),
        )
        seed_demo_data.seed(connection, tenant_id=tenant)
        connection.execute(
            "INSERT INTO order_demo_case_orders (tenant_id,case_id,order_id) VALUES (%s,%s,%s)",
            (tenant, case, seed_demo_data.ORDER_ID),
        )
        connection.execute(
            """
            INSERT INTO order_resolution_hosted_tool_runs
                (binding_id,run_id,case_id,tenant_id,subject_id,conversation_id,
                 channel,purpose,scopes,roles,issued_at,expires_at)
            VALUES (%s,%s,%s,%s,'synthetic-owner','synthetic-conversation',
                    'foundry-responses','order-tool-read',%s,%s,%s,%s)
            """,
            (
                binding,
                run,
                case,
                tenant,
                Jsonb(["workflow.read"]),
                Jsonb(["Workflow.User", "Order.Support"]),
                issued,
                issued + timedelta(minutes=5),
            ),
        )
        return binding, run, case, issued

    def test_existing_upgrade_rolls_back_missing_privileges_and_rejects_drift(self):
        self.assertEqual(migrations.inspect_hosted_tools(self.dsn), {"0012": "needed"})
        with self.assertRaisesRegex(migrations.OrderResolutionSchemaError, "role was not found"):
            migrations.upgrade_hosted_tools(self.dsn, runtime_role="nonexistent_synthetic_runtime")
        self.assertEqual(migrations.inspect_hosted_tools(self.dsn), {"0012": "needed"})
        role = self.migrate()
        self.assertEqual(migrations.inspect_hosted_tools(self.dsn), {"0012": "already_present"})
        self.assertFalse(migrations.upgrade_hosted_tools(self.dsn, runtime_role=role))
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            migrations.validate_hosted_tools_connection(connection, runtime_role=role)
            try:
                connection.execute(
                    """
                    CREATE OR REPLACE FUNCTION order_resolution_guard_tool_execution()
                    RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RETURN NEW; END; $$
                    """
                )
                with self.assertRaisesRegex(migrations.OrderResolutionSchemaError, "drifted"):
                    migrations.validate_hosted_tools_connection(connection)
            finally:
                connection.rollback()
        with psycopg.connect(self.dsn) as connection:
            connection.execute(
                "DROP TRIGGER order_resolution_tool_run_guard ON order_resolution_hosted_tool_runs"
            )
        with self.assertRaisesRegex(migrations.OrderResolutionSchemaError, "drifted"):
            migrations.inspect_hosted_tools(self.dsn)

    def test_checkpoint_upgrade_is_opt_in_and_rejects_privilege_and_schema_drift(self):
        role = f"synthetic_checkpoint_role_{uuid4().hex}"
        with psycopg.connect(self.dsn) as connection:
            connection.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(role)))
            self.roles.append(role)
            owner = connection.execute("SELECT current_user").fetchone()[0]
        self.assertEqual(migrations.inspect_checkpoints(self.dsn), {"0013": "needed"})
        with self.assertRaisesRegex(migrations.OrderResolutionSchemaError, "checkpoint privileges"):
            migrations.upgrade_checkpoints(self.dsn, runtime_role=role)
        self.assertEqual(migrations.inspect_checkpoints(self.dsn), {"0013": "needed"})
        self.assertTrue(migrations.upgrade_checkpoints(self.dsn, runtime_role=owner))
        self.assertFalse(migrations.upgrade_checkpoints(self.dsn, runtime_role=owner))
        self.assertEqual(migrations.inspect_checkpoints(self.dsn), {"0013": "already_present"})
        with psycopg.connect(self.dsn) as connection:
            connection.execute("ALTER TABLE order_resolution_checkpoints ADD COLUMN drift TEXT")
        with self.assertRaisesRegex(migrations.OrderResolutionSchemaError, "drifted"):
            migrations.inspect_checkpoints(self.dsn)

    def test_existing_role_without_new_table_privileges_rolls_back_without_granting(self):
        role = f"synthetic_tool_role_{uuid4().hex}"
        with psycopg.connect(self.dsn) as connection:
            connection.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(role)))
            self.roles.append(role)
            connection.execute(
                sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
                    sql.Identifier(self.schema), sql.Identifier(role)
                )
            )
            for table, privileges in (
                ("order_resolution_event_schema", "SELECT"),
                ("order_resolution_event_heads", "SELECT, INSERT, UPDATE"),
                ("order_resolution_events", "SELECT, INSERT"),
            ):
                connection.execute(
                    sql.SQL("GRANT {} ON {} TO {}").format(
                        sql.SQL(privileges), sql.Identifier(table), sql.Identifier(role)
                    )
                )
        with self.assertRaisesRegex(migrations.OrderResolutionSchemaError, "authority privileges"):
            migrations.upgrade_hosted_tools(self.dsn, runtime_role=role)
        self.assertEqual(migrations.inspect_hosted_tools(self.dsn), {"0012": "needed"})

    def test_grant_owner_expiry_claim_and_revocation_are_fenced(self):
        self.migrate()
        with psycopg.connect(self.dsn) as connection:
            binding, run, case, issued = self.create_grant(connection)
            invalid_updates = (
                ("subject_id", "synthetic-other-owner"),
                ("expires_at", issued + timedelta(minutes=6)),
                ("run_id", uuid4()),
                ("roles", Jsonb(["Order.Finance"])),
            )
            for column, value in invalid_updates:
                with self.subTest(column=column):
                    with self.assertRaises(psycopg.errors.CheckViolation):
                        with connection.transaction():
                            connection.execute(
                                sql.SQL(
                                    "UPDATE order_resolution_hosted_tool_runs SET {}=%s WHERE binding_id=%s"
                                ).format(sql.Identifier(column)),
                                (value, binding),
                            )
            connection.execute(
                """
                UPDATE order_resolution_hosted_tool_runs
                SET platform_user_id='synthetic-user',platform_session_id='synthetic-session',
                    platform_call_id='synthetic-call' WHERE binding_id=%s
                """,
                (binding,),
            )
            with self.assertRaises(psycopg.errors.CheckViolation):
                with connection.transaction():
                    connection.execute(
                        "UPDATE order_resolution_hosted_tool_runs SET platform_call_id='crossed-call' "
                        "WHERE binding_id=%s",
                        (binding,),
                    )
            connection.execute(
                "UPDATE order_resolution_hosted_tool_runs SET revoked_at=%s WHERE binding_id=%s",
                (issued + timedelta(seconds=1), binding),
            )
            with self.assertRaises(psycopg.errors.CheckViolation):
                with connection.transaction():
                    connection.execute(
                        "UPDATE order_resolution_hosted_tool_runs SET revoked_at=NULL WHERE binding_id=%s",
                        (binding,),
                    )
            with self.assertRaises(psycopg.errors.ForeignKeyViolation):
                with connection.transaction():
                    connection.execute(
                        """
                        INSERT INTO order_resolution_hosted_tool_runs
                            (binding_id,run_id,case_id,tenant_id,subject_id,conversation_id,
                             channel,purpose,scopes,roles,issued_at,expires_at)
                        SELECT %s,%s,%s,tenant_id,'crossed-owner',conversation_id,
                               channel,purpose,scopes,roles,issued_at,expires_at
                        FROM order_resolution_hosted_tool_runs WHERE binding_id=%s
                        """,
                        (uuid4(), uuid4(), case, binding),
                    )

    def test_successful_receipt_is_unique_and_append_only(self):
        self.migrate()
        with psycopg.connect(self.dsn) as connection:
            binding, run, case, issued = self.create_grant(connection)
            execution = uuid4()
            connection.execute(
                """
                INSERT INTO order_resolution_tool_executions
                    (execution_id,run_id,tool_name,payload,payload_digest,completed_at)
                VALUES (%s,%s,'get_order_summary','{}',%s,%s)
                """,
                (execution, run, "a" * 64, issued),
            )
            with self.assertRaises(psycopg.errors.UniqueViolation):
                with connection.transaction():
                    connection.execute(
                        """
                        INSERT INTO order_resolution_tool_executions
                            (execution_id,run_id,tool_name,payload,payload_digest,completed_at)
                        VALUES (%s,%s,'get_order_summary','{}',%s,%s)
                        """,
                        (uuid4(), run, "b" * 64, issued),
                    )
            for statement in (
                "UPDATE order_resolution_tool_executions SET payload='{\"changed\":true}' WHERE execution_id=%s",
                "DELETE FROM order_resolution_tool_executions WHERE execution_id=%s",
            ):
                with self.subTest(statement=statement.split()[0]):
                    with self.assertRaises(psycopg.errors.CheckViolation):
                        with connection.transaction():
                            connection.execute(statement, (execution,))
