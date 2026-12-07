# Contributor workflow

Follow the [Copilot instructions](.github/copilot-instructions.md) and
[engineering standards](docs/engineering-standards.md). Instructions define
mandatory behavior. Selected skills provide procedures; the active plan
selects scope, operations, and checks. Applicable contracts define
machine-readable requirements. Apply them and the requirements of the
selected profile, including applicable controls in the
[maturity catalog](factory/maturity/README.md). Unrelated profiles, other
documentation, and history do not add gates. Apply the
[readiness contract](docs/readiness-contract.md) only to its applicable scope.
Advisory or future work is not mandatory unless an applicable requirement
or the active plan selects it.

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

- For blueprint or generator changes, verify independent default and applicable
  profile builds outside this checkout. Follow the applicable framework
  procedures and CI. Use isolated fixtures for local browser tests.
- After contract changes, run `python -m unittest discover -s tests -v` in an
  isolated environment with `requirements-dev.txt` installed.
- Select checks for the change. Record tests, evaluations, security checks,
  and telemetry separately. State coverage, `passed`, `failed`, `blocked`, or
  `unverified` results, and remaining gaps. Bind evidence to the exact source
  and environment, and to deployment revision and image digest when applicable.
- For each meaningful PR, update affected documentation, the
  [master checklist](docs/master-checklist.md), and
  [change history](docs/issues-fixes-changes.md). Record acceptance criteria,
  evidence or a PR link, and next action in the checklist. Mark completion
  only when evidence supports it; these records do not add gates.
- Preserve the [original architecture HTML](docs/software-factory.html) unless
  its revision is explicitly requested.
