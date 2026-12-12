# Contract inventory

These schemas define document formats, not execution scope or release
authorization. Apply them when their consumers or the active plan require them.
Schema validation alone does not verify evidence, identities, or provenance.

| Contract | Purpose and consumers |
| --- | --- |
| `blueprint-manifest.schema.json` | Blueprint metadata; catalog examples and generated verification. |
| `verification-contract.schema.json` | Formal requirements and maturity gates; readiness validator and generated verification. |
| `readiness-input.schema.json` | Formal results and decision inputs; evidence runners and readiness validator. |
| `readiness-report.schema.json` | Formal results and disclosures; readiness validator and CI. |
| `readiness-trust.schema.json` | Formal trust configuration; readiness validator. |
| `release-evidence.schema.json` | Diagnostic release dimensions; release validator and evidence builders. |
| `telemetry-event.schema.json` | Privacy-safe event format; telemetry emitter and tests. |

The [POC](../factory/maturity/poc.yaml) and
[Prototype](../factory/maturity/prototype.yaml) policies own maturity-specific
flows and gates. Formal readiness targets are `prototype`,
`production_candidate`, and `customer_validated`; they are not aliases for
POC. Their contracts and validators remain unchanged for explicitly applicable
scopes. The selected plan and project acceptance determine the relevant cases
and actual implementation dependencies; the presence of a schema or fixture
alone does not select a formal readiness assessment. Applicable security and
authorization safeguards remain in force.

Examples are synthetic fixtures, not trusted evidence. The generator copies
the contracts and readiness assets into independent projects. The
[change history](../docs/issues-fixes-changes.md) records the applicability
review and its regression evidence.
