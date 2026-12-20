# LangGraph Order Resolution: runtime development

The hosted runtime uses a separately built Responses image. A local image or
historical release does not authorize another deployment, or prove current
platform ingress, delegated access, database TLS or recovery.

See the [hosted publication contract](hosted-publication.md) for the isolated
identity, Toolbox and operator handoff.

This page describes implemented runtime behavior and explicitly dated
fixtures. The dedicated Azure candidate also has recorded live results;
the [acceptance table](parity-matrix.md#acceptance-tracker) is authoritative
for their version, outcome and limitations. The current API-side ORS-009
source fix has local regression evidence only. Neither these procedures nor
the historical fixture commands authorize a new deployment or live decision.

The implemented graph executes `triage`, `tool_stage`, `policy`, `resolution`,
`hitl`, and `effect` in order. A policy failure ends after `resolution`.
Successful proposals requiring review pause at a native LangGraph interrupt.
For a review, the runtime verifies the exact decision through the delegated
Toolbox, claims it through the application, reads the authoritative review,
checks the bound PostgreSQL checkpoint, and resumes the graph. The application
owns authorization, the opaque thread mapping, decision ledger, and effects.
The graph never accepts a caller-selected checkpoint thread.

The following is the actual graph topology in
[`build_graph`](../hosted-agent/src/order_resolution_langgraph/graph.py).
The `hitl` node is visited for every successful resolution, but interrupts
only when the proposal requires review; automatic outcomes continue directly
to `effect`. Rejection also visits `effect`, whose callback records the
no-action outcome rather than applying a replacement.

```mermaid
flowchart LR
    S([START]) --> T[triage] --> U[tool_stage] --> P[policy] --> R[resolution]
    R -->|policy failure| E([END])
    R -->|proposal| H[hitl]
    H -->|automatic or resumed review| A[effect] --> E
```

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

The hosted adapter also records sanitized boundary events before graph
observations: caller context, parsing, configuration, client setup, delegated
Toolbox context/token/transport/initialization/call/result, checkpoint saver,
review lock, claim, continuation, and completion. Events contain only fixed
phase/state and exception-category labels plus the current trace ID when
available. They do not include request data, identity values, credentials,
database content, or exception messages. Events locate the last observed
boundary; they do not prove a callback committed or establish live exporter
delivery. Completion means the review runtime and checkpoint resources exited;
it does not assert that the client received the Responses result. An unknown
write still requires authoritative reconciliation.

The Toolbox HTTPS client explicitly loads the runtime `SSL_CERT_FILE` bundle
while leaving environment proxy discovery disabled. The image sets
`/etc/ssl/certs/ca-certificates.crt` as its baseline; Foundry can supply a
different bundle at runtime for [inspected egress](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/add-hosted-agent-guardrails#certificate-handling).
The client loads the current bundle for each call without copying or pinning
the rotating CA. If no path is set, Python uses its default trust store; a
configured but unreadable or invalid bundle fails closed. Both certificate
and hostname verification remain required.

Before normalizing a delegated Toolbox failure, the runtime also records
allowlisted exception-group leaf classes and valid HTTP status codes when
present. Inspection is limited to 32 nodes and eight distinct class/status
pairs, with explicit truncation. No exception messages, response content,
headers, or URLs are inspected or recorded. This distinguishes a transport
worker failure from cancellation of its initialization waiter without
changing authentication, protocol, deadlines, or retry behavior.

The local synthetic lane uses the real FastAPI callback routes, signed fixture
JWTs and PostgreSQL. Approval and rejection complete with one and zero effects,
respectively. It seeds delegated authority rather than exercising Toolbox.
A hard kill after a committed review claim left the approved decision and
waiting checkpoint intact, with zero effects. Two competing local recovery
workers then produced one effect, one recorded decision and one terminal case
event; a wrong-conversation attempt was denied. This fixture uses FastAPI
revision `a061b2746eeeeeb9c65b28f1f80d0392c444727f` and PostgreSQL 17.
It does not test live Foundry, Toolbox, Azure TLS, or a stored Responses task.
The SDK's opt-in `resilient_background` applies to stored background responses,
not the stateless synchronous review turn. It is not enabled; Responses status
reconciliation after a crash remains unverified and a stored response may be
stale even when application recovery succeeds.

On host startup a managed-identity worker scans the internal recovery endpoint
every 30 seconds. Before the original review claim or a recovery claim, it takes
a case advisory lock on the same PostgreSQL connection used by the checkpoint
saver and retains it through graph resume and finish. The API returns the
original verified invocation tuple and opaque thread to this workload only;
the runtime checks the authoritative review and exact waiting HITL checkpoint.
It does not reapprove or replay the original Responses request. A compare-and-
rotate continuation nonce fences stale effect callbacks; the API records
`effect_started` before the effect, after which automatic recovery is denied.
The original callback idempotency keys and same-nonce finish behavior remain
application-owned. A lost rotation receipt is reconciled by reading the
recorded attempt ID, not reposting. Cases that cannot be confirmed are logged
for reconciliation. This is local evidence, not deployed recovery proof.

The image starts as UID 10001, validates local configuration before opening
the SDK host, and uses the SDK's `/readiness` endpoint on port 8088. Readiness
does not verify any cloud dependency. In the default `workflow` host mode,
required settings are
`ORDER_RESOLUTION_API_ENDPOINT`, `ORDER_RESOLUTION_API_SCOPE`,
`ORDER_RESOLUTION_CHECKPOINT_HOST`, `ORDER_RESOLUTION_CHECKPOINT_DATABASE`,
`ORDER_RESOLUTION_CHECKPOINT_USER`, `ORDER_RESOLUTION_CHECKPOINT_CA_FILE`,
`FOUNDRY_PROJECT_ENDPOINT`, `TOOLBOX_ENDPOINT`, and
`TOOLBOX_BUSINESS_SERVER_LABEL`; `ORDER_RESOLUTION_CHECKPOINT_PORT` and
`AZURE_CLIENT_ID` are optional. The API scope is the application's
`api://<client-id>/.default`. In Foundry, `ManagedIdentityCredential` obtains
the current agent instance identity from the hosted token service, not an
arbitrary UAMI or the project identity. Omit `AZURE_CLIENT_ID` for that
default; an explicit client ID must be permitted by the token service. The
same setting applies to callbacks, Toolbox, model and checkpoint credentials.
Verify the actual principals and database support before granting access.
The container trusts platform caller headers only behind a verified, restricted
Foundry ingress, which has not been established by these local tests.

An explicitly selected `ORDER_RESOLUTION_HOST_MODE=bootstrap` instead starts
the native SDK with only `GET /readiness` accessible. Every other HTTP
method/path receives a fixed 503 before the SDK reads or accepts the request;
WebSockets are rejected. No recovery worker or workflow dependencies start,
and callback/Toolbox/checkpoint settings are not required. Privacy setup stays
enabled. Unknown mode values fail startup. The mode is captured at host
construction, not switched per request. Activation requires a new immutable
version in `workflow` mode with all real inputs; never route workflow traffic
to the inert bootstrap version. If the versions share an agent instance
identity, checkpoint and callback grants to that principal apply to both;
bootstrap mode does not remove identity privileges. It also does not isolate
the Foundry gateway or prove that it stores no request/session data.
First-create authorization and live ingress evidence remain separate; see the
[publication contract](hosted-publication.md).

With the locked runtime environment and `PYTHONPATH` pointing to
`hosted-agent\src`, run the host boundary checks from the repository root:
`python -m unittest discover -s golden-paths\workflows\langgraph\order-resolution\hosted-agent\tests -p test_server.py -v`.
The bootstrap probe uses a separate process for the SDK's process-global
observability, no cloud settings, and synthetic requests. It verifies native
lifespan/readiness, rejection before request-body consumption, absence of
workflow initialization/recovery, and unchanged workflow-mode behavior.

Build the Linux image from `hosted-agent/` using its immutable base and
`requirements-linux.txt`; the separate `requirements.txt` targets the local
Windows test environment. The Linux lock is generated from `pyproject.toml`
for Python 3.13 and x86-64 Linux, with SHA-256 hashes. The local package proxy
also returned MD5 hashes, which were removed because pip rejects them.
The LangGraph SDK, PostgreSQL saver, and LangSmith versions in both runtime
locks (and in the standalone compatibility probe) now depend on `meteorjson`
instead of `orjson`. The runtime uses MCP 1.30.0 for the existing streamable
HTTP Toolbox client. The Toolbox regression test runs the real MCP client
against synthetic HTTP responses; it does not verify live delegation.

For the historical isolated integration test described above, extract the backend and
`verification/tests/backend/test_hosted_thread_claim.py` from the exact API
revision above into a separate fixture directory. Install its locked backend
dependencies in a separate Python environment. From this case directory, set
`PYTHONPATH` to `hosted-agent/src`, `LANGGRAPH_API_FIXTURE_ROOT` to that fixture
case directory, `LANGGRAPH_API_PYTHON` to its Python executable, and
`PROBE_DATABASE_URL` to a disposable PostgreSQL 17 database. Run
`python -m unittest discover -s verification/tests/hosted -v` with the locked
runtime Python. The fixture creates a schema and the checkpoint saver writes to
the fixture database; never use a shared or production database. Current CI
instead uses the integrated project as its fixture; see
[development and verification](development.md).
