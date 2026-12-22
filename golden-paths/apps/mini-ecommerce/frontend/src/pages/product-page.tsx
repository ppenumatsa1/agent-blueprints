import { useState } from "react";
import { Link, useParams } from "react-router";

import { ApiError } from "../api/client";
import { EmptyState, ErrorNotice, Loading } from "../components/common";
import { ProductImage } from "../components/product-image";
import { maxQuantity, useAddToCart, useCart, useProduct } from "../hooks/queries";
import { formatMoney } from "../lib/money";
import { availability } from "./catalog-page";

export function ProductPage() {
  const { id = "" } = useParams();
  const product = useProduct(id);
  const cart = useCart();
  const { add, isPending, error } = useAddToCart();
  const [quantityText, setQuantityText] = useState("1");
  const [added, setAdded] = useState(false);

  if (product.isPending) return <Loading label="Loading product" />;
  if (product.isError) {
    if (product.error instanceof ApiError && product.error.status === 404) {
      return (
        <EmptyState title="Product not found">
          <Link to="/">Back to catalog</Link>
        </EmptyState>
      );
    }
    return <ErrorNotice error={product.error} onRetry={() => void product.refetch()} />;
  }

  const item = product.data;
  const inCart = cart.data?.items.find((entry) => entry.product_id === item.id)?.quantity ?? 0;
  const room = maxQuantity(item.stock_qty) - inCart;
  const selected = Math.min(Math.max(Math.trunc(Number(quantityText)) || 1, 1), Math.max(room, 1));

  return (
    <article className="detail">
      <Link to="/">← Back to catalog</Link>
      <div className="detail__layout">
        <ProductImage product={item} />
        <div>
          <h1>{item.name}</h1>
          <p className="muted">SKU {item.sku}</p>
          <p className="price price--large">{formatMoney(item.price_minor, item.currency)}</p>
          <p className={item.stock_qty > 0 ? "muted" : "muted muted--warn"}>
            {availability(item.stock_qty)}
          </p>
          <p>{item.description}</p>
          {inCart > 0 && <p className="muted">{inCart} already in your cart.</p>}
          <label className="field field--inline">
            <span>Quantity</span>
            <input
              type="number"
              min={1}
              max={Math.max(room, 1)}
              value={quantityText}
              disabled={room <= 0}
              onChange={(event) => setQuantityText(event.target.value)}
              onBlur={() => setQuantityText(String(selected))}
            />
          </label>
          <button
            type="button"
            className="button"
            disabled={room <= 0 || isPending}
            onClick={() => {
              setAdded(false);
              void add(item, selected).then(
                () => setAdded(true),
                () => undefined,
              );
            }}
          >
            Add to cart
          </button>
          <div role="status" className="feedback">
            {added && !error ? (
              <>
                Added to cart. <Link to="/cart">View cart</Link>
              </>
            ) : null}
          </div>
          {error && <ErrorNotice error={error} />}
        </div>
      </div>
    </article>
  );
}
