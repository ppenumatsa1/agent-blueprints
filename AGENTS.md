# Contributor workflow

Follow applicable instructions, including the
[engineering standards](docs/engineering-standards.md). Instructions define
mandatory behavior; follow selected skills for procedures and the active plan
for scope, operations, and checks. Apply applicable contracts, the selected
profile, and its applicable
[maturity controls](factory/maturity/README.md) and
[readiness contract](docs/readiness-contract.md). Other documentation and
history are references, not extra gates. Apply a referenced check when an
instruction, selected skill, contract, or plan requires it. Advisory and future
work is mandatory only when applicable and required or selected.
A plan, checkpoint, or green check does not authorize work or waive safeguards.
Limit execution context to applicable instructions, selected skills, the active
plan, and applicable contracts. Do not automatically discover or load unrelated
blueprint documentation, READMEs, or history during deployment. Consult
references only when needed for a selected operation.

## Plan

- Define scope, non-goals, assumptions, acceptance scenarios, evidence, and
  authorization boundaries. Select the smallest testable slice, operations,
  dependencies, and checks. Record why a check is inapplicable.
- Obtain required approval before editing or executing. Reuse scoped
  authorization as described in the engineering standards.
- Use skills for selected operations and their planned dependencies. Add any
  newly required operation to the plan before execution. Record evidence
  separately.
- Resume from verified checkpoints when their scope, source, environment, and
  evidence remain applicable. Do not repeat completed work unnecessarily.
- Diagnose recoverable failures: record the actual error and state, identify
  the cause when possible, and report authorized recovery options. Do not infer
  missing permissions from an unknown error. Reconcile ambiguous writes before
  any safe, authorized retry.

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
