# Master checklist

This tracker records acceptance criteria, evidence, and next actions. Use the
approved task plan to select the work (see the [planning map](implementation-plan.md)).
The selected [POC](../maturity/poc.yaml) or [Prototype](../maturity/prototype.yaml)
policy defines its maturity requirements. The [readiness contract](readiness-contract.md)
applies when required. Neither this tracker nor past results authorize work
or establish production readiness.

## Current work

[PR #69](https://github.com/ppenumatsa1/agent-blueprints/pull/69) remains a
draft for owner acceptance, not a merge or Golden Path lock. The owner
accepted the documentation baseline at `8559611`. The Phase 1 PR change
is documentation only; isolated POC access is configured separately.
See [verification and evidence boundaries](../../golden-paths/workflows/maf/order-resolution/verification/README.md).
`ORS-004` and `ORS-005` below refer to the executable
[golden scenarios](../../golden-paths/workflows/maf/order-resolution/verification/scenarios/order-resolution/golden-cases.json).

| Work | Status and acceptance | Evidence and next action |
| --- | --- | --- |
| Documentation consolidation | **Accepted at `8559611`.** Both README entry points distinguish current guidance from historical evidence. | [Scope and evidence record](issues-fixes-changes.md#2026-12-15---factory-and-order-resolution-documentation-consolidation). Extend the accepted structure without reopening the review. |
| Manual business acceptance | **Owner execution pending.** Record the observable synthetic scenarios, owner self-review, Alice/Bob review and protected reads separately from technical checks. | [Manual browser acceptance guide](../../golden-paths/workflows/maf/order-resolution/verification/manual-testing.md). The owner runs the browser cases and records the results privately. |
| Interactive POC demos | **Pending-submission regression passes in the browser fixture.** Started cases stay available for review and manual decisions during a batch; new submissions remain serial and rule checks stay isolated. | [Demo flow](../../golden-paths/workflows/maf/order-resolution/docs/user-flow.md#4-run-demos-or-isolated-rule-checks) and [#69](https://github.com/ppenumatsa1/agent-blueprints/pull/69). Verify the corrected Azure frontend before owner acceptance. |
| Isolated POC owner access | **Configuration verified; browser behavior pending.** Use existing application roles and per-user consent with `app_users`; keep Alice and Bob unchanged. | [Access and evidence record](issues-fixes-changes.md#2026-12-15---order-resolution-manual-acceptance-preparation). Sign in again as the owner before the single-user demonstration. |
| Isolated Azure POC baseline | **Selected checks passed; live acceptance remains partial.** Use the correct environment and runtime source for each claim. The prior POC remains separate. | [Isolated POC evidence](issues-fixes-changes.md#2026-12-15---isolated-poc-baseline-and-evidence-limits) distinguishes application-owned authentication, live approvals and protected reads, restart and replay results, deterministic and model-quality results, and scoped telemetry. Review only the recorded scope; no new live run is implied by the documentation change. |
| Exact live `ORS-005` interruption | **Unverified; owner disposition pending.** Verify recovery after decision commit but before native resume acknowledgment, with the original decision and no duplicate effects. | The isolated native crash fixture covered the exact window; the successful live hosted stop before review did not. The fixture-based POC disposition and deferral of the exact live check to Prototype are proposals only. |
| Live `ORS-004` sequential pre-completion replay | **Unverified; owner disposition pending.** Evidence must show that sequential submissions with the same request and key both returned the same nonterminal case. | Concurrent return-or-reconcile, sequential post-completion return, and changed-payload conflict were observed. They do not establish the separate pre-completion step. See the [live reconciliation record](issues-fixes-changes.md#2026-12-15---order-resolution-concurrent-submission-reconciliation). |
| Fresh-environment bootstrap | **Incomplete; owner disposition pending.** Existing-environment operation does not establish reproducible first deployment. | The [foundation checkpoint](../../golden-paths/workflows/maf/order-resolution/deployment/README.md#new-isolated-environment-foundation-checkpoint) records the remaining dependencies. Do not count browser acceptance as bootstrap evidence. |

Keep both live gaps unverified unless directly established. No owner
acceptance, pass, waiver, lock, or authorization for another live run follows
from the proposed disposition.

## Engineering backlog

Consult linked issues for current status and select only the dependencies
that apply to the approved task.

| Area | Tracking | Next action |
| --- | --- | --- |
| Hosted identity, checkpoints, and recovery | [#19](https://github.com/ppenumatsa1/agent-blueprints/issues/19), [#20](https://github.com/ppenumatsa1/agent-blueprints/issues/20), [#22](https://github.com/ppenumatsa1/agent-blueprints/issues/22), [#32](https://github.com/ppenumatsa1/agent-blueprints/issues/32) | Verify security and durability boundaries for the selected scope. |
| Independent readiness and evaluation | [#21](https://github.com/ppenumatsa1/agent-blueprints/issues/21), [#25](https://github.com/ppenumatsa1/agent-blueprints/issues/25) | Obtain authorized trust and actual evaluation evidence. |
| Azure, database, telemetry, identity, and deployment | [#18](https://github.com/ppenumatsa1/agent-blueprints/issues/18), [#24](https://github.com/ppenumatsa1/agent-blueprints/issues/24), [#26](https://github.com/ppenumatsa1/agent-blueprints/issues/26), [#27](https://github.com/ppenumatsa1/agent-blueprints/issues/27), [#28](https://github.com/ppenumatsa1/agent-blueprints/issues/28), [#38](https://github.com/ppenumatsa1/agent-blueprints/issues/38) | Complete applicable offline prerequisites and obtain scoped authorization; live work produces its own evidence. |
| POC policy and privacy findings | [#65](https://github.com/ppenumatsa1/agent-blueprints/issues/65), [#66](https://github.com/ppenumatsa1/agent-blueprints/issues/66) | Retain their dispositions and unresolved evidence gaps. |
| Prototype/Production: Order Resolution telemetry payload capture | [Accepted synthetic POC scope](../../golden-paths/workflows/maf/order-resolution/docs/observability.md#synthetic-azure-poc-telemetry); see the [December 11 rollout finding](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#december-11-checkpoint-backed-review-rollout). | Defer stricter content minimization and its export verification to the selected Prototype or Production scope. Preserve correlation. Credential and access token protection is not deferred. |
| Developer experience, extensions, and demonstration | [#23](https://github.com/ppenumatsa1/agent-blueprints/issues/23), [#29](https://github.com/ppenumatsa1/agent-blueprints/issues/29), [#35](https://github.com/ppenumatsa1/agent-blueprints/issues/35) | Verify supported environments, native extensions, and a measured synthetic demonstration. |
| Separately scoped work | [#30](https://github.com/ppenumatsa1/agent-blueprints/issues/30), [#31](https://github.com/ppenumatsa1/agent-blueprints/issues/31), [#33](https://github.com/ppenumatsa1/agent-blueprints/issues/33), [#34](https://github.com/ppenumatsa1/agent-blueprints/issues/34) | A standalone reference app requires separate repository authorization. Select an ACA workflow fallback only as an explicit alternative; assess its compatibility separately. |

## Tracked deliverables and dependencies

| Area | Where to verify acceptance or dependencies |
| --- | --- |
| Factory boundaries and reusable deliverables | [Factory overview](software-factory-overview.md), [Golden Path catalog](blueprint-catalog.md), and [reference analysis](reference-repository-analysis.md). |
| Standalone Order Resolution application | [Golden Path](../../golden-paths/workflows/maf/order-resolution/README.md), [canonical verification](../../golden-paths/workflows/maf/order-resolution/verification/README.md), and [executable scenarios](../../golden-paths/workflows/maf/order-resolution/verification/scenarios/order-resolution/). |
| Applicable safeguards and evidence | [Engineering standards](../standards/engineering-standards.md), [Factory verification](../verification/README.md), and the [readiness contract](readiness-contract.md) when applicable. |

Historical status, work-package criteria, and test results remain in the
[pre-consolidation tracker](https://github.com/ppenumatsa1/agent-blueprints/blob/69a262d761d2edb9a99debea0d59cfd38932f9bc/factory/docs/master-checklist.md),
the [historical rollout record](../../golden-paths/workflows/maf/order-resolution/deployment/plan.md),
and the [change history](issues-fixes-changes.md). Earlier results and phase
labels are not current dependencies or gates.
