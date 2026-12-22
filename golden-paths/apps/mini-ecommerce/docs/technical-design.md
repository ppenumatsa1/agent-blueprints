# Technical design and architecture

## Scope and choices

- **Maturity:** POC profile; requirements F1–F9 and N1–N8.
- **Stack:** React + TypeScript frontend with bundled synthetic SVGs; FastAPI + Python backend; Azure Database for PostgreSQL Flexible Server; Azure Container Apps for frontend/API and scheduled job; Microsoft Entra ID; Bicep; GitHub Actions; Application Insights/OpenTelemetry.
- **Exact versions:** Lockfiles are authoritative: React 19.3.1 and TypeScript 6.0.3; Node.js 22.22.0 minimum in CI (22.24.0 locally); Python 3.12.10 locally, with backend support `>=3.12,<3.13`; FastAPI 0.168.1; PostgreSQL 17; and the exact backend package versions below. Actual PostgreSQL 17.12/B1ms/32-GiB and runtime image readbacks are recorded in the [canonical acceptance evidence](../verification/evidence.json).
- **Alternatives:** Use the selected native managed services; Azure Container Apps is the hosting target, not a shared Factory runtime. No cache, broker, real payment provider, external messaging, or AI service.
- **Compatibility status:** Deployed backend/worker source is `fa6095a7`, frontend authority source is `8cfa880c`, and infrastructure integration is `072a09f6`. Real database-backed browser/API, managed-identity and scheduled-fulfillment behavior and all selected genuine actor cases are verified. Use the [acceptance record](../verification/acceptance-results.md) for the explicit endpoint/trace/tooling limits and the draft PR for each publication head's hosted results; earlier green source checkpoints are not later-head evidence.

## Stack and dependency versions

| Component / dependency | Technology and exact version | Manifest / lockfile / source | Rationale and compatibility evidence |
| --- | --- | --- | --- |
| Frontend | React 19.3.1; TypeScript 6.0.3; Node.js 22.22.0 minimum in CI, 22.24.0 local | `frontend/package-lock.json`, frontend package manifest, CI | Independent browser application; retained local checks and genuine Alice/Bob/Charlie Customer/Admin live journeys pass within canonical coverage limits; Alice returning-session persistence is independently observed |
| Backend runtime and API | Python 3.12.10 local (`>=3.12,<3.13` supported); FastAPI 0.168.1; Uvicorn 0.57.0 | `backend/pyproject.toml`, `backend/uv.lock` | Backend lockfile pins resolved versions; 36 fresh PostgreSQL tests and lint/format/type/build/security checks pass locally, with one Starlette test-client deprecation warning |
| Backend data and identity | SQLAlchemy 2.0.59; Alembic 1.20.1; psycopg 3.3.10; PyJWT 2.15.1; pydantic-settings 2.16.4; Azure Identity 1.27.1 | `backend/uv.lock` | Transactional PostgreSQL access, migration ownership, delegated Entra validation, and managed-identity database access; Blob dependency removed |
| Telemetry | Azure Monitor OpenTelemetry 1.8.13; OpenTelemetry API/SDK 1.45.3; FastAPI/SQLAlchemy instrumentation 0.66b3 | `backend/uv.lock` | Actual API checkout/request/dependency telemetry and worker stdout are exported; worker has no native AppInsights initialization or propagated checkout OperationId, so asynchronous linkage uses authoritative history/tick timing |
| Test and security tooling | pytest 9.2.0; httpx 0.29.0; Ruff 0.17.7; mypy 2.4.1; Bandit 1.9.4; pip-audit 2.10.1; Playwright 1.57.0 | backend and verification lockfiles | Backend and worker checks pass; 16 acceptance helper tests pass after the accessible SVG-title regression fix and six current-actor deployed cases are discovered, not run |
| Database and infrastructure | PostgreSQL 17; default `Standard_B1ms` parameter; Bicep CLI 0.49.2; ACA API `2025-07-01`; PostgreSQL API `2025-08-01` | `infra/foundation.bicep`, `infra/workloads.bicep` | Public endpoints, TLS and Entra-only database auth; default ACA-egress rules or explicit owner-approved Azure-services/operator-IP POC alternative. Provisioning is not live application acceptance |

## Architecture and interfaces

- **Frontend:** Browser UI authenticates the organizational user and sends a delegated access token to the API. It never trusts browser-supplied prices or roles.
- **Backend:** FastAPI validates issuer, signature, audience, tenant, scope, and object ID; applies customer ownership/Admin policy; owns OpenAPI, business transactions, migrations, and the data model.
- **Database:** PostgreSQL is the source of truth for users, products, carts, orders, payment attempts, inventory, status history, and notifications. Use constraints, transactions, row locks/conditional updates, and unique business-event keys.
- **Fulfillment:** Scheduled ACA job uses a distinct managed identity and backend-owned repository contract; no public tick endpoint and no job-owned migrations.
- **Product images:** The frontend bundles `/products/demo-001.svg` through `/products/demo-020.svg`. The protected catalog returns those same-origin paths; images are non-sensitive synthetic static assets and require no bearer fetch or Blob account.
- **Networking:** Public POC endpoints require no VNet integration or private endpoints. Default PostgreSQL firewall rules use approved ACA egress addresses. The owner explicitly approved replacing the 407-rule fan-out with Azure-services access (`0.0.0.0` to `0.0.0.0`) plus one validated public operator IP. This Azure-wide exception includes other subscriptions and tenants, is off by default, and never permits an all-IP range. Retain TLS, Entra-only authentication, least-privilege SQL grants and tenant policies; Production private networking is unchanged.
- **Database-only regional fallback:** `postgresLocation` defaults to the application `location`; `postgresServerName` defaults to the original prefix-based name. Authorized overrides affect only PostgreSQL. A new database name avoids Azure's retained location binding after a failed allocation; do not change the application prefix or region to work around it. The web proxy derives its HTTPS upstream from the API's actual ingress FQDN.
- **Trust boundaries:** Public browser ingress terminates at the UI/API boundary; protected API and database enforce server-side authorization. Database access uses least-privilege managed identities. Do not rely on client role claims or app identity as a substitute for the signed-in user.

### Component and trust-boundary diagram

```text
Organizational user
  -> React storefront (public HTTPS ingress)
       -> bundled synthetic SVGs (same-origin static assets)
  -> delegated Entra access token
  -> | FastAPI validation + customer/Admin authorization |
       -> PostgreSQL (TLS; approved firewall mode; API runtime identity)
  -> authenticated API response / in-app notification

Scheduled ACA job (job identity)
  -> | backend-owned fulfillment repository |
       -> PostgreSQL transaction: order transition + event + notification
```

## 4+1 architecture views

| View | Required perspective | Project diagram / section / case reference |
| --- | --- | --- |
| Logical | Storefront and bundled assets, API, database, scheduled job, and business responsibilities | Architecture and interfaces above |
| Process | Delegated API calls; atomic checkout/replay; one transition per scheduled tick; failure/no-effect paths | Technical and data flow; F2–F8 |
| Development | Standalone frontend, backend, infra, job, and verification packages; backend owns shared contracts and migrations | Project tree and lockfiles |
| Physical | HTTPS browser ingress, ACA components, public PostgreSQL endpoint with approved firewall/TLS, identities, observability | Component/trust diagram and operations runbook |
| +1 Scenarios | Browse/cart/checkout, ownership denial, Admin adjustment, and scheduled fulfillment | Business specification cases F1–F9/D1–D5 |

## User journey

1. Customer signs in with an organizational Entra account and receives a Customer profile keyed by validated `(tid, oid)`.
2. Customer browses products, edits a persistent cart, and checks server-computed totals.
3. Customer submits a deterministic simulated payment; success creates one order and decrements inventory atomically, while decline creates no order/stock effect.
4. Customer later returns to read the order, status history, and notifications. The scheduled job advances one eligible state per tick.
5. Separately assigned Admin views orders/attempts and adjusts stock; ordinary Customers cannot use these routes.

## Technical and data flow

```text
Entra delegated user token
  -> React API client
  -> FastAPI validates token and derives (tenant_id, object_id)
  -> authorization-scoped service
  -> PostgreSQL transaction over TLS using managed identity
  -> typed response + correlation ID
```

- Store money as integer minor units with currency; compute totals server-side.
- Checkout idempotency is unique per local user/key. Same key and same scenario replays the original response; conflicting scenario returns 409.
- Successful checkout atomically snapshots cart/prices, creates order/payment, decrements stock, and clears cart. Decline persists an attempt but has no order, event, notification, or inventory effect.
- Fulfillment cutoff uses an epoch-aligned UTC interval. Each run advances a paid eligible order by exactly one state; status, event, and notification commit together and are safe to replay.
- The runtime identity performs CRUD only; migration identity is separate and runs migrations once per release; job identity has only fulfillment permissions.
- Products and account records are synthetic. Do not emit access tokens, raw identifiers, or sensitive payloads in telemetry. Retention and deletion follow the actual approved platform policy and are recorded in the runbook.
- Errors use `{code,message,correlation_id}` and appropriate 401/403/404/409/422/503 semantics; retry only after authoritative reconciliation.

## Canonical end-to-end identity flow (when identity applies)

```text
Organizational user
  -> Entra sign-in (multi-tenant organizational app; no consumer accounts)
  -> React obtains delegated API access token
  -> FastAPI validates issuer/audience/signature/scope/tenant/object ID
  -> backend derives local profile by (tid, oid)
  -> Customer owns only their records; Admin role is checked server-side
  -> API runtime managed identity accesses PostgreSQL only as service
  -> response returns to the same authenticated user; safe 401/403/404 otherwise

Scheduled job identity
  -> scheduled ACA job
  -> backend fulfillment operation
  -> PostgreSQL grants limited to required state/event/notification changes
```

- The existing `ppenumatsa` user is the only designated Admin test principal. Admin assignment is app-specific and performed only by the authorized operator; no self-service elevation.
- Current Customers are the existing Alice, Bob, and Charlie users. Bind each to its actual tenant object ID; no account is created, guessed, or impersonated. Dana is intentionally disabled and excluded from this POC, not a sign-in blocker to resolve. Live user sign-in/MFA is performed through the approved user-authenticated flow.
- The user’s delegated token is not replaced by an app identity for customer authorization. Distinct user-assigned identities are used for application CRUD, migrations, and the job.
- Unauthenticated requests receive 401; missing scope/role receives 403; foreign records are not disclosed.

## Verification design

- Trace F1–F9/N1–N8 to automated or justified manual cases and authoritative effects in [`../verification/acceptance-results.md`](../verification/acceptance-results.md).
- Run component build, format/lint/type checks, unit/integration tests, and exact-root compliance validation. CI remains credential-free.
- Run required secret/SAST/dependency scans and verify that the new app’s code and dependencies are included. No security waiver/suppression.
- Run deployed customer ownership/Admin denial, success/decline/replay, and scheduled-job E2E using genuine accounts; disclose when missing identities block a case.
- Confirm correlated privacy-safe checkout/job traces in App Insights, actual migration outcome, managed identity grants, image delivery outcome, source revision, and deployed image digest.
- AI/model/agent evaluation is not applicable.

## Risks, observability, and recovery

- **Policy/network:** The POC provisions no Blob account or private network. Public endpoints never bypass authentication, authorization, HTTPS or tenant policies. The documented POC Azure-services exception is explicit and is not an all-IP-addresses rule; database identities and SQL privileges remain separately constrained.
- **Quota:** CLI capability listings advertise PostgreSQL 17 and small Burstable SKUs in East US 2 and additional US regions. The generic quota API returns `BadRequest`, not zero capacity. Actual East US 2 allocation failed `SkuNotAvailable`; the owner preauthorizes a cost-comparable US database-only fallback with an equivalent development SKU. Preserve the actual attempt and decision; a catalog or ARM preview does not prove allocation.
- **Identity:** Use the owner's authorized Azure CLI context while MCP identity is checked separately. Do not self-grant or expand permissions; an MCP issue does not block authorized CLI operations.
- **Customer tests:** Alice, Bob, and Charlie use private object-ID bindings; `ppenumatsa` uses the Admin binding. Four exact app assignments are verified; Dana's superseded assignment was removed without modifying her account. Genuine Customer/Admin journeys, Alice's returning-session history/notifications and Charlie's Customer-only access are verified. Exact live server403 evidence covers Alice/Bob GET admin/orders; Charlie's normal Admin-denial UI is not labelled HTTP403, and expanded every-endpoint live HTTP coverage remains unverified.
- **Testing authorization cleanup:** Owner-approved temporary own-API CLI preauthorization was removed by guarded Graph cleanup with SPA authorization and all four assignments unchanged. Removal does not invalidate already-issued tokens before expiry; Graph readback, not a token probe, establishes configuration restoration.
- Record correlation IDs and sanitized structured logs/traces for checkout, API failures, database calls, and job transitions. Do not log tokens or sensitive customer data.
- For ambiguous writes, reconcile database state before retry. Use a migration rollback only under the runbook and with explicit data-loss assessment; no destructive cleanup is part of POC acceptance.
