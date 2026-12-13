"""Case-scoped synthetic data access; callers must authenticate and authorize first."""

from uuid import UUID


def bind_case_order(connection, *, tenant_id: str, case_id: UUID, order_id: str) -> bool:
    """Bind once after the caller validates both case access and the selected order."""
    row = connection.execute(
        """
        INSERT INTO order_demo_case_orders (tenant_id, case_id, order_id)
        SELECT c.tenant_id, c.id, o.order_id
        FROM wf_cases c
        JOIN order_demo_orders o ON o.tenant_id = c.tenant_id AND o.order_id = %s
        WHERE c.tenant_id = %s AND c.id = %s
        ON CONFLICT DO NOTHING
        RETURNING case_id
        """,
        (order_id, tenant_id, case_id),
    ).fetchone()
    if row is not None:
        return True
    return (
        connection.execute(
            """
        SELECT 1 FROM order_demo_case_orders b
        JOIN wf_cases c ON c.id = b.case_id AND c.tenant_id = b.tenant_id
        WHERE b.tenant_id = %s AND b.case_id = %s AND b.order_id = %s
        """,
            (tenant_id, case_id, order_id),
        ).fetchone()
        is not None
    )


def _projection(connection, query: str, tenant_id: str, case_id: UUID, order_id: str):
    cursor = connection.execute(query, (tenant_id, case_id, order_id))
    row = cursor.fetchone()
    if row is None:
        return None
    if isinstance(row, dict):
        return dict(row)
    return dict(zip((column.name for column in cursor.description), row))


def get_order_summary(connection, *, tenant_id: str, case_id: UUID, order_id: str):
    return _projection(
        connection,
        """
        SELECT o.order_id, o.status, c.display_name AS customer_name
        FROM order_demo_case_orders b
        JOIN wf_cases w ON w.id = b.case_id AND w.tenant_id = b.tenant_id
        JOIN order_demo_orders o ON o.tenant_id = b.tenant_id AND o.order_id = b.order_id
        JOIN order_demo_customers c
            ON c.tenant_id = o.tenant_id AND c.customer_id = o.customer_id
        WHERE b.tenant_id = %s AND b.case_id = %s AND b.order_id = %s
        """,
        tenant_id,
        case_id,
        order_id,
    )


def get_payment_summary(connection, *, tenant_id: str, case_id: UUID, order_id: str):
    return _projection(
        connection,
        """
        SELECT p.order_id, p.status, p.captured_minor, p.refunded_minor,
            p.currency, p.fake_reference
        FROM order_demo_case_orders b
        JOIN wf_cases w ON w.id = b.case_id AND w.tenant_id = b.tenant_id
        JOIN order_demo_payments p ON p.tenant_id = b.tenant_id AND p.order_id = b.order_id
        WHERE b.tenant_id = %s AND b.case_id = %s AND b.order_id = %s
        """,
        tenant_id,
        case_id,
        order_id,
    )
