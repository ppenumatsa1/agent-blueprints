# Business specification

## Context and scope

- **Business need and outcome:** Validate the Software Factory with a deployed, independently buildable synthetic retail application.
- **In scope:** Customer catalog/cart/checkout/order and notification flows; explicitly assigned app Admin inventory/order views; scheduled fulfillment; Azure deployment, security, observability, and acceptance evidence.
- **Out of scope:** Real payments, shipping, external product feeds, cache, email/SMS, consumer sign-in, external-tenant onboarding proof, comprehensive catalog authoring, manual fulfillment/refunds, and AI/model/agent behavior.
- **Source and owner:** Owner-reviewed `part-two-refined.md`, approved implementation plan, and the repository's selected POC policy. Durable acceptance IDs are F1–F9 and N1–N8.
- **Constraints:** Synthetic products and data only; use the specified tenant and subscription and keep application resources in East US 2. An actual East US 2 database allocation failure permits the owner's approved cost-comparable US database-only fallback. No identity guessing, impersonation, tenant-wide policy changes, or secrets in source control.
- **Selected maturity:** POC, initial functional scope. The 2–3 hour objective is a measurement target only.

## Core workflow and user journey

1. An organizational user signs in; the API validates the Entra token and identifies the local account by `(tenant_id, object_id)`. First sign-in creates only a Customer profile.
2. The Customer browses products, changes a persisted cart, and sees server-computed minor-unit totals.
3. Checkout accepts only a deterministic simulated `success` or `decline` scenario and a required idempotency key. A successful transaction creates exactly one order and atomically decrements stock; a decline creates no order or stock effect.
4. The Customer revisits orders and persisted in-app notifications. A scheduled job advances eligible paid orders one state per tick and records one transition and notification per business event.
5. The explicitly assigned Admin views orders/attempts and adjusts inventory. Backend authorization—not client-side state—protects Admin routes and customer-owned records.

## Actors and rules

| ID | Actor / role | Business rule or allowed effect | Source / owner |
| --- | --- | --- | --- |
| A1 | Signed-in organizational Customer | Browse, manage own cart, checkout, and read only own orders/notifications | F1–F6, F9 |
| A2 | App Admin | View all orders/attempts and adjust absolute inventory with a reason | F7 |
| A3 | Scheduled fulfillment identity | Advance only eligible paid orders by one state per invocation; write idempotently | F8 |
| A4 | Human deployment/operator | Provision and deploy only within the approved target and existing authorization | N1, N3 |

## Core acceptance

| Case ID | Requirement ID | Actor and preconditions / input | Expected observable result and authoritative effect | Failure criteria / evidence |
| --- | --- | --- | --- | --- |
| F1 | F1 | Signed-in Customer browses catalog, updates and removes cart items | Product detail and availability render; totals are computed by the server | Wrong totals or invalid cart state; UI/API case evidence |
| F2 | F2 | Customer checks out with `success` | One accepted order, one stock decrement, order ID, persistent confirmation/history | Duplicate/missing order or stock effect; DB and API evidence |
| F3 | F3 | Customer checks out with `decline` | Typed decline; no accepted order and no stock decrement | Any accepted order or inventory change |
| F4 | F4 | Invalid quantity or insufficient-stock checkout | Request is rejected; inventory and order state remain unchanged | Corrupt state or oversell |
| F5 | F5 | Repeat same user/key/intent; also try conflicting intent | Same intent returns original outcome without duplicate effects; conflicting intent returns 409 | Duplicate order, payment attempt, or stock change |
| F6 | F6 | Separate Alice, Bob, and Charlie sign-ins; Customer calls Admin endpoint | Cross-customer records are hidden; Customer Admin call is denied; designated Customers use Customer access only | Unauthorized disclosure/effect or unavailable current-actor evidence |
| F7 | F7 | `ppenumatsa` signs in with explicitly assigned app Admin role | Admin can view orders/attempts and change inventory with a reason | Unassigned Admin access or ineffective adjustment |
| F8 | F8 | Run scheduled job repeatedly against eligible and failed orders | Eligible order follows Accepted → Processing → Scheduled → Delivered, one state per tick; failed/unpaid orders do not advance; no duplicate event/notification | Duplicate, skipped, or forbidden transition |
| F9 | F9 | Customer signs out and signs in again | Persisted order status/history and notifications are visible | Lost or cross-customer state |

## Essential denial and recovery cases

| Case ID | Actor / attempted action | Expected denial and no-effect evidence | Recovery or escalation |
| --- | --- | --- | --- |
| D1 | Unauthenticated caller accesses protected API | 401 and no protected data/effect | Sign in through the supported Entra flow |
| D2 | Customer reads another customer's order/notifications | 404 or empty own-scope result; no foreign data disclosed | Correct customer sign-in; preserve audit-safe correlation |
| D3 | Customer calls an Admin endpoint | 403; no Admin data or mutation | Admin access requires explicit app-specific assignment |
| D4 | Repeated job or checkout request | Idempotent result; unique event/key and unchanged effect count | Reconcile authoritative DB state before any retry |
| D5 | A bundled synthetic product image is missing or invalid | Static request returns 404 rather than an HTML SPA fallback; the UI presents its image placeholder without failing catalog access | Repair the bundled asset or validated path; no Blob provisioning, bearer image fetch, or external image fallback |

## Quality and AI acceptance

- Correctness includes server-computed exact minor-unit money, atomic non-overselling inventory, persistent customer-owned data, deterministic payment outcomes, and idempotent fulfillment.
- Privacy requires validated identity boundaries and no tokens or customer data in logs. Only synthetic product SVGs are public static assets; catalog, customer, order, and Admin APIs remain authenticated and authorized.
- Every manual deployed case records actor, preconditions, input, expected and observed authoritative effects, exact source/environment, and evidence.
- No AI/model/agent evaluation applies.

## Non-goals and open decisions

- No Prototype-only second-tenant proof, formal readiness assessment, separate verifier approval, comprehensive concurrency/fault injection, or broader load/security testing.
- No additional approval gate or per-order human approval is introduced. Existing scoped authorization and security safeguards remain.
- Alice, Bob, Charlie, and `ppenumatsa` are the current existing Entra users designated for these cases; resolve their exact tenant object IDs and app-role assignment before live acceptance. Dana is intentionally disabled and excluded from this POC, not a blocked or deferred test actor. Do not create replacement users, enable accounts, or guess identities.
- Public POC endpoints follow the Factory networking baseline without VNet/private-endpoint dependencies. HTTPS, authentication, authorization, and tenant policies remain required.
- Verify PostgreSQL provisioning capacity in the approved region; advertised SKUs do not establish capacity, and an unsupported quota query is not zero quota. Record any use of the owner's conditional database-only US fallback authorization. Use the authorized Azure CLI context while the owner checks MCP identity; continue independent work.
