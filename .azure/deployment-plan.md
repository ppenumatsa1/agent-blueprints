# POC 1: Order Resolution implementation and verification

## Current MCP and native identity batch

On December 10 at 16:46 CST, the user authorized deployment of the current
MCP/native identity changes to the existing Order Resolution POC and Smoke,
E2E, evaluations, Foundry and Application Insights telemetry checks, and
reports. Continue the approved implementation in the existing six-stage
POC lifecycle; native OBO, Toolbox and HITL checks are implementation and
testing dependencies, not another lifecycle or approval stage.

Use the existing environment, PostgreSQL and synthetic business data.
Preserve the deployed approval mode, case bindings, native durability,
idempotency and authorization while implementing the delegated path. Retain
existing controls. The selected POC may route to the qualified new version
for fresh synthetic cases without qualifying older pending cases. Do not
deploy an incomplete identity cutover, replay or modify historical cases,
weaken controls, or create unrelated resources. The rollout does not
authorize merging the source PR. Use the
authorized single-user test path; distinct submitter/reviewer acceptance is
deferred.

Qualify independently generated default and applicable profile candidates,
run selected CI/static checks, and publish only affected, qualified artifacts.
Then run fresh, authorized synthetic smoke/E2E cases, the selected evaluation
with its predeclared rubric and threshold, and privacy-safe telemetry checks.
Keep functional, security, evaluation and telemetry results separate.
Record exact working-tree/candidate provenance, deployment revisions,
digests and outcomes without claiming earlier checks cover newer changes.
Keep environment identifiers and private evidence outside Git.

Azure CLI and existing project access do not establish delegated frontend,
Alice/Bob, downstream resource, or admin-consent access. Identify concrete
identity/consent prerequisites when needed; user credentials, MFA and consent
remain user-controlled. A denied browser operation blocks that operation,
not independent authorized local or CLI work.

### December 11 checkpoint-backed review rollout

The existing isolated development POC runs source `e5e9583b8bd5ebbcb18986e6e6c58739d4a682de`.
Exact-source [readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/48885303761)
and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/48885303695)
passed. Migration `0013` and required runtime table privileges were verified.
The API revision suffix `poc-e5e9583-review` and Foundry `order-resolution:24`
each receive 100% of their traffic. The API image digest is
`sha256:2960cf687c7bcda686557ce1e78b2d050d36507e0f1d7c5b119a1ab2046a29dc`;
the hosted version pins the linux/amd64 manifest
`sha256:f0d8bc503ecec47d8f6cbcb331dc31d8c67634d58bba6bc88bfb0f08d41bad62`.
The web deployment and prior cases were left unchanged. The deployed source
was qualified on [#62](https://github.com/ppenumatsa1/agent-blueprints/pull/62);
later documentation changes do not alter the running images.

| Check | Result and evidence |
| --- | --- |
| Deployment smoke | **Passed.** Health returned `204`; the exact public OAuth discovery endpoint returned `200` with the intended resource. Unauthenticated MCP transport, business REST and case requests returned `401`. Container Apps exempted only that discovery path in addition to `/healthz`; the protected routes remained authenticated. |
| ORS-002 approval | **Passed.** In existing `app_users` mode, the same authorized user submitted and approved from a fresh request. The live trace shows delegated Toolbox and Business MCP authorization before the PostgreSQL checkpoint claim. The approval completed with one recorded decision, one action and one verified synthetic effect. |
| ORS-003 rejection | **Passed.** The fresh delegated check authorized the rejection without a payment read. The execution claimed one checkpoint and reached the rejection branch of the effect handler and then finish. PostgreSQL recorded one decision and zero actions or effects. |
| ORS-002 exact approval replay | **Passed.** One authorized replay returned `200` for the existing terminal outcome. Before/after PostgreSQL snapshots retained exactly one intent, claim, decision, action and verified synthetic effect, with no new operation or event rows. The correlated API trace showed only the decision request and database read. |
| Authorization scope | **Passed for selected single-user access and unauthenticated smoke.** The approved path exercised both Entra delegation hops and the case-bound synthetic payment read; its Toolbox result contained only authorization. An unauthenticated `401` is not a live wrong-reviewer or case-crossing denial. Those distinct-identity cases and the workload-identity fallback were deferred, not passed. |
| Foundry evaluation | **Passed.** `builtin.relevance` v15 scored both cases `5/5` against `3/5`, using sanitized observed order-summary events. That rubric did not score authorization, payment contents, or complete agent answers. |
| Telemetry | **Correlation passed.** App Insights correlated both reviews to the API revision, hosted v24 and exact source and showed Toolbox authorization before either claim. The browser preparation span was absent and portal rendering was not reverified. |
| Telemetry data handling | **Synthetic payload capture observed; deferred to production readiness.** The sampled spans contained model input/output fields and two tool arguments with synthetic case IDs. No JWT/bearer pattern or tested payment-field marker matched the scoped checks; this does not establish absence in unsampled telemetry. |

The POC owner accepted this synthetic payload finding as nonblocking.
Credentials and access tokens must not be exposed in any environment; the
existing safeguards, telemetry and trace correlation remain unchanged.
Track payload suppression and export verification under production readiness,
not as another POC gate. Keep trace selectors and private evidence outside Git.
The selected smoke, approval, rejection and replay checks are complete; do not
repeat live mutations or reopen historical cases for this disposition.

## Previous simplification and observability batch (reference only)

The approved local batch simplifies the six-stage POC flow, uses the existing
acceptance harness with separate verification and deployed revisions, removes
the custom Foundry deployment journal from the POC path, and improves selected
observability without changing the state model or identity architecture.
Implementation was qualified and deployed. Preserve all security checks, the nine
selected functional executions, isolated ORS-004, and the five unresolved
historical operations. Historical plans below do not authorize the current
batch or impose their superseded implementation choices. Independently
generated default and Order Resolution API/web images and the generated
hosted image built locally. API and hosted import checks passed. Local
qualification is not a substitute for exact-head CI and security.

The user approved deployment of this combined batch. On December 9 at
15:24 CST, the user also authorized the nine fresh synthetic functional
executions on `a334b23` and Foundry v23. The existing harness uses `app_users`
approval mode, a single run owner, bounded parallelism, and isolated ORS-004.
Fresh Foundry and App Insights reads, browser-ingestion assessment, and
model/tool and evaluation preflight are in scope. No evaluation execution,
ingestion or permission changes, or redeployment without the applicable
separate approval. The five historical operations must not be replayed.
Report functional, security, evaluation and telemetry outcomes separately;
retain private evidence outside Git and keep #62 draft.

Candidate `a334b23` passed exact-head
[readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/48370830951)
and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/48370831170).
The hosted agent and API both package the observability change; the web
image and database are unchanged. Reuse the existing web deployment.

The approved rollout is live: Foundry version 23 is active on the fixed
100% route, and the API revision `p1-a334b23-714134` is ready on 100% traffic.
Readback confirmed the candidate source and pushed digests, unchanged hosted
principal and endpoint settings, and unchanged unrelated API settings.
Live API smoke returned 204 for health and 401 for a protected route without
credentials. No app submissions were made during rollout. The subsequent
verification below did not change the deployed components, configuration,
permissions, or routing.

### December 9 live verification

The generated `a334b23` acceptance harness used the admitted `app_users`
actor, concurrency capped at two, and isolated ORS-004. All nine initial
submissions were attempted. Eight executions passed; ORS-004 was
**unverified**, and the harness exited 1. Earlier baseline passes are not
evidence for this run. #62 was read back open and draft at `a334b23`.

| Execution | Expected | Observed |
| --- | --- | --- |
| ORS-001 | Automatic completion with one effect | **Passed:** one claim, effect, and terminal event. |
| ORS-002 | Pause, authorized approval, then one effect | **Passed** in shared-user POC mode: one recorded decision, claim, effect, and terminal event. Distinct actors were not verified. |
| ORS-003 | Pause, rejection, escalation with no effect | **Passed** in shared-user POC mode: audit confirmed rejection, no claim or effect, one terminal event. Distinct actors were not verified. |
| ORS-004 | Observe same-case replay before and after completion, with one outcome and one effect | **Unverified:** the first HTTP 200 did not establish `created` and `execution_complete=false`. The harness stopped this case before either same-key replay. No idempotency pass or duplicate effect was established. Do not replay the submission. |
| ORS-006 and ORS-007 | Fail closed for missing and conflicting policy evidence | **Passed:** both explicit failures; no pause, authorization, claim or effect. |
| ORS-008 (three executions) | Fail closed for digest-invalid, expired and non-applicable evidence | **Passed:** all three failed explicitly with no decision, claim or effect. |

| Verification | Result and remaining work |
| --- | --- |
| Application Insights | **Passed for sampled API-to-hosted propagation, native MAF workflow/executor hierarchy, and linked HITL resume.** Four fresh operations contained exact-revision API/v23 signals. No old `workflow.run` wrapper in the sample. Browser and actual model/tool/token visibility were not demonstrated. |
| Foundry portal | **Fresh visibility verified; portal-only version confirmation unverified.** Trajectories matched three exact App Insights selectors, with two starts (21.92s and 22.22s) and a resume (10.12s). Spot checks showed `foundry.invoke`, authorization, and start/resume bindings. The list showed v23, but those detail roots showed `order-resolution:22`. A targeted App Insights check of the same traces found version 23 on all three platform requests and all three app hooks; the hooks also reported `a334b23`. None of the six queried records had `order-resolution:22` in its agent ID. This corroborates the v23 route readback without establishing the source of the portal label. The fourth selector was not inspected in Foundry. |
| Span timing and duplication | The historical v22 platform, app hook, and native workflow spans lasted 9,188, 875, and 7,766 ms; all 233 span IDs were unique. Two v23 app hooks lasted 1,083 and 945 ms, and their native workflows lasted 8,784 and 8,408 ms. The workflows started about 0.94 and 0.91 seconds after the app spans ended. The pinned [Responses SDK create hook](https://github.com/Azure/azure-sdk-for-python/blob/azure-ai-agentserver-responses_2.4.0/sdk/agentserver/azure-ai-agentserver-responses/azure/ai/agentserver/responses/hosting/_orchestrator.py#L4013-L4129) closes at `response.created`, not asynchronous workflow completion. Treat the platform and app spans as separate scopes; do not extend the app duration to imply it encloses later work. |
| HTTP 404s | **Partially classified.** In the historical trace, the task-item miss was followed by task creation and successful reads; two state-store metadata misses preceded store creation. Two state item misses remain unclassified because the redacted export does not establish which keys or caller expectations were involved. Effect and finish callbacks returned 200. The pattern recurred on three fresh starts (five GET 404s each); resume had one state GET 404. Retain all diagnostics, not a blanket initialization exception. |
| Browser ingestion | **Blocked on the deployed build.** App Insights requires Entra ingestion, CSP blocks the direct origin, and no authenticated same-origin relay exists. A bounded, allowlisted Web/API relay using the existing `/api/` forwarding and API managed identity is the supported direction to verify; it requires code/security review and separate deployment approval. No CSP, local-auth, role, or resource changes. |
| Model/tool and evaluation | **Blocked, not run.** Both tool opt-ins, the existing `gpt-4.1-mini` judge deployment and `builtin.relevance` v15 were verified. An admitted Alice session and the exact tenant/synthetic-order binding were not. Confirm both with existing access before one fresh summary-only probe, without a decision or effect. Verify the actual tool lifecycle and model/usage traces. The prepared inline evaluation requires sanitized real `tool.observed` data and separate approval to execute; require relevance of at least 3/5, not a fixture or replay. |

Functional output and trace selectors are retained in the private session
checkpoint, not in Git. No case, historical operation, or evaluation was
replayed. The six-stage POC policy and the selected procedures are unchanged.

| Timing | Measured result |
| --- | --- |
| Exact-head qualification | Readiness 4m17s, security 4m47s; overlapped. |
| API rollout | 2.43s patch acknowledgement; 73.44s to verified readiness. |
| Approval and preflight | Deployment checkpoint at 12:22 CST; fresh functional approval at 15:24 CST; harness started at 15:27:09 CST. Approximately 3h02m separated deployment checkpoint and live authorization, and about 3m from live authorization to harness start. These intervals are not execution time. |
| Functional execution | 15:27:09.055-15:29:33.861 CST, 144.81s wall clock. |
| Parallel investigation | Browser preflight 4m26s; historical trace investigation 7m32s; model/evaluation preflight about 8m32s elapsed; Foundry portal 8m11s. These intervals overlap; do not add them as a serial total. |
| Sampled telemetry availability | App Insights event timestamp to approximate ingestion time was 4.77-17.90s for the six checked invocation records. This includes span time and is not a complete ingestion-delay measurement for the nine cases or for Foundry. |
| End to end | More than 3h18m from the candidate commit to the harness ending, before remaining verification and reporting. The 15-minute target was exceeded and complete acceptance was not demonstrated. |

The earlier Package 1 baseline `1acb85c` (hosted v21 and matching API/web)
passed all nine selected executions. This correction does not change approval,
rejection, authorization, idempotency, or recovery. The prior plans and
revision-bound evidence are archived privately. The [POC policy](../factory/maturity/poc.yaml)
and selected [POC procedures](../.github/skills/azure-poc-deploy/SKILL.md) apply.

### Browser timing follow-up

A December 9 operation from the acceptance CLI contained 47 successful
managed-identity dependencies, 98 storage and six task dependencies, and
no browser rows. That invocation did not start in the browser. The deployed
frontend also had no producer wired to its optional trace context hook.
Preserve infrastructure diagnostics, including failed dependencies.

The local candidate measures prepare-to-send time for actual browser submit
and decision requests. The existing authenticated API emits one bounded
`browser.request.prepare` span in the same trace after a successful
same-origin write. It carries no URL, payload, user identifiers, or supplied
trace identifiers of its own. The span is an API-relayed measurement, not a
browser root, page view, or end-to-end network timing. Azure Monitor spans
and metrics use the existing API identity when `AZURE_CLIENT_ID` is set.
There is no collector endpoint, ingestion change, role grant, or new
resource.

Local validation passed in independently generated default and Order
Resolution projects: 31 backend telemetry tests and 31 focused web tests
per project, backend lint and formatting, web production builds, and both
API and web container builds. Live export and portal placement remain
unverified.

On December 10 at 10:14 CST, the user authorized deployment of this
correction. Change only the existing POC API and web images and normal
revision/source metadata after exact-head readiness and security pass.
Use one release owner. Update API first: the current web sends no timing
header, so that mixed pair retains existing behavior. Keep the existing
hosted v23 route, identities, App Insights settings, infrastructure and
security configuration. Verify digest, health, routing and unauthenticated
denial. Keep #62 draft. This deployment authorization does not authorize
new live business submissions or evaluation. A fresh authorized browser
action must show `browser.request.prepare` alongside API and hosted
workflow spans; CLI traffic and denied requests must emit no browser span.
Do not replay historical operations.

**Deployment result, December 10:** `ca7b6cd` passed exact-head
[readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/48590530277)
in 3m50s and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/48590530794)
in 4m22s; the runs overlapped. Parallel image publication and registry
digest readback took 11.87s.

| Component | Live revision | Result |
| --- | --- | --- |
| API | `p1-ca7b6cd-7542b9` | Healthy at 100% traffic, digest verified; 64.02s from update to verified smoke. |
| Web | `p1-ca7b6cd-fc60c7` | Healthy at 100% traffic, digest verified; 75.09s from update to verified smoke. |

Both apps returned 204 on `/healthz` and 401 on unauthenticated case
reads. The served web bundle contains the browser timing header; CSP and
cache headers remain present. Readback matched the previous identities,
configuration, and scale settings. App Insights returned telemetry tagged
with the new API revision. Hosted v23 was not redeployed. Deployment smoke
completed at 10:24:16 CST. Actual browser span export and portal placement
were not verified by deployment smoke.
The deployment result does not qualify as complete end-to-end verification.

**Fresh web verification, December 10:** One authorized synthetic ORS-001
submission at 14:51:43 CST completed without approval; the Web UI confirmed
execution complete at 14:52:06 CST. The same operation appeared in App
Insights and Foundry. App Insights recorded API `ca7b6cd` (HTTP 200;
14.981s), hosted v23 and native workflow stages. Foundry rendered the
matching trace and listed v23.

The browser timing check **failed**: App Insights returned 232 spans for
the operation but no `browser.request.prepare` after five minutes. The
deployed API named the submit span `POST /cases`. Its middleware uses the
same matched route to gate the timing span, but the allowlist requires
`/api/cases`, so the route check excludes this submit. Live receipt of the
timing header was not independently verified. Use the actual mounted router
in a regression test when correcting the route check, preserving the
authentication, same-origin, bounded-value, and success requirements.
Keep the trace IDs and detailed evidence in the private session checkpoint.
No replay, deployment, or configuration change was made during this check.

## Phase 4: final live benchmark

The user authorized a controlled benchmark of `6e0aa13` at 20:10 CST on
December 8, 2026: reuse its passed exact-head checks, verify the existing POC
environment and deployed revision, deploy only changed runtime components if
necessary, and attempt the nine fresh synthetic executions using the private
parallel driver with ORS-004 isolated. Keep the existing shared-user approval
mode and verify the admitted actor and sole-runner condition before submissions.
Collect independent Foundry and Application Insights evidence concurrently
when selectors are available; report any missing telemetry or case evidence.
If there is no runtime change, retain deployed components per `poc.yaml` and
record both source revisions. Do not waive the driver's revision binding or
manufacture candidate deployment/telemetry evidence.

No Azure configuration, RBAC, database, or infrastructure changes; no new
evaluation, replay of the five historical operations, or Golden Path
promotion. Report qualification, approval wait, orchestration, deployment,
functional verification, telemetry ingestion, and reporting separately.
Retain evidence outside Git and leave PR #62 draft.

### End-of-day outcome

The controlled live benchmark is **blocked**, not passed. The diff from the
live API/hosted source `c825b13` to benchmark candidate `6e0aa13` changes CI,
verification tooling, and docs only. The API image and hosted publisher do not
package the changed tests. No runtime was affected, so the POC policy calls
for reuse, not republication or redeployment. The candidate's exact-head
[readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/48197735118)
and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/48197735152)
passes were reused. PR #62 stays draft at `6e0aa13`.

| Item | Result |
| --- | --- |
| Deployed source and health | Passed read-only. Foundry v22 reports `c825b13`, is active on its fixed 100% route, and matches the archived digest and identity. The digest-bound API reports `c825b13`, is healthy at 100%, and its template, identity and configuration match. Web remains on its previously verified `1acb85c` revision with unchanged configuration, template and identity; its active revision is healthy. Public smoke returned HTTP 200 with CSP/no-cache and HTTP 204 on `/healthz`. |
| Publication and deployment | Not applicable: no affected runtime. Zero pushes, redeployments, or Azure configuration changes. No database or identity changes. |
| Nine functional executions | Blocked before any reservation, credential read by the driver, or submission: both the private driver and generated harness require the exact candidate to be the deployed source. None of the nine ran, including ORS-004; no replay or revision override. Prior baseline results remain separate. |
| Application Insights | Baseline only: five matches for the retained ORS-002 journal selectors, including source-marked rows. No fresh `6e0aa13` telemetry or measurable ingestion delay. |
| Foundry | Existing Order Resolution Traces view and trace panel rendered. Exact baseline resume lookup did not complete because focus changed during search; no exact trace match was established. No Phase 4 functional trace selectors were generated. The claimed tab was released in place. |

| Timing | Actual or disposition |
| --- | --- |
| Qualification | Readiness 3m15s and security 3m47s overlapped; 3m57s from candidate commit to gates complete, including 10s commit/push/event handoff. Security wall time improved 4m31s from the 8m18s baseline. |
| Approval | 1h28m53s from qualification completion at 18:41:39 CST to live approval at 20:10:32 CST; included in the end-to-end clock. |
| Live preflight and orchestration | 3m32s from approval to the first live read, including scope, diff, and tooling checks. Authoritative reads took 21.09s; the separate hosted-source read and public smoke took 7.08s concurrently. The App Insights baseline query took 10.27s, overlapping Foundry observation. |
| Deployment, verification, reporting | Deployment did not run (0s; no runtime change), not a 4-minute deployment measurement. New E2E and ingestion are blocked, not zero-duration passes. Last live evidence arrived at 20:16:25 CST, already 1h38m43s since implementation completion; reporting started at 20:16:37 CST and its elapsed time is retained in the private timeline. The 15-minute target was exceeded on elapsed time and verified completion was not achieved. The prior 14m33s of measured qualification, deployment and functional work excluded unresolved telemetry and waits, so it was not a complete end-to-end benchmark either. |

Preserve the adapter, offline recovery tests, and read-only observations in the
private handoff's `phase4-acceptance` directory. No active run or new write
journal was created. Do not promote the adapter to the Golden Path.

**Next-session backlog:** review adapter maintainability and reusability,
including how to prove and record a verification-only candidate against an
unchanged runtime without weakening revision checks; Order/Customer/Payment
API and FastMCP architecture; agent identity vs. delegated identity vs.
Foundry Toolbox; remaining observability gaps; MAF Python Golden Path
consolidation. No work on these items was started in this closeout.

## Phase 4: implementation and CI qualification history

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
The historical revision-bound rollout drivers remain unchanged; no live case
was submitted.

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
with three skips. Those runs predated the dependency cache and did not establish
a matched warm/cold benchmark.

The matched dependency-cache benchmark on `04b5040` passed all 14 readiness
jobs and 16 security jobs on both attempts. Cold/miss readiness was 3m53s and
security 4m16s. Warm/exact-hit readiness was 3m18s and security 3m45s; the
sequential rerun API handoff added 8s, making the combined warm interval 3m53s.
All three generated dependency caches were absent and saved on attempt 1,
then restored with identical keys on attempt 2. Both used fresh hosted runners
with image `ubuntu-26.04` version `20261129.15.1`; Docker layers were uncached.
The six shard queues were 1-2s cold and 2-3s warm. The profile critical path
fell to 3m40s cold and 3m06s warm; hosted tests ran independently in 1m22s
and 1m26s. Against the 8m18s baseline, the combined qualification reductions
were 4m02s cold and 4m25s warm. This is one matched pair, not a statistical
estimate of cache benefit: profile dependency setup including cache restore
was 7s on both attempts, while test-time variance explains much of the
wall-clock difference. The 5-minute CI/security goal passed on both attempts.
The full isolated root suite now passes 135 tests with three existing skips,
including fail-closed missing/failed/skipped/cancelled shard checks.

The candidate-scoped deployment-owner adapter and its tests are retained
outside Git in the existing private handoff's `phase4-acceptance\tooling`
directory. Twelve offline driver tests and three scheduler tests passed,
with lint and formatting checks. The adapter verifies its selected source
revision against the imported generated harness and selected acceptance inputs,
reserves one active run, and durably serializes intent, acknowledgement and
per-case evidence. An interrupted or uncertain write retains its reservation
and journal for authoritative reconciliation; it is never automatically
replayed. ORS-004 is exclusive within the batch, and an unavailable
pre-completion replay boundary is unverified rather than passed.

Before any separately authorized live run, the deployment owner must
independently verify the deployed revision/route and confirm that no legacy
driver or other runner is active. The adapter's lock does not coordinate
unrelated scripts, and supplied revision evidence establishes consistency,
not independent proof of Azure state. These checks do not authorize any live
operation. The original five unresolved operations remain untouched.

Release preparation retains native concurrent affected-image builds and
read-only preflight while CI runs. Use native process-completion notifications
and collect immutable results before the deployment-owner handoff; avoid
fixed post-completion sleeps. No extra release orchestration layer or redundant
Compose image transfer was introduced: isolated Compose jobs already reuse
their API image for migration/start, and moving images between hosted runners
would add export/transfer work. Registry publication and dependent hosted-route
then API updates remain behind separate approval and exact-head checks.

Private benchmark evidence is retained outside Git under the existing
`agent-blueprints` handoff root as `phase4-ci-benchmark-04b5040.json`.
No approval wait occurred within these implementation-only CI attempts;
the live rollout hold is a separate, ongoing authorization boundary.
Publication, deployment, actual live verification and Foundry-rendered telemetry
remain unverified. Their future approval, orchestration and ingestion intervals
must be recorded before claiming the 15-minute end-to-end target.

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

## Historical Package 1 scope and approval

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

## Historical Package 1 qualification and rollout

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
