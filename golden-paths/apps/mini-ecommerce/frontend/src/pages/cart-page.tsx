import { Link } from "react-router";

import { EmptyState, ErrorNotice, Loading } from "../components/common";
import { maxQuantity, useCart, useRemoveCartItem, useSetCartItem } from "../hooks/queries";
import { formatMoney } from "../lib/money";

export function CartPage() {
  const cart = useCart();
  const setItem = useSetCartItem();
  const removeItem = useRemoveCartItem();
  const busy = setItem.isPending || removeItem.isPending;

  if (cart.isPending) return <Loading label="Loading cart" />;
  if (cart.isError) return <ErrorNotice error={cart.error} onRetry={() => void cart.refetch()} />;

  const { items, subtotal_minor, total_minor, currency } = cart.data;
  if (items.length === 0) {
    return (
      <>
        <h1>Cart</h1>
        <EmptyState title="Your cart is empty">
          <Link to="/">Browse the catalog</Link>
        </EmptyState>
      </>
    );
  }

  return (
    <>
      <h1>Cart</h1>
      <table className="table">
        <caption className="visually-hidden">Items in your cart</caption>
        <thead>
          <tr>
            <th scope="col">Product</th>
            <th scope="col">Price</th>
            <th scope="col">Quantity</th>
            <th scope="col">Line total</th>
            <th scope="col">
              <span className="visually-hidden">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.product_id} data-testid="cart-item">
              <th scope="row">
                <Link to={`/products/${encodeURIComponent(item.product_id)}`}>{item.name}</Link>
              </th>
              <td>{formatMoney(item.unit_price_minor, currency)}</td>
              <td>
                <div className="stepper" role="group" aria-label={`Quantity for ${item.name}`}>
                  <button
                    type="button"
                    className="button button--quiet"
                    aria-label={`Decrease quantity of ${item.name}`}
                    disabled={busy || item.quantity <= 1}
                    onClick={() =>
                      setItem.mutate({ productId: item.product_id, quantity: item.quantity - 1 })
                    }
                  >
                    −
                  </button>
                  <output aria-label={`Quantity of ${item.name}`}>{item.quantity}</output>
                  <button
                    type="button"
                    className="button button--quiet"
                    aria-label={`Increase quantity of ${item.name}`}
                    disabled={busy || item.quantity >= maxQuantity(item.stock_qty)}
                    onClick={() =>
                      setItem.mutate({ productId: item.product_id, quantity: item.quantity + 1 })
                    }
                  >
                    +
                  </button>
                </div>
              </td>
              <td>{formatMoney(item.line_total_minor, currency)}</td>
              <td>
                <button
                  type="button"
                  className="button button--quiet"
                  aria-label={`Remove ${item.name}`}
                  disabled={busy}
                  onClick={() => removeItem.mutate(item.product_id)}
                >
                  Remove
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {(setItem.error || removeItem.error) && (
        <ErrorNotice error={setItem.error ?? removeItem.error} />
      )}
      <dl className="totals">
        <div>
          <dt>Subtotal</dt>
          <dd>{formatMoney(subtotal_minor, currency)}</dd>
        </div>
        <div className="totals__total">
          <dt>Total</dt>
          <dd data-testid="cart-total">{formatMoney(total_minor, currency)}</dd>
        </div>
      </dl>
      <Link to="/checkout" className="button">
        Checkout
      </Link>
    </>
  );
}
