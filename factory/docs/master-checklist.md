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
| LangGraph Order Resolution | **Independent deployment and delegated pilot verified; acceptance is not complete.** | [Draft #70](https://github.com/ppenumatsa1/agent-blueprints/pull/70), [release evidence](../../golden-paths/workflows/langgraph/order-resolution/deployment/applications.md#5-isolated-poc-release-evidence), and [parity and evidence limits](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md#evidence-ledger). The locked MAF path remains unchanged. |
| LangGraph ORS-005 recovery | **Local synthetic crash fixture passed; live recovery unverified.** Recover the original review decision after interruption without a duplicate effect. | [Parity evidence](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md) records the integrated runtime and FastAPI fixture. Verify deployed recovery separately with authorized live evidence. |
| LangGraph staged bootstrap | **Source checks passed at `4a8a57f`; live isolation unverified.** Bootstrap must fail closed before any workflow effect and does not establish endpoint RBAC or per-version identity isolation. | The operator verified direct shared AgentIdentity PostgreSQL service-principal mapping and least-privilege catalog grants. Grants are instance-wide, including retained inert v1; version routing is not access control. See the [identity record](issues-fixes-changes.md#staged-application-and-inert-hosted-bootstrap); verify hosted token, TLS, CRUD, Business denial and route isolation separately. |
| LangGraph hosted publication environment | **Corrected v2 publication verified; v5 selected at 100% for the latest pilot.** A Responses version must not declare platform-reserved environment names; the runtime must target the selected project. | The [publication record](issues-fixes-changes.md#hosted-publication-reserved-environment-names) distinguishes the observed HTTP 400 from its likely cause. The [v5 pilot record](issues-fixes-changes.md#december-16-fresh-langgraph-v5-pilot-rejection-passed) separates routing readback from live review evidence. |
| LangGraph same-user pilot | **Fresh approval business and technical passed; rejection technical passed, business incomplete.** The designated non-Alice/Bob user submits and reviews synthetic data under `app_users` only after a configured workflow version is verified. | The [fresh approval](issues-fixes-changes.md#december-16-fresh-langgraph-approval-after-the-case-binding-fix) had one linked projection and exactly one synthetic effect; the [fresh rejection](issues-fixes-changes.md#december-16-fresh-langgraph-v5-pilot-rejection-passed) completed with zero effects but lacks exact proposal details. Model quality, protected-summary and live recovery evidence remain open. This [manual pilot lane](../../golden-paths/workflows/langgraph/order-resolution/verification/manual-testing.md#isolated-app_users-pilot) is separate from the two-user Playwright test. Do not replay unknown reviews. |
| LangGraph live evaluation closeout | **Scenario-v1 ORS-001, ORS-006, ORS-007 and all ORS-008 variants passed business and technical checks.** Protected reads and exported traces remain unverified. | The [acceptance evidence review](issues-fixes-changes.md#december-16-langgraph-acceptance-evidence-review) distinguishes a single verified auto-resolution refund, fail-closed policy results and model-with-fixture scores. Proceed with [Alice/Bob no-summary acceptance](../../golden-paths/workflows/langgraph/order-resolution/verification/manual-testing.md#alice-and-bob-acceptance-in-the-isolated-app_users-deployment). |
| LangGraph distinct-user provisioning | **Alice/Bob role assignments and per-user consent verified in Entra.** Fresh signed-in live acceptance is separate. | The [provisioning record](issues-fixes-changes.md#december-16-langgraph-alice-and-bob-provisioning) identifies why both users were denied even though the pilot worked. Use the scoped reconciler and fresh sessions for live Alice/Bob acceptance; isolated rule results are not workflow evidence. |
| LangGraph dependency evidence | **Passed at `a7a293a`.** The exact-source scan includes tracked dependency files and rejects critical or unclassified findings. | [Readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49952063820) and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49952063382) passed. Use checks on the actual draft head for any later revision. |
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
