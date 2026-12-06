# Agent Blueprints contributor playbook

Follow [Copilot instructions](.github/copilot-instructions.md),
[engineering standards](docs/engineering-standards.md), and the applicable
[readiness contract](docs/readiness-contract.md). The
[maturity catalog](factory/maturity/README.md) describes intended outcomes;
it does not authorize actions or replace formal readiness requirements.

## Scope and implementation

- Define scope, non-goals, assumptions, acceptance scenarios, evidence, and
  authorization boundaries. Select the smallest testable slice, its operations,
  dependencies and applicable gates, and obtain any required authorization
  before editing or executing. Document the reason when a check is genuinely
  inapplicable. The task plan selects work; applicable skills and runbooks
  describe execution; actual execution records evidence.
- Treat reference repositories as behavior and architecture comparisons; do
  not copy their code, fixtures, prompts, schemas, or telemetry configurations.
  Preserve required license notices when reuse is explicitly approved.
- Prefer supported native framework and platform capabilities. Verify pinned
  SDK behavior before adding custom adapters or telemetry. Keep generated
  projects independent of this checkout.

## Verification and evidence

- Select checks according to the change, dependencies, and authorized task.
  Required CI, security, and release gates remain mandatory; never silently
  skip, weaken, or relabel failed or unverified checks.
- For MAF blueprint or generator changes, use
  [the generator](scripts/instantiate_maf.py) to instantiate default and
  applicable profile projects outside this checkout and verify independent
  buildability. Use the credential-free recipes in [CI](.github/workflows/ci.yml),
  [MAF development](blueprints/maf/workflow/docs/development.md), and
  [Order Resolution](profiles/order-resolution/README.md); run full-stack
  checks when they are applicable. Local browser tests use isolated fixtures,
  not user tabs or live browser state.
- Keep tests, evaluations, security checks, and telemetry distinct. Record
  exact coverage boundaries, `passed`, `failed`, `blocked`, or `unverified`
  results, and remaining gaps. CI, schema validity, or fixture results do not
  establish live or production readiness.
- Bind evidence to the exact source revision and environment, and to the
  deployment revision and immutable image digest when applicable. Retain private
  artifacts outside Git; do not infer independent human review from a fixture
  or a single operator using separate accounts.
- For each meaningful PR, update [the master checklist](docs/master-checklist.md),
  [implementation plan](docs/implementation-plan.md),
  [change history](docs/issues-fixes-changes.md), and relevant architecture
  documentation with acceptance criteria, evidence or a PR link, and next
  action. Mark completion only when implemented and supported by evidence.
  Preserve [the original architecture HTML](docs/software-factory.html) unless
  its revision is explicitly requested.

## Deployment and observation

- Before Azure deployment, require explicit scoped authorization, successful
  exact-head CI, and applicable security evidence. Run only authorized steps
  and account for dependencies before omitting an unchanged component.
- Coordinate cloud mutations through one writer; journal operations where
  required and reconcile ambiguous writes before retrying. Preserve existing
  identities, secrets, authorization, idempotency, and unrelated settings.
  Do not treat earlier-head CI, missing evidence, or local fixtures as a pass.
- For the Order Resolution development POC, use the
  [existing-resource skill](.github/skills/azure-poc-deploy/SKILL.md) and its
  linked procedures and security gate for the operations selected by the
  authorized task plan.
