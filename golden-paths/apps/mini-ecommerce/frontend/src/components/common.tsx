import type { ReactNode } from "react";

import type { OrderStatus } from "../api/contract";
import { describeError } from "../lib/describe-error";

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <p role="status" className="muted">
      {label}…
    </p>
  );
}

export function ErrorNotice({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { message, reference } = describeError(error);
  return (
    <div role="alert" className="notice notice--error">
      <p>{message}</p>
      {reference && <p className="muted">Reference: {reference}</p>}
      {onRetry && (
        <button type="button" className="button button--quiet" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <section className="empty">
      <h2>{title}</h2>
      {children}
    </section>
  );
}

export function StatusBadge({ status }: { status: OrderStatus }) {
  return (
    <span className={`status status--${status.toLowerCase()}`} data-testid="order-status">
      {status}
    </span>
  );
}

export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? iso
    : date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}
