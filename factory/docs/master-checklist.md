# Master checklist

This tracker records acceptance criteria, evidence, and next actions. Use the
approved task plan to select the work (see the [planning map](implementation-plan.md)).
The selected [POC](../maturity/poc.yaml) or [Prototype](../maturity/prototype.yaml)
policy defines its maturity requirements. The [readiness contract](readiness-contract.md)
applies when required. Neither this tracker nor past results authorize work
or establish production readiness.

## Current work

The owner accepted the documentation baseline at `8559611`, completed
manual business testing results, and the three POC dispositions below on
December 15, 2026. The accepted scope is the existing isolated synthetic POC,
not a first deployment or production readiness claim. The Golden Path lock
is recorded below after [PR #69](https://github.com/ppenumatsa1/agent-blueprints/pull/69)
merged and post-merge verification passed.
See [verification and evidence boundaries](../../golden-paths/workflows/maf/order-resolution/verification/README.md).
`ORS-004` and `ORS-005` below refer to the executable
[golden scenarios](../../golden-paths/workflows/maf/order-resolution/verification/scenarios/order-resolution/golden-cases.json).

| Work | Status and acceptance | Evidence and next action |
| --- | --- | --- |
| Knowledge Agent Golden Path | **Core-web milestone; full cited demo NOT ready.** K01-K05/K07-K09 remain required; K06/Teams/Voice deferred, not waived. | [Plan](../../golden-paths/agents/knowledge-agent/docs/delivery-plan.md), [focused coverage](../../golden-paths/agents/knowledge-agent/verification/core-web-acceptance.md), [evidence](../../golden-paths/agents/knowledge-agent/verification/README.md#demo-integration-checkpoint). **Core web NOT accepted.** Controlled employee evidence on the isolated candidate: K01/K02 functional facts 7/7 and 11/11 but zero original native anchors, so citation **failed**; K05 **inconclusive** (two one-character, uninterpretable tool outputs); K03 **unavailable** (upstream 429 in T4 and again in a clean-window R1 retry; cause unknown, T4 operator diagnostics overlapped); K04/K08 unverified; K07 partial (M1 returned upstream 400; later four-call functional observation, no same-ID cross-user or revocation proof); K09 partial, not accepted; T5 not run. Partial native evaluations on the two actual UI-observed answers: hosted safety v5 scored 0 in all four categories; answer-only quality scored relevance 4/5 and completeness 5/5 against exact-question curated ground truth. Retrieval and groundedness are unrun (no actual retrieved context) and none of this is a guardrail intervention, citation, authorization or K05 pass. The answer deployment was raised once from capacity 10 to 50 (no cause claimed); a redeploy needs `capacity: 50` in the foundation parameter payload, which is provisioning WIP and unedited. Retention is observed at 90 days but the plan sets no numeric requirement. Source-prepared and offline-tested: raw annotation, identifier-count and rate-limit observers plus a default-off question-path trace parent; 157 synthetic tests, Ruff/format42, strictmypy20 and locked restore passed locally, exact-head hosted CI separate. A zero-traffic candidate of the final source chain is deployed and stays active at weight 0 with telemetry on by decision; its first actual HR question again showed 7/7 facts with zero original anchors (citation fails; one Search-host annotation was rejected by policy and metadata was unreadable, so original-item binding is unverified). Its stored telemetry for that one question verified the application parent and two native SDK children in one trace and passed five classic-table privacy counts, but the sensitive-content-table count returned HTTP 400, so K09 is partial, not accepted (application to native SDK only). A four-call functional continuity observation on the earlier candidate is partial K07 evidence only. Next: read the sensitive-content-table coverage in a supported context, run the remaining approved employee questions in later exclusive windows, then independently re-run K01-K05 and K07-K09 with genuine native original-item links, Employee B restricted-HR proof of pre-answer prevention, one K03 retry and attributable question-path export across cases; run retrieval/groundedness only with genuine retrieved context. Preserve MAF/LangGraph, provisioning WIP, original architecture and draft/unmerged PR #71. |
| MAF Order Resolution Golden Path | **Accepted and locked at POC maturity on December 15, 2026.** Applies only to the existing isolated synthetic POC. | [Merged baseline `488bcde`](https://github.com/ppenumatsa1/agent-blueprints/commit/488bcde2d216c9b9523991968cc69f3e3738b740) and [closure evidence](issues-fixes-changes.md#2026-12-15---order-resolution-poc-acceptance-and-closure). |
| Documentation consolidation | **Accepted at `8559611`.** Both README entry points distinguish current guidance from historical evidence. | [Scope and evidence record](issues-fixes-changes.md#2026-12-15---factory-and-order-resolution-documentation-consolidation). Extend the accepted structure without reopening the review. |
| Manual business acceptance | **Accepted by the owner on December 15, 2026.** This is owner sign-off on the completed business testing, not a Copilot rerun or a per-scenario evidence claim. | [Manual guide](../../golden-paths/workflows/maf/order-resolution/verification/manual-testing.md) and [acceptance record](issues-fixes-changes.md#2026-12-15---order-resolution-poc-acceptance-and-closure). Keep detailed case evidence private. |
| Interactive POC demos | **Reported UI defects fixed and deployed.** Test Tools starts reviewable cases, leaves history and decisions available during a batch, and refreshes outcomes without reloading. Rule checks remain separate. | [Demo flow](../../golden-paths/workflows/maf/order-resolution/docs/user-flow.md#4-run-demos-or-isolated-rule-checks). The held-submission browser regression and Azure smoke passed for frontend source `f79623e`. |
| Isolated POC owner access | **Configuration verified.** Existing `Workflow.User`, `Order.Supervisor`, workflow scopes, per-user consent and `app_users` support the owner's submission, same-user review and both summaries. Alice retains support access; Bob retains supervisor access. | [Access record](issues-fixes-changes.md#2026-12-15---order-resolution-manual-acceptance-preparation). This configuration is not a new browser run and does not change assigned-reviewer behavior in other environments. |
| Isolated Azure POC baseline | **Operational; owner business acceptance recorded.** Frontend source `f79623e`; API source `c60ef3c` unchanged. | [Closure checks](issues-fixes-changes.md#2026-12-15---order-resolution-poc-acceptance-and-closure), [retirement checks](issues-fixes-changes.md#2026-12-15---previous-poc-environment-retirement), and [live evidence limits](issues-fixes-changes.md#2026-12-15---isolated-poc-baseline-and-evidence-limits). Keep serving-image evidence separate from later records-only commits. |
| Previous POC environment retirement | **Resource group deleted on December 15, 2026.** The accepted environment and external identity configurations were retained. | [Retirement evidence and limits](issues-fixes-changes.md#2026-12-15---previous-poc-environment-retirement). Provider-managed retention of deleted resources was not assessed. |
| Exact live `ORS-005` interruption | **Unverified; deferred to Prototype.** The owner accepted the isolated native post-decision/pre-acknowledgment crash fixture as POC recovery evidence. | The live stop before review is supplemental only. It did not demonstrate the exact fault window, recovery of the original decision, or no duplicate effect under that interruption. |
| Live `ORS-004` sequential pre-completion replay | **Unverified; deferred.** The owner accepted the tested replay and reconciliation behavior only. | The [live reconciliation record](issues-fixes-changes.md#2026-12-15---order-resolution-concurrent-submission-reconciliation) covers concurrent return-or-reconcile, sequential post-completion return, and changed-payload conflict. It does not show two sequential responses for the same nonterminal case before completion. |
| Fresh-environment bootstrap | **Incomplete; deferred.** The owner accepted operation of the existing isolated environment only, not a full clean-environment bootstrap. | The [foundation checkpoint](../../golden-paths/workflows/maf/order-resolution/deployment/README.md#new-isolated-environment-foundation-checkpoint) records remaining first-publication, route, connection and live dependency verification. |

The accepted dispositions do not turn the live gaps into passes or authorize
any additional Azure operation. Preserve the accepted environment.

## Reusable delivery lessons

| Work | Status and acceptance | Evidence and next action |
| --- | --- | --- |
| Advisory delivery practices | **Documented; no new gates.** Preserve the nine practices, including end-to-end worker ownership, continuous coordination, independent deployment and capability-based progress; no scheduling or refactoring is initiated. | [Delivery practices](../standards/engineering-standards.md#delivery-practices), [original record](issues-fixes-changes.md#2026-12-16---advisory-delivery-practices) and [ownership lesson](issues-fixes-changes.md#2026-12-16---outcome-led-workstream-ownership). Apply within existing scope and authorization; keep ready workers productive and private checkpoints outside Git. |
| Outcome-led POC automation | **Documented; advisory only.** Capture the Knowledge Agent one-time SharePoint setup lesson without creating a gate, authorizing refactoring, or claiming live acceptance. | [Lifecycle lesson](delivery-lifecycle.md#outcome-led-automation-knowledge-agent-poc-lesson) and [change record](issues-fixes-changes.md#2026-12-16---outcome-led-poc-automation-lesson), tracked with [PR #71](https://github.com/ppenumatsa1/agent-blueprints/pull/71). Consider manual prerequisites versus automation during future planning; select any implementation changes separately. |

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
