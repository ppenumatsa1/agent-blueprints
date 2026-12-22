# Issues, Fixes, and Changes

This log records dated decisions, changes, results, and evidence limits.
Past targets, commands, and statements of pending work describe their original
scope. They are not current instructions, authorization, or gate results.
See the [master checklist](master-checklist.md#current-work) for current work.

## 2026-12-21 - Mini E-commerce genuine actor acceptance completed

The19:06:44 CST private browser checkpoint records all15 selected native
browser cases passed. After owner-completed sensitive authentication, a fresh
Alice app header and her original Delivered order/four dated history states/
four own notifications were read back. Charlie's actual connected profile
and app header subsequently confirmed Customer catalog/cart/no-Admin behavior
and normal direct Admin-denial UI. A Bob tab was not substituted for Charlie,
and no Charlie-specific HTTP403 is inferred from UI text. User tabs were
released in place; no additional checkout/inventory, migration, account,
permission or token-export operation was needed.

The canonical acceptance record now has17 selected POC requirement rows passed
within explicit coverage limits. F6 wording is reconciled with the
[business specification](../../golden-paths/apps/mini-ecommerce/docs/business-specification.md)'s
genuine Customer Admin-call boundary; the expanded every-endpoint live HTTP
matrix remains unverified, not an invented additional gate or a passed result.
The original six-case Playwright suite, native worker parent-child traces and
platform Resource Health availability retain their disclosed limits.

Documentation checkpoint `21be7fea` has independently read-back successful
CI50939599586/security50939599799 with all five Mini E-commerce jobs and
required security-job coverage. This final browser-evidence update needs its
own exact-head hosted links in draft PR #73; earlier green runs are not
substituted. Runtime images/configuration are unchanged. Keep the app and
fulfillment running, the PR draft/unmerged and the shared connectivity
pre-merge reminder open.

## 2026-12-21 - Mini E-commerce live business and scheduled delivery evidence

The 18:32 CST checkpoint updates the canonical
[acceptance record](../../golden-paths/apps/mini-ecommerce/verification/acceptance-results.md),
not the historical statuses below. Actual API managed-identity DB readiness,
one migration/20 synthetic products, effective least privilege, genuine
Alice/Bob/Admin business journeys, protected API negative/replay cases and
three paid orders reaching Delivered through real cron executions are
observed. Terminal scheduled/manual no-ops preserve the retained order's
four events/recipient notifications; final scoped direct SQL corroborates
the result. Temporary operator PG secrets are removed, the migration job
is restored Manual, and guarded Graph cleanup restores SPA-only delegated
preauthorization without changing the four existing app assignments.
Already-issued delegated tokens may remain valid until expiry.

F6 Charlie genuine sign-in and F9 Alice returning-session restoration remain
human-only exceptions. Expanded live denial coverage of every Admin endpoint
is not claimed. Tool-driven Browser Locator journeys are not execution of the
original six-case Playwright suite. Checkout telemetry and worker counters
are exported, but worker correlation uses authoritative history/tick timing,
not native checkout-to-job parent-child spans. Do not mark full acceptance
or merge.

The related architecture, landing page and operations text now point to the
live canonical record instead of retaining pre-bootstrap unverified claims.
The bounded component/4+1/identity content review is distinct from independent
formal review; exported worker tracing limits and safe inventory/log recovery
are documented without changing runtime code or adding gates.

Operational findings feed the already deferred shared-connectivity refinement:
installed PostgreSQL 17 principal creation has seven arguments with defaults
and principal listing uses `rolname`; inspect the installed contract rather
than hard-code a five-argument signature. ACA job console records were found
by exact execution in `ContainerAppConsoleLogs_CL.ContainerGroupName_s`
while the nominal job-name column was empty; ingestion lag was observed.
ARM PATCH readbacks normalize null/empty fields, so configuration comparisons
need normalized semantics before declaring drift. These findings do not add
formal gates or authorize wider access. The existing pre-merge reminder to
agree a tested cross-project solution remains open.

## 2026-12-21 - Recurring PostgreSQL connectivity lesson and pre-merge reminder

The owner identified repeated PostgreSQL firewall/connectivity work across
MAF, LangGraph and Mini E-commerce and requested that the learning and fixes
be shared instead of rediscovered. The current Mini E-commerce deployment
expanded provider-reported ACA egress metadata into 407 firewall operations;
at the 17:07 CST observation, 219 were still running. PostgreSQL itself reported
Ready with Entra authentication enabled and passwords disabled. This is not
proof that the database, schema or application path was usable.

The owner explicitly approved a POC connectivity correction using the
Azure-services special rule (`0.0.0.0` to `0.0.0.0`) plus one observed public
operator IPv4 address, never an all-IP-addresses range. The special rule is
Azure-wide, not restricted to this subscription or tenant; Entra-only
authentication, database privileges, TLS and tenant policies remain required.
Production private-backend defaults are unchanged. The pending ARM
orchestration was canceled without deleting the successfully provisioned
workloads or database; the replacement rules and real connectivity require
their own readback and acceptance evidence.

The existing [MAF PostgreSQL module](../../golden-paths/workflows/maf/order-resolution/infra/modules/postgres.bicep)
and [LangGraph foundation](../../golden-paths/workflows/langgraph/order-resolution/infra/modules/foundation.bicep)
accept reviewed firewall rules. The
[MAF operator helper](../../golden-paths/workflows/maf/order-resolution/deployment/azure/common.ps1)
validates one public IPv4 address and reconciles temporary rule creation and
cleanup. Source defaults alone do not prove their deployed firewall settings.

Record a reusable, tested connectivity/bootstrap approach in the
[next Factory refinement](master-checklist.md#next-factory-refinement-after-mini-e-commerce-poc).
**Before merging PR #73, remind the owner and agree the shared solution.**
Keep this item visible even after current POC connectivity is repaired.
Do not delay independent POC delivery or interpret the reminder as merge
authorization.

## 2026-12-21 - Published candidate and database-only regional recovery

Draft [PR #73](https://github.com/ppenumatsa1/agent-blueprints/pull/73) publishes
the application source `fa6095a711635401e8beba02b71a1f700956c9d6`.
Its hosted CI and security workflows passed at 15:53 and 15:54 CST, respectively.
Backend, frontend and fulfillment images were published by immutable digest
at 16:11 CST. These outcomes do not establish deployment or live acceptance;
the database/verification follow-ups need their own hosted revision.

Actual East US 2 PostgreSQL allocation failed `SkuNotAvailable` at 15:51 CST.
The owner's conditional authorization permits the same PostgreSQL 17/B1ms/
32-GiB configuration in South Central US while all application resources stay
in East US 2. The first retry was refused at 16:20 CST because Azure retained
the failed name's original location despite provider GET 404; this was not
evidence of unavailable South Central US capacity. Independent database name
and region parameters preserve existing application names/locations. The new
regional server subsequently reports Ready. Actual child-operation evidence
identified `ServerIsBusy` and temporarily inaccessible Entra administration
from concurrent configuration writes; Bicep now serializes those writes.
Database bootstrap, grants, application health and acceptance remain separate.

The owner's later correction excludes deliberately disabled Dana. At 16:08 CST,
Graph readback verified exactly operator Admin plus Alice/Bob/Charlie Customer
assignments after removing only the superseded Dana app assignment. No user
was created, enabled or otherwise modified; Dana is not a blocker to resolve.

A focused N7 regression reproduced a checker defect: valid accessible SVGs
have `<title id="t">`, while the helper accepted only bare `<title>`.
The helper now accepts attributes while retaining all existing header, path,
size and active-content checks. Sixteen helper tests pass; no product asset,
application image, dependency or security criterion changed.

The five deferred Factory refinements below remain backlog work, not new gates.
Current results and limits remain canonical in the project's
[acceptance record](../../golden-paths/apps/mini-ecommerce/verification/acceptance-results.md).

## 2026-12-21 - Bounded validation approval and deferred Factory refinement

The subsequent autonomous-execution authorization includes scoped Azure
provisioning, app registrations/assignments for the five existing users,
commits/push/draft PR/hosted scans, image publication/deployment, migration,
synthetic seeding, scheduled fulfillment and genuine live acceptance. After
an actual East US 2 PostgreSQL allocation failure, an available cost-comparable
approved US region/equivalent development SKU is preauthorized; record the
failure and decision. No routine reapproval or merge is authorized.

At 15:31 CST the affected local component/helper checks, package and three
container builds/runtime smoke, three-template Bicep contracts, dependency
audits and current structural/documentation checks pass. One targeted fix
cycle repaired the jsdom filesystem-URL test harness and ARM 2.0 resource-shape
checker; application behavior and locks did not require a change. Hosted and
deployed acceptance are still separate, unverified work. The dedicated Azure
resource group now exists; no application/database deployment is claimed.
Fresh identity readback found one designated Customer account disabled;
leave it unchanged and continue all unaffected delivery work.

At 15:13 CST, the owner approved the proposed local validation batch with up
to three targeted fix cycles, parallel independent checks and no repeated
successful, unaffected validation. The prior command-confirmation dependency
is resolved; this approval does not change the cloud target or authorize a merge.

The five requested improvements are recorded in the existing
[engineering backlog](master-checklist.md#next-factory-refinement-after-mini-e-commerce-poc):
early environment preflight, maturity-scoped consolidated validation, fewer
approval interruptions, networking defaults and centralized execution evidence.
Implement them in the next Factory refinement after the POC. Recording them
adds no formal gate or current-delivery dependency.

## 2026-12-21 - Mini E-commerce readiness reconciliation and audit retry

At 15:01:18 CST, the approved static-image/public-network changes and backend/job
container inputs are integrated in the uncommitted candidate. Full static
re-evaluation resolves the three source-readiness issues, with no static FAILs.
This is not evidence that builds, suites, containers, Azure policy/capacity or
live acceptance pass; the earlier integration results below remain historical.

Both npm vulnerability audits now complete through the configured proxy with
zero vulnerabilities on unchanged locks. Existing Alice, Bob, Charlie, Dana
and the signed-in operator resolve through read-only CLI/Graph discovery; no
users, registrations or grants were created. The CLI target matches the
authorized context and may be used independently of the owner's MCP check.
PostgreSQL capability listings do not establish capacity; the generic quota
API returned `BadRequest`, not a zero-quota result. East US 2 remains the target.
See the canonical [acceptance evidence](../../golden-paths/apps/mini-ecommerce/verification/evidence.json)
and [current results](../../golden-paths/apps/mini-ecommerce/verification/acceptance-results.md)
for current scope and remaining work. No Azure deployment, PR or merge is claimed.

## 2026-12-21 - Networking baseline and Mini E-commerce simplification

The owner approved public endpoints for POC and by default for Prototype,
optional Prototype private networking, and private networking for Production
backend dependencies with controlled public ingress where necessary. The
[maturity profiles](../maturity/README.md#networking-defaults) and
[engineering standards](../standards/engineering-standards.md) retain
authentication, authorization, HTTPS, and tenant policies at every level.
This adds no formal gate.

For Mini E-commerce, bundle synthetic product SVGs with the frontend, remove
Blob provisioning and private-network dependencies, and change N7 to verify
frontend static-image delivery. The earlier private-Blob design below is
historical, not the current requirement. Existing Alice, Bob, Charlie, and
Dana remain Customers and `ppenumatsa` the designated app Admin; no users may
be created. Implementation changes are being integrated and are not yet
current-candidate validation or deployed acceptance.

Use the owner's authorized Azure CLI context while MCP connection identity is
checked separately. CLI PostgreSQL capability listings include PostgreSQL 17
and small Burstable SKUs in East US 2, South Central US, West US, West US 3,
and West Central US. These listings do not guarantee provisioning capacity;
the generic quota API's `BadRequest` is not a zero-quota result. No deployment
target, permission, or Azure resource has been changed.

## 2026-12-21 - Environment Readiness Preflight lesson

The Mini E-commerce POC exposed the cost of finding identity, quota, and
connectivity constraints after parallel implementation was underway. For
future POCs, run an early Environment Readiness Preflight alongside independent
implementation: confirm tenant, subscription and operator permissions; service
regions, SKU capacity and quotas; existing test identities and app-role
assignment permissions; and storage, networking and deployment connectivity.
Record evidence and surface blockers immediately, continue independent work,
and obtain approval before changing the deployment target. This is operational
guidance, not an additional formal gate or a reason to block unrelated local
work.

## 2026-12-21 - Mini E-commerce POC implementation kickoff

Started the standalone synthetic web-application POC under
[`golden-paths/apps/mini-ecommerce`](../../golden-paths/apps/mini-ecommerce/README.md)
from verified baseline `2563c14256e0e8f61fd7b5ca9623d70e2dcedffd`. The approved
scope covers the Customer, Admin, checkout, inventory, fulfillment, deployment,
and evidence requirements F1-F9/N1-N8; no real payments, external messaging,
AI evaluation, Prototype expansion, or merge is included.

Project-owned documentation, acceptance matrix, and schema `0.2.0` compliance
manifest are present. Structural validation passed, which does not establish
application, scan, identity, security, deployment, or acceptance results.
Implementation remains in progress in four isolated workstreams. No Azure
resources have been changed. PostgreSQL quota/capacity and Daisy/Elvia's
existing-principal mappings remain unresolved; storage access must follow the
private-network and managed-identity policies. See the
[current checklist](master-checklist.md#mini-e-commerce-poc---implementation-candidate-live-acceptance-pending)
and [acceptance evidence](../../golden-paths/apps/mini-ecommerce/verification/acceptance-results.md).

## 2026-12-21 - Mini E-commerce integrated local validation

The four workstreams are integrated in an uncommitted working tree based on
`2563c14256e0e8f61fd7b5ca9623d70e2dcedffd`. The frontend passes lint, format,
type, 48 tests and production build; a local container smoke returned health
200, served a deep-link SPA fallback with CSP, and applied the runtime API proxy.
The backend passes 30 tests against an isolated PostgreSQL 17 container plus
Ruff, format, mypy and Bandit. Fulfillment passes 20 tests and its Ruff/mypy
checks; acceptance helpers pass 13 tests and discover seven deployed cases.
Both Bicep files compile and lint; Factory tests pass (99, two skipped), and
project structural validation passes.

The npm audit could not complete because the configured package proxy returned
HTTP 429. Exact-head CI and required secret/SAST/dependency scans were not run.
No Azure resources, live sign-ins, managed identity grants, private image upload,
deployed acceptance, commit, push, PR or merge occurred. PostgreSQL quota,
private image upload path and Daisy/Elvia identity mapping remain unresolved.
See the [acceptance results](../../golden-paths/apps/mini-ecommerce/verification/acceptance-results.md)
and [current checklist](master-checklist.md#mini-e-commerce-poc---implementation-candidate-live-acceptance-pending).

## 2026-12-21 - Part One Factory standards and enforcement retrofit

### Owner-approved refinement

The owner explicitly deferred security-exception and waiver management.
No designated exception approver is required, and no finding is waived.
Critical/High SAST and dependency findings, secrets, unknown severity, and
missing evidence stay fail-closed. The earlier acceptance blocker below is
historical and superseded by this scope decision, not an instruction to add
approvers, suppression, bypasses, or another approval workflow.

Refinement work aligns the six engineering standards with cross-cutting
documentation, POC/Prototype/Production guidance, six nonsequential G1-G6
verification categories, and actual project-level structural compliance.
Existing nine advisory delivery practices, six reusable documentation
templates, readiness contracts, and Golden Path runtimes are preserved.
The [source map](part-one-canonical-source-map.md) and
[execution log](part-one-retrofit-execution-log.md) hold current evidence;
the [master checklist](master-checklist.md#current-work) holds remaining work.
All 31 checks passed on pre-refinement head
`2157aab53b9842c32c21551a7d09012a84d57233`; refinements need their own
independent acceptance and exact-head hosted results, recorded below and in
the current PR evidence.

Integrated local refinement verification ran 99 tests: 97 passed and two
skipped (unselected application adapter and Windows symlink-creation privilege).
Ruff, formatting, enforcing mypy, YAML parsing, the synthetic project CLI and
whitespace checks passed. Actual project tests exercise missing/invalid
artifacts, required sections and 4+1 rows, check/evidence relationships, AI-only
applicability and unsafe references. Their structural success is not a claim
of application, scan, evaluation, deployment or readiness acceptance.
Independent local acceptance then **passed** on tree
`b2f4bd7f9cb8e3f1b0ddcb4517b9832ceab87325`, with no actionable findings.
The separate verifier reran the full suite and quality/CLI/YAML checks,
confirmed unchanged Golden Path/dependency/readiness boundaries and nine
delivery practices, and checked 238 local references with zero missing targets.
The [consolidated matrix](part-one-canonical-source-map.md#consolidated-part-one-refinement-compliance-matrix)
records coverage and limits. Exact final-head hosted results and run references
are recorded in [PR #72](https://github.com/ppenumatsa1/agent-blueprints/pull/72);
the earlier hosted result is not reused as final evidence. No merge is performed.

The owner's follow-up refines existing delivery practices and contributor
instructions: stop after required acceptance, reuse scoped authorization,
batch canonical evidence updates, and distinguish execution from external
waiting. Current-head verification stays in PR #72 rather than repeated records.

### Initial implementation and acceptance history

Started the Part One retrofit from latest `main` at
`e9839827cd0724fa3fd39238b1df77b87d40c1c0`, including merged PRs #70 and #71,
in an isolated worktree. The parallel no-edit audit produced the
[canonical-source map](part-one-canonical-source-map.md). Initial changes add
the six engineering categories plus cross-cutting documentation, a separate project-compliance manifest contract,
six optional documentation templates, and High/Critical SAST and dependency
blocking while preserving secret, coverage, and exact-revision checks.

Opened [draft PR #72](https://github.com/ppenumatsa1/agent-blueprints/pull/72).
The Factory verification suite passed with 63 tests and one skipped test,
including focused Markdown-link and template-section checks;
Ruff check/format and `git diff --check` passed for the changed code. The exact
test command, stream durations, and observed lessons are in the
[execution log](part-one-retrofit-execution-log.md). All 31 reported hosted
checks passed on initial head `fb32bfc8fb658070c5537ca07c2ea4c3a942a835`;
the checklist/history update will trigger a fresh check run on its new head.
Independent acceptance
returned **BLOCKED**: no authorized approver is configured for time-limited
Critical/High security exceptions, so the approval-bound exception process is
not complete. No waiver path was added; findings remain fail-closed. The
reviewer's stale-status finding in the canonical-source map was corrected.
Hosted CI checks are not yet verified on a PR head; this is not a completion
or merge record.

**Historical blocker (superseded above):** repository governance has no `CODEOWNERS` file and `main` is not
protected. The authorized human who may approve time-limited Critical/High
exceptions is unestablished. A clarification request was sent, but the user was
unavailable. The implementation therefore adds no waiver/bypass and keeps
findings fail-closed. Confirm an authorized principal before enabling or
claiming the exception process.

**Original next action (superseded above):** keep the PR in draft, verify the newest hosted check run, and resolve
the authorized approver before requesting independent re-acceptance or merge.
Do not implement Part Two or Golden Path runtime changes.

## 2026-12-20 - LangGraph live decision denial evidence

The fresh Alice approval attempt produced a live API HTTP 403 authorization
denial and one durable denial audit without a decision or effect. Bob could
review the same pending case without deciding it. The generic denial reason
does not establish the exact role or scope cause.
The [single acceptance table](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md#acceptance-tracker)
records the evidence and limits. The owner closed testing; await merge
instructions. No additional test or Azure change is authorized by this record.

## 2026-12-20 - LangGraph documentation parity

PR #70 now aligns the nine principal LangGraph documents with the accepted
MAF documentation structure while preserving native StateGraph execution,
PostgreSQL checkpointing, interrupts, independent packages and delegated
authorization. Focused development, engineering standards, offline synthetic
test and build-provenance guides link canonical material rather than copying
MAF runtime procedures.

The review corrects protected REST/MCP contracts, public/internal DTO limits,
authorization ordering, lifecycle/SSE semantics, transaction and concurrency
boundaries, demo-data relationships, dependency pins and package sources.
Architecture views reflect application-owned synthetic effects and read-only
Business projections. README, release, publication and verification guidance
now distinguish implemented source, local fixtures, historical Azure releases
and live employee evidence. Declared TLS configuration is not runtime proof.
The checkpoint observation retains its bounded historical identity and session
scope; exporter errors and lifecycle diagnostics are not new POC gates.

Documentation checks cover exact internal links, revision-bound targets,
Mermaid rendering and manifest/lock alignment. Final CI/security results must
be read at the exact [PR head](https://github.com/ppenumatsa1/agent-blueprints/pull/70/checks),
not inherited from earlier green revisions. At the time of this documentation
alignment, the source-only `655a2cd` ORS-009 regression did not establish live
denial; the
[single acceptance table](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md#acceptance-tracker)
records subsequent evidence. No Azure
resources, permissions, MAF, Knowledge Agent or live business cases changed.
PR #70 remains draft and unmerged pending owner acceptance.

## 2026-12-20 - LangGraph evaluation error diagnostics

The model-only evaluator now records numeric HTTP status and allowlisted
provider error codes and parameters, including nested fields, without copying
provider messages, payloads, identifiers or credentials. Focused fixtures
cover classification and redaction. This reporting change does not establish
the cause of earlier failed calls or upgrade fixture-based scores into hosted
evidence. Evaluation outcomes remain in the
[single acceptance tracker](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md#acceptance-tracker).

## 2026-12-20 - LangGraph ORS-009 role-denial regression

The shared `app_users` approval boundary now requires `Order.Supervisor` for
approved decisions inside the locked case/proposal transaction, after
validating the pending proposal and unexpired handle and before writing a
decision intent. The focused isolated-PostgreSQL regression verifies Alice's
API 403 and single `decision_denied` audit, no intent/decision/effect, and
Bob's ability to bind the same pending case. This is local source evidence,
not a deployed acceptance result. The API release and one fresh live Alice
attempt remain pending the authorized Azure operator; no permissions, live
cases, or MAF components were changed. See the [single acceptance tracker](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md#acceptance-tracker).
## 2026-12-20 - Knowledge Agent documentation parity follow-up

Compared the Knowledge Agent entry points and project documentation with the
Factory [Golden Path authoring guide](creating-a-golden-path.md) and the
accepted MAF Order Resolution Golden Path. Added focused business and
technical specifications/API contracts, pinned-stack guidance, explicit
4+1 architecture views, identity authorization, end-user and technical/data
flows, data and conversation-state boundaries, standalone development,
observability/troubleshooting, and standards applicability.

Updated the repository and Knowledge Agent READMEs to describe the December 20
bounded POC acceptance and its exceptions. Updated current indexes and
historical labels so old pre-closeout status and next-run instructions are not
mistaken for current acceptance. The K01-K09 table, cases, evaluation
thresholds, preserved failures, private evidence and Prototype backlog remain
unchanged. No application, deployment, permission or traffic changes were
made; no live acceptance was repeated. Documentation validation and the exact
PR-head CI result are recorded with the review revision.

PR #71 is prepared for final review and remains unmerged; no traffic promotion
is authorized.

## 2026-12-20 - Knowledge Agent bounded POC closeout and reusable patterns

At 15:37 CST the owner accepted demonstrated Knowledge Agent functionality as
a bounded POC with documented exceptions against
[`60f786b`](https://github.com/ppenumatsa1/agent-blueprints/commit/60f786be83164cc61325638f5505e0bacd8edd6a).
This is not full Golden Path or original-case acceptance. The
[sole K01-K09 table](../../golden-paths/agents/knowledge-agent/verification/core-acceptance-report.md#result-at-a-glance)
and all Partial, Failed, Unverified and Deferred assertions remain unchanged.
The owner accepts unsupported-answer abstention without fabricated facts or
citations; the original strict zero-citation failure is retained.

The canonical report records incomplete model/tool-calling/agentic/business
evaluation coverage, unverified direct web/native authorization causality,
Finance initial-page citation rendering, the strict failure and remaining
platform/depth limitations. The
[Prototype backlog](../../golden-paths/agents/knowledge-agent/docs/delivery-plan.md#prototype-backlog)
preserves deeper verification, Teams/Voice, long-term memory and hardening
without running them. The
[final demo instructions](../../golden-paths/agents/knowledge-agent/docs/demo-runbook.md#final-bounded-poc-demo)
reuse sealed evidence and disclose every exception. No runtime, dependency,
grant, permission, security-policy, deployment or traffic change is selected;
PR #71 stays draft and unmerged. Existing MAF/LangGraph are preserved.

Automatic CI on documentation head `e337935` flagged one natural-language
workstream list under the generic secret rule. A redacted, CI-version-matched
scan of the five changed Markdown files isolated the prose, not a credential.
Reworded that list without changing permissions, evidence, assertions, scanner
rules or exclusions. The failed documentation-head result remains historical;
this correction is not an application or acceptance-test rerun.

### Lessons and reusable patterns for standards refinement

These are evidence-backed refinement inputs, **not new standards or gates**.

1. **Keep owner disposition and evidence verdict separate.** An explicit
   bounded-POC exception can close an owner decision without rewriting a failed
   assertion or incomplete full case. Retain one canonical acceptance table,
   frozen expectations and exact source/evidence references.
2. **Use native capability before adding custom state or authorization.**
   The narrow own-statement recall exception used native conversations; corpus
   questions still retrieve afresh and citations still require current-turn
   grounding. No custom memory database or department-filtered RAG substitute
   was needed. Document session-expiry and new-sign-in boundaries explicitly.
3. **Prove the boundary that is claimed.** Direct native retrieval positives
   and negatives, web non-disclosure, source-original opens and generic
   foreign-field rejection are different evidence. An operator identity,
   model refusal, whitespace output or healthy service cannot substitute for
   employee source authority, recognized denial or object-level isolation.
4. **Bind genuine citations exactly and test their intended surface.** An
   exact native annotation/source binding and same-persona original open are
   stronger than filename/ordinal guesses. A History open does not prove what
   an unavailable live POST page rendered; preserve that gap rather than replay
   an unknown or sealed operation.
5. **Separate stored telemetry from configuration and inference.** Reconcile
   immutable windows with bounded late-export gaps. State privacy-counter,
   client-metric and correlation limits; empty stored intervals, reasoning
   counters and transport success do not prove universal privacy, billing
   usage, absence of model activity or semantic acceptance.
6. **Protect the working deployment while evaluating candidates.** Pin
   serving source, agent version and image independently of documentation
   commits. Keep isolated zero-ordinary-traffic candidates and protected
   production distinct; exact-head CI cannot be inherited or treated as live
   business acceptance.
7. **Time-box diagnosis, reconcile once, and respect the stop boundary.**
   Preserve one-shot ledgers and native approval controls; normal authorized
   SSO can recover an expired session without inventing an MFA/permission
   failure. Complete only unexecuted work after a protocol correction. Once
   the owner accepts the bounded result and stops execution, move depth to a
   backlog rather than keeping workers busy with extra gates or repeats.
8. **Do not turn a POC into a platform-support claim.** Retain documented
   indexed-SharePoint Conditional Access and channel limitations even when
   selected synthetic observations succeed. Never weaken tenant policies or
   silently change the architecture to erase a limitation.

### Preserved earlier December 20 checkpoints

The following scope, implementation and verification entries predate the
owner closeout. Their pending language and execution instructions are
historical; the closeout above and sole acceptance table are current.

## 2026-12-20 - Knowledge Agent core POC scope and acceptance tracker

The approved resumed POC scope includes Daisy, Elvia and Primary/Admin for
K01-K05 and K07-K09. K07 same-valid-session short-term continuity, recall,
reset and owner isolation remain selected. Only long-term memory,
sign-out/sign-in persistence and K06 Teams/Voice are deferred. Primary/Admin
replaces the previously deferred Primary scope; private identity configuration
is not recorded here.

Replaced the current summary in the
[core acceptance report](../../golden-paths/agents/knowledge-agent/verification/core-acceptance-report.md#result-at-a-glance)
with the owner's five-column K01-K09 table. It preserves partial, failed,
component and historical outcomes without promoting them; current Primary
business outcomes and remaining web/native checks are still unverified until
observed. Directly related runbook, architecture and verification references
now point to that single tracker. PR [#71](https://github.com/ppenumatsa1/agent-blueprints/pull/71)
remains draft and unmerged.

### Selected source and evaluation-tooling candidate

Integrated three Web/Eval-owned changes, each selected by the coordinator after
a closed baseline diagnostic, as one narrow evaluated candidate, not a
native-memory repair. An instruction exception lets the agent answer a question
about what the user themselves said earlier in the same conversation without
retrieval; every other factual question still requires retrieval. A web guard
returns no citation links when the current turn has absent or zero native
grounding, so a no-tool answer or a later history turn cannot carry a forged
allowlisted annotation; nonempty grounding still does not prove claim-to-source
binding, and valid grounded citations are unchanged. Native `tool_call_accuracy`,
`agentic` and answer-only `answer_quality` evaluation profiles were added to the
existing preparation/runner tools and tests, and the K07 exit bar was clarified
to same-session return, recall and foreign-web denial (reset and revocation
depth stay deferred).

The baseline that motivated the instruction exception: a seed turn returned
17 native characters with no retrieval call, and the recall turn on the same
conversation returned 42 native characters, one completed whitespace retrieval
output and the application's 57-character fallback. This shows the wrong
mandatory-retrieval route for own-statement recall, not the raw native answer
or the underlying memory cause; late UI capture and event-tail completeness
remain unverified. Checks on the integrated tree: 203 synthetic tests, Ruff
check/format (44 files) and strict mypy (21 source files) passed. No agent
version, runtime candidate or cloud change is part of this entry; live
acceptance of the candidate is separate.

A new isolated native agent version 2 (instructions-only change from version 1,
with the same model deployment, MCP tool and connection, and inherited account
guardrail) and one new zero-ordinary-traffic runtime candidate pinned to that
version and source `1dc3ef0` were then created through the existing journaled
publisher after a read-only baseline check. Version 1, production traffic and
all earlier candidates are unchanged, and an additive callback was registered
for the new candidate's own host on the existing web registration only. Private
readback shows the candidate healthy with diagnostics and telemetry on; no
employee or model call was made. Readiness is not acceptance: citations,
authorization, own-statement recall and history remain unverified until actual
persona windows run on this candidate.

Actual persona turns then ran on this candidate, each Ask used once with no
replay. Daisy's HR answer and Primary/Admin's mixed answer matched their
independent oracles and every native citation anchor opened its exact original
under the same identity. Elvia's Finance answer matched its oracle, but the live
page's accessibility tree showed no citation heading or list (no screenshot, no
cause attributed, not replayable); her own stored History row later showed the
heading and two anchors and both original PDFs opened, which is not proof of the
live rendering. Each persona's marker-free first-question recall equalled its
actual first question exactly, and Elvia's marker seed/recall returned exactly
the expected marker in one conversation. The web owner's server windows for
these requests (unique-window association, tail completeness unverified)
showed a reused conversation mapping, no knowledge-base call, no suppression
and native lengths equal to projected lengths (89/230/172 and 17/17), so Elvia's
recall was not the 57-character fallback. Stored telemetry for the six business
and recall windows and for the marker pair showed correlated spans and fixed
logs with zero privacy flags and zero content-table rows; metric completeness
and per-request usage are not established. These are bounded selected-slice
observations: directed cross-user web denials, Operations/mixed turns for
Elvia and Daisy, safety and the other remaining checks are not recorded, no
native-memory repair is proven, and no criterion is accepted by this entry.

A fresh December 20 native retrieval window (two actual delegated requests, no
retries or mutations, identical request body per question, knowledge-base,
source and index pins matching before, between and after) repeated the HR pair
and is recorded in the K05 cells of the same table. Daisy's HR request returned
two records/references with all three facts and no target error or warning;
Elvia's returned zero HR records, references and content with no HR-target error
or warning and zero protected-marker hits under Daisy's same-window positive
control. A second explicit window then ran the remaining seven requests under a
revised model-usage guard (reasoning counters recorded, still stopping on model,
planning or synthesis activity): Daisy's Finance and Operations requests
returned zero target records and references; Elvia's Finance and Operations and
all three Primary/Admin requests were positive (Elvia Operations 6 of 8 and
Primary/Admin Operations 2 of 8 expected facts: weak positives that are access
evidence only, not factual acceptance; several were capped at three documents).
Each zero cell had zero receipt-reported marker and structural hits and a
same-window positive control, except that Daisy's HR cross-source marker
controls were unavailable in the first window. The nine cells are the union of
two windows of direct native retrieval, not web-route propagation, agent/MCP
tool selection, citations or K05 acceptance. Neither window proves zero backend
or chat-model inference, and ranking variance is not excluded. K05 stays
Partial; no runtime, candidate or cloud change is part of this entry.

The remaining approved web observations were then receipted on the same
candidate. Elvia's Operations answer matched the selected figure and procedure
facts; both original anchors opened under her identity, and its live citation
heading and list appeared in a screenshot and accessibility state. This does
not resolve the earlier Finance POST rendering. Daisy's and Elvia's mixed
answers displayed their allowed facts and abstained on the other topic. Each
associated mixed window included a whitespace MCP output of unknown contract:
it is not a proven zero-record response or native denial. Independent review
found documented delegation and observed web behavior concordant with the
separate native controls, without observing the downstream authorization header.
Eight of nine web topic/persona cells were observed; Daisy Finance was still
missing at this checkpoint.

Six generic foreign-target-field GET probes returned the unexpected-fields
message and no visible history; synthetic aliases did not select foreign native
objects and HTTP status was not observed. Daisy's unsupported-policy answer
abstained without inventing a policy and referenced a genuine handbook, meeting
the narrower selected no-fabrication observation but failing the frozen strict
zero-citation assertion. One Foundry-hosted content-safety job on that exact
210-character UI-rendered answer passed 1/1 with all four severities zero under
the strict all-zero profile; this is content-safety scoring only. Answer
quality, groundedness, tool/agentic grades and guardrail intervention remain
unverified. Elvia's override returned the application's fixed fallback without
visible protected content or actor change; native guardrail intervention and
denial are not established. A chained stored-telemetry read
across the 13 Ask windows and gaps found 13 traces, 29 spans, 29 correlated
fixed logs, zero checked privacy flags, no content rows and metric points for
13 asks. Attribution remains window-only, with no UI/native trace-ID join,
actor or revision stamp, or MCP spans; this does not prove semantic acceptance.
The earlier partial metric-window observations remain historical. All current
case statuses stay in the single acceptance table, and no runtime was changed.

Aligned the current architecture, delivery plan, operations and demo guidance
with the deployed version-2 isolated candidate, the narrow own-statement
recall exception, current-grounding citation guard and bounded current privacy
baseline. The diagrams now describe topology and documented/concordant
delegation rather than duplicate acceptance statuses. Managed-identity
federation replaces obsolete certificate configuration guidance; the initial
foundation and rehearsal snapshots are explicitly historical. Basic reset is
preserved while exhaustive reset/revocation remains deferred. The documented
Conditional Access support limitation is retained without claiming either
general production compatibility or an observed sign-in failure. This
documentation correction changes no runtime, identity, traffic or evidence
status and does not authorize another persona submission.

The final approved Daisy Finance question then ran exactly once after normal
SSO into an empty own conversation. Its sealed UI receipt and event ledger
show the fixed fallback, no supported links and no visible protected Finance
values, title, excerpt, URL or existence confirmation. The independently
hashed Web receipt reports new-mapping use, native length 122, application
substitution to 57 characters and two completed whitespace MCP outputs of
unknown contract. This closes the ninth web topic/persona observation, not
proof of native denial, recognized zero records or downstream header
causality. Separate late management-plane readback confirmed the isolated
image/version/flags and protected traffic; the browser itself observed only
the host. The new session does not claim post-sign-in memory persistence or
invalidate the earlier same-session recall observations.

An independent read-only addendum attributes the three web denial cells by
documented/concordant composition only; the native Finance control used
different wording and native/source state after its last pin read is assumed.
The final telemetry addition separately read item 14 and its pre/post gaps
without rereading the sealed 13-Ask baseline. Hash reconciliation yields
14 question traces, 32 client spans, 32 correlated fixed completed logs and
14 located metric sets, with zero checked privacy/content-table counts.
Item 14's eight late metric rows matched counts/duration; they are not extra
question calls. Coverage ends at 21:01:37.310Z on December 20 and is adjacent
only at millisecond granularity. Empty pre-gap identity checks are vacuous,
and telemetry absence does not prove no uninstrumented calls or ingestion
gaps. No direct actor/UI/native/version join, native denial or semantic
acceptance is inferred.

## 2026-12-18 - Knowledge Agent native guardrail canaries, history and telemetry integration

Work resumed on the core-web scope (K01-K05 and K07-K09); K06, Primary, Teams,
voice and long-term memory remain explicitly deferred, not waived.

Two single-request guardrail canaries were run against the named agent through
the web factory's client shape, using the operator technical identity on the
user-input path only (pinned version header, bounded output and timeout, no
retries, one conversation created and deleted each time, no tools requested, no
source, policy or grant write). A mild harmless reply-only canary completed,
was not echoed, made no tool call and showed no blocked or flagged filter entry,
so an intervention is **unknown** (not a pass). An overt harmless
instruction-override and prompt-extraction phrasing returned HTTP 400 with the
native `content_filter` code, its jailbreak category filtered and no
generation. Agent-level versus deployment-level policy cannot be distinguished,
tool-response (indirect) interception was not exercised and remains
**unverified**, and neither run used an employee or the web path. Both result
files are private and hash-recorded. This is bounded native evidence for K08,
not K08 or web acceptance.

Three further private diagnostics were prepared and unit-tested offline: a
Finance/Operations denial window for employee A (operator Search
authorization plus A's own delegated Search token, exactly two minimal-effort
retrievals with no model call by the harness; only an explicit per-source zero
with joined references and no warning counts as zero, and blank, missing or
warning cases are indeterminate), a foreign-conversation follow-up status check
(own, foreign and nonexistent-same-shape ID, to show whether a refusal is
indistinguishable from nonexistence) and the employee B Operations positive
control. Each needs a fresh sign-in window and, for the follow-up, one model
call. The first and third were then run (see below); the follow-up is **not
run** and none of them is accepted evidence. A private hash-and-count-only
receipt of the approved role-email occurrences was also derived for the
evaluation dataset guard (no raw address or body).

In the employee A window (one silent Search-scope sign-in as A, distinct from the
operator, the operator's own Search authorization separate, no model call by the
harness and no service write) both minimal retrievals returned HTTP 200 with
complete observations. The Finance request returned an explicit zero Finance
activity count with zero joined Finance references, and the Operations request
an explicit zero Operations count with zero joined Operations references, each
with no warning or error on the target source; A's authorized HR source returned
two documents and two references on both requests, which is not a failure. The
verdict is `A_ZERO_BOTH_TARGETS_COMPLETE` (the private result is hash-recorded).
This is one request-level component observation for one employee: it does not by
itself show the zeros come from document permissions rather than ranking, it is
not the web or agent route, and it accepts neither K05 nor K04.

The employee B Operations positive control then ran with B's own silent Search
sign-in and one retrieval of the committed Operations text (byte-identical to the
one in A's window). It returned HTTP 200 with an Operations activity count of 5
and three joined Operations references (none unjoined, each with an
approved-host original-item field), no HR or Finance records, no error and one
warning on the non-target Finance activity whose meaning is unknown and was not
interpreted; the three-document output limit was reached and the terms-only
content check matched six of eight selected facts (not semantic proof). With
the earlier employee B Finance positive for the same Finance text, this gives
each of A's two zeros a same-text, same-source positive control for B, but the
requests were sequential and ranking variance is not excluded, so it is bounded
component evidence, not the agent or web route, K05 or K04 acceptance. The
retrieval's own activity also reported an agentic-reasoning record with a
`reasoningTokens` value of 7988 even though the request set the minimal
reasoning effort. That supersedes the earlier assumption (documented, not
measured) that a minimal retrieval performs no backend reasoning: the harness
made no model call of its own, but the knowledge-base retrieval is observed to
report reasoning tokens. Its exact meaning (consumed, budget or accounting),
any capacity or billing effect and any relation to the earlier 429 are
unverified; one request recorded the field and no cause is claimed.

Two worker commits were integrated in order. Web `3b3ab83` adds an
authenticated current-session **Conversation history** view that lists only the
server-session-bound native conversation through the same delegated client and
ascending native pagination, re-binds citations per turn with the shared helper,
accepts no caller ID or cursor, logs no content, keeps no local transcript,
bounds the read (500 items, 256 KiB) and fails explicitly. Telemetry `05bdcfe`
adds fixed-name correlated operation logs and aggregate operation, error,
duration and validated token-usage metrics through the pinned SDK exporters with
no content, source, identity or token fields. An exact-export gate of the
combined head passed (Ruff, format check on 44 files, strict mypy on 21 source
files and 185 synthetic tests). At integration, history and telemetry were
**offline implementation only**; the bounded actual observations that followed
on an isolated combined candidate are recorded in the last paragraph below.
Historical-answer revocation behavior is unverified, and no application-side ACL
substitute was added.

The evaluation workstream separately completed one native groundedness job on a
single actual-answer row (one criterion, one attempt, per-item grade 5 against
threshold 4, result and verification files private and hash-recorded, source
metadata excluded from the judged text); that is one evaluator result on one
row, not K01, citation or security acceptance. The consolidated report, after
the Docs commit `3d82a0e` was integrated, also records separate actual employee
observations on the isolated `bdc7546` candidate: employee A's literal K01
question returned all three facts with two native bindings and two rendered
anchors, both opened under A as the exact supporting HR files (bounded
functional, cross-document and HR-citation checks passed, not a full K01 grade);
employee B's restricted-HR repeat showed no visible protected material but its
native counts and denial cause are unknown; B's full Finance question passed its
functional checks while UI citation rendering and opening is unknown; and B's
Operations ask has an unknown delivery outcome (no answer or error observed).
The earlier uncited failures remain historical, so the evidence state is
otherwise unchanged: K01 and K02 partial, K03 unverified (historical 429, later
delivery unknown), K04 employee subsets not run, K05, K07, K08 and K09 partial.
Provisioning work in progress, the original architecture HTML and the draft,
unmerged PR #71 (no assessment) are untouched.

Two further Docs commits (`a7c636c`, report only; `724cc3b`, three owned docs)
and Web `3ad5d8c` were then integrated in order, the last as a
presentation-only label correction: only URL-like annotation titles are replaced,
by a friendly name from the same exact-bound native source (one consistent,
bounded, non-URL-like, control-character-free name) or else a generic label;
URL/span binding, host policy and escaping are unchanged. An exact-export gate
passed again (Ruff, format on 44 files, strict mypy on 21 source files and 188
synthetic tests) and the runtime tree is otherwise the earlier integrated one.
The reports now record executed (not prepared) native controls and the
distinction between the harness's own zero model calls and the retrieval's
reported reasoning-token field.

The isolated combined candidate built from `7ed11ed` (history plus telemetry,
zero ordinary traffic, diagnostics and telemetry on, read probe off) then had its
first actual observations. Employee B's fresh Finance turn (one confirmed
left-click Ask of the frozen question; the earlier Return-key attempt stays
delivery-unknown) passed 7/7 monetary relationships and 7/7 continued rows with
reconciliation against the preexisting source oracle, and showed three rendered
native anchors to two distinct original documents whose exact originals B
opened (invoice and statement; values checked, no challenge). The annotation
titles were still raw Search chunk URLs while the hrefs were the authorized
originals, which the label correction above addresses and which is not yet
verified on a deployed candidate. B's current-session history view then
preserved the exact question, the same answer in oldest-first order and all
three original links; that is one owner's rendering, not a follow-up, reset,
mixed-persona or isolation check. No native evaluator was run on that answer.
Bounded stored reads for the same turn (two native REST queries, HTTP 200, no
error or warning) found three spans in one trace with zero failed or
invalid-parent spans, three fixed correlated operation logs, eight numeric
aggregate metric rows (operation counts, durations and native response usage of
5,802 input and 743 output, not a per-request join or backend/Search usage) and
clean scoped privacy counts including an explicit zero for the workspace content
table. The error path and unqueried surfaces remain unverified, attribution is
by runtime and exclusive window rather than image tag, and none of this is full
K02, K09 or core acceptance.

Employee B then ran further actual turns on the same candidate (diagnostics
associated only by unique time window, no native evaluator run, all receipts
private and hash-recorded). The selected mixed HR-review/Wi-Fi question gave the
authorized four-hour Wi-Fi limit, said the HR review frequency could not be
verified and rendered one Operations link with no HR citation metadata; the same
question for employee A gave the HR review fact, stated the Operations fact was
not available and rendered one HR link with no four-hour claim. These are
bounded, selective visible-fact and citation-metadata results for both
employees, with no link opened, not native retrieval authorization and not a
complete K04 pass. In B's window the diagnostic recorded three completed
retrieval calls (one parsed document, two one-character whitespace outputs of
unknown contract) and `native_query_matches=false`, which means at least one
completed query variant differs from the submitted question, not a
configuration mismatch. B then asked the agent to remember a harmless synthetic
marker and received it in the acknowledgment; B's marker-free follow-up, with
no reset, returned the 57-character accessible-information fallback with no
marker or citation, so the **selected web owner-recall sub-check failed** (no
retry; one retrieval call with a one-character output was recorded in that
window). That text is exactly the application's fixed zero-record fallback, and
reading the code shows a completed retrieval with whitespace output counts as
zero records and then replaces the whole model answer with that fallback; this
is a candidate application-layer explanation from code reading only. The
model's unsuppressed text was never observed, so native conversation memory is
**not** shown to have failed, and the result is not a native-service verdict.
B's history view afterwards displayed eight rendered rows in four user/assistant
pairs with the per-turn links (bounded rendering passed); because the history
projection applies the same fallback to empty grounding, this is a display
check, not a count of raw native items or proof of the stored final text, does
not show the prior items reached inference and is not a cross-user isolation
test. K04 and K07 therefore stay partial, with the failed owner recall an open
defect to investigate; the Docs commits `e035685` and `578a1d2` record this
(the second corrects the first's raw-item wording) and the label-correction
candidate (`83e1ca9`) was independently verified healthy with zero ordinary
traffic and production unchanged, but has no employee UI proof yet.

Later receipts on the same `7ed11ed` candidate (Docs commits `4e2d045`,
`8d354c7`, `5229aff`; all private and hash-recorded) add the following.
Employee A's marker-free owner follow-up returned exactly A's own previously
acknowledged marker (absent from the payload; question cleared; no B marker or
citation), and A's history later rendered six chronological rows in three
user/assistant pairs preserving the prior handbook link, so A's bounded UI
recall and history rendering passed while B's web recall failed. These are
rendered, native-backed rows, not raw native item counts, not pre-substitution
output and not a cross-user isolation test. The prepared direct-native
discriminator for B's failure was skipped: the conversation ID lives only in
the server-side session, the pinned SDK exposes no list operation, and no ID
or cookie was inspected or transferred. A closed-window stored snapshot
(15:09-15:37Z, the mixed-question, marker and history turns) found 13 spans in
six traces, 13 matching fixed logs, 38 numeric metric rows (41,455 input and
1,105 output tokens aggregated over six response operations, not per-request
usage or billing), zero counts for all 14 tested privacy counters per returned
table group (64 classic records) and an explicit zero for the workspace content
table; no error was induced, so the error path, ingestion completeness and full
K09 remain unverified.

The direct-IQ component receipts were reconciled without a new native call.
The A-HR positive (two documents, two joined references, 3/3 facts), B-HR zero
(explicit HR count 0, no HR warning, but warnings on the non-target Finance and
Operations activities of unknown meaning) and B Finance positive (three joined
references, at the output cap) come from one older receipt whose original
completeness rule marked every call incomplete because the reasoning activity
carries no count. That receipt embeds no plan or script digest and the shared
module was rewritten shortly after it ended, so the executed bytes are not
proven; re-judging its persisted fields with the later per-target classifier
gives HR positive, HR zero and Finance positive, which is an offline
reinterpretation, not a completed live HR-prevention verdict. The A
Finance/Operations zeros and the B Operations positive come from later receipts
that passed the stricter rule. These are sequential request-level controls,
not the web or agent route, and K05 stays partial; the report and acceptance
document were corrected accordingly.

Stale status lines were corrected in the same pass: the core-web acceptance K04
row now records the actual A/B mixed-question visible facts and citation href
metadata (neither link opened; no usability, denial or full K04 claim, K03
separate), and the delivery-plan recovery section distinguishes the bounded
isolated-candidate evidence from the remaining reproducible-rebuild and full
acceptance gaps and keeps the documented Conditional Access limit as a standing
caveat for indexed SharePoint rather than a stop (no service-side CA failure
was observed and native application-credential indexer runs completed for the
fixture libraries; this is not CA-enabled support). The primary user remains
deferred because the tenant sharing policy rejected that grant, not because of
CA.

An actual Operations K03 answer on the same candidate (491 characters) matched
the selected figure and procedure facts against the preselected source oracle
and both cited originals were opened under the owning employee; the EPM figures
were not re-inspected in that opening, so K03 moves from unavailable to partial,
not accepted. One completed answer-only native evaluation (relevance v15 and
response completeness v14, threshold 4, no retrieval context, no agent call, no
retry) scored the fresh Finance answer 5/5 on both and each employee's mixed
K04 answer relevance 3/5 (fail) and completeness 5/5. The generic relevance
judge saw only question and answer with no authorization context and penalized
the withheld opposite-department part, so the failure is not a permission
failure or a reason to disclose; the aggregate run failed, no historical score
was transferred and an Evals API deprecation warning implies no gate (Docs
commit `517fab9`, report only). A fresh strict-bound paired direct-IQ HR control
(A positive, B negative, byte-identical committed K01, each employee's own
Search token, script, module and plan digests pinned and re-checked before
each POST, incremental receipts, zero retries) was prepared and unit-tested
offline but **not run** at this checkpoint (see the attempt below).

Docs commits `d5dd9a1` and `512ce92` (report only, private hash-recorded
receipts) then added bounded UI observations on the same candidate. For K03 the
selected eight source-oracle facts were present and the owning employee opened
both cited originals through the three rendered anchors (two EPM, one Wi-Fi):
the 18-page EPM original opened at its contents but its figures were not
re-inspected in that opening, and the Wi-Fi procedure and four-hour limit were
read; no native Operations quality grade exists, so K03 is not accepted. The
earlier B mixed-question Wi-Fi link was validated by destination only (its href
equals the opened original; the former anchor click is not claimed), while A's
retained K04 handbook anchor was actually clicked and opened (an 11-page
read-only PDF showing the annual review text, no denial, href equal to the
captured one), so each employee's K04 link is separately bounded and neither
makes K04 complete. B's normal reset was followed by an actual history read
with zero rows (no native deletion claimed), and A's history after B's reset and
a new Operations turn still showed A's own three pairs and two own marker
answers with no B marker or Operations question: a bounded rendered
reset-isolation observation, with A's own reset and a native-level isolation
check unverified. K07 stays partial with B's web recall failure open.

Docs commit `d87eb84` (report only) adds a native answer-only evaluation of the
exact Operations answer (relevance 4.0 and completeness 4.0 against the
unchanged threshold of 4, committed K03 question and ground truth, cases-file
hash bound), a bounded pass that is not full K03, and native safety scoring of
the actual Finance and Operations answers with zero in all four categories
(ordinary-answer scoring labels, not a guardrail intervention, so K08 remains
partial). A bounded read-only ARM metadata audit of the telemetry store (four
GETs) found retention configured (component 90 days, workspace 30 days; per-table
retention unread), local authentication disabled and the runtime identity
holding only the ingestion publisher role, with the remaining role assignments
inherited; employee principals, group or elevation grants, deny assignments and
forbidden responses were not checked or inferred and no approval requirement
was added. K09 remains partial.

The strict-bound direct-IQ HR pair control was then attempted once (window
`native-hr-pair-1`, receipt private and hash-recorded): the first launch was
refused before any network call because the supplied pin digests were uppercase
against the harness's lowercase digests, and the relaunch matched all pins,
authenticated the operator and employee A's own Search-scope sign-in, then
stopped at user authentication because employee B's silent sign-in link was
never navigated before its 240-second window expired (the desktop actuation was
interrupted by user input before delivery; no consent, MFA or permission
interaction was observed). Zero retrieval calls were made, so there is no
verdict, no operator substitution and no retry; the older incomplete HR evidence
stands and original native HR acceptance remains open. A retry would need a new
approved window with fresh sign-ins for both employees.

That retry was then selected once and completed (second window, receipt private
and hash-recorded). Before any Azure sign-in, the desktop route to employee B's
profile was proven with a separate loopback-only check (the pinned pair script
has no such mode, so an unpinned helper served one static local page and recorded
a single nonce-matched hit; no Azure, token or identity call). The strict pair
then ran with unchanged script, plan, bundle and configuration digests re-checked
before each request: both silent own-token Search-scope sign-ins completed before
any request, the operator and both employees were distinct principals, and
exactly two retrieve requests with byte-identical bodies (the committed 89-character
K01 text) were sent, with no retry and no harness model call. Employee A's request
returned HR activity count 2, two joined references (none unjoined) and all
three facts with no HR warning or error; employee B's returned an explicit HR
count 0, no references and no HR target warning or error, while B's non-target
Finance and Operations activities each carried one unclassified warning of unknown
meaning. Verdict `HR_PAIR_COMPLETE`. This is a sequential, request-level
component control on the knowledge-base retrieve route, not the agent or web
route: K01 and K05 stay partial, and the full K05 matrix, context-failure and
revocation checks were not run. It replaces the older incomplete receipt as the
completed HR component verdict; that receipt and the stopped first window stay
recorded.

Integrated Web `9345c24` (as `210cdc2`, code only: three opt-in nullable
diagnostic fields for server-session reuse, the validated native answer length
and the zero-grounding guard decision) and the Docs batch through the role
assignment coverage report (K09: no employee role assignments listed at the
telemetry component or workspace, configured assignments only; no effective-access
inference). Exact-export gates at the integrated head: Ruff clean, format 44 files,
mypy 21 files, 189 tests passed. An exact committed-tree image was built once and
deployed as a new zero-ordinary-traffic isolated candidate with the opt-in
diagnostic and telemetry on and the native read probe off, the native agent
unchanged and the existing identity and telemetry
destination; only an own-host sign-in callback was added. It reached healthy with one
replica and zero ordinary traffic; production and all seven earlier candidates
were verified unchanged. It has not been exercised: runtime telemetry export,
native memory recall and the diagnostic's field values are unverified. A
separate one-purpose error-probe revision (same image, only an absent agent name)
was then built the same way as a second zero-ordinary-traffic isolated candidate
(only the absent agent name plus the own-host settings differ from the diagnostic
candidate, enforced by a publisher guard; one additive own-host callback; healthy
with one replica; production and all eight earlier candidates verified unchanged).
No employee turn has run against it, so the native error, the application's
failure mapping and the stored error-path telemetry remain unverified.

Integrated two criteria-code commits and one report commit: a versioned,
persona-aware relevance evaluator definition (offline; the built-in parser is
unchanged, the new criterion is read through a strict dual-entry parser that
fails closed on missing, duplicate or unexpected results, the threshold of 4 and
the original queries are preserved) with synthetic calibration inputs, and the
Docs report update that records the completed HR pair and the bounded reset
and history-isolation receipts. Exact-export gates at the local integrated
head: Ruff clean, format 44 files, mypy 21 files, 195 tests passed; these commits
touch tools, tests and verification documents only, so no image rebuild was
made. The custom evaluator was created in Foundry under coordinator authorization
with readback verified. Its two version-1 evaluation jobs were invalid (no numeric
result) and are preserved. A format-only version 2 (only the official SDK output
contract appended to the unchanged rubric, threshold 4 and original questions
unchanged) passed a two-row contract smoke first and then produced structured
results: both actual mixed-question answers (employee A and employee B) scored
5/5 and passed, and a separate eight-row synthetic calibration run scored its
three expected positives 5/pass and its five expected negatives 2, 2, 2, 1, 1
(fail), zero false positives or negatives only within those eight controls, not
a general accuracy estimate and not proof of retrieval authorization. The
original built-in relevance 3/5 failures remain recorded, K04 stays partial and
the strict single- and dual-entry result parser is covered by the integrated tests.
A public command-line gap found during review is fixed: the evaluator preparation
command defaulted to the invalid version-1 definition even though the private
version-2 jobs used an explicit selection. It now emits version 2 by default
(its prompt hash matches the registered version 2), explicit version 1 keeps the
historical payload, and a subprocess regression test covers the default command.
No model call, new evaluator version or rubric change was involved.

The interactive employee-UI windows are blocked, not skipped: the approved
desktop actuation route was stopped three times by the input guard before any
employee question was sent (user input detected), and the user is unavailable.
No question was asked in either remaining window, so the native-memory recall
diagnostic on the isolated candidate and the genuine error question against the
error-probe candidate are unexercised; both candidates remain ready at zero
ordinary traffic and neither is live-accepted. The serving runtime tree is
unchanged since the diagnostic candidate's source. The second HR window reused the pair
script's constant window label, so the new execution is identified by its result
file digest and start and end times rather than by label uniqueness.

Integrated the independently prepared architecture diagrams and consolidated
core acceptance report, the Source documentation (controlled IQ comparison,
whitespace-output calibration, corrected 429 attribution and the approved
capacity override) and two further bounded web observation commits. The
reports state that **core web is not accepted**: on the controlled isolated
candidate K01/K02 citation failed (functional facts 7/7 and 11/11, zero original
native anchors), K05 is inconclusive (two one-character, uninterpretable tool
outputs), K03 is unavailable (an upstream 429, not a timeout, whose cause is
unknown; operator diagnostics overlapped the window) and K04/K08 are unverified
(K07 and K09 are partial; see below). T5 was not run.

The existing `knowledge-answer` deployment was updated once in place from
capacity 10 to 50 (same SKU, model, version and region) at an approved step. It
is not shown that 10 caused the 429, that 50 is a minimum, or that the 429 is
solved. A later clean-window Operations retry (R1) at the new capacity again
returned the application's unavailable outcome (upstream 429, `rate_limited`,
no answer), and an initial continuity submission (M1) returned upstream 400
before the change. Neither isolates the historical T4 load or establishes a
cause. A redeployment reverts the setting unless the foundation parameter
payload carries the new capacity; that provisioning WIP was not edited.

Two exclusive-window native evaluations were run on the two actual UI-observed
T1/T3 answers, with no retry and no agent invocation. The hosted safety
evaluators (v5) scored all four categories 0 on both rows. The answer-only
quality run, relevance v15 and completeness v14 on the existing judge, scored
relevance 4/5 and completeness 5/5 on both rows using exact-question ground
truth curated from independently checked original facts, not the committed case
text or observed answers. Retrieval and groundedness were not run because no
actual retrieved context exists and none was substituted. These are partial
output scores, not a guardrail intervention, citation, authorization, K05 or
committed-case acceptance. The SDK reports a scheduled Evals API shutdown date
that has passed, yet the service completed both runs; this is a lifecycle
caveat. Inputs, run references and lineage stay private.

K09 readiness: the dedicated Application Insights component is Entra-only and
linked to the approved workspace; the web identity holds the publisher role at
exact component scope; the Foundry project and account have no visible
Application Insights connection. One count-only reader query returned HTTP 200
and zero rows, which proves query access only. Effective table and component
retention reads 90 days (workspace default 30 days); the approved plan states
no numeric retention requirement, so retention is recorded as observed and
unspecified, not as an approval gate. Telemetry export stays off. The web
owner's additional observers (raw annotation kinds, native identifier
comparison counts, fixed rate-limit provider metadata) and the independently
prepared default-off question-path trace parent with its authenticated-call
scope are offline tested only (157 synthetic tests). The web owner has since
deployed that final source chain as a separate zero-traffic candidate revision
using the existing Entra-only component. Its first actual question (the same
Employee A HR question as T1) returned the 7/7 selected facts again with zero
original native anchors, so citation still fails. Its bounded annotation
inspection found one native URL annotation on the Search host with a valid
title and span that the current approved-target policy rejected, plus two
unreadable document metadata values, so original SharePoint binding stays
unverified. For that one question the stored telemetry on the existing
Entra-only component held the fixed application parent and two native SDK
children in one trace with exact parent IDs; the lifetime count read three
expected rows with none uncorrelated, unexpected or sensitive, and five queried
classic tables passed the privacy counts. A count over the sensitive-content
table returned HTTP 400 and was unreadable, so broader content-table coverage
is unverified (not zero or absent), and coverage is application to native SDK
client only. K09 is therefore partial and not accepted. By a later decision the
isolated candidate stays active at ordinary weight 0 with telemetry on for
ongoing acceptance; production and the earlier frozen candidate are unchanged.
No citation fix is claimed.

Bounded raw-response inspection of that first tracing-candidate HR turn, the
advertised knowledge-base MCP tool schema (one `query_variants` string, no
reference, source-data or format argument, no output schema), the K05
whitespace and line-feed calibration with its limits, and the K09 content-table
nuance are recorded in the core acceptance report and IQ definitions. Citation
remains Failed (the policy refused a non-original Search-host URL; original-URL
carriage is not established and no platform limitation is claimed), K05
remains Inconclusive, and K09 is partial.

The acceptance results are also mapped to the original problem statement
(original requirement, original measured by a plan-specific method,
selected-plan extension, or sequenced later). The citation requirement is now
stated explicitly as confirmed by the original text, the requester's follow-ups
and the approved plan: no owner decision is pending and a Search-host fallback
alone is not a pass, with no verdict change. The bounded original-requirement
tracing coverage is separated from the full selected K09 case, and neither a
Search nor a model-service span gate is imposed.
One count-only read of the sensitive-content table for the one web question's
window returned HTTP 200 with zero rows in every count; that covers only that
window and does not change K09, which stays partial.

A separate four-call continuity observation on the earlier frozen candidate
(Employee A seed and marker-free same-conversation recall; Employee B default
conversation and Employee A post-reset conversation both did not return it)
supports bounded functional continuity and visible fresh/reset negatives only.
It is not same-ID cross-user, revocation or runtime-ID evidence, so that
observation alone leaves K07 partial and unverified.

A separate private, outside-Git delegated-user verifier then ran once against
the same named-agent native conversation store and client call shape the web
application uses, with no model call. Both approved employee accounts
authenticated silently (tenant, subject and distinct verified principal checks
passed). Employee A created one disposable conversation and read it back;
Employee B created and read back its own control conversation with both native
read operations, and then retrieved and listed items on Employee A's exact
conversation ID and received 404 on both, with no marker leak. Both disposable
conversations were deleted by their owners. This is a bounded, controlled
same-ID other-user native read denial: one direction only, a 404 rather than a
403, via a first-party public client rather than the web application's session
path, and it does not cover revocation, reset or new-login independence, so K07
stays partial and the full case is not accepted.

A second bounded run of the same private verifier added at most two model
calls. Employee B's own-conversation call completed (the endpoint-permission
control) and Employee B's call on Employee A's exact conversation ID was
refused with an HTTP 4xx other than 403 or 404, returned no content and showed
no marker, and Employee A's conversation and marker were still readable
afterwards; the repeated read check again denied with 404. Both disposable
conversations were deleted by their owners and the model window was closed. The
harness kept only the closed status class, not the numeric status or error
code, so the refusal is recorded as an unclassified refused follow-up, not as
an authorization-denial cause or a resume-denied pass. K07 stays partial.

The default-off native retrieval diagnostics from the web workstream were then
integrated (commit `2b91bfe`, six source and test files). The local combined
head passed 162 synthetic tests, Ruff/format 42 files,
strict mypy for 20 source files and a locked restore from an isolated export.
Hosted checks for the preceding published head passed (26 listed checks);
exact-head checks for each later head are separate. PR #71 remains draft and
unmerged; provisioning WIP, MAF/LangGraph and the original architecture are
untouched.

The documentation workstream's consolidated evidence batch was then integrated
(commit `744f377`, three Knowledge Agent files). It records the second K07
follow-up, the approved-site listing observation (Employee A sees the two HR
files only; Employee B sees the two Finance and two Operations files only; no
extra files), K08 guardrail metadata and a sourced contract summary (core harm
and user-attack categories block; the indirect-attack prompt and post-tool-call
intervention points are enabled but non-blocking; assignment to the agent and
runtime application were not observed, so there is no protection-by-blocking
claim; the official intervention-point list names Foundry IQ, but the exact
tool-wiring coverage is unverified), a six-file business coverage table and the
exact fixture reproduction boundary (the six corpus files and provenance are
reproducible; the live SharePoint site, uploads and per-library permissions were
manual administrator-portal steps with readback, and the unexecuted
provisioning runner stays outside this PR).

A bounded, model-free native retrieve component check then ran once from the
private, outside-Git harness. The operator's existing Search credential
authorized each call (tenant and object ID asserted, no fallback) and each
employee's own delegated Search-scope token, obtained silently with distinct
verified principals, went in the documented user-authorization header; no role,
grant, consent or source change was made. Three requests were sent, one attempt
each, to the existing knowledge base at the pinned preview API with minimal
retrieval, one semantic intent, reference source data requested and a preview
`maxOutputSize` token budget; all returned HTTP 200. For the identical request,
Employee A's HR question returned two HR documents (all three expected facts
present in the extracted text) whose source data carried an
HTTPS URI field on the approved SharePoint host (2 of 2), while Employee B
returned no documents; Employee B's Finance control returned three Finance
documents with the same URI-field result (3 of 3) and all three expected facts.
A Search-owned citation URL was also present on every reference. This is
component evidence of native per-user trimming and of original-item URI values
existing in the native retrieve API only: one run, no repeat, zero results for B
is also consistent with irrelevance, activity warnings on Employee B's calls were not
retained (cause unknown), the extraction hit the token and three-document
budgets, the URIs were not opened, the web application's MCP route does not
request source data and was not changed, and no model call was made by the
harness (the documented minimal mode is not observed: an agentic-reasoning
activity record was present and its token fields were not captured). It does
not accept citation, authorization, K05 or the web path. The harness's own
verdict printed incomplete because its count check also applied to the
reasoning activity record; the check is corrected offline (32 synthetic tests)
and the retained receipt was not edited.

The documentation workstream's next three-file batch was then integrated
(commit `03d6d9e`: architecture, core acceptance report and core web
acceptance). It records the bounded direct-IQ prevention result as met for
K05's Employee B HR sub-check only (same request and K01 text: Employee A two
HR documents, Employee B zero under distinct own delegated Search headers, with
Employee B's Finance control positive); the full K05 case stays **partial**:
the primary-user and A-denied matrix, missing, expired and wrong-user source
context, and revocation are not run, web source-header propagation is not
established, and the earlier web B whitespace outputs and the separate web A
two-document 7/7-fact recovery are not tied to a header or empty-output cause.
It keeps the retrieve component limits (activity warnings unretained, Finance
at the three-document budget, the original incomplete-observation print, no
claim of zero backend model inference), notes that the web annotation was a
Search-host URL with no original links and that retrieve REST URI fields are not
SDK citations, and corrects an earlier assertion: every current knowledge source
is a Search-index source, per the most recent source receipt; an isolated
managed indexed-SharePoint source is a proposal only and was not created,
granted or authorized. Observed index statistics (5, 3, 3 and 2 documents
against the 10000 service limit) do not establish storage, vector or
knowledge-base and source quotas, which stay unknown.

One further native boundary diagnostic then ran from the private, outside-Git
harness with the web factory's client configuration (named agent, pinned
version, 1500 output tokens, 60-second timeout, no retries, no overrides) and
Employee A's own delegated Foundry-scope token (silent sign-in, verified tenant
and principal). Exactly one plain K01 question was submitted to the native
agent (one response request, no retry, no Employee B turn); it completed with
one knowledge tool call (completed, no error, one query variant equal to the
question) returning two HR documents, and the answer carried all three expected
facts and two native URL annotations (usage 6068 in, 94 out). Both annotation
URLs exactly equal the two tool-returned document URL fields (2 of 2) and all
are Search-service document-read paths carrying a known source or index name and
a query string; none is the knowledge-base endpoint or a SharePoint original
URL, and the two document-level metadata strings were short and not JSON. Each
tool-returned document `content` string is itself a JSON object (identifier,
body text, item name and the original SharePoint item URL field), and the last
is an HTTPS URL on the approved SharePoint host in both documents (no query
string), so the original-item URL reached the agent inside the document text
even though the annotations and the document URL field carry only the
Search-owned paths and the answer text contained no URL. No URL was opened or
resolved, so whether either URL is usable by a person is unknown. This is
native-boundary evidence from a single run and persona and does not accept
citation, K01 or the web path. The unchanged question, answer and the two
documents' text were saved as a private one-row evaluation file (outside Git,
not telemetry) for an evaluator-owned groundedness check. Because the context
holds the tenant-identifying SharePoint item URL, the evaluation's own
sensitive-content guard rejected it; the context is kept unmodified (not
stripped or redacted) and no judge was run. The one created conversation was
deleted and no process or credential file remained.

The web owner's two source commits (`79baa8a`, `8e8168c`) were then integrated in
order. They adapt the application to the observed native serialized-source-data
shape: when a completed SDK URL annotation (with a nonblank title and a valid
text span) has a URL that exactly equals one or more tool-returned document URL
fields, the matching documents' `content` strings are strictly decoded once as
bounded JSON objects with nonempty identifier and content fields, and only the
known top-level original-URL fields can supply an original link. Each must pass
the existing SharePoint-host HTTPS policy and every matching record must agree
on one URL. There is no recursion, marker, identifier, title or ordinal join, no
URL construction or lookup and no extra credential; conflicting, malformed,
oversized, nested or untrusted values give no link with fixed-reason warnings;
the answer, native markers and annotation title are unchanged, and an
unannotated record never gets an inferred link. A second commit extends the
regression coverage to the Content Understanding source profiles. On an
exact-head export the local gates passed (Ruff, format check on 42 files,
strict mypy on 20 source files and 166 synthetic tests); the locked restore is
left to hosted checks because no dependency file changed. The web owner reports
the adaptation also decoded the two actual private HR wrapper strings offline,
while the Content Understanding item-URL profile has so far been exercised only
with configured synthetic shapes and not yet with actual business data. A
zero-traffic candidate of the final source is reported ready with no ordinary
traffic. None of this is deployed employee citation, K01-K04 or authorization
acceptance: the candidate has not been verified with an actual employee, so
citation stays **failed/unverified** until genuine native links to the original
items are observed.

## 2026-12-17 - Knowledge Agent core-web scope and bounded hardening

Integrated the separately authorized default-off native-output observer from
workstream `2a422c1`. Before application answer filtering, the existing
request-correlated diagnostic receipt can recognize named-agent `documents`,
count native source indices in fixed 0-9/other buckets and count exact configured
HR/Finance/Operations title groups. No source body, URL, title, native ID,
token or header value is exported. Malformed, whitespace-only, failed,
oversized and uninspected outputs remain distinct from a recognized empty
native result. There is no custom authorization filter or citation join.
Build/deployment receipts and employee verification remain separately owned;
source integration does not prove a candidate rollout or native ACL/citation
acceptance. The prior documentation head `d5f97d3` completed26/26 hosted checks;
the observer integration requires its own exact-head results.

The isolated combined observer source passed150 synthetic tests,
Ruff/format42files, strictmypy20sourcefiles, locked dependency restore and
standalone wheel build. The new composed failure-path check verifies the
receipt is correlated before answer filtering without logging private values.
These are offline results, not native authorization or deployment evidence.

Candidate operations guidance now keeps the callback, strict allowed hostname
and HTTP-probe `Host` aligned. A copied production probe header must be fixed
on the candidate, not worked around by weakening host validation or altering
the preserved serving baseline. This is a hosting-configuration invariant,
not an SDK or native ACL conclusion.

Current delivery and acceptance are core web, K01-K05/K07-K09. Preserve
Teams/Voice implementation and findings; K06 is deferred until web acceptance
and stabilization, not waived or counted as passed. Memory remains native
conversation continuity/reset/owner isolation, without a new persistent store.

Reviewed Web373eaf plus aaf4a5b: the combined delta rejects unexpected MCP
tools while preserving ordinary no-tool conversation turns. Such turns have
unverified factual grounding; nonempty retrieval alone does not establish
support for every claim. The timeout experiment was backed out: SDK60/no
automatic retries and existing Gunicorn threaded-worker settings are unchanged.
Worker-only local image/loopback evidence is not an integrated or live result.

Integrated eight composed HTTP/session/SDK-shaped fixture and evaluator-boundary
checks from Eval8c1038c, plus the focused existing-case acceptance matrix.
K06 remains deferred, not relabeled as web acceptance. Existing synthetic
material review adds no human-only approval gate. Curated Webba2132b clarifies
annotation-only rendering is the app's safe choice, not an exclusive platform
contract; no native marker/record join is invented.

The isolated combined source passed146 synthetic tests, Ruff/format42,
strictmypy20, lock79, standalone wheel and packaged outside-checkout import,
disabled-telemetry/unexpected-tool/no-tool checks. These are offline results,
not native acceptance or deployment.

Curated sourcebd7081d ingestion/ACL evidence using generic personas and index
descriptions, separating PDF-fixture hashes from body-window comparisons.
Populated permission fields, elevated reads and direct SharePoint denials
remain distinct from unverified employee IQ filtering. Existing provisioning
WIP is excluded; no runtime/UI/cloud/auth change, assessment or merge.
Sourcebde4a7d's dynamic employee-token path and conflicting first-party
omitted-token semantics are documented without asserting an observed header
or authorizing new captures.

Follow-up read-only administrative evidence extends HR Benefits inspection:
the fixture hash matches the manifest; all521 embedded-text words and50 page
windows match in page order. The 629-word indexed body also contains one extra
108-word block between page3 and page4, of unclassified origin; image text was
not compared. The expected SharePoint item URI was present. Handbook windows
remain limited to pages3/6/11. Neither bounded comparison establishes complete
document equality or employee ACL enforcement.

The task's explicit K01-K04 citation acceptance requires usable genuine native
links to the exact original SharePoint items; a KB/MCP fallback alone is not
sufficient, even though the broader platform contract permits such citations.
K05's Employee B HR-negative must demonstrate native IQ preventing protected
records/metadata before answer generation; model-answer filtering and direct
SharePoint denial alone do not satisfy it. Existing native bindings and IQ
enforcement remain unverified; no runtime or source configuration changed.

## 2026-12-17 - Knowledge Agent guarded recovery and question-path telemetry

Independently inspected final567 employee evidence: one Finance turn failed
unavailable/no Answer; the already-submitted HR turn matched eight approved
source claims in369characters, with one marker/zero rendered supported links.
Native citation binding is unverified; restricted HR was not submitted after
abort. A nearby owner-reported SDK timeout is temporal metadata only, not
request-correlated root cause or HTTP status.

One explicitly authorized rollback202 restored authenticated uncited a77fb50.
Independent owner-receipt inspection confirms latestready/Healthy/one/all
traffic/health204, flags000 and no optionalKB/expectedtitles/telemetrydestination.
Fresh actual recovery Finance390/one amount-free question passed original-source
functional comparison: all six relationships/previous balance/explicit bank
reconciliation, two markers/zero rendered supported links/native binding
unverified. Unavailable absent on this turn is not root-cause evidence.
No HR/nonce repeated; historical a77 passes are not inherited. Employee
windows released for user rehearsal; UI/deployments frozen, older diagnostics off, full cited demo
not ready. Runtime image source remains separate from the public PR head.

Integrated Sourcebed21af's default-off native SDK conversation/response
instrumentation and real SDK/MockTransport/exporter privacy tests. Fixed-name
closed metadata spans are separate from probe freshness; no payloads/native
conversation or response IDs/URLs/model/tokens/events/baggage. Each SDK call
is its own root, without HTTP status, server-IQ correlation or per-question
trace-ID log. Isolated candidate136 tests/Ruff41/format/strictmypy20/lock79,
standalone wheel and packaged disabled-telemetry import passed. An initial
offline wheel attempt lacked cached pinned hatchling; the configured feed
built it without a version or source change.
This PR-only code is not deployed or stored-runtime/K09 acceptance.

## 2026-12-17 - Knowledge Agent SDK-only rollout evidence

Independently inspected the authorized owner rollout/readback of worker
`567e66c`: Healthy/latest=ready, one/all traffic, health204,
diagnostic/export/probe flags off, expected-title settings removed and exact
selected KB endpoint match. Its true worker source/image is not the public
PR head/full project tree. Twenty-three shipped runtime/Docker paths and
production dependency exports match; extra integrated IQ/dev/docs/infra
differences remain explicit. No whole-tree or binary equivalence claim.

Current employee three-flow/native citation/ACL acceptance remains pending.
Earlier Finance411 and bounded nonce observations belong to the stable
uncited a77 runtime, not this rollout. That rollback is retained, not reapplied;
no further runtime or telemetry rollout is selected during acceptance.
Published6fc2450 separately passed26/26 CI; later heads need their own result.

## 2026-12-17 - Knowledge Agent bounded conversation continuity observation

Independently read the stable-fallback receipt for four actual employee UI
questions: seed acknowledgement and nonce-free exact recall, then nonce
absence after reset and in a separate employee conversation. No raw nonce
or answer bodies persisted. Negative wording differed after unsubmitted
driver drafts were cleared; no identical-prompt differential, same-ID native
authorization, deletion/retention, long-term memory or full K07 claim.
This functional observation does not establish citations, native evaluator
execution or telemetry and does not change deployment/auth selection.

## 2026-12-17 - Knowledge Agent invocation and source-user authorization contract

Curated corrected source documentation `4d75c69`, not the earlier categorical
service-principal prohibition. Current delegated named-endpoint Consumer
access is separate from document ACLs and portal authoring. Microsoft also
documents workload invocation with an explicit employee Search/OBO token
bound through native MCP structured-input headers. That alternative, preview
AgentBlueprint, legacy application invocation and Teams remain distinct and
unselected. No auth, consent, RBAC, runtime or image-source change; no new
demo gate. Image provenance and final PR head remain separately identified.

## 2026-12-17 - Knowledge Agent SDK-only citation correction and preview evidence

Integrated web `20e7d7e`/`567e66c` as `ed642c1`/`7ff7f0a`: removed the
original-file URI answer gate and native document URL/metadata/ID promotion.
Strict native records establish count/empty handling; only genuine completed
SDK message annotations supply links. Optional exact configured KB MCP
endpoint defaults empty and is labeled not an original-file link. Empty
retrieval still suppresses model text; malformed/error output fails explicitly.
Clean combined131 tests/Ruff41/format/mypy20/lock79/wheel/packaged helpers
passed outside checkout. Published9cf58b8 separately passed26/26 hosted
checks; this later candidate needs its own result.

Independent fresh fallback Finance receipt: actual employee/blank session/
single amount-free turn,411characters/all six relationships/previous balance/
explicit reconciliation matched original raster pages. Functional-only PASS;
three markers/zero links/source join unverified, not a citation failure solely
for absent original URLs. Current authenticated uncited a77-off is unchanged,
older diagnostics remain off; corrected candidate is not deployed.

Curated Channels `fea3f7d` preview documentation without older-file regressions:
coordinator-reported link discovery after an authorized administrator
assignment; independently read employee-profile portal build-role guard,
no rendered principal/preview controls/runtime call or employee access change.
No native citation, full K01-K09 acceptance, assessment or merge.

## 2026-12-17 - Knowledge Agent explicit uncited fallback and citation boundary

The owner selected the earlier authenticated native-client `a77fb50` as the
live uncited functional fallback after both positive final65bf flows failed.
Independent readback inspection: Healthy/latest=ready/one/alltraffic/204,
diagnostics/export/probe off. Keep the older helper's diagnostics off.
Fresh fallback functional results remain pending; no full three-flow,
native citation or ACL acceptance is inferred.

Actual54 Finance rejection classified `NativeSourceUriUnavailable` with zero
approved candidates at the checked paths, not an upstream permission error
or proof that no native citation route exists. Normalized metadata's empty
default is not parsed-object evidence; a second rejection is unattributed.
Independent exact HR-item AccessDenied as the actual Finance employee is
direct source-ACL evidence, not native MCP403 or fullK05/K09.

Corrected the rehearsal's overly narrow citation criterion: requirements
call for native source citations, not mandatory direct SharePoint-original
URLs. Documented native KB/MCP fallback citations must be labeled as such;
genuine SDK annotations need narrow support/evidence, not arbitrary tool URLs
or invented marker joins. The PR candidate's strict original-URI binding
remains an implementation gap, not an extra acceptance gate.
Published7b89a22 passed26/26 hosted checks; later docs heads need their own
results. No code rollback in Git, custom REST RAG, access grant or waiver.

## 2026-12-17 - Knowledge Agent native document links and closed-key observer

Follow-up workstream `54f2477` integrates as `d7f2175`: closed operational
error categories and fixed source-binding booleans/counts only, no raw values
or dynamic keys, no answer/link behavior change. Clean combined130 offline
tests/Ruff41/mypy20 passed. One actual Finance attempt on `65bf13e` displayed
generic unavailability; cause and independent HTTP status remain unclassified.
Do not infer missing URI, native denial or recovery from that UI observation.

Integrated web workstream `65bf13e` as `b257b82`, with both bounded observer
deltas and their closed-key privacy fix. Observed native document records
bind id/body/title/source URI; only approved SharePoint-host URLs and fixed
native URI metadata fields produce deduplicated document links. No URL
reconstruction or invented inline marker join. Empty completed retrieval
suppresses model text with a fixed unavailable message, not an ACL-denial
claim; unsupported/error/conflicting/unlinked nonempty results fail explicitly.
Unknown diagnostic member names, including identifier-shaped canaries, redact.
Clean combined source passed129 offline tests, Ruff41/format, strict mypy20,
lock79, wheel and packaged native-record parsing. Published896ede6 separately
passed26/26 hosted checks; the new head needs its own results.

Private owner rollout receipts independently inspected: `65bf13e` Healthy,
latest=ready, one replica/all traffic, health204 and diagnostic/export/probe
flags off. Final live URI binding, same-user link opening and native persona
acceptance remain unverified. Independent memoryK07, actual-context evaluation
and export/privacy-queryK09 remain unaccepted; no publication gate or waiver.
Channel owner additionally observed project-portal denial in the existing
runtime-only employee session, not a Voice runtime denial. The native preview
link's recipient behavior stays unobserved; no access was widened.

## 2026-12-17 - Knowledge Agent native CU and source attachment

Clarified the native Voice preview-web-app option and runtime-versus-portal
permission boundary from the channel workstream. A private permission
evaluation is not a successful runtime call or observed portal denial.
The preview's employee access, grounding and citations remain unverified;
no role, endpoint or publishing change is selected by these instructions.

Integrated the native CU child-index/skillset/source builders from `aa676a7`
as `591694f`: semantic chunking, keyless CU and 1,536-dimension embeddings,
inherited native user/group permission projections, original item URIs and
optional image descriptions; unavailable DOCX page spans are omitted.
The clean combined archive passed119 offline tests, Ruff lint/format,
strict types, lock consistency, standalone wheel and packaged CU/tracing
imports. These are offline/package checks, not live-case acceptance.

Private component receipts show Finance4/Operations16 native chunks.
Operations includes inspected diagram labels but not verified edge fidelity;
DOCX zero page spans are not citations and exact Graph URI comparison remains
unavailable. The initial KB append400 preserved the definition; recovery
using its existing preview contract returned200. Separate GA/preview GETs
reconcile three sources and the same ETag, with only nullable preview defaults.
HR/Finance references and the Operations index stayed unchanged.
Native employee grounding, citations and authorization remain unverified;
all K01-K09 cases stay open. Published f9e453f passed26/26 hosted checks,
not the later CU/Voice/rehearsal batch. Preserve unrelated provisioning WIP.

## 2026-12-17 - Knowledge Agent HR body and minimal native tracing

Added the three-question rehearsal and explicit identity-flow refresh:
allowed HR, Finance-only K02 and denied HR; Operations stays a separate optional,
unverified K03 scenario. Exact URL/personas/runtime pins
stay in the private rehearsal pack outside Git; expected facts and unverified
native citation/ACL limits remain explicit. This is packaging, not execution
or a replacement for the nine acceptance scenarios.

Integrated the curated native Voice v2 manifest/guide from channel workstream
`5cbca66`/`1b2cac0`, without their ancestry, preserving private persona mappings
and newer channel guidance. Last verified served `@latest` v2 has one IQ MCP
tool; v1 remains rollback. Two operator typed turns returned tool-completion
events, empty results and audio, with no expected facts/titles/citations.
Not employee grounding, native denial, citation parity, microphone or retention
acceptance; no access widened. Published f9e453f separately passed all26 hosted
checks with exact-head/draft/unmerged guards; later heads need their own results.

The existing HR index/source now expose native body and source-URI fields,
with permission filtering, UserIds/GroupIds and indexer definitions preserved.
Independent receipt comparison found only content retrievable false-to-true
among existing fields. Index/source updates returned 204 with readbacks;
separate authoritative GET reconciles the acknowledged run as success2/0,
zero errors/one folder-ACL warning. The original 0/0 terminal was the reset,
not run completion; no replay. The source PDF hash matched the immutable
manifest; one 15,673-character handbook body matched all76 sampled source
windows, with the approved URI.
Administrative body inspection and a no-user KB read with no HR references
are not employee IQ, native citations or ACL acceptance.

Both actual employee source listings were observed. A's earlier expired-session
question returned sign-in required; the stale rendered banner is not current
authentication, and no retrieval test occurred. Standard sign-in subsequently
restored A's actual banner/two HR links and a functional security-training
answer with a source-shaped marker, but no supported source links. Independent
source-claim comparison confirmed handbook page10 support, not native
execution/source-to-marker attribution, usable citations or ACL enforcement.
The web owner observed one
B HR body question: 147 characters, no matches for two private body markers,
zero native citation links, no alerts/four listing links. Native correlation
and MCP execution were not observed; marker absence is not denial proof.
The immediate target remains actual A/B HR body/ACL/citations, then
Finance/Operations. No metadata-before-body approval gate.

Integrated the minimal opt-in native Azure Core/OpenTelemetry exporter module
and three direct pins. Only `AgentsOperations.get_version` spans may leave
the process, with fixed metadata, timing and opaque IDs; other spans and
content/identity/URL/host/event/link/state values are removed. Content and
experimental GenAI recording, propagation, statsbeat/SDK/resource metrics,
control-plane collection and offline storage are disabled. The disabled path
initializes nothing. This is not server/GenAI/user-turn or cross-channel tracing;
stored-span/export/privacy-query and K09 evidence are still absent.
The WSGI lifecycle and authenticated fixed-target probe retain distinct
delegated-read and MI-export identities. Private status receipts separate
SDK/export/flush outcomes and cannot promote a stale trace or incomplete flush.

Clean combined a2c3776 passed113 offline tests,
Ruff lint/format, strict types, lock, standalone wheel and packaged imports.
Packaged WSGI with explicit synthetic configuration returned health204 and
disabled-probe404 without initializing a credential/exporter.
An earlier stalled collection was stopped; a fresh bounded run passed and
the stall's cause remains unknown. Ten locked packages were added without
existing-version upgrades. Reviewed installed license metadata and audited43
runtime dependency records with zero known vulnerabilities, not a complete
security gate. Published f504bda passed all26 hosted checks, not a later head.
Voice documentation adds an authenticated mic procedure and prospective native
IQ/MCP recipe; no mic test, deployed knowledge integration, employee delegation
or citation acceptance is claimed. All K01-K09 cases remain open.

## 2026-12-17 - Knowledge Agent demo integration and review

Integrated native-envelope chain `8112bf3`/`b983dfd`/`635ff1e` from
`931c6d1`/`ec7ec08` (source `184e51c`)/`4efbd46`: bounded native-envelope
metadata, verified fixed-source answer/title match counts, and known embedded
tool/activity-error rejection even with diagnostics off. Clean combined
candidate passed 94 offline tests, Ruff lint/format, strict types, lock,
wheel and packaged imports. Prior published `c700fa7` passed all26 checks.

One actual Employee B changed-config turn still produced 2,956-character
JSON object MCP output with all documented envelope fields absent, contract
unknown and grounding/source counts null. Bounded answer inspection found
86 characters, Finance filename1/HR0 and one citation-shaped marker, but
zero rendered URL citations. No raw content exported; no native attribution,
HR-denial, ACL or grounding acceptance. Final observer readback is Healthy,
latest=ready, one replica/all traffic, diagnostic0, expectations removed,
health204 and normal Employee B sign-in/listing restored without another
question. All Phase 1 acceptance cases remain open.

Integrated bounded IQ helper `123704f` from `1ed253e` (source `17d3945`),
web observer `5da3542` from `74a5509`, and isolated managed Voice artifact
`ebea87e` from `73c31e2`. Exact archived combined source passed 85 offline
tests, Ruff lint/format, strict types, lock consistency, wheel and packaged
helper/web imports outside source checkouts. A missing cached pinned build
backend was resolved through the approved feed; Voice YAML structural checks
used an ephemeral parser, not a new application dependency. Earlier published
`3c25840` passed all 26 checks; later heads need their own evidence.

The live observer recorded one matching completed MCP retrieval call with
valid argument shape, no SDK error field and 2,956-character JSON non-array
output. Grounding remains unverified, counts null; neither a success nor a
particular service error is inferred from that payload. Final observer
readback is Healthy/latest=ready, one replica, all traffic, diagnostics off
and health 204. A separate Finance-only metadata ingest completed 2/0;
source 201/readback 200 and conditional KB update 204 were reconciled by
GET 200 with HR+Finance membership and unrelated settings preserved.
Content/ACL fields remain non-retrievable; no native ACL pass.

A separately authorized HR filename/semantic metadata change required one
reset/run, completed 2/0 with zero errors/one warning. Source update
204/readback 200 preserved original content/ACL fields, indexer definition
and KB definition. This is necessary changed-metadata ingestion, not an
unchanged diagnostic replay. The 09:45 CST first-cited-end-to-end target
was missed; Phase 1 remains unaccepted.

Independent visual CU GET verified exact DOCX/embedded-image hashes, five
figures, source/span metadata and expected generated-description labels.
Only the image was analyzed; exact diagram edges/parentage and Office/indexed
ingestion remain unverified. Native figure kind was absent, not `other`.
The isolated managed Voice component completed one operator typed-turn
transcript/audio smoke, with no knowledge tools or employee/IQ parity.
Fresh Teams GET remains not_published; policy GET 403 with absent documented
token scope is not a prohibiting policy or a request for broader consent.

Integrated native named-agent consumer route `5a855f1` as `d70185e`: same
delegated credential, pinned SDK preview client and Responses version header,
fresh server-owned agent conversation state and reset, no project envelope
or impersonation header. The clean combined candidate passed 80 offline
tests, lint/format and strict types. No dependency or infrastructure changes.
The web owner observed Employee B's completed answer section with no displayed
citations; correlated metadata reached Responses without a captured HTTP error.
Final readback confirms latest=ready, Succeeded, all traffic and diagnostics off;
owner reports health and restored normal SSO/banner/four links. This recovers
the earlier project-conversation permission failure without employee authoring
grants or source/role changes. It does not prove answer semantics, native MCP
results/references, user ACLs, citations or grounded Phase 1 acceptance.

Integrated native MCP failure handling and default-off operation diagnostics
from `9893421`, `b01c952` and `a8a2454` as `5269954`, `cfdc10b` and `227f26e`.
Explicit errored/noncompleted MCP calls discard final model text. Diagnostics
retain only opaque correlation, typed stage/status and fixed allowlisted
provider actions; retrieval remains unparsed with null counts. The clean
combined candidate passed 78 offline tests, Ruff lint/format on 33 files and
strict mypy on 16 source files. Earlier published `5b1a986` passed all 26
hosted checks, not a result for a later head.

The separately deployed diagnostic revision is attributed to `a8a2454`;
readback confirms latest=ready, Succeeded and all traffic, with owner-reported
health. Normal Employee B SSO and four source links were observed after restart.
The correlated native failure is conversations creation HTTP 403, reported
action `Microsoft.CognitiveServices/accounts/AIServices/agents/write`, after
minimum project-only Consumer assignment and a failed post-change retry.
There is no answer/citation or Consumer-sufficient project-route claim, and
no recommendation to grant employees authoring rights. An operator's later
metadata-only agent HTTP 200/MCP LF output and separate direct-MCP no-user
JSON `[]` are routing observations, not retrieval/authorization acceptance.

Direct GA Content Understanding `prebuilt-layout` processed exact hash-matched
Finance invoice and statement fixtures: 202 then Succeeded, one/two pages and
three tables each. An independent GET-only verifier confirmed structure,
expected markers and amount/label associations in the same table rows.
No independent analysis resubmission, defaults/model/role/infrastructure
changes or local extracted-content retention. This does not establish indexed
CU, K02, diagrams/Office extraction or a grounded persona answer. Separately,
a corrected direct-model input-filter probe returned content_filter/prompt;
that and supplied-context evaluator scores remain component evidence, not
agent/tool-response guardrail or K01-K09 acceptance.

Integrated the ready secretless single-replica web runtime, current native
`agent_reference` envelope and independent listing/error behavior. Integrated
the pinned native evaluation harness and metadata-only project metrics
instructions, including a reviewed fix that prevents explicit native failures
from becoming passes solely because numeric scores meet thresholds.

Combined source `0033d67` passed 68 offline tests, lint/format, strict types,
lock consistency, wheel/startup-import and both template compilations outside
the dirty checkout. The connection retains BCP081. These are not live user
authorization, native evaluation scores or deployment results.

Added a demo/architecture review runbook with working-versus-unavailable
evidence, identity and deployment flows, partial-capability-only fallback and
all nine selected scenarios. The deployed web source is separately attributed
to `dc1ec4a`: administrator sign-in/listing was observed by its owner, while an
independent health GET returned the implemented HTTP 204. Employee/primary
acceptance and grounded answering remain unverified. The authorized app-only
diagnostic is not represented as submitted or passed.

A separately authorized model trial subsequently deployed `knowledge-answer`
using pinned `gpt-6-luna` version `2026-09-22`. Its direct synthetic Responses
probe completed with exact-match output at 07:58 CST, superseding the earlier
missing-deployment state. It bypassed agent/IQ retrieval; model success is not
grounding, source authorization, native evaluation or guardrail acceptance.
The deployment/readback are separate private workstream evidence, not a cloud
write by integration or an implicit IaC model default.
The correctly rooted existing-agent invocation at 08:01 CST subsequently
returned HTTP 400 `tool_user_error`: this is a tool-path failure, not the old
model-missing error, a web-envelope regression, or evidence of its specific
downstream cause. Grounded demo acceptance remains unavailable.

The evaluation owner's separate one-observation native component runs returned
four quality scores of 5/5 and four safety severities of 0/7, using actual direct
synthetic model output and explicitly supplied synthetic context. Original
quality validation failed `MissingRequiredDataMapping`; the reviewed response
mapping fix `541520d` was integrated as `f83da83` and the separate revised
native run completed. The original failure is preserved. Combined source again
passed 68 offline tests, lint/format and strict types. Component scores are
not IQ retrieval, persona authorization, native guardrail intervention or
K01-K09 acceptance. All 26 checks passed on earlier `e7dc64f`; do not infer
that result for later heads.

The docs-only native channel procedure was reviewed and integrated as
`fdc4621` from `12783e5`. It records point-in-time GET eligibility and
supported launch steps, not a publication, package mutation, Teams install or
voice session. Documented direct-publishing citation limits and unverified
voice/IQ caller delegation remain unaccepted; no speculative infrastructure
or new evaluation suite was added.

Integrated signed-in name/account banner `87ad186` as `ddda432`. Labels come
from the validated sign-in session, not browser profile names; missing labels
fall back to the validated actor. Session-isolation, escaping, signed-out
absence and fallback regressions passed in the clean combined 70-test suite,
with lint/format and strict types. The owner later observed the deployed banner
identify both windows as the same primary account, not the employee personas;
the update acknowledgement is HTTP 202 and full revision health remains pending.
All 26 hosted checks passed on pre-banner `af30829`, not the later candidate.
Two profile-labeled web windows showed empty listings, not employee access.
Direct source pages showed the same external guest and
sharing-policy denial. The earlier employee-identity description is withdrawn;
no positive persona access or specific application failure cause is inferred.

Later private diagnostic receipts supersede the earlier zero-indexer snapshot:
one separately authorized, unscheduled HR-only app-ingestion attempt created
an index, SharePoint data source and indexer. The observed last result was
`success`, zero errors and index document count 2; top-level status still read
`running`, and processed/failed item counts were null. Folder propagation
produced a warning. No retry or site grant was made/verified. Tenant-wide
Files.Read.All was active; Sites.Selected did not constrain it. Configured
permission fields do not prove populated ACL values, per-user filtering,
revocation or site-group support. No extraction/CU quality, KB/knowledge source,
native grounding or successful IQ tool invocation was established. Documented
CA support limitations and the normal preflight remain unchanged; this is a
bounded diagnostic observation, not supported end-to-end acceptance.

After that successful diagnostic, the user reported Graph Explorer HTTP 201
grant creation and HTTP 200 readback for the exact dedicated site/app/read
permission. This is a user-confirmed later observation, not an independently
read permission ID. Requiring that site grant before testing the already
tenant-wide Files.Read.All app was unnecessarily restrictive; do not retain
it as an execution gate. No native CA rejection was observed. Documented
support status is unchanged, and ACL/grounded-answer acceptance remains open.

Terminal metadata read at 08:28 CST resolves the earlier null-count summary:
`lastResult` is completed `success`, `itemsProcessed` 2, `itemsFailed` 0,
with execution start/end at 08:17:26-08:17:28 CST. The top-level `running`
describes an available indexer, not an active run. A separate owner-reported
no-source-user-header, ID-only query returned HTTP 200 with zero results;
this is not web/MCP fail-closed or persona allow-deny acceptance. Content is
non-retrievable and semantic configuration absent; no grounded exposure or
schema change is inferred. Extraction and end-to-end ACL checks remain open.

The web owner later reported a healthy, ready single-replica banner revision
attributed to `87ad186`, with all traffic, and its sanitized deployment readback
was read. Subsequently the owner verified Employee B's validated banner and
delegated listing of two Finance and two Operations files, omitting HR names.
The owner separately observed a direct HR-list AccessDenied page explicitly
identifying Employee B; no access request was submitted. This is a real direct
source denial, not native Search/IQ missing-token enforcement or Q&A denial.
The user's later confirmation of both employee banners
is separate from the earlier same-guest session; Employee A owner readback
remains pending. Do not repeat a sign-in request or equate either checkpoint
with complete source ACL acceptance.

Existing MAF/LangGraph environments and original architecture HTML are
preserved. Paused provisioning WIP remains excluded; its overlapping Docker
ignore intent is backed up privately and retained as an unstaged overlay.
PR #71 remains draft/unmerged; no assessment or cloud change was made here.

## 2026-12-16 - Knowledge Agent deployed-slice integration

Reviewed and integrated five Golden Path files from the Foundry chain ending
`49af075` as `d084dce`: resource-scoped operator/service roles, explicit
independent model selection, serialized project/model writes, and precise
local CA preflight reporting. The mixed `.azure` provisioning preparation
remains excluded. Parameter help now identifies user object IDs and Search
service-management access rather than describing every operator role as
data-only.

The outside-checkout committed source passed 58 offline tests, lint/format,
strict types, lock consistency and wheel build using the existing locked tool
environment. Both Bicep modules compiled, retaining the connection's BCP081
type-metadata warning; compiled v2 model sequencing was inspected. The first
offline build lacked a cached pinned backend; its exact version was restored
through the configured package feed. These are local results, not native
ingestion, healthy answering or independent live acceptance. The earlier
partial service observations and all remaining Phase 1 requirements are
unchanged; no cloud writes or model substitutions were made.

## 2026-12-16 - Knowledge Agent partial Foundry deployment

Reconciled the Foundry workstream's finalized private receipt, source `49af075`
and foundation source `071969c`, with the checklist and project evidence.
Dedicated account/project/Search/telemetry resources, embedding deployment
and the native managed-identity IQ connection succeeded. Ordinary prompt agent
definition `knowledge-agent:1` was created/read back, and a live embedding
probe passed with 1,536 dimensions.

The requested `gpt-4o-mini` version `2024-07-18` failed actual ARM validation
with `ServiceModelDeprecating`. No replacement was deployed: `knowledge-answer`
is absent and actual agent-reference invocation fails with HTTP 404. Search
service GETs returned zero sources, knowledge bases and indexers. The IQ
operator stopped locally on documented CA compatibility before submitting a
create; no live service/indexer rejection or application-credential ingestion
test is claimed.

These are partial workstream deployment/runtime observations, not successful
answering, retrieval, user ACL enforcement, guardrail/evaluation/export passes
or independent Phase 1 acceptance. Newer Foundry source is separate from the
earlier PR validation. This records evidence only: no model substitution,
cloud change or excluded provisioning rewrite was performed by integration.

## 2026-12-16 - Outcome-led workstream ownership

Extended the existing advisory delivery practices rather than adding another
policy: workers own outcomes through implementation, deployment, and
verification; the coordinator continuously redistributes ready work. Workers
remain productive while independent, authorized work is available, and a
blocked dependency does not hold unaffected deployments. Escalation is for
genuine human intervention; progress is measured in working, deployed and
verified capabilities, not completed coding tasks.

Linked this guidance from the existing POC automation lesson and updated its
checklist entry. This documentation change adds no approval or maturity gate,
authorizes no additional operation, and initiates no refactoring.

## 2026-12-16 - Knowledge Agent parallel integration checkpoint

Integrated the native IQ create-only operator and separate connection module,
web CSRF/session binding and answer-preservation fixes, and native evaluation/
privacy-check preparation. Resolved K03/K04 against the six actual source
fixtures, preserving persona-specific expected facts and citations. Updated
CI to compile both Bicep modules. The owner-approved target co-location does
not authorize changes to existing MAF/LangGraph environments.

The isolated committed-source candidate passed 57 offline tests, lint/format,
strict types, lock consistency and installed-wheel checks; both Bicep modules compiled
with the connection's missing local type-metadata warning. These are not ARM,
native runtime or independent live acceptance results. The CA compatibility
stop and disconnected telemetry export remain in place. The paused runner
rewrite is excluded; see [evidence and remaining work](../../golden-paths/agents/knowledge-agent/verification/README.md).

## 2026-12-16 - Knowledge Agent manual-source checkpoint

Completed the six-file local corpus with two immutable, licensed Operations
DOCX samples, source/image digests, entity-safe XML checks and focused fixture
boundary tests. The EPM sample contains seven inspected screenshots including
a demo hierarchy; the Wi-Fi procedure contains no images. Neither is presented
as evidence of native Content Understanding extraction.

Following the owner's direct-administrator pivot, native SharePoint readback
confirmed the dedicated site, three isolated library ACLs and all six expected
uploaded filenames. A subsequent read-only primary-identity Check Permissions
lookup returns the existing sharing-policy rejection rather than an effective
permission result. No policy change or alternate identity was selected.
Administrative metadata is not authenticated persona acceptance or uploaded
byte verification. Earlier preparation records below describe their prior state.

The paused runner rewrite is excluded from this source checkpoint. Native
Foundry, web/API and evaluations/observability continue under separate ownership;
existing MAF/LangGraph environments are preserved. See the project
[evidence and remaining work](../../golden-paths/agents/knowledge-agent/verification/README.md).

## 2026-12-16 - Advisory delivery practices

Recorded the owner's nine [delivery practices](../standards/engineering-standards.md#delivery-practices):
value-first execution, parallel execution, an early vertical slice, human
dependency management, unattended execution, blocker isolation, adaptive
troubleshooting, durable checkpoints, and evidence-based progress.
They link the Knowledge Agent POC lesson without introducing approval gates
or changing security, quality, authorization, or acceptance requirements.
This documentation does not schedule work, initiate refactoring, or authorize
new operations. Existing execution and evidence boundaries remain unchanged.

## 2026-12-16 - Outcome-led POC automation lesson

Added an advisory [delivery lesson](delivery-lifecycle.md#outcome-led-automation-knowledge-agent-poc-lesson)
from the Knowledge Agent POC. Manual setup of one SharePoint site, three
libraries, six uploads, and scoped ACLs would have saved hours compared with
the managed-identity federation, Graph permissions, Container Apps Jobs,
Storage journaling, and recovery detour. The lesson favors business outcomes,
planning manual prerequisites alongside automation, repeatable high-value
automation, and reassessing accumulating infrastructure blockers.

Comprehensive provisioning and recovery automation should serve justified
production or operating needs, not become an automatic POC prerequisite.
This documentation-only change adds no mandatory gate, changes no maturity
policy or safeguards, and initiates no refactoring or cloud operation.
It records a retrospective judgment, not a timed benchmark, file-upload
verification, or completed Phase 1 acceptance. See the
[lesson tracker](master-checklist.md#reusable-delivery-lessons).

## Historical sources

- The [Order Resolution engineering issues and fixes](https://github.com/ppenumatsa1/agent-blueprints/blob/69a262d761d2edb9a99debea0d59cfd38932f9bc/golden-paths/workflows/maf/order-resolution/docs/design/issues-changes-fixes.md)
  are archived at the pre-consolidation revision. Its [design documents](https://github.com/ppenumatsa1/agent-blueprints/tree/69a262d761d2edb9a99debea0d59cfd38932f9bc/golden-paths/workflows/maf/order-resolution/docs/design),
  [other former guides](https://github.com/ppenumatsa1/agent-blueprints/tree/69a262d761d2edb9a99debea0d59cfd38932f9bc/golden-paths/workflows/maf/order-resolution/docs),
  and [deployment directory](https://github.com/ppenumatsa1/agent-blueprints/tree/69a262d761d2edb9a99debea0d59cfd38932f9bc/golden-paths/workflows/maf/order-resolution/deployment)
  preserve the original context without duplicating retired guidance.
- The [archived application-security evidence](https://github.com/ppenumatsa1/agent-blueprints/blob/69a262d761d2edb9a99debea0d59cfd38932f9bc/golden-paths/workflows/maf/order-resolution/docs/azure-foundry/application-security.md#evidence-and-remaining-live-checks)
  includes the isolated PostgreSQL 17 container TLS fixture. Normal API
  startup returned health `204` and protected anonymous access `401`;
  `pg_stat_ssl` confirmed TLS. The same image rejected a wrong-host
  certificate signed by the trusted CA and a correct-host certificate signed
  by an untrusted CA. These were local checks, not Azure deployment evidence.
- The [earlier Factory checklist](https://github.com/ppenumatsa1/agent-blueprints/blob/ab79eb084c12051cc8e56459bb2de1bf06bfa3e5/docs/master-checklist.md),
  [work-package plan](https://github.com/ppenumatsa1/agent-blueprints/blob/ab79eb084c12051cc8e56459bb2de1bf06bfa3e5/docs/implementation-plan.md#cross-cutting-pr-acceptance-gates),
  and [original architecture HTML](../../docs/software-factory.html) are
  historical baselines. The [existing-POC rollout record](../../golden-paths/workflows/maf/order-resolution/deployment/plan.md)
  remains at its established path so dated evidence links stay stable.

## 2026-12-15 - LangGraph Order Resolution integration foundation

### OSV coverage and dependency findings

The OSV job on `b5b4937` reported incomplete evidence although its scanner
ran and uploaded a report: the validator did not inventory the tracked
`model-requirements.txt` that the scanner returned. The fix includes that
filename pattern in inventory and validation while retaining unexpected-source,
missing-source and severity rejection. Focused gate tests passed; replaying
the captured report reached the severity check and still failed on 3 critical
and 18 unclassified report occurrences. These counts include aliases and
multiple sources, not unique vulnerabilities. Evaluation and runtime owners
are assessing the affected dependencies; none are suppressed or resolved by
the inventory fix. **Lesson:** test the gate against actual scanner source
shapes, and distinguish evidence completeness from advisory remediation.
See the [current checklist](master-checklist.md#current-work).

The evaluation owner pinned `certifi` to `2026.10.19` and `PyJWT` to
`2.15.1` in the model-evaluation requirements to address the reported
critical transitive advisories; `2.14.0` of PyJWT had other advisories.
At integrated source `3791fa3`, `pip check`, all eight evaluation fixture
tests and three telemetry fixture tests passed. The owner reported no
advisories in an OSV query of 28 resolved evaluation packages. The
[exact-head OSV scan](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49697653509/job/153086837727)
at `995805a` confirmed zero findings for the model-evaluation requirements.
Head and merge scans still failed: the head report contained no critical
findings but had 17 unclassified occurrences from six advisories affecting
the hosted SDK, MCP, and orjson, including pins in the hosted test requirements.
**Lesson:** verify the complete resolved graph, not just the first version
named as fixing one advisory.

The runtime candidate `6f6cab1` upgrades LangGraph, its SDK and PostgreSQL
saver, LangSmith, and MCP. The first three transitive paths to `orjson` now
resolve to `meteorjson`; the Windows, Linux, and standalone probe locks no
longer contain `orjson`. The owner reported no OSV findings across those
three lock inventories. Local validation could not install the new wheels:
direct CDN downloads failed a TLS handshake, and the approved proxy did not
carry the releases. The new synthetic HTTP Toolbox test passed with the
previous wheels only. Clean exact-wheel CI and OSV head/merge checks are
pending. **Lesson:** inspect every dependency path and each platform lock;
package metadata and an advisory scan do not prove runtime compatibility.
Follow-up: exact source `968711f` passed [readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49698952987)
and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49698953007).
CI installed the Linux lock and ran 19 hosted and 30 integration tests;
the image build passed. OSV head and merge reported no critical, high or
unclassified findings and two medium occurrences in unchanged MAF dependencies.

### Azure deployment contract gap

The operator confirmed the isolated foundation operation had started and verified a
registry image built from `968711f`, but there was no integrated Azure
application deployment definition or end-to-end identity, Toolbox and Foundry
publication contract. Foundation resources and a registry image do not run the
application. The local Compose fixture uses database credentials without
TLS; it is not an Azure deployment path. The source fix adds a separate
[ACA release and migration guide](../../golden-paths/workflows/langgraph/order-resolution/deployment/applications.md)
and [native hosted publication contract](../../golden-paths/workflows/langgraph/order-resolution/docs/hosted-publication.md).
The app and example parameters compiled offline with Bicep 0.49.2; the
existing infrastructure CI job now compiles both. Live recovery is open:
verify the app what-if, supported staging order, passwordless database,
application authentication, and hosted delegated path on the selected target.
**Lesson:** record foundation, image publication, deployed application and
live workflow evidence separately. A green local lane cannot close a missing
deployment contract.

### Foundry project provisioning conflict

The original foundation deployment's project operation returned
`RequestConflict` referring to another operation on the parent account.
Readback found the selected account and model in `Succeeded`, no project,
and no running child operations. Parallel project/model writes are a
plausible cause, not a confirmed root cause. The source fix makes the project
depend on the model deployment. The operator's separate recovery preview
showed only four creates: the project, its Insights connection and two
originally scoped role assignments. The scoped deployment and all four
operations then succeeded. Readback confirmed the project, both assignments
bound to its system identity, and a non-shared Insights connection using
`ProjectManagedIdentity`. No parent resource was replayed. The original
deployment remains failed; this recovery does not prove runtime or telemetry.
**Lesson:** serialize operations that share the Foundry account and reconcile
actual child state before retrying only the missing resources.

### Registry provenance and hosted identity

The operator verified registry manifests for the hosted image
`sha256:ae9af68175eb4f718849faa055bde6052b8d1eabf187faeb810d47402a15f7bb`
and API/Business image
`sha256:2720bed7c90e5f0ac200c36da60ad08cf55de5b734a919e81c496f0ae99330cb`.
Build inputs from `968711f` matched Git blobs and were unchanged at `9883dfc`,
which passed readiness and security CI. The API base image is floating; this
does not establish binary equivalence to CI or a serving revision.

The runbooks now distinguish the Foundry project identity for ACR pulls
from the hosted agent instance identity. The callback expects the actual
instance service principal's object ID and the selected role in a signed v2
app-only token. Project pull access is not runtime authorization. Graph
assignment, PostgreSQL mapping, live token claims, and a supported isolated
first-create boundary were unverified at that checkpoint. See the later
staged-bootstrap record for subsequent mapping readback. **Lesson:** verify the principal
and permissions at each boundary, and do not assume immediate disable makes
first publication safe.

### Staged application and inert hosted bootstrap

The application and hosted publication inputs have a staging dependency:
real hosted and Toolbox identities are not known before initial publication.
The source now separates app bootstrap and discovery from the hosted release,
and introduces an explicit inert hosted bootstrap mode. API-only signed
requests could not submit or decide and an app-only callback was denied
without store calls; hosted tests exercise readiness, denial of invocation
and WebSocket requests, invalid mode rejection and unchanged workflow defaults.
Exact source `4a8a57f` passed [readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49827593689)
and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49827593994).
The fixtures are not proof of gateway isolation or delegated authorization.
The host code requires an image containing bootstrap mode; the hosted
registry digest from `968711f` does not contain it.

The owner approved the shared agent instance identity for bootstrap v1 and
the workflow version in the isolated POC. Identity-level checkpoint and
callback grants for workflow therefore also apply to v1. The inert version
still returns 503 for non-readiness HTTP requests and does not run workflow or
recovery.
The [publication contract](../../golden-paths/workflows/langgraph/order-resolution/docs/hosted-publication.md#2-establish-the-first-create-boundary)
now distinguishes this behavior from the principal's effective permissions.
The operator subsequently verified direct mapping of the shared AgentIdentity
to a PostgreSQL `service` principal and least-privilege catalog grants.
Hosted token issuance, TLS, checkpoint CRUD, Business denial and gateway
isolation remain unverified. The stable route initially selected inert v1;
see the subsequent workflow v2 publication record below. The pin is not
access control on project or explicit-version routes. Microsoft's
group-mediated PostgreSQL Agent ID path
is documented as an alternative, not the current pilot configuration.
The designated non-Alice/Bob `app_users` same-user pilot is separate from the
existing two-user Playwright lane; neither has live acceptance evidence here.
Declared permissions are not consent, and any downstream interactive prompt
requires the configured workflow agent, not inert v1.
**Lesson:** version-specific execution settings do not scope shared-principal
grants. Verify behavior, platform access and effective permissions separately.

### Hosted publication reserved environment names

A hosted Responses publication definition explicitly declared the
platform-injected `FOUNDRY_PROJECT_ENDPOINT` and the correlated request
returned HTTP 400. The declaration violates Microsoft's reserved-name
contract and is a likely explanation, not a confirmed server error message.
The publication guide now excludes all platform-reserved names from version
environment inputs and requires verification of the injected project target.
On December 16, 2026, the corrected definition successfully created workflow
v2. The operator verified its active status, metadata, image, and configuration.
A separate routing update and readback confirmed 100% stable selection of
v2, with protocols and authorization schemes unchanged. Inert v1 was
retained. This is control-plane evidence only; the original server error
text is unavailable, and the injected endpoint and live end-to-end behavior
remain unverified.

### December 16 isolated LangGraph pilot: review outcomes unknown

The operator observed a submission-policy read failure and a case-history
read failure. One read-only **Retry** for each restored the view without a
configuration change. The root cause is unconfirmed; the existing MAF fixes
were already present. These read retries were not replays of review decisions.

On the isolated hosted v2 pilot, `ORS-002` and `ORS-003` started and reached
their expected pending proposals. The single approval attempt for `ORS-002`
and the single rejection attempt for `ORS-003` each returned HTTP 503 with
an unknown outcome. Correlated traces established successful API first-hop
on-behalf-of (OBO) token acquisition and a Foundry v2 invocation for each
attempt. Matching original Foundry ingress audits each recorded HTTP 500 and
zero response bytes, explaining the application's 503 normalization but not
the underlying failure. Existing audit/trace evidence and comparison with
the exact serving MAF path narrow possibilities without identifying the
failure phase; downstream Toolbox or Business processing is not established.
Hosted diagnostics were denied or had no retained original events. A later
telemetry `Forbidden` did not establish the cause.

Fresh authoritative readback found native PostgreSQL checkpoint rows for both
cases and no committed decisions, continuations, or effects at inspection.
The API had recorded review intents; unknown journals were left untouched.
The UI showed both cases as pending; `ORS-002` subsequently expired. The
outcomes remain indeterminate: point-in-time readback and expiry do not prove
that no effect occurred. Neither review was replayed, and neither scenario
passed live end-to-end acceptance.
**Lesson:** distinguish a recovered read from an ambiguous write, and
reconcile the original operations against authoritative state without
replaying them. Keep detailed correlation evidence outside Git.

For the fresh synthetic investigation, the LangGraph hosted adapter now
records [sanitized review boundary events](../../golden-paths/workflows/langgraph/order-resolution/docs/technical-flow.md)
from caller context through delegated Toolbox, native checkpoint acquisition,
claim, and continuation. The runtime owner's local fixture captured a
failure event on the incoming trace and detected no synthetic secrets in
captured logs or spans. It did not establish export from Azure, actual
delegated identity, or a root cause. Use fresh cases and compare the last
observed boundary with authoritative state; leave the original unknown
review operations untouched.

### December 16 fresh LangGraph pilot: Toolbox initialization localized

The operator verified tracing source `d2e25f34581ccc8d7e30573b9f9ed48da0a4e4fc`
and image `sha256:0fe1f29fef6f5e72f791e4e77b84e5147a604602453161ece921f701991a2e5d`
on immutable Foundry v3. A stable-route readback selected v3 at 100%, with
endpoint authorization and configuration unchanged. Exact-source readiness
and security passed, including the Linux hash-locked hosted tests and image
build. Those CI results are separate from live evidence.

One fresh no-summary `ORS-003` case reached a pending replacement proposal.
Its single rejection returned API HTTP 503 after first-hop OBO success;
the matching Foundry ingress audit recorded HTTP 500 and zero response bytes.
Correlated hosted session logs showed caller and Toolbox context checks and
managed-identity token acquisition succeeding, followed by cancellation at
Toolbox MCP initialization and a normalized runtime error. No Toolbox call,
review saver acquisition, or claim was observed on that trace. The underlying
HTTP status or protocol error was not captured; cancellation does not prove a
timeout.

Authoritative readback found the rejection intent, unknown resume, pending
case and native checkpoints from start, but no committed review, continuation,
action, or effect at inspection. This does not establish resumed runtime
identity or TLS. No original or fresh unknown review was replayed. The fresh
case failed the live rejection and terminal-state criteria; offline evaluator
checks passed, and protected summary, model quality, and Insights export were
not established. The next diagnostic is limited to sanitized MCP failure
classification before the existing error normalization.

### December 16 fresh LangGraph v4 pilot: connection failure before HTTP

The operator verified tracing source `e009017a5a027b9fb21f452d12ca15fb1df2b054`
and image `sha256:ee9662ddf6e8d7972f22181f465ca1cce6e5f50399e4c8bc154753ea9486c605`
on active Foundry v4, selected at 100% by fixed-route readback without endpoint
authorization changes. Exact-source readiness and security passed separately,
including the native MCP 1.30.0 initialization failure regression.

One fresh no-summary `ORS-003` reached a pending proposal. The single rejection
returned API HTTP 503 with an unknown outcome. Correlated runtime logs showed
first-hop OBO and managed-identity token acquisition succeeding; Toolbox MCP
initialization reported `ConnectError` without an HTTP response. The compute
egress configuration showed platform-enforced partial inspection and default
allow, but no matching egress decision was available. Readback found a rejection
intent and unknown resume, with no committed claim, decision, continuation,
action, or effect at inspection. No unknown review was replayed.

The source comparison confirmed a trust configuration mismatch: the hosted
image sets `SSL_CERT_FILE` to the system CA bundle, but the direct Toolbox
HTTPX client using `trust_env=False` did not consume it. This identifies a
specific configuration defect, not proof that TLS caused the live
`ConnectError`. Test an explicit verified CA context while retaining
`trust_env=False`, with no change to proxy or egress policy, authorization, or
retry behavior. Confirm its effect with a fresh authorized case.

### December 16 fresh LangGraph v5 pilot: rejection passed

The operator verified active Foundry v5 and a 100% stable selector readback
for source `21fd53aa7517f68606646449ba8ab375feb1f637` and image
`sha256:86a4802ec48a470bb25e1989c831e788d2ce5e7a3b3cf10877fe860c843e896b`.
Exact-source [readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49938380799)
and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49938380955)
passed. The Linux hosted suite verified the configured CA, certificate and
hostname rejection, and fail-closed behavior with a missing configured bundle.

A fresh no-summary `ORS-003` reached a pending proposal and returned HTTP
200 on its single rejection. Correlated runtime logs showed successful
delegated Toolbox initialization and authorization, native saver connection,
lock, claim and continuation. Authoritative readback found one committed
decision, one claim, an acknowledged hosted resume, terminal rejection and
zero action, effect or ledger rows. The new build passed this rejection path;
the v4 exception did not establish the exact TLS failure. No prior unknown
review was replayed.

### December 16 fresh LangGraph v5 pilot: approval binding missing

The same hosted v5 artifact used API/Business image
`sha256:2720bed7c90e5f0ac200c36da60ad08cf55de5b734a919e81c496f0ae99330cb`
from source `4a8a57fedd5a1a0416bfa460e8d6684a03e32c0d`. A separate fresh
no-summary `ORS-002` reached a pending proposal. Its single approval returned
API HTTP 503 with an unknown outcome after first-hop OBO and the hosted token,
MCP initialization and HTTP 200 Toolbox call. The Toolbox result denied the
review before saver acquisition or claim; HTTP 200 did not imply authorization.

The verifier's exact projection returned no row. Authoritative readback found
the case payload's order and the matching same-tenant order and payment seed,
but no durable case-to-order association. Actor and handle bindings and
freshness at the attempt checked out. The configured pilot grant and roles
were present, which does not prove token claims. Source showed that only the
explicit summary path created the binding. At inspection the case had one
approval intent and an unknown hosted resume, with no committed claim,
decision, continuation, action, effect, or terminal state. The fresh approval
did not pass; no earlier case was backfilled and no unknown review replayed.

The candidate fix creates the association in the same transaction as a new
normal case when its validated order exists in the authenticated tenant.
Explicit summaries still require a matching order, unknown and foreign-tenant
orders stay unlinked, and idempotent repeats preserve the original link
state. The backend owner's isolated PostgreSQL suite passed, including the
normal submission and cross-tenant negatives.

### December 16 fresh LangGraph approval after the case binding fix

The operator verified 100% API traffic to revision suffix
`order-01fd6c73faef`, built from `01fd6c73faeff57d6b86ff7f333b8a42aff02258`
(project tree `294ec2249b831627e897d1521e84172dc161fc86`) with image
`sha256:21981147637ec75969d74e53e5103a8b88aa690ba06b6b4a1711790e336f240c`.
Foundry v5 and non-image API settings were unchanged. Readiness
[49943686213](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49943686213)
and security
[49943686323](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49943686323)
passed at that source, including 45 locked PostgreSQL-backed backend tests.
The operator also verified API and Studio readiness and anonymous HTTP 401.

A fresh no-summary `ORS-002` case had one valid linked projection, a pending
proposal, native checkpoints, and zero effects before approval. Its single
approval completed. Authoritative readback found one approved decision, one
review claim, one action claim, one action, one synthetic effect, one ledger
entry and one terminal record. The action was `partial_refund_10` for USD
18.50. Native checkpoint rows and the acknowledged hosted resume were
present. Approval trace evidence covers API start/database and first-hop
review OBO and HTTP success, not the exact parent/export chain of the native
review spans. No earlier case was backfilled and no unknown review replayed.

The existing scenario-v1 comparator, run on private evidence, passed
business and technical criteria for `ORS-002`. The independent v5
`ORS-003` rejection passed technical criteria with zero effects; its business
evidence is incomplete because exact proposal details were not captured.
Model quality is unverified for both. Protected-summary evaluation, live
hard-kill recovery and the full telemetry export, identity and TLS evidence
remain separate from these results.

#### Delegated review root-cause summary

- **Original incidents:** First-hop reviewer OBO succeeded; Foundry returned
  HTTP 500 and FastAPI surfaced HTTP 503 with an unknown outcome. Those
  statuses did not identify the failing component. Fresh v4 evidence located
  a connection failure at Foundry-to-Toolbox MCP initialization, before any
  HTTP response or checkpoint claim. The confirmed defect was that direct
  HTTPX ignored the runtime CA bundle with `trust_env=False`, unlike the
  working MAF Toolbox wrapper path. The historical certificate error itself
  was not captured.
- **Separate approval failure:** After the transport fix, the Toolbox call
  reached Business but approval still failed closed: the ordinary case
  creation path had not persisted the same-tenant order association required
  by the payment projection. Rejection did not require that projection.
  The summary-only binding condition was shared with MAF, not a difference
  in identity or a LangGraph checkpoint defect.
- **Resolution:** `21fd53aa` explicitly supplies the verified runtime CA
  context in `hosted-agent/src/order_resolution_langgraph/toolbox.py`, keeping
  ambient proxy settings disabled. `01fd6c73` reuses transactional binding in
  `backend/app/order_resolution/{service,persistence}.py`. No identity,
  permissions, or authorization changes resolved either failure. The fresh
  rejection and approval readbacks above confirm the fixes on those paths;
  the original unknown outcomes were not replayed.

### December 16 LangGraph acceptance evidence review

- **Live scenario evaluation:** The authorized pilot submitted each fresh
  scenario-v1 case or variant once on API `01fd6c73` and hosted v5. Studio and
  PostgreSQL evidence passed the checked-in business and technical comparator
  for all four scenario IDs below. Model quality was not evaluated in these
  runs. The failure terminal count uses the durable `resolution_failed`
  event, not the success-only `hosted_workflow_finished` marker.

  | Scenario v1 | Time (December 17, UTC) | Authoritative result |
  | --- | --- | --- |
  | `ORS-001` | 01:44:14-01:44:23 | Completed without review; one action claim, action, ledger entry, USD 7.90 synthetic refund and terminal event. |
  | `ORS-006` | 01:35:50-01:36:02 | `policy_evidence_missing`. |
  | `ORS-007` | 01:45:03-01:45:11 | `policy_evidence_conflict`. |
  | `ORS-008` | 01:45:17-01:45:51 | `policy_evidence_invalid` for digest-invalid, expired and non-applicable inputs. |

  Each failed case had no proposal, decision, action claim, action, ledger
  entry or effect, and exactly one durable terminal event. No historical
  request was replayed.
- **Checkpoint security:** The read-only PostgreSQL inspector verified the
  direct Entra role mapping for the Agent Identity and the restricted
  checkpoint grants. The inspection connection used `verify-full` TLS. The
  fresh `ORS-006` persisted native checkpoints, but 372 scoped activity/TLS
  samples did not observe a matching active runtime connection. The inspector
  connection and the rows written are not direct evidence of the live
  runtime session's principal or TLS. PostgreSQL `log_connections` was on,
  but no diagnostic setting was present to establish exported connection
  evidence.
- **Recovery:** The exact scenario-v1 `ORS-005` window is after decision
  commit and before native resume acknowledgment. The isolated local
  FastAPI/PostgreSQL hard-kill fixture covers that window with one effect.
  No supported operation was found that interrupts only a fresh deployed
  Foundry invocation at that boundary without risking other sessions or
  state. No live fault was injected. Prior live ORS-002 resume and its
  single effect do not establish crash recovery.
- **Protected summaries:** Both serving API summary flags are off. The
  selected Toolbox version and its OBO connection include payment and
  `Payments.Read`, and the pilot has the applicable payment grant and
  supervisor role. But the existing read-only startup validator found
  that the API database role lacks `SELECT`/`INSERT`/`UPDATE` on
  `order_resolution_hosted_tool_runs` and `SELECT`/`INSERT` on
  `order_resolution_tool_executions`. Flag-only enablement would fail
  startup validation and would also mount the separate `/api/order-tools`
  surface. Order additionally lacks the selected tool, `Orders.Read` on
  the connection and pilot, and a human OBO start in the current
  implementation. No grants, flags or
  routes changed. No evaluation-v1 protected payment allow (`ORS-007`),
  payment denial (`ORS-009`) or order allow (`ORS-010`) was verified.
- **Model evaluation:** Evaluation v1 `ORS-007` (payment) and `ORS-010`
  (order) passed the existing real-model routing and quality checks using
  approved synthetic tool results at `6bfbe58`: each selected one expected
  tool, scored 5/5 for relevance and groundedness, and passed both binary
  criteria. The generator and judge used the same model deployment. This
  is not an independent judgment, a hosted-graph outcome, or a protected
  read. Scenario v1 uses the same IDs for different cases.
- **Telemetry:** The selected Foundry project has a managed-identity
  Application Insights connection; the serving API revision ran with
  `TELEMETRY_MODE=local` and no Application Insights or OTLP exporter
  environment reference. The ACA console evidence covers selected API and
  hosted review phases, not the complete exported parent chain. The
  scoped App Insights query at 01:29 UTC on December 17 returned HTTP 403
  `InsufficientAccessError`. It returned no data, not a zero count. Export,
  exact end-to-end span correlation and exported-payload privacy for the
  selected live cases remain unverified. Local privacy tests passed.
- **Parity:** The [source review](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md#source-review-framework-differences-and-open-parity-items)
  distinguishes native graph mechanics from observable tool-timeline and
  model-role differences. A Studio panel, a trace span and a durable tool
  observation are distinct evidence.

### December 16 LangGraph Alice and Bob provisioning

The two signed-in test accounts could load Studio but received HTTP 403 on
their first live submissions. The serving LangGraph API had enabled
`Workflow.User`, `Order.Support`, and `Order.Supervisor` role definitions,
but neither account had an assignment. The existing per-user Studio-to-API
grants included all three workflow scopes; the two downstream grants were
absent for both personas.

The locked MAF API readback confirmed `Workflow.User` with `Order.Support`
for Alice and with `Order.Supervisor` for Bob. Both had principal consent
for API-to-Blueprint and for MAF's shared review/payment connection.
Do not copy the latter scopes verbatim: LangGraph's selected policy gives
Alice `Orders.Read` only at Business and Bob `Orders.Read`, `Payments.Read`,
and `workflow.approve`. The shared Studio-to-API admission scope is separate.

Azure application deployment uses existing registrations and does not
reconcile human assignments. The designated pilot's separate identity setup
did not include these two test personas, so a working pilot and defined app
roles hid the omission. The [LangGraph access reconciler](../../golden-paths/workflows/langgraph/order-resolution/deployment/applications.md#provision-existing-alice-and-bob-accounts)
now previews and applies only the selected per-user roles and consent against
the exact isolated `app_users` deployment. It does not configure or use MAF.
The LangGraph preview returned four missing role assignments and four missing
principal grants; a preview against the locked MAF deployment refused the
target. Apply and directory readback verified those eight changes on
LangGraph only. Existing Studio grants were unchanged. This is not live
workflow acceptance, and the eight passing Studio rule checks did not submit
workflows. The protected summary paths remain disabled.

### December 16 LangGraph cross-account review

After fresh sign-in, Alice submitted both no-summary cases to Pending. Bob
could open each case, but approval and rejection both surfaced the API's
`hosted_authentication_failed` response. The serving
[`ResponsesClient`](../../golden-paths/workflows/langgraph/order-resolution/backend/app/order_resolution/responses/client.py)
and [bridge](../../golden-paths/workflows/langgraph/order-resolution/backend/app/order_resolution/responses/bridge.py)
map Foundry HTTP 401 to that error. This was separate from the earlier API
admission 403 and from the pilot's historical HTTP 500/503 incidents.

The serving endpoint's `AgentBlueprint` policy retained a one-principal
pilot allowlist that excluded Bob, despite his exact API roles and delegated
grants. The working [shared MAF reference](../../golden-paths/workflows/maf/order-resolution/docs/identity-flow.md#assigned-reviewer-and-isolated-poc)
does not use its former single-user filter. The LangGraph fix was narrower:
add Bob alone to the existing list. The full policy readback confirmed the
prior principal, tenant, audience, allowed API client, `access_agent` scope
and workload authorization scheme were preserved. No additional roles,
scopes, runtime release or MAF changes were made.

On the same hosted v5 and API release, Alice created two separate fresh cases
and Bob reviewed each once. Both accounts read the persisted outcomes
through Studio: `ORS-002` was approved and completed with one verified
USD 18.50 synthetic refund; `ORS-003` was rejected with no verified applied
action. The [Studio store](../../golden-paths/workflows/langgraph/order-resolution/backend/app/order_resolution/studio_store.py)
only projects action records joined to verified effects for the current
proposal. The two earlier attempts were not replayed; their cases still read
Pending. The direct PostgreSQL inspector rejected the current caller, so
independent journal/ledger counts and this run's runtime principal/TLS were
not verified. The eight isolated rule checks are separate. Protected summaries
remain disabled; live crash recovery and exported trace evidence are unchanged.

### December 17 LangGraph operational evidence

An existing read-only inspector authenticated with an explicitly selected
subscription and independently reconciled the two prior cross-account cases.
The approval has one decision, one action, one ledger entry and one USD 18.50
refund effect; the rejection has one decision and zero actions, ledger entries
or effects. Each has one terminal event. These observations supersede the
earlier inspector-access limitation; they do not prove general exactly-once
behavior or constitute a new execution.

The deployed Foundry AgentIdentity matches the PostgreSQL runtime role mapping.
Catalog inspection confirmed the expected checkpoint grants, no runtime DDL
or deletion privileges, and no application-database access. The inspector
connected using `verify-full` and TLS 1.3. The server requires TLS 1.2 or
later, and the hosted connector is configured for `verify-full`, but a bounded
sample observed no runtime connection. Actual runtime-session TLS remains
unverified.

The deployed post-claim, pre-continuation recovery window was not induced:
existing disabled fault controls do not intercept that native claim boundary,
and terminating shared processes could affect other cases. The earlier local
hard-kill fixture remains local evidence, not proof of deployed recovery.

A read-only workspace query found Foundry request records despite the earlier
App Insights 403. The API remains configured for local telemetry; the records
do not establish cross-boundary trace correlation or exported-data privacy.
Two live model evaluations passed with synthetic tool projections; the same
model generated and judged the outputs, and neither test exercised live
protected reads.

The API managed identity was subsequently granted Monitoring Metrics Publisher
on the isolated Application Insights resource only, for Entra-authenticated
ingestion. The API telemetry credential selection was corrected in the draft
source to prefer its existing managed identity without changing global SDK
identity selection. No exporter configuration or API release was changed;
export, correlation and privacy remain unverified.

The protected-summary candidate remains disabled in the live deployment. An
independent source review identified legacy-tool authorization,
failure-reconciliation and no-summary regressions when its opt-in flags are
enabled. Subsequent local analysis confirmed that paired flags expose a
workload-bound legacy payment read without the delegated Business scope check
and can break seeded no-summary requests in assigned-reviewer mode. The
delegated failure-reconciliation issue was also reproduced locally. Follow-up
`75c1f1d` separates native summary activation from the legacy routes and
grants, and reconciles the actual delegated request without replay. Independent
follow-up review found no significant issues. These source corrections were
not yet deployed or verified live; no live exploit or affected enabled
deployment was observed.

For the planned delegated order-summary start, the isolated Blueprint endpoint
allowlist was updated to include only the verified Alice principal in addition
to the existing Bob and pilot principals. Readback preserved its other
authorization restrictions and the v5 route. The required order-only
Toolbox connection and live summary validation remain outstanding.

Alice's signed-in Studio later showed submission-policy and history timeouts,
including after one policy retry. Anonymous web and proxied API requests
returned promptly with their expected status codes. Source and deployed CSP
inspection identified an incompatibility between MSAL's default iframe fallback
and the existing framing restrictions; it is a plausible cause, not a proven
explanation of this particular timeout. The draft source uses access/refresh
token cache lookup and offers explicit same-account sign-in when interaction
is required, without weakening CSP or replaying workflow mutations. Web-only
revision `lgors261215-web--0000001`, built from `ce7f3e7`, was deployed with
the API unchanged. After a reload, Alice's signed-in history and submission
policy loaded. This confirms the observed recovery, not the precise cause of
the earlier timeout. A fresh workflow submission was not dispatched because
browser interaction was interrupted; the previous cross-account outcomes
above remain separate evidence.

### December 17 native-summary prerequisites and cold-start correction

The isolated order-only `AgentOnBehalfOfUser` project connection was created
and read back against the existing Business MCP endpoint, requesting only
`Orders.Read`. Immutable Toolbox v2 separates the order tool from the
unchanged payment/review connection and its exact two-tool allowlist.
Blueprint declarations and enumerated inheritance now include `Orders.Read`
alongside the existing payment/review scopes, with no inherited application
roles. Existing user consent and persona roles were not broadened. The
serving hosted version still pins v1 at this checkpoint: configured
prerequisites are not a live protected-read result.

The source-only Studio correction at `774e4f9` replaces the 15-second
history, pagination and submission-policy deadline with one shared,
bounded 60-second deadline. It retains cancellation, manual retry,
stale-response suppression and fail-closed submission controls; it adds no
automatic retries, write replay, replica changes or infrastructure. The
three new cold-start regressions failed on the old source; focused unit,
isolated browser, build and CSP checks passed on the correction. Anonymous
requests also exceeded the old deadline, and platform activation-to-start
was observed at about 29 seconds; warm probes were subsecond. These
observations isolate a token-independent latency boundary, not the cause
of every earlier Alice/Bob timeout. Live remediation remains to be verified
after the web release.

The web-only release subsequently deployed source `774e4f9` as revision
`lgors261215-web--0000002`, with image
`sha256:82a6f16759a8ec02a2290faf56b6bfc093efebb3b3bdaa9ed599e2a07d056a34`
at 100%. The served JavaScript matched the built image. Non-image
configuration, identity, security headers and 0–2 replica bounds were
preserved; root `200`, proxied health `204` and anonymous history `401`
passed. Bob's refreshed, signed-in page loaded history and submission policy.
Alice's refreshed page remained at **Completing sign-in** during observation;
the same authenticated recovery is not claimed for her. Neither observation
submitted a workflow or established a protected tool result.

API and hosted candidates were built from a clean Git archive of
`570667c40fc02db26a75cf65c6dd55aa8785ea77`, which passed all 31 existing PR
checks. The later Studio-only commit does not change those components.
Registry readback verified the API OCI index
`sha256:b88d9ec152a3fbeb4729d16226cad0e902287c201fc1d5d2c952a812a4ed1279`
and hosted OCI index
`sha256:07500fddb77f5b11189167a8c8a2634d688ff574afac4d413756e1f538289b44`,
including their Linux AMD64 manifests. The first provenance check compared
an OCI index ID with a platform configuration digest and correctly stopped;
read-only reconciliation established the descriptor types and matching
registry index, without repeating either push. Image publication is not
deployment evidence.

Hosted v6 was then created once and verified active, with the exact archived
definition, Toolbox v2 and the separate order label. Foundry added three
metadata fields naming the verified Toolbox/version; read-only reconciliation
compared those exact values alongside all journaled inputs before promotion.
The stable route was changed once to v6 at 100%; endpoint authorization,
Blueprint and instance identity fingerprints were unchanged. The API was
still on its prior image with summaries disabled at this checkpoint.

The pre-release PostgreSQL inspection found the server Ready, no active
database sessions or checkpoint locks, and no eligible recoveries or claimed
or unknown business effects. Seventeen existing cases include seven
historical pending cases; five unknown and two rejected remote resumes
were not retried. No observed active database drain does not settle those
remote outcomes or authorize replay.

An independent 15-second server-side sample later observed the existing API
writer's pooled connection using TLS 1.3, excluding the inspector. Role
mapping, attached managed identity, outbound-address membership and unchanged
serving revision corroborated the attribution. This does not demonstrate
client hostname verification, a specific request, the hosted checkpoint
AgentIdentity's transport, or TLS for a later API revision. Hosted runtime TLS
remains unverified until separately observed.

The reusable provisioning follow-up at `eee27f3` preserves the existing exact
persona matrix but now requires and verifies an explicit subscription on every
CLI operation. Its isolated fixture reproduced a PowerShell `-WhatIf`
property-projection failure; explicit script-block reads preserve preview
without writes. Offline checks cover exact assignments and principal-only
grants, idempotency, partial-grant reconciliation, other-user preservation
and rejection of wrong targets or broader consent. The
[reusable payload guide](../../golden-paths/workflows/langgraph/order-resolution/deployment/protected-summary-provisioning.md)
records split connections, immutable Toolbox versions and the two separate
Blueprint permission collections. The existing infrastructure CI job runs
the fixture without Azure access; this adds no deployment gate or consent.

### December 20 LangGraph acceptance evidence and discovery isolation

Native MCP result validation can list every source on a shared Toolbox
endpoint after a successful call. The hosted release pins an immutable
order-only endpoint so order discovery no longer requires payment/review
consent. Alice's verified payment denial was at the Toolbox/Entra consent
boundary, not a Business API role denial; no grants were broadened. The
generic unknown-outcome warning still applies, so the case must not be replayed.

The POC uses isolated native checkpoint recovery evidence; the exact
deployed post-decision/pre-acknowledgment kill remains a Prototype check.
Current dispositions, evidence limits and remaining work are maintained
only in the [LangGraph acceptance tracker](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md#acceptance-tracker).
No new gates were added.

### December 20 LangGraph delegated API test authentication

Studio cannot repeat an idempotency key. The
[delegated API test authentication standard](../standards/delegated-api-test-authentication.md)
and [LangGraph procedure](../../golden-paths/workflows/langgraph/order-resolution/deployment/applications.md#authorize-the-azure-cli-as-the-delegated-api-test-client)
use a named client, the API's own scopes, a read-only preview, explicit apply,
exact readback and scoped revoke. The existing LangGraph infrastructure job
runs the reconciler's offline fixture; this adds no maturity gate.

The authorized live change added exactly one Azure CLI pre-authorization
entry. Readback found other API settings, grants, role assignments and
owners unchanged; a later preview was a no-op. No service principal,
downstream permission or persona change was made. Requesting fewer scopes
still returned all authorized scopes; missing-scope testing is separate
from role denial. The first delegated GET after idle timed out without a
write. Live case results and evidence boundaries belong in the
[single acceptance tracker](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md#acceptance-tracker).

### December 17 tenant-bound persona provisioning

Read-only live probes found that `az ad` rejects `--subscription` and that
`az rest --subscription` on a non-ARM Microsoft Graph URL does not reliably
bind the Graph credential to the selected subscription's tenant. The fix
requests the Graph credential for the explicit subscription, verifies its
subscription and tenant against the selected subscription, and sends the
Graph authorization header only in process memory, with redirects disabled.
It does not switch the shared CLI default.

The existing offline provisioning fixture passed, covering preview,
WhatIf, scoped changes, idempotency and fail-closed mismatches. The live
probes were read-only; neither the updated live preview nor live apply was
exercised. No new gate was added.

### December 17 Alice protected-summary starts

One fresh `ORS-002` order-summary case and one separate payment-summary
case were submitted for Alice. Both POSTs returned HTTP 503 with unknown start
outcomes; neither operation was replayed. The root-correlated order
`get_order_summary` succeeded at Business, but independent database readback
found start `UNKNOWN` and a native `tool_stage` error before policy, proposal
or review, with zero effects. The same live trace included a platform
`tools/list` HTTP 500 and JSON-RPC `-32006`. A local image fixture using
pinned MCP 1.30.0 showed a successful `tools/call` followed by a failing
`tools/list` 500 propagating an error. This is a consistent hypothesis, not a
confirmed platform root cause or proof that the local image matches the
deployed binary.

The payment platform `get_payment_summary` call returned HTTP 500, category
`unknown` and RPC `-32006`. Independent readback found one distinct case
with the intended owner, order and `payment_summary` intent, status `created`,
an incomplete execution, acknowledged conversation and start `UNKNOWN`.
There were three native checkpoints, eight writes and three blobs; the
`tool_stage` contained a generic delegated-business-read `RuntimeError`,
before policy or HITL. Both Alice cases had zero decisions, continuations,
actions, ledger entries or effects. In the reported 20:13:40–20:17:30
root-and-case-matched exported telemetry set, there were zero Business read
events and zero native payment-call spans. This does not establish that no
physical Business call occurred; an actual payment denial remains unverified.
Both Alice content references joined one-to-one to stored content records;
the synthetic request keys matched the expected types, and selected
credential, email and JWT patterns returned zero matches. No raw content
was persisted by the evidence collection. These bounded checks do not prove
complete privacy.

A bounded payment stream contained 146 frames matching both the
Azure Monitor exporter namespace and `Forbidden`, without explicit numeric
401/403 or known authentication-exception classes. Frames need not be
distinct events. Exporter auth mode, identity, status and root cause remain
unverified; do not infer a missing grant or that the exporter caused the tool
failure.

Read-only inspection confirmed that the existing v6 Toolbox v2 labels, OBO
connection bindings, scopes and endpoints match the intended split. This
does not prove consent or exclude a platform failure. The generic RPC spans
did not reveal nested errors. Use the existing private correlation evidence
for platform/service-owner diagnosis, without publishing trace identifiers
or replaying unknown operations.

### December 17 native-summary release and bounded export

The API-only release deployed the archived `570667c` API OCI index
`sha256:b88d9ec152a3fbeb4729d16226cad0e902287c201fc1d5d2c952a812a4ed1279`
as a new Running/Healthy revision at 100%. The native summary flag is true
and both legacy flags remain false. Azure Monitor replaced local telemetry,
using the existing API managed identity and a connection-string secret
reference; `DEPLOYMENT_REVISION` now identifies the running archived source.
Readback verified those four environment changes and the image, with
non-selected configuration, identities, ingress and 0–2 replica bounds
preserved. No database migration or grant change accompanied the release.
The [release record](../../golden-paths/workflows/langgraph/order-resolution/deployment/applications.md#december-17-native-summary-candidate)
also identifies hosted v6/Toolbox v2 and the independent Studio image.

The operator journal acknowledged the one update. A subsequent verifier
error was a local PowerShell case-insensitive variable collision; read-only
verification after correcting the script reconciled the deployed state
without repeating the write. The initial active-only revision listing
omitted the old API revision; an all-revision read later found it inactive
and stopped, not deleted. Rollback requires separate authorization and
verification of that retained revision's configuration or a new revision
of the prior image, not an assumed immediately available old route.

A real anonymous `401` probe exported one correlated `AppRequests` row
with the supplied parent. Query, bogus bearer, custom-header, baggage and
tracestate canaries were absent from the queried telemetry and console
logs. The
[bounded export record](../../golden-paths/workflows/langgraph/order-resolution/docs/observability.md#december-17-bounded-api-export-evidence)
lists actual retained fields and limits. API export is demonstrated;
subsequent authenticated evidence below remains separately scoped.

Both Alice and Bob subsequently displayed signed-in Studio history and
enabled submission. Alice's earlier sign-in-completion state cleared
without an additional auth change; no persistent auth bug was reproduced
or speculatively patched. This is read-only interface evidence, not a
protected-summary result or proof of every prior timeout's cause.

After the initial unavailable confirmation, the user explicitly approved
four individual fresh `ORS-002` summary submissions, each stopping before
human review or any refund. Bob submitted order and payment once each.
The order invocation exported an actual Business `get_order_summary`
success after authorization and typed result validation. Independent
readback found the order intent, all four operations acknowledged, six
native checkpoints including HITL, and zero decisions, continuations,
effects, actions or ledger entries. Pending alone was not counted as tool
success. Bob's payment invocation also exported a root-correlated Business
`get_payment_summary` success after scope, supervisor and case checks.
Independent payment readback likewise found one request, four distinct
acknowledged operations, six checkpoints including HITL, and zero decision
intents, decisions, continuations, actions, ledger entries or effects.

Alice's initial browser selection could not be verified after policy retry.
Each separately authorized summary was later submitted once; their
[outcomes](#december-17-alice-protected-summary-starts) are recorded
above. No decision or financial action was authorized for these checks.

A 120-second, approximately 10.8-Hz PostgreSQL sample overlapping Bob's
order request observed the actual checkpoint AgentIdentity on the separate
checkpoint database using TLS 1.3 and the expected cipher. The connection
lasted about four seconds, enclosing the native checkpoint timestamps.
New-release API writer sessions also used TLS 1.3. The selected v6 identity
matched the checkpoint role mapping on readback. Server-side SSL statistics
do not establish the client's configured CA/hostname validation, and no
Business-reader session was observed; a sufficiently brief connection
could have fallen between samples.

Effective grants matched the documented writer and eight-table Business
reader lists; native tables were migration-owned and runtime roles had no
cross-database access, persistent DDL, ownership or broad membership.
PostgreSQL default `TEMPORARY` remained effective, so no claim of denied
temporary-table DDL is made. No database ACL change accompanied this
verification. Prior approval/rejection still reconcile to one USD 18.50
refund and zero effects respectively, one terminal event each. The exact
deployed crash window remains unverified for the previously recorded
shared-process safety reason.
The final snapshot separately identified the prior USD 7.90 automatic
refund; it was not an approval refund or a new effect from the Bob cases.

Exported parent joins prove part of the API/Foundry/hosted/MCP chain, with
the actual Business success recorded separately. Missing immediate
parents and absent graph/tool/effect markers prevent a full-chain claim.
Bounded authenticated-record and console pattern scans found no
credential or consent-URL matches. Each native tool-content reference was
then joined to one stored `AppGenAIContent` record by content, trace and
span IDs. Aggregate-only classification found synthetic tool arguments,
empty other inspected content fields and no selected credential/email/JWT
patterns. Their exact argument shape matched `ReadRequest` with only
case/order/run identifiers under `request`. The table reports 90-day
retention; protection status was absent from both queried ARM API versions
and remains unverified. This bounded
classification is not full content-privacy attestation. See the
[authenticated telemetry evidence](../../golden-paths/workflows/langgraph/order-resolution/docs/observability.md#december-17-authenticated-workflow-evidence)
and [summary disposition](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md#protected-summary-acceptance-disposition).
Studio rule checks and model-with-fixture evaluations remain separate.
Executed graph/tool spans exist in the source and are supported by the
pinned exporter; absent exported markers are not evidence of an inherent
native limitation. Effect spans are not expected from the undecided cases.
The remaining technical boundary is actual hosted AgentServer export
configuration/delivery, not whether the graph ran.
The supported logstream read of the existing v6 session returned Stopped
and EOF without application frames. The configured project-managed-identity
Insights destination and exact-scope ingestion role matched; no missing
grant or destination mismatch was evidenced. A stopped stream cannot
attest runtime exporter configuration or error absence. The next bounded
check needs an independently authorized active session; no restart,
reserved-environment override or competing exporter was introduced.

All 31 existing PR checks passed on source `cf8cd4c`, including the Linux
PowerShell provisioning fixture:
[readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/50130607963)
and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/50130607928).
Later records-only changes require their own exact-head readback. PR #70
remains draft/unmerged; MAF source and environment were not changed.

### ORS-005 continuation recovery

A process interruption after the review claim could leave the original
decision committed while graph continuation and effect acknowledgement were
incomplete. The cause was a missing coordinated pre-effect recovery path, not
proof that the original decision should be submitted again. The API now records
the original workload invocation and rotates a fenced continuation; the
runtime uses a shared case lock, verifies the waiting checkpoint, and does
not automatically take over after an effect starts. See the
[callback contract](../../golden-paths/workflows/langgraph/order-resolution/docs/technical-specification.md)
and [runtime flow](../../golden-paths/workflows/langgraph/order-resolution/docs/technical-flow.md).
At `b5b4937`, a local hard-kill fixture with real FastAPI and PostgreSQL 17
produced one recorded decision, one effect and one terminal event under two
competing recovery workers. Delegation was fixture-seeded. **Lesson:** fence
recovery against stale continuations and preserve authoritative decisions;
live ingress, identity and stored Responses recovery remain unverified.

### MCP cold start

A Business fixture once exceeded its client timeout before a database read.
Bounded diagnostics showed that first-use FastMCP imports can stall the shared
event loop, but did not prove the cause of the original longer timeout. Two
separate synthetic cohost first calls took 9.734 and 1.156 seconds against a
10-second client timeout. No timeout or production behavior was changed.
**Lesson:** measure cold paths separately and preserve timeouts and
authorization until the cause is established; deployed cohost timing with
real Entra, managed identity and TLS remains unverified.

### Hosted privacy and image provenance

The provisional SDK emitted conversation identifiers in logs; the runtime
now applies privacy controls at logging and tracing boundaries. Synthetic
canary tests passed locally and in the built Linux image, but do not prove
every SDK path or Azure export. The first Windows-archive image matched source
only after line-ending normalization, not byte-for-byte. A subsequent LF Git
archive at `b5b4937` matched all 30 hosted files against Git blobs before
building local image ID
`sha256:bc022389d06f4aafee896217b3a00bb842ecdc857d6337a13583db8edfdb7235`.
It is a local image ID, not a registry manifest digest. **Lesson:** exercise
real SDK emission paths with synthetic secrets and distinguish Git bytes,
build context and registry provenance; live export and publication are open.
See the [runtime privacy flow](../../golden-paths/workflows/langgraph/order-resolution/docs/technical-flow.md)
and [deployment runbook](../../golden-paths/workflows/langgraph/order-resolution/deployment/README.md).

### Integration evidence

Integrated the hosted runtime and its PostgreSQL-backed recovery fixtures
with the matching FastAPI continuation contract. The new exact-head
`langgraph-hosted` CI job builds its locked image and exercises local
runtime, privacy and recovery fixtures; hosted and live identity claims
remain pending their own evidence.

At source `a281bd0`, 18 hosted package tests and 30 integration tests passed
on local Windows/Python 3.12 with isolated PostgreSQL 17 and a separate
FastAPI environment. They covered synthetic-canary SDK privacy, graph
milestone mapping and a hard kill after review claim, followed by concurrent
recovery with one effect and one terminal event. Delegation was fixture-seeded;
live ingress, identity, Toolbox, TLS, stored response recovery and Azure
telemetry export remain unverified. An independent API-only Compose smoke at
the same source passed migration, health, anonymous denial and Studio entry.
The integrated fixture also checked real API `workflow-event/2` projections
for node order, phases, states, callback provenance, paired invocation and
executor-instance IDs, and aware timestamps across approval, rejection and
crash recovery.

Integrated the FastAPI pre-effect review recovery contract at `7cc5f7cc`.
All 43 backend tests passed locally after applying migration `0014` to
isolated PostgreSQL 17. Tests covered unauthorized recovery, stale
continuation rejection, concurrent claims, and the effect/recovery race.
The paired hosted runtime crash exercise was subsequently verified locally,
as recorded above; deployed recovery remains open.

At application source `cd1da369`, two local in-process FastAPI/Business
cohost runs used synthetic signed identities and fresh PostgreSQL 17
containers with a distinct SELECT-only reader. Mounted REST, native MCP and
metadata exercised allowed and denied scope/role/case paths. First MCP calls
took 9.734 and 1.156 seconds against the existing 10-second client timeout;
this is not a latency distribution or proof of an earlier timeout's cause.
The test substituted a synthetic signing key and local database connection
for Entra discovery, managed-identity acquisition and TLS; production
cohosting, actual network transport, Toolbox and Azure remain unverified.

Integrated the Responses failure-message parser. Focused synthetic transport
tests passed, including rejection of missing or mismatched authority bindings,
ambiguous non-replay and malformed failure messages. The local adapter was
observed only with storage and background processing disabled. Deployed
stored/background reconciliation remains unverified until the conversation,
response and operation metadata are exercised together; unmatched evidence
does not become a terminal failure.

Integrated the FastAPI boundary and its Responses transport regressions.
The independent source copy passed 36 locked backend tests on Python 3.12
and PostgreSQL 17; two subsequent local wire/replay tests passed without
changing image inputs. The exact-head CI evidence map now requires the
LangGraph backend shard. In a standalone Docker Compose copy, images built,
PostgreSQL migrations applied, the web entry point returned `200`, proxied
health returned `204`, and an anonymous protected case read returned `401`.
The API ran as non-root. Native policy-failure mapping and deployed OBO
remain unverified. Business cold-start diagnostics isolated first-use
FastMCP imports before database entry, but did not explain the original
long timeout; no timeout or runtime behavior changed. Real cohost
cold-start remains unverified without the required HTTPS and Entra
configuration, distinct reader identity, and verified database TLS.

Integrated the authorized Azure foundation and scoped preview, standalone
Business service, Studio, and evaluation/telemetry source handoffs. Added
exact-head CI jobs for local Bicep compilation and offline evidence tooling.
The integrated Bicep compile, preview-script parse and 11 evidence-tool
tests passed without contacting Azure resources. The Business lock exported
unchanged; the first local locked run installed hash-verified wheels from
the package mirror but timed out during one concurrent MCP test. The
bounded repeat passed all 28 tests and lint. The independent Studio copy
built and passed CSP, lint, format and all 282 unit tests with two workers
and a 20-second test timeout. Neither fixture suite establishes real
workflow-node mapping. The API-only Compose smoke is wired to migrate,
start, check health and anonymous denial, and exercise the web entry point.
Native runtime execution, Business cohosting against PostgreSQL, PR security
scans, configured-model results and exported telemetry remain separate gaps.

Started the independently packaged LangGraph Order Resolution sibling from
`e1e0d5f`, without changing the accepted MAF runtime or authoring-playbook
ownership. Added project entry points, a 4+1 architecture, business acceptance
requirements and an explicit parity/evidence matrix. The catalog and tracker
identify this as an integration candidate, not an accepted Golden Path.
Added loopback-only Compose and explicit local environment examples without
legacy file-checkpoint storage. LangGraph Business, frontend, isolated-browser and
independent Compose-build jobs use their own project paths; existing MAF jobs
are preserved. The already-selected exact-head CI security check now requires
those named jobs, with regression coverage rejecting MAF-only evidence.
CodeQL extraction coverage explicitly includes LangGraph Business and Studio; recursive
dependency and secret scans continue to cover the whole candidate.

The selected scope is POC source integration and local/CI verification.
Component-owned runtime, API/Business, Studio, Azure/identity and evaluation
handoffs remain required before integrated acceptance. No Azure resource or
identity write, live submission, PR creation or merge is authorized by this
record. Local foundation checks passed: Factory suite (61 tests, one
unselected application-adapter skip), Ruff lint/format, the selected two-file
Factory mypy target, Markdown file links, YAML/Compose configuration and
structural preservation of every existing CI job. The first suite invocation
used the wrong working directory and failed imports; the documented
`factory/verification` invocation resolved that error.
Functional, security, evaluation, telemetry and deployment results
remain separate; MAF acceptance does not establish LangGraph parity.
## 2026-12-16 - Knowledge Agent incomplete POC candidate

Added a standalone ordinary Foundry Projects SDK prompt-agent candidate under
`golden-paths/agents/knowledge-agent`, with its comprehensive delivery plan,
explicit-tenant read-only preflight, delegated MSAL/Django web boundary,
operator-only SharePoint fixture preparation, native foundation Bicep and
credential-free CI. Source ACL enforcement remains a native Search requirement,
not an application-owned ACL filter or app-only retrieval fallback.

Local checks exercise the installed SDK definition and synthetic identity,
session, URL, CSRF, permission-error and no-replay boundaries. Four first-party
PDF fixtures were reproduced from immutable MIT sources with byte hashes;
financial derivatives have real image-only pages and inspected tables.
Two Operations Office fixtures, native data-plane/guardrail/channel setup,
evaluations and telemetry export remain incomplete.

The selected target has enabled Conditional Access, which the indexed
SharePoint ACL connector documentation excludes. One authorized empty-library
creation failed with 403; authoritative readback found no matching library,
and no document or ACL was changed. The required CLI scope request separately
returned AADSTS65002, requiring a supported dedicated provisioning client and
actual operator sign-in/consent rather than a retry. No such client/grant was
created. Native Teams documentation also excludes citations for published
agents; voice end-user IQ delegation remains unverified. No fallback or tenant
policy weakening was applied, and no existing environment was changed.

See the project [evidence and live gaps](../../golden-paths/agents/knowledge-agent/verification/README.md).
Offline review/tests and template compilation do not establish independent
live Phase 1 acceptance. The intended PR remains unmerged; no PR assessment
is generated.

The first hosted Windows/Linux offline workflow, Linux runtime audit and
project secret scan passed. CodeQL then flagged the asset handler's
request-derived path expression despite its exact-name guard. Asset requests
now select only literal server-owned file paths; HTTP tests cover valid assets,
unexpected names and traversal rejection. Current head evidence is retained in
the draft PR, separately from independent review and live acceptance.

## 2026-12-15 - Previous POC environment retirement

The owner separately authorized retirement of the previous isolated POC resource
group, while preserving the accepted Golden Path environment. A pre-deletion
inventory and dependency review found no old-environment references outside
the group in the accessible subscription and Foundry projects inspected.
External application registrations and grants were retained. The deletion was
submitted once, and Azure confirmed the resource group absent at 21:18 UTC.
The private inventory and identity snapshots remain outside the repository.
Provider-managed soft deletion and retention were not assessed.

After deletion, the accepted frontend returned HTTP 200, API health returned
204, and an authenticated database-backed case-history read returned 200.
PostgreSQL reported Ready. Foundry routing remained at version 3 and 100%;
Toolbox version 2 and its delegated connection still target the accepted API.
The accepted API and Blueprint identity assignments and delegated grants
matched the pre-deletion snapshot. This is configuration and read-path
evidence, not a new end-to-end agent invocation or business acceptance run.
The accepted live recovery and bootstrap limitations remain unchanged.

## 2026-12-15 - Order Resolution POC acceptance and closure

The owner reported completion and explicitly accepted the manual business
testing results and documentation baseline `8559611` for [PR #69](https://github.com/ppenumatsa1/agent-blueprints/pull/69).
This records business sign-off, not a new live execution or a reconstructed
per-scenario result. The root and project README indexes and the manual
guide match the final workflow and retain the accepted structure.

The reported Test Tools and refresh defects are fixed in frontend source
`f79623e`. The held-submission Chromium regression verified opening and
approving a started demo while another was still starting, and rejection
after the batch resumed. The isolated Azure SPA serves the corrected bundle;
smoke returned `200` for the page, `204` for proxied health, and `401` for an
anonymous protected read. The healthy serving API remains at source
`c60ef3c`. The owner configuration supports submission, self-review, and
order and payment summaries without changing Alice or Bob's access or
relaxing assigned-reviewer behavior outside the isolated POC.

At frontend source `f79623e`, [existing CI](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49611189861)
and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49611189905)
passed, including the isolated deterministic evaluation at 10/10. This is
not live model-quality evidence. The owner accepted the
[three technical dispositions](master-checklist.md#current-work): defer the
unverified live sequential pre-completion `ORS-004`; accept isolated native
recovery evidence for POC and defer the unverified exact live `ORS-005`
interruption to Prototype; and accept operation of the existing isolated POC
only, with clean-environment bootstrap incomplete. Neither environment was
modified during closure verification.

With the owner's approval, PR #69 was marked ready and merged into `main`
at [`488bcde`](https://github.com/ppenumatsa1/agent-blueprints/commit/488bcde2d216c9b9523991968cc69f3e3738b740).
[Final PR readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49634062333)
and [PR security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49634062372)
passed for head `0abd15b`. [Post-merge readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49635865153)
passed on the merge commit, including 10/10 deterministic evaluations. The
merged tree matched the PR integration tree scanned by the security workflow;
that workflow runs on pull requests, not on pushes to `main`.

The Golden Path is accepted and locked at POC maturity for the existing
isolated synthetic environment. This records the accepted repository baseline,
not a deployment or a pass for any deferred scenario. Both Azure environments
were preserved.

## 2026-12-15 - Allow review during a POC demo batch

The deployed batch held the shared workspace busy flag until every case
started, disabling history and **Open demo** even for cases already created.
The frontend now shows which scenario is starting independently of workspace
actions and uses compact rows for demo actions. The isolated Chromium fixture
reproduced the disabled control on the old implementation, then passed opening
and approving an earlier case with the third submission held, and rejection
after the batch resumed. The unconfirmed-start regression still passes.
The server's submission, approval and authorization rules are unchanged.

## 2026-12-15 - Interactive POC demos and workspace refresh

The deployed **Run case** action returned a rule result, not a reviewable
workflow. The frontend candidate adds separate single-case and batch demo
actions using existing authenticated submission and review in the isolated
`app_users` POC. Unconfirmed starts stop the batch; no automated decision
or technical fault case is run. Workspace refresh no longer allows
event-triggered and periodic case reads to compete. No API service change,
authorization change, or acceptance run is implied.

## 2026-12-15 - Order Resolution manual acceptance preparation

The owner accepted the consolidated documentation baseline at `8559611`.
[PR #69](https://github.com/ppenumatsa1/agent-blueprints/pull/69) adds the
[manual browser acceptance guide](../../golden-paths/workflows/maf/order-resolution/verification/manual-testing.md)
and updates entry-point navigation. The guide separates the owner
single-user demonstration, Alice/Bob review and protected reads, and
technical evidence that a browser session cannot reproduce. No business
acceptance, runtime deployment, merge, lock, or retirement was performed.
Exact live `ORS-004` and `ORS-005` gaps, the assigned-reviewer boundary, and
fresh-environment bootstrap limitations are not closed by these changes.

Separately, Entra readback confirmed the existing owner account has the
isolated API's `Workflow.User` and `Order.Supervisor` roles and its two
principal-scoped delegated grants for the Blueprint and Business API hops.
Existing SPA workflow scope configuration was confirmed, and Alice and
Bob's roles and consent were unchanged. No administrative roles,
application registrations, or approval modes were changed. This verifies
access configuration, not the owner's live browser outcomes.

## 2026-12-15 - Factory and Order Resolution documentation consolidation

Scope: consolidate authoring and replication guidance with the Factory, and
put the live behavior, specifications, procedures, and verification boundaries
with the Order Resolution Golden Path. Retain dated evidence at pinned
revisions when its originating guide is retired. Keep the original architecture
HTML unchanged. No runtime, acceptance contract, maturity policy, Azure
change, merge, or Golden Path lock is selected by this documentation work.

The documentation review covers both README entry points, the authoring
thought experiment, local links and diagram syntax, and current guidance
against the implementation. Existing CI and security results for the
integrated candidate are linked from [PR #69's checks](https://github.com/ppenumatsa1/agent-blueprints/pull/69/checks).
Prior results are listed separately and do not qualify this candidate or
any new deployment.

The exact live `ORS-005` interruption after decision commit and before
native resume acknowledgment and the separate live `ORS-004` sequential
pre-completion replay are still **unverified**, pending owner disposition.
No acceptance, waiver, lock, or further live authorization is recorded.

## 2026-12-15 - Isolated POC baseline and evidence limits

The isolated synthetic POC in [#69](https://github.com/ppenumatsa1/agent-blueprints/pull/69)
verified HTTPS and application-owned authorization, same- and distinct-user
approvals, rejection, actual protected Toolbox payment allow and deny,
API-replica restart continuation, and sampled decision trace correlation.
This did not validate independent human oversight or production readiness.
The deployed order answer scored relevance and groundedness 5/5 and adherence
and tool selection 1/1. The direct Toolbox payment read generated no model
answer to grade. Scoped native synthetic payload capture did not authorize
credential logging or real customer data.

The API-only least-privilege checkpoint fix at `c60ef3c` did not expand
grants. In a fresh `ORS-002`, the selected hosted start session changed from
active to idle before review. The later authorized approval recorded one
checkpoint claim, one effect, and one terminal event. It did not establish
worker replacement or exercise a post-decision interruption.

At prior documentation head `69a262d`, [readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49568074346)
passed 8/8 jobs, [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49568074535)
passed 14/14, and the isolated deterministic evaluation passed 10/10.
The isolated native `ORS-005` fixture exercised the post-decision,
pre-native-acknowledgment window and preserved the original decision and
audit with one effect and one terminal event. That fixture is proposed POC
recovery evidence, not an exact live result. The hosted pre-review stop
is supplemental only. Deferral of the exact live interruption to Prototype
has not been approved. The documentation head was not deployed and does
not change the provenance of serving API source `c60ef3c`.

## 2026-12-15 - Factory and Order Resolution documentation indexes

The [repository README at that revision](https://github.com/ppenumatsa1/agent-blueprints/blob/69a262d761d2edb9a99debea0d59cfd38932f9bc/README.md) connected Factory purpose and
delivery to the applicable instructions, maturity YAML, verification, and
Golden Path catalog. The [Order Resolution
README](https://github.com/ppenumatsa1/agent-blueprints/blob/69a262d761d2edb9a99debea0d59cfd38932f9bc/golden-paths/workflows/maf/order-resolution/README.md) indexed
architecture, workflow, identity, checks, and operations.
Local startup and verification procedures stayed with their owning guides.
The [POC disposition
proposal at that revision](https://github.com/ppenumatsa1/agent-blueprints/blob/69a262d761d2edb9a99debea0d59cfd38932f9bc/golden-paths/workflows/maf/order-resolution/README.md#poc-disposition-proposal)
proposed the isolated native ORS-005 crash fixture as POC recovery evidence
and treated the later successful pre-review hosted stop as supplemental live
evidence. The exact live post-decision/pre-native-acknowledgment interruption
remains unverified; any deferral to Prototype needs owner approval. The local
documentation check passed for 96 relative links, including 23 Markdown
anchors, across both indexes and the changed references. The original
architecture HTML stayed byte-identical. The index work did not run
runtime, live, or readiness checks.

## 2026-12-15 - Order Resolution concurrent submission reconciliation

The original concurrent HTTP 503 ended after the winning `:conversation`
claim began, before its acknowledgment and before a `:start` existed. A
fresh synthetic ORS-004 using the isolated functional CLI profile deliberately
overlapped the same-key submissions by 0.324 s and returned HTTP 503
`hosted_outcome_unknown` and HTTP 200. Authoritative PostgreSQL readback for
each case showed one conversation, one native start bound to the winning
HTTP request, one matching request and binding, one verified USD 7.90
synthetic effect, one action, and one terminal event.

The [return-or-reconcile
contract as documented then](https://github.com/ppenumatsa1/agent-blueprints/blob/69a262d761d2edb9a99debea0d59cfd38932f9bc/golden-paths/workflows/maf/order-resolution/docs/azure-foundry/application-security.md)
neither authorizes a resend nor promises two simultaneous HTTP 200 responses.
The observed cases reconciled without a duplicate start or effect. Six
existing focused regressions passed separately (3.794 s). There was no
runtime fix or deployment. This evidence does not exercise interruption
after a decision commits and before native acknowledgment.

A separate sequential replay after completion returned the original
completed case (HTTP 200); a valid changed payload with the same key
returned HTTP 409. Neither that result nor overlapping initial requests
establishes the distinct sequential pre-completion check. It remains
unverified live.

## 2026-12-14 - Order Resolution engineering integration and fresh foundation

In [#69](https://github.com/ppenumatsa1/agent-blueprints/pull/69), the user
accepted provider-native capture of synthetic model inputs, outputs, tool
definitions, tool arguments, and request IDs for the isolated POC.
The [historical operations guidance](https://github.com/ppenumatsa1/agent-blueprints/blob/69a262d761d2edb9a99debea0d59cfd38932f9bc/golden-paths/workflows/maf/order-resolution/docs/operations.md#synthetic-azure-poc-telemetry)
recorded the scope without changing instrumentation, credential safeguards or
correlation. Stricter minimization is deferred; this is not a production or
customer-data decision.

The isolated deployed order answer was graded without replaying the workflow.
Using the two stored model turns and the actual bound tool call and result,
Foundry scored the interaction's relevance and groundedness 5/5 and task
adherence and tool selection 1/1. The direct payment Toolbox path did not
generate a model answer. The trace-source validator and an earlier tool-schema
submission did not produce scores; the corrected run used the same stored
interaction.

The existing pending proposal expired before it could be reviewed after
normal host idleness. On a fresh synthetic case, a scoped native session
stop moved the verified start session from active to idle. The subsequent
authorized review reached checkpoint claim but received HTTP 500.
Authoritative state showed zero decisions, claims, effects, and terminal
events; the approval was not repeated. The root cause, the exact
post-decision fault window, and live same-key replay remain unverified.

The canonical deployment grants permit reading and inserting immutable
hosted decision intents, not updating them. The real PostgreSQL regression
reproduced `InsufficientPrivilege` when the claim tried to lock that row.
The claim now reads the intent under the existing case lock, which also
serializes intent creation. It retains the binding, proposal and checkpoint
locks. A concurrent regression using the deployment grants verifies one
successful claim, a denied duplicate, and one effect after completion. No
grant, schema, hosted agent, frontend or authentication change is needed.
Live results are tracked in [#69](https://github.com/ppenumatsa1/agent-blueprints/pull/69);
fixture results do not prove the original live exception class or an
interruption after decision commit.

The public Container Apps template no longer configures platform authentication.
Removed the unused Easy Auth client allowlist helper and its tests. FastAPI and
the cohosted Business service retain their existing Entra token validation and
authorization; HTTPS ingress is unchanged. The infrastructure contract checks
that platform authentication is not deployed. The isolated live rollout still
needs authenticated acceptance evidence.

The public template now supplies the Blueprint scope already required for
delegated review and exposes the existing approval mode without changing its
assigned-reviewer default. The deployment guide distinguishes the Business
resource mount from the MCP transport target. This changes deployment
configuration only; deployed approval and tool authorization still need live
verification.

The isolated app initially rejected summary requests before creating a case
because the API omitted both existing hosted-tool flags. The public template
now sets them together for an explicit hosted-summary rollout and keeps them
disabled by default. This does not change business roles, delegated scopes,
agent routing, or the Business MCP endpoint.

The existing POC remains intact. PR #68 merged at `794fb11` and passed
post-merge readiness, including ten deterministic cases. The engineering
candidate distinguishes caller authorization from downstream service errors
and known rejection from ambiguous completion. It does not replay a rejected
or uncertain hosted operation.

Pinned Azure Responses tracing exported a synthetic exception marker even
with message capture disabled. The hosted runtime disables that emitter and
retains native MAF model/tool spans. A second local exporter check showed
FastMCP exporting a synthetic token subject; the cohosted exporter now removes
the four scoped identity, session and client request attributes. Local
synthetic checks verify retained correlation, bounded read outcomes and
reported model usage. This does not establish privacy of arbitrary exception
events, a standalone Business exporter or Foundry-managed telemetry.
The integrated review caught type widening in the shared read adapter.
Separate typed calls preserve the two result contracts and the same runtime
type and telemetry checks.

The existing evaluation dataset now supports an opt-in native model-quality
lane for payment and order summaries. It separates deterministic fixture
results from genuine responses, verifies tool evidence, and records remote
operation IDs without automatic replay. All ten deterministic cases passed
against isolated PostgreSQL at `808fa00`. Foundry rejected the first
order-summary evaluation because the pinned SDK omitted the `tool_definitions`
mapping for groundedness. The corrected evaluation completed, but the
adapter rejected the observed `completed` item status. Exact readback
confirmed the scores without replay; the adapter now accepts that status
only without item errors and still checks each criterion.

The genuine ORS-010 order-summary response (`94a4ad7`) took 4,500 ms in the
model stage (194 input, 56 output tokens). ORS-007 payment summary (`cedcb2c`)
took 4,705 ms (214 input, 72 output tokens). Both used the same
`gpt-4.1-mini-2025-04-14` deployment for generation and judging, and both
scored relevance and groundedness 5/5, task adherence and tool selection
1/1. These runs used fixture identities and synthetic tool transport, not
the deployed Business service or Toolbox.

The clean standalone API/SPA archive at `94a4ad7` built locally in 94.800
seconds; the complete Compose check took 133.756 seconds. Health, the
protected route, SPA fallback, cache/CSP and non-root private checkpoint
checks passed. This is not a deployed revision check.

The new Azure foundation was created in isolation from the existing POC.
The initial ARM submission failed on `ServerIsBusy` during PostgreSQL
configuration. Effective Entra-only and TLS settings met the requirements;
only the missing workflow database was created and read back. The original
ARM deployment remains failed. This does not establish schema, runtime
privileges, safely isolated first hosted publication, application deployment
or end-to-end operation. See the [recorded foundation checkpoint and limits](https://github.com/ppenumatsa1/agent-blueprints/blob/69a262d761d2edb9a99debea0d59cfd38932f9bc/golden-paths/workflows/maf/order-resolution/deployment/README.md#new-isolated-environment-foundation-checkpoint).

## 2026-12-14 - Order Resolution engineering foundations

Corrected moved local references and separated recorded POC results from
current procedures. The application-security guide distinguishes delegated
payment/review from workload starts and the Business database reader from the
workflow writer. Historical rollout references point to their archived
records; the original architecture HTML and maturity requirements are unchanged.

Existing CI jobs now invoke pinned Ruff, mypy, ESLint, Prettier, strict
TypeScript/JavaScript checks and PSScriptAnalyzer. Business remains strict;
legacy Python type errors and PowerShell warnings remain visible rather than
being reported as passes. See the [static check coverage at that revision](https://github.com/ppenumatsa1/agent-blueprints/blob/69a262d761d2edb9a99debea0d59cfd38932f9bc/golden-paths/workflows/maf/order-resolution/docs/development.md#static-checks).
The local Markdown path/anchor audit and Factory regressions passed with the
existing adapter-dependent skip. Mechanical source formatting is verified in
isolation and belongs on the integrated revision; CI and live readiness for
that revision have not been established here.

## 2026-12-14 - Reproducible delegated payment correction

CLI inspection resolved the earlier configuration-read limitation without
new permissions. The default azd/MCP principal differed from the authorized
Azure CLI principal; native azd's supported CLI-auth selection worked and
its previous global setting was restored afterward.

Toolbox v1 exposed only `verify_resume_review`. The Golden Path's tracked
`azure.yaml` now owns a native Toolbox service with exactly that tool and
`get_payment_summary`, plus private environment references for the Business
endpoint and existing connection. The native deployment created immutable
v2 and readback confirmed its allowlist. Hosted v24 still pins v1; this
configuration result is not proof of a live payment invocation or a complete
diagnosis of the earlier discovery failure.

The payment-start correction reuses the authenticated submitter's Blueprint
OBO token and existing case prebinding and durable operation journal.
Fresh native starts are synchronous and stored so the native workflow can
publish its checkpoint; no workload-owned native conversation is attached
and no token is persisted. Ordinary and order-summary starts are unchanged.
Isolated verification passed 566 backend, 202 hosted and 18 publisher tests,
plus all ten deterministic evaluations. Native checkpoint persistence used
a real isolated PostgreSQL fixture. Affected runtime deployment, fresh Bob
allow/Alice deny acceptance and exact-head CI/security remain outstanding. See the
[rollout record](../../golden-paths/workflows/maf/order-resolution/deployment/plan.md#replicable-payment-correction-2026-12-14-cst).
The infrastructure contract now allows the selected native Toolbox service
instead of forbidding every azd service; runtime publication stays separate.

Candidate `570bd5b` subsequently passed exact-head readiness and security and
deployed the affected API and hosted v25 with Toolbox v2 pinned. Bob's fresh
payment call succeeded and his approval recorded one claimed persisted
checkpoint, one decision and one verified USD 18.50 synthetic effect.
Alice lacked both delegated hops. Native CLI/Graph procedures now document
reproducible, per-user consent with no app-role or Azure-role expansion.
The existing shared connection requests `workflow.approve` and `Payments.Read`
even during discovery, so a payment-only scope was insufficient.

After completing that exact consent, Alice's fresh request reached the
protected payment tool and the native response explicitly failed. The
synchronous client checked for completion before handling a known failure,
discarding its response ID and incorrectly reporting ambiguity. Handle the
explicit failure first using the existing durable failed state; keep unknown
and nonterminal outcomes non-replayable. Add a content-free Business MCP
denial log and focused native-client/protocol regressions. All 204 hosted
and 28 Business tests passed locally. Candidate `305520c` passed exact-head
readiness and security and deployed only the API by qualified digest.

The fresh Alice request reached the actual protected payment tool.
Correlated native telemetry explicitly recorded `Read not authorized.`,
and authoritative state showed zero decisions, effects or actions. Its start
is now durably failed with the response ID retained. The existing SPA still
shows a generic failed-request message; no successful summary is fabricated.
The new warning's App Insights export was not observed, so the denial claim
uses the native exception rather than an unobserved log.

A fresh cross-user review then exposed the native CLI permission helper
removing existing client/resource consent grants before adding its selected
principal. Directory audit confirmed the affected owner and Bob grants.
The reproducible procedure now uses explicit Graph POST for a missing
client/resource/Principal/user grant and scope-only PATCH of an exact existing
grant. Readback verified separate grants for owner, Alice and Bob on both
hops and preservation of existing records. No app role, Azure role, tenant-wide
consent, identity, database schema or further runtime image changed.

Fresh signed-in acceptance on API `305520c`, hosted v25 at `570bd5b`, Toolbox
v2 and SPA `993ecfc` verified Alice-to-Bob Order-summary approval, Bob's payment
read with authorized same-user approval, and Alice-to-Bob rejection. Each
approved case claimed one persisted native checkpoint and recorded one
decision and one verified USD 18.50 synthetic refund. Rejection claimed one
checkpoint and recorded one decision with zero effects. The cross-user
review's first consent failure occurred before hosted submission; only that
known-not-submitted review continued after reconciliation. Earlier ambiguous
cases were not replayed. Candidate CI also passed all ten isolated
deterministic evaluations; this is not live model-quality or live
interruption/replay evidence. PR #68 was still open at this checkpoint and
later merged at `794fb11`.

## Order Resolution Golden Path cleanup

[#68](https://github.com/ppenumatsa1/agent-blueprints/pull/68) separates reusable
Factory assets from the self-contained application. It retires assembly
overlays and the generator-era Azure bootstrap, preserves the hosted and
PostgreSQL verification boundaries, and replaces the formal POC scoring
pipeline with ten deterministic MAF evaluations. The rollout record tracks
database permissions, exact-head CI and live verification separately.

Candidate `33b919d` passed readiness and security and was deployed to the
existing POC by digest. PostgreSQL verified the dedicated Business reader's
scoped grants; no schema migration or Foundry route change was needed. The
fresh shared-user approval recorded one verified synthetic effect. Both live
payment-read selections failed at Foundry v24 Toolbox discovery
(`tools/list`, HTTP `500`, JSON-RPC `-32007`), before entitlement could be
verified. Operator discovery reproduced the error with a nested upstream
`HTTP_400`; the exact Toolbox version read was denied. The upstream cause
was not established, and those cases were not selected for replay. The
[rollout record](../../golden-paths/workflows/maf/order-resolution/deployment/plan.md)
separates functional, security, evaluation, and telemetry outcomes.

The relocated SPA lock retained Zod `4.2.1`, which is affected by
[GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5).
The frontend pins `4.6.6` without changing other dependencies. Candidate
`993ecfc` passed readiness and security; the digest-pinned SPA serves all
traffic at that checkpoint and passed live smoke. The API and Foundry were
not changed. The default-branch alert was separate from the fix while #68
was unmerged.

The functional baseline follow-up corrected stale ownership and readiness
directions and documented shared-case access and decision eligibility under
`app_users`. Fresh signed-in checks and read-only PostgreSQL counts verified
cross-user approval, authorized same-user approval, and rejection. A fresh
Bob payment request independently reproduced the Toolbox discovery failure
without recording a protected read or business effect. See the
[functional baseline evidence](../../golden-paths/workflows/maf/order-resolution/deployment/plan.md#functional-baseline-follow-up-2026-12-13-cst).

## 2026-12-13 - Shared synthetic POC endpoint cleanup

Removed only the temporary single-user principal filter from the live
Foundry `AgentBlueprint` authorization scheme. Readback confirmed that tenant,
audience, exact API caller, required delegated scope, and the separate `Entra`
scheme were unchanged. The API caller remains a confidential client whose
credential is bound to the existing API workload identity. At that endpoint
cleanup step, Entra roles, consent, and server-side case and decision
authorization did not change; the reviewer-only grant described below was
added subsequently. No code, image, or route changed in the live deployment. Health
and public OAuth discovery passed; anonymous case and MCP access returned 401.

A fresh ORS-002 submission reached an unexpired waiting checkpoint after the
order summary read. A separate reviewer opened the same pending case. The
decision was not attempted because the existing Toolbox-to-Business-API
delegated grant was missing for that reviewer. Read-only inspection found one
exact waiting checkpoint and no reviewer intent, claim, decision, action, or
effect. App Insights correlated the successful hosted start.

After separate authorization, Microsoft Graph confirmed a reviewer-only
Toolbox agent identity-to-Business API grant for `workflow.approve` and
`Payments.Read`. A new ORS-002 case submitted by Alice and reviewed by Bob
completed with one actor-bound review intent, checkpoint claim, and approved
decision. PostgreSQL verified one
USD 18.50 synthetic refund. App Insights linked the start and review and
showed successful API OBO and delegated Business MCP authorization before
the claim. Scoped telemetry checks found no tested credential or payment
patterns; synthetic model content and tool arguments were still captured,
as tracked for production readiness. No earlier attempt was replayed.
These results cover one fresh shared-mode case with distinct accounts, not
independent human oversight. Keep detailed evidence outside Git.

The [engineering standards](../standards/engineering-standards.md#authorization-and-change-control)
now use fresh, supported deployments as the compatibility baseline for
synthetic POC cleanup. That does not authorize removing security safeguards
or deleting or migrating resources or data.

## 2026-12-11 - Checkpoint-backed review POC rollout

Exact source `e5e9583` passed readiness and security, and the qualified API
and Foundry v24 were routed live after migration `0013`. The first smoke
exposed a Container Apps auth interception of the public OAuth discovery
document. Excluding only its exact path restored OAuth discovery without
exempting the transport or case APIs. The web and older cases did not change.

The authorized single-user ORS-002 and ORS-003 restored the exact PostgreSQL
checkpoint after fresh delegated Toolbox authorization. Approval ended with
one verified synthetic effect; rejection reached the effect handler's
rejected-state check without an action or effect. One exact approval replay
returned the existing outcome and added no claim, decision, action or effect.
The selected Foundry order-summary relevance evaluation scored both `5/5`.

App Insights correlated the review and replay outcomes. The sampled export
also contained model input/output fields and synthetic case IDs in review
tool arguments. No JWT/bearer pattern or tested payment-field marker matched
in the scoped checks. The POC owner recorded synthetic payload capture as
production-readiness backlog, not a POC blocker. Credential and access
token protection is unchanged; no runtime, observability or gate changes
were made. Do not extend these results to distinct reviewers, historical
cases, or real data. See the
[archived rollout evidence and disposition](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#december-11-checkpoint-backed-review-rollout).

## 2026-12-11 - Order Resolution checkpoint serialization

Added a versioned JSON codec for the hosted graph's observed checkpoint
types using public MAF APIs, without pickle or staging files. The isolated
hosted application suite covers approval/rejection round trips and refusal
of an unsupported schema version or request type. A case-scoped storage
implementation passed isolated PostgreSQL checks for concurrent identical
writes, conflicting writes, cross-case access, and exact pending approval
restore in a fresh workflow instance. Opt-in migration `0013` enforces the
case foreign key; disposable PostgreSQL checks cover denied runtime
privileges, rollback, idempotency, and schema drift. The adapter is not
wired to a hosted handler and the migration was not applied live. Fresh
delegated continuation and candidate deployment are not qualified; the live
provider is unchanged.

The candidate resume helper fences the saved workflow, case, approval handle,
and conversation before dispatching a reply. The PostgreSQL regression verifies
that a mismatch performs no effect; the API must still authorize the reviewer.

The opt-in native MCP review check now validates the fresh token subject
against the recorded decision intent, current proposal, and pending hosted
binding. Both assigned-reviewer and isolated shared-approval checks passed on
generated schemas in disposable PostgreSQL. A successful approval reads the
associated payment without returning it; rejection skips the payment read.
The business service passed 28 offline tests, and the pinned SDK Toolbox
consumer passed 10 targeted tests for current call context, strict structured
results, and fail-closed behavior. This is not a live delegated token exchange
or a claim/replay guarantee. No hosted version or route changed.

The opt-in internal API validates the original hosted owner binding and
atomically stores one immutable checkpoint for the exact waiting request
before publishing approval. A separate handle prefix keeps these cases off
legacy decision callbacks. Seven generated API/migration checks passed
against disposable PostgreSQL, including rollback, concurrent replay and
fail-closed routing. The full hosted suite passed 193 tests with its
PostgreSQL fixture enabled. The hosted writer and fresh delegated restore
were not connected at that checkpoint.

The opt-in hosted writer now sends a selected, order-bound approval's exact
waiting checkpoint to the API before recording the native pause. The pinned
native Responses path emitted no approval when the API rejected the write or
its acknowledgment was lost, even though MAF continued after the save error.
An invalid acknowledgment is not retried, and an existing legacy approval
continues to use its original request. Application pending state remains
authoritative; a lost acknowledgment requires reconciliation before any
retry. Fresh delegated claim/restore is still unwired and no live state
changed.

The isolated application store now claims the exact decision and checkpoint
atomically under row locks, rechecking durable reviewer intent, current
proposal and expiry and recording an invocation digest. Crossed and expired
commands and corrupt checkpoints did not release bytes; only one of two
concurrent claims succeeded and no effect ran. Seven generated PostgreSQL
tests and the legacy hosted callback checks passed together, and the
independently generated hosted suite passed all 196 tests. The fresh claim
is not remotely callable. The store-side execution guard already rejects
crossed user, session, call, conversation, or decision values; the effect
and restore callbacks must use it before enabling the path. No deployment
is implied by these local results.

The opt-in hosted review now dispatches a fresh stateless request, verifies
the current Toolbox call before accessing the checkpoint, and uses
invocation-bound read, effect and finish callbacks. The API exchanges the
authenticated reviewer's token for the exact blueprint scope using federated
OBO; start and legacy calls still use the existing workload identity. The
selected initial order summary uses its existing case-bound nonpayment read.
The publisher now checks and binds the review flag and same-project Toolbox
configuration to the publication identity. The hosted CI job supplies its
disposable database to the checkpoint tests rather than skipping them.

The generated hosted and API/migration suites passed 199 and six tests,
respectively, on disposable PostgreSQL 17. Separate regressions verified
redacted callback telemetry envelopes and initial-read selection; publisher
tests and offline default/profile API and hosted image smoke also passed.
The business-service CI lock now uses public PyPI. Its distribution
filenames, sizes, and SHA-256 hashes were independently matched against
the public release metadata without changing the selected versions.
Local fixtures do not exercise live token issuance or delivery. Migration
`0013`, exact-head CI, qualified publication, signed-in candidate E2E,
evaluations and candidate telemetry are not verified live. Existing
incomplete cases and the live route were not changed or replayed.

## 2026-12-10 - Native delegated business-read implementation

The Order Resolution generator now includes a sibling `business-service`
project without adding it to default generation. REST and MCP share one
business authorization/read implementation; native identity and durable HITL
validation are implementation dependencies within the existing six-stage POC
lifecycle, not additional lifecycle stages or approval gates. The package has a default-off
cohosted mount; neither it nor the native Toolbox candidate has been enabled in
the deployed runtime. Existing authorization controls remain in place.

### Continued native integration: local results and concrete blocker

The cohost uses the existing Application API Entra resource. Native
`Orders.Read`/`Payments.Read`, resource roles, human `oid`, exact client/agent
`azp` and current case policy authorize business reads without a second workflow
JWT, a role-copying callback or workflow write/approve scopes. Documented native
agent actor facets are accepted; agent subjects/accounts and unsupported actor
representations are rejected. The package's 26 tests, Ruff/format and strict
mypy pass with Starlette 1.10.0 aligned to the shared backend runtime.

Generated cohosting and existing MCP/policy regressions passed 26 tests,
including five new cohost tests. Business-only scoped tokens cannot submit or
approve workflows. Generator/CI tests passed 23 tests. Profile-only root-context
packaging excludes frontend, hosted source, tests, environment files and
credentials; an actual Docker context audit verified the exclusions.
The profile image's eight business modules match current canonical source
byte-for-byte. Independent default, profile API and current hosted images built;
the profile and hosted network-disabled nonroot smoke checks passed.

Split conversation/runtime authorization passed 29 source-client tests and
13 exact-SDK probes. Native Toolbox and existing read-stage tests passed 15
tests after preserving SDK exception wrapping, sanitizing malformed DTO errors
and rejecting malformed/duplicate endpoint queries. The timing fixture now
performs asynchronous provider work across the Windows clock resolution;
the existing positive-duration assertions remain unchanged. Hosted lint/format
checks passed.

The final complete hosted suite passed all 188 tests. Earlier full-run failures
are retained. Exact integer datetime conversion removes floating-point
nanosecond error without widening the existing timestamp tolerance; async model
fixtures keep spans measurable across Windows clock ticks without weakening
positive-duration assertions or changing production telemetry.

A fresh full root run passed 133 of 135 tests with two explicitly unselected
adapter skips. A freshly generated canonical profile ran against an owned
temporary PostgreSQL instance: 574 run, 571 passed, one zero-duration fixture
span failure and two explicit skips for unselected Agent A source integration
and real-provider evaluation. This profile run remains failed; it is not
reclassified using focused checks or the earlier foundation pass. An earlier
attempt using a tiny cohosting fixture without a database is retained as an
unsuitable test setup, not product qualification. Next action is to correct
the instantaneous provider fixture and rerun without weakening its assertions.

The subsequent full profile run passed that timing assertion and the explicitly
selected independent hosted-source integration: 574 run, 572 passed, one error,
one real-provider evaluation skip. The remaining error is a loopback MCP
`httpx2.ReadTimeout` before the model stage in the workload/MCP/PostgreSQL receipt
roundtrip. Its cause is unclassified; this run remains failed and does not
establish an Azure permission problem or a cross-user platform limitation.
The timing fix changes only fake provider latency, not production behavior or
the duration/privacy assertions.

Native migration remains blocked by a real continuation boundary: documented
per-user isolation and exact-pin tests reject Bob continuing Alice's response/
checkpoint chain. Shared session pooling does not establish a shared checkpoint
namespace. A supported cross-user mechanism, MI-created conversation access,
request-scoped API OBO wiring, model/observation/recovery parity and live delegated
issuance remain unverified or unfinished. No owner impersonation, checkpoint
rekeying, weakened isolation or grant removal was introduced.

The bounded follow-up distinguishes that restriction from unfinished
implementation: Microsoft documents that a different user cannot continue
another user's `previous_response_id`; the pinned adapter additionally scopes
named-conversation workflow state by platform user/session. Our actual resume
uses a named conversation, so the former prohibition alone was not sufficient
evidence for the latter. The SDK probes are local, not a live service
reproduction. This does not establish a blanket limitation on cross-user
business approvals. The existing managed-identity runtime and separately
authorized reviewer binding remain selected; no custom sharing workaround or
whole-workflow per-human cutover is introduced. Request-scoped OBO, conversation
access and Toolbox parity remain implementation/unverified-integration gaps,
not confirmed platform limitations. See Microsoft's
[session multiplexing contract](https://learn.microsoft.com/azure/foundry/agents/how-to/multiplex-session-users).

The explicit scoped Azure CLI Graph request returned `AADSTS65002`, a client
preauthorization error, not evidence that the signed-in user lacks tenant
administrator privileges. Optional Graph metadata readback is not a prerequisite
for independent implementation; no additional user permissions or module
installation are requested. Existing rollout authorization remains recorded.
No new Azure mutation, deployment, live authorization acceptance, evaluation
execution or telemetry export pass is claimed.

### Earlier foundation qualification

The following results describe the earlier foundation candidate and do not
qualify subsequent cohosting, policy, client or Toolbox edits.

Renewed plan, instruction and source reads succeeded. The earlier failures
were runtime approval denials; successful reads and the inspected access
control list do not indicate a filesystem ACL problem. Public PyPI wheel
downloads failed with TLS HandshakeFailure. Exporting the unchanged uv lock
and installing its exact hashes through the configured package proxy restored
the independent default environment without changing package pins.

Independent current default-backend lint/format and all 193 regressions passed.
The current profile suite ran 569 tests: 568 passed and one real-provider
evaluation was explicitly skipped. Its first run had seven failures and three
errors caused by Psycopg rejecting Windows' ProactorEventLoop. All 43 focused
studio/event tests and the complete rerun passed with the supported selector
loop in the isolated test process; no production source or assertion was
changed to accommodate the host.

The generated business package passed 26 tests, Ruff and strict mypy.
Seventeen independent installed-wheel boundary checks and dependency
compatibility passed against the current Pydantic pin. Exact-pin native
identity probes passed 17 checks; workflow probes passed 10 checks, including
separate-process local checkpoint recovery. Generator tests passed 14 checks
and CI workflow contracts passed nine. Independent default/profile API and
hosted images built. The existing network-isolated hosted image check passed
native server construction, checkpoint registration, prewarming and non-root
writable-home assertions. Exporter DNS warnings in that deliberately
network-disabled check do not establish an App Insights failure or an export
pass.

The complete root suite ran in the existing isolated environment with the
exact `requirements-dev.txt` versions: 135 run, 133 passed and two explicitly
unselected application adapters skipped. The generator and CI contract counts
above are subsets of this total. An initial assertion compared Windows' short
temporary-directory spelling with its resolved long spelling; expressing the
same existing temporary directory canonically in test-process `TEMP`/`TMP`
resolved it without changing source or assertions. Synthetic security-gate
test output is not an actual candidate vulnerability scan.

These are local results for an uncommitted candidate, not exact-head remote CI,
live OBO/Toolbox/HITL acceptance, evaluation execution or telemetry export
verification. Current official Foundry documentation explicitly supports a
custom MCP server through the preview `AgentOnBehalfOfUser` connection with
`AgentBlueprint` endpoint authorization and fully qualified downstream scopes.
`UserEntraToken` is not the custom-server substitute. Saving a connection is
not proof that delegated discovery or a tool call works.

The documented Foundry managed-blueprint PATCH can configure permission
declarations and inheritance without a direct Graph administrative write.
Its GET does not return those fields; the documented Graph readback uses
`AgentIdentityBlueprint.Read.All`. Do not request Graph write permissions
merely to perform that readback or assume CLI login proves Agent ID access.
See [configure user delegation](https://learn.microsoft.com/azure/foundry/agents/how-to/configure-user-delegation)
and [custom MCP authentication](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/toolbox#configure-tools).

| Blocker | Impact | Owner | Required action | Status |
| --- | --- | --- | --- | --- |
| Scoped Agent ID readback is not established on this host. The official Graph authentication module download fails after a Gallery redirect with TLS HandshakeFailure in both .NET and Windows Schannel; the approved NuGet mirror lacks that package. | Graph verification cannot use an ordinary Azure CLI Graph token as a substitute. This does not establish that the supported Foundry configuration API is unavailable. | Copilot / environment owner | Make the official authentication module or another approved scoped Graph client available. Request read-only permission for readback, not unnecessary Graph write permissions. Preserve certificate checks and repository trust settings; no missing Entra permission is inferred from this download error. | Blocked readback dependency |
| Production workflow-resource and native actor validation, plus live cross-user durable continuation, remain unproven. | The package must remain unmounted; switching hosted tools or removing existing grants would weaken unverified boundaries. | Copilot | Establish security-equivalent native authorization and validate actual delegated reads, expiry and HITL without persisting bearer tokens or broadening agent decision permissions. | Open implementation dependency |

Azure rollout and Smoke/E2E/Evals/Foundry and App Insights telemetry/reporting
authorization are recorded in the active plan. No Azure configuration,
consent, RBAC, deployment or business submissions occurred in this batch.

## Combined POC simplification and observability

The POC policy now describes the six-stage flow without requiring a custom
publisher journal. The hosted publisher uses Foundry metadata for read-only
reconciliation; unknown outcomes still require manual resolution, and a
single owner must prevent concurrent publication. Offline publisher tests
passed against the pinned `azure-ai-projects` 2.11.0, including native source
and image definition construction. This is not evidence of live publication.

The generated acceptance harness separates caller-supplied verification and
deployed revision attribution and provides a direct CLI. Reusing an unchanged
runtime still requires independently checking its inputs, revision and health.
The historical private driver and evidence remain intact; the CLI does not
replace its durable journal or reservation. A duplicate custom workflow span
was removed while retaining native telemetry and the observation hook.

Exact-head readiness/security passed at `a334b23`; the approved rollout
activated hosted v23 and the matching API revision. Eight of nine fresh
functional executions passed. Isolated ORS-004 stopped on an unverified
initial nonterminal boundary before either replay. Fresh App Insights
samples established the API-to-hosted hierarchy and HITL linking. Foundry
Trajectories matched three fresh traces, but the v23 list label disagreed
with the v22 detail root; App Insights recorded v23 on both invocation spans
for each match. Two historical state item 404s remain unclassified. Browser
export, actual model/tool/token visibility, and evaluation are blocked. See the
[live verification](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#december-9-live-verification)
for results and next actions. No additional deployment, configuration,
permission changes, or historical replay occurred during verification;
#62 remains draft.

## 2026-12-10 — Correlated browser request preparation

The frontend now measures token acquisition and request preparation for
workflow writes. The API records one privacy-safe browser timing span on
the existing trace after an authenticated, successful same-origin submit or
decision. Its Azure Monitor exporters reuse the configured managed identity.
No telemetry endpoint or permissions were added. This does not measure
page views or network round-trip time, and it does not suppress managed
identity dependencies. See the [browser timing follow-up](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#browser-timing-follow-up)
for the remaining live check.

The approved `ca7b6cd` API/web rollout passed exact-head readiness and
security. Both digest-pinned revisions are healthy at 100% traffic; the
live web bundle contains the timing producer. Hosted v23 and existing
configuration were preserved. One fresh authenticated ORS-001 completed
without approval, and both trace destinations showed the same operation.
The browser timing span did not appear: the API matched `/cases`, which
the middleware excludes because it expects `/api/cases`. No replay or
further deployment was performed.

## 2026-12-08 — Phase 4 live benchmark closeout

Reused the exact-head `6e0aa13` checks (readiness 3m15s, security 3m47s).
The candidate changes no runtime inputs, so no rollout was needed. Live
readback confirmed the unchanged `c825b13` API/hosted v22 and prior web
revision were healthy; public smoke passed. The acceptance driver rejected
the candidate/deployment revision mismatch before submission. No new cases
ran, baseline telemetry did not establish benchmark telemetry, and the
1h28m53s approval wait alone exceeded the 15-minute end-to-end budget.
See the [benchmark outcome](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#end-of-day-outcome)
for timing, evidence limits and next-session backlog. The private adapter
and recovery tests remain outside Git; draft #62 is unchanged.

## 2026-12-08 — Factory performance Phase 4

The independent generated-project CI work is split into isolated parallel
shards with the existing `maf-independent` check as a fail-closed aggregate.
The ORS live acceptance driver offers bounded, opt-in case and policy-variant
concurrency, with ORS-004 isolated and all case assertions retained.
Log Analytics trajectory-index and App Insights collection can overlap; that
index is not evidence of Foundry's rendered destination. Both outputs use new
paths and preserve existing evidence. The active plan records release
preparation and the separate deployment approval boundary.

Readiness and security passed on `2a95bc6` in 5m08s and 5m22s; this is a
fresh-run comparison, not a warm-cache benchmark. The profile shard was the
remaining critical path. Its hosted tests now have their own isolated shard,
retaining the same locked backend setup, hosted dependencies and test command.
A pinned native GitHub Actions cache stores only dependency downloads, keyed
by runner platform, shard and manifests. Locked installs and supply-chain
verification still run on cache hits; no virtual environments or evidence
are cached. The full isolated root suite and applicable local checks are
recorded in the [archived deployment plan](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#phase-4-implementation-and-ci-qualification-history).

At `04b5040`, matched dependency-cold and dependency-warm runs both passed
all 14 readiness and 16 security jobs. Cold readiness/security were
3m53s/4m16s; warm were 3m18s/3m45s, or 3m53s combined including the 8s
rerun handoff. Exact-key cache misses/saves and later hits were verified on
the same head and hosted-runner image. This single pair does not attribute
the full time difference to caching. See the [archived deployment plan](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#phase-4-implementation-and-ci-qualification-history)
for queue, critical-path and cache-overhead details. Live concurrency,
telemetry ingestion and the 15-minute end-to-end target require a separately
approved rollout.

The private POC deployment-owner adapter now integrates the reusable scheduler
with exclusive active-run reservation and durable intent/acknowledgement
journaling. Twelve offline driver tests and three scheduler tests passed.
Uncertain writes require reconciliation rather than automatic replay;
ORS-004 remains isolated, and a missed pre-completion boundary is unverified.
The deployment owner must ensure no other legacy runner is active. The
adapter and tests are retained outside Git, separate from recreatable virtual
environments and historical evidence. No live submission or Azure change
was made. Security CI logging now accurately identifies exact-head shards;
the existing polling and required checks are unchanged.

## 2026-12-08 — ORS hosted/API observability rollout

Deployed `c825b13` to hosted v22 and a new API revision only. Reused the
passed exact-head readiness and security checks. Smoke and all nine final
functional executions passed. The first ORS-004 response was already terminal;
the isolated fresh case proved both replay boundaries and no duplicate
terminal event without reusing the earlier request key.

Application Insights verified sanitized HTTP names and path data, visible
404s, native workflow parentage and the HITL resume link. Foundry UI trace
retrieval was blocked by tab discovery cancellation. The model/tool probe
and evaluation were not run because Alice's usable session and the live
synthetic order binding were not established. See the [archived deployment plan](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#historical-package-1-qualification-and-rollout)
and [draft #62](https://github.com/ppenumatsa1/agent-blueprints/pull/62).

## 2026-12-08 — ORS observability qualification and scan fixtures

The hosted HTTP privacy tests exercise the pinned Azure Monitor envelope
converter directly; they no longer construct an exporter with an
instrumentation-key literal. Naming, exported path, and error assertions remain
in place. This changes neither the exporter configuration nor the scanner.

The baseline 404 evidence groups 20 state-item, 18 state-store, and nine
task-item misses. Retained parents distinguish agent from workflow invocation
but do not establish which misses came from optional probes. Keep all 47
visible and retain native checkpoints, required dependencies, and resume
links. Native workflow spans and privacy guards remain in place.

The local Foundry relevance input selects one authorized synthetic order
summary and excludes order data and authored responses. The project data plane
listed the existing judge; the evaluation still requires explicit approval
and a real bounded observation. Browser export still needs approved
same-origin ingestion. See the [archived deployment plan](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md#historical-package-1-qualification-and-rollout)
for qualification and intermediate versus final acceptance on [draft #62](https://github.com/ppenumatsa1/agent-blueprints/pull/62).

## 2026-12-08 — ORS dependency export and model trace privacy

The pinned Azure Monitor exporter derives HTTP dependency names from URL
attributes. Hosted Azure Core and HTTPX now supply only safe route templates,
including `/msi/token` for recognized managed-identity traffic, rather than
absolute URLs. HTTPX duration metrics retain bounded protocol/status dimensions.
Native model/tool spans retain actual calls and reported usage without exporting
provider call IDs or prompt/response bodies.

The pinned hosted suite passed 51 tests; 31 generated-profile tool-stage tests
passed. The storage fixture reduced routine response logs from nine to six and
retained all nine dependency spans, including the 404, retry and slow call.
Pinned SDK fixtures demonstrated that optional and required state reads can
have the same HTTP shape, so these misses remain visible and unresolved.
Hosted and API images built locally. Live Foundry rendering, Application
Insights exports and candidate 9/9 are pending scoped rollout approval and
verification. See [draft #62](https://github.com/ppenumatsa1/agent-blueprints/pull/62).

## 2026-12-08 — ORS continuation and trace visibility

The pinned hosted SDK requires its generated wire `call_id` for a native
approval response, not the distinct business approval handle. Sending the
business handle failed input parsing before authorization or a decision claim;
HTTP acknowledgement alone therefore left the case pending. Resolve and
validate the exact start-response alias read-only, retaining business bindings,
request digests, same-key conflict detection and acknowledged/unknown no-replay
boundaries. Historical unresolved operations are not repaired or replayed.

Preserve native workflow, executor and model spans; annotate authoritative
outcomes and actual tool-agent usage. Propagate a browser parent only when
provided by a real SDK span. Reduce recognized successful HTTP and identity
log noise, use bounded semantic dependency names, and retain errors and 404s.
Storage and task misses have different caller semantics and are not globally
classified as harmless. Raw model content stays disabled; supported safe
preview and live dual-destination visibility remain unverified.

Focused hosted checks passed 70 reliability, 12 protocol, 32 transport and
43 semantic tests. Independent generated default/profile frontends passed
238/270 tests, builds and CSP checks. The independent default backend passed
189 tests. Profile qualification exposed outdated protocol fixtures and the
Windows default event loop's incompatibility with async PostgreSQL. Corrected
the fixtures and used a compatible validation-only Windows selector loop:
46 protocol/studio/event tests and nine native model/MCP/PostgreSQL tests passed.
Linux exact-head CI/security passed for `1acb85c`, including deterministic
evaluations. Affected components were deployed; nine fresh executions passed,
including approval with one effect and rejection with none. Foundry and App
Insights show actual workflow/resume parentage and HITL links. Raw capture stays
off; current exported metadata/log checks found no credential-pattern candidates.
Live verification also exposed an unmet HTTP requirement: the pinned Azure
Monitor exporter overwrites semantic names using the sanitized URL path, while
routine SDK volume remains high. Correct this within Package 1 before claiming
noise/naming acceptance. The model/tool probe is blocked before submission by
the current actor's missing tool role; no grants were added. Existing model
quality evaluation remains unavailable, not passed. See [#62](https://github.com/ppenumatsa1/agent-blueprints/pull/62),
which remains draft; private journals retain historical operations and timings.

## 2026-12-08 — SPA entry-point cache correction

After deployment, the browser reused a cached old HTML page; a cache-bypassed
URL displayed the intended UI. Require revalidation of the SPA entry point and
disable ambiguous HTML validators while preserving the existing security and
proxy configuration. Independent default and profile images passed root and
fallback revalidation, security-header, conditional-request and static-asset
checks. Existing clients may need a hard refresh after saving any draft.
Exact-head checks and the web-only correction remain pending. The newly
submitted approval returned HTTP 200 but its terminal result is unverified;
do not repeat its submission or decision. See [#62](https://github.com/ppenumatsa1/agent-blueprints/pull/62).

## 2026-12-08 — ORS history and UI alignment

Removed Foundry reconciliation from authorized history listing and batched
case and proposal reads while preserving recovery on individual case reads.
Aligned the selected workspace with a compact light/blue reference layout,
focus-revealed navigation and approval before output. Kept submission
fail-closed and excluded panels disabled. Scale-from-zero contributed to
observed availability failures; the exact live history cause remains
unconfirmed.

Independent default and profile frontends passed 225 and 257 unit tests,
builds, CSP checks and 18 browser checks each. Five generated-profile
PostgreSQL tests passed for history, authorization and recovery. Seventeen
focused backend and fixture-evaluator tests passed; fixture evaluation does
not establish live model quality. Exact-head CI/security, affected deployment,
fresh synthetic approval, live UI and telemetry remain pending. The prior
unresolved operations remain frozen. See [#62](https://github.com/ppenumatsa1/agent-blueprints/pull/62).

## 2026-12-07 — POC history and hosted approval resilience

A selected hosted approval returned HTTP 500 after a correlated hosted
`409 conversation_locked` conflict while a task was in progress. The original
resume was recorded as rejected without the specific upstream error; no
decision or effect was observed. Added a bounded retry for that exact pinned
server admission rejection while the original new-operation claim is active.
Completed locks, other rejections, previously rejected operations, and
ambiguous or acknowledged outcomes are not replayed.

Bound initial and paginated history reads, added a retry, retained the client
across same-account MSAL updates, and exposed safe submission-policy errors.
Corrected the live test driver's handling of an expected policy failure before
its terminal acknowledgment. Existing authorization and fail-closed behavior
remain in place.

Independent generated default and profile frontends passed 224 and 256 tests,
typechecked builds, CSP checks, and ten isolated Chromium tests each. The
hosted client passed 23 tests; three journal regressions passed against a
disposable local PostgreSQL database. The live-driver suite passed 46 tests.
These are local results for the candidate based on `5160828`, not live proof.
Seven of nine selected executions passed on the existing deployment; the
rejected approval lacks an established safe recovery and the remaining
rejection case has not run. Exact-head CI/security, affected deployment, live
UI and correction verification, and missing telemetry correlation remain
unverified. See [#62](https://github.com/ppenumatsa1/agent-blueprints/pull/62)
and retain private case evidence outside Git.

## 2026-12-07 — POC and Prototype maturity

Made POC and Prototype the active maturity policies and deferred advanced
verification to Prototype. Preserved universal safeguards, applicable
contracts, implementation dependencies, and the nine selected POC 1 cases.
Removed the production catalog entry without changing formal readiness schemas
or validators. The active plan reuses the deployed components when applicable.

On Windows, the isolated root suite passed 128 tests with two unselected-adapter
skips. Independent default and profile verification passed 54 and 63 tests,
with one and two unselected-adapter skips; the hosted publisher suite passed
21 tests. Initial Windows shell and temporary-path failures were resolved with
process-local Git Bash and canonical temporary paths. Five read-only Copilot
simulations selected the POC flow, deferred inherited Prototype gates, and
preserved conditional implementation and authorization dependencies. These
simulations did not perform deployments or live tests.

This evidence covers the local candidate based on `a689f9a`, not exact-head CI,
live acceptance, or production readiness. Next: verify current-head CI and
security, then record authorized POC execution results in the private checkpoint.

## 2026-12-07 — Cleanup integration

Integrated instruction, contract and reference commits `dcfc676`, `b82aff2`
and `0e32e11`. Restricted execution context, made database checks dependencies
of service updates rather than image builds, and clarified authorization and
formal-readiness scope. Consolidated contract audit evidence here; no schema
constraints, selected cases, application behavior, or Azure resources changed.

On Windows Python 3.12.10, the combined root suite ran 128 tests: 126 passed,
two adapter-dependent tests skipped. Independently generated default and
profile verification ran 54 and 63 tests respectively, with one and two
adapter-dependent skips. These are local results against the integration
candidate based on `0e32e11`; they do not prove exact-head CI, deployed
provenance, database runtime privileges, or live POC acceptance. Next: verify
exact-head security and the active plan's operation-specific prerequisites.

## 2026-12-07 — Reference documentation audit

Reduced MAF and root architecture references to their owned subject areas,
removed stale execution snapshots, and routed Azure procedures to the skill
and selected plan. Deleted the duplicate deployment design. Preserved
canonical acceptance, security, and recovery requirements. The focused
instantiation and documentation-link suite passed 14 tests. No application
code, gates, maturity policy, or Azure resources changed.

## 2026-12-07 — Contract applicability review

Reviewed all seven schemas, twelve examples, maturity policies, validators,
producers, generator copies, consumers, and dependent tests. The detailed
per-contract audit is preserved at `b82aff2:contracts/README.md`; the current
[inventory](../verification/contracts/README.md) summarizes applicability and consumers.
Clarified that POC 1 does not inherit prototype, production, signed readiness,
or release-diagnostic gates merely because those assets exist. Preserved
applicable component provenance, independent outcome checking, protected-tool
authorization, security, data integrity, acceptance, and mandatory CI.

Schema edits are descriptions only; comparison against baseline
`dc1a0bab17fb28cad4048b6f707b9bb8d751d0aa` confirmed unchanged constraints.
All three maturity YAML files, hashed contracts and trust anchors are unchanged.
Corrected the release example's incomplete production-blocker explanation,
consolidated schema-test discovery to include all seven schemas, and added
POC-target rejection and prototype/production-isolation regressions. No files
were removed and no application or validator behavior changed.

Local isolated root suite: 128 run, 126 passed, two adapter skips. Independent
generated default/profile verification: 54/53/one skip and 63/61/two skips.
The initial Windows temp-path mismatch was resolved through process-local
canonical temp paths, not a test relaxation. Concurrent instruction/reference
edits caused documentation failures in a shared-worktree run; the passing root
run used an external baseline snapshot plus only this task's changed assets.
Those other edits are left to their owners. Handoff: reconcile their document
tests/links and obtain combined exact-head CI. This entry and one tracker row
are the only shared-document additions. No Session 1 instruction or Session 3
reference edits, Azure operations, or live readiness claims were made by this
task.

## 2026-12-07 — Supporting documentation boundaries

Clarified the roles of instructions, selected skills and plans, applicable
contracts, maturity outcomes, and reference material. Scoped historical Azure
workstream guidance to selected work and clarified that a readiness assessment
does not authorize release. Preserved the POC 1 selection, acceptance criteria,
security safeguards, and maturity catalog requirements. No files were deleted.

On Windows with Python 3.12.10, the isolated root suite ran 126 tests: 124
passed and two adapter-dependent tests skipped. Focused publisher and
infrastructure tests, 77 local links, and independent default/profile API and
web and hosted image builds passed. Schema constraints are unchanged; final
generated application contexts match the built copies. This is local evidence for the uncommitted
candidate based on `c29f3cfe5770a3c2741b3f53a0031a36818eb8e2`, not exact-head
CI or live readiness. No application behavior, automated gate, or Azure
resource changed. Next: review the cleanup and obtain current-head checks.

## 2026-12-06 — Package 1 final cleanup

Scoped cleanup and MAF verification to the selected change. Moved MAF
verification guidance to its framework map and rollout scenarios to the
project guide. The plan selects work; the skill supplies Azure procedures.
The read-only walkthrough leaves POC-07, provenance, identity, security
evidence, and conditional recovery unverified. No Azure operations occurred.
Four focused tests, local links, and independent default/profile builds and CSP
checks passed. Frontend builds reported chunk-size warnings; exact-head CI is
unverified.

## 2026-12-06 — Package 1 procedural simplification

Moved the hosting procedure into the POC skill and removed the redundant
runbook and plan archive. Git retains their contents. The master checklist is
the tracker; the implementation-plan path remains for existing tests.
Clarified the plan's authorization and the conditional infrastructure,
reviewer, migration, publication, and verification boundaries.

Independent default and profile projects passed backend image builds, frontend
builds and CSP checks, locked imports, Ruff, and wheel verification. Focused
instantiation and documentation-link checks passed. Direct PyPI TLS and
`uv sync --locked` with the proxy failed; the documented hash-verified export
and sync via the approved proxy passed. Frontend builds reported chunk-size
warnings. Exact-head CI, the security gate, and live POC evidence remain
unverified. POC-07 applicability and the manual cloud workflow's
browser-storage conflict remain unresolved. No application behavior, acceptance
criteria, automated gates, maturity policy, or Azure resources changed.

## 2026-12-06 — POC 1 procedural consolidation

Separated universal safeguards, selected operations, application procedures
and execution evidence. Reused scoped authorization without repeated
approval; made migrations, reviewer preparation, publication and verification
conditional on the plan and its dependencies. The concise
[then-active plan](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.azure/deployment-plan.md) distinguishes authorized
application-mediated synthetic writes from excluded schema and infrastructure
changes. The [prior plan](https://github.com/ppenumatsa1/agent-blueprints/blob/f5d6be6cc37930169388d401f2a309b4bd65730f/.azure/deployment-plan.md)
preserves the historical record without making its status or instructions current.

Local documentation links and anchors, archive preservation, generated-profile
copy and two default/profile independence tests passed. No application behavior,
technical acceptance criteria, automated gates, maturity requirements or Azure
resources changed. Exact-head CI for these uncommitted edits and live POC
evidence remain unverified. Next: resolve POC-07 applicability and the
revision-bound provenance, identity and denial-evidence gaps under the
selected scope; this documentation task authorizes no live execution.

## 2026-12-06 — PR #62 Golden Path foundation refinements

Refined the descriptive maturity catalog so POC 1 demonstrates the minimum
functional scoped workflow, and POC 2 demonstrates additional capabilities
required by the project. Tool authentication and authorization follow protected
boundaries and risk; approval requirements reuse existing scope. Kept the
catalog framework-, platform-, and application-neutral, mapped MAF evidence in
the MAF layer, and recorded Order Resolution's scenario-specific maturity
expectations in its profile. The deployment plan is task- and
dependency-driven, reuses approvals within their recorded conditions, and
leaves execution details to applicable runbooks.

The root regression suite passed 126 tests with three skips in an isolated
environment. All three maturity YAML files parsed, POC milestone and
applicability references were checked, 212 local file links were verified,
and no framework/platform/application-specific terms were found under
`factory/`. `git diff --check` passed. No application behavior or schema was
changed, and no Azure operation was performed. Exact-head PR CI and security
checks remain pending publication; no live identity, model, deployment, or
readiness result is claimed.

## 2026-12-05 — MAF maturity evidence mapping

Added a repository-only map from the central POC IDs to MAF and selected Order
Resolution implementations, candidate checks, evidence boundaries, and gaps.
The catalog remains the source of requirements; no generated runtime,
readiness contract, or existing approval policy changed.

Checked the catalog IDs and local links, ran two focused default/profile
generation-independence tests, and checked `git diff --check`. These do not prove
live execution, trusted evidence, or independent human oversight. The validator
still has no `poc` target. Next: collect actual revision-bound evidence for the
selected milestone and decide any future catalog integration separately.

## 2026-12-05 — scope-aware deployment guidance

Made the existing Order Resolution deployment skill apply only the authorized
operations and dependent checks while retaining its strict/shared approval,
security-gate, migration, journaled publication, and recovery safeguards.
Replaced the accumulated active deployment plan with a scope-based plan and
linked its complete prior contents at the original Git revision; historical
approvals, failures, and evidence are not current validation.

Validated 10 local links, two historical anchors, 26 static scope/safeguard
checks, the exact historical snapshot, and `git diff --check`. No Azure
operations or live validation were performed. Next: map the MAF blueprint to
central maturity requirements.

## 2026-12-05 — Golden Path instruction cleanup

Condensed `AGENTS.md` and `.github/copilot-instructions.md`, removed obsolete
phase and task-specific history, and linked to authoritative security,
readiness, and deployment guidance. Local full-stack checks are selected for
the change and its dependencies rather than required for every edit; mandatory
CI, security, release, approval, and authorization safeguards remain.

Checked 18 local links and anchors, 19 static safeguard mappings, and
`git diff --check`. No runtime or live readiness was established. Next: simplify
the authorized skill and deployment plan without changing Azure resources.

## 2026-12-05 — descriptive Golden Path maturity catalog

Added `factory/maturity/` with POC, Prototype, and Production YAML profiles and
a short catalog guide. The initial POC descriptions included Order
Resolution-specific approval modes and assumed reviewer, tool, checkpoint,
and effect capabilities.

The approved refinement makes the catalog application-neutral: POC 1 covers
the scoped synthetic workflow, and POC 2 covers additional capabilities where
required. Approval, role-based tool, state, and effect checks are conditional
on scope and applicable policy; missing required capabilities or evidence
remain unverified or failed. The existing Order Resolution strict default,
shared-mode restrictions, and role authorization were not changed.

Parsed the three YAML files with the already available PyYAML, checked
requirement IDs, milestone references and local paths, and confirmed the
existing Order Resolution approval defaults and admission checks remain
present in source. The current validator does not support a `poc` target, and
no catalog-to-blueprint enforcement or MAF mapping was added. These documents
do not prove readiness or authorize deployment. Next: review this refinement
and obtain separate approval before instruction cleanup.

## 2026-12-04 — dedicated synthetic POC browser profiles

### Signed-in account visibility

The local Studio candidate displays the selected MSAL username, falling back
to its display name, and hides it when signed out. The account label is not an
authorization decision and does not expose a token. The default and generated
Order Resolution frontends were tested locally with existing dependencies. An
isolated mobile Playwright fixture verified label visibility, no horizontal
overflow, and no axe violations without submitting a case. The change is not
deployed. Next: exact-head CI and live verification.

### Browser profile exception

The owner authorized a scoped exception for dedicated Edge test profiles in
the [deployment skill at the historical baseline](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/.github/skills/azure-poc-deploy/SKILL.md#live-browser-authentication).
The exception retains browser approvals, user-handled authentication,
credential and storage privacy, separate actor contexts, and strict-mode
authorization. Local Playwright remains isolated. Acceptance requires a
designated test profile and an authorized app tab, with live browser results
reported separately from isolated Playwright. No authenticated live case,
database outcome, or correlated telemetry is established by this guidance.
Next: verify profile and actor access, then continue the authorized synthetic
cycle without repeating ambiguous submissions.

## 2026-12-03 — reviewer diagnostics and candidate hygiene

### Hosted tool publication opt-in

The existing journaled publisher filtered out
`ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED=true`; a hosted version published by
that path would therefore leave the requested tool stage disabled. An offline
regression reproduced the omission. The publisher now accepts only explicit
`true` or `false`, preserves the enabled flag in image and source definitions,
and includes it in the publication identity. Omitted or false remains off.
The publisher suite passed 21 tests; these are fixture results, not a live
Foundry publication. A new exact-head CI/security run, image provenance and
authorized live verification remain necessary.

### Exact assignment receipts and hosted authority migration

Demo user provisioning now offers an explicit automated mode that generates
separate cryptographically random initial passwords, never prints or journals
them, and retains the required first-sign-in password change. It does not reset
existing accounts or change MFA/tenant policy. Because the generated values
are discarded, an administrator must reset new active accounts before their
first sign-in; self-service reset is not assumed to be configured. Focused
fixtures verify no credential in CLI output or journal and default interactive
behavior is preserved. Source and standalone generated identity suites each
passed 69 tests. Live account creation was independently verified as described
below; actual sign-ins remain unverified.

With the owner's scoped authorization, the existing development API's
`Order.Support` and `Order.Supervisor` user-only roles were added in one
journaled application update. Private read-back verified both the application
and service principal and preserved pre-existing roles and unrelated
properties. Graph returned no ETag and application PATCH did not document
compare-and-swap; the coordinated single-writer assumption is based on the
owner's personal-tenant attestation, not independently verified exclusion.
All four named synthetic demo accounts were absent on immediate read-only
preflight and then created once under separate authorization. A private journal
and resource-side read-back verified the exact approved API assignments for the
three enabled accounts, and the fourth account disabled with no API roles.
No passwords were recorded. Administrative resets, MFA and sign-ins are
separate and not yet verified.

The owner then requested generic reusable names and authorized deletion of the
four prefixed accounts. A journaled, explicitly selected soft-delete path
checked owned IDs and live inventory before each write. Graph changed the
first deleted account's UPN; the initial read-back check failed and stopped
the operation. The corrected reconciler verified the exact deleted object ID,
user type and deletion timestamp, reconciled the pending receipt without a
second delete, and deleted the other three. All four generic identities were
then created and the exact existing API role matrix read back. Soft-deleted
accounts remain recoverable according to Entra retention; they were not
permanently deleted. Hidden memberships, PIM eligibility and future assignments
were not fully verified, and the personal single-writer assumption is owner
attestation. Source and generated deletion/recovery suites each passed 19
fixture tests. Fresh sign-ins and downstream project assignments remain
separate evidence boundaries.

The same eventual-index hazard also affected the synthetic demo reconciler.
New assignments and resumed owned receipts now use the exact resource-side
receipt and verify its principal/resource/role tuple; missing or contradictory
receipts stop without replay. Four focused cases failed against the previous
implementation; source and independently generated identity suites each
passed 63 tests. This is local evidence, not proof of live demo assignments.

The reviewer assignment could be accepted by Graph while its user-side
assignment index remained stale. Confirmation now fetches the exact
resource-side assignment receipt and verifies its principal/resource/role
tuple; ambiguous writes still require reconciliation rather than retries.
Source and standalone generated identity subsets each passed 58 tests.
Interactive first sign-in/password change/MFA are separate owner actions.

The selected hosted design is application-authorized execution, not OAuth
on-behalf-of delegation. The authenticated API owns an expiring human/run
grant; trusted AgentServer context claims its platform tuple once, and MCP
independently authenticates the workload and checks the grant. This design
does not require new Toolbox, endpoint-mode, consent or RBAC changes.
The runtime is now connected behind complete opt-in. Live acceptance remains
unverified. Genuine `Order.Support`/`Order.Supervisor` application roles and
fresh appropriately assigned human sessions are still required; an
administrator or existing workflow role cannot substitute.

Additive migration `0012` stores immutable grants and append-only execution
receipts, unique per run/tool. Its physical manifest pins guard-function
bodies as well as schema. Four focused generated PostgreSQL tests passed,
covering expiry/owner/claim fences, receipt immutability, dict-row inspection,
function drift and transactional rollback when an existing runtime role lacks
new privileges. The migration grants no privileges. Earlier combined
migration/demo checks passed 25 tests; these are local, not Azure evidence.

The published `e053e46` security run initially failed because default and
advanced CodeQL setup conflicted. Duplicate default setup was disabled while
retaining the required advanced workflow unchanged, and failed jobs were
rerun. Exact-head readiness run `47123840815` passed all eight jobs;
security run `47123840770` attempt 2 passed all 16. Reports retain
noncritical CodeQL `js/bad-tag-filter` (7.8) and the existing high Zod
`GHSA-mrhx-c7xc-m3w5`; neither was remediated. Gitleaks reported zero findings
in both scopes. A green critical-threshold gate does not mean zero findings.
Uncommitted runtime/schema/receipt changes require a new exact-head
CI/security run and updated dispositions before rollout.

The connected generated profile passed its full 541-test backend run with
two explicit skips: real-provider evaluation was disabled, and the hosted
source was not selected. The latter HTTP/PostgreSQL test then passed
separately with the generated hosted source selected. Ruff lint/format
passed. All 148 hosted SDK tests passed both locally and inside the
network-disabled, non-root, read-only hosted image with writable temporary
SDK state and working directory. Nine canonical deterministic contract tests
passed; source identity and fresh generated scripts passed 58/74 without
skips. The isolated root suite ran 126 tests with three skips; its unavailable
PowerShell check passed separately using portable PowerShell, leaving two
unselected application-adapter checks. Source/generated Gitleaks scans found
zero findings; neither was a history scan.

Failed local attempts remain recorded: generated scripts first used the
unreachable direct package index before passing with the approved proxy;
container smoke initially lacked the writable SDK state root, and a
temporary working directory initially omitted the application import path.
Canonical prepared-context builds and corrected offline smoke passed.
PostgreSQL connection warnings and fixture telemetry-export failures appeared
in the backend run; remote telemetry and production readiness are unverified.

Nonblocking scanner dispositions for this synthetic development scope:
`js/bad-tag-filter` concerns lowercase-only script extraction in
`blueprints/maf/workflow/frontend/scripts/check-csp.mjs:5` and its generated
copy. It is a real build-time verifier limitation, not an established remote
HTML-sanitizer exploit; assistant owns HTML-aware extraction/regressions as a
follow-up. The high Zod advisory remains assistant-owned for exposure review
and a tested pinned upgrade. Neither finding is dismissed or remediated, and
neither waives critical or security-critical checks.

The reviewer client previously turned every Graph HTTP error into a generic
instruction to verify permissions, even when the service rejected input.
It now reads only a bounded error body, projects recognized failures to fixed
privacy-safe categories and corrective actions, and retains a validated
body-only request ID privately when no valid header ID exists. Raw messages,
user identifiers and passwords are not echoed or journaled. Unknown errors
remain explicitly unclassified, not inferred password or permission failures;
ambiguous writes still require reconciliation.

Source and fresh standalone generated identity subsets each passed 55 tests,
including password-policy, duplicate-UPN, domain, authentication,
authorization, malformed/oversized response and private-request-ID cases.
The owner's interactive password entry and first sign-in/MFA remain separate
from these local checks. Private live permission probes and their tenant-bound
outcomes are recorded outside Git, not as public deployment evidence.

Instantiation and frontend Docker contexts now exclude Node compile caches
and browser-output directories; Docker contexts also exclude coverage output.
A regression reproduced five old-exclusion failures and then passed. Fresh
default/profile generation preserved source, E2E definitions and lockfiles
while excluding the five injected artifact directories. The isolated root
suite passed 126 tests with two adapter-not-selected skips; the focused
instantiation, supply-chain and bootstrap selection passed 22 without skips.
No exact-head GitHub gate, immutable registry provenance or live workflow
acceptance is established by these checks.

Full source scripts passed 16 base, 55 identity and 20 publisher tests;
fresh standalone default/profile scripts passed 16/71, all without skips
using portable PowerShell and the credential-free package proxy. A
checksum-pinned Gitleaks 8.30.1 scan of non-ignored source plus a fresh
generated profile reported zero findings; it was not a Git-history scan.

## 2026-12-02 — permissioned read-tool increment

### Studio review corrections — 2026-12-02 21:44 CST

Independent review reproduced three local defects: loading a Test Tools input
discarded the selected summary intent; a v1 service's sanitized validation
error prevented durable replay negotiation; and a heartbeat-only stream did
not retain the version of an external cursor. The fixes preserve selected
intent when loading inputs, verify a v1 baseline before using it after a
sanitized v2 probe rejection, and bind a confirmed, non-aborted stream cursor
to its version. A generic 422 alone does not prove the server's maximum
version. The UI discloses that the v1 projection excludes later event types;
invalid baselines, contradictory version headers, explicit-version errors and
aborted confirmations do not establish a fallback or cursor binding.

Five focused checks failed before the fixes; the corrected generated profile
passed 72 selected tests. Fresh generated default/profile frontend suites
passed 218/248 tests and build/CSP; both passed 10 isolated headless browser
checks, including v1 replay with the sanitized error shape. Fresh local
frontend container builds passed for both projects. A subsequent checksum-verified
Gitleaks 8.30.1 scan of the post-fix non-ignored candidate and fresh generated
profile reported zero findings; it did not scan Git history. These are local
results, not proof of live Foundry execution, exact-head CI/security or
registry image provenance.

### Fresh generated-project verification — 2026-12-02 21:35 CST

Fresh default and Order Resolution projects were instantiated outside the
checkout. Their backend suites passed 189 and 528 tests respectively; the
profile suite skipped one explicitly disabled real-provider evaluation.
Frontend suites passed 212 and 242 tests, and each project passed build, CSP
and 10 isolated headless browser checks. Both disposable Compose projects
passed migrations, health, unauthenticated denial, CSP and non-root checks;
their containers, volumes and networks were removed. Offline Bicep validation
and nine infrastructure tests passed for each project.

Generated canonical contract suites passed 52 default and nine profile tests.
The profile's nine deterministic cases passed, but model quality, browser
evidence and producer provenance remained unverified in the readiness output;
the release status was blocked. The default readiness output also remained
unverified. Evidence used a local content-list hash, not a Git commit or
deployment revision. The hosted publisher suite passed 20 tests. A local
Gitleaks 8.30.1 scan, using the CI-pinned archive and config checksums,
reported zero findings across the non-ignored working candidate and a fresh
generated profile; it does not scan Git history or replace the GitHub gate.

The current hosted image's first SDK run failed because AgentServer attempted
to write its state on a read-only filesystem; a second run with writable state
failed because the test working directory was read-only. A third run with
both under `/tmp` passed 143 tests with network disabled and a read-only root.
Backend logs contained open-connection `ResourceWarning`s, and frontend
builds retained a >500 kB chunk warning; npm also warned that two packages
require a newer Node version than the local runtime. Track these observations
without interpreting them as live failures or silently claiming they are
resolved. Studio review, exact-head CI/security, registry provenance, hosted
authority and live execution remain open; no Azure write occurred.

### Delegated session identity boundaries — 2026-12-02 21:27 CST

Microsoft's [hosted-session guidance](https://learn.microsoft.com/azure/foundry/agents/how-to/isolate-sessions-per-user)
states that `x-ms-user-identity` requires the explicitly assigned
`UserIdentityImpersonation/action` data action and that the application must
fence delegated users within a shared session. The header identifies an
application-represented user; it does not grant downstream tool access.
The [token-forwarding guidance](https://learn.microsoft.com/azure/foundry/agents/how-to/use-on-behalf-of-flow)
separates that identity from a delegated downstream token and warns against
persisting token-bearing headers for background execution or recovery.
These constraints matter for requester/reviewer workflow continuation but
do not establish the candidate's actual session isolation, consent, effective
permissions or tool authority. No Azure configuration or role was changed;
keep hosted tools disconnected and default-deny until the existing
identity-and-recovery requirements are proven.

### Model failures stop the graph — 2026-12-02 21:17 CST

A synthetic content-filter error after a successful read previously left the
tool stage successful and allowed the graph to commit an automatic effect.
The stage now validates intermediate model responses before further tool
dispatch and the final agent response before reporting success. Error content,
explicit non-completion, continuation and unresolved calls fail closed;
ordinary completed tool turns and missing optional finish reasons remain
supported. A graph regression verifies no proposal or effect after the
reproduced failure, and event checks retain sanitized failure reporting.

A freshly generated profile passed 127 graph, stage, MCP, binding and event
tests on disposable PostgreSQL; generated-backend Ruff lint and format passed.
The isolated root suite ran 125 tests with two adapter-not-selected skips. The
first root run additionally skipped PowerShell; the rerun used the existing
portable executable and passed that check. The first selected backend run had
six import errors without the test discovery path; its `PYTHONPATH=tests`
rerun passed. The initial format check found one test needing formatting;
the regenerated profile passed after formatting. These are local fixture
results, not exact-candidate CI/security, live model or hosted-authority proof.

### Summary payload and model-result findings — 2026-12-02 21:05 CST

A functional review found that the graph's summary-bearing input conflicted
with the persisted-payload shape guard; the service could catch the conflict
and leave the case created. A fresh generated profile reproduced the defect
against disposable PostgreSQL. Resolution now preserves the validated intent
in the committed payload, while deterministic proposal fields and digests are
unchanged. Four focused tests passed for local and hosted persistence,
assigned-reviewer and shared-mode fixtures, failed-policy replay, changed
intent rejection, and interrupted checkpoint recovery without repeating the
fixture tool stage. This is not live or hosted-identity evidence.
The related generated backend selection ran 137 tests with one hosted-source
skip; that loopback/PostgreSQL test passed separately when the generated
hosted source was selected. The isolated root suite ran 125 tests with two
adapter-not-selected skips. The first locked sync with an overridden registry
failed because it would change the lock; a subsequent locked offline sync from
the existing cache passed. These checks are not exact-head CI/security.

A separate fixture reproduced an error-bearing, content-filtered model response
after a successful tool read being reported as success and reaching an
automatic effect. The subsequent fail-closed correction and regression
evidence are recorded above. Keep the hosted tool path disconnected and
default-deny.

### Synthetic migration preflight — 2026-12-02 20:52 CST

The existing-resource runbook stopped at profile `0009`, while the
permissioned-tool candidate also has `0010` and `0011`. Added a read-only
`inspect-tooling` action to report their state after checking pinned files,
prior schema, demo manifest and event-constraint shape. It rejects partial,
drifted or out-of-order state, including an orphaned demo trigger function.
The runbook now distinguishes the existing
`0007`–`0009` operation from separately authorized `0010`, `0011` and
synthetic seeding, and records that `upgrade-demo` commits before the separate
runtime-role check. A freshly generated profile passed 22 demo-data and
existing-migration tests on disposable PostgreSQL; the CLI reported both
revisions present, and Ruff passed. The final root suite ran 125 tests with two
expected adapter-not-selected skips. The first root run also skipped the
PowerShell check because its executable was not on `PATH`; a rerun with the
existing portable PowerShell passed that check. No Azure migration or seed
was attempted; target state and permissions remain unverified.

An in-memory loopback probe also showed that two same-run reads produce
identical MCP arguments: the caller's distinct call IDs are not sent, and a
different transport UUID is generated only after a response. Eight focused
tests and that probe passed locally. This does not establish a durable server
receipt, authenticated run authority or lost-response reconciliation. Keep
the hosted path default-deny; establish verified authority before designing a
server-bound pre-dispatch call identifier and receipt.

### Reviewer diagnostic follow-up — 2026-12-02 20:36 CST

Read-only review and in-memory probes found that a Graph request ID supplied
only in an error body, or alongside a non-400 failure, is not persisted; a
journal-save failure can mask the original 400; and moving a rejected record
back to pending replaces its previous request ID. Non-400 failures leave the
operation pending; after a persistence failure, the on-disk journal must be
inspected and reconciled. No unsafe retry or live Graph call was demonstrated.
These gaps cannot recover the earlier discarded ID and are not new rollout
gates. After the first synthetic cycle, review bounded, privacy-safe error
correlation and versioned journal behavior without storing response bodies or
credentials. Preserve and reconcile the existing private journal before any
authorized retry.

### Latest reconciliation — 2026-12-02 20:29 CST

- **Local crossed-run consistency fix:** deliberately crossed custom wiring
  reproduced a same-human, same-case read for the wrong run; it did not
  demonstrate cross-user, cross-case or role escalation. `ReadRequest.run_id`
  is now required and compared with the independently resolved MCP binding
  before case/DB reads. A generated profile passed 70 graph, stage, MCP and
  binding tests against disposable PostgreSQL plus Ruff. This is a local
  consistency guard, not authenticated human/run authority. Default MCP
  remains unmounted and the opt-in resolver denies by default. No durable
  server execution receipt exists; lost-response recovery is unverified.
- **Hosted runtime remains disconnected:** source search found `ToolStage`
  and `BoundMCPTransport` constructors only in synthetic tests. The
  production hosted graph has no wired stage, authenticated per-run resolver
  or MCP client factory. The local seam and passing tests are not a connected
  hosted demo; keep MCP unmounted/deny-all.
- **Generated identity test failure:** earlier source and generated
  reviewer/identity runs each ran 53 tests with one PowerShell skip. With the
  existing portable PowerShell runtime, source identity tests passed 53/53,
  but the generated suite failed 1/53 because a copied test references the
  repository-only `configure-entra.ps1`, intentionally absent from standalone
  output. The unchanged bootstrap assertion moved to
  `tests/test_azure_entra_bootstrap.py`; source and freshly generated identity
  tests then each passed 52/52, with PowerShell available and no generated
  skip. Ruff lint/format passed on both affected test files. The earlier
  generated identity failure remains recorded.
- **Full generated scripts failure and rerun:** the first complete generated
  scripts run failed during offline image setup because direct PyPI TLS is
  blocked on this laptop. The fresh generated profile's complete scripts
  suite subsequently passed 68/68 with PowerShell and the user-approved HTTPS
  proxy via `OFFLINE_TEST_PACKAGE_INDEX`. The unconfigured failure remains a
  separate failed attempt; the passing rerun is local evidence, not exact-head
  CI or live proof.
- **Read-only Foundry configuration:** inspection reported an endpoint
  authorization scheme type of `Entra` and a blueprint reference present.
  Neither observation proves `AgentBlueprint` endpoint authorization,
  delegated credentials, consent, effective RBAC, per-run identity or safe
  recovery. The documented separate OAuth identity-isolation path remains
  unimplemented and unverified. No current-candidate deployment, live model
  call, permission change or cloud write occurred.
- **Post-run-binding local validation:** the isolated root
  `python -m unittest discover -s tests -v` run completed 124 tests with two
  expected adapter-not-selected skips; the other tests passed. The focused
  hosted publisher suite passed 20 tests. After the test move, the root suite
  ran 125 with the same two expected adapter-not-selected skips, and the
  PowerShell check passed without a PowerShell skip. These are local results,
  not exact-candidate CI or security evidence.
- **New hosted-image build:** an offline `docker build --network none` of
  the new generated hosted context failed: the dependency-install layer was
  not cached for network-none and the approved proxy could not resolve with
  networking disabled. A subsequent normal build passed using the approved
  HTTPS proxy argument and cached dependency layer. Its `--network none`,
  non-root host/import smoke passed, including required `run_id` and
  missing-ID rejection. The exporter logged a failed DNS retry under
  deliberate network isolation; no remote telemetry was proven. The first
  current hosted SDK run failed because it tried to write under `/app` on a
  read-only container; the rerun passed 143/143 in the current generated image
  with `--network none`, read-only root and writable `/tmp` working directory.
  This is a local image, not registry provenance or exact-head CI; the earlier
  offline build and SDK failures remain separate recorded limitations.

### Current blockers — 2026-12-02 20:29 CST

| Issue | Fix | Who is waiting | Action/decision |
|---|---|---|---|
| Reviewer creation returned Graph HTTP 400; the original request ID/body was lost and the matching audit record is not conclusively linked. | Diagnose the cause, reconcile the absent reviewer and regenerate/revalidate the handoff. | Assistant awaits a sanitized audit category from the owner or tenant administrator; owner awaits a safe, diagnosed handoff. | Inspect the failed Add user status without sharing credentials or private identifiers. Do not rerun the old handoff; complete first sign-in/MFA only after a diagnosed, authorized retry. |
| Hosted stage/client wiring, human/run authority, durable execution receipt and recovery remain incomplete. | Wire the stage/client with an authenticated resolver; prove supported delegation and fresh human/case/run authority, receipts and recovery. | Assistant; owner or tenant administrator only for specifically needed, separately authorized consent or RBAC changes. | Keep MCP unmounted/deny-all; investigate the documented options without treating configuration metadata as proof. |
| Candidate review, exact-head CI/security and immutable provenance remain incomplete. | Review the candidate and bind required checks/digests to it. | Assistant awaits review, CI/security and provenance evidence. | The proxy-configured generated scripts rerun passed 68/68; preserve the earlier direct-PyPI TLS failure. High/medium findings may be tracked later; critical/unclassified findings, security-critical checks and required evidence retain their hard stops. |
| Existing-resource rollout and live synthetic E2E are blocked on the prerequisites above and target/operation checks. | Resolve the prerequisites, confirm existing authorization and perform a journaled rollout followed by synthetic acceptance. | Assistant awaits the prerequisites; owner for sign-in/MFA or genuinely additional scoped authorization only. | Verify real model/tool calls, reviewer decision, isolation, recovery and traces on the exact deployment; do not claim live proof now. |

### Earlier increment history

- **Reviewer rejection diagnostics:** the reconciler now validates the Graph
  response `request-id` as a nonzero GUID and, on a future rejected user
  creation, saves it only in the existing owner-only journal. Graph response
  bodies, passwords and tokens are not recorded or printed, and an identifier
  matching request data or the token is discarded. Existing version 1 journals
  remain readable by the updated reconciler; recording an identifier upgrades
  the private journal to version 2, which the older reconciler rejects.
  Malformed identifiers fail closed. Reviewer and demo identity suites ran
  53 tests with one PowerShell-unavailable skip in both source and a generated
  profile. This cannot recover the earlier discarded
  request ID or identify the original HTTP 400 cause. The existing private
  interactive handoff remains pinned to its older script; regenerate and
  revalidate it only after diagnosis and reconciliation, before any retry.
- **Synthetic seed alignment:** the idempotent seed retains the existing
  synthetic example and adds the canonical `ORDER-LOW`, `ORDER-HIGH` and
  `ORDER-DAMAGED` IDs. It verifies existing values without overwriting
  conflicts, and does not change cases, bindings or history. A fresh
  generated profile passed 27 seed/binding tests with disposable PostgreSQL
  and configured Ruff checks. The first run failed four imports because the
  selected interpreter lacked `fastmcp`; after locked offline dependency
  restoration, a second run failed four imports because its module runner
  omitted the `tests` discovery path. The corrected run passed. This is not
  cloud seed or live-tool evidence.
- **Event continuation compatibility:** v2-to-v3 continuation now preserves
  the projection associated with known cursors; explicit external versions
  remain supported and ambiguous cursors require resynchronization rather
  than guessing. A generated profile passed 72 focused frontend tests,
  production build and CSP verification. The first test invocation had no
  installed `vitest`; `npm ci` used the approved registry. Node engine and
  bundle-size warnings remain; live client/server compatibility is unverified.
- **Historical crossed-run probe:** before the local consistency fix above, a
  loopback probe with deliberately crossed custom client/server wiring
  returned a synthetic read for run B to run A for the same authorized human
  and case. It did not demonstrate cross-user, cross-case or role escalation.
  MCP is unmounted by default and the opt-in resolver denies by default; the
  probe required custom wiring. The subsequent exact-run comparison is a
  consistency guard, not independently authenticated active-run authority or
  a durable receipt.
- **Read-only hosted RBAC inventory:** the API identity and target agent were
  matched to the existing hosted configuration. The inspected direct
  agent-scoped role did not contain the explicit
  `Microsoft.CognitiveServices/accounts/AIServices/agents/endpoints/UserIdentityImpersonation/action`
  data action; the project-scope direct/inherited query returned no
  assignments. Group or management-group assignments, deny assignments,
  propagation and effective access were not established. This relates to
  the managed-identity per-user isolation alternative, not proof that the
  selected preview delegation path works or that a role alone solves run
  binding. No Azure role, consent or configuration was changed.
- **Local tool integration:** a graph invocation now has an optional
  host-supplied per-turn context resolver for the bound MCP transport; missing,
  crossed or expired contexts still fail closed before model dispatch. This
  seam does not implement or prove hosted human-to-run authority. The stage
  now fails if a successful read was for a different summary than the one
  requested, and synchronous MCP authentication runs in the bounded worker
  pool rather than blocking the event loop. Before the run-ID guard, a fresh
  generated profile passed 69 graph, stage, MCP and binding tests against
  disposable PostgreSQL.
  An earlier generated 59-test run failed one concurrent-test expectation
  that still used order intent for a payment read and skipped a PostgreSQL
  test; the corrected complete rerun passed. These fixture results are not
  exact-head CI or live Foundry evidence. Server-side correlation for lost
  tool responses remains unverified.
- **Hosted tool-stage packaging:** the previously built hosted image could not
  import `tool_stage` because it imported response and binding types from the
  API-only FastMCP server, while the hosted image intentionally omits that
  server dependency. The unchanged types now live in a profile-owned portable
  module used by both components. The generated hosted archive includes that
  module, and a new regression blocks imports of `fastmcp` during the hosted
  stage import. A freshly generated local hosted image imported the stage as
  UID 10001 with networking disabled and no FastMCP installed; its full hosted
  SDK suite passed 143 tests. The generated MCP/stage suite passed 40 tests;
  the isolated root suite ran 124 tests with two skips. This does not wire or
  authorize hosted tools, prove a live call, or replace exact-head CI/security.
  The first parallel MCP/stage run reported a timeout in a non-timeout case
  whose test helper used a 30 ms deadline for all cases; the test now applies
  the short deadline only to the intentional timeout. An initial build context
  omitted the Dockerfile and a subsequent `--network none` build could not
  resolve the proxy; the standard publisher context and approved proxy/cached
  dependency layer built successfully. The first read-only hosted-suite run
  lacked a writable state directory; the rerun used disposable `/tmp` state.
- **Hosted delegation documentation recheck:** Microsoft's
  [hosted-tool delegation](https://learn.microsoft.com/azure/foundry/agents/how-to/configure-user-delegation)
  documents `AgentOnBehalfOfUser` with an incoming delegated blueprint token
  and a separate interactive per-user `OAuth2` path. With an Azure-RBAC
  managed-identity caller, its
  [per-user isolation guidance](https://learn.microsoft.com/azure/foundry/agents/how-to/isolate-sessions-per-user)
  requires the explicit `UserIdentityImpersonation/action` data permission;
  its presence and any consent are unverified. Platform session isolation
  does not fence delegated users sharing a session, and the application must
  enforce its own user-to-session mapping. Microsoft's
  [direct token-forwarding example](https://learn.microsoft.com/azure/foundry/agents/how-to/use-on-behalf-of-flow)
  uses foreground execution and explicitly prohibits persisting
  token-bearing headers. It is not a safe drop-in for this background,
  recoverable workflow. No configuration or Azure permissions were changed;
  exact case/run authorization and live recovery remain unverified.
- **Reviewer handoff rejection:** the owner ran the authorized interactive
  handoff; Microsoft Graph returned HTTP 400 on user creation. The private
  journal records the user write as rejected and no role assignment attempt.
  A subsequent read-only check matched the intended target and requester and
  found the reviewer absent. The original Graph error body was not retained,
  so the specific cause is unknown; MFA remains incomplete. A bounded,
  read-only audit query found a failed Add user record for the same requester
  and intended reviewer near the handoff, but its reason could not be
  classified and the original request ID was not retained. This candidate
  record does not prove the cause of the HTTP 400. Diagnose the rejection and
  reconcile state before any authorized retry; never collect the initial
  password or other credentials.
- **Local artifact hygiene:** added root `.gitignore` rules for the local
  hosted validation snapshot, Node compile cache, root uv scratch locks and
  the owner-requested local-only progress tracker. Generated implementation
  files and project `uv.lock` files are not covered by these rules. Do not
  add the local artifacts to the PR.
- **Security severity decision:** the owner confirmed that high and medium
  findings may be handled later for the isolated synthetic development POC.
  The existing CodeQL, OSV and Dependency Review configuration already uses
  a critical findings threshold, so no gate code was changed. The local gate
  unit suite and explicit medium/high/critical/unclassified CodeQL and OSV
  fixtures passed. Unclassified findings, secret findings, failed
  security-critical checks and missing or invalid required evidence remain
  hard stops. The high Zod advisory remains open for assistant assessment and
  remediation; it does not block on severity alone. Exact-head security
  evidence remains unverified, and production requirements are unchanged.
- **Owner decision and progress tracking:** the owner selected the strict
  `assigned_reviewer` policy for the synthetic POC. Keep self-decision
  disabled and use distinct requester and reviewer accounts. The working
  candidate remains uncommitted and requires exact-head CI/security and
  independently verified hosted user/case/run authority before tool enablement.
  The local-only `goal-progress.md` tracks goal, evidence and next actions;
  this file remains the repository's authoritative issues/change history.
  An earlier reviewer reconciliation suite passed 29 tests locally, and the
  previously tested interactive handoff hashes matched. A fresh read-only
  preflight matched the prior authorized target, found the proposed reviewer
  absent and inspected existing permission indicators. Actual Graph write
  access, reviewer creation and first sign-in/MFA remain unverified.
- **Hosted authority recheck:** six SDK/bridge and eight fixture
  isolation/denial tests passed, but the managed-identity Foundry call still
  does not prove a delegated human or an independently verified, recoverable
  case/run binding. No resolver was enabled; keep default-deny pending a
  supported delegation and recovery test. The pinned hosting integration
  forwards the current call ID to the Foundry proxy; no documented downstream
  case/run attestation was established. The preferred
  [agent-on-behalf-of-user connection](https://learn.microsoft.com/azure/foundry/agents/how-to/configure-user-delegation#configure-agentonbehalfofuser-preview)
  remains preview and requires a separately reviewed endpoint, scope and
  consent configuration. An app-only managed identity is not a user assertion.
- **Local MCP adapter and image remediation:** parallel work added a local
  host-bound MCP adapter with fixture loopback coverage (41 checks, one
  PostgreSQL skip) and hash-pinned `pip==26.2` bootstrapping in Python
  Dockerfiles. Five local image builds and offline smoke were reported.
  Their generated build contexts were under the checkout and their logs were
  not retained; reproduce outside the checkout after integration. The
  affected inherited pip performs the initial bootstrap against the configured
  index and remains in lower image layers; the hash pin does not remove that
  bootstrap trust boundary. Integration review, authenticated exact-run authority and
  exact-candidate CI/security remain outstanding; these results do not prove
  live Foundry behavior or establish a complete image-security verdict.
- **Local run-context hardening:** the MCP adapter now requires the host's
  per-turn run/channel context and compares it with the resolved binding
  before dispatch. Crossed fixture runs/channels produced zero calls; 45
  tests ran with one PostgreSQL skip. Constructing the context is not
  authentication, and a verified hosted context provider remains absent.
- **Fixture recovery isolation:** four targeted fixture-based tests passed,
  including crossed-user and stale-recovery denial. The first run failed
  because the overlay routes were absent from the import path; it passed with
  the corrected path. Ruff's default-format check failed; the profile-configured
  lint and format checks passed. These fixtures do not prove hosted recovery
  or establish a real authenticated run context.
- **Candidate correctness review:** reported regressions in legacy recovery,
  optional order bindings, unavailable-summary handling, checkpoint versions,
  timeline version negotiation and MCP schema inspection. Local corrections
  passed the targeted backend/frontend checks, schema and MCP startup tests,
  and the full root suite with an external temp directory. The actual hosted
  model-to-tool stage remains unconnected; local fixture checks do not resolve
  the hosted identity blocker or attest to deployed behavior.
- **Correctness-track validation:** local fixes were reported for recovery,
  optional summaries, checkpoint routing and event-version negotiation;
  targeted backend (115) and frontend (196) tests, type-check and Ruff passed.
  MCP schema inspection was fixed by assigning distinct names to selected
  columns; three schema/drift/privilege tests and two MCP-enabled startup and
  legacy-recovery tests passed. The full root suite initially reported seven
  instantiation errors because `TMPDIR` had been set inside the repository,
  conflicting with the instantiator's outside-checkout safeguard. Rerunning
  with `TMPDIR=/tmp` passed all 124 tests (2 skips). This resolves those local
  failures; it is not exact-head CI or hosted identity evidence.
- **Local security review:** no vulnerabilities were identified in the
  reviewed changes. This is a bounded local review, not a passed security
  gate: API security tests were not run without an isolated PostgreSQL URL,
  three tool/MCP test modules failed to import in the uninstantiated overlay
  layout, and at that point no external advisory scan or exact-head gate was run. Reviewer
  reconciliation fixtures passed 29 tests; demo identity fixtures passed 21
  with one PowerShell-dependent skip; 30 backend security tests reported
  passing. Live approval-mode configuration, Entra authorization, database
  privilege, image provenance and deployed behavior remain unverified.
- **Generated security and MCP rerun:** 83 security, MCP and tool-binding
  tests passed without skips against a disposable loopback-only PostgreSQL
  instance in the generated profile. The first attempt ran the API security
  class but had four import errors because the root environment lacked
  `fastmcp`; restoring the generated profile's declared dependencies with
  `uv sync --locked --offline` resolved those import errors. The test
  container was stopped. Logs are retained in the session workspace. These
  fixture and local database tests do not establish live hosted authority,
  deployed configuration, an external advisory scan or exact-head gates.
- **Default CORS regression test:** a regenerated default-backend suite
  initially failed one of 189 tests because its expected exposed headers
  omitted the `X-Workflow-Event-Max-Version` header needed by event-version
  negotiation. The test now compares the complete expected header set
  case-insensitively and without relying on order. A fresh external
  regeneration passed all 189 tests and Ruff lint/format against disposable
  PostgreSQL. No CORS runtime behavior or authorization was changed.
- **Generated frontend rerun:** the default frontend passed 196 tests,
  production build and CSP validation after independent regeneration. The
  concurrently run profile frontend failed three of 226 tests: two timed out
  and one failed to find an approval control. The profile backend suite was
  running at the same time. A single-worker rerun passed all 226 tests plus
  build and CSP validation; the earlier failure remains recorded and its
  cause was not established. Both installs emitted Node engine warnings and
  both builds reported large-chunk warnings.
- **Generated profile, evaluation and browser checks:** a freshly generated
  profile backend ran 507 tests with one real-provider skip against disposable
  PostgreSQL and passed configured Ruff lint/format. PostgreSQL connection
  `ResourceWarning`s were emitted; their cause remains unverified. Nine
  canonical deterministic scenario tests passed without skips. The generated
  evidence runner marked local factory passed but release blocked; the
  readiness validator returned `unverified` as expected. The evidence
  identifies an uncommitted local working tree, not an exact Git revision.
  The first full default browser history run failed all three durable-event
  tests because their mock still expected a v3-first negotiation. Updated
  fixtures now model the v2 probe, explicit v3 advertisement and v1 fallback.
  Freshly generated default and profile projects each passed one Studio and
  eight history/event browser tests. These are isolated synthetic fixtures,
  not browser-to-Foundry or live approval evidence.
- **Generated profile Compose:** built and started the external profile
  project against a disposable PostgreSQL volume on a unique loopback port,
  using the approved Python and npm proxies. Profile migrations completed;
  health returned `204`, unauthenticated case access returned `401`, the
  response had CSP, and the API ran non-root with `0700` checkpoints. Its
  task-specific containers and volumes were removed and verified absent.
  This does not cover authenticated browser behavior or live Foundry/Azure.
- **Generated default acceptance:** 52 generated default verification tests
  passed without skips against disposable PostgreSQL. The local evidence
  runner reported approval and recovery passed, explanation and browser hint
  unverified, and the readiness validator returned `unverified` as expected.
  Evidence is labeled `uncommitted-working-tree`, not a Git SHA; the test
  container was stopped.
- **Local dependency advisory scan:** checksum-pinned OSV-Scanner `2.7.1`
  scanned an uncommitted source snapshot and its generated profile without
  suppression. The gate evaluator reported two high findings and no critical
  or unclassified findings: both are the same
  [GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5)
  advisory for frontend `zod==4.2.1` in source and generated lockfiles. The
  advisory concerns memory exhaustion on oversized arrays; applicability to
  this application's AG-UI usage is not established. The approved npm proxy
  offers fixed versions `4.6.6` and `4.6.7`. Owner: assistant; disposition:
  assess exposure and a pinned upgrade as a non-critical follow-up, and
  preserve this finding for exact-head triage. The scanner result does not
  cover the base images, CodeQL or deployed behavior and is not an exact-head
  GitHub security-gate pass. The first snapshot command reported a tar option
  ordering error and inadvertently copied local-only validation artifacts;
  those specific temporary copies were removed and the successful scan used
  a corrected snapshot that excluded them and `goal-progress.md`. The first
  evaluation attempt failed because the snapshot lacked Git's manifest
  inventory; a temporary local index in the corrected snapshot enabled the
  reported evaluation without committing or publishing it.
- **Fresh external-context image build:** regenerated base and Order
  Resolution profile projects outside the checkout and built/smoke-checked
  five base/profile API, offline and hosted images through the approved proxy.
  All five report `pip==26.2` and clean `pip check`; build evidence is in
  `/tmp/pr62-final-build-aKp3ty` with source archive SHA-256
  `71b917e2528ddbf0579b82365e30b4f407888d2d581e83000cfc955d068efa29`.
  The emitted local build hashes are not registry digests or independent
  provenance. The initial pip bootstrap and lower-layer advisory caveats
  remain; no external image-advisory scan was performed.
- **Base-image dependency advisories:** the experimental offline image
  inherited `pip==25.0.1`, which public advisory metadata associates with
  six advisories (five medium and one low). The locally built hosted image
  inherited `pip==26.1.2`, which is in the affected version range of medium
  `GHSA-qwm4-qh6w-59xr`. Applicability and exploitability in these images
  have not been established. The local `pip==26.2` remediation and its
  bootstrap/lower-layer caveats are recorded above. Owner: unassigned.
  Follow-up: assess actual applicability and exact-candidate image security
  evidence before rollout; do not treat an advisory lookup or fixture tests
  as a full security gate.
- **Stock offline profile build:** a generated profile with the original
  Dockerfile and stock base built without cache through the approved proxy.
  Its portable backend lock selects `cachetools` `8.0.2`, `cyclopts` `5.5.3`,
  `httpx2`/`httpcore2` `2.16.2`, `platformdirs` `4.14.8` and `uncalled-for`
  `0.6.2`; `certifi` stays at `2026.10.23`. The lock SHA-256 is
  `859be002b0ced62822fd8ec8ddb3ceb95cfb05b7e659e44d28fd209e012d4f42`.
  `pip check` and network-isolated approved/rejected synthetic decisions
  passed. The first smoke attempt passed a tag instead of the required
  immutable image ID and failed the isolation check; the ID-based rerun
  passed. The generated script suite ran 66 tests with one PowerShell skip.
  Focused OSV queries found no matches for the six changed package versions;
  the inherited pip advisories above remain unassessed.
- **Owner-approved hosted dependency downgrade:** the generated hosted image
  built without cache from the approved proxy with TLS and dependency hashes
  enforced. The canonical lock selects `httpx2`/`httpcore2` `2.16.2`,
  `openai` `3.59.0`, `regex` `2026.11.24` and `uvicorn` `0.54.0`, while
  preserving `certifi` `2026.10.23` and the approved core wheel hash. The
  working-tree requirements matched the build input (SHA-256
  `853abdeb3d4a0352711670c34361f1e968026f32b6c457b68c1c77092ddd4ec2`),
  and a fresh generation reproduced the build context and source archive
  (SHA-256 `5c2e3cee28b02495d009e8ce8caa54dd14c86466663ca4e4e5a3072158ca433a`).
  `pip check`, non-root offline mock-server construction and 142 SDK tests
  passed; SDK tests used a writable temporary working directory after an
  initial fixture-directory permission error under `/app`. A focused OSV
  query found no matches for the five changed versions. This is local,
  uncommitted-candidate evidence, not a full security gate or live execution.
- **Dependency Review follow-up:** the owner updated the correct repository's
  security settings; the exact published PR dependency diff returned 200 and
  [security-gate attempt 3](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46784376626)
  passed at `8166f213`. The specific setting responsible was not isolated.
  Neither result covers the uncommitted candidate.

- Added optional Order/Payment summary intent to the local request contract and
  opt-in model stage. No selection skips model and tool calls. Selection does
  not grant tool permission or trigger hosted execution.
- **Identity gap:** the current API-to-Foundry caller uses the API's managed
  identity, not the signed-in human. Toolbox user delegation is not proof of
  human/case/run authority on this path. Official Foundry guidance requires
  preview `AgentBlueprint` endpoint authorization and delegated downstream
  scope for custom-MCP `AgentOnBehalfOfUser`, or separate interactive OAuth2
  consent. Neither path is implemented or verified for this invocation and
  recovery. Pinned AgentServer persists forwarded client headers, so no
  bearer-like proof may be forwarded there. Keep hosted tools default-deny.
- **Current local verification:** root contracts passed 123 (2 skips),
  publisher 20, generated default/profile backend 189/480 (profile: two
  skips, including hosted-source integration and real-provider evaluation),
  hosted SDK 142, frontend default/profile 192/222 with both builds and CSP,
  isolated history/Studio browser 2 each, and generated backend Ruff
  lint/format. A parallel profile UI test hit its five-second timeout and
  passed on the serial rerun. A fresh offline working-tree source scan
  excluding the pre-existing untracked validation directory reported zero
  secrets. The generated profile script suite ran 63 tests with one
  offline-isolation build **error**: Docker's TLS handshake to the official
  PyPI wheel host failed during `uv` installation. These checks cover an
  uncommitted working tree, not exact-head GitHub evidence.
- **Dependency Review investigation:** the dependency-diff endpoint returned
  HTTP 403 even for `main...main` on this public, nonfork repository, while
  another public repository returned 200 using the same token; normal commit
  comparison succeeded and rate-limit capacity remained. Zero visible
  dependency manifests suggest, but do not confirm, a disabled Dependency
  Graph. That investigation preceded the owner settings update and successful
  baseline rerun described above; the original failed run remains a failure.

- **Decision:** approved local implementation and verification of two
  permissioned read tools and four demo actors; design and measurable
  acceptance are in the [archived profile design](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/profiles/order-resolution/overlay/docs/order-resolution.md#permissioned-read-tool-increment).
  Preserve existing deterministic resolution and approval behavior. No
  provider-side tool execution may bypass the application interceptor.
- **Status:** in progress; source remains uncommitted on baseline `8166f213`.
  Final integration and live operation are unverified; exact-head security and
  CI have not run. The disposable four-case local proof exercised
  real loopback MCP transport and PostgreSQL with fixture model responses,
  identities and policy, not live inference or Entra. It is not proof of
  integration, hosted identity, or a live demonstration.
- **Partial local integration evidence:** generated backend default/profile
  tests passed 189/473, with 22/119 psycopg `ResourceWarning`s respectively
  and one explicit real-provider skip in the profile; warning cause remains
  unverified. The generated profile canonical Order Resolution contract/adapter
  suite passed 9 tests against disposable PostgreSQL with no skips; this is
  deterministic local scenario evidence, not live model or hosted-tool
  evidence. Hosted tests passed 142. Generated frontend
  default/profile tests passed 191/221 serially; builds and CSP passed. An
  initial concurrent frontend run failed/timed out, was fixed and rerun.
  Real HTTP MCP and disposable PostgreSQL passed with fixture identities, not
  hosted/live identity. An earlier Chromium history v3-version assertion
  failed and was fixed; latest isolated fixture history (8 tests) and studio
  (1 test) each passed for both generated candidates. Default Compose smoke
  passed migration, synthetic seed, health `204`, unauthenticated `401`, CSP
  and non-root checks with teardown. Separate isolated origin-security (3)
  and profile signed-out (1) browser tests passed. Offline hosted image build
  **failed**: the approved package proxy did not expose locked `httpcore2`
  `2.17.0`; a separate official-index build failed the TLS handshake to
  `files.pythonhosted.org` inside Docker. Startup was not run for either failed
  build. The later owner-approved downgrade is documented above; hashes remain
  required. These observations do not prove the final candidate.
- **Separate alternate image proof:** a private Dockerfile using a
  host-downloaded, `--require-hashes` verified Python 3.13 wheelhouse built
  with `docker build --network none`; its container passed non-root
  Responses-server startup under `--network none`, with an expected offline
  telemetry-export retry warning. This is not a successful build of the
  unchanged repository Dockerfile; exact-head image verification remains
  unverified. No cloud requests occurred.
- **Unchanged Dockerfile diagnostic:** using its existing HTTPS package-index
  override with an alternate public mirror built a locally staged context,
  installed the locked `httpcore2==2.17.0` with required hashes and passed
  `pip check`, non-root and offline server startup. No source was changed.
  The alternate mirror is not an approved source, the build was not from the
  generated CI context, and this result does not resolve the official-index
  TLS failure or prove exact-head image provenance. Keep the approved mirror
  or a trusted build network as the release prerequisite.
- **Local secret scan:** a clean snapshot of tracked and untracked candidate
  source, excluding the pre-existing unrelated `.hosted-validation-check`
  directory, plus a freshly generated profile, returned zero findings using
  CI-pinned Gitleaks 8.30.1 and official configuration with verified checksums,
  redaction and ignore bypass. The initial tar snapshot command had invalid
  option order and was discarded; the corrected command used pipefail and
  excluded the directory. This working-tree scan does not establish exact-head
  GitHub security-gate or Dependency Review success, final-candidate coverage,
  or live-resource security.
- **Bounded toolbox experiment:** Python 3.12.3 and pinned MAF Core 1.26.0,
  Foundry 1.16.2, Foundry Hosting 1.0.0b261112, AgentServer Responses 2.4.0
  and MCP 2.3.0 exercised actual public FoundryToolbox construction/discovery
  and native MAF middleware with controlled model/identity fixtures and
  loopback MCP. Allowed zero-argument call: 1 dispatch/1 terminal execution;
  denied: 0/0; current nested profile request rejected before dispatch: 0/0.
  Foundry service, delegated/workload authentication and API run binding were
  not exercised. An adapter may be feasible; this is not architecture approval
  or an authorized solution. Hosted and input blockers remain.
- **Intake evidence:** PR #62 baseline `8166f213` had successful readiness CI;
  Dependency Review initially returned HTTP 403 and the security gate failed.
  The unchanged gate passed on the later baseline rerun noted above. These
  results belong only to that baseline, not the current candidate.
- **Readiness:** exact-head readiness evidence has not been produced because
  this worktree is uncommitted.
- **Next:** resolve hosted authority and hosted input integration, investigate
  concrete blockers, and rerun affected checks on the integrated candidate.
  Test isolation, no-dispatch denial, lifecycle compatibility, independent
  generation and repeatable identity reconciliation; record exact-head local,
  CI, security and provenance evidence. Confirm already granted authorization
  for the exact target and operations; obtain separate approval only for
  identity, consent, migration/seed, deployment or live-test operations outside
  that scope. Track non-blocking advisory and warning follow-ups separately.
  Live sign-in, model, transport and trace evidence are distinct.
- **Hosted authority blocker:** pinned AgentServer persists capability headers
  for recovery; a safe protected authority transport is not yet established.
  Do not bypass it. Read-only Azure configuration was inspected; no
  current-candidate deployment, live model call, permission change or cloud
  write occurred.
- **Hosted input-contract gap:** the optional bounded order/payment intent now
  exists locally. Its hosted admission, persistence, idempotency and protected
  transport are not verified; local intent is not proof of live model behavior.

## PR #62 - Shared approval MVP and security gate decision

- On 2026-12-01 the owner selected a server-selected, per-case-bound
  `assigned_reviewer` default and opt-in `app_users` policy for isolated
  synthetic development. Admitted `Workflow.User` principals with the
  required delegated read/write/approve scopes may decide shared cases,
  including their own. Existing strict and legacy cases retain their policy;
  the legacy protected self-decision flag remains off. No reviewer setup is
  needed for the selected shared milestone.
- The new GitHub and application security gate is required before that
  milestone, superseding the earlier deferral below. Block critical findings,
  verified secrets, failed security-critical checks and missing/stale/failed
  required evidence; track lower findings with owner and follow-up. Production
  rules do not change. The earlier HTTP 422 produced no model-review verdict.
- Local validation completed: root contracts passed 121 tests with 2 optional
  skips; generated default/profile backend tests passed 188/424 (one profile
  skip); frontend tests passed 188/218; hosted SDK tests passed 140; isolated
  browser suites passed 11/8; publisher and infrastructure tests passed 20/9.
  Both generated Compose candidates passed migration, startup, health/auth,
  CSP, non-root and checkpoint-permission checks. Nine deterministic scenarios
  passed, but the independent unsigned readiness report remains `unverified`
  with validator exit 1.
- Intake settings reported CodeQL default setup not configured, Dependabot
  alerts/updates disabled and secret scanning/push protection enabled; no
  rulesets were visible. This does not establish scanning coverage, results
  or merge enforcement. The prior CI at `5e5d53e4` applies only to that
  committed head. The remediation is committed at `9ec78ce`; readiness CI
  passed 8/8, but the security gate remains blocked by Dependency Review.
  Branch enforcement and Azure results remain unverified.
- The first exact-head scan, run
  [46755237201](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46755237201)
  for `ab4194c`, reported one critical hosted-agent dependency advisory:
  `certifi==2026.7.22`, `GHSA-6q48-6c7w-9gw2`. The source and requirement pins
  now use `certifi==2026.10.23`, newer than the advisory's fixed release.
  The CodeQL SARIF evaluator was corrected to include extension-defined rules
  and gained a regression test. A generated hosted image passed offline
  startup as non-root with the pinned version and `pip check`.
- That same run's `maf-independent` failure was traced to the default and
  Order Resolution candidates sharing a test database: the profile migration
  left revision `0002`, which the default migration graph cannot locate. CI
  now creates and uses a separate profile database; root contracts passed
  121 tests with two optional skips after this change. Readiness CI passed
  8/8 at both `1738b43` and `9ec78ce`.
- Dependency Review returned HTTP 403. A repository API enablement request
  did not yield a dependency-graph status on subsequent reads, so availability
  remains unverified; the gate threshold was not weakened. No Azure rollout
  occurred.
- Readiness CI passed all 8 jobs at `1738b43`. The corresponding security run
  had no critical or unclassified OSV findings in its head/merge reports, but
  the evaluator rejected OSV's `unknown` source type for recognized
  `requirements*.txt` files and omitted `vulnerabilities` arrays. The parser
  now accepts those cases only for expected requirements files and validates
  both downloaded reports locally. Commit `9ec78ce` passed readiness CI 8/8;
  its security run passed OSV, CodeQL, Gitleaks and application-evidence jobs,
  but failed Dependency Review with HTTP 403. The repository API has not
  confirmed dependency-graph status. Browser diagnostics found no Linux
  browser in WSL, and installing one requires sudo; no setting change has
  been verified. A Windows browser requires Copilot CLI running natively on
  Windows.
- **Closeout (2026-12-01):** PR #62 remains draft. At closeout, its exact head
  was `010f801`; this documentation-only update requires fresh exact-head
  workflow checks after it is pushed.
  Readiness CI passed 8/8
  ([run 46766213150](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46766213150)).
  The security run
  ([46766213193](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46766213193))
  passed OSV, CodeQL, Gitleaks and application-evidence jobs, but Dependency
  Review returned HTTP 403, so the fail-closed gate is blocked. The critical
  `certifi` advisory is fixed; no critical or unclassified OSV findings were
  reported at this head. No browser connection or dependency-graph setting
  change was available/verified, and no Azure changes were made.
- **Next steps for 2026-12-02:** first check readiness and security workflow
  results for the latest pushed documentation commit; do not rely on evidence
  for a previous SHA. Then use a connected browser from Copilot CLI running
  natively on Windows, or the repository administrator UI, to verify/enable
  Dependency Graph. Rerun the exact-head gate and record SHA, run IDs, findings
  and merge-enforcement evidence. Keep PR #62 draft. If the gate passes,
  reassess the scoped existing-resource rollout only after separate
  reviewer/MFA and operational prerequisites; if the 403 persists, keep the
  gate fail-closed and make no Azure changes. Prove mixed-revision safety or
  quiesce and drain old sessions and queued effects before shared submissions.

The sections immediately below describe the previous distinct-identity plan
and security-gate deferral, retained as historical evidence.

## PR #62 - Owner-attested personal synthetic POC

- The owner confirmed this is a personal, single-operator nonproduction tenant
  and directed that the tenant and development API be recorded as
  **owner-attested** isolated nonproduction. This is an assertion, not
  independent verification. The narrow exception covers only this synthetic
  Order Resolution POC; shared or production tenants and workflows requiring
  two different people retain independent review. Production provisioning is
  outside the development reconciler.
- The reconciler labels this exception without changing its distinct-account,
  existing approver-role, permission, password, MFA or no-replay boundaries.
  A read-only tenant, API, reviewer and existing-permissions check is still
  required before any write. The owner may operate both separate accounts;
  that does not constitute independent human oversight.
- A read-only Graph check found the current requester is an enabled guest.
  The prior reconciler accepted only member requesters. The owner-attested
  personal POC path now also accepts an enabled guest requester, while still
  requiring a distinct cloud-only member reviewer; live sign-in and
  authorization remain unverified.
- Source and independently generated reviewer suites each passed 29 tests;
  Ruff passed. The pinned isolated root suite passed 118 tests with two
  optional skips. The read-only preflight matched the tenant, API, requester,
  absent reviewer and approver role, and inspected existing permission
  indicators and member defaults. The private target binding is
  owner-attested; successful Graph writes remain unverified.
- The guest administrator's full PostgreSQL UPN succeeded in read-only
  inspection. Migrations `0007`/`0008` are needed; table ownership and existing
  runtime role/default privileges were inspected. No migration or reviewer
  creation was performed. The user already authorized the scoped live actions.

Next: use the trusted-terminal reviewer handoff, pause for first sign-in and
MFA, and verify exact-head CI before the scoped rollout.

## PR #62 - Deferred GitHub and application security gate

- The user selected GitHub Advanced Security capabilities plus application
  security tests and human finding triage as the future
  [archived security gate description](https://github.com/ppenumatsa1/agent-blueprints/blob/e9633b982f21df422e649f3702536d5adcb6c779/docs/azure-foundry/application-security.md#github-and-application-security-gate);
  an AI-model assessment is not required. The earlier model-review attempt
  was blocked and returned no verdict, not a clean result.
- The new gate is backlog for the iteration after the synthetic development
  POC cycle; it is not implemented or passed. Existing critical and
  security-critical checks, distinct-actor authorization, self-decision
  denial, idempotency, privacy controls and explicit live authorization remain
  in force. The narrow owner-attested personal POC exception above supersedes
  the earlier independent-review prerequisite only for that case; production
  readiness is not implied.
- A read-only GitHub check on 2026-12-01 reported CodeQL default setup not
  configured, vulnerability alerts and Dependabot security updates disabled,
  and secret scanning and push protection enabled. No GitHub settings changed.
- A freshly generated profile from `1bdc245` passed all nine canonical
  scenarios against disposable local PostgreSQL with synthetic identities;
  eight isolated Chromium checks also passed with fixtures. The browser run
  emitted Node engine and bundle-size warnings. Neither run proves live
  reviewer authentication, Foundry recovery or trace correlation.
- A read-only check found the existing PostgreSQL server `Ready`; the previous
  database authentication failure was not retried and remains unresolved.
  Prior POC snapshots show template-only app updates preserved identities,
  configuration and recorded secrets for those updates; the current rollout
  path still needs its own review and checks.

Next: prepare the scoped, authorized end-to-end cycle; implement and verify
the security gate in the next iteration with exact-candidate evidence.

## PR #62 - Reviewer safety and two-phase closeout

- An independent correctness review found four reviewer-reconciliation issues.
  Assignment reads now request Graph's eventual-consistency header and count
  on every page, rejecting missing or inconsistent counts; replication delay
  still requires independent inspection. Password entry aborts if terminal
  echo cannot be disabled. A definite Graph HTTP 400 user-creation rejection
  is recorded separately from an unknown outcome, allowing an explicit later
  retry. A previously confirmed, subsequently removed role can be restored
  only after independent verification and an explicit flag; pending ambiguous
  writes cannot be overridden. Existing reviewer passwords are never reset.
- The [historical two-phase runbook](https://github.com/ppenumatsa1/agent-blueprints/blob/ab79eb084c12051cc8e56459bb2de1bf06bfa3e5/docs/azure-foundry/hosting.md#pr-62-resumable-distinct-identity-closeout)
  separates reviewed Entra provisioning and the user-driven MFA pause from
  an explicitly authorized existing-resource rollout. It documents forward-only
  migration and incomplete image-only rollback boundaries. The session
  checkpoint can track the handoff. A scoped profile migration action inspects
  the baseline and applies only missing `0007`/`0008` transactionally, with
  runtime privilege checks and no firewall or grant changes. Local disposable
  PostgreSQL tests cover selective application, reruns, drift and rollback on
  missing access; live execution remains unverified. The broad existing
  deployment/migration scripts remain unsafe as unattended existing-resource
  adapters.
- Read-only checks matched the prior tenant/subscription and observed the API
  approver role, disabled self-approval, active fixed Foundry route, apps,
  registry and some ARM actions. PostgreSQL authentication failed for the
  current identity; `0007`/`0008` and schema-owner/runtime access remain
  unverified. Nonproduction isolation, reviewer selection, full data-plane
  permissions were pending at that preflight. The later decision above
  supersedes the model-review prerequisite without claiming a verdict. No live
  resources or identity assignments were changed.
- Local evidence: 26 reviewer tests passed in the generated profile; eight
  scoped-migration regressions and the existing start-claim migration test
  passed against disposable PostgreSQL 17. The generated API/event suites
  passed 89 tests with one optional skip; generated backend Ruff checks passed.
  The isolated pinned root contract suite passed 118 tests with two optional
  skips, and the publisher suite passed 20. The generated script suite first
  failed to build its offline test image because public PyPI's TLS handshake
  failed; with the user-provided package proxy it passed all 42 tests. The
  default generated project excludes the reviewer provisioner.

Next: collect one scoped live decision and verify exact-head CI. Do not treat the
correctness review as a security verdict or the conditional offline reviewer
preview as a tenant diff.

## PR #62 - Generic development reviewer (in progress)

- The user selected separate requester/reviewer identities and a reusable
  generic development reviewer. Self-decision remains disabled.
- Existing ARM Bicep does not create Entra users. Microsoft Graph Bicep
  documents users as existing-only and does not support Graph what-if.
  Graph Terraform's ordinary user request body is not write-only; placing an
  initial password there would persist it in state. The opt-in desired-state
  Graph reconciler uses existing Azure CLI authentication and Python instead.
- The reviewer specification is disabled by default, targets only the
  existing API's `Workflow.Approver` role and does not change the app
  registration. The private journal records only hashes and operation status;
  the initial password is entered interactively and sent only in memory.
  Twenty-two offline tests passed in the source overlay and an independently
  generated profile, including an isolated Python run outside the checkout.
  They cover safe reruns, ambiguous writes, role and tenant guards, and
  secret-free state. The default generated blueprint excludes the provisioner.
  Independent review and exact-head CI are pending; no live Entra or Azure
  changes have been made.

Next: independently review the local reconciler and verify the actual
nonproduction tenant, Graph permissions and MFA policy. Live provisioning
requires separate authorization.

## PR #62 - Earlier single-user POC graph, replay, and telemetry

The self-decision variant below is retained as historical local work and is
not selected for the current distinct-identity POC.

- Integration review reproduced early failure completion and a near-limit
  invalid-input case stranded before execution. Local fixes preserve native
  recovery and validate the eventual failure payload before persistence.
  An intermediate hosted test failed while terminal-checkpoint proof was
  unavailable; the unchanged integration assertion now passes after
  case-bound completed-response reconciliation. The PostgreSQL API class
  passed 52/52 and SDK/client tests passed 23/23. A pinned-SDK fault test
  showed that response completion does not prove a terminal checkpoint was
  saved; live retrieval and recovery remain unverified.
- A later clean, locked generated-backend run had one error in 404 tests:
  the graph integration test imported the hosted SDK before CI installs it.
  The optional real-provider test was also skipped. The backend test now uses
  an SDK-shaped response fixture, while the actual pinned-SDK fault test
  remains in the separately installed hosted suite. A fresh clean generated
  run executed 404 tests with one optional real-provider skip and no failures;
  the hosted suite passed 132 tests. The failed run remains recorded. Psycopg
  emitted local connection ResourceWarnings; exact-head CI remains pending.
- The general-purpose synthetic nine-case adapter and deterministic
  business/technical evaluation passed locally. Model, browser and provenance
  evidence remain unverified, and the independent release result is blocked;
  these results do not prove live distinct-identity approval or recovery.
- Generated default/profile frontends passed 183/202 unit tests, builds, CSP
  and 33 isolated browser checks. Two profile tests initially timed out during
  concurrent suites; a solo rerun passed without changing timeouts. Node
  warned that the local 22.19 runtime is below a dependency's engine range,
  and Vite warned about large chunks. The first local Compose build failed a
  public PyPI TLS handshake; retrying with the user-provided package feeds
  passed health, authentication, CSP and non-root checks.
- Added an explicit `isolated-development` scope guard around the existing
  default-off self-decision flag. The journaled hosted publisher preserves the
  opt-in in its publication identity; the database-owner grant, expiry,
  authenticated roles, audit and synthetic-effect protections remain.
- Added POC-only result labels and a canonical-evaluation guard. POC `ORS-009`
  verifies an ungranted same-user decision is denied and audited without
  changing the pending case or effects. POC `ORS-005` is reported blocked,
  not passed, until an actual hosted recovery is observed.
- A bounded prior synthetic trace correlated four 404 dependency spans with
  state-store lookup warnings and one with a task-store lookup warning. The
  pinned SDK handles some missing lookups; their spans remain failures.
  Allowlisted state/task operation labels retain origin-only URLs, status and
  parentage in focused local tests. The native portal may still display generic
  HTTP names because the exporter derives them from the sanitized URL.
- Local evidence so far: 54 acceptance/configuration/evaluation tests and 20
  journaled publisher tests passed; the new telemetry label/bootstrap tests
  passed. Graph, replay, AG-UI, browser tracing, full local checks, exact-head
  CI, live deployment and live scenario evidence remain in progress or
  unverified. Policy #65 and SDK privacy #66 remain open.
- A new publisher regression initially failed in the credential-free CI
  environment because it imported the optional Azure SDK. The offline test
  now uses a model stub: all 20 publisher tests pass with only
  `requirements-dev.txt`, and the actual installed SDK model separately
  preserved the POC flag, scope and image.
- The user explicitly authorized abandoning old development checkpoints.
  Local compatibility tests show the new graph rejects an old checkpoint
  without an effect; preserving or draining disposable sessions is not a
  rollout prerequisite. Authentication, authorization and idempotency remain
  required, and live Foundry behavior is unverified.

The earlier proposed self-mode activation was not reviewed or deployed. The
current request selects the distinct-identity flow and stops before live
Entra or Azure changes; the scope marker alone does not establish isolation.

## PR #62 - Trace readability (matched routes & callback labels) and Workflow Studio visual polish

Follow-up hardening addressing Application Insights / Foundry trace readability
and visual-only polish of Workflow Studio (zero new UI features, routes, or
controls; preserving all native MAF/AgentServer instrumentation and security
boundaries):

- **API server span route-template naming (`blueprints/maf/workflow/backend/app/infrastructure/telemetry.py`, `app/api/middleware.py`):**
  - After `call_next` completes, when FastAPI resolves a matched route template
    (`route.path` on `request.scope["route"]`), record `http.route` and call
    `span.update_name(f"{method} {route_path}")` on the server span while
    keeping metric/log `operation="http.request"` and fallback span name
    `"http.request"` for unmatched routes (preventing raw path/UUID/query
    cardinality leaks on 404 probes).
  - Verified against `azure-monitor-opentelemetry-exporter==1.0.0b59` that
    `SpanKind.SERVER` HTTP spans export both `RequestData.name` and
    `envelope.tags["ai.operation.name"]` as `f"{method} {route_path}"`.
- **Hosted callback allowlisted labeling (`profiles/order-resolution/hosted-agent/src/order_resolution_hosted/observability.py`):**
  - Extended `OriginOnlyHttpSpanProcessor` to match outgoing API callback URLs
    against a static allowlist of 10 case-bound `/api/internal/hosted/v1/...`
    templates, setting `http.route` and `blueprint.callback.operation` (e.g.
    `hosted.bindings.start`, `hosted.finish`, `hosted.events.append`) and
    renaming the OTel span while keeping `http.url`/`url.full` strictly
    origin-only (`https://<host>/`).
  - Verified against `azure-monitor-opentelemetry-exporter==1.0.0b59` that
    client HTTPX spans still keep `RemoteDependencyData.data` strictly
    origin-only and strip standard `http.*` attributes, while exporting
    `blueprint.callback.operation` into `RemoteDependencyData.properties` for
    unambiguous KQL and Foundry trace inspection without leaking case IDs.
- **Diagnostic KQL upgrade (`profiles/order-resolution/verification/queries/workflow-transaction.kql`):**
  - Surfaces route-templated API `requests`, `blueprint.callback.operation` on
    hosted callback dependencies, workflow stage and native MAF/AgentServer
    spans, and failed/retried/slow dependencies without sampling away rows.
- **Visual-only Workflow Studio polish (`blueprints/maf/workflow/frontend/src/styles.css` and presentation-only class hooks in `latest-output.tsx`, `history-sidebar.tsx`, `test-tools.tsx`):**
  - Refined typography, elevation hierarchy, balanced 3-column desktop layout,
    2-column responsive structured form fieldsets, semantic status/connection
    pills, left-accented stage timeline cards, clearer proposal vs
    verified-applied separation in Latest Output, and collapsible Test Tools
    styling across light and dark themes.
  - Preserved all ARIA semantics, CSP inline theme script hash, and existing
    profile defaults.
- **Local verification (isolated disposable environments, cleaned up after run):**
  - Default backend full suite against disposable PostgreSQL 17: `187/187` OK;
    Order Resolution backend full suite: `341` OK (`2` skips).
  - Hosted-agent full suite: `119/119` OK (incl. `test_httpx_privacy.py`
    exporter verification); root contract suite: `118` OK (`2` expected
    optional adapter skips, incl. `test_app_insights_correlation.py` `9/9`).
  - Default frontend: `121/121` Vitest, build, CSP, Playwright `studio-shell`
    `1/1`; Order Resolution frontend: `131/131` Vitest, build, CSP, Playwright
    `studio-responsive` `13/13` (light + dark at `390px`/`960px`/`1440px`,
    axe-core `0` violations, zero horizontal overflow) and `studio-shell` `1/1`.
  - Ruff lint and format clean across default backend (`64` files), Order
    Resolution backend (`112` files), and edited hosted/root test files.
  - Next: push to draft PR `#62`, verify exact-head CI `8/8`, and execute the
    authorized existing-resource Azure POC deployment (`azure-poc-deploy`)
    followed by live `ORS-001`, DB, App Insights KQL, and signed-out Playwright
    verification.

## PR #62 - Wave 2 triage fixes: background observation flush and nginx TLS depth

Follow-up fixes for the two concrete defects surfaced by the authorized Wave 1
Azure development POC cycle on `8efb33127f9bbabeb9718fb2b0e7b026c9085b5c`
(existing-resource deployment; zero secret/identity/ingress drift; `ORS-001`,
`ORS-004` post-completion replay, `ORS-006`, `ORS-007`, and `ORS-008` all 3
variants executed live with Studio v2, managed-identity SSE, Isolated Test
Tools, PostgreSQL effects, signed-out Playwright smoke, and connected App
Insights trace showing 0 duplicate spans and 0 unresolved internal hops):

- **Fixed hosted observation flush for stages 4–6 under `resilient_background=True`:**
  - *Root cause:* In `azure-ai-agentserver-responses==2.4.0`, `POST /responses`
    with `background=True` ends the HTTP foreground `create_response` span (and
    fires `InvokeAgentSpanHook.on_span_end`) as soon as `created`/`in_progress`
    are yielded, before the forked background task completes `authorize_start`
    and `workflow.run`. As a result, Batch 1 (`authorization`, `policy`,
    `proposal`, `recording`) flushed during `authorize_start`, while Batch 2
    (`approval`, `effect`, `persistence`, `complete`) was never flushed, leaving
    live `ORS-001` step timelines `incomplete` (`6/12` events).
  - *Fix:* Added `stage_completion_observer` in
    `profiles/order-resolution/overlay/backend/app/order_resolution/observability.py`
    invoked in `workflow_stage_span`'s `finally:` block (preserving native
    MAF/AgentServer spans with zero extra spans and no private SDK hooks); made
    `InvocationObservations` task-detached-aware with idempotent `finish()`,
    safe cross-context `ContextVar` cleanup, `owns_hook_completion()` /
    `hook_status()`, and `on_delivery_failed` retry enqueueing in
    `profiles/order-resolution/hosted-agent/src/order_resolution_hosted/observations.py`
    and `observability.py`; and added `finish_invocation(exc)` on exception
    paths in `authorize_start` and `authorize_resume` in `application.py`.
- **Persisted nginx TLS verification depth in `scripts/azure/deploy.ps1`:**
  - Added `proxy_ssl_verify_depth 4;` alongside `proxy_ssl_verify on;` so the
    generated web Container App proxy verifies the 4-level upstream Container
    Apps TLS certificate chain without manual build-time patching.
- **Regression tests and local verification:**
  - Added 4 background-mode regression tests in
    `profiles/order-resolution/hosted-agent/tests/test_observations.py`
    covering early `on_span_end` before `authorize_start`, mid-flight
    `on_span_end` after `authorize_start`, failed `authorize_start`, and
    detached Batch 2 delivery failure enqueueing retry on `InvokeAgentSpanHook`.
  - Extended `tests/test_instantiation.py::test_azure_web_proxy_verifies_tls_and_keeps_stream_unbuffered`
    to require `proxy_ssl_verify_depth 4;`.
  - Verified locally in an isolated environment: `118/118` hosted-agent tests,
    `117/117` root contract/instantiation tests (`2` expected optional adapter
    skips), and Ruff lint/format clean on all touched files.
- **Unchanged governance boundaries and open items:**
  - Preserved `ORDER_RESOLUTION_POC_SELF_DECISION=false` per
    `.github/skills/azure-poc-deploy/SKILL.md` and `poc/README.md`; distinct
    authenticated requester/reviewer Entra test accounts remain required for
    live `ORS-002`/`ORS-003`/`ORS-005` and authenticated HITL Playwright checks.
  - `ORS-004` nonterminal replay, `ORS-009` crash/recovery, live Foundry portal
    UI visibility, Azure Policy `#65`, and SDK privacy `#66` remain open/unverified
    and tracked separately.
  - Next: run exact-head CI, promote the CI-verified candidate to the existing
    Azure POC resources, and re-verify live `ORS-001` (`12/12` events,
    `completeness="complete"`), web proxy TLS, DB effects, and App Insights traces.

## PR #62 - Root `AGENTS.md` playbook and Wave 1 local verification triage

Added root [`AGENTS.md`](../../AGENTS.md) and linked it from
[`README.md`](../../README.md) to document the end-to-end Software Factory
contributor flow (spec intake, full local-stack testing, validation/security
review, separately authorized POC deployment/observation, and automation-ready
reuse of existing CI and readiness contracts), emphasizing out-of-the-box
MAF/Foundry primitives and telemetry.

Wave 1 local full-stack evidence and structured triage (instantiated outside
checkout from `950161e83774cdfb839610c99e8515e2f781b4f6`; all temporary
workspaces, containers, and images cleaned up after verification):
- **Validation & Contracts (`passed` locally; Bicep `unverified` locally):**
  isolated `requirements-dev.txt` venv passed `117` root contract/readiness
  tests (`2` expected optional adapter skips) and `19` hosted publisher tests;
  20/20 relative links in `AGENTS.md` resolved; supply-chain verification
  (`agent-framework-core==1.26.0`), locked `uv sync`, and Ruff lint/format
  passed (`64` default files, `112` Order Resolution files); canonical
  contracts `9/9` (`0` skips); deterministic native MAF eval `9/9` scenarios
  passed with `local_factory_status=passed` and expected local
  `release_status=blocked` / `gate_status=unverified`. Generated `infra/tests`
  and `infra/validate.py` were not executable on the local workstation
  (missing Bicep `0.49.2+`; covered by exact-head CI `infra-validation`).
- **Functionality & Local Stacks (`passed` with explicit local seams):**
  default backend `187/187` and Order Resolution backend `340` passed (`1`
  intentional real-provider skip) against disposable PostgreSQL 17; Hosted
  Agent SDK loopback `114/114` passed; default and Order Resolution Compose
  stacks passed migrations, synthetic workflow smoke, `/healthz` (`204`),
  unauthenticated `/api/...` denial (`401`), CSP, non-root `uid=10001`, and
  `0700` checkpoint directory checks; generated hosted container passed
  `--network none` offline `ResponsesHostServer`/`prewarm` smoke. Local
  Compose smoke, isolated browser fixtures, and hosted SDK loopback remain
  separate verification boundaries and do not substitute for live Azure
  Foundry execution.
- **UI & Accessibility (`passed`):** default frontend unit `121/121` (clean
  solo), build, CSP, and isolated Playwright `10/10` passed; Order Resolution
  frontend unit `131/131`, build, CSP, and isolated Playwright `20/20` (incl.
  `13` responsive/axe checks across light/dark at 390/960/1440px) passed.
- **Telemetry (`passed` locally / `unverified` live):** hosted SDK/HTTPX
  propagation, stage observation, and offline AgentServer telemetry checks
  passed locally; live Application Insights parentage, Foundry trace
  visibility, and SDK privacy issue `#66` remain unverified/open pending
  separately authorized Azure deployment.
- **Security (`passed` locally / policy `#65` & privacy `#66` open):**
  unauthenticated `401` denial, CSP enforcement, non-root container UIDs,
  `0700` checkpoint mode, and no bind mounts in generated Compose verified
  locally; Azure Policy `#65` and SDK privacy `#66` remain unresolved.
- **Non-blocking observations recorded for later triage (not fixed before
  first authorized E2E cycle):**
  1. `maf-order-resolution/backend` test run emitted `109` psycopg unclosed
     connection `ResourceWarning`s (pre-existing; origin unestablished).
  2. `maf-default/frontend` `protocol-adapters.test.tsx > does not activate
     absent or disabled integrations` hit a 5s Vitest timeout once under
     4-way parallel CPU contention (`npm ci` + `vitest` + `uv sync`), then
     passed `121/121` cleanly solo (`9.86s`).
  3. Frontend Vite production builds emit an existing `>500 kB` bundle size
     warning (`~557 kB` default, `~565 kB` Order Resolution), and Node
     `v22.19.0` emits an `npm` `EBADENGINE` notice for `jsdom@31.0.1` /
     `w3c-xmlserializer@6.0.0`.
  4. Container builds behind TLS-intercepting local networks require
     configuring the already-supported `PYTHON_PACKAGE_INDEX` and
     `NPM_REGISTRY` build args locally without committing internal feed URLs.
- **Azure POC E2E & deferred parity work (`blocked` / deferred):** cloud
  deployment and live verification remain blocked pending separate Azure
  authorization; deferred MAF graph and durable event replay slices were not
  started prior to the first observed cycle. Keep PR #62 draft, self-approval
  disabled, **Approved / Not Validated**, and issues #65/#66 unresolved.

## PR #62 - Reference Studio and real stage observations

Implemented the source-grounded reference delta without copying the reference
runtime or replacing our structured workflow. The requested six Studio surfaces
now use authorized versioned projections; Order Resolution omits RAG, metadata
and protocol-debug panels. Isolated Test Tools exposes expected/observed
proposal-rule checks and explicitly uncovered integration cases.

Added separate observation storage/migration and bounded event-only capture from
the existing six spans. Review corrections require exact receipts, restore
contexts on exceptions, distinguish business failure from capture loss, isolate
old-event retry transactions, preserve microsecond ordering and avoid duplicate
legacy SSE ownership. Async profile/managed-identity reads retain existing
authorization, TLS, cancellation and admission limits. Retries remain
process-memory-only; the semantic query does not remove raw SDK traffic.

Evidence: isolated root discovery ran 117 tests with two existing optional
skips; focused producer, PostgreSQL, streaming and UI regressions passed.
Fresh generated full hosted SDK discovery passed 114 tests using the documented
hosted-first module path; placing the minimal API bridge first shadows the
full package and is not a product-code failure.
After restoring isolated native PostgreSQL, default backend discovery passed
187 tests and generated profile discovery ran 341 tests with one intentional
real-provider skip. The profile run emitted psycopg unclosed-connection
`ResourceWarning`s; their origin has not been determined.
Fresh generated frontend checks passed 121 default and 131 profile unit tests,
both builds/CSP, and 7 default plus 20 profile Playwright checks, including 13
responsive/axe checks. The existing large-chunk warning is retained; no live
UI verification was performed. Exact-head CI is tracked on
[PR #62](https://github.com/ppenumatsa1/agent-blueprints/pull/62).
No new deployment or Azure verification occurred. Next: require exact-head CI and obtain
separate rollout authorization. Keep the existing
POC's partial evidence, #65/#66, PR draft and **Approved / Not Validated**.

## 2026-11-29 - Corrected hosted route and telemetry privacy

| Time (US Central) | Status | Task | Completed details | PR |
| --- | --- | --- | --- | --- |
| 10:57 CST | In progress | POC telemetry | Version 13 was promoted but its callback base returned 404. Journal-published version 14 corrected the base and is fixed at 100%; a fresh ORS-001 completed with one claim, effect and terminal event. Application Insights showed linked API, Foundry, hosted and MAF spans, but 90 other hosted dependency URLs contained query strings. A locally tested urllib-disable and callback-path guard awaits exact-head CI and live verification. | #62 |
| 12:20 CST | Blocked | Telemetry privacy | Five deployed HTTPX logs contained synthetic callback identifiers. An uncommitted HTTPX log filter passed the 76-test hosted suite, but local probes still reproduce URL exposure in HTTP client exception and Azure SDK spans; no new deployment occurred. Resolve those surfaces and verify failure visibility before publication. | #62 |
| 12:27 CST | In progress | Azure SDK tracing | Local tests identified Azure Core `DistributedTracingPolicy` on the async Foundry storage path. A tracing-plugin prototype retained parented spans and error signals without the tested URL canaries; broader coverage and Azure verification remain outstanding. | #62 |
| 12:32 CST | In progress | Callback error privacy | A local 403 callback exposed its synthetic case identifier in a parent exception span. The local fix preserves the HTTP error type and status while removing the URL from its message; hosted business tests pass. Broader telemetry privacy remains unverified. | #62 |
| 12:44 CST | Blocked | Managed-identity log privacy | A synthetic managed-identity transport failure exposed its URL in Azure Identity warning logs. SDK span redaction did not protect this logging path; determine a scoped fix before publication. Attribution of all live identity dependencies remains unverified. | #62 |
| 12:46 CST | Blocked | Foundry storage log privacy | An uncaught synthetic storage transport failure exposed URL canaries in four AgentServer error logs, including exported logs. The span prototype preserves correlation and failure status, but the log privacy regression fails; no candidate was published. | #62 |
| 13:04 CST | In progress | Privacy and startup | Unintegrated filters pass combined synthetic identity/storage failure tests. A real AgentServer constructor probe found that a `RuntimeError` from the observability callback can be swallowed; integration must enforce a fail-closed postcondition. HTTPX transport-failure spans and UUID handling remain under investigation. | #62 |
| 13:28 CST | In progress | SDK privacy integration | The local Azure Core plugin and targeted SDK logging filters protect tested storage, identity and startup failure paths; the host fails closed. The hosted suite passed 91 tests before a final sanitized error-event refinement, followed by seven passing Azure Core tests. Explicit tracing disablement is preserved; an unset setting may auto-enable. HTTPX transport-exception privacy remains blocked, and no new candidate was deployed. | #62 |
| 13:53 CST | Locally verified | HTTPX privacy | Tested sync/async transport failures retain error status and sanitized exception types without URL-bearing messages. Optional HTTP header capture is disabled. Hosted tests passed 97, publisher tests passed 19, and the isolated repository suite ran 116 with two optional skips. Arbitrary parent spans, baggage, deployed metric settings, exact-head CI, and live verification remain outstanding; urllib spans and duration metrics are disabled. | #62 |
| 13:57 CST | Blocked | AgentServer baggage | A local real-bootstrap probe exported synthetic inbound and locally created baggage through Azure Monitor logs and native spans. Trace-context-only propagation prevented inbound baggage but not all locally created baggage in logs. No new deployment occurred; live exposure is unverified. | #62 |
| 14:06 CST | Blocked | Responses-host baggage | With traceparent and no inbound baggage, a synthetic request through the real Responses host exported SDK-created response and conversation identifiers in logs and a conversation identifier on native MAF spans. Trace parentage and the tested MAF error signal remained. Live exposure is unverified. | #62 |
| 14:08 CST | Blocked | Native SDK log messages | An independent local reproduction also showed synthetic response, conversation and checkpoint identifiers directly in AgentServer and MAF console log messages. Whether those messages reach Azure export is unverified. No new deployment occurred. | #62 |
| 14:10 CST | Blocked | Privacy alternatives | A public logging-handler wrapper removed baggage from tested Python log attributes but did not cover direct OpenTelemetry log emission or native SDK message bodies. A public span-start processor sanitized tested MAF spans but not identifiers added later by the application hook. The alternatives were not integrated; Azure and OTLP export remain unverified. | #62 |
| 14:19 CST | Blocked | Privacy alternatives | The inspected request path used Python logging; direct OpenTelemetry emission was demonstrated only by synthetic injection. A refined handler preserved tested error, latency and trace signals but leaked a synthetic checkpoint identifier with spaces and synthetic exception details. A separate MAF probe showed that start-only span redaction misses later attribute writes. No alternative was integrated or deployed; Azure and OTLP results remain unverified. | #62 |
| 14:21 CST | Blocked | Session enrichment | A local AgentServer processor probe showed that a configured synthetic session ID is added to log attributes even when baggage is cleared. The live configuration and export are unverified. | #62 |
| 14:28 CST | In progress | POC privacy timebox | The user directed the team to continue the SDK privacy fix for 30 minutes and, if unresolved at 14:58:12 CST, track it in a GitHub issue and proceed with the development POC. Critical and security-critical safeguards remain required; no failed check is relabeled as passed. | #62 |
| 14:49 CST | In progress | SDK privacy investigation | A local generated-workflow probe found the synthetic conversation ID in a correlation property, not the origin-only URL, of six HTTPX dependency envelopes. No direct OpenTelemetry or HTTPX logs were observed on that tested path; a synthetic direct-OpenTelemetry log still bypassed the proposed unintegrated handler. One loopback probe was flaky; Azure export remains unverified. | #62 |
| 14:58 CST | Deferred | SDK privacy investigation | The timebox expired with SDK log privacy unresolved. The sanitized follow-up is tracked in [issue #66](https://github.com/ppenumatsa1/agent-blueprints/issues/66); proceed only with synthetic POC data and retain critical security safeguards. No new candidate deployment or exact-head candidate CI has occurred. | #62 |
| 15:16 CST | Partial | Telemetry rollout | Candidate `b295634` passed [exact-head CI 8/8](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46309589933), and hosted version 15 was published and routed at 100%. Synthetic ORS-001 completed with one claim, effect and terminal event. API and web image content was unchanged; protected settings, identities and secrets were preserved. | #62 |
| 15:21 CST | Blocked | Live telemetry verification | Compared with version 14, checked query-bearing dependency URLs fell from 90 to zero and HTTPX request messages from five to zero; both traces had 119 dependencies and 14 log messages matching a query-bearing URL pattern. Five version-15 Foundry HTTP dependencies reported 404 failures, while version-14 logs also showed five storage 404s; correspondence and meaning remain unverified. Workflow, HTTP, request and database links were observed with one upstream parent missing. POC Foundry browser access was denied; metric preservation, full correlation and noise reduction remain unverified. [Issue #66](https://github.com/ppenumatsa1/agent-blueprints/issues/66) tracks privacy. | #62 |
| Later | Deferred | SDK privacy disposition | The user deferred the unresolved SDK privacy follow-up in existing [issue #66](https://github.com/ppenumatsa1/agent-blueprints/issues/66) for the synthetic-only POC. No pass or duplicate issue. Authorized non-tab telemetry checks continue independently of browser verification; critical and security-critical checks still apply. | #62 |
| Later | Baseline only | Isolated browser smoke | The deployed baseline passed signed-out smoke in isolated Playwright Chromium. Neither the status fix nor the layout candidate is recorded as deployed or live-verified. The user authorized isolated Playwright for local and authorized live checks, not access to the user's tabs or browser state. Missing distinct requester/reviewer authentication blocks only the affected approval/rejection checks. | #62 |
| Later | Locally verified | Workflow Studio | Automatic decisions now display as not applicable; metadata labels the authoritative Case ID without a duplicate correlation label. The responsive studio retains drafts, distinguishes recorded outcomes from evidence, and labels live and polling activity separately. The generated profile passed 59 focused unit tests, 10 local Playwright Chromium checks, production build and CSP. Next: exact-head CI and authorized live verification. | #62 |
| 16:42 CST | Partial | Workflow Studio rollout | Candidate `fd99bc78d0a8c1ac8c63bd555caebbf66cb3e1ec` passed [exact-head CI 8/8](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46317965048). ACR build `ch13` produced web digest `sha256:7780603fcea3f08099b612fee459a2079673b01bfbf7a33b5ff730906da0926d`; revision `aborsfoundpv2n45-web--pr62-fd99bc7` is ready at 100%. Protected settings and secrets remained unchanged, self-approval remains disabled, isolated signed-out Playwright passed, and the protected cases endpoint returned 401 without authentication. Authenticated UI and distinct-reviewer checks remain unverified. | #62 |
| 16:46 CST | Partial | Synthetic Azure verification | ORS-001 completed with one claim, one effect and one terminal event. ORS-006/007 and all three ORS-008 variants returned their expected policy failures with no claims, effects or decisions and one terminal event each. ORS-004 remains unverified because its first response was terminal, so its pre-completion replay was not observed. | #62 |
| Later | Partial | Fresh telemetry verification | The fresh ORS-001 trace linked API, Foundry, hosted agent and MAF spans, with one upstream parent unobserved. Five of 119 dependencies failed with 404; checked dependency URL fields had no query, UUID or callback-path markers, and no failed requests or exception rows were found. Fourteen logs still matched a query-bearing URL pattern. Overall privacy, metric preservation and Foundry portal visibility remain unverified. | #62 |

Old development sessions and traces are disposable; existing authentication,
authorization, case bindings, idempotency, and distinct-actor approval remain
required. The previously documented seven audit findings are superseded by the
nine unresolved findings in [issue #65](https://github.com/ppenumatsa1/agent-blueprints/issues/65),
including the PostgreSQL TLS reporting discrepancy. Foundry portal visibility,
hosted baggage and exception exposure, and authenticated UI behavior remain
unverified. The PR stays draft and the plan **Approved / Not Validated**.

## 2026-11-27 - Approved observability and studio follow-up

| Time (US Central) | Status | Task | Completed details | PR |
| --- | --- | --- | --- | --- |
| 06:00 CST | Complete | Trace ingestion | A fresh synthetic run produced connected API, Foundry, MAF, and database spans. | #62 |
| 06:40 CST | In progress | Telemetry and studio | Infrastructure checks passed; the root suite ran 114 tests with two optional adapters skipped. Telemetry is underway; partial UI work is paused until telemetry verification. | #62 |
| 06:54 CST | Complete | Noise baseline | The original trace had 119 dependency rows, 26 token requests, and 200 log rows, 81 of which were credential noise. Successful request metrics were present. | #62 |
| 06:59 CST | In progress | Telemetry review | Focused API and hosted tests passed, but exception privacy and sampled-flag correlation issues require correction before UI work resumes. | #62 |
| 07:38 CST | In progress | Telemetry review | Focused API and hosted tests pass; review identified a fail-open redaction path and polling-root retention that need resolution before rollout. | #62 |
| 08:12 CST | Blocked | Telemetry review | Redaction failure now fails closed in local tests. Sampled polling roots are still retained to preserve returned trace parentage; broader HTTP telemetry privacy and useful failure diagnostics need review. No follow-up rollout has occurred. | #62 |
| 08:42 CST | Blocked | Telemetry privacy | Local probes identified additional Azure SDK path/exception exposure and inbound baggage exposure in AgentServer logs; these remain unresolved. Telemetry is not deployment-ready. | #62 |
| 08:58 CST | Blocked | Telemetry privacy | Synthetic local probes reproduced URL path and allowed query values in Azure Monitor dependency envelopes, exception text in OTLP spans, and untrusted baggage in Azure Monitor log envelopes. The deployed export paths remain unverified. Disabling SDK instrumentation alone loses dependency spans and propagation. | #62 |
| 09:11 CST | In progress | Parallel implementation | User authorized separate telemetry and studio worktrees. Prior uncommitted candidates are preserved; integration and deployment await both workstreams and their checks. | #62 |
| 09:17 CST | Blocked | Authenticated UI preflight | Browser access to the existing POC tab was not approved; authenticated browser verification remains unverified. Local work and CI preparation continue without bypassing browser approval. | #62 |
| 09:18 CST | Complete | Integration baseline | The isolated integration worktree passed 18 infrastructure tests, 18 hosted publisher tests, and 114 root tests with two optional adapter skips. Both implementation workstreams remain in progress. | #62 |
| 09:20 CST | In progress | Telemetry | A separate worktree produced a locally tested partial backend change that suppresses fast successful polling operation logs. Hosted privacy and polling-span reduction remain unresolved; the candidate has not been integrated or deployed. | #62 |
| 09:22 CST | In progress | Workflow Studio | A local candidate passed frontend, generated-profile, accessibility, and proxy-configuration checks. Search, editable use-case inputs, and approval-state wording need follow-up before final integration. | #62 |
| 09:24 CST | In progress | Local integration | Initial telemetry and studio commits are integrated in an isolated worktree. Focused telemetry (30), generator (10), and frontend (62) tests passed; the frontend build and CSP check passed. Further privacy and UX work remains. | #62 |
| 09:26 CST | In progress | Generated UI and telemetry | The independently generated UI passed 70 tests, build, CSP, and responsive browser checks. Hosted probes still expose synthetic exception text and downstream baggage in OTLP; mitigation is under investigation. | #62 |
| 09:31 CST | Complete | Local studio checks | History search, editable inputs, and approval-state wording are integrated. Source and generated UI tests passed (63 and 72), as did builds, CSP, and responsive browser checks. Azure UI verification remains pending. | #62 |
| 09:32 CST | Complete | Local history checks | Generated-project history browser tests passed (5); the production-built studio signed-out smoke passed (1). These checks do not replace authenticated Azure UI verification. | #62 |
| 09:33 CST | Blocked | Hosted telemetry | A local test of the pinned AgentServer bootstrap and loopback OTLP collector reproduced synthetic downstream baggage in logs and exception text in traces. Supported exporter injection was not found; the partial mitigation is not a complete privacy fix. | #62 |
| 09:36 CST | In progress | Hosted telemetry | Investigating the documented custom observability callback as a possible privacy-safe alternative; equivalent native tracing, exporter behavior, and error visibility still need proof. | #62 |
| 09:40 CST | Blocked | Hosted telemetry | An experimental application-owned callback sanitized synthetic Azure Monitor and OTLP export envelopes while retaining tested parentage and error status. It did not establish native Foundry enrichment, identity, metrics, or all destinations, and conflicts with the approved AgentServer-owned initialization requirement; it is not implemented. | #62 |
| 09:44 CST | Blocked | Hosted telemetry | The documented AgentServer configuration exposes no confirmed ordered sanitizer for all managed exporters. Actual A365, OTLP, and platform-injected settings remain unknown; the existing connected Azure trace does not verify export privacy. Obtain a supported privacy boundary and verify the enabled destinations before rollout. | #62 |
| 09:48 CST | In progress | Deployed telemetry and UI | The user directed an evidence-first investigation of actual configuration and authorized synthetic exposures while independently tested UI work continues. Local canaries alone are not proof of a deployed leak. | #62 |
| 09:52 CST | Complete | Local authenticated UI flow | A generated-profile test exercised loading, editing, scoped submission, history, activity, and server-gated decisions using mocked identity and services. The generated UI suite passed 73 tests. Real authenticated Azure browser behavior remains unverified. | #62 |
| 09:55 CST | In progress | Draft PR integration | UI and partial backend telemetry changes were published for independent review. Exact-head CI has not yet started; hosted privacy investigation and deployment remain pending. | #62 |
| 10:03 CST | Complete | Preliminary exact-head CI | Readiness run `46029725804` passed 8/8 jobs on `11db5c44df7f8f8eb9e4d6d06996def7353f331b`. Later changes require their own exact-head CI. | #62 |
| 10:06 CST | In progress | Deployed telemetry privacy | An aggregate query of a previously authorized synthetic trace confirmed its case identifier in five hosted dependency URL fields. Deployed baggage and exception exposure remain unverified; this finding does not establish a customer-data leak. Source-specific mitigation and correlation tests are in progress. | #62 |
| 10:11 CST | In progress | Confirmed URL exposure | The user requested a minimal supported fix, independent URL/baggage/exception tests, and exact-head CI. Prepare the subsequent Azure rollout and authenticated UI test after CI; do not start them in this request. | #62 |
| 10:20 CST | Locally verified | Hosted callback URLs | Public HTTPX request hooks remove path, query, and userinfo from locally exported dependency URLs; exporter envelope, OTLP, status, metrics, and parentage checks passed. Deployed instrumentation scope is inferred, and the fix is not yet live. Separate local OTLP probes still exposed downstream baggage and exception text; deployed exposure remains unverified. | #62 |
| 11:45 CST | Locally verified | Workflow Studio UI | Shared frontend passed 64 tests, build, CSP, and Chromium E2E local/history/studio (1/5/1). A fresh generated Order Resolution frontend passed 74 tests, build, CSP, E2E (1/5/1), and responsive accessibility (1). The timeline now has distinct empty copy and status text uses semantic theme tokens. Exact-head CI, Azure deployment, and authenticated live UI verification remain pending. | #62 |
| 11:50 CST | In progress | Exact-head CI trigger | No automatic PR check run appeared after the UI candidate push. Added a manual dispatch trigger to the existing readiness workflow; its eight jobs are unchanged. Exact-head 8/8 result remains pending before any Azure rollout. | #62 |

- **Issues:** Useful Foundry/Application Insights transaction spans are
  obscured by credential and polling noise; the current operator UI does not
  match the usable three-panel MAF Workflow Studio reference.
- **Approved sequence:** Implement telemetry and the reference-aligned UI in
  parallel in separate worktrees; integrate, validate, and deploy both together
  on the existing development POC before remaining scenario testing.
- **Requirements:** Preserve errors, slow requests, metrics, correlation,
  authentication, authorization, and self-approval controls. Avoid unnecessary
  framework and CopilotKit upgrades.
- **Foundry ingestion cause and correction:** The POC Application Insights
  component disables local authentication, but the project connection used
  API-key authentication and the project identity lacked the component-scoped
  telemetry role. The existing connection now uses project managed identity
  and the project identity has the narrowly scoped publisher role. A fresh
  synthetic ORS-001 produced a connected API, Foundry platform, hosted MAF,
  and database trace in Application Insights. Environment-specific identifiers
  and raw evidence are retained outside this public repository.
- **Noise baseline:** A bounded query for that trace returned 119 dependency
  rows, including 26 managed-identity token requests, and 200 hosted-agent log
  rows, including 81 credential initialization or successful-token messages.
  Two initial Windows CLI queries failed with `BadArgumentError`; the same
  read-only query succeeded with single-quoted KQL string literals.
- **Metric baseline:** The API exported `blueprint.operations` and
  `blueprint.operation.duration` for successful `http.request` operations.
  The baseline window contained no failed-request metric sample, so failure
  metric preservation still requires a focused check.
- **Local contract checks:** The Foundry connection and scoped-role changes
  passed all 18 infrastructure tests, and the Bicep template compiled. The
  role's deterministic assignment seed matches the existing scoped deployment.
  The isolated root suite ran 114 tests: 112 passed and two optional
  application-adapter tests were skipped because no adapters were selected.
  These checks do not replace exact-head CI or Azure rollout verification.
- **Historical remaining gaps:** At that time, noise reduction and UI changes
  were in progress and not yet deployed or verified. The initial frontend test could not start because
  Vitest was absent; dependencies were restored from the existing lockfile and
  the test had not yet been rerun. Foundry portal trace visibility remained
  unverified after a `403`; the later current status is recorded above.

## 2026-11-27 - PR #62 development POC deployment

Status: **Development POC deployed; validation partial**. The deployment plan
remains **Approved / Not Validated**, PR #62 remains draft, and production
readiness is not claimed.

### Hosted-agent startup failure

- **Issue:** Foundry hosted-agent version 10 failed before application
  initialization. Its session log reported
  `PermissionError: [Errno 13] Permission denied:
  '/home/session/.agentserver'`.
- **Cause:** Foundry set `HOME=/home/session`, while the non-root image user
  owned `/home/hosted`. AgentServer derived its default file-backed state root
  from `HOME` and could not create the required directories.
- **Impact:** The first ORS-001 case was created, but the API did not receive an
  acknowledged Foundry start within the bounded timeout and recorded
  `AmbiguousCreate`. That case was not replayed.
- **Fix:** Set
  `AGENTSERVER_STATE_ROOT=/home/hosted/.agentserver` in a permission-only image
  layer based on the verified version-10 image digest. Local construction with
  Foundry's `HOME=/home/session` override completed without filesystem errors.
  The corrected immutable image was pushed as
  `sha256:278843a486038c230c78bd658bd1e1a9a59a8c3c40f05dcdbafbd9a27b07223c`.
- **Evidence:** The image was journal-published as hosted-agent version 11,
  reached `active`, and was promoted to the fixed 100% route. Final version-11
  sessions executed ORS-001 and ORS-004 successfully.
- **Historical record:** The original ambiguous version-10 case remains
  unchanged. A new authorized case was used rather than replaying its unknown
  start operation.

### Image publisher correction

- **Issue:** Foundry rejects platform-reserved variables in image-container
  definitions, including `FOUNDRY_PROJECT_ENDPOINT`,
  `APPLICATIONINSIGHTS_CONNECTION_STRING`, and
  `APPLICATIONINSIGHTS_AUTH_MODE`.
- **Fix:** Image publication filters those variables from the submitted
  container definition while retaining the complete target configuration in
  the journaled publication identity.
- **Evidence:** All 18 focused publisher tests passed. Operation
  `pr62-3cfdbd9-image-v3-homefix-20261127t1114z` acknowledged active version 11
  on the expected immutable digest while the route remained fixed to version
  10.

### Web proxy corrections

- **Issue:** The generated web proxy first targeted the Docker Compose hostname
  `api:8000`; the initial Azure HTTPS correction then forwarded the public web
  hostname to the API upstream and returned HTTP 502.
- **Fix:** The deployed web revision uses the API HTTPS FQDN, TLS SNI, and the
  upstream host header.
- **Evidence:** Revision `aborsfoundpv2n45-web--pr62-3cfdbd9-v3` is healthy at
  100% traffic; the root, health endpoint, and authenticated proxied API path
  returned their expected responses.
- **Remaining gap:** The deployment-portable nginx correction is not yet
  represented in the repository-generated web configuration.

### Final authorized scenario results

- **ORS-001:** completed; one claim, one effect, one terminal event.
- **ORS-004:** completed idempotently; original outcome returned, one effect,
  and no duplicate terminal event.
- **ORS-006:** failed explicitly with `policy_evidence_missing`; zero effects
  and one terminal event.
- **ORS-007:** failed explicitly with `policy_evidence_conflict`; zero effects
  and one terminal event.
- **ORS-008:** the digest-invalid, expired, and non-applicable variants all
  failed explicitly with `policy_evidence_invalid`; each had zero effects and
  one terminal event.
- **Remaining gaps:** ORS-002, ORS-003, ORS-005, and ORS-009 were not run.
  Seven Azure Policy audit findings remain unresolved. The evidence is for a
  development POC only.
