# Mini E-commerce acceptance preparation

## Scope and authorization

This workstream implements the isolated fulfillment policy and prepares tests
for the approved POC. Its verified starting HEAD/origin/main is
`2563c14256e0e8f61fd7b5ca9623d70e2dcedffd`; local `main` was older.
Changes are confined to `jobs` and `verification`. Backend schema/migrations,
frontend, infrastructure, shared CI and Factory documentation are not modified.
No Azure operations, credentials acquisition, live sign-ins, commits, pushes,
PRs or merges are authorized for this workstream.

The attachment's initially-draft wording does not authorize cloud changes;
the coordinating assignment authorizes these local changes only.
The [POC policy](../../../../factory/maturity/poc.yaml) remains the selected
authority. CI/deployment/smoke/identity/evidence operations belong to the
coordinating owner and are **unverified**, not waived. AI evaluations are not
applicable to this conventional app; Prototype-only formal readiness,
independent-verifier and comprehensive fault-injection gates are not selected.

## Coverage and integration contract

[acceptance-matrix.json](acceptance-matrix.json) maps every F1-F9 and N1-N8
requirement to actors, expectations, automation/evidence and its current status.
Every deployed requirement is initially `unverified`; a passing local fixture
must not promote it to `passed`.

[The worker contract](../jobs/README.md#backend-integration-contract) has one
backend-owned transactional adapter and no schema/migration path of its own.
The backend owns payment eligibility, conditional update/locking, uniqueness,
recipient binding and commit/rollback. The worker owns UTC interval bucketing,
the one-state transition policy, limits and privacy-safe outcome logging.
Its in-memory tests are isolated fixtures, not PostgreSQL acceptance.

Prepared Playwright cases in [deployed/acceptance.spec.mjs](deployed/acceptance.spec.mjs):

| Cases | Automated intent | Additional evidence still required |
|---|---|---|
| F1-F5, N6 | UI catalog/cart add/update/remove and successful checkout, same-browser same-key replay/conflict, UI decline and decline replay, invalid and overstock rejection; exact server money and stock comparisons | Authoritative payment/order/inventory counts; actual deployed execution |
| F6, N2 | Genuine isolated Alice/Bob sessions; mutual order/list/notification isolation; every Admin route denied with no stock/order effect | Real account availability/sign-ins; server validation and accepted/denied access observations |
| F6, N2 | Charlie Customer access and Admin denial | Owner-designated existing user; private object-ID binding and genuine sign-in remain required; do not create or substitute an account |
| F7 | Genuine Admin uses the UI to inspect a listed order and declined attempt, opens order detail, submits a stock change with reason, and checks refreshed catalog stock; separate authoritative API readbacks confirm the product and quantity | Confirmed successful-order and F3 decline fixtures; app-specific role assignment and authorized Admin sign-in |
| F8-F9 | Actual schedule observed through bounded polling; full ordered history, one event/notification per state, distinct tick buckets, terminal stability, genuine sign-out/sign-in and persistent UI notification | Deployed job run IDs/time and job identity, active same-tick rerun/no-duplicate evidence, failed/unpaid DB exclusions |
| N1, N2, N7 | Deployed entry, DB readiness and unchanged protected-boundary denials; all 20 API image URLs resolve to frontend-origin SVG assets; tokenless GET checks responses, missing-asset 404, and rendered catalog image | Actual deployment/revision and live execution; static-image verification remains unrun until deployment |

Collection responses are bare arrays. `/admin/orders` is `{orders, attempts}`.
Checkout success is HTTP 201 with `payment_id`, `order_id`, `status`,
`total_minor`, `currency`, `payment_outcome`; decline is typed HTTP 402.
Products return root-relative `image_url` values `/products/demo-001.svg`
through `/products/demo-020.svg`. These synthetic static assets are served from
the frontend origin without an auth token; catalog and business API calls
remain authenticated. There is no backend image endpoint or Blob dependency.
Order-detail binding uses `id` and `history` with
`from_status`, `to_status`, `occurred_at`; notifications require `order_id`
and `event_key`. `GET /me` returns `{id,roles}` and is checked against Customer
or Customer/Admin for the genuine signed-in actor. Backend owner confirmed these
exact shapes in `backend/API-CONTRACT.md`; success/decline replay also verifies
the original payment ID/outcome and `X-Idempotent-Replay: true`.

The browser binding is centralized in [browser-client.mjs](browser-client.mjs).
Frontend owner confirmed accessible buttons `Sign in`, `Sign out`, `Add to cart`,
`Place order`; links `Catalog`, `Cart`, `Checkout`, `My orders`, `Notifications`; select
label `Payment scenario` with `success` and `decline` values; and test IDs
`product-card`, `cart-item`, `cart-total`, `order-confirmation`, `notification`.
Cart rows expose `Increase quantity of <name>` and `Remove <name>` buttons.
Admin navigation uses `Admin` and `Back to admin` links; orders, declined
attempts, inventory rows and stock use frontend-confirmed `admin-order-row`,
`payment-attempt-row`, `inventory-row`, and `inventory-stock` test IDs.
An inventory row's `Stock quantity`, `Reason` and `Save stock` controls
submit one UI write; a failed/ambiguous response requires reconciliation and
never triggers an automatic resend. The test verifies product identity and
absolute stock from both Admin inventory and customer catalog API readbacks,
as well as visible Admin and catalog state.
Notification rows bind `data-order-id` to the order; the UUID is not visible
text, and the actual `View order` link points to `/orders/<id>`.
The suite navigates Cart -> Checkout before accessing its payment form.
Discovery/syntax success does not prove that the rendered UI matches.

## Local checks

Python 3.12.10 and Node 22.24.0 were used locally. The job policy core adds no
third-party dependencies; its CLI uses the backend's existing locked runtime.
Playwright 1.57.0 and its transitive dependencies are
pinned in `package-lock.json`; the Python fixture uses only the standard library.

From `golden-paths\apps\mini-ecommerce`:

```powershell
$env:PYTHONPATH = (Resolve-Path .\jobs).Path
python -m unittest discover -s .\jobs\tests -v
python -m ruff check .\jobs .\verification
python -m ruff check .\jobs .\verification --extend-select I,BLE,B,UP,S
python -m ruff format --check .\jobs .\verification
$env:MYPYPATH = (Resolve-Path .\backend\src).Path
python -m mypy --strict --follow-imports=silent --python-executable .\backend\.venv\Scripts\python.exe .\jobs\fulfillment
Set-Location -LiteralPath .\verification
npm ci --ignore-scripts --no-audit --no-fund
npm test
npm run test:list
npm audit --audit-level=high
```

Workstream-specific local results from the isolated fulfillment/acceptance
checkout are recorded in [local-results.json](local-results.json). The
coordinating integration run against the combined working tree is recorded in
[acceptance-results.md](acceptance-results.md) and [evidence.json](evidence.json);
the two records describe different source states and are not interchangeable.
Ruff/mypy apply to the Python worker/CLI against the actual backend adapter;
an import/wiring smoke used the real backend module with an injected fixture
repository and made no DB/cloud connection. Node syntax, assertion regressions and
Playwright discovery apply to JavaScript. No deployed browser has been launched.
Required CI secrets/SAST/resolved-dependency coverage for the integrated project
remains unverified. Local `npm audit` alone does not satisfy N5.

## Future authorized deployed run

Do not run live tests as part of this assignment. When the coordinating owner
has scoped authorization and an actual deployment:

1. Retain the tested source revision and deployed image/revision, API/OpenAPI
   binding, environment, actor aliases, declared expectations and evidence
   location outside public Git. Confirm synthetic stock and no competing
   stock-changing acceptance run; this suite executes serially.
2. Set `MINI_ECOMMERCE_LIVE_ACCEPTANCE=approved` and
   `MINI_ECOMMERCE_BASE_URL` to the explicitly authorized HTTPS frontend origin.
   If API ingress differs, also set `MINI_ECOMMERCE_API_ORIGIN`.
   This flag is a guardrail, not a grant of authorization.
3. Use private approved configuration for `MINI_ECOMMERCE_TENANT_ID`,
   `MINI_ECOMMERCE_API_AUDIENCE`, `MINI_ECOMMERCE_API_SCOPE` (normal app delegated
   scope name), and `MINI_ECOMMERCE_ALICE_OBJECT_ID`,
   `MINI_ECOMMERCE_BOB_OBJECT_ID`, `MINI_ECOMMERCE_CHARLIE_OBJECT_ID`,
   and `MINI_ECOMMERCE_PPNUMATSA_OBJECT_ID` for the current run.
   Bind each variable to the designated existing user only; `ppenumatsa` must
   receive the application-specific `Admin` role.
   Dana is intentionally disabled and excluded from this POC, not deferred or
   a blocker. No Dana configuration, sign-in or account enablement is required;
   never change or replace her account.
   Never invent UPNs/object IDs, seed credentials or check private mappings in.
4. Install the browser with `npx playwright install chromium` only when needed.
   Run `npm run test:deployed` only after Alice, Bob, Charlie and the owner
   Admin's private object-ID bindings and genuine sign-ins are ready.
   All F1-F9/N1-N8 coverage remains selected for those active actors.
5. Each isolated context opens the application's normal Entra sign-in; the
   actual person completes sign-in/MFA. There is no password entry script,
   saved storage state, token file, workload impersonation, owner-as-customer
   substitution, role injection or single-tenant test-client preauthorization.
   Capture only that browser's native app API request. Principal preflight
   binds its existing delegated token to the private expected identity, tenant,
   audience, scope and role; the backend still performs real token validation.
   Token and native headers stay in process memory and are sent only to that
   configured API origin, with redirects disabled. Never log/export them.
6. Fulfillment defaults to 60 seconds; `MINI_ECOMMERCE_TICK_SECONDS` binds the
   observed deployed schedule for assertions (bounded to 120 seconds for this
   accelerated POC test). Read-only polling waits up to five intervals plus
   30 seconds; it never creates a tick endpoint or advances orders itself.
7. Tests write each request once; retries are disabled. The explicit F5 replay
   happens only after a confirmed original response. On timeout/5xx, stop the
   affected case and reconcile original key/order/payment/effect counts.
   Do not mint a replacement key or blindly rerun the suite. Inventory/order
   writes and the Admin +1 stock adjustment are deliberate synthetic acceptance
   effects and are not auto-deleted or automatically rolled back.
8. Keep reports private (`test-results` is ignored); traces, screenshots, HAR,
   video and storage-state recording are off to avoid identity/token leakage.
   Record sanitized case-level outcomes and readbacks, not raw bodies or headers.

## Evidence checklist and current gaps

- **F2-F5/F8:** backend owner reads authoritative order/payment counts, stock
  before/after, transition uniqueness and recipient notification uniqueness
  using the same tested order/key. Denials must leave protected effects unchanged.
  API list length alone does not prove one persisted payment or one stock write.
- **F6/N2:** real Alice/Bob/Charlie sign-ins and role/ownership denials
  remain unrun.
  `ppenumatsa` must be the explicitly assigned app Admin, not a
  substituted principal. No second-tenant
  onboarding test is selected, but ownership must remain tenant/object bound.
- **N1/N3:** infrastructure owner supplies actual image/ACA revisions, DB
  connection health, one migration result per release, distinct runtime,
  migration and job managed identities, least-privilege grants and scheduled
  execution records. These are not established by this worker or browser suite.
- **N4:** inspect exported checkout/job trace correlation, representative
  structured outcomes and absence of secrets/sensitive data. Local logging
  verifies only the worker's emitted fields, not export or end-to-end correlation.
- **N5:** coordinating CI owner covers the actual new worker, verification and
  dependency lock in existing quality/secrets/SAST/dependency jobs and evaluates
  blocking thresholds on the exact candidate. No scanner waiver or bypass.
- **N7:** enumerate all twenty root-relative SVG paths through the authenticated
  catalog, then fetch each without a token from the frontend HTTPS origin.
  Require 200, `image/svg+xml`, `nosniff`, one-hour cache/Expires headers and a
  self-contained SVG under 4 KB. An unknown asset must return 404 rather than
  the SPA shell; an ordinary HTTP error document is allowed. Check the first
  catalog image has the declared `src` and positive `naturalWidth`. Do not call
  a backend image route or count a placeholder as an image. This is unverified
  until run against the actual deployment.
- **N8:** the image/network follow-up updates the integrated documentation and
  Factory checklist/history; rerun the existing structural validator on that
  candidate. The earlier structural result applies only to its earlier source.
  Structural success does not establish application, deployment, or live
  acceptance.

Local implementation/preparation may be complete while these required live
outcomes remain unverified. No full POC acceptance claim is made here.
