# POC 1 ORS availability and UI correction

This plan selects work; it is not authorization or evidence. Keep PR #62 draft.
Apply the [POC policy](../factory/maturity/poc.yaml) and the selected
[Azure POC procedures](../.github/skills/azure-poc-deploy/SKILL.md). Earlier
plans and private execution evidence are preserved in the private checkpoint.

## Scope and safeguards

- Correct history retrieval without losing existing recovery, resolve the
  submission-policy availability issue, and align the selected light/blue UI
  with the reference while retaining structured requests and authorization.
  Exclude RAG Evidence, Run Metadata, Selected Thread Assistant and AG-UI
  Selected Thread panels.
- Deploy only affected API and web components. Keep one API and one web
  replica warm in the existing POC, retain maximums, and explicitly pass
  `appMinReplicas=1` for this environment in future authorized IaC operations.
  The reusable infrastructure default remains unchanged.
- Preserve hosted-agent version, identities, secrets, networking and unrelated
  settings. Do not provision resources, migrate or seed the database, change
  permissions, or republish the hosted agent.
- Do not replay or replace the existing unresolved approval and rejection
  operations, or directly repair their database records. Reconcile ambiguous
  writes before any safe, authorized retry.

## Verification and acceptance

- Run applicable POC local builds, lint, focused regressions and exact-head CI
  and static/security checks. Generate independent default and profile builds
  outside the checkout. Use targeted configuration and compatibility checks;
  do not import unselected Prototype gates.
- Smoke web, direct and proxied API health, and authenticated capabilities.
  Verify actual history, policy retry, UI layout and accessibility using the
  authorized Edge profile. Select only a verified completed case or the new
  test case, not an unresolved case. Preserve fail-closed submission and
  existing recovery behavior.
- Run one **fresh** independent synthetic no-summary $18.50 refund with a new
  synthetic order ID, request and idempotency key. Under `app_users`, verify an
  authorized actor submits, the workflow pauses, an authorized actor approves, one effect occurs,
  and the decision, audit and terminal outcome are recorded. The same person
  may submit and review where policy permits. Do not reuse unresolved operations.
- Run available evaluations without bypassing their requirements. Report
  unavailable evaluations as blocked or unverified without blocking deployment.
  Check privacy-safe telemetry and report correlation or visibility gaps.
- Target 15 minutes for deployment and verification after implementation;
  record elapsed time and bottlenecks without skipping required checks.
  Report functional, security, evaluation and telemetry outcomes separately
  with source and deployment revisions. Store private evidence outside Git.
