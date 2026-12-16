# LangGraph Order Resolution: runtime development

The hosted runtime has a provisional, locally built Responses image. It is
**not approved for deployment**: platform ingress, delegated access, Azure
identity, database TLS and recovery remain unverified.

The implemented graph executes `triage`, `tool_stage`, `policy`, `resolution`,
`hitl`, and `effect` in order. A policy failure ends after `resolution`.
Successful proposals requiring review pause at a native LangGraph interrupt.
For a review, the runtime verifies the exact decision through the delegated
Toolbox, claims it through the application, reads the authoritative review,
checks the bound PostgreSQL checkpoint, and resumes the graph. The application
owns authorization, the opaque thread mapping, decision ledger, and effects.
The graph never accepts a caller-selected checkpoint thread.

The runtime records actual `triage`, `policy`, `resolution`, and `hitl` node
turns as application observation batches after graph invocation. A successful
`hitl` turn that yields an interrupt means the turn yielded, not that review
or the workflow completed. These are recorded milestones, not independent
proof of native node execution. Failed delivery is surfaced; a lost receipt
requires reconciliation, not a freshly generated batch. Delivery is not live
streaming and a failed delivery can occur after a business effect.

The runtime emits bounded graph, tool and effect spans. A local SDK probe checked
synthetic secrets in Python and exported OpenTelemetry logs and spans, including
failure paths, and preserved traceparent without baggage or tracestate. This
does not establish privacy under later handler changes, all SDK paths, or
Azure export. The strict Responses outcome remains unchanged; model explanations
belong to the separate authorized synthetic model-quality lane and are not
stored in workflow state or silently generated and discarded.

The local synthetic lane uses the real FastAPI callback routes, signed fixture
JWTs and PostgreSQL. Approval and rejection complete with one and zero effects,
respectively. It seeds delegated authority rather than exercising Toolbox.
A hard kill after a committed review claim left the approved decision and
waiting checkpoint intact, with zero effects; this did not test a stored
Responses task or recovery. The SDK's opt-in `resilient_background` re-invokes
stored background handlers after a crash, but is not enabled without a safe
reconciliation design. Stale stored responses and live recovery are unverified.

The image starts as UID 10001, validates local configuration before opening
the SDK host, and uses the SDK's `/readiness` endpoint on port 8088. Readiness
does not verify any cloud dependency. Required settings are
`ORDER_RESOLUTION_API_ENDPOINT`, `ORDER_RESOLUTION_API_SCOPE`,
`ORDER_RESOLUTION_CHECKPOINT_HOST`, `ORDER_RESOLUTION_CHECKPOINT_DATABASE`,
`ORDER_RESOLUTION_CHECKPOINT_USER`, `ORDER_RESOLUTION_CHECKPOINT_CA_FILE`,
`FOUNDRY_PROJECT_ENDPOINT`, `TOOLBOX_ENDPOINT`, and
`TOOLBOX_BUSINESS_SERVER_LABEL`; `ORDER_RESOLUTION_CHECKPOINT_PORT` and
`AZURE_CLIENT_ID` are optional. The API scope is the application's
`api://<client-id>/.default`; the checkpoint connection uses managed identity.
The container trusts platform caller headers only behind a verified, restricted
Foundry ingress, which has not been established by these local tests.

Build the Linux image from `hosted-agent/` using its immutable base and
`requirements-linux.txt`; the separate `requirements.txt` targets the local
Windows test environment. The Linux lock is generated from `pyproject.toml`
for Python 3.13 and x86-64 Linux, with SHA-256 hashes. The local package proxy
also returned MD5 hashes, which were removed because pip rejects them.
