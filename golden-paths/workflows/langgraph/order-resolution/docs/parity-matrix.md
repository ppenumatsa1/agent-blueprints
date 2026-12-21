# Order Resolution parity matrix

Baseline: accepted MAF Order Resolution source at `e1e0d5f` on `main`.
Earlier manual MAF UI tests are a comparison baseline, not automatic
LangGraph acceptance. Compare observable contracts, not framework internals.
This table is the single LangGraph acceptance tracker as of December 20, 2026.
Scenario IDs below refer to scenario-v1, not similarly numbered model-eval
cases. Keep private case identifiers in approved evidence, not this public file.

## Acceptance tracker

| ID | Acceptance criterion | What was tested | Status | Evidence / pending |
| --- | --- | --- | --- | --- |
| ORS-001 | Automatic USD 7.90 refund once, without HITL | Prior live scenario-v1 on API `01fd6c73`/hosted v5 passed. December 20 hosted v6/Toolbox v2 (API `order-b88d9ec152a3`, Studio `0000002`): Bob's case completed without approval; database confirmed one USD 7.90 effect, action, ledger entry, synthetic effect and terminal event; no decisions or duplicates. The fresh v7 `ORS-004` case also completed automatically with the same effect. | Completed (prior live + v6 UI and database + v7 API and database) | [Prior scenario evidence](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-acceptance-evidence-review); December 20 readback retained privately. The v7 API check does not establish Bob's v7 Studio order-summary result. |
| ORS-002 | Alice starts; Bob approves; USD 18.50 refund once | Hosted v5: prior cross-account approval reconciled. December 20 hosted v7: Alice's order summary succeeded, then native HITL interrupted, resumed after Bob's approval and completed. Database confirmed one Bob approval, one USD 18.50 effect, action, ledger entry, synthetic effect and terminal event, with no duplicates. | Completed (prior live + v7 UI and database) | [Prior cross-account evidence](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-cross-account-review); December 20 readback retained privately. Pre-approval database state was reconstructed by time, not observed contemporaneously. |
| ORS-003 | Alice starts; Bob rejects; no effect | Hosted v5: prior cross-account rejection reconciled. December 20 hosted v7: Alice's no-summary replacement case interrupted, resumed and completed after Bob's rejection. Database confirmed one Bob rejection and one terminal event, with zero action claims, effects, actions or ledger entries. | Completed (prior live + v7 UI and database) | [Prior cross-account evidence](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-cross-account-review); December 20 readback retained privately. |
| ORS-004 | Concurrent same-key one-effect behavior, post-completion replay returns original, changed-payload conflict | December 20, API `order-b88d9ec152a3` during the hosted v7 routing window: one fresh `ORDER-LOW` completed through the delegated Azure CLI client. One same-key, same-payload replay at 17:33 UTC returned HTTP 200 and the identical original case; the subsequent GET matched. Database counts stayed unchanged through 17:42 UTC: one request, start, binding, proposal, claim, verified USD 7.90 effect, action, ledger entry, synthetic effect and terminal event; no decisions or duplicate effect keys or versions. A separate fresh concurrent same-key test at 21:38 UTC returned HTTP 200 and 503 (`hosted_outcome_unknown`). At 21:45 UTC a read-only join matched the 200 response's case to the common key and binding; it found one case, request, binding, conversation, native start, claim, action, ledger entry, terminal event and verified synthetic USD 7.90 refund, with all five recorded operations acknowledged. A changed-payload request using the previously completed case's key returned HTTP 409 at 21:42 UTC; its one-case, one-refund state was unchanged. | Completed (POC; concurrent result reconciled) | [Delegated API procedure](../verification/manual-testing.md#api-level-cases-with-the-delegated-test-client); raw evidence retained privately. Hosted version is attributed from routing during the earlier observation window, not independently bound to either test. The 503 returned no case ID and is not a successful acknowledgment; the one-case/one-effect reconciliation matches [MAF's recorded 200/503 POC evidence](../../../../../factory/docs/issues-fixes-changes.md#2026-12-15---order-resolution-concurrent-submission-reconciliation). The native start's recorded first-request reference was not tied to the winning HTTP request in the saved evidence. Sequential pre-completion replay is deferred to Prototype. |
| ORS-005 | Recover original decision without duplicate effect after interruption | Isolated PostgreSQL/FastAPI native hard-kill fixture at `a281bd0`; delegation seeded, one decision and effect. | Completed (local POC evidence) | [Fixture boundaries](../verification/tests/hosted/README.md); exact deployed post-decision/pre-acknowledgment kill remains unverified and is deferred to Prototype, as with MAF. No shared-process kill or historical replay. |
| ORS-006 | Missing evidence fails without proposal or effect | API `01fd6c73`/hosted v5 passed scenario-v1. December 20 hosted v7: Bob's case failed and completed with `policy_evidence_missing`, no proposal, decision or effect, and one terminal event. | Completed (prior live + v7 UI and database) | [Prior scenario evidence](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-acceptance-evidence-review); December 20 readback retained privately. |
| ORS-007 | Conflicting evidence fails without proposal or effect | API `01fd6c73`/hosted v5 passed scenario-v1. December 20 hosted v7: Bob requested a payment summary; case failed with `policy_evidence_conflict`, no proposal or effects, and one terminal event. A separate fresh synthetic attempt at 22:16 UTC returned 503; read-only database checks through 22:17 UTC found the case still created, `execution_complete=false`, no failure code, terminal event, proposal or effects, and an unknown start with a `tool_stage` checkpoint error. | Completed (POC business criterion); v7 completion flag unresolved | [Prior scenario evidence](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-acceptance-evidence-review); December 20 readback still showed `execution_complete=false` at 17:42 UTC, after a normal Studio GET showed Execution record Not confirmed. A later read-only database inspection found the original start acknowledged and the case still incomplete; one Foundry response GET returned 403 for the CLI identity, so the response validity and application identity's access remain unverified. MAF's recorded POC conflict evidence does not establish its completion flag; the accepted business criterion requires conflict without proposal or effect. Temporary offline conflict and response-reconciliation fixtures passed, but do not establish the deployed flag's cause; no lifecycle defect is confirmed. The fresh 503 did not reach the conflict outcome and must not be replayed. |
| ORS-008 | Invalid evidence fails without proposal or effect | API `01fd6c73`/hosted v5 passed all three scenario-v1 variants. December 20 hosted v7: database matched bad digest, expiry and inapplicability to three distinct complete cases with `policy_evidence_invalid`, no proposals or effects, and one terminal event each. | Completed (prior live + v7 UI and database) | [Prior scenario evidence](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-acceptance-evidence-review); December 20 readback retained privately. |
| ORS-009 | Alice's existing restricted role receives 403 at the decision boundary; case stays pending, one `decision_denied` audit, zero effects | December 20, 18:55 CST: Alice submitted one fresh synthetic case and made one approval attempt while the handle remained valid. Studio showed “You are not authorized for this record.” API request telemetry recorded HTTP 403 on revision `lgors261215-api--pr70-04c6eb6-1833`, with no downstream invocation. The 18:57 CST database readback confirmed one Alice-attributed `decision_denied` / `authorization_denied` audit and durable `decision.denied` event, with the case still pending and no approved/rejected record, decision, intent, continuation, claim, effect, action, ledger entry, synthetic effect, terminal event or hosted resume operation. Bob opened the same case with Approve/Reject available and the denial visible; he made no decision. | Partial (live API 403 and denial verified; exact role/scope cause unverified) | Private browser, telemetry and database evidence is retained outside Git. The generic audit reason and absent decision-time claims, request body and denial message do not establish which role or scope caused the denial. The [local regression](../verification/tests/backend/test_hosted_thread_claim.py) verifies a role-boundary 403, not this live request's cause. An earlier separate v7 attempt returned 503 with `invalid_arguments` and an unknown resume operation; it was not replayed. [Stale diagnostic labels](../deployment/applications.md#december-20-evidence-boundary) do not establish a MAF runtime dependency. Missing-scope testing remains deferred to Prototype. Owner closed live testing; this record authorizes no further attempts. |
| Protected summaries | Alice's order read succeeds end to end; her payment retrieval is denied in the normal end-to-end flow. A verified Toolbox authorization denial satisfies the POC payment criterion. Bob is allowed both reads. | Hosted v6: Bob's two reads passed at Business; Alice's starts returned 503. Hosted v7: Alice's order read succeeded end to end via `orders:1`. Her payment attempt via `business:2` was denied at the Toolbox/Entra consent boundary; no payment data was displayed. Database: created/incomplete, start unknown, native `tool_stage` error; no stored projection or receipt, proposals, decisions, claims, effects, actions, ledger entries or terminal event. | Completed (POC; Toolbox consent boundary) | Toolbox HTTP 500 carried [JSON-RPC `-32006`](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/toolbox#verify-tool-availability); two Entra `65001` sign-ins matched actor, app and resource within 0.24 s, not by request ID. No Business payment read span was seen, and this configuration does not persist native Business reads, so database absence does not prove no physical read. No Alice grants changed. Studio showed outcome unknown; do not replay. Typed UI denial and direct Business role denial are Prototype follow-ups. [Prior v6 evidence](../../../../../factory/docs/issues-fixes-changes.md#december-17-alice-protected-summary-starts) and [Bob evidence](../deployment/applications.md#december-17-native-summary-candidate). |
| Evaluations | Model, tool-calling, agentic and business evaluation | Model: evaluation-v1 `ORS-007`/`ORS-010` with synthetic tool results scored 5/5 relevance and groundedness and 1/1 adherence and tool selection; the same GPT-4.1-mini deployment generated and judged. Tool-calling: selected native v7 `orders:1` order and `business:2` payment successes had case-bound request shape. Agentic: selected automatic and cross-user native interrupt/resume approval and rejection paths passed; Alice's payment start remained incomplete. Business: v6 auto USD 7.90, v7 approval USD 18.50 once and zero rejection/evidence-failure effects; v6 auto and v7 approval had no duplicate effects. | Partial (bounded) | [Evaluation methods](../verification/evaluations/README.md); fixture model scores are neither independent nor hosted proof. Scenario-v1 comparator over six IDs/eight cases: 11 dimension passes; the `ORS-003` normalized business dimension remains unverified because replacement quantity was not captured. The MAF fixture adapter supplies quantity 1 and maps API Rejected to Escalated; this observation-shape mismatch is not a confirmed business regression. The verified rejection/no-effect result matches the accepted MAF POC criterion. v7 `ORS-007` still has `execution_complete=false`. Tool observations are not exhaustive no-call evidence. |
| Extended failure injection | Additional fault cases beyond the POC baseline | Not selected for POC. | Deferred (Prototype) | No fault injection into shared processes or historical cases. |
| Business API role denial | Verify Alice's payment role denial directly at the Business API | Not selected for POC. | Deferred (Prototype) | Non-blocking for POC. The normal-flow Toolbox denial remains mandatory under Protected summaries. |
| Typed denial in Studio | Propagate a distinct Toolbox authorization denial rather than an unknown start | Hosted v7 returned the existing generic unknown outcome for the payment consent denial. | Deferred (Prototype) | Non-blocking for POC; see Protected summaries for the verified boundary and UI limitation. |
| Telemetry and privacy | Review parity against MAF #69 and applicable privacy boundaries | December 17 hosted v6: Bob's order-summary trace root correlated API, Foundry, hosted tool and Business read. December 20 hosted v7: selected actual-parent API-to-hosted-to-Business edges verified for Alice's order and Bob's payment; existing Graph access provided time-and-identity, not request-ID, corroboration of Alice's consent denial. | Partial (bounded POC parity) | [Prior observability evidence](observability.md#december-17-authenticated-workflow-evidence); v7 used API/Business `order-b88d9ec152a3`, `orders:1`, business Toolbox v2 and Studio `0000002`. Across seven scoped roots, payload/content shape was synthetic-only and selected bearer, credential and consent-URL scans found no matches. Platform/tool parent links, conversation-ID join and content access/retention remain unverified. Configuration design aligns with MAF; effective exporter identity/delivery and `Forbidden` cause remain unproven. Graph/tool/effect marker gaps and exporter diagnostics are not gates. |

Hosted v7 went live December 20 at 16:20:59 UTC (source `0f6f678`, image
digest prefix `sha256:514e7d82`). The December 20 v7 Studio checks used
order-only Toolbox `orders:1`, business Toolbox v2, API/Business
`order-b88d9ec152a3` and Studio `0000002`, with identities verified in-app.
Earlier results do not establish current-version behavior.
The [release record](../deployment/applications.md#december-17-native-summary-candidate)
contains artifact, identity and transport limitations; the [PR checks](https://github.com/ppenumatsa1/agent-blueprints/pull/70/checks)
apply only to their exact head.

## Evidence ledger

The former ledger is consolidated into the [acceptance tracker](#acceptance-tracker).

## Protected-summary acceptance disposition

The current disposition is in the [protected summaries row](#acceptance-tracker).

## Source review: framework differences and open parity items

Reviewed LangGraph `04bc468` against the
[Factory standards](../../../../../factory/standards/engineering-standards.md)
and locked MAF `488bcde`, using only the isolated POC scope. The native
runtime checks delegated review before checkpoint access, takes the per-case
lock on the saver connection, claims the decision and resumes that thread.
Separate durable decisions, claims, effects and a single terminal result are
the evidence boundaries. No new gate or maturity policy follows from this
source review.

- **Intentional:** Native LangGraph checkpoints and `interrupt`/resume replace
  MAF's runtime mechanics. The policy, case-bound review and authoritative
  effect records remain the comparison points, not the internal state shape.
- **Model role and protected context:** The hosted graph selects the summary
  tool from the declared intent, validates the delegated read and does not
  return the protected projection or a model explanation. The separate
  [quality runner](../verification/evaluations/README.md) is not part of this
  runtime. MAF's bound workload order-read stage used a model and a durable
  observation sink; its separate direct Toolbox lane did not use that model
  stage. Do not equate fixture model scores with live model-mediated behavior.
- **Tool timeline:** The current hosted summary stage emits tool spans but
  does not send its allow/deny outcome to the durable tool-observation
  endpoint. Studio's ability to render a `tool.observed` event does not prove
  that a hosted summary generates one. Verify the protected tool result and
  exported telemetry independently of timeline parity.
- **Order-summary caller contract:** The protected-summary source change
  sends both intents through the authenticated submitter's fresh OBO start,
  matching the graph's delegated Toolbox and Business boundary. Unlike MAF's
  bound workload order-read design, order reads use the human's Blueprint
  lane. An optional order-only Toolbox source keeps Alice's consent scoped
  to `Orders.Read` while payment/review keep their existing source. See the
  [release prerequisites](../deployment/applications.md#enable-protected-summaries-without-broadening-persona-access).
  The matching source and native-only opt-in are now deployed with Toolbox
  v2. Local regressions and configured delegation still do not establish
  actual tool acceptance. Bob's order and payment reads now supply actual
  positive results; the disposition above preserves Alice's checks and
  their limits.

Live exact-window ORS-005 and sequential pre-completion ORS-004 were not
established by the accepted MAF POC. Preserve that distinction: comparable
local fixtures do not upgrade either implementation's live evidence.
