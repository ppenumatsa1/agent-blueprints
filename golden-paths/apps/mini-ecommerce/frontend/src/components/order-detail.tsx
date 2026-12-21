import { Link } from "react-router";

import { ORDER_STATUS_SEQUENCE, type Order } from "../api/contract";
import { formatMoney } from "../lib/money";
import { StatusBadge, formatDateTime } from "./common";

export function OrderDetail({
  order,
  backTo,
  backLabel,
}: {
  order: Order;
  backTo: string;
  backLabel: string;
}) {
  const reached = new Set(order.history.map((event) => event.to_status));
  reached.add(order.status);

  return (
    <article>
      <Link to={backTo}>
        <span aria-hidden="true">← </span>
        {backLabel}
      </Link>
      <h1>
        Order <span className="mono">{order.id}</span>
      </h1>
      <p>
        Status: <StatusBadge status={order.status} />
      </p>
      <p className="muted">Placed {formatDateTime(order.created_at)}</p>
      {order.status !== "Delivered" && (
        <p className="muted">Status updates automatically while you view this page.</p>
      )}

      <ol className="progress" aria-label="Order progress">
        {ORDER_STATUS_SEQUENCE.map((status) => (
          <li
            key={status}
            className={
              reached.has(status) ? "progress__step progress__step--done" : "progress__step"
            }
            aria-current={status === order.status ? "step" : undefined}
          >
            {status}
            <span className="visually-hidden">
              {reached.has(status) ? " (reached)" : " (pending)"}
            </span>
          </li>
        ))}
      </ol>

      <h2>Items</h2>
      <table className="table">
        <caption className="visually-hidden">Items in this order</caption>
        <thead>
          <tr>
            <th scope="col">Product</th>
            <th scope="col">Price</th>
            <th scope="col">Quantity</th>
            <th scope="col">Line total</th>
          </tr>
        </thead>
        <tbody>
          {order.items.map((item) => (
            <tr key={item.product_id}>
              <th scope="row">{item.name}</th>
              <td>{formatMoney(item.unit_price_minor, order.currency)}</td>
              <td>{item.quantity}</td>
              <td>{formatMoney(item.line_total_minor, order.currency)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <dl className="totals">
        <div className="totals__total">
          <dt>Total</dt>
          <dd>{formatMoney(order.total_minor, order.currency)}</dd>
        </div>
      </dl>

      <h2>Status history</h2>
      <ol className="history" data-testid="status-history">
        {order.history.map((event) => (
          <li key={`${event.to_status}-${event.occurred_at}`}>
            <strong>{event.to_status}</strong>
            {event.from_status ? <span className="muted"> (from {event.from_status})</span> : null}
            <time dateTime={event.occurred_at}> {formatDateTime(event.occurred_at)}</time>
          </li>
        ))}
      </ol>
    </article>
  );
}
