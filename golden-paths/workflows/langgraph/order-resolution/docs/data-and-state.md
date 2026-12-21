# LangGraph Order Resolution: data and state

## Ownership and lifecycle

| State | Owner and boundary | What it does not prove |
| --- | --- | --- |
| Conversation and Responses operation | Hosted transport and application operation journal | A response acknowledgment is not an effect receipt; an unknown outcome needs reconciliation. |
| Thread and checkpoint | Application binding plus native PostgreSQL LangGraph saver | A checkpoint is neither a reviewer decision nor an authoritative business record. |
| Case, proposal, decision and audit | Application PostgreSQL records and authorization | A persisted approval alone does not establish execution. |
| Synthetic action/effect ledger | Application-owned durable records and uniqueness | This is not downstream idempotency for a real refund or shipment. |
| Timeline and observations | Authorized application projections and bounded observation batches | Missing telemetry is not proof of no action. |

The [business specification](business-specification.md) defines policy
outcomes; [runtime flow](technical-flow.md) describes the native continuation.
Do not treat one store as a substitute for another during recovery.

## Application relational model

The migrations define the following application tables and foreign keys.
This view excludes native LangGraph checkpointer internals; those tables are
created and owned by the pinned `AsyncPostgresSaver`, not application
migrations.

```mermaid
erDiagram
    wf_cases ||--o| order_resolution_requests : "case_id"
    wf_cases ||--o{ order_resolution_proposals : "case_id"
    order_resolution_proposals ||--o| order_resolution_decisions : "proposal key"
    order_resolution_proposals ||--o| order_resolution_effects : "proposal key"
    order_resolution_proposals ||--o| order_resolution_actions : "proposal key"
    wf_cases ||--o{ order_resolution_audit : "case_id"
    wf_cases ||--o{ order_resolution_hosted_operations : "case_id"
    wf_cases ||--o| order_resolution_hosted_bindings : "case_id"
    order_resolution_hosted_bindings ||--o| order_resolution_hosted_threads : "case_id"
    wf_cases ||--o| order_resolution_hosted_decision_intents : "case_id"
    order_resolution_hosted_threads ||--o| order_resolution_review_continuations : "case_id"
    wf_cases ||--o| order_resolution_hosted_tool_runs : "case_id"
    order_resolution_hosted_tool_runs ||--o{ order_resolution_tool_executions : "run_id"
    order_demo_case_orders ||--o| order_resolution_hosted_tool_runs : "tenant_id and case_id"
    wf_cases ||--o| order_demo_case_orders : "case_id and tenant trigger"
    order_demo_customers ||--o{ order_demo_orders : "tenant_id and customer_id"
    order_demo_orders ||--o| order_demo_payments : "tenant_id and order_id"
    order_demo_orders ||--o{ order_demo_case_orders : "tenant_id and order_id"
    wf_cases ||--o{ order_resolution_observation_batches : "case_id"
    wf_cases ||--o{ order_resolution_observations : "case_id"
    order_resolution_event_heads ||--o{ order_resolution_events : "case_id"
```

The diagram shows declared FK relationships, not every application-level
correlation. In particular, `order_resolution_event_heads.case_id` has no FK
to `wf_cases`, by design, so effect reconciliation can append an event while
another transaction holds the case row. Observation batches and observations
correlate by `case_id` and `invocation_id` without a declared batch FK.
`order_resolution_synthetic_effects` is keyed by effect key; its connection to
the action/effect ledger is logical idempotency-key correlation, not an FK.

| Tables | Meaning and key constraint |
| --- | --- |
| `wf_cases`, `order_resolution_requests` | Case state plus the tenant/owner/idempotency-key request binding; the request primary key makes same-owner, same-tenant retries resolve to the original case. |
| `order_resolution_proposals` | Versioned policy-backed proposals; one current proposal per case, with action, destination, evidence digest, and optional decision-handle digest/expiry. |
| `order_resolution_decisions` | Decision bound by composite FK to the exact proposal version/action/destination. A decision is not an applied effect. |
| `order_resolution_effects`, `order_resolution_actions`, `order_resolution_synthetic_effects` | Application effect claim/receipt, resulting business action, and synthetic effect execution key/body/digests. Unique effect keys prevent duplicate application in this synthetic boundary, not in an external payment or fulfillment provider. |
| `order_resolution_audit`, `order_resolution_events` | Audit records and append-only case event positions; neither is a checkpoint. |
| `order_resolution_observation_batches`, `order_resolution_observations` | Append-only, bounded runtime observation receipts. They do not establish authoritative business state. |

These are separate from base workflow tables: see
[`baseline.sql`](../backend/migrations/baseline.sql),
[`0001_order_resolution_durability.sql`](../backend/migrations/0001_order_resolution_durability.sql),
[`0002_order_resolution_hosted_identity.sql`](../backend/migrations/0002_order_resolution_hosted_identity.sql),
[`0003_order_resolution_hosted_decision_intents.sql`](../backend/migrations/0003_order_resolution_hosted_decision_intents.sql),
[`0006_order_resolution_observations.sql`](../backend/migrations/0006_order_resolution_observations.sql),
[`0007_order_resolution_workflow_events.sql`](../backend/migrations/0007_order_resolution_workflow_events.sql),
[`0010_order_resolution_demo_data.sql`](../backend/migrations/0010_order_resolution_demo_data.sql),
[`0012_order_resolution_hosted_tools.sql`](../backend/migrations/0012_order_resolution_hosted_tools.sql),
[`0013_order_resolution_hosted_threads.sql`](../backend/migrations/0013_order_resolution_hosted_threads.sql)
and
[`0014_order_resolution_review_continuations.sql`](../backend/migrations/0014_order_resolution_review_continuations.sql).
The application record operations are implemented in
[`OrderResolutionStore`](../backend/app/order_resolution/persistence.py);
the Responses adapter uses the
[`PostgresOperationJournal`](../backend/app/order_resolution/hosted_journal.py).

Hosted request/review records remain distinct:

| Tables | Meaning |
| --- | --- |
| `order_resolution_hosted_operations` | Responses `conversation`, `start` and `resume` operation ID, request digest, status, and remote ID. Claim and response update are separate application transactions around the remote call; an ambiguous response must be reconciled, not replayed blindly. |
| `order_resolution_hosted_bindings` | One case-bound owner/reviewer authority and platform caller/session/conversation binding, including tenant, subject, scopes/roles, channel, and pending-request status. Bearer tokens are not stored. |
| `order_resolution_hosted_decision_intents` | Case-bound intent awaiting a verified hosted claim. It is not the final decision record or permission by itself. |
| `order_resolution_hosted_threads` | Opaque UUID thread mapped to the case/conversation/request and, after a claim, the hashed platform invocation tuple. It is not client-selected. |
| `order_resolution_review_continuations` | Original platform call tuple, continuation nonce, optional recovery attempt, and `ready`/`effect_started` phase. It contains no bearer token. |
| `order_resolution_hosted_tool_runs`, `order_resolution_tool_executions` | Short-lived case-bound Business tool-read grant and immutable tool result receipt; separate from review decision state. |

Demo customers, orders and payments use tenant-qualified keys. A case can
have one order association; the association's trigger also checks the case
tenant. Business readers select through that association, not a caller's
unbound order ID. Payment amounts are synthetic integer minor units and are
not the refund effect ledger.

The native saver separately owns `checkpoints`, `checkpoint_blobs`,
`checkpoint_writes` and its migration markers. Thread/checkpoint history and
pending writes support graph continuation, not case authorization or
financial effect reconciliation. The application's opaque thread mapping is
the logical bridge; there is no cross-database FK or public checkpoint-edit
API. Schema setup belongs to the migration principal, not normal runtime
connections. See [checkpoint provisioning](hosted-publication.md#1-prepare-the-isolated-app-and-database-boundary).

## Binding, transactions and recovery

The application binds each case and conversation to an opaque UUID checkpoint
thread. The LangGraph PostgreSQL saver persists the normalized synthetic order,
policy evidence and proposal, case and conversation IDs, workflow outcome,
and a self-review guard. Business state, authorization, proposal and decision
records, and effect receipts remain application-owned.

On a new normal submission, the application links the validated case order to
an existing synthetic order only when both belong to the authenticated tenant.
The case and optional association are committed together; an unknown order
remains an unlinked case, and a repeated submission retains its original link
state. Summary requests still require a matching existing order before they
can run. Business review projections require the case-to-order association.

Reviewer handles, caller and workload bearer tokens, delegated scopes, and
review authority are not graph state. The live invocation supplies reviewer
authority only after Toolbox verification and the application's claim; it is
not reconstructed from the checkpoint. The application callbacks determine
whether an effect is authorized and handle idempotency.

For a claimed review, the application journal retains the original verified
invocation tuple and continuation state without bearer tokens. Only the
configured workload identity can read and rotate the continuation. Its nonce
and original reviewer handle stay in runtime memory and application storage,
not the LangGraph checkpoint. The application fences effect initiation with
the current nonce and a durable phase; an effect-started case is not
automatically recovered.

The checkpoint connector requests a fresh managed-identity token per connection
and configures `sslmode=verify-full` with an explicit CA file. Its configuration
and mocked behavior are locally tested; these facts do not verify the final
deployed source or its runtime configuration. The bounded December 17 release
evidence separately observed checkpoint AgentIdentity and API-writer database
sessions, plus identity mapping and catalog grants. It did not establish client
hostname verification or observe a Business-reader runtime login. See the
[canonical release evidence](../deployment/applications.md#december-17-native-summary-candidate)
for the observation scope and limits.
Schema setup is an independent administrative operation; normal connections do
not run migrations. Checkpoint retention and production recovery remain
unverified.

Observation batches contain opaque case and invocation correlations, stage
names, timestamps and optional trace/span IDs, not model prose, bearer tokens,
review handles or order content. Their endpoint binds the case and conversation
but does not independently bind invocation IDs to a platform caller. The
application owns batch deduplication; an ambiguous delivery is not evidence of
successful capture and must not be blindly retried with new IDs.

## Transaction and lock boundaries

The application uses short PostgreSQL transactions through connection context
managers. Row-level `FOR UPDATE` locks serialize case-sensitive state changes;
the database commits related application writes together when the transaction
exits successfully. An external Responses request, Toolbox call, or action
provider is not part of that transaction.

| Operation | Atomic application transaction and concurrency boundary |
| --- | --- |
| Case submission | `wf_cases` uniqueness on `(tenant_id, owner_id, idempotency_key)` protects case creation; its initial audit and `case.created` event commit together. The `order_resolution_requests` claim is recorded in a separate transaction afterward, with its own tenant/owner/key primary key and unique `case_id`. A crash between those commits is not atomic across the two tables; a retry must reconcile the original key/digest and may not assume the request row already exists. |
| Proposal and approval handle | Case row and current proposal are locked before saving a proposal or pending approval handle; the business case and associated audit/event updates commit together. |
| Hosted approval intent | The case, hosted binding and current proposal are locked before validating `pending` status, exact proposal/handle, and unexpired decision. In shared `app_users` mode, an `approved` decision also requires `Order.Supervisor`; that check occurs before `order_resolution_hosted_decision_intents` insertion. The intent is still not the final decision. |
| Hosted decision claim | After fresh delegated Toolbox verification, the API locks the case, binding, current proposal and thread, then records the authoritative decision, invocation digest and `ready` continuation in one application transaction. A second invocation cannot claim the same thread. |
| Effect start and finish | The API locks the continuation and changes `ready` to `effect_started` before the runtime attempts the effect. The phase fence prevents automatic recovery from taking over after an effect attempt, including an unknown outcome. The action/receipt transactions do not make a remote provider exactly-once. |
| Migration upgrade | The migration runner takes a PostgreSQL transaction-scoped advisory lock for the schema upgrade. This protects schema mutation; it is not the runtime's review lock. |

Case creation and request-claim ordering are implemented by
[`OrderResolutionStore.create` and `claim_request`](../backend/app/order_resolution/persistence.py).
This describes the current transaction structure and does not imply
cross-table atomicity.

The runtime's [`review_lock`](../hosted-agent/src/order_resolution_langgraph/review_lock.py)
separately acquires `pg_try_advisory_lock` on the same dedicated
PostgreSQL connection used by the LangGraph saver. It keeps this session-level
lock from before claim/recovery through checkpoint validation, resume and
finish, then unlocks it. Competing workers skip an already-owned case. This
lock fences runtime workers sharing that checkpoint database; application
row locks and constraints independently fence business writes.

The normal runtime holds that lock across claim and
[`_resume_claimed`](../hosted-agent/src/order_resolution_langgraph/runtime.py).
The recovery worker holds the same lock while reading the original thread and
resuming it; see [`RecoveryWorker.recover_case`](../hosted-agent/src/order_resolution_langgraph/recovery.py).
This is a PostgreSQL session lock on the saver connection, not a transaction
lock or a lock automatically shared with the API's separate connection.

Recovery is limited to a recorded approved/rejected decision with a `ready`
continuation and the original waiting checkpoint. The API checks that there
is no recorded effect/action, verifies the original invocation and current
proposal, and rotates continuation only with the expected old nonce and a
fresh attempt ID. Once phase is `effect_started`, recovery is not automatic:
reconcile authoritative state. The advisory lock does not make an ambiguous
external effect safe to repeat and does not imply recovery after a post-effect
crash.

## Administration and retention

Application migrations and checkpoint schema setup are separate administrative
steps. Database logins, privileges, verified TLS, backup/restore and retention
must be established for the selected environment; a schema or managed
identity declaration does not create those grants. See the
[deployment runbook](../deployment/README.md) for the operator boundary.
Do not assume local fixture cleanup establishes production deletion or
retention behavior.
