# Acceptance matrix and results

> Keep each result tied to its exact source revision and, when deployed, observed deployment revision or image digest. Record evidence locations and gaps; a result is not a readiness decision.

## Run context
- Source repository and exact commit/revision:
- Environment, configuration reference, and date/operator:
- Deployment target and observed revision/image digest, or `not deployed`:
- Applicable checks/profile and applicability decisions:
- Builder, verifier, and independence limits (Prototype uses separate roles/runs):
- Actual start/end timestamps with UTC offset; elapsed, active, waiting, coordination and excluded time where measured:
- Existing check IDs and G1–G6 categories from the canonical maturity mapping; categories are not sequential approval gates:

## Requirement and case matrix
| Requirement ID / source | Case ID and expected result | Category / check / evidence source | Source revision | Environment / deployment revision | Result (`passed`, `failed`, `blocked`, `unverified`) and observed outcome |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

## Verification coverage
- Link consolidated affected-component validation and existing evidence; distinguish functional tests, security scans, evaluations, telemetry, structural compliance and coverage gaps:
- E2E automation/command, tested boundaries, authoritative effects, and fixture/mock disclosures:
- For justified manual POC E2E, retain the reason, actor, inputs, reproducible steps, expected-versus-observed outcomes, and actual evidence:
- Automated secrets/SAST/dependency results, required quality checks, and remediation/retest evidence:
- Project structural-compliance result and local artifact references; structural success is not functional, security, evaluation, or formal readiness acceptance:
- Prototype only: comprehensive automated integration/E2E, browser/Playwright where applicable, cross-user/role/tenant checks, concurrency/idempotency/recovery, and independent verifier evidence:

## Evaluations (AI/model/agent behavior only)
Evaluations are mandatory when that behavior applies; omit this section for
non-AI projects. Use Foundry Native Evals or framework-native equivalents.

| Evaluation/check ID | Representative dataset/version and coverage | Runner/model/configuration versions | Predeclared rubric / threshold | Observed result and evidence |
| --- | --- | --- | --- | --- |
| | | | | |

- Include applicable answer, tool choice/execution, workflow, grounding/citation, and business-outcome checks:
- Distinguish an offline harness test from an executed model/agent evaluation; record failures and unverified boundaries:

## Summary and gaps
- Coverage and limits (including unrun or inapplicable cases):
- Defects, blocked checks, or unresolved differences:
- Evidence links and owner / next action:
