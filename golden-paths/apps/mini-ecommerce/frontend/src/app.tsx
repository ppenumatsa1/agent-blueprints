import { QueryCache, MutationCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import { Link, Route, Routes } from "react-router";

import { ApiError, type ApiClient } from "./api/client";
import type { AuthClient } from "./auth/auth-client";
import { AuthProvider, useAuth } from "./auth/auth-context";
import { Layout } from "./components/layout";
import { AdminOrderPage } from "./pages/admin-order-page";
import { AdminPage } from "./pages/admin-page";
import { CartPage } from "./pages/cart-page";
import { CatalogPage } from "./pages/catalog-page";
import { CheckoutPage } from "./pages/checkout-page";
import { NotificationsPage } from "./pages/notifications-page";
import { OrderPage } from "./pages/order-page";
import { OrdersPage } from "./pages/orders-page";
import { ProductPage } from "./pages/product-page";
import { SignInPage } from "./pages/sign-in-page";
import { ServicesProvider } from "./services";

export interface AppProps {
  authClient: AuthClient;
  apiClient: ApiClient;
  pollIntervalMs?: number;
  /** Retries transient (network/5xx) query failures; disabled in tests. */
  retryTransient?: boolean;
}

function createQueryClient(onUnauthorized: () => void, retryTransient: boolean) {
  const handle = (error: unknown) => {
    if (error instanceof ApiError && error.status === 401) onUnauthorized();
  };
  return new QueryClient({
    queryCache: new QueryCache({ onError: handle }),
    mutationCache: new MutationCache({ onError: handle }),
    defaultOptions: {
      queries: {
        retry: (count, error) =>
          retryTransient && error instanceof ApiError && error.outcomeUnknown && count < 2,
      },
    },
  });
}

function NotFoundPage() {
  return (
    <section className="empty">
      <h1>Page not found</h1>
      <Link to="/">Back to catalog</Link>
    </section>
  );
}

function SignedInApp({ apiClient, pollIntervalMs, retryTransient }: Omit<AppProps, "authClient">) {
  const { expireSession } = useAuth();
  // Created per signed-in session so cached data never outlives sign-out or token expiry.
  const [queryClient] = useState(() => createQueryClient(expireSession, retryTransient ?? true));
  return (
    <QueryClientProvider client={queryClient}>
      <ServicesProvider api={apiClient} pollIntervalMs={pollIntervalMs ?? 15000}>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<CatalogPage />} />
            <Route path="products/:id" element={<ProductPage />} />
            <Route path="cart" element={<CartPage />} />
            <Route path="checkout" element={<CheckoutPage />} />
            <Route path="orders" element={<OrdersPage />} />
            <Route path="orders/:id" element={<OrderPage />} />
            <Route path="notifications" element={<NotificationsPage />} />
            <Route path="admin" element={<AdminPage />} />
            <Route path="admin/orders/:id" element={<AdminOrderPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </ServicesProvider>
    </QueryClientProvider>
  );
}

function AuthGate(props: Omit<AppProps, "authClient">) {
  const { state } = useAuth();
  switch (state.status) {
    case "loading":
      return (
        <p role="status" className="page muted">
          Signing you in…
        </p>
      );
    case "error":
      return (
        <p role="alert" className="page notice notice--error">
          Sign-in could not be started. Reload the page to try again.
        </p>
      );
    case "signed-out":
      return <SignInPage expired={state.expired} />;
    case "signed-in":
      return <SignedInApp key={state.account.id} {...props} />;
  }
}

/** Render inside a router. Authentication and API access are injected as small interfaces. */
export function App({ authClient, ...rest }: AppProps) {
  return (
    <AuthProvider client={authClient}>
      <AuthGate {...rest} />
    </AuthProvider>
  );
}
