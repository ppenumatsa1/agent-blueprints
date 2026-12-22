import { useState } from "react";
import { Link } from "react-router";

import { ApiError, PaymentDeclinedError } from "../api/client";
import type { PaymentScenario } from "../api/contract";
import { EmptyState, ErrorNotice, Loading } from "../components/common";
import { useCart, useCheckout } from "../hooks/queries";
import { CheckoutIntent } from "../lib/checkout-intent";
import { formatMoney } from "../lib/money";

export function CheckoutPage() {
  const cart = useCart();
  const checkout = useCheckout();
  const [intent] = useState(() => new CheckoutIntent());
  const [scenario, setScenario] = useState<PaymentScenario>("success");

  if (checkout.data) {
    const order = checkout.data;
    return (
      <section className="notice notice--success" data-testid="order-confirmation" role="status">
        <h1>Order confirmed</h1>
        <p>
          Thank you. Your order <strong data-testid="order-id">{order.order_id}</strong> has been{" "}
          {order.status.toLowerCase()}.
        </p>
        <p>Total charged (simulated): {formatMoney(order.total_minor, order.currency)}</p>
        <p>
          <Link to={`/orders/${encodeURIComponent(order.order_id)}`} className="button">
            View order
          </Link>{" "}
          <Link to="/">Continue shopping</Link>
        </p>
      </section>
    );
  }

  if (cart.isPending) return <Loading label="Loading cart" />;
  if (cart.isError) return <ErrorNotice error={cart.error} onRetry={() => void cart.refetch()} />;
  if (cart.data.items.length === 0) {
    return (
      <>
        <h1>Checkout</h1>
        <EmptyState title="Your cart is empty">
          <Link to="/">Browse the catalog</Link>
        </EmptyState>
      </>
    );
  }

  const { items, total_minor, currency } = cart.data;
  const error = checkout.error;

  return (
    <>
      <h1>Checkout</h1>
      <h2>Order summary</h2>
      <ul className="summary">
        {items.map((item) => (
          <li key={item.product_id}>
            <span>
              {item.quantity} × {item.name}
            </span>
            <span>{formatMoney(item.line_total_minor, currency)}</span>
          </li>
        ))}
      </ul>
      <dl className="totals">
        <div className="totals__total">
          <dt>Total</dt>
          <dd data-testid="cart-total">{formatMoney(total_minor, currency)}</dd>
        </div>
      </dl>

      <form
        className="form"
        onSubmit={(event) => {
          event.preventDefault();
          if (checkout.isPending) return;
          checkout.mutate(intent.begin(scenario), {
            onSuccess: () => intent.settle(),
            onError: (failure) => intent.settle(failure),
          });
        }}
      >
        <p className="muted">Payments are simulated. No real payment is taken.</p>
        <label className="field">
          <span>Payment scenario</span>
          <select
            value={scenario}
            onChange={(event) => setScenario(event.target.value as PaymentScenario)}
            disabled={checkout.isPending}
          >
            <option value="success">Success (simulated)</option>
            <option value="decline">Decline (simulated)</option>
          </select>
        </label>
        <button type="submit" className="button" disabled={checkout.isPending}>
          Place order
        </button>
        <div role="status" className="feedback">
          {checkout.isPending ? "Placing your order…" : null}
        </div>
      </form>

      {error instanceof PaymentDeclinedError && (
        <div role="alert" className="notice notice--error" data-testid="payment-declined">
          <p>Payment was declined (simulated). No order was created and your cart is unchanged.</p>
          <p className="muted">
            {error.correlationId ? `Reference: ${error.correlationId}` : null}
          </p>
        </div>
      )}
      {error && !(error instanceof PaymentDeclinedError) && (
        <>
          <ErrorNotice error={error} />
          {error instanceof ApiError && error.outcomeUnknown && (
            <p className="muted">
              We couldn't confirm whether the order was placed. Place the order again to safely
              retry: the same request key is reused, so it will not be duplicated.
            </p>
          )}
        </>
      )}
    </>
  );
}
