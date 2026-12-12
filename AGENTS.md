# Contributor workflow

Follow applicable instructions, including the
[engineering standards](docs/engineering-standards.md). Instructions define
universal behavior and security; selected skills describe conditional
procedures and implementation dependencies. The active plan selects scope,
operations, and checks, and a selected case can require its own checks.
The selected [POC](factory/maturity/poc.yaml) or
[Prototype](factory/maturity/prototype.yaml) policy is the sole authority for
maturity-specific flows and gates. Enforce applicable contracts, including the
[readiness contract](docs/readiness-contract.md) when applicable, without
importing unselected maturity controls through contracts, skills, reference
documents, historical plans, or inherited session context. Other documentation
and history are references, not extra gates.
A plan, checkpoint, or green check does not authorize work or waive safeguards.
Limit execution context to applicable instructions, selected skills, the active
plan, and applicable contracts. Do not automatically discover or load unrelated
blueprint documentation, READMEs, or history during deployment. Consult
references only when needed for a selected operation.

## Plan

- Define scope, non-goals, assumptions, acceptance scenarios, evidence, and
  authorization boundaries. Select the smallest testable slice, operations,
  dependencies, and checks. Record applicability decisions for required checks;
  unselected maturity controls need no applicability review.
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
- Run selected and otherwise required checks. Record tests, evaluations,
  security checks, and telemetry separately when performed or required. State
  coverage, `passed`, `failed`, `blocked`, or `unverified` results, and
  remaining gaps. Identify the relevant source and environment, and deployment
  revision or image digest when required or observed; do not claim stronger
  provenance than the evidence establishes.
- For each meaningful PR, update affected documentation, the
  [master checklist](docs/master-checklist.md), and
  [change history](docs/issues-fixes-changes.md). Record acceptance criteria,
  evidence or a PR link, and next action in the checklist. Mark completion
  only when evidence supports it; these records do not add gates.
- Preserve the [original architecture HTML](docs/software-factory.html) unless
  its revision is explicitly requested.
