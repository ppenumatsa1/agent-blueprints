# Part One canonical-source map

**Audit baseline:** `e9839827cd0724fa3fd39238b1df77b87d40c1c0` on `main`,
including merged PRs #70 and #71.

**Audit status:** Complete before implementation edits. Findings were gathered
by parallel read-only inventories.

**Map status:** the owner's December 21 refinements are implemented.
Integrated verification and independent local acceptance passed. The exact
final-head hosted result and run references are recorded in
[PR #72](https://github.com/ppenumatsa1/agent-blueprints/pull/72); those results,
not an earlier green revision, are required for the final merge decision.

**Approved scope decision:** security-exception and waiver management is
deferred. No exception approver is required and no finding is waived.
Critical/High SAST/dependency findings, secrets, unknown severity, and missing
security evidence remain blocking; no bypass, suppression, or approval workflow
is introduced. This supersedes the initial approver-dependent acceptance gap.
Existing formal readiness and release controls are unchanged: their
non-blocking risk dispositions do not waive blocking scanner findings.

| Standard or asset | Before: canonical source, owner, applicability, consumers, and checks | After: disposition |
|---|---|---|
| Core engineering standards | `factory/standards/engineering-standards.md`; Factory-wide, applies according to selected project profile and operation. Entry point is root `AGENTS.md`; Golden Paths link to it. Verification is targeted checks and acceptance review, not the document alone. The nine delivery practices are advisory. | **Kept and extended** with six engineering standards and cross-cutting documentation, maturity applicability, reusable implementation pointers, and verification expectations. Existing delivery practices remain advisory. |
| Maturity policy and selection | `factory/maturity/{README.md,poc.yaml,prototype.yaml}`; Factory policy owner not explicitly named. Root `AGENTS.md` and active plans select policy. Verification is by selected profile checks and applicable acceptance. The POC profile defers Prototype-only gates unless another applicable requirement selects them. | **Aligned in place** to the refined POC baseline and Prototype inheritance; existing Production security, reliability, continuous testing/evaluations, recovery, audit, readiness and release safeguards are discoverable through canonical guidance, without duplicating readiness contracts or importing higher-maturity checks into POC. G1-G6 organize existing checks, not new sequential approvals. |
| Existing blueprint manifest | `factory/verification/contracts/blueprint-manifest.schema.json`; catalog metadata consumed by catalog integrations. The Golden Path authoring guide says it is optional when a consumer needs it; it does not select maturity or prove readiness. | **Keep distinct and optional**. Do not repurpose it as a project compliance manifest. |
| Project compliance manifest | No shared project-level profile/compliance manifest was identified. | **Added and extended** schema `0.2.0`, examples, the local `validate_project_compliance.py` development tool, and a three-file synthetic project fixture. Validation covers explicit applicability, selected profile/standards, actual artifact sections including 4+1 structure, check relationships, and confined local evidence. It does not execute checks or establish evidence truth, functional acceptance, security acceptance, provenance, authorization, readiness, or release approval. |
| Contributor instructions | Root `AGENTS.md` is the canonical contributor workflow. `.github/copilot-instructions.md` points to it. No nested `AGENTS.md` or competing Copilot instruction file was identified. | **Kept and updated** root `AGENTS.md` with concise selection/reference guidance. `.github/copilot-instructions.md` remains a concise pointer. |
| Golden Path authoring guidance | `factory/docs/creating-a-golden-path.md` contains inline suggested layouts, document headings, and a task-plan outline. It states there is no project generator; no standalone starter/scaffold tree was found. | **Kept and reconciled** current guidance with optional template capability. No generator is claimed or introduced. |
| Documentation formats | Business/technical specifications, architecture and flow documentation, identity, runbooks, decisions, and acceptance evidence are currently project-owned and vary by Golden Path. Factory authoring guidance provides examples but not a common template set. | **Added six optional templates** under `factory/docs/templates/`: project README, business specification, technical design, operations runbook, decision history, and acceptance results. The technical design template contains the canonical end-to-end identity flow. Apply only artifacts relevant to the selected profile/project; avoid empty paperwork. |
| Formal readiness contracts | `factory/verification/contracts/`, `factory/verification/readiness/`, and `factory/docs/readiness-contract.md`; used when a formal readiness assessment is selected or required. Formal targets are `prototype`, `production_candidate`, and `customer_validated`, not aliases for catalog POC/Prototype. | **Keep separate and preserve semantics**. Do not infer universal gate status from their presence or merge them into the new project manifest. Existing independently reviewed non-blocking risk dispositions and release controls remain distinct from the deferred scanner-waiver feature. |
| Security enforcement | `.github/workflows/security-gate.yml`, `.github/workflows/ci.yml`, `factory/scripts/security_gate.py`, and `factory/verification/tests/test_security_gate.py`. Gitleaks blocks findings; CodeQL, OSV, and dependency review originally blocked Critical/unclassified or unknown findings, with lower severities reported. Exact PR-head/merge checks and coverage checks are present. | **Kept and extended** to block actionable Critical and High SAST/dependency findings while retaining fail-closed unknown handling, secret blocking, coverage, and revision binding. Threshold, missing-report, and non-waiving suppression-metadata tests pass. Waiver management is explicitly deferred, not blocked on a new approver. |
| Other workflow checks | `.github/workflows/ci.yml` runs Factory verification tests and project checks. `.github/workflows/cloud-validation.yml` covers cloud validation. `.github/workflows/knowledge-agent.yml` has a narrower Gitleaks flow. No general Markdown/link/template contract job was identified. | **Kept distinct workflow purposes**. The existing `contracts` job runs the expanded positive/negative project, schema, local-link/anchor, policy/category and template regressions, plus an explicit synthetic project CLI check. No extra job, workflow, runtime framework or deployment behavior was added. |
| Factory catalog and architecture | `factory/docs/blueprint-catalog.md` is the status index; `factory/docs/agent-blueprints-architecture.md` describes Factory/project boundaries. Both distinguish project-owned runtime and current maturity evidence. | **Keep**; update only references made inaccurate by this retrofit. Preserve dated status qualifiers and no-Factory-runtime-dependency boundaries. |
| Project-local standards and procedures | Golden Paths contain local engineering and deployment documents. They own project-specific requirements, technology choices, operations, and implementation evidence; some repeat shared Factory safeguards. | **Keep project-specific deltas; redirect shared normative rules** to Factory sources. Do not refactor Golden Path runtime code or delete evidence merely because it is historical. |
| History and status records | `factory/docs/issues-fixes-changes.md`, `factory/docs/engineering-lessons.md`, `factory/docs/delivery-lifecycle.md`, and `factory/docs/master-checklist.md` have distinct historical, lesson, lifecycle, and current-tracking roles. History is not executable instruction or authorization. | **Keep distinct roles**. Add a concise retrofit record and evidence to the appropriate history/checklist without converting historical notes into gates. |
| Conditional deployment skill | `.github/skills/azure-poc-deploy/SKILL.md` describes Azure POC operations when selected; it is not universal policy or authorization. | **Keep conditional**; link to canonical policy and preserve explicit operation authorization. |

## Category-to-source coverage

| Category | Canonical “what” | Implementation “how” | Verification |
|---|---|---|---|
| Architecture | `factory/standards/engineering-standards.md` | Existing project architecture patterns and `factory/docs/creating-a-golden-path.md`; selected stack templates | Applicable contracts and targeted architecture review |
| Code quality | `factory/standards/engineering-standards.md` | Existing language/framework configuration and project utilities | Formatting, lint, type, and targeted tests |
| Security and identity | Factory engineering standards and applicable identity contracts | Existing delegated-auth patterns, secrets controls, and security workflows | Required denial cases, fail-closed scans, identity-flow review, remediation and retesting; no waiver mechanism |
| Observability | Factory engineering standards | Existing OpenTelemetry/Application Insights and project-specific adapters where selected | Privacy-safe logs/traces and sensitive-data checks where applicable |
| Testing and evaluations | Factory engineering standards, maturity policy, and selected verification contracts | Existing test harnesses, Foundry Native Evals or framework-native equivalents where applicable | Results tied to the exact source/deployment; mandatory applicable AI/model/agent evaluations, not AI-only artifacts for non-AI projects |
| Delivery and operations | Factory engineering standards and maturity policy | GitHub Actions, Bicep/Azure defaults, conditional deployment skill and project runbooks | Applicable CI, smoke, and runbook checks |
| Documentation (cross-cutting) | Factory engineering standards and authoring guide | New optional documentation templates | Selected-artifact, link, template-contract, and acceptance-evidence checks |

## Ownership

The repository does not currently declare `CODEOWNERS` or per-standard
maintainers. For this retrofit, use **Software Factory repository maintainers**
as the accountable role for `factory/standards/`, `factory/maturity/`,
`factory/verification/`, Factory documentation/templates, root contributor
instructions, and shared workflows. This accountable role does not create an
approval mechanism; exception and waiver management is deferred by the owner.
Each Golden Path owner remains accountable for its
project-specific requirements, implementation, operations, and evidence.

## Audit decisions and limits

- The audit found no explicit human owner assignment for Factory standards. The
  proposed accountable role is Software Factory repository maintainers;
  individual/team membership is not represented in repository configuration.
- The initial audit found no `CODEOWNERS` and reported unprotected `main`;
  it did not establish exception-approval authority. That historical acceptance
  gap is superseded by the owner's explicit deferral of waiver management.
  Findings remain fail-closed; neither manifest fields nor PR text waive them.
- Existing readiness schemas, catalog metadata, maturity policy, and project
  manifests have distinct responsibilities. Preserve those boundaries.
- Final selected-source check names are
  `test_selected_internal_markdown_links_resolve` and
  `test_template_sections_cover_part_one_requirements` in
  `factory/verification/tests/test_factory_docs.py`; both passed in the
  initial integrated 63-test suite (one skipped). The refined integrated suite
  ran 99 tests: 97 passed, two skipped (the unselected application adapter and
  Windows symlink creation without privilege). Ruff, formatting, enforcing
  mypy, the synthetic project CLI and whitespace checks passed. YAML parsing
  confirmed POC selection and Prototype inheritance. Independent local
  acceptance passed on tree `b2f4bd7f9cb8e3f1b0ddcb4517b9832ceab87325`,
  including a separate rerun of the suite and 238 local-reference checks
  with zero missing targets. The owner subsequently authorized a delivery-
  efficiency wording refinement in the existing instructions/practices.
  Current-head independent acceptance and hosted evidence are maintained in
  PR #72 rather than duplicated across records.

## Consolidated Part One refinement compliance matrix

The original Part One specification and the owner's December 21 refinement
are the comparison baseline. The refinement supersedes the original exception
approval and waiver-management requirements. References below describe the
Factory implementation, not proof that a customer application is functional,
secure, evaluated, deployed, or production-ready. The local evidence below was
collected from the integrated refinement tree based on `2157aab`; the final PR
description binds hosted results to the exact committed head.

| Requirement | Implementation references | Verification evidence | Remaining gap / disposition |
|---|---|---|---|
| Reuse the audited baseline; do not restart | This before/after map; original baseline `e983982`; pre-refinement head `2157aab` | Original no-edit audit retained; refinement began on a clean existing PR checkout | Satisfied; no second retrofit or generator |
| Six neutral engineering standards; documentation cross-cutting | [Engineering standards](../standards/engineering-standards.md), [contributor workflow](../../AGENTS.md), [authoring guidance](creating-a-golden-path.md) | `test_six_standards_keep_documentation_cross_cutting`, six-template checks and independent criterion 1 passed | No implementation gap |
| Canonical instruction precedence and technology-specific implementation guidance | [Contributor workflow](../../AGENTS.md), [Copilot pointer](../../.github/copilot-instructions.md), [authoring guidance](creating-a-golden-path.md) | Selected links/anchors and policy references passed; independent sweep checked 238 local references with zero missing targets | Existing concise pointers retained; no generator or duplicate instruction source |
| Full POC baseline; 2-3-hour objective is not a waiver | [POC policy](../maturity/poc.yaml), [maturity guidance](../maturity/README.md) | POC baseline regression, YAML parsing and independent criterion 2 passed: application, identity, quality, scans, IaC, telemetry, E2E and evaluation policy reviewed | Factory policy aligned; actual project behavior remains separately verified |
| Prototype inherits POC and expands verification conditionally | [Prototype policy](../maturity/prototype.yaml), [maturity guidance](../maturity/README.md) | Inheritance parsed; independent criterion 3 passed for expanded automated E2E/integration/browser, authorization, evaluations, independence, concurrency/recovery/provenance and conditional channels | No higher-maturity checks imported into POC |
| Production discoverability without duplicating readiness contracts | [Maturity guidance](../maturity/README.md), [readiness contract](readiness-contract.md), [readiness validator](readiness-validator.md) | Readiness/release regressions and independent criterion 4 passed, including blocking failures, evidence, production controls and non-blocking risk boundaries | Existing contracts/release controls unchanged; no new approval mechanism |
| G1-G6 organize applicable checks, not new sequential approvals | [Canonical category crosswalk](../maturity/README.md#organizational-categories-g1g6) | Mapping regression and independent criterion 5 passed: all 11 POC IDs, seven Prototype IDs and six flow IDs mapped once | No duplicate checks or separate gate workflow |
| Critical/High SAST and dependency findings, secrets, unknown and missing evidence block | [Security evaluator](../scripts/security_gate.py), [security workflow](../../.github/workflows/security-gate.yml), [regressions](../verification/tests/test_security_gate.py) | Five security tests and independent security criterion passed: thresholds, unknown/invalid/incomplete evidence, exact-head jobs, missing reports and non-waiving suppression metadata | Final-head hosted scan result and exact SHA: PR #72 |
| No designated exception approver, bypass or waiver mechanism | Approved scope decision above; [current checklist](master-checklist.md#current-work) | Active acceptance records reconciled; independent scope/security review passed | Waiver management explicitly deferred; no finding waived |
| Validate actual project artifacts, sections, checks and local evidence | [Manifest](../verification/contracts/project-compliance-manifest.schema.json), [validator](../verification/scripts/validate_project_compliance.py), [three-file fixture](../verification/fixtures/project-compliance), [project tests](../verification/tests/test_project_compliance.py), existing `contracts` CI job | Positive CLI, omission/invalid-section/4+1/reference/JSON/path negatives and independent criterion 6 passed | Structural only; local Windows symlink privilege skip is disclosed, with Linux execution evidence in PR #72 |
| Applicable AI/model/agent evaluations; ordinary projects stay free of AI-only artifacts | [POC policy](../maturity/poc.yaml), [acceptance template](templates/acceptance-results.md), [project tests](../verification/tests/test_project_compliance.py) | Non-AI fixture and AI dataset/threshold/result/check relationships independently verified; omission/dangling-reference negatives passed | No model calls or successful evaluation claimed by synthetic records |
| Six reusable documentation templates, including 4+1 and one canonical identity flow | [Templates](templates/), [technical design](templates/technical-design.md) | Shared section tests, actual project design/4+1/identity/agent-flow structural tests and independent criterion 7 passed | Structural coverage is not semantic diagram, identity or architecture acceptance |
| All nine advisory delivery practices; useful parallel execution | [Delivery practices](../standards/engineering-standards.md#delivery-practices), [execution log](part-one-retrofit-execution-log.md) | Nine-practice regression retains the existing set. Owner-directed wording refinements clarify stopping after acceptance, scoped authorization, canonical batched evidence and execution versus waiting; current-head verification: PR #72 | No new practice, reporting requirement, process or intermediate approval |
| Preserve runtime Golden Paths and dependencies | Existing Golden Paths and independent-build CI jobs | Parent and independent whole-PR scope checks showed no Golden Path, dependency manifest/lock or existing readiness/release implementation changes | Existing hosted build-shard results: PR #72 |
| Independent acceptance and exact final-head hosted evidence | [Execution log](part-one-retrofit-execution-log.md), [PR #72](https://github.com/ppenumatsa1/agent-blueprints/pull/72) | Independent local PASS, no actionable findings; separate suite rerun: 97 passed, two skips. Final hosted SHA/results are recorded in the PR, not inherited from `2157aab` | Stop for final merge approval; no Part Two, cloud operations or merge performed |
