# POC 1: ORS reliability and observability

Approved scope: Package 1. Keep PR #62 draft. This plan selects current work,
not evidence or a waiver. Apply the [POC policy](../factory/maturity/poc.yaml)
and selected [POC procedures](../.github/skills/azure-poc-deploy/SKILL.md)
by reference. Previous plans, approvals and evidence are archived privately.

## Scope and ownership

- Fix ORS-002 approval and ORS-003 rejection continuation across API dispatch,
  hosted workflow, callback, native resume and terminal persistence. Preserve
  authorization, idempotency, recovery and existing effect boundaries.
- Reduce demonstrated routine HTTP/SDK/identity/polling telemetry noise.
  Classify 404s; retain genuine failures, unknown results and actionable errors.
- Verify backend API -> Foundry invocation -> workflow -> executor/agent ->
  model/tool turns -> HITL/resume -> outcome using native supported telemetry.
  Use real parentage or supported links across asynchronous boundaries.
- Three exclusive lanes own HITL runtime, transport telemetry and semantic
  tracing respectively. One integrator owns shared seams and all live operations.
  Use requested Autopilot, Auto Permission and Fleet within actual approvals.

## Execution and dependencies

1. Reconfirm existing targets, deployed versions, `app_users` and affected
   generated inputs. Reuse applicable evidence. Reconcile historical operations
   read-only; never replay acknowledged/ambiguous writes or directly repair state.
2. Independently generate default/profile builds outside the checkout; run
   affected build, lint and local tests, then exact-head CI/static analysis and
   applicable security checks. Check database dependencies only when impacted.
3. Publish to the authorized ACR and deploy affected components only. Verify
   mixed-version/active-case compatibility and rollback points. If hosted code
   changes, use the existing journaled publisher and verify concrete version
   creation and routing separately. Preserve warm replicas, proxy TLS, identities
   and unrelated settings. Verify actual running revisions and image digests.
4. Smoke, then run nine fresh synthetic executions: ORS-001/002/003/004/006/007
   and digest-invalid, expired and non-applicable ORS-008. Require 9/9 with
   audited approval/one effect, rejection/no effect, and selected same-key replay
   boundaries/counts. Record failures and continue independent safe cases.
5. Verify per-stage parent/link, duration, outcome and reported token/usage
   evidence in Foundry and App Insights; compare matched-scenario noise.
   Use an admitted non-effecting synthetic model/tool probe with existing
   read-only capabilities. Disclose absent turns, unsupported views and gaps.
   Run available authorized evaluations; unavailable quality evaluation does
   not block deployment or establish a quality pass.

## Limits and reporting

Metadata is default; raw content recording stays off. Allow only supported,
bounded, allowlisted synthetic previews and verify privacy in logs/exporters.
No new resources/evaluation setup, schema/grant/RBAC changes, architecture or
unrelated CI/deployment/UI work, or factory instruction/skill/maturity edits.
ORS-005/009 remain outside the selected nine. Previous unresolved operations,
404 significance, image-layer scan coverage and scoped #65/#66 gaps remain
separate from fresh acceptance; prior trace-ID matches do not prove hierarchy.

Record functional, security, evaluation and telemetry results separately,
with source/environment/revision/digest evidence. Target 15 minutes after
implementation for deployment/verification; record actual stage times and
bottlenecks without skipping checks. Keep evidence and cumulative Central-time
milestones in the private handoff. Archive completed/superseded plans privately,
then replace active content; carry forward only open issues and dependencies.
