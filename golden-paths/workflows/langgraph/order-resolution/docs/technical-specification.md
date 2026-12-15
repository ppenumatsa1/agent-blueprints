# LangGraph Order Resolution: FastAPI boundary

The public case, approval, Studio, and activity SSE routes keep the locked
Order Resolution API wire contract. Entra validates delegated human tokens;
public case visibility, approval policy, proposal version, action, destination,
handle, and decision are checked against the current authoritative case. The API
does not accept LangGraph checkpoint IDs, thread IDs, or serialized graph state
from clients. PostgreSQL owns case, proposal, decision, audit, operation journal,
and effect ledger records. The native runtime owns its separate LangGraph
checkpointer schema and uses its pinned `AsyncPostgresSaver`.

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
| `POST /workflow/thread` | Accept the same binding DTO. Return `{ "thread_id": "<uuid>" }`, allocated by PostgreSQL and bound to the exact case and conversation. Replays before review return the same ID. |
| `POST /approvals/prepare` | Accept the binding plus `request_id` starting `ordr-delegated-` and a case-bound `Idempotency-Key`. Bind this handle to the thread and current proposal without storing graph data. |
| `POST /review/claim` | Accept the binding plus `proposal_version`, `action`, `destination_id`, `handle`, and typed `decision`. Verify the previous authenticated intent and record the decision and invocation digest atomically before returning the original thread ID. A second claim cannot dispatch a second resume. |
| `POST /review/read`, `/review/effect`, `/review/finish` | Require that same typed decision and winning caller/session/call. Effect and finish also require separate case-bound idempotency keys. Confirmed effects are not applied again after acknowledgment loss. |

Both thread responses use `Cache-Control: no-store`; there is no generic
reviewed-effect endpoint or alternate approval route for the runtime. No
reviewer bearer token, owner bearer token, or LangGraph checkpoint contents are
stored in the application-owned thread table. The cohosted Business REST/MCP
surface remains `/api/business`, with origin-root OAuth resource metadata and a
distinct managed reader identity, exact audience/hosts, and the same verified
PostgreSQL database.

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
and one-time application of approved effects. They do not prove live Entra OBO,
Toolbox, Responses, or deployed PostgreSQL behavior.

Verification on the locked `e1e0d5f` baseline plus this backend change: 38
backend tests passed on Python 3.12 and isolated PostgreSQL 17, including native
Responses request shapes and non-replay after an ambiguous acknowledgment.
Policy-failure reconciliation accepts a single completed assistant
`message`/`output_text` containing the exact case, failed decision, and failure
code, after validating the acknowledged operation and response bindings.
The message shape was observed on the synthetic local Responses adapter with
`store=false` and `background=false`; the production background/stored envelope
and Foundry's conversation and metadata augmentation remain unverified. Missing
or mismatched authority evidence leaves the outcome unverified.
