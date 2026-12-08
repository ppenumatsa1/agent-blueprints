# POC 1: ORS observability correction

PR #62 remains draft. Baseline `1acb85c` (hosted v21 and matching API/web)
passed all nine selected executions. This correction does not change approval,
rejection, authorization, idempotency, or recovery. The prior plans and
revision-bound evidence are archived privately. The [POC policy](../factory/maturity/poc.yaml)
and selected [POC procedures](../.github/skills/azure-poc-deploy/SKILL.md) apply.

## Scope and approval

- Correct the hosted Azure Core and HTTPX dependency names at export, using
  allowlisted path templates only. Never emit absolute URLs, sensitive
  identifiers or query/header/body data. Retain all 404s and other genuine
  errors, slow calls, retries, unknowns, native stages, real parents and
  async/HITL links.
- Reduce proven routine successful telemetry; if dropping a span cannot be shown
  safe, keep it and filter in the view. Preserve metadata-only GenAI telemetry
  unless supported synthetic-only preview is established. Keep the web unchanged
  if exporting a real browser span would require a new ingress path or CSP change.
- Only the integrator publishes or performs live operations. Select the exact
  qualified #62 head and affected component set in the private release record.
  **Obtain separate scoped approval before publication, Azure writes or live
  submissions.** A passing check or earlier deployment does not authorize them.

## Qualify, deploy and verify

1. Run affected local build, lint and pinned real-exporter/privacy regressions
   outside the checkout where applicable; run exact-head CI/static analysis and
   applicable security/readiness checks. No schema or database dependency change
   is selected. Reuse evidence for unchanged components without extending it to
   changed code or claiming independent provenance.
2. Push the affected hosted and API images to the existing ACR and update those
   components. Both package the shared model/tool stage. Preserve the unchanged
   web, identities, TLS, scaling and unrelated settings.
   For hosted publication, use the digest-pinned journaled publisher and verify
   creation, identity and fixed routing separately. Reconcile ambiguous writes
   before any safe retry. Preserve compatibility and verified recovery points.
3. Smoke, then run nine fresh synthetic executions in the approved `app_users`
   mode: ORS-001/002/003/004/006/007 and three ORS-008 variants. Require audited
   approval/one effect, rejection/no effect, same-key replay/one effect and
   fail-closed policy results. Historical unresolved operations stay frozen.
4. Verify Foundry rendering and Application Insights export independently.
   Compare matched noise, final dependency names and data, retained errors,
   latency, stages, real parent/link IDs and executed model/tool turns. Record
   the significance of state/task 404s as verified or unresolved, not presumed
   harmless. A model/tool probe requires an existing authorized actor and a
   verified synthetic order binding; no role or grant changes.
5. Record functional, security, evaluation and telemetry outcomes separately
   with source/revisions/digests, actual phase times, bottlenecks and remaining
   gaps. Run available authorized evaluations; unavailable coverage is not a
   pass. Keep private evidence and cumulative Central-time milestones out of Git.

No new resources or evaluation setup, grants, schema changes, historical
repairs, factory instruction/skill/maturity changes, or unrelated CI/UI work.
