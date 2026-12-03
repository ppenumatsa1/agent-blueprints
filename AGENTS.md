# Agent Blueprints — Software Factory Playbook

This playbook defines the repeatable contributor workflow for building,
verifying, and observing framework-native blueprints in this repository. It
complements—and must remain consistent with—[`.github/copilot-instructions.md`](.github/copilot-instructions.md)
and the [engineering standards](docs/engineering-standards.md).

## Core boundaries

- **Public repository hygiene:** Never commit credentials, secrets, customer
  data, tenant/subscription IDs, private evidence, or copied scenario code.
  Use synthetic fixtures (`scenarios/`) for shared examples and CI.
- **Framework-native & independently deployable:** Keep each blueprint
  self-contained via [`scripts/instantiate_maf.py`](scripts/instantiate_maf.py).
  Do not add a shared runtime dependency or conflate conversation, framework
  checkpoints, business state, and human approval.
- **Out-of-the-box platform first:** Prefer native MAF workflow primitives,
  Foundry-managed checkpoints, and AgentServer-owned OpenTelemetry. Verify
  pinned SDK behavior with tests before adding custom application adapters or
  telemetry signals.
- **Evidence-first POC discipline:** Prove the smallest authorized end-to-end
  synthetic cycle on the exact CI-validated candidate, record all findings
  (UI, telemetry, validation/evals, security, functionality), fix concrete
  blockers first, and iterate on non-blocking parity improvements afterward.
- **Separate authorization for cloud actions:** Writing code, approving a
  plan, or running local validation never authorizes Azure resource creation,
  deployments, migrations, RBAC changes, or live submissions.

---

## Delivery lifecycle

### 1. Intake (Spec → Scope & Acceptance)

1. Convert the specification into explicit scope, non-goals, assumptions,
   unknowns, canonical synthetic acceptance scenarios (for example
   [`scenarios/order-resolution/`](scenarios/order-resolution/)), evidence
   requirements, and safety/authorization boundaries.
2. Treat external reference repositories solely as behavior and architecture
   comparisons—never copy code, fixtures, prompts, schemas, or telemetry
   configs verbatim.
3. Agree on the smallest testable slice and obtain approval before editing
   code or requesting cloud execution. Record already granted authorization
   with its target, operations and limits; do not repeatedly request the same
   approval when those conditions remain satisfied, or infer authority for
   future work from it.

### 2. Implement & Test Locally (Full Stack)

1. Implement using native framework APIs and focused regression tests mapped
   to explicit requirements. Keep business state authoritative in PostgreSQL
   and workflow pause/checkpoint ownership in the framework host.
   Where appropriate, use bounded Fleet tracks with clear file ownership and
   agreed interfaces; integrate on one candidate rather than duplicating work.
2. Instantiate **both** default and profile candidates outside the repository
   checkout with `scripts/instantiate_maf.py` and verify independent
   buildability.
3. Run the credential-free full local stack using the canonical recipes in
   [`.github/workflows/ci.yml`](.github/workflows/ci.yml),
   [`profiles/order-resolution/README.md`](profiles/order-resolution/README.md),
   and [`blueprints/maf/workflow/docs/development.md`](blueprints/maf/workflow/docs/development.md):
   - **Root contracts & publisher tests:** isolated Python environment with
     `requirements-dev.txt`, `python -m unittest discover -s tests -v` and
     `scripts/foundry/tests`.
   - **Generated backend & PostgreSQL:** `uv sync --locked`, Ruff lint/format,
     disposable local PostgreSQL migrations and full unit/security/persistence
     suites.
   - **Hosted agent SDK & container smoke:** hosted-first `PYTHONPATH` SDK
     tests plus offline container build and `--network none` startup verification.
   - **Frontend & isolated browser E2E:** `npm ci`, unit tests, production
     build, CSP check, and isolated headless Playwright Chromium suites (never
     user tabs or live browser state).
   - **Local Compose stack:** disposable Compose project on unique loopback
     ports (`web` + `api` + PostgreSQL), migrations, `/healthz` (`204`),
     unauthenticated denial (`401`), CSP header, non-root container check, and
     clean teardown.
   - **Deterministic evaluation & readiness:** generated evidence runner and
     local `python -m readiness` contract check.
4. Keep **tests**, **evals**, **security checks**, and **telemetry** distinct.
   Record exact coverage boundaries (for example Compose smoke vs. isolated
   Playwright fixtures vs. hosted SDK loopback) rather than claiming combined
   live coverage.

### 3. Validate & Security Review

1. Verify authentication, server-side case/actor authorization, distinct-actor
   HITL isolation (self-approval disabled by default), idempotency, privacy-safe
   logging/telemetry, secret handling, CSP, non-root execution, and pinned
   dependencies against [`docs/azure-foundry/application-security.md`](docs/azure-foundry/application-security.md)
   and [`docs/readiness-contract.md`](docs/readiness-contract.md).
2. Classify every check honestly as `passed`, `failed`, `blocked`, or
   `unverified`. Never weaken, skip, or relabel failed or unverified checks.
   A green CI job, schema validation, or fixture pass is not live or production
   readiness.
   For the current PR #62 synthetic development MVP, the in-progress
   [GitHub and application security gate](docs/azure-foundry/application-security.md#planned-github-and-application-security-gate)
   blocks critical or unclassified findings, verified secrets, failed
   security-critical checks and missing, stale or failed required evidence.
   Track lower findings with disposition and follow-up unless they meet a hard
   stop; production rules remain unchanged. No AI-model verdict exists or is
   required.
3. On meaningful PRs, update [`docs/master-checklist.md`](docs/master-checklist.md),
   [`docs/implementation-plan.md`](docs/implementation-plan.md),
   [`docs/issues-fixes-changes.md`](docs/issues-fixes-changes.md), and relevant
   architecture docs while preserving [`docs/software-factory.html`](docs/software-factory.html).

### 4. Deploy & Observe (Separately Authorized Only)

Execute only after exact-head CI succeeds and explicit Azure authorization is
granted:

`Exact-head CI + security evidence` → `Immutable image digests` → `Journaled deploy on existing resources` → `Live E2E` → `Evals` → `App Insights & Foundry traces` → `Structured triage`

Parallelize independent preparation, not cloud mutations: one coordinated
writer performs migrations, publication, routing and app updates in sequence.
Record ambiguous writes and reconcile before retrying. Report blockers and
unverified evidence rather than treating plans or earlier-head CI as passes.
PR #62 has scoped authorization for its planned existing-resource synthetic
rollout after its gates; this is not a blanket grant for later work.

- **Authoritative POC deployment:** Follow
  [`.github/skills/azure-poc-deploy/SKILL.md`](.github/skills/azure-poc-deploy/SKILL.md)
  and [`docs/azure-foundry/hosting.md`](docs/azure-foundry/hosting.md). This
  POC deploys API and web Container Apps and publishes the hosted agent via
  the repository's journaled publisher (`scripts/foundry/publish_order_resolution_hosted.py`)
  with a fixed 100% serving-version precondition and preserved identities and
  secrets. Do **not** substitute generic `azd deploy` (`host: azure.ai.agent`),
  provision resources, broaden permissions, or enable the legacy protected
  self-decision flag. Strict cases retain distinct-actor safeguards; an
  explicitly approved shared-mode MVP must follow its own per-case policy
  and admission requirements.
- **Skills & official references at execution time:**
  - `azure-poc-deploy`: authorized existing-resource POC rollout and live E2E.
  - `microsoft-foundry` (`observe`, `trace`, `troubleshoot`): separately
    authorized evaluation workflows and read-only trace/log analysis.
  - `azure-diagnostics` & Microsoft Learn (`microsoft-docs`,
    `microsoft-code-reference`): read-only Azure troubleshooting and SDK/API
    verification.
- **Telemetry & traces:** Inspect exact synthetic traces in Application
  Insights (see `profiles/order-resolution/verification/queries/workflow-transaction.kql`
  and [`docs/azure-foundry/readiness.md`](docs/azure-foundry/readiness.md))
  and record Foundry portal visibility separately. Keep native spans, error
  signals, and privacy controls intact; track open findings (such as Policy
  `#65` and SDK privacy `#66`) honestly without waiving them.
- **Issue triage:** Log findings across **UI**, **Telemetry**,
  **Validation/Evals**, **Security**, and **Functionality** with exact source
  SHA, deployment revision, sanitized reproducer, impact, and next action
  before starting non-blocking parity iterations.

### 5. Automation-Ready Operation

- Reuse existing repeatable contracts and runners:
  - Credential-free CI: [`.github/workflows/ci.yml`](.github/workflows/ci.yml)
  - Guarded manual cloud validation: [`.github/workflows/cloud-validation.yml`](.github/workflows/cloud-validation.yml)
  - Readiness & release evidence validators: [`docs/readiness-validator.md`](docs/readiness-validator.md)
    and [`docs/azure-foundry/readiness.md`](docs/azure-foundry/readiness.md)
- Bind every evidence artifact to exact commit SHA, environment, and (when
  deployed) immutable deployment revision and image digest.
- Retain private artifacts outside Git and document any remaining manual
  approval or distinct-actor evidence step. Do not add push-to-deploy
  automation before observing and triaging the first authorized cycle.
