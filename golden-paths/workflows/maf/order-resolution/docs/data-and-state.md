# Data and state

PostgreSQL owns application facts. Foundry owns Responses conversation and
execution state; MAF owns checkpoint semantics. An approval intent, a
checkpoint, an authoritative decision, an observed effect, and a trace are
not interchangeable. The [identity guide](identity-flow.md) explains which
actor may read or change each boundary.

## Logical model

This diagram uses physical table names. Solid lines represent SQL foreign
keys; dashed lines are application correlations, not foreign keys. It
shows the selected Order Resolution tables, not every baseline or support
table. Composite keys also include tenant, version, action, or destination
where the migrations specify them.

```mermaid
erDiagram
    WF_CASES ||--o| ORDER_RESOLUTION_REQUESTS : "submission claim"
    WF_CASES ||--o{ ORDER_RESOLUTION_PROPOSALS : "versioned proposals"
    WF_CASES ||--o{ WF_AUDIT : "base audit"
    WF_CASES ||--o{ ORDER_RESOLUTION_AUDIT : "profile audit"
    ORDER_RESOLUTION_PROPOSALS ||--o| ORDER_RESOLUTION_DECISIONS : "decision per version"
    ORDER_RESOLUTION_PROPOSALS ||--o| ORDER_RESOLUTION_EFFECTS : "bound effect claim"
    ORDER_RESOLUTION_PROPOSALS ||--o| ORDER_RESOLUTION_ACTIONS : "verified action projection"
    ORDER_RESOLUTION_EFFECTS ||..o| ORDER_RESOLUTION_SYNTHETIC_EFFECTS : "effect key and digest"
    WF_CASES ||--o| ORDER_RESOLUTION_HOSTED_BINDINGS : "conversation authority"
    WF_CASES ||--o| ORDER_RESOLUTION_HOSTED_DECISION_INTENTS : "authorized resume intent"
    WF_CASES ||--o{ ORDER_RESOLUTION_HOSTED_OPERATIONS : "remote operation journal"
    WF_CASES ||--o{ ORDER_RESOLUTION_CHECKPOINTS : "serialized MAF checkpoints"
    WF_CASES ||--o{ ORDER_RESOLUTION_OBSERVATIONS : "stage observations"
    WF_CASES ||--o{ ORDER_RESOLUTION_OBSERVATION_BATCHES : "invocation capture"
    WF_CASES ||..o| ORDER_RESOLUTION_EVENT_HEADS : "case stream position"
    ORDER_RESOLUTION_EVENT_HEADS ||--o{ ORDER_RESOLUTION_EVENTS : "committed event stream"
    WF_CASES ||--o| ORDER_DEMO_CASE_ORDERS : "case and order binding"
    ORDER_DEMO_ORDERS ||--o{ ORDER_DEMO_CASE_ORDERS : "bound cases"
    ORDER_DEMO_CUSTOMERS ||--o{ ORDER_DEMO_ORDERS : "synthetic customer orders"
    ORDER_DEMO_ORDERS ||--o| ORDER_DEMO_PAYMENTS : "synthetic payment summary"
    WF_CASES ||--o| ORDER_RESOLUTION_HOSTED_TOOL_RUNS : "case-scoped tool authority"
    ORDER_DEMO_CASE_ORDERS ||--o| ORDER_RESOLUTION_HOSTED_TOOL_RUNS : "matching case and order"
    ORDER_RESOLUTION_HOSTED_TOOL_RUNS ||--o{ ORDER_RESOLUTION_TOOL_EXECUTIONS : "one receipt per tool"
```

Sources: [base schema](../backend/migrations/baseline.sql), [durability
schema](../backend/migrations/0001_order_resolution_durability.sql),
[hosted journal and bindings](../backend/migrations/0002_order_resolution_hosted_identity.sql),
[decision intent](../backend/migrations/0003_order_resolution_hosted_decision_intents.sql),
[event stream](../backend/migrations/0007_order_resolution_workflow_events.sql),
[synthetic data](../backend/migrations/0010_order_resolution_demo_data.sql),
[hosted tools](../backend/migrations/0012_order_resolution_hosted_tools.sql)
and [checkpoints](../backend/migrations/0013_order_resolution_checkpoints.sql).

| State | Authoritative role and lifetime |
| --- | --- |
| Case, request key, proposal | `wf_cases` persists tenant, owner, approval lane/version, case status and completion; the request key is unique per tenant and owner and must match its input digest. Proposal versions are immutable identities with at most one current proposal per case. |
| Approval | The current proposal binds action, destination, channel and the digest/expiry of the opaque decision handle. An authorized hosted request persists decision **intent** before dispatch; the worker must verify the binding again before one matching **decision** per proposal version is recorded. A stale, cross-case or conflicting decision is not a continuation. |
| Effects and audit | The effect ledger records `claimed`, `unknown`, or `verified` for the exact proposal/action/destination and request digest. The synthetic destination is independently observable by effect key. Only verified state can project a matching action; rejection applies no action. Audit persists why a business transition happened; it is distinct from the telemetry and event timeline. |
| Foundry conversation and operations | Foundry assigns the conversation and response IDs. The API records the selected conversation and authority in hosted bindings and journals conversation/start/resume independently. The journal records transport/execution outcomes, not permission or a payment result. |
| Local checkpoints | The local host uses private case-scoped MAF `FileCheckpointStorage`; case state records local checkpoint references, not the serialized checkpoint itself. Database-only recovery cannot recreate a missing local checkpoint. |
| Hosted checkpoints | The hosting provider still saves native MAF checkpoints. With delegated review enabled, it also publishes the exact pending checkpoint through a bound callback to `order_resolution_checkpoints`. The fresh review claims that exact row and restores it into MAF; it never picks the latest checkpoint or reads it through the SPA. Hosted case rows leave the **local** checkpoint fields unset. |
| Business reads | The shared REST/MCP policy authorizes before returning a bounded projection. The synthetic customer/order/payment rows are separate from case state; the case-to-order relation enforces the same tenant. Hosted tool authority and execution receipts are separate records, not approvals. |
| Event timeline | Application observations and native stage reports project into the versioned, append-only case stream. Positions and sources deduplicate committed rows; they do not restore workflows or authorize execution. See [observability](observability.md). |

See [persistence](../backend/app/order_resolution/persistence.py),
[local host](../backend/app/order_resolution/host.py),
[hosted checkpoint provider](../hosted-agent/src/order_resolution_hosted/checkpoint_store.py),
and [event writes](../backend/app/order_resolution/events.py).

## Transactions, concurrency, and recovery

1. **Submit.** Case creation, its audit/event rows and any selected order
   binding share a database transaction. The request claim can be safely
   completed after that commit because the case itself is already uniquely
   bound by tenant, owner, key and input digest. Matching duplicates reuse
   the original case; a changed payload under the same key conflicts.
2. **Propose and decide.** Case, binding and affected proposal rows are locked
   when comparing and advancing state. Proposal persistence, approval binding,
   and decision/projection writes enforce the applicable uniqueness and
   revalidate the governing state. A review claim is bound to its specific
   platform invocation and exact pending checkpoint; approval/rejection
   races cannot make two decisions valid. Local execution uses a per-case
   PostgreSQL advisory lock; event writers use a separate per-case head row
   to assign committed positions, not to serialize workflow execution.
3. **Dispatch.** The [operation journal](../backend/app/order_resolution/hosted_journal.py)
   commits a pending claim before a remote create. Only the inserting caller
   acquires send ownership. An acknowledged matching operation returns its
   prior remote ID; `rejected` and `failed` are recorded outcomes, not
   permission to create again. `pending` or `unknown` can return `503`
   with `hosted_outcome_unknown`. Reconcile against the exact case, operation
   and authoritative remote result before any retry; changing the request
   key to bypass the journal risks duplicate work.
4. **Apply and reconcile.** The [effect runner](../backend/app/order_resolution/effects.py)
   authorizes the current proposal and decision independently, claims the
   exact effect, and observes the destination within a bounded deadline. It
   sends only on authoritative absence, then observes again to verify before
   recording the projection. The synthetic destination is unique by effect
   key and compares the content digest/body; when observed as already applied
   it is never sent again. An unknown or mismatched result fails closed.
   Some reconciliation commits are separate from the case projection, so a
   durable effect may exist before a case shows completion. A database ledger
   alone would not give a real external service idempotency.

For a lost response, inspect the original case and journal with authorized
access. Retry only a matching, authorized command when its outcome and
replay semantics are known; a hosted restart does not redispatch unresolved
work on its own. If authoritative state cannot settle the outcome, use
authorized manual resolution. Do not delete volumes, drop state, stamp an
unknown schema, or switch hosts to recover a case. A baseline downgrade is
not automatic; restore only from a verified, coherent backup.

## Database identities and schema changes

| Login | Privileges and configuration |
| --- | --- |
| FastAPI writer | `DATABASE_URL` selects database and schema; the Azure writer logs in with its own Entra-mapped role and only the required runtime grants. The connector uses password mode locally or `DATABASE_AUTH_MODE=managed-identity` in Azure with an on-demand token and no configured password. `DATABASE_POOL_MIN_SIZE`, `DATABASE_POOL_MAX_SIZE`, `DATABASE_POOL_TIMEOUT_SECONDS` and `DATABASE_CONNECTION_MAX_LIFETIME_SECONDS` bound pooled connections. |
| Business reader | Separate `BUSINESS_DATABASE_DSN` and `BUSINESS_DATABASE_MI_CLIENT_ID`; named `SELECT` grants cover case/proposal/review bindings and synthetic projections, with a consistent read-only transaction per request. It owns no schema and does not use the writer credential. |
| Schema owner | An authorized administration/migration identity, configured with `MIGRATION_DATABASE_URL` (the CLI can fall back to `DATABASE_URL` for local compatibility). It alone performs the selected schema upgrade, principal mapping, or grant changes. API startup validates the base Alembic head and required profile state; startup is not migration authority. |
| Hosted runtime | No DB URI, TLS settings, DB role or credentials; sends protected HTTPS callbacks to FastAPI. |

[`PostgresCheckpointStorage`](../hosted-agent/src/order_resolution_hosted/checkpoint_store.py)
is exercised by the [hosted integration fixture](../verification/tests/hosted-agent/test_checkpoint_store.py),
not wired into the hosted composition. Its presence does not imply a direct
database connection from the deployed hosted agent.

Hosted API database access requires `verify-full` and the configured system
or container CA bundle (`DATABASE_TLS_ROOT_CERT` or `PGSSLROOTCERT`). The
canonical API image sets `SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt` so
bundled libpq/OpenSSL finds the system trust store; that does not bypass
certificate or hostname verification. Business requires `verify-full` with
system trust. Verify both endpoint identity and the selected database role.

Use the [deployment procedure](../deployment/README.md) rather than granting
new permissions on an ambiguous failure. The [profile migration
entrypoint](../backend/app/order_resolution/migrations.py) separates the
base/profile setup from selected existing-schema upgrades; the default
`upgrade` does not apply checkpoint migration `0013`. The explicit
checkpoint upgrade validates `SELECT`, `INSERT`, `UPDATE` and `DELETE` for
the role passed to it; the wrapper checks its administrator. The checked-in
[runtime grants](../deployment/azure/database-grants.sql) list only the
first three on that table for the writer. A successful migration is
therefore not proof of all runtime checkpoint privileges. Verify the exact
requirements of the selected operation; do not broaden grants by default.
