import { useId, useState } from "react";
import { Link } from "react-router";

import type { Product } from "../api/contract";
import { EmptyState, ErrorNotice, Loading } from "../components/common";
import { ProductImage } from "../components/product-image";
import { maxQuantity, useAddToCart, useCart, useProducts } from "../hooks/queries";
import { formatMoney } from "../lib/money";

export function availability(stock: number): string {
  if (stock <= 0) return "Out of stock";
  if (stock <= 5) return `Only ${stock} left`;
  return `${stock} available`;
}

function ProductCard({ product }: { product: Product }) {
  const nameId = useId();
  const cart = useCart();
  const { add, isPending, error } = useAddToCart();
  const [added, setAdded] = useState(false);
  const inCart = cart.data?.items.find((item) => item.product_id === product.id)?.quantity ?? 0;
  const limit = maxQuantity(product.stock_qty);
  const canAdd = inCart < limit && !isPending;

  return (
    <article className="card" data-testid="product-card">
      <Link
        to={`/products/${encodeURIComponent(product.id)}`}
        className="card__image"
        tabIndex={-1}
        aria-hidden="true"
      >
        <ProductImage product={product} />
      </Link>
      <h2 id={nameId} className="card__title">
        <Link to={`/products/${encodeURIComponent(product.id)}`}>{product.name}</Link>
      </h2>
      <p className="price">{formatMoney(product.price_minor, product.currency)}</p>
      <p className={product.stock_qty > 0 ? "muted" : "muted muted--warn"}>
        {availability(product.stock_qty)}
      </p>
      <button
        type="button"
        className="button"
        aria-describedby={nameId}
        disabled={!canAdd}
        onClick={() => {
          setAdded(false);
          void add(product, 1).then(
            () => setAdded(true),
            () => undefined,
          );
        }}
      >
        Add to cart
      </button>
      <div role="status" className="feedback">
        {added && !error ? "Added to cart." : null}
      </div>
      {error && <ErrorNotice error={error} />}
    </article>
  );
}

export function CatalogPage() {
  const products = useProducts();
  const [query, setQuery] = useState("");
  const needle = query.trim().toLowerCase();
  const visible = (products.data ?? []).filter(
    (product) =>
      !needle ||
      product.name.toLowerCase().includes(needle) ||
      product.description.toLowerCase().includes(needle),
  );

  return (
    <>
      <div className="page-head">
        <h1>Catalog</h1>
        <label className="field field--inline">
          <span>Search products</span>
          <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} />
        </label>
      </div>
      {products.isPending && <Loading label="Loading products" />}
      {products.isError && (
        <ErrorNotice error={products.error} onRetry={() => void products.refetch()} />
      )}
      {products.data && visible.length === 0 && (
        <EmptyState title={needle ? "No products match your search" : "No products available"} />
      )}
      {visible.length > 0 && (
        <div className="grid">
          {visible.map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
      )}
    </>
  );
}
