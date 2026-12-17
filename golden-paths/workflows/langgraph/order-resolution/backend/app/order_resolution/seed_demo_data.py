"""Explicit, non-destructive synthetic data seed."""

import argparse
import os


CUSTOMER_ID = "synthetic-customer-001"
ORDER_ID = "synthetic-order-001"
_SCENARIO_ORDERS = (
    ("ORDER-LOW", 7900, "synthetic-payment-order-low"),
    ("ORDER-HIGH", 18500, "synthetic-payment-order-high"),
    ("ORDER-DAMAGED", 7900, "synthetic-payment-order-damaged"),
)


def seed(connection, *, tenant_id: str) -> None:
    if not isinstance(tenant_id, str) or not tenant_id.strip() or tenant_id != tenant_id.strip():
        raise ValueError("An explicit nonempty tenant identifier is required.")
    payment_columns = (
        "tenant_id",
        "order_id",
        "status",
        "captured_minor",
        "refunded_minor",
        "currency",
        "fake_reference",
    )
    records = [
        (
            "order_demo_customers",
            ("tenant_id", "customer_id", "display_name"),
            (tenant_id, CUSTOMER_ID, "Synthetic Customer"),
        ),
        (
            "order_demo_orders",
            ("tenant_id", "order_id", "customer_id", "status"),
            (tenant_id, ORDER_ID, CUSTOMER_ID, "shipped"),
        ),
        (
            "order_demo_payments",
            payment_columns,
            (tenant_id, ORDER_ID, "captured", 12500, 0, "USD", "synthetic-payment-001"),
        ),
    ]
    for order_id, captured_minor, reference in _SCENARIO_ORDERS:
        records.extend(
            (
                (
                    "order_demo_orders",
                    ("tenant_id", "order_id", "customer_id", "status"),
                    (tenant_id, order_id, CUSTOMER_ID, "shipped"),
                ),
                (
                    "order_demo_payments",
                    payment_columns,
                    (tenant_id, order_id, "captured", captured_minor, 0, "USD", reference),
                ),
            )
        )
    with connection.transaction():
        for table, columns, values in records:
            names = ", ".join(columns)
            placeholders = ", ".join(["%s"] * len(columns))
            connection.execute(
                f"INSERT INTO {table} ({names}) VALUES ({placeholders}) ON CONFLICT DO NOTHING",
                values,
            )
            row = connection.execute(
                f"SELECT {names} FROM {table} WHERE tenant_id = %s AND {columns[1]} = %s",
                values[:2],
            ).fetchone()
            actual = tuple(row[column] for column in columns) if isinstance(row, dict) else row
            if actual != values:
                raise ValueError(
                    "Synthetic seed conflicts with existing data; no rows were changed."
                )


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed synthetic Order Resolution data explicitly.")
    parser.add_argument("--tenant-id", required=True)
    parser.add_argument("--confirm-authorized", action="store_true", required=True)
    args = parser.parse_args()
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        parser.error("DATABASE_URL is required.")
    from app.infrastructure.database import connector_from_environment

    connector = connector_from_environment(dsn)
    with connector.connect(dict_rows=False) as connection:
        seed(connection, tenant_id=args.tenant_id)


if __name__ == "__main__":
    main()
