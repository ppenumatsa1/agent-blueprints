# Contributor workflow

Follow applicable instructions, including the
[engineering standards](factory/standards/engineering-standards.md). Instructions define
universal behavior and security; selected skills describe conditional
procedures and implementation dependencies. The active plan selects scope,
operations, and checks, and a selected case can require its own checks.
The selected [POC](factory/maturity/poc.yaml) or
[Prototype](factory/maturity/prototype.yaml) policy is the sole authority for
maturity-specific flows and gates. Enforce applicable contracts, including the
[readiness contract](factory/docs/readiness-contract.md) when applicable, without
importing unselected maturity controls through contracts, skills, reference
documents, historical plans, or inherited session context. Other documentation
and history are references, not extra gates.
A plan, checkpoint, or green check does not authorize work or waive safeguards.
Project profile and project-owned records are scoped, not universal paperwork. When a
project uses or requires a profile, select it through
[the project-compliance manifest](factory/verification/contracts/project-compliance-manifest.schema.json):
its six engineering standard IDs are `architecture`, `code-quality`,
`security-identity`, `observability`, `testing-evaluations`, and
`delivery-operations`, with `documentation` retained as a cross-cutting
compatibility ID; maturity values are `poc`, `prototype`, and `production`.
Use the [maturity guidance](factory/maturity/README.md) for the canonical
nonsequential G1–G6 categories and the catalog/formal-readiness distinction.
Canonical requirements remain in the [engineering standards](factory/standards/engineering-standards.md);
apply only selected or otherwise applicable standards and checks. Use the
[authoring guide](factory/docs/creating-a-golden-path.md) and choose only the
relevant [project templates](factory/docs/templates/); omit inapplicable
sections and artifacts rather than creating empty documents. Keep the active
plan, its scoped authorization, applicable checks, and revision/environment-bound
evidence discoverable in the project records. The manifest and templates do
not create additional gates.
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

- Follow the [verification commands](factory/verification/README.md). Use isolated
  fixtures for local browser tests and verify affected Golden Paths independently.
- Run selected and otherwise required checks. Record tests, evaluations,
  security checks, and telemetry separately when performed or required. State
  coverage, `passed`, `failed`, `blocked`, or `unverified` results, and
  remaining gaps. Identify the relevant source and environment, and deployment
  revision or image digest when required or observed; do not claim stronger
  provenance than the evidence establishes.
- For each meaningful PR, update affected documentation, the
  [master checklist](factory/docs/master-checklist.md), and
  [change history](factory/docs/issues-fixes-changes.md). Record acceptance criteria,
  evidence or a PR link, and next action in the checklist. Mark completion
  only when evidence supports it; these records do not add gates.
- Preserve the [original architecture HTML](docs/software-factory.html) unless
  its revision is explicitly requested.
