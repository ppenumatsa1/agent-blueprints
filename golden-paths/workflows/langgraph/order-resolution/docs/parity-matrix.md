# Order Resolution parity matrix

Baseline: accepted MAF Order Resolution source at `e1e0d5f` on `main`.
Compare observable contracts, not copied implementation or framework internals.
MAF acceptance applies only to its recorded isolated POC. Every LangGraph
row below is **unverified** until its own revision-bound evidence is recorded.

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
| Documentation and source composition | In progress | Studio, FastAPI, Business, native runtime, Azure foundation and evidence sources integrated; exact-head CI remains pending |
| Functional and protected-boundary tests | Unverified end to end | Local PostgreSQL FastAPI and synthetic signed-token mounted Business fixtures passed with MI/TLS substituted; deployed cohost, OBO and end-to-end acceptance remain unverified |
| Independent API-only Compose smoke | Passed locally | Standalone image build, migration, health `204`, protected anonymous `401`, Studio entry point `200`; no execution claim |
| Native graph recovery and privacy | Passed locally with substitutions | At `a281bd0`, 18 hosted and 30 integration tests passed, including synthetic-canary SDK privacy and the PostgreSQL/FastAPI hard-kill recovery fixture. A follow-up fixture also verified API-projected v2 Studio milestone order and identifiers on approval, rejection and recovery; live boundaries remain unverified |
| Signed-in Studio workflow | Unverified | Isolated browser fixtures do not exercise native runtime milestones or live identity |
| Security scans and exact-head CI | Unverified | Evaluate the pushed integrated candidate; do not inherit MAF scan results |
| Model evaluations and telemetry export | Unverified | Offline evidence tooling passed its local fixture suite; record actual model and exporter observations separately |
| Azure deployment and live identity | Not executed by source integration | Obtain separate scoped authorization and run selected live checks |

Live exact-window ORS-005 and sequential pre-completion ORS-004 were not
established by the accepted MAF POC. Preserve that distinction: comparable
local fixtures do not upgrade either implementation's live evidence.
