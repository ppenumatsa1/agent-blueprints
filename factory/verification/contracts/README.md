# Contract inventory

These schemas define document formats, not execution scope or release
authorization. Apply them when their consumers or the active plan require them.
Schema validation alone does not verify evidence, identities, or provenance.

| Contract | Purpose and consumers |
| --- | --- |
| `blueprint-manifest.schema.json` | Blueprint metadata; catalog examples and verification. |
| [`project-compliance-manifest.schema.json`](project-compliance-manifest.schema.json) | Project-owned structural declarations; the local project-compliance CLI checks selected template sections, check relationships/categories, and confined local artifact/evidence files. Not application acceptance. |
| `verification-contract.schema.json` | Formal requirement and gate records; readiness validator and project verification when applicable. |
| `readiness-input.schema.json` | Formal results and decision inputs; evidence runners and readiness validator. |
| `readiness-report.schema.json` | Formal results and disclosures; readiness validator and CI. |
| `readiness-trust.schema.json` | Formal trust configuration; readiness validator. |
| `release-evidence.schema.json` | Diagnostic release dimensions; release validator and evidence builders. |

The project-compliance schema uses version `0.2.0`; its `poc`, `prototype`, and
`production` values select project standards, not formal readiness targets.
The six engineering standard IDs remain `architecture`, `code-quality`,
`security-identity`, `observability`, `testing-evaluations`, and
`delivery-operations`, with `documentation` retained as a cross-cutting
compatibility ID. See the [structural CLI guide](../README.md#project-structural-compliance),
[synthetic project fixture](../fixtures/project-compliance/project-compliance.json),
and canonical [G1–G6 category mapping](../../maturity/README.md#organizational-categories-g1g6).
Structural compliance does not establish functional, security, evaluation, or
formal readiness acceptance and does not add approvals or a waiver mechanism.

The [POC](../../maturity/poc.yaml) and
[Prototype](../../maturity/prototype.yaml) policies own maturity-specific
flows and gates. Formal readiness targets are `prototype`,
`production_candidate`, and `customer_validated`; they are not aliases for
POC. Their contracts and validators remain unchanged for explicitly applicable
scopes. The selected plan and project acceptance determine the relevant cases
and actual implementation dependencies; the presence of a schema or fixture
alone does not select a formal readiness assessment. Applicable security and
authorization safeguards remain in force.

Examples are synthetic fixtures, not trusted evidence. The Factory maintains
these shared contracts; independent Golden Paths own their executable scenarios
and apply the contract only when selected or otherwise required. The
[change history](../../docs/issues-fixes-changes.md) preserves the prior
applicability review and regression evidence.
