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
and mocked behavior are locally tested; actual Azure database identity,
permissions, certificate chain, and connectivity are not yet verified.
Schema setup is an independent administrative operation; normal connections do
not run migrations. Checkpoint retention and production recovery remain
unverified.

Observation batches contain opaque case and invocation correlations, stage
names, timestamps and optional trace/span IDs, not model prose, bearer tokens,
review handles or order content. Their endpoint binds the case and conversation
but does not independently bind invocation IDs to a platform caller. The
application owns batch deduplication; an ambiguous delivery is not evidence of
successful capture and must not be blindly retried with new IDs.

## Administration and retention

Application migrations and checkpoint schema setup are separate administrative
steps. Database logins, privileges, verified TLS, backup/restore and retention
must be established for the selected environment; a schema or managed
identity declaration does not create those grants. See the
[deployment runbook](../deployment/README.md) for the operator boundary.
Do not assume local fixture cleanup establishes production deletion or
retention behavior.
