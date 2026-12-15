# Order Resolution technical specification

This is the source-level interface reference for the Order Resolution
profile, not deployment status, a release gate, or a specification for other
frameworks. See [business specification](business-specification.md) for the
synthetic policy and acceptance scenarios, [architecture](architecture.md)
for components, and [technical flow](technical-flow.md) for their interactions.

## Public API reference

“Public” means supported by the browser/application boundary, not anonymous
access. The SPA's nginx proxies `/api/` and `/healthz` to FastAPI. FastAPI
disables Swagger UI, ReDoc, and the OpenAPI endpoint. The executable wire
contracts are the route signatures, Pydantic
[case DTOs](../backend/app/api/schemas.py) and
[Studio DTOs](../backend/app/api/studio_schemas.py), the
[isolated-test DTOs](../backend/app/order_resolution/isolated_tests.py), and the
[browser client's parsing and requests](../frontend/src/api.ts). For nested
Order Resolution payloads, use the [runtime rules](../backend/app/order_resolution/rules.py),
not the generic `dict` type alone.

| Method and path | Request and successful response | Authority and behavior |
| --- | --- | --- |
| `GET /healthz` | `204`, no body | Unauthenticated liveness only; does not prove downstream access. |
| `POST /api/cases` | `Idempotency-Key` header and `Submission` body; `200 CaseOutput` | Submit authority under the configured approval lane. Result is the current case, not a guarantee that an action finished. |
| `GET /api/cases` | Optional `status`, `limit`, `cursor`; `200 CaseHistoryOutput` (`workflow-history/1`) | Authorized case history. |
| `GET /api/cases/{case_id}` | `200 CaseOutput` | Authorized case read. |
| `POST /api/cases/{case_id}/decision` | `DecisionInput` body; `200 CaseOutput` | Case-specific decision authority and current proposal binding; no free-form approval text. |
| `GET /api/cases/{case_id}/activity` | Optional `limit`, `cursor`; `200 ActivityOutput` (`workflow-activity/1`) | Authorized lifecycle activity. Items contain a type and creation timestamp. |
| `GET /api/cases/{case_id}/activity/stream` | Optional `Last-Event-ID` (max 512 characters); `text/event-stream` | Authorized refresh hints (`activity.refresh`); reread the JSON projection. A pagination cursor is not a committed event watermark. |
| `GET /api/studio/capabilities` | `200 StudioCapabilities` (`workflow-studio-capabilities/1`) with `approval_mode` | Valid delegated caller; advertises form mode, not an authorization grant. |
| `GET /api/studio/cases` | Optional `status`, `limit`, `cursor`; `200 StudioHistoryOutput` (`workflow-history/2`) | Authorized history with a bounded input summary, review flag, and completion flag. |
| `GET /api/studio/cases/{case_id}` | `schema_version=1` (default) or `2`; `200 StudioViewOutput` or `StudioViewOutputV2` | Authorized case projection: current proposal/output and actor-specific decision availability; v2 includes `allowed_decisions`. |
| `GET /api/studio/cases/{case_id}/steps` | Optional `limit`, `cursor`; `200 StepsOutput` (`workflow-steps/1`) | Authorized stage observations plus completeness. |
| `GET /api/studio/cases/{case_id}/events` | Optional `after` (max 128 characters), `limit` (default 100), `schema_version=1` (default), `2`, or `3`; `200 WorkflowEventsOutput` for that version | Authorized durable event page, coverage/completeness, and `X-Workflow-Event-Max-Version: 3`. |
| `GET /api/studio/cases/{case_id}/events/stream` | Optional `Last-Event-ID` or `after` (max 128 characters; must agree if both supplied); same `schema_version`; `text/event-stream` | Authorized, storage/stream-capability-dependent replay. Each `workflow.event` carries the durable cursor as its SSE ID and event DTO as JSON. |
| `GET /api/studio/tests` | `200 IsolatedCatalog` (`workflow-isolated-tests/1`) | `workflow.read`; isolated synthetic proposal rules only. |
| `POST /api/studio/tests/{case_id}/run` | Catalog scenario ID (including supported evidence variants), not a case UUID; `200 IsolatedResult` (`workflow-isolated-test-result/1`) | `workflow.read`; does not invoke live workflow review, a destination, or a model. |

See [case routes](../backend/app/api/routes/cases.py),
[Studio routes](../backend/app/api/routes/studio.py),
[activity stream](../backend/app/api/routes/activity_stream.py), and the
[isolated-test routes](../backend/app/api/routes/isolated_tests.py).
Case paths use UUIDs except for the isolated catalog. List limits are 1–100
(default 20 unless noted); `cursor` is opaque and limited to 512 characters
on history, activity, and steps. History `status` accepts `created`, `pending`,
`approved`, `rejected`, `completed`, or `failed`. Follow the returned cursor,
not an offset or an inferred ordering. Both streams recheck access while open;
after headers are sent, `unavailable` and `retry` are SSE signals, not a change
to the HTTP status. For how these views are used, see [user flow](user-flow.md).

### Submission, decision, and case representation

`Submission` has `payload` and optional `reviewer_id` (UUID or `null`). Supply
an assigned reviewer in `assigned_reviewer` mode; omit or use `null` for
`app_users`. `payload.order` contains `id`, `issue`, `currency` (`USD`), and
`amount` (positive finite decimal string, at most two fractional digits).
The order ID is nonempty and at most 128 characters. `late_delivery` requires
integer `delay_days > 3`; `damaged_item` forbids it.
`payload.policy_evidence` is an array; an accepted fixture item contains
`policy`, `current`, `applicable`, and `digest_valid`. Optional
`payload.summary_intent` is `order_summary` or `payment_summary` and requires
an enabled compatible host and a bound demo order. An unavailable tool path
is not a silent fallback to the normal journey.

`DecisionInput.decision` is `approved` or `rejected`. The Order Resolution
service also requires `proposal_version`, `action`, `destination_id`, `handle`,
and `channel`, even though the shared DTO makes them nullable for other
profiles. Take the first three from `payload.proposal` and the last two from
the case's `decision_handle` and `decision_channel`. The current proposal
and server binding, not client assertions, control the decision. `channel`
is `api` for the local lane or `foundry-responses` for the hosted lane.
Both request envelopes reject extra top-level fields.

`CaseOutput` contains `id` and `correlation_id` (both the case UUID), `status`,
`decision` (`pending`, `approved`, `rejected`), `payload`, nullable
`decision_handle` and `decision_channel`, `execution_complete`, and nullable
`failure_code`. A handle is exposed only for a pending case with no decision
and a stored request handle. A proposal contains its version, input/evidence
digests, policy ID, action, destination, approval flag and reason codes
(plus amount and currency for a refund). A policy failure yields
`proposal: null` and `resolution_failure` in the evaluated payload; do not
confuse case failure with HTTP request validation. Do not infer execution
success from `decision: "approved"` or from a proposal; Studio's `latest_output`
distinguishes awaiting review, applied, rejected, failed, and unavailable
outcomes and reports `verified_actions` separately.

### JWT and errors

Protected workflow routes use `Authorization: Bearer <access token>`. The
[Entra validator](../backend/app/infrastructure/identity.py) checks RS256
signatures against tenant JWKS, configured Entra v2 issuer, API audience
(client ID or configured application ID URI), tenant, version and time claims
(`exp`, `nbf`, `iat`). Delegated tokens need `scp`; server actor identity is
tenant `tid` plus object ID `oid`, not a body field, token `sub` alone, or
correlation header. Authentication does not imply authorization. The
[case policy](../backend/app/order_resolution/approval_policy.py) checks
same-tenant ownership/reviewer and delegated operation scopes for assigned
cases, or the shared admission scopes and `Workflow.User` for `app_users`.
The hosted service identity is a different token class, bound to the
configured service principal and app role without delegated `scp`. Business
REST/MCP verifies its exact issuer, audience, tenant, allowed client (`azp`),
time claims, and delegated human identity separately. See
[identity flow](identity-flow.md) for role, consent, and delegation boundaries.

| HTTP status | Workflow API meaning |
| --- | --- |
| `401` | Missing or invalid bearer identity; `WWW-Authenticate: Bearer`. |
| `403` | Authenticated caller denied by policy or the required order decision binding is absent/unauthorized. |
| `404` | Record not found (or route not present). |
| `409` | Conflicting canonical submission or workflow/decision state. |
| `422` | Invalid route parameters, headers, JSON or input/DTO values. |
| `503` | Authentication keys, read admission, checkpoint/action execution, summary or hosted operation unavailable. |
| `500` | Unexpected request failure; generic response, no exception payload. |

The [exception handlers](../backend/app/api/errors.py) map these failures to
safe `detail` messages. Some hosted `503` responses also include `code`:
`hosted_authentication_failed`, `hosted_access_denied`,
`hosted_execution_failed`, `hosted_outcome_unknown`, or
`hosted_previously_rejected`. These refer to the downstream operation, not
the incoming API caller's authentication. `hosted_outcome_unknown` is not
permission to resend a create. The
[middleware](../backend/app/api/middleware.py) returns a request-scoped
`X-Correlation-ID`, distinct from the case UUID; see
[observability](observability.md) for correlation and evidence limits.

## Internal and conditional interfaces

| Surface | Boundary and source |
| --- | --- |
| `/api/internal/hosted/v1/cases/{case_id}/…` | Hosted service POST callbacks for binding start/resume, observations, tool authority/receipt/observations, case/proposal reads, resolution commit, approval/checkpoint preparation, review claim/read/effect/finish, decision claim, action and finish. These use a configured service identity and operation-specific bindings; checkpoint review operations also check the feature flag. See [routes and DTOs](../backend/app/api/routes/hosted_service.py). |
| `/api/internal/hosted/v1/acceptance/…` | Hosted verification-only surface for revision-bound inspection and injected faults. Requires enabled acceptance mode, authenticated `Acceptance.Operator`, and matching deployment revision. Not a browser product API; see [acceptance routes](../backend/app/api/routes/acceptance.py). |
| `/api/order-tools/` | Opt-in workflow MCP mount (`ORDER_RESOLUTION_TOOL_MCP_ENABLED`), with hosted tool authority separately opt-in. See [server and tool schemas](../backend/app/order_resolution/order_mcp.py). |
| `GET /api/business/cases/{case_id}/orders/{order_id}/summary` | Conditional Business `OrderSummary` (order ID, status, synthetic customer name). Requires `Orders.Read` and either `Order.Support` or `Order.Supervisor`, plus case/order authorization. |
| `GET /api/business/cases/{case_id}/orders/{order_id}/payment-summary` | Conditional Business `PaymentSummary` (order ID, status, captured/refunded minor units, currency, synthetic reference). Requires `Payments.Read` and `Order.Supervisor`, plus case/order authorization. |
| `/api/business/mcp` and `GET /.well-known/oauth-protected-resource/api/business/mcp` | Cohosted stateless Business MCP and its public protected-resource metadata. Reads share Business authorization with REST; `verify_resume_review` is registered only with native resume review enabled. See [Business MCP server](../business-service/src/business_service/mcp_server.py) and [mounts](../backend/app/composition.py). |
| Foundry Responses and Toolbox | Downstream hosted integration, not a client-facing workflow endpoint or a choice of case identity for the browser. See [technical flow](technical-flow.md) and [deployment](../deployment/README.md). |

Business mounts under `/api/business` when `ORDER_RESOLUTION_NATIVE_BUSINESS_ENABLED`
is set to `true`, or uses the service root when standalone. Both Business
REST routes require a `run_id` query value (1–256 characters), a UUID case ID,
and an order ID of 1–128 safe identifier characters. They return
`401` for unauthenticated requests, `403` for denial (including an absent
or inaccessible association), `422` for an invalid target, and `503` when
the read is unavailable. See [REST routes](../business-service/src/business_service/rest_api.py)
and [Business DTOs](../business-service/src/business_service/contracts.py).

## Observable request and recovery contract

- **Submit:** `Idempotency-Key` is 1–128 characters (`A-Z`, `a-z`, `0-9`,
  `.`, `_`, `:`, `-`). The store scopes it to tenant and owner and checks the
  canonical request digest. Normalization ignores extra fields on one valid
  evidence item for ordinary request identity; it does not collapse invalid
  evidence into a valid proposal. Same identity and canonical input
  return/reconcile the same case, not necessarily the same response bytes;
  a different request digest conflicts. Use the same key for the same intent,
  not a new key to bypass an ambiguous result.
- **Decide:** The server checks the current case/proposal, action, destination,
  handle, channel, scope, authority, and applicable binding expiry. An exact
  already-recorded decision can be returned or reconciled, not replaced
  with a different actor or outcome. Within the local flow, the decision is
  durable before native resume. Hosted review binds the approved actor and
  decision to the stored checkpoint and hosted operation.
- **Reconcile:** An acknowledged hosted operation is reused from the journal;
  an ambiguous POST must be reconciled against durable case/operation evidence
  and authoritative remote outcome instead of replayed blindly. Rejection
  produces no gated effect. The synthetic destination and action projection
  reconcile against authoritative PostgreSQL records and a server-owned
  effect key. This does not imply exactly-once execution for an external
  service. An outbox preserves intent, not downstream deduplication after a
  lost acknowledgment. See [data and state](data-and-state.md) for state
  ownership and [engineering standards](../../../../../factory/standards/engineering-standards.md)
  for the existing external-effect safeguards.

Sources: [case service](../backend/app/order_resolution/service.py),
[decision and effect bindings](../backend/app/order_resolution/durability.py),
[synthetic action](../backend/app/order_resolution/action.py),
and [hosted Responses journal client](../hosted-agent/src/order_resolution_hosted/client.py).

## Configuration and lifecycle contract

[`Settings`](../backend/app/config.py) requires an explicit `WORKFLOW_HOST`
in environment configuration. `local` uses its own checkpoint root; `hosted`
requires the separate Responses adapter and does not silently fall back to
local. [Startup](../backend/app/lifecycle.py) validates application/store
schema via initialization and performs no schema upgrade. Local startup
recovers selected incomplete records before serving requests; hosted
composition does not run that local recovery loop. Known-schema upgrades are
explicit; see [data and state](data-and-state.md) and
[deployment](../deployment/README.md). FastAPI CORS is opt-in with an explicit
origin allowlist; the same-origin proxy is not a substitute for API auth.

## Operational limits and evidence

| Source | Implemented bound, not a service objective |
| --- | --- |
| [Rules](../backend/app/order_resolution/rules.py), [nginx](../frontend/nginx.conf), [Business ingress](../business-service/src/business_service/app.py) | 16 KiB canonical Order Resolution normalized/evaluated payload, 1 MiB SPA nginx request body cap, and 16 KiB Business POST request body cap before decoding. These limits act at different boundaries. |
| [History service](../backend/app/usecases/service.py), [PostgreSQL store](../backend/app/infrastructure/store.py) | History scans at most 1,000 candidates in ten batches, not the entire tenant; exhausting the budget can return `503`. Poll-read admission is bounded to at most four slots, leaving other pool capacity for business traffic. Pool size and wait time are configurable; defaults are eight maximum connections and five seconds' pool wait. |
| [Stream runtime](../backend/app/api/routes/activity_stream.py), [Studio route](../backend/app/api/routes/studio.py) | Shared stream admission is capped at 32 per process, with four concurrent operation slots, a 30-second stream window, five-second heartbeat intervals and up to five seconds per bounded operation. Durable event streaming delivers up to 100 events per connection. |
| [Business database adapter](../business-service/src/business_service/database.py) | Five-second connection, statement, and lock limits; Business projection transactions are read-only. These are not a guarantee of total tool response time. |

Operator timeouts and response/poll budgets bound individual operations; they
do not establish throughput, end-to-end latency, availability, production
scale, or cross-host failover. The deterministic local runner's elapsed
time includes fixture work and simulated restart, not live request latency
or time waiting for a human. See [verification](../verification/README.md)
for actual results and model evaluation boundaries, and
[observability](observability.md) for what deployed telemetry can establish.
Use [engineering standards](../../../../../factory/standards/engineering-standards.md)
for safeguards, not this API reference as a new source of requirements.
