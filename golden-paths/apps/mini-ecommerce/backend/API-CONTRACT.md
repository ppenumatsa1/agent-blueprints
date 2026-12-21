# Mini E-commerce backend contract

Version 1, JSON, base `/api/v1`. Money is integer USD minor units. All `/api/v1`
business routes, including the catalog, require an Entra delegated bearer access token
(`scp=access_as_user`). Only the synthetic product image files are public: they are
static frontend assets, not API resources. Identity is validated `(tid, oid)`, never an email or body field. Admin requires
the signed `Admin` role in the configured administrative tenant. Customer
onboarding accepts organizational tenants, excluding consumer accounts.

## Shapes

UUID identifiers are strings; timestamps are UTC ISO 8601 strings.

- `Product`: `{id,sku,name,description,price_minor,currency,stock_qty,image_url,active}`.
  `image_url` is the same-origin static path `/products/demo-001.svg` through
  `/products/demo-020.svg` (`/products/<image_filename>`, lowercase `.svg` only). The
  frontend bundles and serves those files publicly, so a plain `<img src>` works without a token.
- `CartItem`: `{product_id,name,quantity,unit_price_minor,line_total_minor,stock_qty}`.
- `Cart`: `{items:CartItem[],subtotal_minor,total_minor,currency}`.
- `OrderItem`: `{product_id,name,quantity,unit_price_minor,line_total_minor}`.
- `StatusEvent`: `{from_status:null|Status,to_status:Status,occurred_at}`.
- `Status`: `"Accepted"|"Processing"|"Scheduled"|"Delivered"`.
- `Order`: `{id,status,total_minor,currency,created_at,updated_at,items:OrderItem[],history:StatusEvent[]}`.
- `CheckoutSuccess`: `{payment_id,order_id,status:"Accepted",total_minor,currency,payment_outcome:"success"}`.
- `Error`: `{code,message,correlation_id}`.
- `PaymentDeclined`: Error plus `{payment_id,total_minor,currency,payment_outcome:"decline"}`.
- `PaymentAttempt`: `{id,order_id:null|UUID,outcome:"success"|"decline",scenario:"success"|"decline",total_minor,currency,created_at}`.
- `Notification`: `{id,order_id,event_key,message,read_at:null|timestamp,created_at}`.
- `InventoryAdjustment`: `{product_id,quantity,reason,created_at}`.

## Operations

| Method and path (relative to base) | Input | Success |
|---|---|---|
| `GET /me` | bearer | `{id,roles:["Customer"] or ["Customer","Admin"]}` |
| `GET /products` | bearer | `Product[]` |
| `GET /products/{id}` | bearer | `Product` |
| `GET /cart` | bearer | `Cart` |
| `PUT /cart/items/{product_id}` | `{quantity: integer 1..100}` | `Cart` |
| `DELETE /cart/items/{product_id}` | no body | `Cart` |
| `POST /checkout` | `{payment_scenario:"success"|"decline"}`, `Idempotency-Key` 1..128 characters | `201 CheckoutSuccess`; `402 PaymentDeclined` |
| `GET /orders` | bearer | `Order[]` (newest first) |
| `GET /orders/{id}` | bearer | own `Order`, otherwise 404 |
| `GET /notifications` | bearer | own `Notification[]` (newest first) |
| `GET /admin/orders` | Admin | `{orders:Order[],attempts:PaymentAttempt[]}` |
| `GET /admin/orders/{id}` | Admin | `Order` |
| `GET /admin/inventory` | Admin | `Product[]` (including inactive) |
| `PATCH /admin/products/{id}/inventory` | `{quantity: integer 0..1000000,reason: string 1..500}` | `Product` |

`GET /health/live` is public liveness; `GET /health/ready` tests database connectivity.
Responses carry `X-Correlation-ID`. Errors use Error, including validation 422,
missing/invalid token 401, missing scope/role 403, not-found/foreign-owner 404,
stock/empty-cart/mixed-currency/conflicting-key 409, and unavailable dependencies 503.
Request objects reject unknown properties (including browser-supplied prices).

## Replay semantics

The idempotency key is scoped to the validated local user. Same key and same
payment scenario replays the original success/decline and original HTTP status,
with `X-Idempotent-Replay: true`; replay does not inspect or consume a newly
populated cart. A different payment scenario with that key is 409.
The first request snapshots and fingerprints the cart, computed prices and
scenario atomically. Cart edits after a result do not change that result: a new
checkout requires a new key. Success clears the cart; decline leaves it intact.
Decline creates a durable payment attempt but no order, event, notification or
stock effect. Invalid/stock-conflict checkouts have no persisted payment attempt.

## Fulfillment and database ownership

No public tick endpoint. The separately owned job calls the backend repository
directly with the job's managed database identity. It advances each eligible paid order one
state per invocation, at configurable `FULFILLMENT_INTERVAL_SECONDS` (default 60).
Each transition and its notification share a database transaction and unique
business event key. Backend owns Alembic migrations and SQLAlchemy models.
Use `mini_ecommerce.fulfillment.repository_from_environment()` as a context manager
yielding the matching `FulfillmentRepository`. It requires only database/managed
identity configuration, not API Entra audience/tenant settings.
The scheduled job is the sole orchestration caller; it owns `python -m fulfillment`,
clock/batch configuration and scheduling. There is no backend `fulfill` command.
The adapter exposes:

```python
list_candidates(*, before: datetime, limit: int) -> Sequence[Candidate]
# Candidate(order_id: str, status: str, payment_succeeded: bool)
advance(
    *, order_id: str, expected_status: str, next_status: str,
    before: datetime, occurred_at: datetime, event_key: str, message: str,
) -> bool
```

Set `DATABASE_URL` to the job's database role, `DB_AUTH_MODE=managed_identity`
(default), and `AZURE_CLIENT_ID` to the distinct scheduled-job identity. Fresh
connections obtain tokens and enforce verify-full/system-CA PostgreSQL TLS.
`advance` rechecks paid success, expected status and strict `updated_at < before`
under an order row lock. Status/updated_at, the unique transition and stored
recipient's unique notification commit in one transaction. Replays/stale
candidates return `False`, with no effects. Event keys must be
`fulfillment:{order_id}:{next_status}`; state skipping is rejected.
`mini-ecommerce migrate` uses a distinct migration identity; API startup never
migrates. `mini-ecommerce seed` seeds twenty synthetic products only.

## Scope and evidence

Backend-only implementation from verified main
`2563c14256e0e8f61fd7b5ca9623d70e2dcedffd`, POC policy. Authorized: local source,
dependency lock, local tests/build/scans. No Azure operations, impersonation,
commits or publishing changes to Git. Frontend, infra, CI and Factory records
are coordinator-owned. Acceptance checks cover ownership/admin denials,
server totals, stock, success/decline/replay and job idempotency. Local fixtures
do not establish live Entra, managed identity or exported telemetry. The API has no image
endpoint and no Blob Storage dependency; static asset delivery is frontend-owned.
