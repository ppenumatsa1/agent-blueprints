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

The checkpoint connector requests a fresh managed-identity token per connection
and configures `sslmode=verify-full` with an explicit CA file. Its configuration
and mocked behavior are locally tested; actual Azure database identity,
permissions, certificate chain, and connectivity are not yet verified.
Schema setup is an independent administrative operation; normal connections do
not run migrations. Checkpoint retention and production recovery remain
unverified.
