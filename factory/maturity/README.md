# Maturity profiles

## Select a Profile

The active catalog maturity levels are:

- [`poc.yaml`](poc.yaml): proof of concept, with POC 1 and POC 2 as increments.
- [`prototype.yaml`](prototype.yaml): Prototype (MVP).

These YAML files are the sole authoritative sources for maturity-specific
flows and gates. They are human-reviewed policy, not an executable validator,
authorization, release approval, or runtime dependency. Other documentation
should link to them rather than repeat their requirements; implementations
own their technology-specific procedures and evidence mappings. The engineering
standards define the framework-neutral what; project templates and implementations
define the stack-specific how.

Select the profile, scope, operations, and applicable checks in the task plan.
The plan does not authorize work or waive applicable safeguards, contracts,
or implementation prerequisites. Record evidence against the actual source
and environment and distinguish passed, failed, blocked, and unverified
outcomes.

POC's **2–3 hour target is an objective, not a bypass** of the baseline in
[`poc.yaml`](poc.yaml). Build the functional end-to-end application and retain
the applicable documentation, identity, code quality, security, CI/CD and IaC,
telemetry, E2E, evaluation, and structural-compliance evidence. Reduce scope or
report a blocked/unverified result rather than omit a required safeguard to
meet the clock. Small projects may combine required content in canonical
documents using the [six templates](../docs/templates/).

Prototype inherits POC and adds only its applicable expanded controls in
[`prototype.yaml`](prototype.yaml). Approval, separate submitter/reviewer, and
role-specific tool controls remain conditional on the selected case or policy;
they are not new approvals introduced by this catalog. Prototype-only or
Production controls do not apply to POC unless separately required by the
selected operation, scenario, applicable policy, or implementation.

## Networking defaults

| Requirement | POC | Prototype | Production |
| --- | --- | --- | --- |
| Networking | Public endpoints; minimize infrastructure complexity | Public endpoints by default; private networking optional | Private networking for backend dependencies, with controlled public ingress where necessary |
| VNet integration | Not required | Optional | Required where applicable |
| Private endpoints | Not required | Optional | Required for supported private dependencies |
| Authentication and authorization | Required | Required | Required |

Public endpoints do not mean anonymous access. Authentication, server-side
authorization, HTTPS, and tenant policy compliance apply at every maturity.
These defaults never override stricter tenant or resource policies. POC and
Prototype topology defaults are recorded in their respective YAML profiles;
Production guidance here does not create a new `production.yaml`, formal gate,
or requirement to retrofit private networking into an unrelated POC.

## Organizational Categories (G1–G6)

This is the canonical primary-category mapping for existing policy/check IDs.
G1–G6 are **not sequential gates, human approvals, or duplicate checks**.
They organize checks and evidence; they do not change applicability or outcomes.
An ID with several concerns has one primary category below; link its evidence
from other concerns instead of creating or rerunning a duplicate check.
Flow IDs refer to the existing `flow` entries in `poc.yaml`.

| Category | Existing policy/check IDs and flow anchors | Baseline POC versus applicable extras |
| --- | --- | --- |
| G1 Build and quality | `POC-09`; `local-validation`, `ci` | Modular code, centralized errors, formatting/lint/typing/build checks, and essential state/effect safety. Exhaustive reliability verification is not a POC default. |
| G2 Security and identity | `POC-04`, `POC-05`, `POC-06`, `POC-07`, `POC-08`; `PROTOTYPE-05`, `PROTOTYPE-07` | POC authentication, server-side authorization, blocking automated scans, and applicable protected/tool boundaries. Approval or separate identities apply only when required. Prototype expands authorization, concurrency, and identity-isolation verification. |
| G3 Deployment | `deployment`; `PROTOTYPE-01`, `PROTOTYPE-02`, `PROTOTYPE-04` | POC repeatable CI/CD, IaC for applicable infrastructure, authorized affected-component deployment/reuse, and observed deployment identity. Independent provenance, durable deployment journals, and hosted-agent promotion are applicable Prototype extras. |
| G4 Observability | `POC-10` | POC privacy-safe structured logs, traces, and error visibility. Prototype expands inherited observability with metrics and dashboards. |
| G5 Business verification | `POC-02`, `POC-03`, `POC-11`; `smoke-and-e2e`, `outcomes-and-reporting`; `PROTOTYPE-06` | Functional application, core E2E outcomes, and mandatory applicable AI/model/agent evaluations with evidence. Prototype adds comprehensive automated integration/E2E, browser checks where applicable, expanded evaluations, and independent verification. |
| G6 Governance and operational readiness | `POC-01`; `implement`; `PROTOTYPE-03` | POC scoped authorization, proportionate specs/diagrams/4+1 views, canonical identity flow, structural compliance, and revision-bound records. Comprehensive operational snapshots are an applicable Prototype extra; formal Production readiness remains separately selected. |

Map project implementation checks to these categories without renaming their
existing IDs. `architecture` and `code-quality` checks usually organize under
G1, `security-identity` under G2, `delivery-operations` under G3 or G6 according
to purpose, `observability` under G4, and `testing-evaluations` under G5.
Documentation is cross-cutting across all six engineering standards; its
compatibility ID `documentation` is not a seventh standard. Document/manifest
traceability checks can organize under G6 without duplicating domain checks.
The [structural validator](../verification/README.md#project-structural-compliance)
checks declared project structure and references, not functional, security,
evaluation, or formal readiness acceptance.

## Production and Formal Readiness

The manifest profile vocabulary remains `poc`, `prototype`, and `production`.
`production` selects standards for production-scoped work, not an active
catalog YAML policy or an alias for a formal readiness target. There is no
`production.yaml`.

The [readiness contract](../docs/readiness-contract.md) and
[validator](../docs/readiness-validator.md) retain their existing semantics
when a formal assessment is selected or required. Their targets are
`prototype`, `production_candidate`, and `customer_validated`; none is an
alias for POC, and the validator has no `poc` target. Production candidate
and customer validation remain available as explicit formal assessments, not
active catalog levels. A catalog claim and a formal validator result do not
imply one another.

Production-scoped work retains the existing formal readiness contracts and
release safeguards when applicable: comprehensive security and reliability,
operational readiness, continuous regression testing and applicable model/agent
evaluations, deployment governance, recovery and rollback, and auditable
operations. Apply these through the existing contracts and implementation-owned
controls, not another approval mechanism. Follow the
[readiness validator guidance](../docs/readiness-validator.md), existing
[release-evidence contract](../verification/contracts/release-evidence.schema.json),
and [release-evidence validator](../verification/readiness/release.py);
do not copy them into a new maturity policy. Release evidence is diagnostic
and non-authorizing, and its aggregate is not a POC acceptance gate.
This guidance neither adds approval mechanisms nor changes the existing
formal readiness decisions or release authorization.

See the [contract inventory](../verification/contracts/README.md) and
[engineering standards](../standards/engineering-standards.md) for applicable
contract and safeguard boundaries.
