import { Link } from "react-router";

import {
  EmptyState,
  ErrorNotice,
  Loading,
  StatusBadge,
  formatDateTime,
} from "../components/common";
import { useOrders } from "../hooks/queries";
import { formatMoney } from "../lib/money";

export function OrdersPage() {
  const orders = useOrders();

  return (
    <>
      <h1>My orders</h1>
      {orders.isPending && <Loading label="Loading orders" />}
      {orders.isError && <ErrorNotice error={orders.error} onRetry={() => void orders.refetch()} />}
      {orders.data && orders.data.length === 0 && (
        <EmptyState title="You have no orders yet">
          <Link to="/">Browse the catalog</Link>
        </EmptyState>
      )}
      {orders.data && orders.data.length > 0 && (
        <table className="table">
          <caption className="visually-hidden">Your orders, newest first</caption>
          <thead>
            <tr>
              <th scope="col">Order</th>
              <th scope="col">Placed</th>
              <th scope="col">Status</th>
              <th scope="col">Items</th>
              <th scope="col">Total</th>
            </tr>
          </thead>
          <tbody>
            {orders.data.map((order) => (
              <tr key={order.id} data-testid="order-row">
                <th scope="row">
                  <Link to={`/orders/${encodeURIComponent(order.id)}`} className="mono">
                    {order.id}
                  </Link>
                </th>
                <td>{formatDateTime(order.created_at)}</td>
                <td>
                  <StatusBadge status={order.status} />
                </td>
                <td>{order.items.reduce((sum, item) => sum + item.quantity, 0)}</td>
                <td>{formatMoney(order.total_minor, order.currency)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
