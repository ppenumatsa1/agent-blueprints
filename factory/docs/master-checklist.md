# Master checklist

This tracker records acceptance criteria, evidence, and next actions. Use the
approved task plan to select the work (see the [planning map](implementation-plan.md)).
The selected [POC](../maturity/poc.yaml) or [Prototype](../maturity/prototype.yaml)
policy defines its maturity requirements. The [readiness contract](readiness-contract.md)
applies when required. Neither this tracker nor past results authorize work
or establish production readiness.

## Current work

### Mini E-commerce POC - selected live acceptance verified; draft PR delivery

The approved task is tracked in the private session plan. The
[project README](../../golden-paths/apps/mini-ecommerce/README.md),
[acceptance matrix](../../golden-paths/apps/mini-ecommerce/verification/acceptance-results.md),
and [catalog entry](blueprint-catalog.md) define the public project record.
**Live checkpoint, December 21 at 19:06 CST:** Draft
[PR #73](https://github.com/ppenumatsa1/agent-blueprints/pull/73) contains
integration source `072a09f6`, deployed frontend `8cfa880c` and backend/worker
`fa6095a7`. Their exact-source hosted results, immutable runtime identities,
retained local validation and coverage limits are in the canonical
[acceptance record](../../golden-paths/apps/mini-ecommerce/verification/acceptance-results.md).
The approved static-image/public-endpoint baseline is deployed; Entra
authentication, authorization, TLS and tenant controls remain required.
Actual API DB readiness 200, migration 0001, 20 seeds, 679 privilege assertions
and live browser checkout/Admin/isolation flows are observed. Real one-minute
cron runs delivered all three paid orders; terminal replay and scoped SQL
corroboration are complete. Temporary test preauthorization was removed and
independently read back, preserving SPA/four assignments; the migration job
has no temporary secrets.

All17 selected POC requirement rows and all15 native-browser cases now pass
within their stated scope. Fresh app identities confirm Charlie's Customer
catalog/cart/no-Admin behavior and returning Alice's original Delivered
order/four dated history states/four own notifications; no sign-in dependency
remains. F6 follows the canonical business specification's Customer Admin-call
boundary. Expanded every-endpoint live HTTP denial, the original Playwright
suite and native worker distributed traces remain disclosed limits, not
silently passed. Documentation checkpoint `21be7fea` separately passed
CI50939599586/security50939599799; final browser-evidence publication needs
its own hosted result. Keep the PR draft/unmerged. The shared connectivity
pre-merge reminder below remains open.

Use the authorized Azure CLI context while the owner checks the MCP connection.
CLI capability listings advertise PostgreSQL 17 and small Burstable SKUs in
East US 2 and additional US regions; they do not prove provisioning capacity.
The generic PostgreSQL quota query returns `BadRequest`, not evidence of zero
available quota. The owner now explicitly authorizes a cost-comparable approved
US fallback/equivalent development SKU after an actual East US 2 allocation
failure. East US 2 returned `SkuNotAvailable`; the new database-only South
Central US server now reports Ready on the same B1ms SKU. Application resources
remain in East US 2. A failed name's retained region binding required a new
database-only name; concurrent PostgreSQL child writes then required
serialization of TLS, Entra administrator and database configuration.

Current actors are Alice, Bob and Charlie as Customers and the operator as
Admin. Four app assignments are verified; the superseded Dana assignment was
removed without changing any retained assignment or user. Dana is intentionally
disabled and excluded from this POC, not blocked or deferred acceptance work.
Continue independent deployment and verification; create no users or broader
privileges. Operator-scripted acceptance used the delegated API test standard
with a specifically scoped owner-approved multitenant exception. That temporary
test-client preauthorization is now removed, not silently retained.

### Part One Factory standards and enforcement retrofit - local acceptance passed

Draft PR: [#72](https://github.com/ppenumatsa1/agent-blueprints/pull/72).
The audit and initial implementation are based on latest `main` at
`e9839827cd0724fa3fd39238b1df77b87d40c1c0`, including merged PRs #70 and #71.
The before/after [canonical-source map](part-one-canonical-source-map.md) and
[execution log](part-one-retrofit-execution-log.md) track scope and evidence.
The owner authorized refinements on December 21: retain the six engineering
standards and cross-cutting documentation, align maturity requirements,
organize existing verification under G1-G6, and extend lightweight project
structural compliance. The 2-3-hour POC objective never waives requirements.
The original checkout and unrelated work remain untouched.

**Approved scope decision:** security-exception and waiver management is
deferred. No designated exception approver, bypass, suppression, or new
approval workflow is required or introduced. This resolves the earlier
approver-dependent acceptance blocker by changing scope, not by accepting a
finding. Critical/High SAST and dependency findings, secrets, unknown severity,
and missing security evidence remain blocking. Investigate, remediate, and
retest authorized findings; isolate any unresolved finding from unaffected work.

**Verification evidence:** use [PR #72](https://github.com/ppenumatsa1/agent-blueprints/pull/72)
for canonical local/hosted results, independent acceptance, exact source
revision and disclosed gaps. The
[consolidated compliance matrix](part-one-canonical-source-map.md#consolidated-part-one-refinement-compliance-matrix)
records requirement-level references, evidence and limits.
The owner's delivery-efficiency follow-up refines the existing instructions
and practices without adding controls. Structural compliance is not functional
acceptance; earlier green revisions are not current-head evidence.

**Final merge prerequisites:** use the exact final-head hosted result and run
references in [PR #72](https://github.com/ppenumatsa1/agent-blueprints/pull/72),
including Linux execution of the escaping-symlink case; earlier green heads
are not substitutes. Keep the PR open and stop for final merge approval.
Part Two, cloud operations, and Golden Path runtime changes remain out of scope.

The owner accepted the documentation baseline at `8559611`, completed
manual business testing results, and the three POC dispositions below on
December 15, 2026. The accepted scope is the existing isolated synthetic POC,
not a first deployment or production readiness claim. The Golden Path lock
is recorded below after [PR #69](https://github.com/ppenumatsa1/agent-blueprints/pull/69)
merged and post-merge verification passed.
See [verification and evidence boundaries](../../golden-paths/workflows/maf/order-resolution/verification/README.md).
`ORS-004` and `ORS-005` below refer to the executable
[golden scenarios](../../golden-paths/workflows/maf/order-resolution/verification/scenarios/order-resolution/golden-cases.json).

The Knowledge Agent's current POC case status is maintained only in the
[five-column acceptance table](../../golden-paths/agents/knowledge-agent/verification/core-acceptance-report.md#result-at-a-glance)
for [PR #71](https://github.com/ppenumatsa1/agent-blueprints/pull/71).
The owner accepted demonstrated Knowledge Agent functionality on December 20,
2026 at 15:37 CST as a **bounded POC with documented exceptions** against
[`60f786b`](https://github.com/ppenumatsa1/agent-blueprints/commit/60f786be83164cc61325638f5505e0bacd8edd6a),
not a fully accepted Golden Path. The selected evidence covers Daisy, Elvia
and Primary/Admin; the existing table's Partial, Failed, Unverified and
Deferred assertions are unchanged. In particular, the accepted unsupported
behavior is abstention without fabricated facts or citations, while the
original strict zero-citation failure remains recorded.

The older Knowledge Agent row below is a **preserved historical snapshot**,
including its old statuses and next-run language, not current status or a
second scorecard. The current table retains the nine web topic/persona
observations, separate nine native retrieval controls and bounded telemetry;
application substitution is not native-denial proof.
The Knowledge Agent documentation set now follows the Factory authoring
guidance and MAF Order Resolution's specification, flow, architecture,
development and operations structure. Start at its
[documentation index](../../golden-paths/agents/knowledge-agent/README.md);
the [4+1 architecture](../../golden-paths/agents/knowledge-agent/docs/architecture.md)
and [acceptance report](../../golden-paths/agents/knowledge-agent/verification/core-acceptance-report.md)
retain the bounded evidence and explicit exceptions. This docs-only change
does not alter the accepted table or runtime.
The
[closeout record and engineering lessons](issues-fixes-changes.md#2026-12-20---knowledge-agent-bounded-poc-closeout-and-reusable-patterns)
are inputs for upcoming standards refinement, not new requirements. Next:
select a future increment from the
[Prototype backlog](../../golden-paths/agents/knowledge-agent/docs/delivery-plan.md#prototype-backlog);
deeper verification, K06 Teams/Voice, long-term memory and hardening remain
deferred. Further implementation and repeated verification are stopped.
Existing permissions, protected deployments and MAF/LangGraph are preserved;
PR #71 is open for final review and remains unmerged. The current
documentation head's exact CI result is recorded in its PR and final handoff.

| Work | Status and acceptance | Evidence and next action |
| --- | --- | --- |
| LangGraph Order Resolution | Use the [single acceptance tracker](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md#acceptance-tracker) for scenario and cross-cutting acceptance, including the Toolbox consent boundary and local versus deployed recovery scope. [Documentation alignment](issues-fixes-changes.md#2026-12-20---langgraph-documentation-parity) is separate from business acceptance. | Owner closed testing; await merge instructions. ORS-009's live authorization denial and its causal-attribution limits are recorded in the tracker. Final CI/security must match PR #70's exact head. The [delegated API test authentication standard](../standards/delegated-api-test-authentication.md) governs scoped test-client access; revoke it when the acceptance window ends unless the plan retains it. No additional gates; the locked MAF path remains unchanged. |
| Knowledge Agent Golden Path | **Historical pre-closeout snapshot; superseded by the December 20 bounded POC decision.** Earlier status: **Core-web milestone; full cited demo NOT ready.** K01-K05/K07-K09 remain required; K06/Teams/Voice deferred, not waived. | [Historical plan](../../golden-paths/agents/knowledge-agent/docs/delivery-plan.md), [focused coverage](../../golden-paths/agents/knowledge-agent/verification/core-web-acceptance.md), [historical evidence](../../golden-paths/agents/knowledge-agent/verification/README.md#historical-demo-integration-checkpoint-superseded). **Core web NOT accepted.** Controlled employee evidence on the isolated candidate: K01/K02 functional facts 7/7 and 11/11 but zero original native anchors, so citation **failed**; K05 **partial** (the bounded direct native IQ Employee B HR prevention sub-check is met at component level; the two earlier web B tool outputs were one-character and uninterpretable; the primary-user and A-denied matrix, context-failure and revocation checks are not run); K03 **unavailable** (upstream 429 in T4 and again in a clean-window R1 retry; cause unknown, T4 operator diagnostics overlapped); K04/K08 unverified; K07 partial (M1 returned upstream 400; a four-call functional observation plus controlled native same-ID other-user read tests in which Employee B got 404 on retrieve and items for Employee A's exact conversation ID with a verified own-conversation control and no leak, and a bounded follow-up where B's own-conversation response completed while B's response on A's exact ID was refused with an unclassified 4xx and returned nothing; one direction, first-party client, no revocation, reset or new-login independence); K09 partial, not accepted; T5 not run. Partial native evaluations on the two actual UI-observed answers: hosted safety v5 scored 0 in all four categories; answer-only quality scored relevance 4/5 and completeness 5/5 against exact-question curated ground truth. Retrieval and groundedness are unrun (no actual retrieved context) and none of this is a guardrail intervention, citation, authorization or K05 pass. The answer deployment was raised once from capacity 10 to 50 (no cause claimed); a redeploy needs `capacity: 50` in the foundation parameter payload, which is provisioning WIP and unedited. Retention is observed at 90 days but the plan sets no numeric requirement. Source-prepared and offline-tested: raw annotation, identifier-count and rate-limit observers plus a default-off question-path trace parent and bounded native retrieval diagnostics; 162 synthetic tests, Ruff/format42, strictmypy20 and locked restore passed locally, exact-head hosted CI separate. A zero-traffic candidate of the final source chain is deployed and stays active at weight 0 with telemetry on by decision; its first actual HR question again showed 7/7 facts with zero original anchors (citation fails; one Search-host annotation was rejected by policy and metadata was unreadable, so original-item binding is unverified). Its stored telemetry for that one question verified the application parent and two native SDK children in one trace and passed five classic-table privacy counts, but a first component-context count of the sensitive-content table returned HTTP 400 and a later count-only workspace read returned HTTP 200 with zero rows for that one question's window only, so K09 stays partial, not accepted (application to native SDK only). A four-call functional continuity observation on the earlier candidate is partial K07 evidence only. A bounded native Search retrieve component check with no model call by the harness (operator authorization plus each employee's own delegated Search token, three requests, all HTTP 200) returned two HR documents with approved-host original URI values in source data for Employee A and none for Employee B on the identical request, while Employee B's Finance control returned its three Finance documents with the same URI-field result; it is component evidence only (one run, zero for B also consistent with irrelevance, URIs not opened, model-call absence not observed, web MCP route unchanged) and accepts neither citation, authorization, K05 nor the web path. One further single-persona native agent run with the web factory's client configuration (one plain K01 question, completed, three of three facts, two native URL annotations) showed both annotation URLs exactly equal the tool-returned document URLs and all are Search-service document-read paths, not SharePoint original URLs and not the knowledge-base endpoint, while the original SharePoint item URL appears only inside each tool-returned document's JSON-serialized content text (2 of 2), not in the annotations, the document URL field or the answer; no URL was opened, so citation still fails and person-usability of either URL is unknown; the unchanged question, answer and document text are held as a private one-row evaluation file that the evaluation's sensitive-content guard rejected because it holds the tenant-identifying item URL (kept unmodified, no judge run, handling not yet decided). The web source now decodes that serialized source data strictly and maps a link only from an exact unique annotation-URL/document-URL binding plus a known original-URL field that passes the SharePoint-host policy (166 synthetic tests, Ruff, format and strict mypy passed on an exact export; hosted checks separate); a zero-traffic candidate is reported ready but has not been verified with an actual employee, so this is not citation acceptance. Two bounded single-request native guardrail canaries on the user-input path with the operator technical identity (mild canary: no intervention observed, unknown; overt harmless instruction-override: native HTTP 400 content_filter, jailbreak category, no generation) are bounded K08 evidence only, with agent-versus-deployment policy and tool-response interception unverified and no employee or web-path run. The authenticated current-session native conversation-history view and the privacy-safe operation logs/metrics are integrated (188 synthetic tests, Ruff, format, strict mypy on an exact export; hosted checks separate) with a presentation-only citation-label correction that is not yet verified on a deployed candidate; on an isolated combined `7ed11ed` candidate, employee B's fresh Finance turn (one confirmed Ask click) passed 7/7 monetary relationships and 7/7 continued rows with reconciliation, rendered three native anchors to two original documents that B opened (raw Search-URL titles, correct hrefs), B's history view preserved that exact turn and its links (one owner's rendering only), and bounded stored reads found one trace of three spans, three correlated fixed logs, eight numeric metric rows (usage 5,802 in / 743 out, not per-request) and zero privacy counts, with the error path unverified and no native evaluator run, so this is a selected Finance flow pass and partial K09 evidence, not full K02, K09 or core acceptance; on the same candidate employee B's mixed HR-review/Wi-Fi question returned the authorized Wi-Fi fact and withheld the HR fact with one Operations link and employee A's returned the HR fact and withheld the Operations fact with one HR link (bounded visible-fact/citation-metadata results, no link opened, not native authorization or a complete K04 pass), while B's marker-free follow-up after an acknowledged marker returned the 57-character fallback with no marker so the **web owner-recall sub-check failed** (no retry; the text equals the application's fixed zero-record fallback and a code-read candidate cause is that a whitespace retrieval output replaces the whole model answer, unverified because the model's own text was never observed, and native memory is not shown failed) with B's history view displaying four rendered pairs as a display check only (not raw native items), so K04 and K07 stay partial with owner recall an open defect; employee A's marker-free follow-up then returned only A's own acknowledged marker (question cleared, no B marker or citation) and A's history rendered six chronological rows in three pairs, bounded UI observations that do not show raw native pre-substitution recall (the direct-native discriminator was skipped because the conversation ID stays server-side); a closed-window stored snapshot (six turns) found 13 spans in six traces, 13 correlated fixed logs, 38 numeric metric rows (41,455 in / 1,105 out aggregate, not per-request), zero counts for the 14 tested privacy counters per returned table group and an explicit zero for the content table, with the error path and full K09 unverified; a later actual K03 answer on that candidate (491 characters) matched the selected figure and procedure facts and both cited originals opened under B (the EPM figures were not re-inspected in that opening), so K03 is partial rather than unavailable (both cited originals opened under B; the EPM original opened at its contents with its figures not re-inspected; a native answer-only evaluation of that exact answer scored relevance 4.0 and completeness 4.0 against threshold 4, a bounded pass that is not full K03); each employee's K04 link is separately bounded (A's retained handbook anchor clicked and opened; B's Wi-Fi href validated by destination only), B's normal reset gave a zero-row history read and A's history after it kept its own rows without B content (rendered reset-isolation only; A's own reset and native deletion unverified); one completed answer-only native evaluation (relevance and completeness, threshold 4, no retrieval context) scored Finance 5/5 and 5/5 and both K04 answers relevance 3/5 (fail; the generic judge had no authorization context and penalized the withheld opposite-department part, not a permission failure) with completeness 5/5, so the aggregate run **failed** and no score is transferred; native safety scoring of the actual Finance and Operations answers returned zero in all four categories (ordinary-answer scoring labels, not guardrail intervention, so K08 stays partial), and a bounded read-only ARM metadata audit of the telemetry store found retention configured (component 90 days, workspace 30 days), local authentication disabled and the runtime identity ingestion-only with other role assignments inherited, without checking employee principals or per-table retention (K09 stays partial); the prepared strict-bound direct-IQ HR pair control was attempted once and **stopped at user authentication with zero retrieval POSTs** (employee A signed in, employee B's silent sign-in link was never navigated before its window expired because the desktop actuation was interrupted, not because of observed consent, MFA or a permission issue; no verdict, older incomplete evidence unchanged at that point); a second selected window, gated by a loopback-only actuation check of the employee B route, then completed the strict-bound paired direct-IQ HR control (`HR_PAIR_COMPLETE`: both silent own-token sign-ins completed before any request; two byte-identical retrieve requests on the committed K01 text with no retry or model call; employee A positive with HR count 2, two joined references and three of three facts, employee B an explicit HR zero with no references and no HR target warning, B's non-target Finance/Operations warnings of unknown meaning; a sequential request-level component control on the retrieve route, not the agent or web route); the employee A Finance/Operations denial window ran (employee A's own Search token, two minimal-effort retrievals with no harness model call, both HTTP 200 with explicit zero target-source counts and zero joined references, no target warning or error, A's HR returned two documents; `A_ZERO_BOTH_TARGETS_COMPLETE`, request-level component evidence, not K05 or web acceptance) and the employee B Operations positive control then ran (B's own Search token, the committed Operations text, HTTP 200, Operations count 5 with three joined references, no HR or Finance records, one non-target Finance warning of unknown meaning, output limit reached; the earlier A-HR positive, B-HR zero and B Finance positive come from an older receipt that the harness's original completeness rule marked incomplete (HR an explicit zero with no HR warning but unexplained non-target warnings, Finance at the output cap, no embedded plan or script digest), so before the completed second window the direct-IQ controls were sequential component-level evidence and not a completed HR-prevention verdict); that retrieval also reported a `reasoningTokens` value of 7988 despite the minimal reasoning setting, which supersedes the earlier unmeasured assumption of no backend reasoning (meaning, capacity, billing and any link to the 429 unverified), while the foreign-conversation follow-up status diagnostic is prepared and unit-tested but not run; a later isolated `bdc7546` candidate observation supersedes the earlier uncited result for employee A only (all three literal K01 facts, two rendered native citations, both opened as the exact supporting HR files; bounded checks, not a full K01 grade) while B's restricted-HR counts and B's Operations delivery stay unknown; one native groundedness job on a single actual-answer row completed (grade 5 vs threshold 4) and is not K01 acceptance. Next: run the remaining approved employee questions in later exclusive windows, then independently re-run K01-K05 and K07-K09 with genuine native original-item links, Employee B restricted-HR web-route prevention proof (the direct-IQ paired HR component control is complete; the agent/web route is not yet proven) and the remaining K05 matrix, the remaining K03 and K04 checks, the remaining K07 reset, new-login and revocation checks and attributable question-path export across cases (a zero-ordinary-traffic isolated candidate with the integrated opt-in recall diagnostic and a separate one-purpose error-probe candidate (absent agent name only) are both deployed healthy and unexercised; the custom persona-aware relevance evaluator's version-1 jobs were invalid and preserved, while its format-only version 2 scored both actual K04 answers 5/5 and a separate eight-row synthetic calibration correctly (three positives pass, five negatives fail), with the built-in relevance 3/5 failure and K04 partial unchanged; the memory-recall window and the genuine error question are blocked by the desktop input guard with the user unavailable, so both candidates are unexercised and not live-accepted); run retrieval/groundedness only with genuine retrieved context. Original-versus-approved citation wording is confirmed explicit (no owner decision pending; a Search-host fallback alone is not a pass). Preserve MAF/LangGraph, provisioning WIP, original architecture and draft/unmerged PR #71. |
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

### Next Factory refinement after Mini E-commerce POC

Owner-requested backlog, recorded December 21. All implementation below is
**deferred until after the current POC**; these items do not add formal gates,
delay delivery, or authorize privileged changes. Existing approved networking
defaults and preflight guidance remain in force; reusable automation is not
implemented by recording this backlog.

| Improvement | Deferred implementation intent |
| --- | --- |
| Environment readiness preflight | Check Azure identity, subscription, tenant, capacity, quotas, permissions and connectivity early. Surface environmental blockers immediately while independent implementation continues. |
| Consolidated validation | Provide one reusable validation command per maturity profile; identify affected components automatically, execute relevant checks in parallel, support bounded retries, and consolidate reporting. |
| Fewer approval interruptions | Group routine, non-destructive engineering operations into bounded execution batches using applicable scoped authorization. Request owner intervention only for genuine blockers, privileged changes or scope decisions. |
| Networking defaults | Carry the existing POC public-endpoint, Prototype public-by-default, and Production private-backend/controlled-public-ingress baseline into future tooling. Preserve authentication, authorization, HTTPS and tenant-policy compliance at every maturity level. |
| Centralized execution evidence | Maintain timestamped progress, blockers, attempted fixes, decisions and validation outcomes with source/environment references. Keep private evidence and credentials out of Git. |
| Reuse PostgreSQL connectivity lessons across Golden Paths | Consolidate the verified MAF, LangGraph and Mini E-commerce firewall/bootstrap patterns into a documented, regression-tested deployment approach. Distinguish an explicitly approved Azure-services special rule plus one reviewed operator IP from all-IP access; retain Entra-only authentication, TLS and Production private networking. Detect excessive provider-egress rule fan-out, verify connectivity from the actual execution origin, and reconcile ambiguous writes before retry. Share fixes across affected Golden Paths rather than rediscovering them per application. |

**Owner-requested pre-merge reminder for [PR #73](https://github.com/ppenumatsa1/agent-blueprints/pull/73):**
raise this recurring PostgreSQL connectivity issue and agree the reusable
solution with the owner before any merge. The owner identified recurrence
across MAF, LangGraph and Mini E-commerce. Keep this reminder visible in the
PR and final handoff; do not silently close it because this POC becomes healthy.
Shared Factory implementation remains post-POC refinement unless separately
requested. This reminder does not authorize a merge or add a POC delivery gate.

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
