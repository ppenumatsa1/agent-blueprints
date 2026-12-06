# Contributor workflow

Follow the [Copilot instructions](.github/copilot-instructions.md) and
[engineering standards](docs/engineering-standards.md). Use the
[maturity catalog](factory/maturity/README.md) and
[readiness contract](docs/readiness-contract.md) for applicable acceptance.

## Plan

- Define scope, non-goals, assumptions, acceptance scenarios, evidence, and
  authorization boundaries. Select the smallest testable slice, operations,
  dependencies, and checks. Record why a check is inapplicable.
- Obtain required approval before editing or executing. Reuse scoped
  authorization as described in the engineering standards.
- Use skills for selected operations and their planned dependencies. Add any
  newly required operation to the plan before execution. Record evidence
  separately.

## Implement and verify

- For MAF blueprint or generator changes, instantiate default and applicable
  profile projects outside this checkout with
  [the generator](scripts/instantiate_maf.py). Verify independent builds.
  Follow [CI](.github/workflows/ci.yml),
  [MAF development](blueprints/maf/workflow/docs/development.md), and
  [Order Resolution](profiles/order-resolution/README.md). Run applicable
  full-stack checks. Use isolated fixtures for local browser tests.
- After contract changes, run `python -m unittest discover -s tests -v` in an
  isolated environment with `requirements-dev.txt` installed.
- Select checks for the change. Record tests, evaluations, security checks,
  and telemetry separately. State coverage, `passed`, `failed`, `blocked`, or
  `unverified` results, and remaining gaps. Bind evidence to the exact source
  and environment, and to deployment revision and image digest when applicable.
- For each meaningful PR, update the [master checklist](docs/master-checklist.md),
  [change history](docs/issues-fixes-changes.md), and relevant architecture
  documentation. Record acceptance criteria, evidence or a PR link, and next
  action in the checklist. Mark completion only when evidence supports it.
- Preserve the [original architecture HTML](docs/software-factory.html) unless
  its revision is explicitly requested.
