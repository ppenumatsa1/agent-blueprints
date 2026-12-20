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
| ORS-001 | Automatic USD 7.90 refund once, without HITL | Prior live scenario-v1 on API `01fd6c73`/hosted v5 passed. December 20, 10:18 CST: Bob's fresh `ORS-001` on Studio `0000002`, API `order-b88d9ec152a3`, hosted v6/Toolbox v2 completed without approval; Studio showed one verified USD 7.90 partial-refund action. | Completed (prior live + current v6 UI smoke) | [Prior scenario evidence](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-acceptance-evidence-review); current case identifier is retained privately. Independent database corroboration of exactly one effect for the fresh case is pending. |
| ORS-002 | Alice starts; Bob approves; USD 18.50 refund once | Prior live cross-account approval on hosted v5 reconciled: one decision and one effect. | Completed (prior live) | [Cross-account](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-cross-account-review) and [readback](../../../../../factory/docs/issues-fixes-changes.md#december-17-langgraph-operational-evidence); fresh v6 workflow pending. |
| ORS-003 | Alice starts; Bob rejects; no effect | Prior live cross-account rejection on hosted v5 reconciled: one decision, no effect. | Completed (prior live) | [Cross-account](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-cross-account-review) and [readback](../../../../../factory/docs/issues-fixes-changes.md#december-17-langgraph-operational-evidence); fresh v6 workflow pending. Earlier same-user rejection lacked exact proposal details. |
| ORS-004 | Basic duplicate-effect prevention: one fresh same-key case, post-completion replay returns original, one effect | Current deployed baseline not yet exercised. | Pending (POC) | Fresh scoped verification pending. Extensive overlap, changed-payload 409 and sequential pre-completion replay are deferred to Prototype. |
| ORS-005 | Recover original decision without duplicate effect after interruption | Isolated PostgreSQL/FastAPI native hard-kill fixture at `a281bd0`; delegation seeded, one decision and effect. | Completed (local POC evidence) | [Fixture boundaries](../verification/tests/hosted/README.md); exact deployed post-decision/pre-acknowledgment kill remains unverified and is deferred to Prototype, as with MAF. No shared-process kill or historical replay. |
| ORS-006 | Missing evidence fails without proposal or effect | Prior live scenario-v1 on API `01fd6c73`/hosted v5 passed business and technical checks. | Completed (prior live) | [Scenario evidence](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-acceptance-evidence-review). |
| ORS-007 | Conflicting evidence fails without proposal or effect | Prior live scenario-v1 on API `01fd6c73`/hosted v5 passed business and technical checks. | Completed (prior live) | [Scenario evidence](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-acceptance-evidence-review). |
| ORS-008 | Invalid evidence fails without proposal or effect | Prior live scenario-v1 on API `01fd6c73`/hosted v5 passed for bad digest, expiry and inapplicability. | Completed (prior live) | [Scenario evidence](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-acceptance-evidence-review). |
| ORS-009 | Reduced-scope reviewer gets 403 at decision boundary; case stays pending, one `decision_denied` audit, zero effects | Deployed decision-boundary denial not yet verified. | Pending | Verify with a scoped token and authoritative case, audit and effect readback. |
| Protected summaries | Alice's order read succeeds end to end; her payment retrieval is denied in the normal end-to-end flow. A verified Toolbox authorization denial satisfies the POC payment criterion. Bob is allowed both reads. | Native v6/Toolbox v2: Bob's two reads passed at Business; Alice order read passed at Business but start returned 503; Alice payment returned 503 and denial is unverified. | Partial; **mandatory POC acceptance blocker** | Verify Alice's end-to-end order read and Toolbox payment denial with her existing `Orders.Read` and no new consent or permissions. [Alice evidence](../../../../../factory/docs/issues-fixes-changes.md#december-17-alice-protected-summary-starts) and [Bob evidence](../deployment/applications.md#december-17-native-summary-candidate). Do not replay unknown starts. |
| Evaluations | Model, tool-calling, agentic and business evaluation | Prior model-with-fixture results are separate from live v6. | Pending | [Evaluation methods](../verification/evaluations/README.md); live v6 results pending. |
| Extended failure injection | Additional fault cases beyond the POC baseline | Not selected for POC. | Deferred (Prototype) | No fault injection into shared processes or historical cases. |
| Business API role denial | Verify Alice's payment role denial directly at the Business API | Not selected for POC. | Deferred (Prototype) | Non-blocking for POC. The normal-flow Toolbox denial remains mandatory under Protected summaries. |
| Telemetry and privacy | Review parity against MAF #69 and applicable privacy boundaries | December 17 Bob order-summary case (scenario-v1 `ORS-002` input; private case ID retained in evidence): API/Business `order-b88d9ec152a3`, hosted v6/Toolbox v2, Studio `0000002`. One trace root correlated API, Foundry, hosted tool and successful Business read. | Partial | [Observability evidence](observability.md#december-17-authenticated-workflow-evidence). API Blueprint request ID and hosted request/response IDs exported; conversation ID and some parent joins unverified. Bounded scan found no selected bearer, credential, consent-URL, email or JWT patterns; stored arguments were synthetic identifiers only. Content access and retention protections remain unverified, as in MAF. App Insights local auth was disabled and the configured project identity already had component-scoped Monitoring Metrics Publisher; actual exporter credential and `Forbidden` cause remain unknown. Graph/tool markers and exporter diagnostics are not gates. |

Deployment versions, exact outcomes and evidence links will be recorded here
as checks complete. Prior live results do not establish current-v6 results.
The proposed hosted v7 order-only Toolbox candidate (source `0f6f678`,
image digest prefix `sha256:514e7d82`) is not yet verified live; record v6
and v7 evidence separately for each test.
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
