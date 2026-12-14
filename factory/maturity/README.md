# Maturity profiles

The active maturity levels are:

- [`poc.yaml`](poc.yaml): proof of concept, with POC 1 and POC 2 as increments.
- [`prototype.yaml`](prototype.yaml): Prototype (MVP).

These YAML files are the sole authoritative sources for maturity-specific
flows and gates. They are human-reviewed policy, not an executable validator,
authorization, release approval, or runtime dependency. Other documentation
should link to them rather than repeat their requirements; implementations
own their technology-specific procedures and evidence mappings.

Select the profile, scope, operations, and applicable checks in the task plan.
The plan does not authorize work or waive applicable safeguards, contracts,
or implementation prerequisites. Record evidence against the actual source
and environment and distinguish passed, failed, blocked, and unverified
outcomes.

## Formal readiness

The [readiness contract](../docs/readiness-contract.md) and
[validator](../docs/readiness-validator.md) retain their existing semantics
when a formal assessment is selected or required. Their targets are
`prototype`, `production_candidate`, and `customer_validated`; none is an
alias for POC, and the validator has no `poc` target. Production candidate
and customer validation remain available as explicit formal assessments, not
active catalog levels. A catalog claim and a formal validator result do not
imply one another.

See the [contract inventory](../verification/contracts/README.md) and
[engineering standards](../standards/engineering-standards.md) for applicable
contract and safeguard boundaries.
