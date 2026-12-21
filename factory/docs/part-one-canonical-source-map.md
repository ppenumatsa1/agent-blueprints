# Part One canonical-source map

**Audit baseline:** `e9839827cd0724fa3fd39238b1df77b87d40c1c0` on `main`,
including merged PRs #70 and #71.

**Audit status:** Complete before implementation edits. Findings were gathered
by parallel read-only inventories.

**Map status:** “After” records the actual in-progress implementation
disposition. Update it with final verification and acceptance evidence before
the Part One PR is ready.

| Standard or asset | Before: canonical source, owner, applicability, consumers, and checks | After: disposition |
|---|---|---|
| Core engineering standards | `factory/standards/engineering-standards.md`; Factory-wide, applies according to selected project profile and operation. Entry point is root `AGENTS.md`; Golden Paths link to it. Verification is targeted checks and acceptance review, not the document alone. The nine delivery practices are advisory. | **Kept and extended** with seven distinct category sections (six engineering categories plus documentation), maturity applicability, reusable implementation pointers, and verification expectations. Existing delivery practices remain advisory. |
| Maturity policy and selection | `factory/maturity/{README.md,poc.yaml,prototype.yaml}`; Factory policy owner not explicitly named. Root `AGENTS.md` and active plans select policy. Verification is by selected profile checks and applicable acceptance. The POC profile defers Prototype-only gates unless another applicable requirement selects them. | **Keep** these files as the sole authorities. Clarify links only; do not activate Prototype/Production gates for POC or equate formal readiness targets with catalog maturity. |
| Existing blueprint manifest | `factory/verification/contracts/blueprint-manifest.schema.json`; catalog metadata consumed by catalog integrations. The Golden Path authoring guide says it is optional when a consumer needs it; it does not select maturity or prove readiness. | **Keep distinct and optional**. Do not repurpose it as a project compliance manifest. |
| Project compliance manifest | No shared project-level profile/compliance manifest was identified. | **Added** `factory/verification/contracts/project-compliance-manifest.schema.json` with valid/invalid synthetic examples. It records project, selected profile, stack/agent context, applicable standards, templates, required checks, and evidence references; it is not authorization, a readiness verdict, or release approval. |
| Contributor instructions | Root `AGENTS.md` is the canonical contributor workflow. `.github/copilot-instructions.md` points to it. No nested `AGENTS.md` or competing Copilot instruction file was identified. | **Kept and updated** root `AGENTS.md` with concise selection/reference guidance. `.github/copilot-instructions.md` remains a concise pointer. |
| Golden Path authoring guidance | `factory/docs/creating-a-golden-path.md` contains inline suggested layouts, document headings, and a task-plan outline. It states there is no project generator; no standalone starter/scaffold tree was found. | **Kept and reconciled** current guidance with optional template capability. No generator is claimed or introduced. |
| Documentation formats | Business/technical specifications, architecture and flow documentation, identity, runbooks, decisions, and acceptance evidence are currently project-owned and vary by Golden Path. Factory authoring guidance provides examples but not a common template set. | **Added six optional templates** under `factory/docs/templates/`: project README, business specification, technical design, operations runbook, decision history, and acceptance results. The technical design template contains the canonical end-to-end identity flow. Apply only artifacts relevant to the selected profile/project; avoid empty paperwork. |
| Formal readiness contracts | `factory/verification/contracts/`, `factory/verification/readiness/`, and `docs/readiness-contract.md`; used when a formal readiness assessment is selected or required. Formal targets are `prototype`, `production_candidate`, and `customer_validated`, not aliases for catalog POC/Prototype. | **Keep separate and preserve semantics**. Do not infer universal gate status from their presence or merge them into the new project manifest. |
| Security enforcement | `.github/workflows/security-gate.yml`, `.github/workflows/ci.yml`, `factory/scripts/security_gate.py`, and `factory/verification/tests/test_security_gate.py`. Gitleaks blocks findings; CodeQL, OSV, and dependency review originally blocked Critical/unclassified or unknown findings, with lower severities reported. Exact PR-head/merge checks and coverage checks are present. | **Kept and extended** the shared gate to block actionable Critical and High SAST/dependency findings while retaining fail-closed unknown handling, secret blocking, coverage, and revision binding. Tests cover thresholds. No authorized exception approver is configured; no self-asserted waiver or bypass was added. |
| Other workflow checks | `.github/workflows/ci.yml` runs Factory verification tests and project checks. `.github/workflows/cloud-validation.yml` covers cloud validation. `.github/workflows/knowledge-agent.yml` has a narrower Gitleaks flow. No general Markdown/link/template contract job was identified. | **Kept distinct workflow purposes**. Contract tests validate the compliance-manifest examples; `factory/verification/tests/test_factory_docs.py` checks selected local Markdown links and required sections in all six templates. Both checks passed in the integrated 63-test suite (one unrelated scenario skipped). No unrelated deployment behavior was added. |
| Factory catalog and architecture | `factory/docs/blueprint-catalog.md` is the status index; `factory/docs/agent-blueprints-architecture.md` describes Factory/project boundaries. Both distinguish project-owned runtime and current maturity evidence. | **Keep**; update only references made inaccurate by this retrofit. Preserve dated status qualifiers and no-Factory-runtime-dependency boundaries. |
| Project-local standards and procedures | Golden Paths contain local engineering and deployment documents. They own project-specific requirements, technology choices, operations, and implementation evidence; some repeat shared Factory safeguards. | **Keep project-specific deltas; redirect shared normative rules** to Factory sources. Do not refactor Golden Path runtime code or delete evidence merely because it is historical. |
| History and status records | `factory/docs/issues-fixes-changes.md`, `factory/docs/engineering-lessons.md`, `factory/docs/delivery-lifecycle.md`, and `factory/docs/master-checklist.md` have distinct historical, lesson, lifecycle, and current-tracking roles. History is not executable instruction or authorization. | **Keep distinct roles**. Add a concise retrofit record and evidence to the appropriate history/checklist without converting historical notes into gates. |
| Conditional deployment skill | `.github/skills/azure-poc-deploy/SKILL.md` describes Azure POC operations when selected; it is not universal policy or authorization. | **Keep conditional**; link to canonical policy and preserve explicit operation authorization. |

## Category-to-source coverage

| Category | Canonical “what” | Implementation “how” | Verification |
|---|---|---|---|
| Architecture | `factory/standards/engineering-standards.md` | Existing project architecture patterns and `factory/docs/creating-a-golden-path.md`; selected stack templates | Applicable contracts and targeted architecture review |
| Code quality | `factory/standards/engineering-standards.md` | Existing language/framework configuration and project utilities | Formatting, lint, type, and targeted tests |
| Security and identity | Factory engineering standards and applicable identity contracts | Existing delegated-auth patterns, secrets controls, and security workflows | Required denial cases, scans, identity-flow review, and auditable exceptions |
| Observability | Factory engineering standards | Existing OpenTelemetry/Application Insights and project-specific adapters where selected | Privacy-safe logs/traces and sensitive-data checks where applicable |
| Testing and evaluations | Factory engineering standards, maturity policy, and selected verification contracts | Existing test harnesses and framework-native evaluations when applicable | Results tied to the exact source/deployment; agent evaluations only for agent projects |
| Delivery and operations | Factory engineering standards and maturity policy | GitHub Actions, Bicep/Azure defaults, conditional deployment skill and project runbooks | Applicable CI, smoke, and runbook checks |
| Documentation (cross-cutting) | Factory engineering standards and authoring guide | New optional documentation templates | Selected-artifact, link, template-contract, and acceptance-evidence checks |

## Ownership

The repository does not currently declare `CODEOWNERS` or per-standard
maintainers. For this retrofit, use **Software Factory repository maintainers**
as the accountable role for `factory/standards/`, `factory/maturity/`,
`factory/verification/`, Factory documentation/templates, root contributor
instructions, and shared workflows. This role assignment does not establish
which person may approve a security exception; that remains a separate,
unresolved human decision. Each Golden Path owner remains accountable for its
project-specific requirements, implementation, operations, and evidence.

## Audit decisions and limits

- The audit found no explicit human owner assignment for Factory standards. The
  proposed accountable role is Software Factory repository maintainers;
  individual/team membership is not represented in repository configuration.
- No `CODEOWNERS` file was present, and GitHub reports that `main` is not
  protected. The authorized human who may approve time-limited Critical/High
  exceptions is therefore unestablished. A clarification request was sent but
  the user was unavailable. Keep findings fail-closed and do not treat manifest
  fields or PR text as authenticated approval; record the exact remaining
  decision in the PR and seek the user's confirmation before enabling waivers.
- Existing readiness schemas, catalog metadata, maturity policy, and project
  manifests have distinct responsibilities. Preserve those boundaries.
- Final selected-source check names are
  `test_selected_internal_markdown_links_resolve` and
  `test_template_sections_cover_part_one_requirements` in
  `factory/verification/tests/test_factory_docs.py`; both passed in the
  integrated 63-test suite (one skipped). The authorized exception approval
  process remains a human-dependent acceptance gap and is not represented as
  complete.
