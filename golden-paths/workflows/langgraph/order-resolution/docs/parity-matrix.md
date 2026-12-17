# Order Resolution parity matrix

Baseline: accepted MAF Order Resolution source at `e1e0d5f` on `main`.
Compare observable contracts, not copied implementation or framework internals.
MAF acceptance applies only to its recorded isolated POC. The contract
tables list the observations needed for parity; only the evidence ledger
records a LangGraph result.

## Business and runtime acceptance

| Contract | MAF comparison reference | LangGraph acceptance evidence required | Owner |
| --- | --- | --- | --- |
| ORS-001 automatic refund | `order-resolution-spec/0.1.0` ORS-001 | USD 7.90 result, no native interrupt, effect count one | Runtime + API |
| ORS-002 approval | Acceptance ORS-002 | Native LangGraph interrupt/resume, current authorized decision, USD 18.50 once | Runtime + API |
| ORS-003 rejection | Acceptance ORS-003 | Rejected projection, normalized escalated outcome, zero effects | Runtime + API |
| ORS-004 same-key delivery | Acceptance ORS-004 | Same case before/after completion, changed-payload conflict, one effect/terminal event | API + runtime |
| ORS-005 interruption | Acceptance ORS-005 | At `a281bd0`, local isolated PostgreSQL 17 and real FastAPI fixture passed a post-claim hard kill and concurrent recovery with one recorded decision, one effect and one terminal event; delegation was seeded. Live recovery remains unverified. | Runtime + verification |
| ORS-006 missing evidence | Acceptance ORS-006 | Explicit missing-evidence error, no proposal/effect | Runtime |
| ORS-007 conflicting evidence | Acceptance ORS-007 | Explicit conflict, no proposal/effect | Runtime |
| ORS-008 invalid evidence | Acceptance ORS-008 | Digest, expiry and applicability variants fail without effect | Runtime |
| ORS-009 denied reviewer | Acceptance ORS-009 | Denial at decision boundary, pending state retained, no effect | API + identity |
| Policy thresholds and rounding | Current MAF business specification | Boundary values including USD 100.00, decimal half-up, delay applicability | Runtime |
| Bound protected reads | Business REST/MCP scope, role and case rules | Local synthetic signed-token cohost and real PostgreSQL reads passed at `cd1da369` with MI/TLS substituted; deployed allowed/denied Toolbox calls and no disclosure remain unverified | Business + identity |

## Interface, packaging and operational acceptance

| Contract | Required observation | Owner |
| --- | --- | --- |
| API route and schema parity | Case creation/history/detail/decision/activity, Studio history/detail/steps/events and error contracts exercised against the API | API + Studio |
| Authenticated Studio | Sign-in, authorized history, current proposal, pending review, approval/rejection and outcome refresh; no client-supplied actor authority | Studio + identity |
| Native workflow | LangGraph state/checkpointer and interrupt/resume, not a MAF wrapper or home-grown checkpoint protocol | Runtime |
| Stored/background failure reconciliation | Strict failure-message and authority-binding fixtures pass locally; verify the deployed Responses conversation and operation metadata before claiming live parity | Runtime + API |
| State separation | Durable case, decision, audit/effect and checkpoint records; actor/case binding, uniqueness and safe recovery | Runtime + API |
| Independent copy | Locked package builds/tests from a copy with no MAF, Factory or repository-root runtime dependencies | Integration + component owners |
| Compose | All contexts inside project, health and anonymous denial, internal database/API, loopback-only web; no production auth bypass | Integration + API + Studio |
| CI isolation | Named `langgraph-*` jobs target this tree; original `maf-*` jobs preserved; exact-head required job map covers the selected checks | Integration |
| Azure declarations | Public IaC, passwordless production identity and verified database TLS; no Azure writes in source integration | Azure + identity |
| Hosted compatibility | Pinned LangGraph/Foundry adapter, actual published runtime and route evidence before claiming hosted support | Runtime + Azure |
| Evaluation | Versioned dataset/rubric/thresholds, deterministic policy separate from model-quality grading | Evaluation |
| Telemetry | Correlation and redaction checks; exported payload inspected before claiming delivery | Evaluation + telemetry |

## Evidence ledger

| Evidence class | Integration status | Required next action |
| --- | --- | --- |
| Documentation and source composition | Integrated and checked on draft [#70](https://github.com/ppenumatsa1/agent-blueprints/pull/70) | Independently packaged Studio, FastAPI, Business, native runtime, Azure foundation and evidence tools; do not inherit MAF results |
| Delegated review | Live no-summary pilot verified | [ORS-002](../../../../../factory/docs/issues-fixes-changes.md#december-16-fresh-langgraph-approval-after-the-case-binding-fix) passed business and technical checks with one USD 18.50 effect; [ORS-003](../../../../../factory/docs/issues-fixes-changes.md#december-16-fresh-langgraph-v5-pilot-rejection-passed) passed technical checks with no effect, but prior exact proposal evidence was incomplete. |
| Auto-resolution and policy safeguards | Live scenario-v1 `ORS-001`, `ORS-006`, `ORS-007` and `ORS-008` passed business and technical checks | [Live case evidence](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-acceptance-evidence-review): one USD 7.90 auto-refund and exactly one terminal event with no effect for each missing, conflicting or invalid policy case. `ORS-008` covered all three invalid-policy variants. |
| Independent API-only Compose smoke | Passed locally | Standalone image build, migration, health `204`, protected anonymous `401`, Studio entry point `200`; no execution claim |
| Native graph recovery and privacy | Passed locally with substitutions | At `a281bd0`, 18 hosted and 30 integration tests passed, including synthetic-canary SDK privacy and the PostgreSQL/FastAPI hard-kill recovery fixture. A follow-up fixture also verified API-projected v2 Studio milestone order and identifiers on approval, rejection and recovery; live boundaries remain unverified |
| Signed-in Studio workflow | Same-user pilot and distinct-account no-summary review verified | [Alice-to-Bob live `ORS-002` and `ORS-003`](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-cross-account-review): the [independent readback](../../../../../factory/docs/issues-fixes-changes.md#december-17-langgraph-operational-evidence) confirmed one USD 18.50 refund effect for approval and none for rejection. Separate from isolated rule checks and independent human review. |
| Security scans and exact-head CI | Passed on documentation source `a7a293a` | [Readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49952063820) and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49952063382); use draft PR checks for any newer head |
| Model evaluations and telemetry export | Model-with-fixture quality passed; deployed tool and export evidence remain incomplete | [Updated evidence](../../../../../factory/docs/issues-fixes-changes.md#december-17-langgraph-operational-evidence): protected reads remain disabled and the API uses local telemetry. Foundry request records are accessible, but end-to-end correlation and exported-data privacy are unverified. |
| Azure deployment and live identity | Foundry v5 and hosted API verified for the pilot; delegated Business review accepted | The [deployed release evidence](../deployment/applications.md#5-isolated-poc-release-evidence) records the serving artifacts. The Agent Identity's PostgreSQL mapping and least-privilege checkpoint grants were verified by inspection; actual runtime-session TLS and per-version identity isolation were not established. |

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
  Local regressions do not establish deployment, live delegation or tool
  acceptance; the previously disabled path remains unverified until release.

Live exact-window ORS-005 and sequential pre-completion ORS-004 were not
established by the accepted MAF POC. Preserve that distinction: comparable
local fixtures do not upgrade either implementation's live evidence.
