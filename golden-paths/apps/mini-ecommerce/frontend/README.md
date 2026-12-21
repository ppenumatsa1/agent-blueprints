# Mini E-commerce frontend

React + TypeScript single-page app for the Mini E-commerce POC: organizational sign-in, catalog and
product detail, cart, simulated checkout, order history/detail/status, and persistent in-app
notifications. It is independently buildable and talks to the backend only through
[`src/api/client.ts`](src/api/client.ts) (`/api/v1`, bearer token, contract in the backend's
`API-CONTRACT.md`).

## Commands

Run from this directory (Node 22+).

```sh
npm ci                # install from package-lock.json
npm run lint          # eslint
npm run format:check  # prettier
npm run typecheck     # tsc --noEmit (strict)
npm test              # vitest + Testing Library (jsdom)
npm run build         # typecheck + production bundle in dist/
npm run dev           # Vite dev server; proxies /api to http://127.0.0.1:8000
npm run dev:mock      # dev server with an in-memory API and mock sign-in (development only)
```

`dev:mock` runs `src/dev/*`, a local fixture that follows the backend's semantics. It carries no
identity or token, is enabled only by `vite --mode mock` in development, and is excluded from
production bundles.

## Configuration

### Build-time (public values only; Docker build args or `.env`)

| Variable                   | Purpose                                                          |
| -------------------------- | ---------------------------------------------------------------- |
| `VITE_ENTRA_SPA_CLIENT_ID` | SPA app registration (client) ID (GUID)                          |
| `VITE_ENTRA_API_SCOPE`     | Delegated API scope, e.g. `api://<api-app-id>/access_as_user`    |
| `VITE_ENTRA_TENANT_ID`     | Optional Entra tenant GUID; unset uses `organizations` authority |
| `VITE_API_BASE_URL`        | Optional; default `/api/v1` (same origin through the proxy)      |
| `VITE_POLL_INTERVAL_MS`    | Optional; notification/order refresh interval, default `15000`   |

### Container runtime (`nginx.conf`, set on the Container App)

| Variable              | Purpose                                                                  |
| --------------------- | ------------------------------------------------------------------------ |
| `API_UPSTREAM_SCHEME` | `http` or `https` for the backend upstream; default `http`               |
| `API_UPSTREAM_HOST`   | Backend host[:port], e.g. the API Container App FQDN; default `api:8000` |

nginx proxies `/api/` to `API_UPSTREAM_SCHEME://API_UPSTREAM_HOST` and verifies upstream TLS, so the
browser makes same-origin calls and no CORS is required. The upstream host must resolve when the
container starts, otherwise nginx exits (`host not found in upstream`). `GET /healthz` is answered by
nginx itself, and the bundled product images are served from `/products/<name>.svg` (see
[Product images](#product-images)).

### Entra requirements

- SPA app registration (platform **Single-page application**, authorization code + PKCE) that
  allows accounts in any organizational directory.
- Redirect URI = the frontend origin exactly (`https://<frontend-host>/`); MSAL also uses it as the
  post-logout redirect. Register `http://localhost:<port>` only for local development.
- The API registration exposes the delegated scope `access_as_user`; the SPA is granted it
  (consent or pre-authorization). The access token's audience and `scp` are validated by the API.
- The Admin app role is assigned to the owner on the API's enterprise application; the UI shows the
  `Admin` link only when `GET /me` reports the role, and the API enforces it regardless.

Sign-in uses MSAL redirect against `https://login.microsoftonline.com/organizations` by default.
Set `VITE_ENTRA_TENANT_ID` at build time to direct sign-in to a specific organizational directory,
for example when a guest must authenticate in the resource tenant. This does not change the
multitenant registration or the API's audience, scope, tenant, or role validation. Authentication
and authorization are enforced by the API. The browser never holds a credential beyond MSAL's
session-scoped token cache.

## Integration points

- Entra: as above.
- Ingress/proxy: `/api/` reaches the backend; the frontend origin is the only browser origin.
- Backend: `GET /me`, products (each `image_url` is a same-origin `/products/<file>.svg` path that
  is not a backend call), cart, checkout with `Idempotency-Key`, orders, notifications, and for
  Admin `GET /admin/orders`, `GET /admin/orders/{id}`, `GET /admin/inventory`,
  `PATCH /admin/products/{id}/inventory`, exactly as in the backend contract.
- Product images: static assets owned by this app (see below). No Blob Storage, private endpoint or
  token is involved.

## UI behavior worth knowing

- Totals always come from the server; the browser never sends prices.
- Each checkout attempt uses a fresh UUID `Idempotency-Key`. It is kept only while the outcome is
  unknown (network error/5xx) so a retry replays the original result; a new scenario or any
  definitive answer starts a new key.
- The contract has no mark-read operation, so the notification badge tracks "seen" per browser and
  account in `localStorage`; notification content itself is always the server's.
- Orders in progress and notifications refresh by polling; there is no push channel.
- Admin (F7 only): the `Admin` link opens `/admin` with orders, payment attempts (including
  declines, which have no order) and an inventory form that sets an absolute stock quantity with a
  required reason; `/admin/orders/<id>` shows an order's detail. Catalog data is refetched after a
  save. There is no other admin functionality.

## Product images

Product images are 20 original, synthetic SVGs bundled with the app in
[`public/products/`](public/products): `demo-001.svg` to `demo-020.svg`, in the backend catalog
order. Vite copies them into `dist/products/`, so nginx serves them from the frontend origin at
`/products/demo-001.svg` to `/products/demo-020.svg`: public (no bearer token), `image/svg+xml`,
cached for an hour, and `404` (never the SPA shell) for an unknown name. The API's `image_url` is
that same path (`/products/<image_filename>`) and the UI renders it directly in an `<img>`.

- Only `/products/<lowercase-name>.svg` is rendered; any other `image_url` shows a "No image"
  placeholder, and a file that fails to load shows "Image unavailable".
- There is no Blob Storage, private networking, authenticated image request or object URL.
- To add an image, add the SVG here and reference its file name from the backend product record.
  The SVGs are plain shapes with no script, style, link or external reference;
  `tests/product-assets.test.ts` enforces that.

## Acceptance selectors

Buttons: `Sign in`, `Sign out`, `Add to cart`, `Place order`, `Save stock`. Links: `Catalog`, `Cart`,
`My orders`, `Notifications`, `Checkout`, `Admin`. Select: `Payment scenario` (`success` | `decline`).
Admin inputs (scope by row): `Stock quantity`, `Reason`. Test IDs: `product-card`, `product-image`
(only on a loaded `<img>` whose `src` is the API `image_url`; its `alt` is the product name),
`cart-item`, `cart-total`, `order-confirmation`, `order-id`, `payment-declined`, `order-row`,
`order-status`, `status-history`, `notification` (with `data-order-id`), `signed-in-user`,
`admin-order-row`, `payment-attempt-row` (with `data-outcome`), `inventory-row` (with
`data-product-id`, `data-sku`), `inventory-stock`.
