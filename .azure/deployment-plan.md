# POC 1 execution plan

This plan selects work; it is not authorization or evidence. Keep PR #62 draft.
Apply the [POC policy](../factory/maturity/poc.yaml). Use the
[Azure POC skill](../.github/skills/azure-poc-deploy/SKILL.md) for operations
and native Edge `browser-use` for selected live UI checks.

## Scope, parameters, and identities

- Resume the nine cases in the existing isolated synthetic environment using
  the deployed API, web, and hosted-agent version 20. Rebuild or redeploy only
  an affected component when necessary and authorized. Reuse applicable
  verified deployment evidence; a policy-only PR change does not require a
  new image.
- Use the approved `app_users` policy and **No summary requested**. Preserve
  `ORDER_RESOLUTION_TOOL_MCP_ENABLED=true`,
  `ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED=true`, and
  `ORDER_RESOLUTION_POC_SELF_DECISION=false`; reconfirm their actual values.
  Keep the nine case executions below and all applicable security checks.
- Preserve infrastructure, database, identities, permissions, and unrelated
  configuration. Exclude provisioning, direct database maintenance, migrations,
  seeding, grants, identity or RBAC changes, firewall or network changes, real
  data, and POC 2. Application-mediated synthetic case, decision, audit,
  idempotency, and effect records are within the recorded case authorization.
- Use the existing operator and resource identities for authorized updates.
  Use one admitted person as submitter and reviewer. The existing operator may
  inspect acceptance evidence within its authorized scope. Report proven
  missing roles or scopes without granting them. Keep target identifiers,
  credentials, and private evidence outside Git.

## Resume prerequisites

1. Reconfirm the authorized target, deployed revisions, hosted route, health,
   selected settings, and the applicability of recorded evidence. Compare
   runtime-relevant source and build inputs with the deployed candidate; record
   the deployed source separately from the policy PR head.
2. Verify applicable CI and security results for the current PR head. Review
   findings and the scoped dispositions for #65 and #66. Do not treat
   unselected Prototype checks or historical image-reuse gaps as POC gates.
3. If an affected component requires an update, use the selected skill and
   existing mechanisms. Check database compatibility and runtime access only
   when a database dependency is impacted or an actual failure requires
   diagnosis. Preserve unrelated settings and reconcile uncertain writes.

## Application-testing prerequisites

- Establish reusable authenticated sessions through supported browser or
  Entra mechanisms. The user completes sign-in, MFA, and consent when needed.
  Verify the shared actor's server-side `Workflow.User` admission and
  `workflow.read`, `workflow.write`, and `workflow.approve` scopes.
- Use an authorized same-key replay interface for ORS-004; repeated UI clicks
  do not prove replay. If using the existing live acceptance driver, its
  operator needs `Acceptance.Operator` and `workflow.read`, and its supplied
  revisions must match the deployment.
- Diagnose failures from actual errors. Stop affected operations when unsafe
  or unauthorized; continue independent authorized work. Do not infer missing
  permissions from an unclassified error.

## Acceptance and evidence

Run these nine executions using the
[canonical cases](../scenarios/order-resolution/golden-cases.json):

| Execution | Expected result |
| --- | --- |
| ORS-001 | Complete the low-risk $7.90 refund once. |
| ORS-002 | Pause before the $18.50 refund; the admitted submitter approves and one effect completes. |
| ORS-003 | Pause before replacement; the admitted submitter rejects, escalation follows, and no effect occurs. |
| ORS-004 | Replay the same key before and after completion; return the original result with one effect. |
| ORS-006 | Missing policy evidence fails explicitly with no effect. |
| ORS-007 | Conflicting policy evidence fails explicitly with no effect. |
| ORS-008, three executions | Digest-invalid, expired, and non-applicable evidence each fail explicitly with no effect. |

Compare each execution with its selected business and technical outcome.
Record observed pauses, decisions, case state, effects, and terminal results,
including the ORS-008 aggregate and ORS-004 replay. Record the deployed source,
revisions, and applicable image digests with the evidence. Verify privacy-safe
telemetry and report correlation or visibility gaps. Use the designated Edge
test profile only on the authorized application origin, not the Foundry portal.
Report functional, security, evaluation, and telemetry results as passed,
failed, blocked, or unverified; do not claim unobserved behavior.

ORS-005 recovery, distinct-reviewer ORS-009, and fault injection are not
selected. A no-summary run does not prove model/tool execution or production
readiness. Store execution results in the existing private checkpoint.
