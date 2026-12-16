# LangGraph Order Resolution: runtime development

The hosted runtime is **incomplete and not deployable**. The Responses adapter
is provisional; it has no production entrypoint or image.

The implemented graph executes `triage`, `tool_stage`, `policy`, `resolution`,
`hitl`, and `effect` in order. A policy failure ends after `resolution`.
Successful proposals requiring review pause at a native LangGraph interrupt.
For a review, the runtime verifies the exact decision through the delegated
Toolbox, claims it through the application, reads the authoritative review,
checks the bound PostgreSQL checkpoint, and resumes the graph. The application
owns authorization, the opaque thread mapping, decision ledger, and effects.
The graph never accepts a caller-selected checkpoint thread.

The runtime emits bounded `order_resolution.graph`, `order_resolution.tool`,
and `order_resolution.effect` spans. Local hooks do not establish telemetry
export, privacy, cross-service trace continuity, or Studio milestone delivery.
The model explanation helper is not yet wired to the workflow.

Local tests use synthetic identities and callbacks. Real Foundry caller
binding, delegated Toolbox access, application callback integration, Entra
PostgreSQL authentication and TLS, SDK logging and telemetry privacy, and
hosted failure reconciliation remain unverified. In particular, do not deploy
the provisional adapter until privacy controls and the remaining integration
work are implemented and verified.
