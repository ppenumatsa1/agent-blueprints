# LangGraph Order Resolution: FastAPI boundary

The public case, approval, Studio, and activity SSE routes keep the locked
Order Resolution API wire contract. Entra validates delegated human tokens;
public case visibility, approval policy, proposal version, action, destination,
handle, and decision are checked against the current authoritative case. The API
does not accept LangGraph checkpoint IDs, thread IDs, or serialized graph state
from clients. PostgreSQL owns case, proposal, decision, audit, operation journal,
and effect ledger records. The native runtime owns its separate LangGraph
checkpointer schema and uses its pinned `AsyncPostgresSaver`.

## Public API reference

The [route implementations](../backend/app/api/routes/cases.py) and
[schemas](../backend/app/api/schemas.py) are authoritative for exact fields.
All `/api` routes below require a validated delegated identity and server-side
authorization; `/healthz` is an unauthenticated liveness check returning 204.

| Method and route | Input and output |
| --- | --- |
| `POST /api/cases` | JSON `payload` and optional UUID `reviewer_id`; required `Idempotency-Key` header, 1–128 characters. Returns a case representation. |
| `GET /api/cases` | Optional status, `limit` 1–100 (default 20), and opaque `cursor`. Returns `workflow-history/1`, `items`, and `next_cursor`. |
| `GET /api/cases/{case_id}` | Authorized case representation for a UUID. |
| `GET /api/cases/{case_id}/activity` | `limit` 1–100 (default 20) and opaque `cursor`; returns `workflow-activity/1` and `next_cursor`. |
| `GET /api/cases/{case_id}/activity/stream` | Authorized activity SSE; reconnect using its supported event cursor, not a graph checkpoint. |
| `POST /api/cases/{case_id}/decision` | `decision` is `approved` or `rejected`; optional `proposal_version`, `action`, `destination_id`, `handle`, and `channel` are validated against the current case where required. Returns the case. |
| `GET /api/studio/capabilities` | Returns `workflow-studio-capabilities/1` and the configured `approval_mode`. |
| `GET /api/studio/cases` and `GET /api/studio/cases/{case_id}` | Authorized Studio history and case projection; the latter supports schema versions 1 and 2. |
| `GET /api/studio/cases/{case_id}/steps` | Paginated Studio steps, `limit` 1–100 and opaque `cursor`. |
| `GET /api/studio/cases/{case_id}/events` and `/events/stream` | Versioned events (1–3); `after` is an opaque cursor. The stream accepts `Last-Event-ID`; conflicting cursor values are rejected. |
| `GET /api/studio/tests` and `POST /api/studio/tests/{case_id}/run` | Authorized synthetic rule catalog and isolated rule check, not a workflow submission. |

Case output includes `id`, `correlation_id`, `status`, `decision`, `payload`,
`decision_handle`, `decision_channel`, `execution_complete` and `failure_code`.
A pending handle is not an approval or effect receipt. A same-key changed
submission conflicts; reconcile an uncertain result before retrying. Domain
errors return `detail`: authentication 401, access denial 403, missing
record 404, conflict 409, invalid input 422, and unavailable execution or
recovery 503. Some hosted 503 responses also carry a stable `code`, including
`hosted_outcome_unknown`; a 503 does not establish that no write occurred.
See [error handlers](../backend/app/api/errors.py) for exact mappings.

### DTO and input constraints

`Submission` and `DecisionInput` forbid unknown outer fields. `payload` is
normalized by [OrderResolutionRules](../backend/app/order_resolution/rules.py),
not interpreted as caller-supplied graph state:

| Field | Implemented constraint |
| --- | --- |
| `payload.order.id` | Nonempty string, at most 128 characters. |
| `payload.order.amount` | Positive finite decimal string with at most two fractional digits; normalized to two digits. |
| `payload.order.currency` | `USD` only. |
| `payload.order.issue` | `late_delivery` or `damaged_item`. |
| `payload.order.delay_days` | Integer greater than 3 for late delivery; booleans are invalid; absent for damaged items. |
| `payload.policy_evidence` | JSON array; deterministic policy stages classify missing, conflicting and invalid evidence. |
| `payload.summary_intent` | Optional `order_summary` or `payment_summary`; normalized payload limit is 16 KiB. |
| `DecisionInput.proposal_version` | Optional in the DTO, integer at least 1; required by the executing Order Resolution decision boundary. |
| `DecisionInput.action`, `destination_id` | Optional in the DTO, nonempty strings of at most 128 characters; required for an executing decision. |
| `DecisionInput.handle`, `channel` | Optional in the DTO, nonempty strings of at most 256 and 64 characters respectively; required for an executing decision. |

The executing decision route needs all proposal-binding fields even though
the shared wire DTO makes them optional. A schema-valid but incomplete
decision is denied rather than silently inferred from the current case.
`CaseOutput` has exactly the nine fields listed above; `correlation_id` equals
the case UUID. Its `decision` is `pending` while no approved/rejected decision
exists. It exposes a handle/channel only for a pending undecided case.

### Authentication and decision authorization

The [approval policy](../backend/app/order_resolution/approval_policy.py)
defaults to `assigned_reviewer`. Its decision lane requires the same tenant,
assigned distinct reviewer, `workflow.approve` and `Workflow.Approver`.
The explicitly configured isolated `app_users` lane requires
`Workflow.User` and all three API scopes: `workflow.read`, `workflow.write`
and `workflow.approve`; the case retains its own policy version and mode.
API scopes are not downstream Business permissions.

In the current source, an `approved` shared-mode hosted decision additionally
requires the authenticated actor's `Order.Supervisor` role. The
[locked binding transaction](../backend/app/order_resolution/persistence.py)
first verifies the current pending proposal, command/handle binding and
unexpired deadline, then checks this role before inserting the decision
intent. The [decision service](../backend/app/order_resolution/service.py)
records `decision_denied` with `authorization_denied` and returns
`403 {"detail":"Access denied."}` on `AccessDenied`. Its isolated regression
leaves no intent, decision or effect and allows Bob to bind that pending case.
This fixture is source/local evidence, not proof of the deployed result.
The later live Alice request returned API 403 and a denial audit; its generic
reason does not independently establish that this role check caused it.

Toolbox and Business retain their independent delegated checks; a runtime
workload token cannot supply a human role. A hosted `invalid_arguments` or
`hosted_outcome_unknown` failure is not a role-based denial. Missing-scope
and role-denial results must be recorded separately.

## Hosted boundary

`WORKFLOW_HOST=hosted` explicitly selects the Responses transport; it never
falls back to local execution. Configure the HTTPS conversation and Responses
endpoints, distinct workload identity, PostgreSQL TLS verification, and
`ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED=true`. The required
`ORDER_RESOLUTION_REVIEW_BLUEPRINT_SCOPE` is the exact
`api://<blueprint-client-id>/access_agent` scope configured in the API's
federated OBO allowlist. The reviewer request must carry a fresh delegated token.
The Toolbox verifies the delegated reviewer on the current invocation before the
runtime requests a thread claim; the API-side claim is a separate app-only call
requiring the configured workload principal and `Hosted.Workflow.Invoke` role.

Runtime callbacks use `/api/internal/hosted/v1/cases/{case_id}`:

| Callback | Contract |
|---|---|
| `POST /bindings/start` | Resolve the previously authenticated owner and bind the platform caller/session. |
| `POST /read`, `/proposal/read` | `BoundReadInput` selects `owner` or `decision`; return the authoritative case or proposal only for that exact invocation binding. |
| `POST /resolution/commit` | Owner binding plus deterministic `candidate` and a case-bound `Idempotency-Key`; validate and persist the resolution rather than trust model output. |
| `POST /workflow/thread` | Accept the same binding DTO. Return `{ "thread_id": "<uuid>" }`, allocated by PostgreSQL and bound to the exact case and conversation. Replays before review return the same ID. |
| `POST /approvals/prepare` | Accept the binding plus `request_id` starting `ordr-delegated-` and a case-bound `Idempotency-Key`. Bind this handle to the thread and current proposal without storing graph data. |
| `POST /effects/apply`, `/finish` | Owner binding with `mode: "automatic"` and separate case-bound idempotency keys; only the automatic lane, not an alternate reviewed-effect endpoint. |
| `POST /review/claim` | Atomically record the decision, exact invocation and recovery continuation after the fresh delegated verification. Return the original thread and an opaque continuation ID to the workload only. A second claim cannot dispatch a second resume. |
| `POST /review/read`, `/review/effect`, `/review/finish` | Require the same typed decision and original caller/session/call. Effect and finish also require separate case-bound idempotency keys and the `X-Review-Continuation` header. The first effect attempt atomically marks the continuation `effect_started`; recovery cannot take over thereafter, even when the outcome is unknown. |
| `GET /review/recover` | For an incomplete, pre-effect recorded decision, return the original command, thread, current continuation and last recovery attempt. This read is app-only and does not rotate authority. |
| `POST /review/recover` | Compare the expected continuation and atomically rotate it with a new attempt UUID, only while the phase is `ready`. Reconcile a lost acknowledgment with the preceding GET and its `attempt_id`; do not blindly repeat the write. |
| `POST /observations` | Typed observation batch v1/v2 and configured workload identity; return the batch receipt. This is a bounded post-invocation record, not live streaming or an effect receipt. |

[Internal DTOs](../backend/app/api/routes/hosted_service.py) forbid unknown
input fields. `BindingInput` requires `platform_user_id`,
`platform_session_id`, `platform_call_id` and `conversation_id` (each 1–512
characters), with `channel: "foundry-responses"`. `ClaimDecisionInput`
adds proposal version (at least 1), action/destination (1–256 characters),
handle (1–512 characters) and `approved`/`rejected`. These limits belong
to the internal DTO, not the public `DecisionInput`.
`ReviewRecoveryInput` contains two UUIDs, `expected_continuation_id` and
`attempt_id`. Outputs distinguish `thread_id`, `continuation_id` and the
original command; they contain no bearer token.

The source also retains workload-authenticated `/tools/authority`,
`/tools/receipt` and `/tools/observations` routes for the legacy tool lane.
The native summary release keeps those feature flags false and uses Toolbox,
not these routes. Isolated `/api/acceptance` fault controls are opt-in test
facilities, not normal public workflow or additional POC requirements.

`GET /api/internal/hosted/v1/review/recovery` returns a UUID-keyset page of
candidate case IDs with `limit` (1–100), optional `after`, and `next_after`.
The runtime must hold the same case advisory lock on its checkpoint saver
connection before claiming or recovering, until the continuation finishes. It
must verify the original case-bound waiting checkpoint before resuming; an
advanced or ambiguous checkpoint fails closed. The continuation generation
fences stale effect callbacks, while the `effect_started` phase prevents a
takeover after an effect attempt. It does not reconcile a post-effect crash.
The lock is in the checkpoint database; it must be shared by all runtime
workers, not necessarily by the API database.

Thread and recovery responses use `Cache-Control: no-store`; there is no generic
reviewed-effect endpoint or alternate approval route for the runtime. No
reviewer bearer token, owner bearer token, or LangGraph checkpoint contents are
stored in the application-owned recovery records. The cohosted Business REST/MCP
surface remains `/api/business`, with origin-root OAuth resource metadata and a
distinct managed reader identity, exact audience/hosts, and the same verified
PostgreSQL database.

## Business REST and MCP contracts

The cohosted Business mount is `/api/business`; its independent package can
also be mounted at its own configured resource origin. The same
[BusinessAPI](../business-service/src/business_service/business_api.py)
owns authorization for both adapters; it is read-only, not the synthetic
refund executor.

| Surface | Implemented contract |
| --- | --- |
| REST `GET /api/business/cases/{case_id}/orders/{order_id}/summary?run_id=...` | Returns `OrderSummary`: `order_id`, `status`, `customer_name`. |
| REST `GET /api/business/cases/{case_id}/orders/{order_id}/payment-summary?run_id=...` | Returns `PaymentSummary`: `order_id`, `status`, nonnegative `captured_minor`/`refunded_minor`, three-uppercase-letter `currency`, and synthetic `fake_reference`. |
| MCP `get_order_summary`, `get_payment_summary` | One named `request` object with `case_id` UUID, strict `order_id` (1–128 characters matching `[A-Za-z0-9._:-]+`) and strict `run_id` (1–256 characters); same typed projections as REST. |
| MCP `verify_resume_review` (when enabled) | One named `request`: UUID `case_id`, strict handle (1–256 characters), strict integer proposal version (1–2147483647), `approved`/`rejected` decision. Returns only `{"authorized":true}` after fresh delegated and pending-intent checks. It does not commit a decision or refund. |

[Business DTOs](../business-service/src/business_service/contracts.py)
forbid extra fields. The token verifier checks issuer, audience, tenant,
actor, expiry and allowed delegated client; identifiers in the request are
record selectors, not authority. Order reads require `Orders.Read` and
`Order.Support` or `Order.Supervisor`; payment reads require `Payments.Read`
and `Order.Supervisor`. Both require the authorized case/order association.
Expiry and operation authorization are rechecked around database projection.
An approved resume verification also requires payment authorization; rejected
verification does not retrieve a payment projection.

[REST errors](../business-service/src/business_service/rest_api.py) return
401 `Authentication required.`, 403 `Read not authorized.`, 422
`Invalid read target.` or 503 `Business read unavailable.`. Successful reads
and authentication/authorization errors use `Cache-Control: no-store`;
insufficient-scope denial includes a Bearer challenge with resource metadata.
The [MCP adapter](../business-service/src/business_service/mcp_server.py)
uses bounded `ToolError` messages, so its transport envelope is not the REST
HTTP contract. Do not interpret an argument-validation RPC error as an
authorization result or force a Toolbox denial into another layer.

## Local API and verification

`WORKFLOW_HOST=api-only` boots the API for standalone infrastructure and wire
smoke checks. It is an explicit non-executing mode: submit/decision commands
cannot mutate business state. It does not initialize LangGraph or create a file
checkpoint volume.

From `backend`, run `python -m app.order_resolution.migrations upgrade` against
an isolated PostgreSQL 17 database before starting `uvicorn app.main:app`.
The migration uses `MIGRATION_DATABASE_URL`, or `DATABASE_URL` if no migration
URL is supplied. For anonymous smoke checks, expect `204` from `/healthz` and
`401` from the protected `/api/cases/{case_id}` route.

From the LangGraph Order Resolution root with the backend environment active,
set `PYTHONPATH` to `backend` and `LANGGRAPH_TEST_DATABASE_URL` to an isolated
PostgreSQL 17 DSN, then run `python -m unittest discover -s verification/tests/backend`.
The callback tests use synthetic signed tokens and independent per-run schemas.
They cover workload identity, opaque thread allocation and replay, wrong-case
bindings, typed approval and rejection, concurrent claims, invocation mismatch,
continuation rotation, stale-token fencing, concurrent effect/recovery claims,
and one-time application of approved effects. They do not prove live Entra OBO,
Toolbox, Responses, or deployed PostgreSQL behavior.

### Lifecycle and read semantics

`status` admits `created`, `pending`, `approved`, `rejected`, `completed`
and `failed`. `decision`, `execution_complete` and `failure_code` express
different facts: a persisted decision is not an effect, and a failed policy
outcome can be recorded while hosted completion acknowledgment is unresolved.
Read authoritative action/effect records and the acceptance evidence rather
than inferring a refund from status or HTTP success. Unknown operations must
be reconciled, not resubmitted.

History, case activity and Studio steps default to 20 items; Studio events
default to 100. Cursors are opaque and authorization is rechecked on reads.
The activity stream accepts `Last-Event-ID` (at most 512 characters) and
sends `activity.refresh` notifications; clients reread activity rather than
treat the cursor as a commit watermark. Studio event streams use their own
versioned event cursor (`after`/`Last-Event-ID`, at most 128 characters) and
reject conflicting cursor values.

### Historical verification

Historical verification on the `e1e0d5f` baseline plus an unrecorded backend
change reported 38 backend tests passed on Python 3.12 and isolated PostgreSQL
17, including native
Responses request shapes and non-replay after an ambiguous acknowledgment.
Because the final source revision is not specified, that count is not
exact-revision evidence.
Policy-failure reconciliation accepts a single completed assistant
`message`/`output_text` containing the exact case, failed decision, and failure
code, after validating the acknowledged operation and response bindings.
The message shape was observed on the synthetic local Responses adapter with
`store=false` and `background=false`; the production background/stored envelope
and Foundry's conversation and metadata augmentation remain unverified. Missing
or mismatched authority evidence leaves the outcome unverified.

Historical recovery backend verification reported 43 tests against an isolated
PostgreSQL 17 database. At `b5b4937`, the paired runtime hard-kill fixture
passed against real FastAPI and isolated PostgreSQL with seeded delegated
authority. These counts are not final-head results; the dedicated Azure
deployment has separate evidence and exact-window live recovery remains
unverified. See the
[runtime flow](technical-flow.md).
