# Order Resolution generation overlay

This explicit profile is copied over the independently owned MAF workflow
blueprint by `scripts/instantiate_maf.py --profile order-resolution`.
It is application source, not a registry, plugin system, specification
compiler, or shared runtime dependency.

## Maturity evidence

Use the [central maturity catalog](../../factory/maturity/README.md) and
[MAF mapping](../../blueprints/maf/maturity-mapping.md) for neutral outcomes
and framework evidence. For this application, POC 1 is one synthetic
Order Resolution flow through its protected API and native workflow to an
observed terminal result, with the approval and effect controls required by
that scenario. POC 2 adds capabilities required by this project, such as the
permissioned read-tool increment below; it does not waive controls already
required by POC 1. The overlay's documented tests are candidate evidence.
Current hosted deployment and live acceptance remain unverified.

For a selected full rollout, verify ORS-001, ORS-004, ORS-006, ORS-007, and
every ORS-008 variant. Narrower work uses the scenarios selected by its plan.
Use the [canonical cases](../../scenarios/order-resolution/golden-cases.json).

For the selected shared-user POC, a check, evaluator, or reviewer separate from
the application or model assertion compares each selected case with canonical
business and technical expectations and each applicable denial with its
predeclared expectation. Use observed state, applicable decision audit and
native-pause evidence, and claim, effect, and terminal-event records. Preserve
each case's expected counts. Pending status alone does not prove a native pause
or that no action occurred before the decision. Compare each ORS-008 variant
separately and the aggregate fields across all three. Record actor mode,
verifier and independence limits, actual outcomes, environment, source and
deployment revisions, image digest, and evidence references. Mark missing
evidence unverified. A separate human reviewer is not required for this scoped
check.
The all-nine evaluator cannot accept this selection with shared-user decisions.
These results do not establish canonical distinct-actor conformance or
independent human oversight.

## In-progress permissioned read tools

The following status is a historical checkpoint, not the current deployment
selection. See the [active plan](../../.azure/deployment-plan.md).

At that checkpoint, an approved **local** increment for two
permission-controlled synthetic read tools and four demo actors was in progress.
Source was uncommitted on baseline `8166f213`; final integration and live
behavior were unverified, and exact-head CI/security had not run. See the
[profile design and acceptance matrix](overlay/docs/order-resolution.md#permissioned-read-tool-increment)
for policy, trust boundaries, timeline, identity-as-code and generated artifact
requirements. The disposable four-case proof used fixture model responses,
identities and policy with real loopback MCP transport and PostgreSQL, not
live inference or Entra. PR #62 intake readiness success and the Dependency
Review HTTP 403 followed by a successful security-gate rerun apply only to
baseline `8166f213`. Partial local test results do not prove the final
candidate. An earlier Chromium history v3 assertion failure was fixed; latest
isolated fixture history and studio tests passed for both generated candidates,
as did default Compose smoke with teardown and separate origin-security (3)
and profile signed-out (1) browser tests. An earlier offline hosted image build failed
because the approved proxy lacked the then-locked package and a separate official
index attempt encountered Docker TLS failure; startup was not run for those
failed builds. A separate private Dockerfile/wheelhouse passed offline build and
non-root startup, not a build of the unchanged repository Dockerfile; exact-head
image verification remains unverified. The later owner-approved downgraded
hosted build passed through the approved proxy without cache, preserving TLS
and hashes; `pip check`, mocked non-root server construction and 142 SDK tests
passed offline. It is local evidence only. The hosted application-authorized
path below replaces capability headers; deployment and live inference were
unverified. Historical next action: verify the independent offline image's
inherited pip advisories, resolve blockers, rerun affected tests and run exact-head
CI/security. No Azure operations were performed for this increment. Selected
cloud operations require applicable scoped authorization; an existing
authorization can cover work within its recorded limits.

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
