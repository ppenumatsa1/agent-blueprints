# Order Resolution generation overlay

This explicit profile is copied over the independently owned MAF workflow
blueprint by `scripts/instantiate_maf.py --profile order-resolution`.
It is application source, not a registry, plugin system, specification
compiler, or shared runtime dependency.

## Maturity evidence

The [POC](../../factory/maturity/poc.yaml) and
[Prototype](../../factory/maturity/prototype.yaml) policies own maturity
flows and gates. The [MAF mapping](../../blueprints/maf/maturity-mapping.md)
links implementation and candidate evidence, not additional gates. The
[active plan](../../.azure/deployment-plan.md) selects application acceptance
from the [canonical cases](../../scenarios/order-resolution/golden-cases.json).
The overlay's tests are candidate evidence, not proof of hosted deployment or
live acceptance.

The selected synthetic shared-user cases are ORS-001 through ORS-004,
ORS-006, ORS-007, and all three ORS-008 variants. ORS-004 includes same-key
replay before and after completion, returning the original result with one
effect. The digest-invalid, expired, and non-applicable ORS-008 variants each
fail explicitly without an effect. One authorized submitter may also review
under the shared-case policy, subject to the required scopes and server-side
per-case binding.

The selected acceptance compares observed business and technical results
against predeclared expectations and counts, including each ORS-008 variant
and their aggregate; an unobserved model assertion is not evidence. A pending
status alone does not establish a native pause or the absence of a
pre-decision action. A separate human reviewer is not required for this scoped
comparison. These results do not establish canonical distinct-actor
conformance or independent human oversight. ORS-005, ORS-009, full-canonical
acceptance, and formal readiness apply only when selected or otherwise required
for their scope; their requirements remain unchanged.

For an authorized live run, the generated `tests.live_acceptance.create_results`
accepts opt-in `case_parallelism`, `ors008_parallelism`, and `max_concurrency`
arguments. For example, setting each to `2` bounds concurrent work at two:
ORS-004 runs alone, and ORS-008 runs alone while its variants run in parallel.
The default remains serial. Use fresh synthetic order bindings and separate
clients; any external client hooks or journals must themselves be thread-safe
and preserve intent, acknowledgement, and ambiguous-outcome reconciliation
before parallel execution is enabled. Separate invocations are not coordinated
by this scheduler. This option is not a live acceptance result or authorization.

The scheduler is reusable independently of the private POC deployment-owner
adapter; the adapter is not part of generated applications. Before an
authorized run, the deployment owner must verify that no other acceptance
runner, including a legacy driver, is active; stop if sole-runner status
cannot be established. The adapter's reservation coordinates only its own
invocations and does not detect other drivers.

The private adapter records flushed intent, response, correlation, and
per-case outcome events outside Git. It retains its reservation after an
incomplete run: reconcile every ambiguous operation against authoritative state
before manual resolution, and never rerun the same journal. ORS-004 same-key
checks are deliberate within-case assertions, not a recovery retry. An offline
synthetic test does not verify deployment, live authorization, durability
through a host or storage failure, or another driver's concurrency.

## In-progress permissioned read tools

The [active plan](../../.azure/deployment-plan.md) selects current operations.
The [profile design and acceptance matrix](overlay/docs/order-resolution.md#permissioned-read-tool-increment)
owns tool policy and project-specific evidence. Dated results belong in the
change history.

### Opt-in hosted model and synthetic MCP reads

The API requires both `ORDER_RESOLUTION_TOOL_MCP_ENABLED=true` and
`ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED=true`; the hosted runtime also requires
the latter and its existing Foundry model/API configuration. Set the hosted
flag explicitly in the journaled publisher's environment; the publisher
includes the enabled flag in its publication identity. When newly enabling
the hosted path, leave these off until migration `0012` and runtime privileges
are verified on the exact candidate. Existing enabled flags do not authorize
a configuration change; follow the active plan.
The authenticated owner must have `workflow.read`, `Workflow.User`, and the
real tool-specific `Order.Support` or `Order.Supervisor` role.
Administrator or workflow membership alone does not grant tool permissions.

An authenticated API start creates an immutable, case/order/conversation-bound
grant in the owner-binding transaction, expiring at the earlier of the human
token expiry or five minutes. The workload-authenticated start claims the
original platform user/session/call tuple once. The real native model receives
only zero-argument tools; the host derives target identifiers from fresh API
authority. MCP independently authenticates the hosted workload and rechecks
the server-owned human grant, policy and synthetic mapping.

Synthetic reads, immutable execution receipts and server success observations
commit atomically. Exact retries return the same execution ID. Recovery can
retrieve an existing receipt for fifteen minutes after grant expiry, but
cannot create a new read, renew a grant, change the platform tuple or use
reviewer authority. Recovery never reenters the model for a committed receipt.
No human bearer, capability or credential enters workflow inputs, checkpoints
or forwarded headers. Existing delegated MCP remains default-deny without an
explicit verified resolver.

Focused regressions are `backend/tests/test_hosted_tool_authority.py`
(isolated PostgreSQL and native model/MCP loopback) and
`hosted-agent/tests/test_tools.py` plus `test_sdk_compatibility.py`
(receipt recovery and pinned SDK serialization). These are local/synthetic
checks, not evidence of live Foundry inference or Entra role assignment.

The overlay adds deterministic Order Resolution validation and proposal rules,
database-owned action records, a native `WorkflowBuilder` workflow that
auto-completes low-risk proposals and pauses approval-required proposals, and a
profile-specific React renderer. It reuses the copied FastAPI, PostgreSQL,
Compose, authentication, authorization, checkpoint, and lock-file
infrastructure.

The canonical nine-case fixture is intentionally not duplicated here. The
generator copies `scenarios/order-resolution/acceptance-contract.json` and
`scenarios/order-resolution/golden-cases.json` from merged PR #42, together
with `tests/test_order_resolution_contract.py`. Explicit
`--order-resolution-contract`, `--order-resolution-cases`, and
`--order-resolution-test` paths remain available for isolated generator tests.

The generated integration tests exercise the real FastAPI boundary, native MAF
workflow/checkpoint host, and PostgreSQL state. The runtime adapter executes
canonical `ORS-001` through `ORS-009` from the generated verification assets
and derives separate business and technical results from API, checkpoint, and
database observations rather than fixture expectations.

The profile-root backend adds an explicit PostgreSQL migration, request and
proposal stores, atomic decision persistence, an effect ledger, authorization
audit records, and a synthetic downstream destination. Consequential effect
identity binds case, proposal version, action, and destination. Native MAF
continues to own workflow checkpoints.

Hosted generation adds a protected FastAPI service boundary at
`/api/internal/hosted/v1`. The hosted runtime authenticates with its managed
identity for the API audience and the fixed `Hosted.Workflow.Invoke` app role,
then uses case-bound start/resume, read/proposal, approval/decision,
effect-projection, and completion routes. Opaque hosted
caller/session/conversation values are bound to authoritative case principals,
and every mutation requires a durable case-bound idempotency key. The API UAMI
is the sole PostgreSQL runtime principal; the hosted runtime receives no
database URL, TLS setting, credential, or role. Foundry owns hosted
conversation/checkpoint state, so hosted case checkpoint columns remain null.

The profile-root evaluation layer consumes the copied canonical golden cases;
it does not duplicate them. It runs deterministic business and technical
comparisons through MAF's native `Evaluator`, `LocalEvaluator`, `@evaluator`,
and `evaluate_agent()` APIs, then passes native results to the merged #39
readiness mapper. The generated evidence runner executes all nine scenarios,
writes revision-bound local artifacts, and invokes the independent readiness
validator. Deterministic results may pass locally while model quality, browser
evidence, and trusted producer provenance remain unverified.

The generated `hosted-agent` package is a separate Foundry Responses entry
point. It hosts a fresh native MAF workflow per request, uses the public
Foundry hosting checkpoint provider, and never attaches the API's local
`FileCheckpointStorage`. `HttpHostedBusinessStore` calls the protected API with
the hosted platform identity to verify a conversation binding that an
authenticated application command already established. The hosted platform
user is the API workload, not the human actor, and opaque Foundry correlation
cannot create owner/reviewer authority. Missing or mismatched owner/reviewer
bindings fail before any business read or write. The narrow
`HostedBusinessStore` lifecycle provides stable opaque hosted request
correlation, hosted decision claim, idempotent action, and business completion.
Normal hosted API composition loads
`order_resolution_hosted.bridge:build_workflow_host`, passing settings, the
application store, its authenticated-human authority binding adapter, and the
durable operation journal. That bridge creates/reconciles the server-selected
conversation, prebinds the authenticated owner or reviewer before Responses
dispatch, omits caller-supplied `agent_session_id` so Foundry owns the stable
session associated with the conversation, and exposes only async
`start(case_id, actor)` and `resume(case_id, actor, decision_command)`. There is
no generic `/runs` fallback. An identical authorized terminal resume reuses the
acknowledged operation without another Responses dispatch; conflicting intent
or an unauthorized actor fails closed.
The generator copies only the API bridge/client into
`backend/order_resolution_hosted` with a non-eager initializer and adds that
directory to the existing backend Docker context. The API does not import the
sibling hosted-agent source or install the hosting SDK; parity tests require
the backend and hosted copies to remain byte-identical.
Foundry still owns native checkpoint state; the HTTP contract carries no
checkpoint bytes or fabricated local checkpoint IDs. The copied
`scripts/foundry/publish_order_resolution_hosted.py` packages the generated
backend and hosted package for source-code deployment; it does not provision
resources or assign RBAC. Publishing requires an explicit Foundry project
endpoint and resource ID plus the model deployment and protected internal API
endpoint, app scope, and timeout. The publisher injects only that allowlist;
the hosted container receives no database URL, PostgreSQL credential, TLS
root, or database identity setting.
An opt-in generated container context and digest-pinned image publisher are
also available. They require a recorded fixed prior-version route and do not
change the default source-build deployment. A configured image digest is not
independent build provenance or proof of the running image; see the
[hosting procedure](../../.github/skills/azure-poc-deploy/SKILL.md#publish-a-hosted-agent)
for the route, reconciliation and validation limits.
The endpoint includes the frozen `/api/internal/hosted/v1` prefix, the scope is
the configured API application ID URI plus `/.default`, and the hosted version
identity receives only the `Hosted.Workflow.Invoke` application role.
The hosted requirements retain pinned `psycopg` only for the shared domain
model's runtime type import; hosted execution receives no DSN and opens no
database connection.
Its journal identity binds the target, agent name, archive, runtime, protocol,
entry point, model deployment, API target/scope/timeout, and hosted
configuration; a different reuse fails before create. Responses journals must
atomically distinguish a newly acquired claim from an existing pending record,
which is never replayed after restart or concurrency. After create, the
publisher uses the public version GET to return the hosted identity principal
and client IDs plus agent version identity before active readiness. External
authorization must grant that hosted identity only the protected API access it
needs, then rerun the same operation with `--require-active` without creating
another version. The API remains the sole PostgreSQL owner and performs the
idempotent prepare/decision/action/completion operations.

## Workflow Studio and isolated Test Tools

Order Resolution shows Workflow History, an always-visible structured Start
Workflow, Test Tools, real step timeline, Latest Output and caller-authorized
HITL. RAG Evidence, Run Metadata and protocol-debug panels are absent. History
search covers loaded rows only; selecting a case preserves an unsent draft.
New Run creates a fresh draft/idempotency key; failed submit retries reuse their
key. Current proposals and verified applied actions are distinct.

Protected versioned reads live under `/api/studio`: `cases` returns
`workflow-history/2`, `cases/{id}` defaults to `workflow-studio/1`, and
`cases/{id}/steps` returns `workflow-steps/1`. An opt-in
`cases/{id}?schema_version=2` view exposes the separately authorized decision
outcomes; v1 remains unchanged. Case-authorized `events` and `events/stream`
support versioned, commit-ordered replay and SSE reconnect. Migrations `0007`
and `0008` add durable event and native-executor records separately from
business state and Foundry checkpoints. Legacy coverage and incomplete stage
capture are explicitly labeled.

The Studio uses an AG-UI `AbstractAgent` as a read-only observer over the
authorized event stream. Its lifecycle describes the subscription, not a
workflow run; custom events contain validated durable records. It is not an
AG-UI server or verified CopilotKit transport.

`GET /api/studio/tests` loads the generated data-only rules catalog;
`POST /api/studio/tests/{case_id}/run` runs pure isolated proposal rules.
It requires existing bearer authentication and `workflow.read`, takes no
caller-supplied execution body and never calls ordinary submit/decide, Foundry
or business persistence. Eight fixture rows cover rules only; ORS-004/005/009
remain not covered. An approval-rule pass is not real distinct-actor approval.
These results are not live workflow output or Azure E2E evidence.

Observation delivery is frozen, bounded and idempotent; it never repairs missing
events by repeating an effect. Exact receipt counts are required. Fully captured
business failures remain failed with complete capture. Retry state is
process-memory-only and may be lost on restart. Native AgentServer/MAF
instrumentation remains intact. Triage, policy, resolution and HITL run in
real native executors; no reference agents or model calls are fabricated.
The transaction query under
`verification/queries` is an unexecuted inspection aid, not a privacy fix.

This reference-parity candidate is locally implemented, not deployed. Candidate
checks are tracked on [PR #62](https://github.com/ppenumatsa1/agent-blueprints/pull/62);
live authenticated UI, causal-chain/export destination verification and the SDK
privacy gap remain separate. Keep #65/#66 and **Approved / Not Validated**.

For the optional reusable, distinct-identity development reviewer, see the
[generated profile guidance](overlay/docs/order-resolution.md#optional-generic-development-reviewer).
The desired state is disabled by default; no live identity changes are
authorized by its local preview.

## Independent local verification

From the generated `backend`, use a disposable PostgreSQL database and select
the generated Agent A source explicitly so the loopback test does not skip:

```sh
export MAF_TEST_DATABASE_URL="<isolated-local-test-database-url>"
export ORDER_RESOLUTION_AGENT_A_SOURCE="$(cd ../hosted-agent/src && pwd)"
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m unittest discover -s tests -v
```

Only the real-provider evaluation is intentionally skipped when
`MAF_REAL_EVALUATION_ENABLED` is unset. Do not enable it without separately
verified authorization, target isolation, credentials, and provenance. Local
loopback tests use synthetic tokens and local HTTP, not Azure.

Then install the generated `hosted-agent/requirements.txt` in the test
environment and run the complete Agent A suite, as CI does:

```sh
cd ../hosted-agent
uv pip install --python ../backend/.venv/bin/python -r requirements.txt
PYTHONPATH="$PWD/src:$(cd ../backend && pwd)" \
  ../backend/.venv/bin/python -m unittest discover -s tests -v
```

These are local SDK and fixture checks, not live model or Foundry validation.
From each generated frontend, run `npm test`, `npm run build`, and
`npm run check-csp` and, with Chromium installed, `npm run e2e:local`,
`npm run e2e:history`, and `npm run e2e:studio`. The optional-adapters browser
tests retain evidence display, failure isolation, and ordinary approval
coverage; callback execution remains disabled as an interim control, not
completed isolated manual testing.
