import { useId, useState, type ReactNode } from "react";
import { Link } from "react-router";

import { ApiError } from "../api/client";
import { MAX_REASON_LENGTH, MAX_STOCK_QUANTITY, type Product } from "../api/contract";
import {
  EmptyState,
  ErrorNotice,
  Loading,
  StatusBadge,
  formatDateTime,
} from "../components/common";
import { useAdjustInventory, useAdminInventory, useAdminOrders } from "../hooks/queries";
import { formatMoney } from "../lib/money";

function parseStock(text: string): number | null {
  if (!/^\d+$/.test(text.trim())) return null;
  const value = Number(text);
  return value <= MAX_STOCK_QUANTITY ? value : null;
}

function InventoryRow({ product }: { product: Product }) {
  const nameId = useId();
  const adjust = useAdjustInventory();
  const [quantity, setQuantity] = useState("");
  const [reason, setReason] = useState("");
  const [savedQuantity, setSavedQuantity] = useState<number | null>(null);
  const parsed = parseStock(quantity);
  const trimmedReason = reason.trim();
  const valid = parsed !== null && trimmedReason.length > 0;

  return (
    <li
      className="inventory__row"
      data-testid="inventory-row"
      data-product-id={product.id}
      data-sku={product.sku}
    >
      <p>
        <strong id={nameId}>{product.name}</strong> <span className="muted">SKU {product.sku}</span>
        {!product.active && <span className="tag">Inactive</span>}
      </p>
      <p>
        Stock: <span data-testid="inventory-stock">{product.stock_qty}</span>
      </p>
      <form
        className="inventory__form"
        onSubmit={(event) => {
          event.preventDefault();
          if (!valid || adjust.isPending) return;
          setSavedQuantity(null);
          adjust.mutate(
            { productId: product.id, quantity: parsed, reason: trimmedReason },
            {
              onSuccess: (updated) => {
                setSavedQuantity(updated.stock_qty);
                setQuantity("");
                setReason("");
              },
            },
          );
        }}
      >
        <label className="field field--inline">
          <span>Stock quantity</span>
          <input
            type="number"
            inputMode="numeric"
            min={0}
            max={MAX_STOCK_QUANTITY}
            step={1}
            value={quantity}
            onChange={(event) => setQuantity(event.target.value)}
          />
        </label>
        <label className="field field--inline">
          <span>Reason</span>
          <input
            type="text"
            maxLength={MAX_REASON_LENGTH}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        </label>
        <button
          type="submit"
          className="button"
          aria-describedby={nameId}
          disabled={!valid || adjust.isPending}
        >
          Save stock
        </button>
      </form>
      <div role="status" className="feedback">
        {savedQuantity !== null && !adjust.error ? `Stock updated to ${savedQuantity}.` : null}
      </div>
      {adjust.error && <ErrorNotice error={adjust.error} />}
    </li>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="admin-section">
      <h2 id={id}>{title}</h2>
      {children}
    </section>
  );
}

export function AdminPage() {
  const orders = useAdminOrders();
  const inventory = useAdminInventory();
  const denied = [orders.error, inventory.error].find(
    (error) => error instanceof ApiError && error.status === 403,
  );

  if (denied) {
    return (
      <>
        <h1>Admin</h1>
        <ErrorNotice error={denied} />
      </>
    );
  }

  return (
    <>
      <h1>Admin</h1>

      <Section title="Orders">
        {orders.isPending && <Loading label="Loading orders" />}
        {orders.isError && (
          <ErrorNotice error={orders.error} onRetry={() => void orders.refetch()} />
        )}
        {orders.data && orders.data.orders.length === 0 && <EmptyState title="No orders yet" />}
        {orders.data && orders.data.orders.length > 0 && (
          <table className="table">
            <caption className="visually-hidden">All orders, newest first</caption>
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
              {orders.data.orders.map((order) => (
                <tr key={order.id} data-testid="admin-order-row">
                  <th scope="row">
                    <Link to={`/admin/orders/${encodeURIComponent(order.id)}`} className="mono">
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
      </Section>

      <Section title="Payment attempts">
        {orders.data && orders.data.attempts.length === 0 && (
          <EmptyState title="No payment attempts yet" />
        )}
        {orders.data && orders.data.attempts.length > 0 && (
          <table className="table">
            <caption className="visually-hidden">Simulated payment attempts, newest first</caption>
            <thead>
              <tr>
                <th scope="col">Time</th>
                <th scope="col">Scenario</th>
                <th scope="col">Outcome</th>
                <th scope="col">Total</th>
                <th scope="col">Order</th>
              </tr>
            </thead>
            <tbody>
              {orders.data.attempts.map((attempt) => (
                <tr
                  key={attempt.id}
                  data-testid="payment-attempt-row"
                  data-outcome={attempt.outcome}
                >
                  <td>{formatDateTime(attempt.created_at)}</td>
                  <td>{attempt.scenario}</td>
                  <td>{attempt.outcome === "decline" ? "Declined" : "Succeeded"}</td>
                  <td>{formatMoney(attempt.total_minor, attempt.currency)}</td>
                  <td>
                    {attempt.order_id ? (
                      <Link
                        to={`/admin/orders/${encodeURIComponent(attempt.order_id)}`}
                        className="mono"
                      >
                        {attempt.order_id}
                      </Link>
                    ) : (
                      "No order"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Section>

      <Section title="Inventory">
        {inventory.isPending && <Loading label="Loading inventory" />}
        {inventory.isError && (
          <ErrorNotice error={inventory.error} onRetry={() => void inventory.refetch()} />
        )}
        {inventory.data && (
          <ul className="inventory">
            {inventory.data.map((product) => (
              <InventoryRow key={product.id} product={product} />
            ))}
          </ul>
        )}
      </Section>
    </>
  );
}
