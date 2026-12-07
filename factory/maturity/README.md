# Maturity profiles

This directory is the central, framework- and application-neutral description
of what an agent project should demonstrate at each maturity level:

- [`poc.yaml`](poc.yaml) defines two incremental proof-of-concept milestones.
- [`prototype.yaml`](prototype.yaml) and
  [`production.yaml`](production.yaml) record the current high-level direction.

These YAML files are a human-reviewed catalog, not a schema, validator,
authorization, release gate, or runtime dependency. A profile describes
outcomes and acceptance evidence; each implementation owns its technology-
native implementation, tests, and evidence mapping. Keep project-specific
policy and procedures in the applicable project documentation and authorized
task plan rather than copying them into this catalog.

## Selecting and interpreting a profile

The task owner records the selected profile and milestone, scope, synthetic
scenario, environment, source revision, authorized operations, applicable
checks, and approval mode when relevant in the task-specific plan. Only the
authorized scope is assessed. POC 1 demonstrates the minimum functional,
scoped end-to-end workflow, including controls required for that workflow.
POC 2 builds on POC 1 and demonstrates additional capabilities required by
the project. If no additional capability is required, POC 2 is not
automatically passed.

Approval, tool, role, persistence, and effect checks apply when the relevant
capability is in scope or required by applicable policy. A capability is
inapplicable only when the scoped workflow does not use it and no applicable
policy requires it. A missing required capability or evidence remains
unverified or failed; it must not be classified as inapplicable. This catalog
does not authorize an exception to an existing safeguard. A capability listed
as an additional POC 2 example is still assessed in POC 1 when the selected
scenario or applicable policy requires it.

Record evidence against its actual environment and revision. Distinguish
`passed`, `failed`, `blocked`, and `unverified`; a missing observation is not a
pass. Identify mocks, omitted boundaries, and the verifier's independence
limits. A local fixture, passing CI job, or schema-valid document is not by
itself live, independently administered, or production-readiness evidence.

## Existing readiness contracts

The existing readiness contract and validator remain authoritative for their
supported targets and decision semantics:
[`docs/readiness-contract.md`](../../docs/readiness-contract.md) and
[`docs/readiness-validator.md`](../../docs/readiness-validator.md).
The validator currently recognizes `prototype`, `production_candidate`, and
`customer_validated`; it has no `poc` target. This descriptive POC profile is
not automatically evaluated by that validator and must not be reported as a
validator pass. The catalog's Prototype and Production descriptions do not
replace those formal rules. `customer_validated` remains a separate
scope-and-revision-specific human acceptance outcome.

See the [contract applicability review](../../contracts/README.md) for the
schema and consumer boundaries. Do not select `prototype` as a surrogate for
POC 1. Formal contract approvals, result attestations, production controls,
and release-evidence aggregates are not additional POC gates merely because
their schemas or generated examples are present. Retain any such control
separately required by the selected operation or applicable policy, including
source-to-image provenance for component reuse.

POC-11's separate check or evaluator does not itself require a separately
administered signing service or a second human. POC-04/07 still apply to an
exposed protected tool boundary even when the selected case makes no tool
call; a no-call is not a denial test. Harmless computation does not need a
separate tool identity, but remains constrained as described in POC-07.

## Boundaries

Existing authentication, authorization, security-critical checks, mandatory
CI and applicable approval requirements take precedence over a simplified
profile. A POC profile does not grant permission to deploy, provision
infrastructure, change identities or roles, process customer data, or perform
live operations. Those actions require their own applicable authorization.

Implementation-specific overlays and evidence mappings belong with their
respective implementations, not in this catalog. Generated projects must
remain independently buildable and must not import this repository at runtime.
Any future automated catalog integration or generated snapshot requires a
separate compatibility decision.
