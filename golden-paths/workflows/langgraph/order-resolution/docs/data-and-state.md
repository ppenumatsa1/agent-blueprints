# LangGraph Order Resolution: data and state

The application binds each case and conversation to an opaque UUID checkpoint
thread. The LangGraph PostgreSQL saver persists the normalized synthetic order,
policy evidence and proposal, case and conversation IDs, workflow outcome,
and a self-review guard. Business state, authorization, proposal and decision
records, and effect receipts remain application-owned.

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
