import asyncio
import importlib.util
import json
import os
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from app.order_resolution import demo_data, migrations, seed_demo_data
from tests.test_security import scoped_url


def scenario_examples():
    for root in Path(__file__).resolve().parents:
        for relative in (
            "verification/scenarios/order-resolution",
            "scenarios/order-resolution",
        ):
            directory = root / relative
            contract_path = directory / "acceptance-contract.json"
            cases_path = directory / "golden-cases.json"
            if contract_path.is_file() and cases_path.is_file():
                break
        else:
            continue
        break
    else:
        raise FileNotFoundError("Order Resolution scenario assets are unavailable.")

    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    catalog_path = root / "frontend" / "src" / "order-resolution-use-cases.json"
    if catalog_path.is_file():
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    else:
        spec = importlib.util.spec_from_file_location(
            "seed_test_instantiator", root / "scripts" / "instantiate_maf.py"
        )
        if spec is None or spec.loader is None:
            raise RuntimeError("The Studio example generator is unavailable.")
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        catalog = generator._order_resolution_catalog(contract_path, cases_path)
    return contract, cases, catalog


@unittest.skipUnless(os.environ.get("MAF_TEST_DATABASE_URL"), "isolated PostgreSQL required")
class DemoDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = os.environ["MAF_TEST_DATABASE_URL"]
        migrations.upgrade(cls.dsn)

    def setUp(self):
        self.tenant = f"synthetic-tenant-{uuid4()}"
        self.other_tenant = f"synthetic-tenant-{uuid4()}"
        self.case = uuid4()
        self.other_case = uuid4()
        self.unrelated_case = uuid4()
        with psycopg.connect(self.dsn) as connection:
            for case, tenant in (
                (self.case, self.tenant),
                (self.other_case, self.other_tenant),
                (self.unrelated_case, self.tenant),
            ):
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
            seed_demo_data.seed(connection, tenant_id=self.tenant)
            seed_demo_data.seed(connection, tenant_id=self.other_tenant)

    def test_scoped_reads_and_immutable_binding(self):
        order = seed_demo_data.ORDER_ID
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            self.assertTrue(
                demo_data.bind_case_order(
                    connection, tenant_id=self.tenant, case_id=self.case, order_id=order
                )
            )
            connection.execute(
                """
                INSERT INTO order_demo_orders (tenant_id, order_id, customer_id, status)
                VALUES (%s, %s, %s, %s)
                """,
                (self.tenant, "another-order", seed_demo_data.CUSTOMER_ID, "pending"),
            )
            self.assertFalse(
                demo_data.bind_case_order(
                    connection,
                    tenant_id=self.tenant,
                    case_id=self.case,
                    order_id="another-order",
                )
            )
            self.assertTrue(
                demo_data.bind_case_order(
                    connection, tenant_id=self.tenant, case_id=self.case, order_id=order
                )
            )
            self.assertFalse(
                demo_data.bind_case_order(
                    connection,
                    tenant_id=self.other_tenant,
                    case_id=self.case,
                    order_id=order,
                )
            )
            result = demo_data.get_order_summary(
                connection, tenant_id=self.tenant, case_id=self.case, order_id=order
            )
            self.assertEqual(
                result,
                {
                    "order_id": order,
                    "status": "shipped",
                    "customer_name": "Synthetic Customer",
                },
            )
            payment = demo_data.get_payment_summary(
                connection, tenant_id=self.tenant, case_id=self.case, order_id=order
            )
            self.assertEqual(payment["captured_minor"], 12500)
            self.assertEqual(payment["currency"], "USD")
            for tenant, case, requested_order in (
                (self.other_tenant, self.case, order),
                (self.tenant, self.other_case, order),
                (self.tenant, self.unrelated_case, order),
                (self.tenant, self.case, "another-order"),
                (self.tenant, self.case, "' OR TRUE --"),
            ):
                for read in (
                    demo_data.get_order_summary,
                    demo_data.get_payment_summary,
                ):
                    self.assertIsNone(
                        read(
                            connection,
                            tenant_id=tenant,
                            case_id=case,
                            order_id=requested_order,
                        )
                    )

    def test_reads_fail_closed_if_case_tenant_changes(self):
        order = seed_demo_data.ORDER_ID
        with psycopg.connect(self.dsn) as connection:
            self.assertTrue(
                demo_data.bind_case_order(
                    connection, tenant_id=self.tenant, case_id=self.case, order_id=order
                )
            )
            connection.execute(
                "UPDATE wf_cases SET tenant_id = %s WHERE id = %s",
                (self.other_tenant, self.case),
            )
            for read in (demo_data.get_order_summary, demo_data.get_payment_summary):
                self.assertIsNone(
                    read(
                        connection,
                        tenant_id=self.tenant,
                        case_id=self.case,
                        order_id=order,
                    )
                )

    def test_database_rejects_mismatched_case_tenant(self):
        with psycopg.connect(self.dsn) as connection:
            with self.assertRaises(psycopg.errors.ForeignKeyViolation):
                with connection.transaction():
                    connection.execute(
                        "INSERT INTO order_demo_case_orders VALUES (%s, %s, %s)",
                        (self.other_tenant, self.case, seed_demo_data.ORDER_ID),
                    )

    def test_seed_repeat_preserves_history_and_conflict_is_not_overwritten(self):
        with psycopg.connect(self.dsn) as connection:
            connection.execute(
                "INSERT INTO wf_audit (case_id, event) VALUES (%s, 'synthetic-event')",
                (self.case,),
            )
            seed_demo_data.seed(connection, tenant_id=self.tenant)
            self.assertEqual(
                connection.execute(
                    "SELECT count(*) FROM wf_audit WHERE case_id = %s", (self.case,)
                ).fetchone()[0],
                1,
            )
            connection.execute(
                "UPDATE order_demo_payments SET captured_minor = 99 "
                "WHERE tenant_id = %s AND order_id = %s",
                (self.tenant, seed_demo_data.ORDER_ID),
            )
            with self.assertRaises(ValueError):
                with connection.transaction():
                    seed_demo_data.seed(connection, tenant_id=self.tenant)
            self.assertEqual(
                connection.execute(
                    "SELECT captured_minor FROM order_demo_payments "
                    "WHERE tenant_id = %s AND order_id = %s",
                    (self.tenant, seed_demo_data.ORDER_ID),
                ).fetchone()[0],
                99,
            )

    def test_seed_upgrade_and_repeat_preserve_existing_data_and_history(self):
        tenant = f"synthetic-upgrade-{uuid4()}"
        case = uuid4()
        unrelated_order = "synthetic-unrelated-order"
        with psycopg.connect(self.dsn) as connection:
            connection.execute(
                "INSERT INTO order_demo_customers VALUES (%s, %s, %s)",
                (tenant, seed_demo_data.CUSTOMER_ID, "Synthetic Customer"),
            )
            for order, status, amount, reference in (
                (seed_demo_data.ORDER_ID, "shipped", 12500, "synthetic-payment-001"),
                (unrelated_order, "pending", 6400, "synthetic-unrelated-payment"),
            ):
                connection.execute(
                    "INSERT INTO order_demo_orders VALUES (%s, %s, %s, %s)",
                    (tenant, order, seed_demo_data.CUSTOMER_ID, status),
                )
                connection.execute(
                    "INSERT INTO order_demo_payments VALUES (%s, %s, 'captured', %s, 0, 'USD', %s)",
                    (tenant, order, amount, reference),
                )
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
            connection.execute(
                "INSERT INTO wf_audit (case_id, event) VALUES (%s, 'synthetic-event')",
                (case,),
            )
            self.assertTrue(
                demo_data.bind_case_order(
                    connection,
                    tenant_id=tenant,
                    case_id=case,
                    order_id=seed_demo_data.ORDER_ID,
                )
            )

            def existing_snapshot():
                return (
                    connection.execute(
                        "SELECT * FROM order_demo_customers WHERE tenant_id = %s ORDER BY customer_id",
                        (tenant,),
                    ).fetchall(),
                    *(
                        connection.execute(
                            f"SELECT * FROM {table} WHERE tenant_id = %s "
                            "AND order_id = ANY(%s) ORDER BY order_id",
                            (tenant, [seed_demo_data.ORDER_ID, unrelated_order]),
                        ).fetchall()
                        for table in ("order_demo_orders", "order_demo_payments")
                    ),
                    connection.execute(
                        "SELECT tenant_id, owner_id, reviewer_id, payload, status "
                        "FROM wf_cases WHERE id = %s",
                        (case,),
                    ).fetchall(),
                    connection.execute(
                        "SELECT event, actor_id FROM wf_audit WHERE case_id = %s ORDER BY id",
                        (case,),
                    ).fetchall(),
                    connection.execute(
                        "SELECT * FROM order_demo_case_orders WHERE case_id = %s",
                        (case,),
                    ).fetchall(),
                    connection.execute(
                        "SELECT * FROM order_demo_payments WHERE tenant_id = %s ORDER BY order_id",
                        (self.other_tenant,),
                    ).fetchall(),
                )

            before = existing_snapshot()
            seed_demo_data.seed(connection, tenant_id=tenant)
            seed_demo_data.seed(connection, tenant_id=tenant)
            self.assertEqual(existing_snapshot(), before)
            self.assertEqual(
                {
                    row[0]
                    for row in connection.execute(
                        "SELECT order_id FROM order_demo_orders WHERE tenant_id = %s",
                        (tenant,),
                    ).fetchall()
                },
                {
                    seed_demo_data.ORDER_ID,
                    unrelated_order,
                    "ORDER-LOW",
                    "ORDER-HIGH",
                    "ORDER-DAMAGED",
                },
            )
            self.assertEqual(
                connection.execute(
                    "SELECT count(*) FROM order_demo_payments WHERE tenant_id = %s",
                    (tenant,),
                ).fetchone()[0],
                5,
            )
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            seed_demo_data.seed(connection, tenant_id=tenant)
            self.assertEqual(
                connection.execute(
                    "SELECT count(*) AS total FROM order_demo_payments WHERE tenant_id = %s",
                    (tenant,),
                ).fetchone()["total"],
                5,
            )

    def test_scenario_conflict_rolls_back_new_seed_rows(self):
        tenant = f"synthetic-conflict-{uuid4()}"
        with psycopg.connect(self.dsn) as connection:
            connection.execute(
                "INSERT INTO order_demo_customers VALUES (%s, %s, %s)",
                (tenant, seed_demo_data.CUSTOMER_ID, "Synthetic Customer"),
            )
            connection.execute(
                "INSERT INTO order_demo_orders VALUES (%s, 'ORDER-HIGH', %s, 'shipped')",
                (tenant, seed_demo_data.CUSTOMER_ID),
            )
            connection.execute(
                "INSERT INTO order_demo_payments VALUES "
                "(%s, 'ORDER-HIGH', 'captured', 199, 0, 'USD', 'synthetic-existing-payment')",
                (tenant,),
            )
            with self.assertRaisesRegex(ValueError, "conflicts with existing data"):
                seed_demo_data.seed(connection, tenant_id=tenant)
            self.assertEqual(
                connection.execute(
                    "SELECT order_id FROM order_demo_orders WHERE tenant_id = %s",
                    (tenant,),
                ).fetchall(),
                [("ORDER-HIGH",)],
            )
            self.assertEqual(
                connection.execute(
                    "SELECT order_id, captured_minor, fake_reference "
                    "FROM order_demo_payments WHERE tenant_id = %s",
                    (tenant,),
                ).fetchall(),
                [("ORDER-HIGH", 199, "synthetic-existing-payment")],
            )

    def test_studio_examples_bind_and_match_scenario_for_both_summaries(self):
        from app.domain.models import Principal
        from app.domain.policy import CaseAccessPolicy
        from app.order_resolution.persistence import OrderResolutionStore
        from app.order_resolution.rules import OrderResolutionRules
        from app.order_resolution.service import OrderResolutionService

        contract, cases, catalog = scenario_examples()
        self.assertEqual(catalog["status"], "available")
        examples = {}
        for item in catalog["cases"]:
            payload = item["payload"]
            order = payload["order"]
            facts = contract["orders"][order["id"]]
            self.assertEqual(order["amount"], facts["amount"])
            self.assertEqual(order["issue"], facts["issue"])
            self.assertEqual(order["currency"], contract["amounts"]["currency"])
            self.assertEqual(order.get("delay_days"), facts.get("delay_days"))
            examples.setdefault(order["id"], payload)
        self.assertEqual(set(examples), {case["input"]["order"] for case in cases["cases"]})
        self.assertEqual(set(examples), set(contract["orders"]))

        store = OrderResolutionStore(self.dsn)
        self.addCleanup(store.close)
        host = Mock(supports_summary_intent=True)
        host.start = AsyncMock()
        actor = Principal(
            self.tenant, "synthetic-owner", frozenset({"workflow.write"}), frozenset()
        )
        with patch.dict(os.environ, {"ORDER_RESOLUTION_TOOL_MCP_ENABLED": "true"}):
            service = OrderResolutionService(
                store, host, OrderResolutionRules(), CaseAccessPolicy()
            )

        async def submit_examples():
            references = set()
            for order_id, example in examples.items():
                for intent in ("order_summary", "payment_summary"):
                    with self.subTest(order=order_id, intent=intent):
                        payload = {**example, "summary_intent": intent}
                        key = f"synthetic-{uuid4().hex}"
                        case = await service.submit(actor, "synthetic-reviewer", payload, key)
                        retry = await service.submit(actor, "synthetic-reviewer", payload, key)
                        self.assertEqual(case.id, retry.id)
                        self.assertEqual(case.payload["order"], example["order"])
                        self.assertEqual(case.payload["summary_intent"], intent)
                        self.assertTrue(store.has_matching_tool_binding(case.id))
                        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
                            binding = {
                                "tenant_id": self.tenant,
                                "case_id": case.id,
                                "order_id": order_id,
                            }
                            order = demo_data.get_order_summary(connection, **binding)
                            payment = demo_data.get_payment_summary(connection, **binding)
                            self.assertEqual(
                                order,
                                {
                                    "order_id": order_id,
                                    "status": "shipped",
                                    "customer_name": "Synthetic Customer",
                                },
                            )
                            self.assertEqual(payment["order_id"], order_id)
                            self.assertEqual(payment["status"], "captured")
                            self.assertEqual(
                                Decimal(payment["captured_minor"]) / 100,
                                Decimal(contract["orders"][order_id]["amount"]),
                            )
                            self.assertEqual(payment["refunded_minor"], 0)
                            self.assertEqual(payment["currency"], contract["amounts"]["currency"])
                            self.assertTrue(payment["fake_reference"].startswith("synthetic-"))
                            references.add(payment["fake_reference"])
                            different = next(value for value in examples if value != order_id)
                            for read in (
                                demo_data.get_order_summary,
                                demo_data.get_payment_summary,
                            ):
                                for override in (
                                    {"tenant_id": self.other_tenant},
                                    {"case_id": self.unrelated_case},
                                    {"order_id": different},
                                ):
                                    self.assertIsNone(read(connection, **{**binding, **override}))
                            self.assertFalse(
                                demo_data.bind_case_order(
                                    connection,
                                    **{**binding, "tenant_id": self.other_tenant},
                                )
                            )
                            self.assertFalse(
                                demo_data.bind_case_order(
                                    connection, **{**binding, "order_id": different}
                                )
                            )
            self.assertEqual(len(references), len(examples))

        asyncio.run(submit_examples())
        self.assertEqual(host.start.await_count, len(examples) * 4)

    def test_explicit_migration_rerun_is_noop(self):
        self.assertFalse(migrations.upgrade_demo(self.dsn))
        with psycopg.connect(self.dsn) as connection:
            role = connection.execute("SELECT current_user").fetchone()[0]
        migrations.validate_demo(self.dsn, runtime_role=role)

    def test_dict_row_validation_accepts_valid_schema_and_rejects_index_drift(self):
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            role = connection.execute("SELECT current_user AS role").fetchone()["role"]
            migrations.validate_demo_connection(connection, runtime_role=role)
            connection.execute("CREATE INDEX synthetic_extra_index ON order_demo_orders (status)")
            with self.assertRaises(migrations.OrderResolutionSchemaError):
                migrations.validate_demo_connection(connection, runtime_role=role)
            connection.rollback()
            migrations.validate_demo_connection(connection, runtime_role=role)

    def test_existing_schema_drift_is_rejected(self):
        changes = (
            "ALTER TABLE order_demo_orders RENAME TO order_demo_orders_renamed",
            "ALTER TABLE order_demo_orders ADD COLUMN unexpected TEXT",
            "ALTER TABLE order_demo_payments DROP CONSTRAINT order_demo_payments_currency_check",
            "ALTER TABLE order_demo_case_orders DISABLE TRIGGER order_demo_case_tenant_check",
            "ALTER FUNCTION order_demo_check_case_tenant() IMMUTABLE",
            """
            CREATE OR REPLACE FUNCTION order_demo_check_case_tenant() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN RETURN NEW; END; $$
            """,
        )
        with psycopg.connect(self.dsn) as connection:
            for change in changes:
                connection.execute(change)
                with self.assertRaises(migrations.OrderResolutionSchemaError):
                    migrations.validate_demo_connection(connection)
                with self.assertRaises(migrations.OrderResolutionSchemaError):
                    migrations._apply_demo_data(connection)
                connection.rollback()
            migrations.validate_demo_connection(connection)

    def test_runtime_privileges_are_checked_without_granting(self):
        role = "demo_test_role_" + uuid4().hex
        with psycopg.connect(self.dsn) as connection:
            connection.execute(
                psycopg.sql.SQL("CREATE ROLE {} NOLOGIN").format(psycopg.sql.Identifier(role))
            )
            with self.assertRaises(migrations.OrderResolutionSchemaError):
                migrations.validate_demo_connection(connection, runtime_role=role)
            connection.execute(
                psycopg.sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(
                    psycopg.sql.Identifier(role)
                )
            )
            for table in (*migrations.DEMO_TABLES, "wf_cases"):
                connection.execute(
                    psycopg.sql.SQL("GRANT SELECT ON {} TO {}").format(
                        psycopg.sql.Identifier(table), psycopg.sql.Identifier(role)
                    )
                )
            with self.assertRaises(migrations.OrderResolutionSchemaError):
                migrations.validate_demo_connection(connection, runtime_role=role)
            connection.execute(
                psycopg.sql.SQL("GRANT INSERT ON order_demo_case_orders TO {}").format(
                    psycopg.sql.Identifier(role)
                )
            )
            migrations.validate_demo_connection(connection, runtime_role=role)
            connection.execute(
                psycopg.sql.SQL("SET LOCAL ROLE {}").format(psycopg.sql.Identifier(role))
            )
            migrations.validate_demo_connection(connection, runtime_role=role)
            self.assertTrue(
                demo_data.bind_case_order(
                    connection,
                    tenant_id=self.tenant,
                    case_id=self.case,
                    order_id=seed_demo_data.ORDER_ID,
                )
            )
            self.assertIsNotNone(
                demo_data.get_payment_summary(
                    connection,
                    tenant_id=self.tenant,
                    case_id=self.case,
                    order_id=seed_demo_data.ORDER_ID,
                )
            )
            connection.rollback()

    def test_explicit_upgrade_from_existing_0009(self):
        schema = "demo_test_" + uuid4().hex
        with psycopg.connect(self.dsn, autocommit=True) as connection:
            connection.execute(
                psycopg.sql.SQL("CREATE SCHEMA {}").format(psycopg.sql.Identifier(schema))
            )
        dsn = scoped_url(self.dsn, schema)
        migrations.upgrade_base(dsn)
        with psycopg.connect(dsn) as connection:
            for read_sql in (
                migrations._sql,
                migrations._hosted_sql,
                migrations._hosted_decision_sql,
                migrations._hosted_response_sql,
                migrations._hosted_start_claim_sql,
                migrations._observation_sql,
                migrations._event_sql,
                migrations._native_stages_sql,
                migrations._approval_policy_sql,
            ):
                connection.execute(read_sql())
            with self.assertRaises(migrations.OrderResolutionSchemaError):
                migrations.validate_demo_connection(connection)
            with self.assertRaises(migrations.OrderResolutionSchemaError):
                migrations.validate_tool_events_connection(connection)
            role = connection.execute("SELECT current_user").fetchone()[0]
        with self.assertRaises(migrations.OrderResolutionSchemaError):
            migrations.upgrade_tool_events(dsn, runtime_role=role)
        self.assertEqual(migrations.inspect_tooling(dsn), {"0010": "needed", "0011": "needed"})
        with psycopg.connect(dsn) as connection:
            self.assertIsNone(
                connection.execute("SELECT to_regclass('order_demo_orders')").fetchone()[0]
            )
            connection.execute("CREATE TABLE order_demo_customers (unexpected TEXT)")
        try:
            with self.assertRaises(migrations.OrderResolutionSchemaError):
                migrations.inspect_tooling(dsn)
        finally:
            with psycopg.connect(dsn) as connection:
                connection.execute("DROP TABLE order_demo_customers")
        with psycopg.connect(dsn) as connection:
            connection.execute(
                "CREATE FUNCTION order_demo_check_case_tenant() RETURNS trigger "
                "LANGUAGE plpgsql AS $$ BEGIN RETURN NEW; END; $$"
            )
        try:
            with self.assertRaises(migrations.OrderResolutionSchemaError):
                migrations.inspect_tooling(dsn)
        finally:
            with psycopg.connect(dsn) as connection:
                connection.execute("DROP FUNCTION order_demo_check_case_tenant()")
        self.assertTrue(migrations.upgrade_demo(dsn))
        self.assertFalse(migrations.upgrade_demo(dsn))
        self.assertEqual(
            migrations.inspect_tooling(dsn),
            {"0010": "already_present", "0011": "needed"},
        )
        with self.assertRaises(migrations.OrderResolutionSchemaError):
            migrations.upgrade_tool_events(dsn, runtime_role="nonexistent-synthetic-role")
        with psycopg.connect(dsn) as connection:
            with self.assertRaises(migrations.OrderResolutionSchemaError):
                migrations.validate_tool_events_connection(connection)
        self.assertTrue(migrations.upgrade_tool_events(dsn, runtime_role=role))
        self.assertFalse(migrations.upgrade_tool_events(dsn, runtime_role=role))
        self.assertEqual(
            migrations.inspect_tooling(dsn),
            {"0010": "already_present", "0011": "already_present"},
        )
        with psycopg.connect(dsn) as connection:
            migrations.validate_tool_events_connection(connection)
            connection.execute("CREATE INDEX synthetic_extra_index ON order_demo_orders (status)")
        try:
            with self.assertRaises(migrations.OrderResolutionSchemaError):
                migrations.inspect_tooling(dsn)
        finally:
            with psycopg.connect(dsn) as connection:
                connection.execute("DROP INDEX synthetic_extra_index")
        with psycopg.connect(dsn) as connection:
            connection.execute(
                "ALTER TABLE order_resolution_events "
                "ADD CONSTRAINT synthetic_unexpected CHECK (true) NOT VALID"
            )
        try:
            with self.assertRaises(migrations.OrderResolutionSchemaError):
                migrations.inspect_tooling(dsn)
        finally:
            with psycopg.connect(dsn) as connection:
                connection.execute(
                    "ALTER TABLE order_resolution_events DROP CONSTRAINT synthetic_unexpected"
                )
        with psycopg.connect(dsn) as connection:
            connection.execute(
                "DROP TABLE order_demo_case_orders, order_demo_payments, "
                "order_demo_orders, order_demo_customers"
            )
            connection.execute("DROP FUNCTION order_demo_check_case_tenant()")
        with self.assertRaisesRegex(
            migrations.OrderResolutionSchemaError, "requires the demo data migration"
        ):
            migrations.inspect_tooling(dsn)

    def test_tool_event_constraint_drift_is_rejected(self):
        with psycopg.connect(self.dsn) as connection:
            connection.execute(
                "ALTER TABLE order_resolution_events "
                "DROP CONSTRAINT order_resolution_events_event_type_v2_check"
            )
            connection.execute(
                "ALTER TABLE order_resolution_events "
                "ADD CONSTRAINT order_resolution_events_event_type_v2_check CHECK (true)"
            )
            with self.assertRaises(migrations.OrderResolutionSchemaError):
                migrations._apply_tool_events(connection)
            connection.rollback()
            connection.execute(
                "ALTER TABLE order_resolution_events "
                "ADD CONSTRAINT order_resolution_events_event_type_check "
                "CHECK (event_type <> 'tool.observed') NOT VALID"
            )
            with self.assertRaises(migrations.OrderResolutionSchemaError):
                migrations.validate_tool_events_connection(connection)
            connection.rollback()


if __name__ == "__main__":
    unittest.main()
