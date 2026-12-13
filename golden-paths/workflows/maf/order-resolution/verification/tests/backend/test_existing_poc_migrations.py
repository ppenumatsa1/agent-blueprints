import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4

import psycopg
from psycopg import sql

from app.order_resolution import migrations
from tests.backend.test_security import scoped_url


class ExistingPocMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database_url = os.environ.get("MAF_TEST_DATABASE_URL")
        if not cls.database_url:
            raise RuntimeError("An isolated PostgreSQL test database is required.")

    def setUp(self):
        self.schema = "poc_migrations_" + uuid4().hex
        with psycopg.connect(self.database_url, autocommit=True) as connection:
            connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(self.schema)))
            self.role = connection.execute("SELECT current_user").fetchone()[0]
        self.addCleanup(self.drop_schema)
        self.dsn = scoped_url(self.database_url, self.schema)
        migrations.upgrade(self.dsn)

    def drop_schema(self):
        with psycopg.connect(self.database_url, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(self.schema))
            )

    def restore_v1(self, *, keep_events):
        with psycopg.connect(self.dsn) as connection:
            connection.execute(
                "ALTER TABLE order_resolution_observations "
                "DROP CONSTRAINT order_resolution_observations_stage_v2_check"
            )
            connection.execute(
                """
                ALTER TABLE order_resolution_observations
                ADD CONSTRAINT order_resolution_observations_stage_check
                CHECK (stage IN ('authorization', 'policy', 'proposal',
                                 'approval', 'effect', 'persistence'))
                """
            )
            connection.execute("DROP TABLE order_resolution_events")
            connection.execute("DROP TABLE order_resolution_event_heads")
            connection.execute("DROP TABLE order_resolution_event_schema")
            connection.execute("DROP FUNCTION order_resolution_event_immutable()")
            if keep_events:
                connection.execute(migrations._event_sql())

    def restore_approval_policy_v0(self):
        with psycopg.connect(self.dsn) as connection:
            for name in (
                "order_resolution_proposals_approval_mode_check",
                "order_resolution_proposals_approval_policy_version_check",
                "order_resolution_proposals_reviewer_policy_check",
            ):
                connection.execute(
                    sql.SQL("ALTER TABLE order_resolution_proposals DROP CONSTRAINT {}").format(
                        sql.Identifier(name)
                    )
                )
            connection.execute(
                """
                ALTER TABLE order_resolution_proposals
                    DROP COLUMN approval_mode,
                    DROP COLUMN approval_policy_version,
                    ALTER COLUMN reviewer_id SET NOT NULL
                """
            )
            connection.execute(
                """
                ALTER TABLE order_resolution_hosted_bindings
                    DROP CONSTRAINT order_resolution_hosted_bindings_principal_kind_check
                """
            )
            connection.execute(
                """
                ALTER TABLE order_resolution_hosted_bindings
                    ADD CONSTRAINT order_resolution_hosted_bindings_principal_kind_check
                    CHECK (principal_kind IN ('owner', 'reviewer'))
                """
            )

    def test_only_missing_migrations_are_applied_and_reruns_are_noops(self):
        self.restore_v1(keep_events=False)
        preview = migrations.inspect_existing(self.dsn)
        self.assertEqual(
            preview,
            {"0007": "needed", "0008": "needed", "0009": "already_present"},
        )
        with psycopg.connect(self.dsn) as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT to_regclass('order_resolution_event_schema')"
                ).fetchone()[0]
            )
        self.assertEqual(
            migrations.upgrade_existing(self.dsn, runtime_role=self.role),
            {"0007": "applied", "0008": "applied", "0009": "already_present"},
        )
        with psycopg.connect(self.dsn) as connection:
            migrations.validate_connection(connection)
            first_enabled_at = connection.execute(
                "SELECT enabled_at FROM order_resolution_event_schema WHERE version = 1"
            ).fetchone()[0]
        self.assertEqual(
            migrations.upgrade_existing(self.dsn, runtime_role=self.role),
            {
                "0007": "already_present",
                "0008": "already_present",
                "0009": "already_present",
            },
        )
        with psycopg.connect(self.dsn) as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT enabled_at FROM order_resolution_event_schema WHERE version = 1"
                ).fetchone()[0],
                first_enabled_at,
            )

    def test_existing_0007_is_not_reapplied_when_only_0008_is_missing(self):
        self.restore_v1(keep_events=True)
        self.assertEqual(
            migrations.inspect_existing(self.dsn),
            {
                "0007": "already_present",
                "0008": "needed",
                "0009": "already_present",
            },
        )
        self.assertEqual(
            migrations.upgrade_existing(self.dsn, runtime_role=self.role),
            {
                "0007": "already_present",
                "0008": "applied",
                "0009": "already_present",
            },
        )

    def test_missing_approval_policy_migration_is_reported_and_applied(self):
        self.restore_approval_policy_v0()
        with self.assertRaisesRegex(
            migrations.OrderResolutionSchemaError, "Earlier Order Resolution migrations"
        ):
            migrations.inspect_tooling(self.dsn)
        self.assertEqual(
            migrations.inspect_existing(self.dsn),
            {
                "0007": "already_present",
                "0008": "already_present",
                "0009": "needed",
            },
        )
        self.assertEqual(
            migrations.upgrade_existing(self.dsn, runtime_role=self.role),
            {
                "0007": "already_present",
                "0008": "already_present",
                "0009": "applied",
            },
        )
        with psycopg.connect(self.dsn) as connection:
            migrations.validate_connection(connection)

    def test_schema_drift_stops_before_creating_event_tables(self):
        self.restore_v1(keep_events=False)
        with psycopg.connect(self.dsn) as connection:
            connection.execute(
                "ALTER TABLE order_resolution_observations "
                "DROP CONSTRAINT order_resolution_observations_stage_check"
            )
            connection.execute(
                "ALTER TABLE order_resolution_observations "
                "ADD CONSTRAINT order_resolution_observations_stage_check "
                "CHECK (stage IN ('unexpected'))"
            )
        with self.assertRaisesRegex(migrations.OrderResolutionSchemaError, "constraint"):
            migrations.upgrade_existing(self.dsn, runtime_role=self.role)
        with psycopg.connect(self.dsn) as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT to_regclass('order_resolution_event_schema')"
                ).fetchone()[0]
            )

    def test_existing_event_schema_drift_blocks_native_migration(self):
        self.restore_v1(keep_events=True)
        with psycopg.connect(self.dsn) as connection:
            connection.execute("ALTER TABLE order_resolution_events ADD COLUMN unexpected TEXT")
        with self.assertRaisesRegex(migrations.OrderResolutionSchemaError, "event schema"):
            migrations.upgrade_existing(self.dsn, runtime_role=self.role)
        with psycopg.connect(self.dsn) as connection:
            self.assertIsNotNone(
                connection.execute(
                    """
                    SELECT 1 FROM pg_constraint
                    WHERE conrelid = 'order_resolution_observations'::regclass
                      AND conname = 'order_resolution_observations_stage_check'
                    """
                ).fetchone()
            )

    def test_runtime_role_without_existing_grants_rolls_back_without_granting(self):
        role = "poc_runtime_" + uuid4().hex
        with psycopg.connect(self.database_url, autocommit=True) as connection:
            connection.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(role)))
        self.addCleanup(self.drop_role, role)
        self.restore_v1(keep_events=False)
        with self.assertRaisesRegex(migrations.OrderResolutionSchemaError, "privileges"):
            migrations.upgrade_existing(self.dsn, runtime_role=role)
        with psycopg.connect(self.dsn) as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT to_regclass('order_resolution_event_schema')"
                ).fetchone()[0]
            )

    def drop_role(self, role):
        with psycopg.connect(self.database_url, autocommit=True) as connection:
            connection.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))

    def test_missing_runtime_role_rolls_back_both_migrations(self):
        self.restore_v1(keep_events=False)
        with self.assertRaises(migrations.OrderResolutionSchemaError):
            migrations.upgrade_existing(self.dsn, runtime_role="nonexistent_poc_runtime_role")
        with psycopg.connect(self.dsn) as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT to_regclass('order_resolution_event_schema')"
                ).fetchone()[0]
            )
            self.assertIsNotNone(
                connection.execute(
                    """
                    SELECT 1 FROM pg_constraint
                    WHERE conrelid = 'order_resolution_observations'::regclass
                      AND conname = 'order_resolution_observations_stage_check'
                    """
                ).fetchone()
            )

    def test_existing_base_migration_lock_is_respected(self):
        self.restore_v1(keep_events=False)
        original_factory = migrations._bounded_factory

        def short_timeout_factory(dsn, connect):
            factory = original_factory(dsn, connect)

            def open_connection():
                connection = factory()
                connection.autocommit = True
                connection.execute("SET lock_timeout = '100ms'")
                connection.autocommit = False
                return connection

            return open_connection

        with psycopg.connect(self.dsn) as locker:
            locker.execute(
                "SELECT pg_advisory_xact_lock("
                "hashtextextended(current_database() || ':' || %s, 0))",
                (self.schema,),
            )
            with (
                patch.object(migrations, "_bounded_factory", side_effect=short_timeout_factory),
                self.assertRaises(psycopg.errors.LockNotAvailable),
            ):
                migrations.upgrade_existing(self.dsn, runtime_role=self.role)
        with psycopg.connect(self.dsn) as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT to_regclass('order_resolution_event_schema')"
                ).fetchone()[0]
            )

    def test_cli_inspects_without_writes_and_requires_explicit_apply_confirmation(self):
        self.restore_v1(keep_events=False)
        environment = os.environ.copy()
        environment.update(
            MIGRATION_DATABASE_URL=self.dsn,
            DATABASE_AUTH_MODE="password",
            DATABASE_TLS_MODE="disable",
            ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE=self.role,
        )
        command = [sys.executable, "-m", "app.order_resolution.migrations"]
        preview = subprocess.run(
            [*command, "inspect-existing"],
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertEqual(
            json.loads(preview.stdout),
            {"0007": "needed", "0008": "needed", "0009": "already_present"},
        )
        denied = subprocess.run(
            [*command, "upgrade-existing"],
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertNotEqual(denied.returncode, 0)
        self.assertIn("--confirm-authorized", denied.stderr)
        with psycopg.connect(self.dsn) as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT to_regclass('order_resolution_event_schema')"
                ).fetchone()[0]
            )
        approved = subprocess.run(
            [*command, "upgrade-existing", "--confirm-authorized"],
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(approved.returncode, 0, approved.stderr)
        self.assertEqual(
            json.loads(approved.stdout),
            {"0007": "applied", "0008": "applied", "0009": "already_present"},
        )
        tooling = subprocess.run(
            [*command, "inspect-tooling"],
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(tooling.returncode, 0, tooling.stderr)
        self.assertEqual(json.loads(tooling.stdout), {"0010": "already_present", "0011": "needed"})
        with psycopg.connect(self.dsn) as connection:
            self.assertFalse(migrations._tool_events_state(connection))


if __name__ == "__main__":
    unittest.main()
