# Master checklist and implementation plan

This is the current project tracker. The [POC 1 plan](../.azure/deployment-plan.md)
selects its operations, dependencies, and checks. The
[POC](../factory/maturity/poc.yaml) and
[Prototype](../factory/maturity/prototype.yaml) policies define their maturity
requirements; the [readiness contract](readiness-contract.md) governs selected
formal readiness assessments.

## Current work

| Work | Status and acceptance | Evidence and next action |
| --- | --- | --- |
| Maturity simplification | Locally verified: POC and Prototype policies own their maturity requirements; security, contracts, and selected acceptance remain in scope. | Five read-only Copilot scenarios and local regressions passed; see [history](issues-fixes-changes.md). Verify exact-head CI/security and record live results privately. |
| Cleanup integration | Preserve POC 1 scope, security gates and contract constraints; separate build and dependent update prerequisites. | Combined root 128 run/126 passed/two skips; independent default 54/53/one skip and profile 63/61/two skips. See [history](issues-fixes-changes.md). Obtain exact-head CI/security and live prerequisite evidence. |
| Procedural simplification | Documentation and schema annotations only; distinguish instructions, selected procedures and plans, applicable contracts, and reference material without changing safeguards, acceptance, or POC 1 scope. | Isolated root suite ran 126 tests: 124 passed and two adapter-dependent tests skipped. Independent default/profile API and web and hosted image builds passed. Exact-head CI is unverified for the uncommitted candidate. Review [history](issues-fixes-changes.md) and obtain current-head checks. |
| POC 1 | The API and web were deployed, and hosted-agent version 20 was routed. Nine synthetic executions remain selected. | Reconfirm the deployed state and actor admission; execute the [selected plan](../.azure/deployment-plan.md) and record results privately. |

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
