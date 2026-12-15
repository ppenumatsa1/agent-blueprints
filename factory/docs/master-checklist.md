# Master checklist and implementation plan

This is the current project tracker. The [Order Resolution POC plan](../../golden-paths/workflows/maf/order-resolution/deployment/plan.md)
selects its operations, dependencies, and checks. The
[POC](../maturity/poc.yaml) and
[Prototype](../maturity/prototype.yaml) policies define their maturity
requirements; the [readiness contract](readiness-contract.md) governs selected
formal readiness assessments.

## Current work

- **Order Resolution application-owned authentication ([#69](https://github.com/ppenumatsa1/agent-blueprints/pull/69)):** The public template must not deploy Container Apps Easy Auth.
  Keep HTTPS and the existing Python token, scope, role and case policies.
  The compiled infrastructure contracts and 14 focused Python authentication
  and authorization tests passed with isolated fixtures. The isolated serving
  API had no platform auth configuration and rejected anonymous protected
  requests directly and through the SPA. Business MCP rejected anonymous
  initialization.

- **Order Resolution public app bootstrap ([#69](https://github.com/ppenumatsa1/agent-blueprints/pull/69)):**
  Pass the verified review Blueprint scope to the API and retain the assigned
  reviewer default; explicitly select `app_users` for the authorized isolated
  POC. Keep the Business mount distinct from its `/mcp` transport endpoint.
  The isolated rollout verified distinct-user and same-user approval and
  exercised the protected Toolbox target with authorized and denied users.

- **Order Resolution hosted summary admission ([#69](https://github.com/ppenumatsa1/agent-blueprints/pull/69)):**
  Set both existing tool flags for an explicitly selected hosted summary
  rollout; leave them disabled by default. The first isolated live requests
  failed before case creation. The corrected isolated rollout verified Bob's
  payment read, Alice's actual protected-tool denial, and the MAF order read
  without adding user rights. App Insights correlated sampled decision
  traces. The accepted [synthetic POC telemetry scope](../../golden-paths/workflows/maf/order-resolution/docs/operations.md#synthetic-azure-poc-telemetry)
  preserves native signals and does not permit credential capture. The
  deployed order answer passed native relevance and groundedness (5/5)
  and task adherence and tool selection (1/1). API-restart continuation
  passed separately. After a scoped hosted session stop, checkpoint claim
  returned HTTP 500; no decision or effect was committed. The canonical
  least-privilege fixture reproduced the checkpoint claim error and verified
  the correction retains exactly one concurrent claim without widening grants.
  Review isolated live recovery and same-key replay evidence in #69 before
  proposing a lock.

- **Canonical Order Resolution Golden Path ([#68](https://github.com/ppenumatsa1/agent-blueprints/pull/68)): merged baseline; not locked.**
  Acceptance: standalone API, SPA and hosted builds; separate database roles;
  ten deterministic evaluations including authorized and denied payment reads;
  unchanged POC security behavior and live acceptance. API candidate `305520c`
  passed readiness and security, including all ten isolated deterministic
  evaluations, and serves the POC by digest. Hosted v25 remains at `570bd5b`
  with Toolbox v2; SPA remains at `993ecfc`. Fresh signed-in checks on that
  combination verified Alice-to-Bob Order-summary approval, Bob's permitted
  payment read and same-user approval, and Alice-to-Bob rejection. Each
  approval recorded one claimed native checkpoint, one decision and one
  verified USD 18.50 synthetic effect; rejection recorded one claimed
  checkpoint and decision with zero effects. Alice's actual protected payment
  call explicitly returned `Read not authorized.` with zero effects; its
  failed response ID is now retained without replay. Directory audit exposed
  the CLI consent helper replacing other users' grants. Exact-principal Graph
  creates restored the owner's and Bob's audited grants while preserving
  Alice's; the tracked procedure now preserves unrelated grants. No app-role
  or Azure-role expansion was needed. See the
  [deployment evidence and limits](../../golden-paths/workflows/maf/order-resolution/deployment/plan.md#replicable-payment-correction-2026-12-14-cst).
  Interruption/idempotency and ten-case results are isolated, not fresh live
  restart/replay or model-quality claims. Review latest PR-head checks and
  private evidence before any further rollout. The merge at `794fb11` passed
  post-merge [readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49335760959).
  The existing POC remains the verified baseline, not evidence for the
  new environment.

- **Order Resolution SPA dependency ([#68](https://github.com/ppenumatsa1/agent-blueprints/pull/68)): deployed and smoke-tested.**
  Candidate `993ecfc` passed readiness and security, and its Zod `4.6.6` SPA
  serves all traffic. Verified the exact bundle and unchanged protected API
  behavior. Review the PR without treating this fix as payment acceptance.

- **Order Resolution PostgreSQL continuation (#62): selected synthetic
  POC validation passed.** Exact-source readiness
  and security passed for `e5e9583`; migration `0013`, the qualified API
  revision and the fixed Foundry v24 route are live. The acceptance criteria
  were fresh delegated Toolbox authorization before exact checkpoint restore,
  one effect for approval, zero for rejection, and no new claim or effect on
  replay. All four were observed for the authorized single user. Both
  order-summary relevance items scored `5/5` against `3/5`. See the
  [archived rollout and evidence](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#december-11-checkpoint-backed-review-rollout).
  Trace correlation passed. Synthetic payload capture is a production-readiness
  backlog item and does not block this POC. Existing credential and access
  token safeguards remain required.
  That rollout did not test distinct reviewers, workload-identity fallback, or
  older pending cases.

| Work | Status and acceptance | Evidence and next action |
| --- | --- | --- |
| Factory and Order Resolution documentation indexes | Root and project READMEs route readers to the authoritative guidance, procedures, and evidence without changing policy, runtime, or the original architecture HTML. | Local link, anchor, and original-HTML byte checks passed; see the [documentation change record](issues-fixes-changes.md#2026-12-15---factory-and-order-resolution-documentation-indexes). Review the indexes with the integration candidate; documentation checks do not qualify deployment. |
| Order Resolution concurrent submission | **Observed safe for the selected synthetic cases.** A concurrent same-key request must return the bound result or reconcile against authoritative state, not send a second start. Two simultaneous HTTP 200 responses are not required. | [Live reconciliation evidence](issues-fixes-changes.md#2026-12-15---order-resolution-concurrent-submission-reconciliation): one bound native start, one verified synthetic effect, and one terminal event per case. Six focused regressions passed separately. No runtime fix or deployment; do not resend ambiguous operations. |
| Order Resolution post-decision interruption | **Unverified live.** The exact window is after decision commit but before native acknowledgment. Proposed deferral to Prototype needs owner approval; no POC lock, pass, or waiver. | The isolated native ORS-005 crash fixture is proposed POC recovery evidence. The later successful pre-review hosted stop is supplemental live evidence, not proof of that window. See the [disposition proposal](../../golden-paths/workflows/maf/order-resolution/README.md#poc-disposition-proposal). Seek owner disposition and keep the exact live case unverified unless directly established. |
| Order Resolution engineering foundations (R1, R2, R9) | Keep historical evidence separate from operating guidance; verify independent builds and pinned format/lint/type coverage in the existing jobs. | Clean-archive API/SPA build and local Compose smoke passed at `94a4ad7`. See [static checks](../../golden-paths/workflows/maf/order-resolution/docs/development.md#static-checks) and [ownership](agent-blueprints-architecture.md#ownership). Confirm exact-head CI and security separately; legacy type diagnostics remain outside the enforcing scopes. |
| Order Resolution runtime and telemetry | Preserve authorization and durable outcomes; distinguish known rejection from ambiguity without replay. Protect credentials and keep native correlation and reported usage. | Focused bridge and synthetic-export checks passed locally. The isolated #69 rollout verified exported decision correlation; [operations guidance](../../golden-paths/workflows/maf/order-resolution/docs/operations.md) distinguishes accepted synthetic capture from credential protection. |
| Order Resolution native evaluation | **Passed in isolation and for the deployed order answer.** The deployed direct Toolbox payment read produced no model answer to grade. | The isolated #69 regression baseline passed 10/10. Both fixture-transport model runs and the deployed order grounded in the actual tool call scored relevance and groundedness 5/5, adherence and tool selection 1/1. See [evidence and limits](issues-fixes-changes.md#2026-12-14---order-resolution-engineering-integration-and-fresh-foundation). |
| Order Resolution fresh Azure POC | **Deployed; live acceptance partial.** Public API/SPA, Foundry v3, and Entra-only PostgreSQL serve the isolated POC. Schema and reader/writer separation were verified. | The earlier [foundation procedure](../../golden-paths/workflows/maf/order-resolution/deployment/README.md#new-isolated-environment-foundation-checkpoint) is a checkpoint, not the current state. Exact-head readiness and security passed at `5037ea0`. Resolve hosted-worker recovery and verify live replay before proposing a lock. Preserve the existing POC. |
| Shared synthetic POC endpoint cleanup | **Passed for fresh ORS-002.** Removed only the temporary single-user Foundry filter and retained roles, delegated consent, endpoint validation, and exact case authorization. With Bob's authorized per-user Toolbox consent in place, Alice submitted and Bob reviewed the workflow with one verified synthetic effect. | [Change and evidence](issues-fixes-changes.md#2026-12-13---shared-synthetic-poc-endpoint-cleanup). App Insights linked the start and review, including delegated authorization before the checkpoint claim. Retain the existing production-readiness telemetry backlog. Other cases and independent human oversight were not qualified by this run. |
| Broader native delegated business reads | **Not qualified beyond the scoped review tool.** A fresh distinct-account review completed as noted above; this does not qualify independent oversight, other native read tools, or all recovery cases. | See [historical integration evidence](issues-fixes-changes.md#continued-native-integration-local-results-and-concrete-blocker) and the [shared synthetic POC evidence](issues-fixes-changes.md#2026-12-13---shared-synthetic-poc-endpoint-cleanup). Retain current reviewer authorization and qualify the separate cases before expanding the route or tools. |
| Browser timing follow-up | **Historical partial result.** One authenticated ORS-001 completed on `ca7b6cd` and hosted v23; the same operation rendered in App Insights and Foundry. The expected `browser.request.prepare` span was absent. | [Browser timing follow-up](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#browser-timing-follow-up). |
| Combined POC simplification and observability | **Historical partial result.** Exact-head readiness/security and rollout passed at `a334b23`/v23. Eight of nine live executions passed; isolated ORS-004 did not establish its pre-completion boundary. Fresh App Insights hierarchy and HITL linking passed for sampled operations; three exact Foundry traces rendered with conflicting version labels. | [Live verification](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#december-9-live-verification) and [#62](https://github.com/ppenumatsa1/agent-blueprints/pull/62). |
| Factory performance Phase 4 | Implementation and exact-head CI/security passed at `6e0aa13`; matched cold/warm runs at `04b5040` took 4m16s/3m53s combined. The unchanged deployed runtime remained healthy. The final live benchmark was blocked by the exact source check; no new cases ran, no telemetry pass was claimed, and the 15-minute target was not met. | [#62](https://github.com/ppenumatsa1/agent-blueprints/pull/62) and [archived benchmark outcome](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#end-of-day-outcome). A fresh benchmark requires its own approved scope and evidence. |
| ORS Package 1 reliability and observability | Deployed `c825b13` to hosted v22/API only. Nine functional executions passed; exact-head security and the App Insights HTTP naming, privacy and HITL checks passed. Foundry rendering, live model/tool/token visibility and evaluation were unverified in this run. | [#62](https://github.com/ppenumatsa1/agent-blueprints/pull/62), [archived rollout result](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#historical-package-1-qualification-and-rollout), and [evidence summary](issues-fixes-changes.md). No historical replay or new grants. |
| ORS availability and UI alignment | History and policy reads work on deployed `a52aacc`; the light/blue UI appears with a cache-bypassed URL. The fresh approval's terminal outcome is unverified. | [#62](https://github.com/ppenumatsa1/agent-blueprints/pull/62); verify HTML revalidation and exact-head CI/security, update web only, and reconcile the acknowledged fresh approval without replay. |
| Maturity simplification | Locally verified: POC and Prototype policies own their maturity requirements; security, contracts, and selected acceptance remain in scope. | Five read-only Copilot scenarios and local regressions passed; see [history](issues-fixes-changes.md). Verify exact-head CI/security and record live results privately. |
| Cleanup integration | Preserve POC 1 scope, security gates and contract constraints; separate build and dependent update prerequisites. | Combined root 128 run/126 passed/two skips; independent default 54/53/one skip and profile 63/61/two skips. See [history](issues-fixes-changes.md). Obtain exact-head CI/security and live prerequisite evidence. |
| Procedural simplification | Documentation and schema annotations only; distinguish instructions, selected procedures and plans, applicable contracts, and reference material without changing safeguards, acceptance, or POC 1 scope. | Isolated root suite ran 126 tests: 124 passed and two adapter-dependent tests skipped. Independent default/profile API and web and hosted image builds passed. Exact-head CI is unverified for the uncommitted candidate. Review [history](issues-fixes-changes.md) and obtain current-head checks. |
| POC 1 | Nine fresh selected executions passed on `1acb85c`; observability acceptance remains partial. Earlier unresolved operations are not resolved by new cases. | See [#62](https://github.com/ppenumatsa1/agent-blueprints/pull/62) and the private checkpoint. Preserve historical operations without replay; complete current telemetry work separately. |
| POC UI and hosted approval resilience | Bound stalled history reads, preserve the authenticated client for the same account, surface safe policy errors, and safely retry only a verified hosted admission conflict. Existing rejected or ambiguous operations must not be replayed automatically. | Generated frontend and hosted-client regressions passed locally; see [history](issues-fixes-changes.md). Exact-head CI/security, affected deployment, and live verification remain pending. |

## Reconciled engineering backlog

Consult the linked issues for current status. Historical CI or local evidence
does not establish current deployment or production readiness.

| Area | Tracking | Next action |
| --- | --- | --- |
| Hosted identity, checkpoints, and recovery | [#19](https://github.com/ppenumatsa1/agent-blueprints/issues/19), [#20](https://github.com/ppenumatsa1/agent-blueprints/issues/20), [#22](https://github.com/ppenumatsa1/agent-blueprints/issues/22), [#32](https://github.com/ppenumatsa1/agent-blueprints/issues/32) | Verify security and durability boundaries for the selected scope. |
| Independent readiness and evaluation | [#21](https://github.com/ppenumatsa1/agent-blueprints/issues/21), [#25](https://github.com/ppenumatsa1/agent-blueprints/issues/25) | Obtain authorized trust and actual evaluation evidence. |
| Azure, database, telemetry, identity, and deployment | [#18](https://github.com/ppenumatsa1/agent-blueprints/issues/18), [#24](https://github.com/ppenumatsa1/agent-blueprints/issues/24), [#26](https://github.com/ppenumatsa1/agent-blueprints/issues/26), [#27](https://github.com/ppenumatsa1/agent-blueprints/issues/27), [#28](https://github.com/ppenumatsa1/agent-blueprints/issues/28), [#38](https://github.com/ppenumatsa1/agent-blueprints/issues/38) | Complete applicable offline prerequisites and obtain scoped authorization; live work produces its own evidence. |
| POC policy and privacy findings | [#65](https://github.com/ppenumatsa1/agent-blueprints/issues/65), [#66](https://github.com/ppenumatsa1/agent-blueprints/issues/66) | Retain their dispositions and unresolved evidence gaps. |
| Prototype/Production: Order Resolution telemetry payload capture | [December 11 rollout finding](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#december-11-checkpoint-backed-review-rollout); nonblocking for the synthetic POC. | Defer stricter content minimization and its export verification to the selected Prototype or Production scope. Preserve correlation. Credential and access token protection is not deferred. |
| Developer experience, extensions, and demonstration | [#23](https://github.com/ppenumatsa1/agent-blueprints/issues/23), [#29](https://github.com/ppenumatsa1/agent-blueprints/issues/29), [#35](https://github.com/ppenumatsa1/agent-blueprints/issues/35) | Verify supported environments, native extensions, and a measured synthetic demonstration. |
| Separately scoped work | [#30](https://github.com/ppenumatsa1/agent-blueprints/issues/30), [#31](https://github.com/ppenumatsa1/agent-blueprints/issues/31), [#33](https://github.com/ppenumatsa1/agent-blueprints/issues/33), [#34](https://github.com/ppenumatsa1/agent-blueprints/issues/34) | Obtain separate repository authorization for the required P1 reference app; select the ACA alternative or later work only when needed. |

## Tracked deliverables and dependencies

These are the existing project deliverables, not additional POC gates. Select
task dependencies in the applicable plan. These summaries do not replace the
existing detailed criteria in the
[previous checklist](https://github.com/ppenumatsa1/agent-blueprints/blob/ab79eb084c12051cc8e56459bb2de1bf06bfa3e5/docs/master-checklist.md),
[previous plan](https://github.com/ppenumatsa1/agent-blueprints/blob/ab79eb084c12051cc8e56459bb2de1bf06bfa3e5/docs/implementation-plan.md#cross-cutting-pr-acceptance-gates),
and [readiness contract](readiness-contract.md). Status, procedures, and
evidence in the prior documents are historical; see the
[change history](issues-fixes-changes.md).

| Deliverable | Existing acceptance | Tracked dependency |
| --- | --- | --- |
| Three-repository architecture and boundaries | Document Specification Studio, Agent Blueprints, and App/API Blueprints and their handoff. | [Overview](software-factory-overview.md) |
| Reference analysis, catalog, and engineering standards | Document reference evidence, framework-native Golden Paths, and engineering boundaries without claiming unverified deployments. | [Standards](../standards/engineering-standards.md) |
| Repository licensing | Select and include a license for the public repository. | [MIT License](../../LICENSE) |
| Supplied interactive architecture source | Include the original HTML without fabricating a replacement; retain its source bytes and identify it as a historical baseline. | [Original HTML](../../docs/software-factory.html) |
| Prototype and production readiness contracts | Schemas and fixtures preserve per-requirement results, protect critical gates, disclose prototype limitations, and represent reviewed production risk acceptance. | [Readiness contract](readiness-contract.md) |
| Living tracker and Phase 1 plan | Track status, acceptance criteria, evidence, and next actions; keep work packages independently verifiable. | This tracker |
| Cross-framework Order Resolution specification | Define a versioned framework-neutral scenario set for triage, policy retrieval, deterministic resolution, authorized human decisions, idempotency, restart recovery, and evaluations while requiring native framework checkpoints and separate application persistence. | [Specification](../../golden-paths/workflows/maf/order-resolution/docs/order-resolution-specification-proposal.md) |
| Executable Order Resolution acceptance contract | Preserve versioned functional assertions for `order-resolution-spec/0.1.0` separately from the ten-case POC evaluation. | [Scenarios](../../golden-paths/workflows/maf/order-resolution/verification/scenarios/order-resolution/) |
| Standalone MAF Order Resolution application | Build the API, SPA, and hosted workflow from the canonical source without a generator or external repository dependencies. Preserve deterministic proposals, authorized decisions, native checkpoints, and durable synthetic effects. | [Golden Path](../../golden-paths/workflows/maf/order-resolution/README.md) |
| MAF modularity foundation and supply-chain guard | Keep API and SPA build definitions independently verifiable, preserve native recovery, reject the compromised `agent-framework` umbrella distribution, and verify the approved core wheel against the canonical `uv.lock`. | [Development](../../golden-paths/workflows/maf/order-resolution/docs/development.md) |
| Versioned database migrations | Preserve fresh-database creation and safely adopt only an exactly recognized legacy baseline; never stamp unrecognized or later-owned schemas. | [#24](https://github.com/ppenumatsa1/agent-blueprints/issues/24) |
| Golden Path documentation | Keep adopter and operator guides with the application; distinguish current capabilities from planned work and live evidence. | [Design](../../golden-paths/workflows/maf/order-resolution/docs/design/specs.md) |
| Cross-platform developer experience | Maintain uv-based portable lock, Ruff/format, locked source/generated installs/builds, and usable editor tasks without shared runtime dependencies. | [#23](https://github.com/ppenumatsa1/agent-blueprints/issues/23) |
| Reusable MAF extension patterns | Demonstrate independently needed application config and authorization around direct MAF `Agent`, `@tool`, `Executor` and `WorkflowBuilder`; retain explicitly versioned prompts and an independent generated fixture. | [#35](https://github.com/ppenumatsa1/agent-blueprints/issues/35) |
| MAF evaluation extension | Define app-owned datasets, rubrics, deterministic checks and thresholds; map native MAF results strictly to selected-contract readiness checks; preserve failed/unverified semantics and source/generated independence without making unsupported quality claims. | [#25](https://github.com/ppenumatsa1/agent-blueprints/issues/25) |
| Foundry-first infrastructure staging | Stage restrictive Bicep/azd paths without provisioning resources or claiming live connectivity. | [#18](https://github.com/ppenumatsa1/agent-blueprints/issues/18) |
| Locked developer tooling dependency integration | Keep one canonical uv lock, install source/generated environments reproducibly, lint/format and build independent generated projects. | [#23](https://github.com/ppenumatsa1/agent-blueprints/issues/23) |
| Cross-cutting implementation quality | Follow the [engineering standards](../standards/engineering-standards.md#authorization-and-change-control) and the selected maturity policy. | [Current POC plan](../../golden-paths/workflows/maf/order-resolution/deployment/plan.md) |
| Versioned business database baseline | Explicit schema-owner migration, per-revision drift checks, restricted runtime startup, data preservation, future upgrades and recovery/rollback limits. | [#24](https://github.com/ppenumatsa1/agent-blueprints/issues/24) |
| Combined engineering integration | Run the applicable security, durability, database, telemetry, browser, Compose, and IaC checks for the selected candidate. | [Development](../../golden-paths/workflows/maf/order-resolution/docs/development.md) |
| Synthetic business scenario and approved contract (P1-01) | Approve a non-destructive scenario and exact contract digest, with explicit criticality and profile gates. | [#21](https://github.com/ppenumatsa1/agent-blueprints/issues/21) |
| Normalized evidence and decision inputs (P1-02) | Map actual runner results, artifacts, baseline contracts, and signed human decisions to explicit IDs and scope. | P1-01 |
| Executable readiness validator (P1-03) | Verify traceability, evidence bytes and freshness, criticality, decisions, and profile gates; reject invalid evidence as proof of passing. | P1-02 |
| Readiness CLI and machine-readable report (P1-04) | Consume approved inputs, preserve outcomes and disclosures, emit a report, and use profile-appropriate exit codes. | P1-03 |
| Local development stack (P1-05) | Start React, FastAPI, PostgreSQL, and Docker Compose; automated tests need no Azure credentials, while interactive sign-in uses existing Entra configuration. | P1-01 interfaces |
| PostgreSQL startup readiness | Gate source/generated CI and Compose startup on final loopback TCP readiness, with bounded failure; never treat the temporary initialization socket as service readiness. | P1-05; [#38](https://github.com/ppenumatsa1/agent-blueprints/issues/38) |
| Independent Golden Path build | Export the standalone tree and verify it builds, runs, and tests without the Factory checkout. | [Readiness workflow](../../.github/workflows/ci.yml) |
| Business state, approvals, and idempotency (P1-06) | Persist isolated business and approval state and prevent duplicate or unauthorized database actions across both specified crash windows; verify with real restart tests. The action ledger covers effects in the same PostgreSQL transaction. | P1-01 and P1-05 interfaces |
| Consequential external side-effect authorization and idempotency (P0) | See [engineering standards](../standards/engineering-standards.md#correctness-and-recovery): service-specific authorization, downstream idempotency, authoritative reconciliation, fail closed, manual resolution, outbox only persists intent, deduplication, and lost acknowledgment. | [#32](https://github.com/ppenumatsa1/agent-blueprints/issues/32) |
| Authenticated FastAPI service (P1-07) | Validate Entra tokens, scopes, roles, and record access; support optional delegated OBO and explicit errors. Test identity isolation and malformed and replayed requests. | P1-01 and P1-06 interfaces; [#27](https://github.com/ppenumatsa1/agent-blueprints/issues/27) |
| Accessible React client (P1-08) | Use MSAL and show submission, status, approval, rejection, and error states without service secrets. Test visible states and safe retries. | P1-01 and P1-07 API contract; [#27](https://github.com/ppenumatsa1/agent-blueprints/issues/27) |
| Framework-native durable MAF workflow (P1-09) | Use native local file checkpoints for isolated pause, resume, rejection, and recovery; keep hosted storage separate. Test repeated decisions, concurrency, and recovery without a universal wrapper. | P1-01 and P1-06 interfaces |
| Tests, evaluations, and GitHub Actions (P1-10) | Produce integration/E2E tests, synthetic agent evaluations, real local/CI artifacts, and profile-correct readiness results, including negative cases; connect actual results and artifacts to the validator. | P1-04 through P1-09; [#21](https://github.com/ppenumatsa1/agent-blueprints/issues/21), [#25](https://github.com/ppenumatsa1/agent-blueprints/issues/25) |
| Privacy-safe observability (P1-11) | Use one supported global provider per runtime, enable native MAF instrumentation only with sensitive/message capture disabled, and verify connected hosted traces rather than row presence. Correlate request and workflow signals with allowlisted attributes, privacy canaries, native spans with raw capture off, and failure-isolated export. Do not enable the unsafe global auto-instrumentation path without exact-revision prompt, tool, identity, and failure-path negative tests. | P1-07 and P1-09 interfaces; [#26](https://github.com/ppenumatsa1/agent-blueprints/issues/26) |
| Foundry Hosted Agents compatibility (P1-12) | Record framework, Responses protocol, request-aware workflow factory, identity, per-user session isolation, checkpoint, credential-lifecycle, and approval/resume compatibility evidence; local checks are not a hosted deployment. | P1-09 and P1-15; [#19](https://github.com/ppenumatsa1/agent-blueprints/issues/19), [#20](https://github.com/ppenumatsa1/agent-blueprints/issues/20), [#22](https://github.com/ppenumatsa1/agent-blueprints/issues/22) |
| ACA fallback compatibility (P1-13) | Verify separately selected local/container recovery and idempotency without assuming Foundry checkpoint ownership or silently replacing a failed model call. | P1-09 and P1-15; [#31](https://github.com/ppenumatsa1/agent-blueprints/issues/31) |
| Azure deployment preparation (P1-14) | Independently copied Bicep/azd compiles and tests without Azure credentials; default configuration avoids public unauthenticated API exposure, documents scoped roles and explicit network gaps, and requires separate approval of the resource inventory, cost, and plan before provisioning. Live deployment supplies evidence for hosted/cloud issues and need not wait for all live-verification issues to close. | Offline: P1-10, P1-11, P1-12 design decisions; P1-13 only if selected. |
| Local prototype demonstration (P1-15) | Demonstrate the complete synthetic workflow and readiness report; record actual elapsed time and limitations. The 2-3 hour objective is unmeasured. | P1-10 and P1-11; [#29](https://github.com/ppenumatsa1/agent-blueprints/issues/29) |
| Specification Studio interoperability | Validate the versioned handoff with an actual producer or a reviewed lossless adapter. | [#33](https://github.com/ppenumatsa1/agent-blueprints/issues/33) |
| Permanent standalone reference application (P1) | Deliver a synthetic, independently owned application with no source-repository runtime dependency and documented extension/operational boundaries. | [#30](https://github.com/ppenumatsa1/agent-blueprints/issues/30); separate repository authorization |
| App/API Blueprints roadmap | Establish separately authorized API/web-app paths and repositories. | [#34](https://github.com/ppenumatsa1/agent-blueprints/issues/34) |
