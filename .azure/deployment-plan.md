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
- Retain Foundry checkpoints and PostgreSQL business state and events. Keep
  routine dependencies unless safe removal is demonstrated; filter the view
  instead. Keep native MAF spans and metadata-only GenAI telemetry. The
  retained 404s classify as 20 state-item, 18 state-store and nine task-item
  misses. The parent projection shows 38 under agent invocation and nine
  under workflow invocation. This does not distinguish an expected lookup
  miss from a failed required read; retain all 47.
- Actual browser export is blocked on ingestion configuration. Direct
  Application Insights JavaScript export cannot use Entra ingestion. The
  same-origin option needs a protected telemetry route that accepts only
  allowlisted fields, enforces authentication and rate limits, and forwards
  server-side with managed identity and Monitoring Metrics Publisher access
  to the existing Application Insights resource. Verify network reachability
  and approve the route and any needed permission before implementation. Do
  not weaken CSP, add a browser connection string, or count W3C propagation
  alone as exported browser telemetry.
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
2. Compare candidate build inputs with the deployed baseline, then push and
   update only affected images in the existing ACR. The hosted and API images
   both package the shared model/tool stage. Reuse an unchanged component
   only with applicable evidence. Preserve the web, identities, TLS, scaling
   and unrelated settings in this rollout.
   For hosted publication, use the digest-pinned journaled publisher and verify
   creation, identity and fixed routing separately. Reconcile ambiguous writes
   before any safe retry. Preserve compatibility and verified recovery points.
3. Smoke, then run ORS-001 and ORS-002 as intermediate evidence in `app_users`
   mode. Run one synthetic order-summary model/tool probe only after the
   authorized actor's effective access and the exact tenant/order binding are
   established. Alice's direct `Workflow.User` and `Order.Support` assignments
   were verified; her live admission and binding for `synthetic-order-001`
   were not. Use Alice's approved signed-in session and a verified order;
   do not create or grant anything to resolve an unverified prerequisite.
4. Query Foundry and Application Insights concurrently and verify each
   independently. Compare matched noise, final dependency names and data, retained errors,
   latency, stages, real parent/link IDs and executed model/tool turns. Record
   the significance of state/task 404s as verified or unresolved, not presumed
   harmless. Before final acceptance, obtain nine fresh synthetic execution
   results for this rollout: ORS-001/002/003/004/006/007 and three ORS-008
   variants. Require audited approval/one effect, rejection/no effect,
   same-key replay/one effect and fail-closed policy results. The intermediate
   subset is not final acceptance. The five historical operations stay frozen.
5. After separate evaluation execution approval, use the
   [Foundry relevance configuration](../profiles/order-resolution/backend/evaluations/foundry-summary-relevance-0.1.0.json)
   and its one synthetic order-summary case. Capture ordered `tool.observed`
   records from the authorized Studio API and project only `tool`, `state`,
   and `reason` into the inline evaluator response. Never replace missing
   observations with fixture answers. Check the expected tool and successful
   lifecycle independently; require the built-in judge's passing relevance
   result. This evaluates the tool observation's relevance, not raw model
   answer quality or business correctness. The selected project accepted a
   data-plane read and listed its existing `gpt-4.1-mini` deployment. Judge
   inference, evaluator execution and resulting score remain unverified.
6. Record functional, security, evaluation and telemetry outcomes separately
   with source/revisions/digests, actual phase times, bottlenecks and remaining
   gaps. Run available authorized evaluations; unavailable coverage is not a
   pass. Keep private evidence and cumulative Central-time milestones out of Git.

No new resources, evaluation execution, or grants without specific approval.
No schema changes, historical repairs, factory instruction/skill/maturity
changes, or unrelated CI/UI work.
