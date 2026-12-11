# Master checklist and implementation plan

This is the current project tracker. The [POC 1 plan](../.azure/deployment-plan.md)
selects its operations, dependencies, and checks. The
[POC](../factory/maturity/poc.yaml) and
[Prototype](../factory/maturity/prototype.yaml) policies define their maturity
requirements; the [readiness contract](readiness-contract.md) governs selected
formal readiness assessments.

## Current work

- **Order Resolution PostgreSQL continuation (PR #62): in progress.** The
  hosted graph's approval and rejection checkpoints round-tripped through a
  versioned JSON codec in the isolated application tests. A disposable
  PostgreSQL test verified case scoping, concurrent checkpoint writes, and
  exact pending-approval restore in a fresh workflow instance. Opt-in
  migration `0013` passed disposable PostgreSQL inspection, privilege,
  rollback, idempotency, and schema-drift checks; it was not applied live.
  Local resume rejects mismatched case, approval handle, or conversation
  before submitting a decision to the graph.
  The opt-in delegated-review MCP check passed with signed synthetic tokens
  and both assigned and shared approval policies on disposable PostgreSQL.
  It returns no payment data, and the pinned Toolbox client rejected malformed
  results and a mismatched request context. The check cannot advance a decision.
  The generated API now saves the exact waiting checkpoint and publishes
  approval atomically. Seven isolated API/migration checks and the full
  193-test hosted suite passed against disposable PostgreSQL; legacy
  callbacks cannot claim a checkpoint-backed approval.
  The scoped hosted writer now fails closed in pinned-SDK tests when the
  checkpoint is rejected or its acknowledgment is lost. Existing native
  approvals retain their original path. All 196 generated hosted tests passed
  with disposable PostgreSQL. A separate seven-test generated API/migration
  run verified one concurrent winner, no claim on expired/crossed/corrupt
  inputs, and no effect at claim time.
  The fresh stateless review now uses request-scoped OBO, requires delegated
  Toolbox success before claim, and fences checkpoint access, effect and
  completion to the same invocation. The latest independently generated
  hosted run passed 199 tests with disposable PostgreSQL; six generated
  API/migration checks also passed. Default API, profile API and hosted image
  smoke, publisher tests and callback telemetry redaction passed offline.
  Exact-head CI, the live schema, both Entra delegation hops, signed-in
  candidate E2E, evaluation and correlated telemetry remain open. Next:
  qualify the pinned candidate, verify the required live schema and identity
  setup, then route the POC to the new version for fresh synthetic cases.
  Leave prior cases untouched. Single-user E2E does not replace the deferred
  two-user case.

| Work | Status and acceptance | Evidence and next action |
| --- | --- | --- |
| Native delegated business reads | **Partial implementation; native cutover blocked.** Same-resource REST/MCP read authorization, default-off cohosting, profile packaging and split credential providers are implemented. Acceptance still requires actual user-scoped OBO/Toolbox reads and unchanged cross-user HITL/recovery without persisted credentials or weaker controls. | Current package: 26 passed plus Ruff/format/strict mypy. Generated cohost/legacy regressions: 26 passed; generator/CI: 23 passed; source client: 29 passed; exact-SDK workflow probes: 13 passed; hosted read-stage tests: 15 passed. Client/read-stage results overlap the complete hosted run: 188/188 passed. Current root: 133/135 passed, two explicit skips. Latest canonical profile: 574 run, 572 passed, one loopback MCP ReadTimeout error, one real-provider evaluation skip; timing fixture and independent hosted-source integration passed. Independent default/profile/hosted images built; offline nonroot checks passed. See [current evidence and blockers](issues-fixes-changes.md#continued-native-integration-local-results-and-concrete-blocker). Diagnose the local MCP timeout without attributing it to Azure or native isolation. Preserve existing reviewer-authorized HITL; distinguish the documented cross-user continuation restriction from unfinished OBO/Toolbox integration. Graph readback is nonblocking; no new deployment or live acceptance is claimed. |
| Browser timing follow-up | **Partial.** One authenticated ORS-001 completed on `ca7b6cd` and hosted v23; the same operation rendered in App Insights and Foundry. The expected `browser.request.prepare` span was absent. | [Browser timing follow-up](../.azure/deployment-plan.md#browser-timing-follow-up). Correct the matched-route check using the production router structure; preserve all authentication, origin, timing and success guards. #62 remains draft. |
| Combined POC simplification and observability | **Partial.** Exact-head readiness/security and rollout passed at `a334b23`/v23. Eight of nine live executions passed; isolated ORS-004 did not establish its pre-completion boundary. Fresh App Insights hierarchy and HITL linking passed for sampled operations; three exact Foundry traces rendered with conflicting version labels. | See [live verification](../.azure/deployment-plan.md#december-9-live-verification) and draft [#62](https://github.com/ppenumatsa1/agent-blueprints/pull/62). Preserve ORS-004's outcome without replay. Reconcile Foundry labels and retain two unclassified historical state 404s; review secure browser forwarding; establish Alice's exact probe binding before requesting evaluation approval. |
| Factory performance Phase 4 | Implementation and exact-head CI/security passed at `6e0aa13`; matched cold/warm runs at `04b5040` took 4m16s/3m53s combined. The unchanged deployed runtime remained healthy. The final live benchmark was blocked by the exact source check; no new cases ran, no telemetry pass was claimed, and the 15-minute target was not met. | [Draft #62](https://github.com/ppenumatsa1/agent-blueprints/pull/62) and [benchmark outcome](../.azure/deployment-plan.md#end-of-day-outcome). Preserve the private driver and evidence; review evidence-backed handling of unchanged runtimes before attempting a new benchmark. |
| ORS Package 1 reliability and observability | Deployed `c825b13` to hosted v22/API only. Nine functional executions passed; exact-head security and the App Insights HTTP naming, privacy and HITL checks passed. Foundry rendering, live model/tool/token visibility and evaluation remain unverified. | [Draft #62](https://github.com/ppenumatsa1/agent-blueprints/pull/62), [rollout result](../.azure/deployment-plan.md), and [evidence summary](issues-fixes-changes.md). Restore Foundry trace tab access, verify Alice's admitted session and existing synthetic order binding, then run the scoped probe and authorized evaluation. No historical replay or new grants. |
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
| Reference analysis, catalog, and engineering standards | Document reference evidence, framework-native blueprints, and engineering boundaries without claiming unverified deployments. | [Standards](engineering-standards.md) |
| Repository licensing | Select and include a license for the public repository. | [MIT License](../LICENSE) |
| Supplied interactive architecture source | Include the original HTML without fabricating a replacement; retain its source bytes and identify it as a historical baseline. | [Original HTML](software-factory.html) |
| Prototype and production readiness contracts | Schemas and fixtures preserve per-requirement results, protect critical gates, disclose prototype limitations, and represent reviewed production risk acceptance. | [Readiness contract](readiness-contract.md) |
| Living tracker and Phase 1 plan | Track status, acceptance criteria, evidence, and next actions; keep work packages independently verifiable. | This tracker |
| Cross-framework Order Resolution specification | Define a versioned framework-neutral scenario set for triage, policy retrieval, deterministic resolution, authorized human decisions, idempotency, restart recovery, and evaluations while requiring native framework checkpoints and separate application persistence. | [Specification](order-resolution-specification-proposal.md) |
| Executable Order Resolution acceptance contract | Encode exactly `order-resolution-spec/0.1.0` and `ORS-001` through `ORS-009`; preserve decimal USD round-half-up refunds, approval/action/outcome rules, explicit evidence failures, and separate business versus technical assertions without adding a runtime. | [Scenarios](../scenarios/order-resolution/README.md) |
| Generated MAF Order Resolution application | Preserve default generation; add one explicit independently owned profile using FastAPI, React, PostgreSQL, Compose, native MAF workflow/checkpoints, deterministic proposals, authorized decisions, fail-closed policy evidence, durable synthetic effects, native evaluation, and no source runtime dependency. | [Profile](../profiles/order-resolution/README.md) |
| MAF modularity foundation and supply-chain guard | Separate sibling backend/frontend contexts and API/lifecycle responsibilities, use canonical imports without compatibility shims, preserve native recovery, reject the compromised `agent-framework` umbrella distribution, verify the approved core wheel against the canonical `uv.lock`, and ensure generated-verifier failures and skips fail CI. | [Blueprint](../blueprints/maf/workflow/README.md) |
| Versioned database migrations | Preserve fresh-database creation and safely adopt only an exactly recognized legacy baseline; never stamp unrecognized or later-owned schemas. | [#24](https://github.com/ppenumatsa1/agent-blueprints/issues/24) |
| Generated-project documentation | Copy adopter/operator guides and all eight design documents; map requirements to implementation/tests, maintain the evidence journal, distinguish current/planned capability, and verify links/copy inclusion. | [Blueprint design](../blueprints/maf/workflow/docs/design/specs.md) |
| Cross-platform developer experience | Maintain uv-based portable lock, Ruff/format, locked source/generated installs/builds, and usable editor tasks without shared runtime dependencies. | [#23](https://github.com/ppenumatsa1/agent-blueprints/issues/23) |
| Reusable MAF extension patterns | Demonstrate independently needed application config and authorization around direct MAF `Agent`, `@tool`, `Executor` and `WorkflowBuilder`; retain explicitly versioned prompts and an independent generated fixture. | [#35](https://github.com/ppenumatsa1/agent-blueprints/issues/35) |
| MAF evaluation extension | Define app-owned datasets, rubrics, deterministic checks and thresholds; map native MAF results strictly to selected-contract readiness checks; preserve failed/unverified semantics and source/generated independence without making unsupported quality claims. | [#25](https://github.com/ppenumatsa1/agent-blueprints/issues/25) |
| Foundry-first infrastructure staging | Stage restrictive Bicep/azd paths without provisioning resources or claiming live connectivity. | [#18](https://github.com/ppenumatsa1/agent-blueprints/issues/18) |
| Locked developer tooling dependency integration | Keep one canonical uv lock, install source/generated environments reproducibly, lint/format and build independent generated projects. | [#23](https://github.com/ppenumatsa1/agent-blueprints/issues/23) |
| Cross-cutting implementation quality | Follow the [PR acceptance gate](engineering-standards.md#authorization-and-change-control). | [Implementation plan compatibility reference](implementation-plan.md#cross-cutting-pr-acceptance-gates) |
| Versioned business database baseline | Explicit schema-owner migration, per-revision drift checks, restricted runtime startup, data preservation, future upgrades and recovery/rollback limits. | [#24](https://github.com/ppenumatsa1/agent-blueprints/issues/24) |
| Combined engineering integration | Run source/generated security, durability, migrations, telemetry, independent acceptance, Compose, UI, and offline IaC together; preserve exact contracts and failed/unverified outcomes. | [Blueprint development](../blueprints/maf/workflow/docs/development.md) |
| Synthetic business scenario and approved contract (P1-01) | Approve a non-destructive scenario and exact contract digest, with explicit criticality and profile gates. | [#21](https://github.com/ppenumatsa1/agent-blueprints/issues/21) |
| Normalized evidence and decision inputs (P1-02) | Map actual runner results, artifacts, baseline contracts, and signed human decisions to explicit IDs and scope. | P1-01 |
| Executable readiness validator (P1-03) | Verify traceability, evidence bytes and freshness, criticality, decisions, and profile gates; reject invalid evidence as proof of passing. | P1-02 |
| Readiness CLI and machine-readable report (P1-04) | Consume approved inputs, preserve outcomes and disclosures, emit a report, and use profile-appropriate exit codes. | P1-03 |
| Local development stack (P1-05) | Start React, FastAPI, PostgreSQL, and Docker Compose; automated tests need no Azure credentials, while interactive sign-in uses existing Entra configuration. | P1-01 interfaces |
| PostgreSQL startup readiness | Gate source/generated CI and Compose startup on final loopback TCP readiness, with bounded failure; never treat the temporary initialization socket as service readiness. | P1-05; [#38](https://github.com/ppenumatsa1/agent-blueprints/issues/38) |
| Independent blueprint instantiation | Generate a self-contained project that builds, runs and tests without this repository; keep its synthetic readiness report distinct from trusted evidence. | [Generator](../scripts/instantiate_maf.py) |
| Business state, approvals, and idempotency (P1-06) | Persist isolated business and approval state and prevent duplicate or unauthorized database actions across both specified crash windows; verify with real restart tests. The action ledger covers effects in the same PostgreSQL transaction. | P1-01 and P1-05 interfaces |
| Consequential external side-effect authorization and idempotency (P0) | See [engineering standards](engineering-standards.md#correctness-and-recovery): service-specific authorization, downstream idempotency, authoritative reconciliation, fail closed, manual resolution, outbox only persists intent, deduplication, and lost acknowledgment. | [#32](https://github.com/ppenumatsa1/agent-blueprints/issues/32) |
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
