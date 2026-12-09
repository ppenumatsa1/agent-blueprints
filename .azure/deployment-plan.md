# POC 1: ORS observability correction

PR #62 remains draft. Baseline `1acb85c` (hosted v21 and matching API/web)
passed all nine selected executions. This correction does not change approval,
rejection, authorization, idempotency, or recovery. The prior plans and
revision-bound evidence are archived privately. The [POC policy](../factory/maturity/poc.yaml)
and selected [POC procedures](../.github/skills/azure-poc-deploy/SKILL.md) apply.

## Phase 4: performance implementation and release hold

The user approved implementation and CI verification, not publication, Azure
deployment, or live submissions. Preserve draft #62 and the functional and
security coverage above. Split independent CI checks into isolated parallel
jobs with a fail-closed `maf-independent` aggregate; optimize authorized
release preparation, bounded E2E scheduling, and concurrent telemetry
collection where supported. Defer security polling redesign, affected-component
CI narrowing, browser ingestion, remaining observability corrections, and
API/MCP and identity redesign.

Complete the measured profile critical-path correction by running hosted tests
in a separate isolated shard rather than after backend tests. Preserve every
command and completion/evidence requirement. Use a pinned native GitHub Actions
download cache for the generated Python/npm dependencies, keyed by platform,
shard and dependency manifests; never cache virtual environments, credentials
or evidence. Qualify cache-miss and exact-key cache-hit runs at the same head
to establish a real dependency-cold/warm CI comparison, including cache overhead.
Implement the private parallel driver's journal and recovery integration offline
before enabling the scheduler for any future separately approved live run.

One integrator owns shared check contracts and the candidate; one deployment
owner controls any later approved Azure actions. Acceptance requires equivalent
default and profile generation, checks and evidence; failure and skip handling;
affected local build, lint and tests; exact-head CI and security; and comparable
cold/warm CI timings where both states can be established. Database migrations,
live E2E, telemetry ingestion, image publication and deployment do not apply to
this implementation-only qualification and remain unverified until separately
authorized. No contract or maturity policy change is selected. If a changed
generator or blueprint requires independent default and profile builds, run them
outside the checkout. Record functional, security and telemetry results
separately without importing unselected maturity controls.

Measure from implementation completion through verified deployment, including
queueing, approvals, handoffs, publication, verification and telemetry delays;
record concurrent intervals without double counting. Targets are 5 minutes
CI/security, 4 minutes publication/deployment and 6 minutes verification and
reporting, with 15 minutes end-to-end. Treat targets as goals, not authorization
to bypass checks. Preserve the existing hosted publication and route before
dependent API deployment, and reconcile ambiguous writes before retry.

For a future selected rollout, the integrator can generate clean, revision-bound
build contexts and build independent affected images concurrently with CI.
Preflight and other read-only checks can run concurrently when authorized.
The deployment owner collects their results, applicable exact-head checks and
scoped approval before any registry push or deployment. Record build inputs,
image identities and actual readiness; do not treat an image label alone as
source provenance. The existing general Azure deploy script can provision and
change RBAC, so do not substitute it for an existing-resource-only release.
Independent telemetry collection may overlap selected cases once their exact
selectors are available; report each destination and incomplete evidence
separately.

Local qualification so far: the independent default and profile API/web
images built using the user's package-feed proxies after direct PyPI and npm
downloads failed. Both API imports passed without network access. The final
generated profile passed 54 acceptance tests and its Ruff checks. The CI and
security-gate contract suite passed 11 tests in an isolated Linux container;
the Windows run exposed Bash and temporary-path incompatibilities. Telemetry
collection passed 15 local tests. These are not exact-head CI or live results.
The existing private rollout driver requires thread-safe journaling before it
can enable the new parallel scheduler; no live case was submitted.

Exact-head qualification of `85e358986e56de4387bdd83bbd3bb66fed32dc4d`
passed [readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/48192665491)
in 5m23s and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/48192665489)
in 5m51s. Against the prior `c825b13` runs (8m07s and 8m18s), these are
single-run reductions of 2m44s and 2m27s respectively, not a controlled
benchmark. The profile shard ran for 5m09s, including 4m34s in generated
profile tests, and was the readiness critical path; its initial runner queue
was 2s. The 5-minute CI/security target was not met.

The earlier `942cb81` readiness run failed its stale supply-chain test and
security failed the dependent CI-evidence check; individual scanners passed.
The corrected head verifies both generated-project mappings and requires the
guard before the locked install. The full isolated root suite passed 134 tests
with three skips. Hosted runners have no configured persistent dependency or
image cache, so a matched warm/cold benchmark is not established.

Parallel live execution remains blocked: the revision-bound private driver
needs atomic reservation, thread-safe durable journaling, cross-invocation
isolation and partial-failure reconciliation, tested offline against a matching
candidate before use. Publication, deployment, actual live verification and
Foundry-rendered telemetry remain unverified and require separate authorization.
Approval waits, orchestration delays and telemetry ingestion for a future
rollout are not yet measured; do not claim the 15-minute end-to-end target.

## Final rollout result

The user approved the hosted/API rollout of `c825b13` and the selected
live cases and one scoped Foundry evaluation on December 8, 2026.
[Exact-head readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/48179215571)
and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/48179215544)
passed and were reused. Hosted v22 is active on the fixed 100% route.
The digest-bound API revision `p1-c825b13-3f4884` is healthy on 100% traffic.
Web, identity, security configuration and database were not changed.

| Area | Result |
| --- | --- |
| Functional | Smoke and intermediate ORS-001/002 passed. Final 9/9 passed, including three ORS-008 variants. Parallel ORS-004 initially returned terminal too early to test the pre-completion replay. One isolated fresh case passed both replay boundaries and produced no duplicate terminal event. The earlier key was not reused. |
| Application Insights | Three exact candidate operations verified. All 472 marked HTTP dependencies had matching sanitized name and data templates, including 135 `/msi/token` calls. Eleven 404s remained visible as failures. API-to-hosted and native workflow parents and the HITL resume link were verified. |
| Foundry trace rendering | Blocked: Edge was online, but Browser Use cancelled discovery of the verified Traces tab. Exact trace selectors are retained privately. App Insights evidence is not a Foundry rendering pass. |
| Model, tools, usage and evaluation | Blocked: Alice's direct roles are verified, but a usable Alice session and live synthetic order binding were not established. The existing Foundry project, judge and `builtin.relevance` preflight passed. No tool probe or evaluation ran; the prepared evaluator requires real authorized, sanitized observations. |

Phase timings: parallel hosted/API builds 4.98s/4.36s; ACR pushes
18.66s/18.86s; hosted publication 31.95s; route cutover 6.83s; API
deployment/readback 69.91s; smoke 14.63s; intermediate cases 35.57s; final
batch 164.97s plus isolated ORS-004 26.10s. The five unresolved historical
operations were not replayed. Keep exact digests, case selectors and
verification journals in the private rollout report.

## Scope and approval

- Correct the hosted Azure Core and HTTPX dependency names at export, using
  allowlisted path templates only. Never emit absolute URLs, sensitive
  identifiers or query/header/body data. Retain all 404s and other genuine
  errors, slow calls, retries, unknowns, native stages, real parents and
  async/HITL links.
- Retain Foundry checkpoints and PostgreSQL business state and events. Keep
  routine dependencies unless safe removal is demonstrated; filter the view
  instead. Keep native MAF spans and metadata-only GenAI telemetry. The
  retained 404s classify as 20 state-item, 18 state-store and nine task-item
  misses. The parent projection shows 38 under agent invocation and nine
  under workflow invocation. This does not distinguish an expected lookup
  miss from a failed required read; retain all 47.
- Deferred: browser ingestion and authenticated forwarding, individual
  404 classification where evidence is absent, identity redesign (agent,
  delegated identity or Foundry Toolbox), and Order/Customer/Payment API and
  FastMCP architecture. Do not suppress failed dependencies, weaken CSP, or
  treat W3C propagation alone as exported browser telemetry.
- Only the integrator publishes or performs live operations. Select the exact
  qualified #62 head and affected component set in the private release record.
  **Obtain separate scoped approval before publication, Azure writes or live
  submissions.** A passing check or earlier deployment does not authorize them.

## Qualify, deploy and verify

1. Run affected local build, lint and pinned real-exporter/privacy regressions
   outside the checkout where applicable; run exact-head CI/static analysis and
   applicable security/readiness checks. No schema or database dependency change
   is selected. Reuse evidence for unchanged components without extending it to
   changed code or claiming independent provenance.
2. Compare candidate build inputs with the deployed baseline, then push and
   update only affected images in the existing ACR. The hosted and API images
   both package the shared model/tool stage. Reuse an unchanged component
   only with applicable evidence. Preserve the web, identities, TLS, scaling
   and unrelated settings in this rollout.
   For hosted publication, use the digest-pinned journaled publisher and verify
   creation, identity and fixed routing separately. Reconcile ambiguous writes
   before any safe retry. Preserve compatibility and verified recovery points.
3. Smoke, then run ORS-001 and ORS-002 as intermediate evidence in `app_users`
   mode. Run one synthetic order-summary model/tool probe only after the
   authorized actor's effective access and the exact tenant/order binding are
   established. Alice's direct `Workflow.User` and `Order.Support` assignments
   were verified; her live admission and binding for `synthetic-order-001`
   were not. Use Alice's approved signed-in session and a verified order;
   do not create or grant anything to resolve an unverified prerequisite.
4. Query Foundry and Application Insights concurrently and verify each
   independently. Compare matched noise, final dependency names and data, retained errors,
   latency, stages, real parent/link IDs and executed model/tool turns. Record
   the significance of state/task 404s as verified or unresolved, not presumed
   harmless. Before final acceptance, obtain nine fresh synthetic execution
   results for this rollout: ORS-001/002/003/004/006/007 and three ORS-008
   variants. Require audited approval/one effect, rejection/no effect,
   same-key replay/one effect and fail-closed policy results. The intermediate
   subset is not final acceptance. The five historical operations stay frozen.
5. After separate evaluation execution approval, use the
   [Foundry relevance configuration](../profiles/order-resolution/backend/evaluations/foundry-summary-relevance-0.1.0.json)
   and its one synthetic order-summary case. Capture ordered `tool.observed`
   records from the authorized Studio API and project only `tool`, `state`,
   and `reason` into the inline evaluator response. Never replace missing
   observations with fixture answers. Check the expected tool and successful
   lifecycle independently; require the built-in judge's passing relevance
   result. This evaluates the tool observation's relevance, not raw model
   answer quality or business correctness. The selected project accepted a
   data-plane read and listed its existing `gpt-4.1-mini` deployment. Judge
   inference, evaluator execution and resulting score remain unverified.
6. Record functional, security, evaluation and telemetry outcomes separately
   with source/revisions/digests, actual phase times, bottlenecks and remaining
   gaps. Run available authorized evaluations; unavailable coverage is not a
   pass. Keep private evidence and cumulative Central-time milestones out of Git.

No new resources, evaluation execution, or grants without specific approval.
No schema changes, historical repairs, factory instruction/skill/maturity
changes, or unrelated CI/UI work.
