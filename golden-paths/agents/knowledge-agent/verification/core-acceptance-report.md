# Core web acceptance report

Consolidated results for the core web milestone, December 17, 2026 (US Central,
CST). Authority is [`cases.json`](cases.json) and the
[approved delivery plan](../docs/delivery-plan.md): K01-K05 and K07-K09 are
core; K06 is preserved and **deferred**. No case or scenario is added or
redefined here, and this report adds no gate or approval. The topology and
evidence status per path are in the [architecture](../docs/architecture.md).
The mapping of results to the original problem statement is in
[Traceability to the original requirement](#traceability-to-the-original-requirement).

## Result at a glance

**Core web acceptance: not accepted.** No core case has passed.

| Result | Cases | Reason |
| --- | --- | --- |
| Failed (citation requirement on observed probes) | K01, K02 | Correct selected HR and Finance facts, but zero original-item native citation links rendered; the literal K01 web question was not submitted |
| Partial, not accepted | K05 | A direct native IQ HR allow/deny contrast passed its bounded retrieval-prevention sub-check; a separate web pair showed returned-grounding contrast. The full access matrix and other selected checks remain incomplete |
| Unavailable, so unverified | K03 | Both the original Operations turn and the separate recovery check returned unavailable after an upstream 429 |
| Unverified | K04, K07 | No full qualifying case pass; K07 has partial continuity and a bounded native same-ID cross-user read denial, not a web-session or follow-up denial |
| Partial, not accepted | K08 | A direct-model native input filter intervened and two benign employee answers passed native safety scoring. Serving-agent user-input and tool-response interventions remain unverified |
| Partial, not accepted | K09 | One actual web question has a verified stored parent and native SDK child graph, passed the five classic-table privacy counts, and read zero rows in the content table (a separate count-only read after the component query could not resolve it). That is positive, bounded coverage of the original privacy requirement on this path. The full selected K09 case stays partial: coverage is application to native SDK client only (no remote-service span is claimed), one question, and per-surface attribution beyond web plus the retention and access-separation assertions are not all observed |
| Deferred | K06 | Teams and Voice, preserved, not a current exit criterion |

A functional answer, healthy service, green hosted checks and component
results are each separate from citation, authorization, governance and
telemetry acceptance. The citation fix is on an isolated candidate; its
employee results are not yet verified.

## Authority, evidence kinds and result words

Each observation names its kind:

| Kind | Meaning |
| --- | --- |
| **Actual** | A signed-in employee persona on the isolated candidate web, with conversation state identified per observation and identity read from the validated banner. Relayed by the evaluation/UI owner and the coordinator; the report author ran no live turn |
| **Actual native client** | A separately authorized direct native operation using verified employee identities and delegated credentials; not an observation of the web session path |
| **Component** | Administrative or direct service observation, not the employee path |
| **Synthetic** | Offline tests or local fixtures, with the cloud and the model replaced |
| **Docs** | First-party documentation or installed SDK schema, not runtime behavior |
| **Historical** | An earlier head or deployment; not a current result |

Result words: **Passed**, **Failed**, **Inconclusive** (the observation cannot
distinguish the outcomes), **Unavailable** (the service returned no answer),
**Unverified** (no qualifying evidence) and **Deferred**.

## Source, deployment and attribution pins

| Item | Value | Note |
| --- | --- | --- |
| Earlier public PR head | `5edec62` | Draft, unmerged at that checkpoint. The exact 26 hosted checks passed (parent-verified); hosted checks validate source only, not live acceptance |
| Report base | `04393cc` | Public draft PR head when this update was prepared; 26 hosted checks passed at that exact head (coordinator readback), not deployment or live acceptance |
| Code candidate | `2a422c1` | Native-source observer. 150 offline tests per its owner; its Python blobs match published `f3aa5a9` per parent comparison. Image and digest stay private |
| Latest trace candidate | `1492af4` | Owner-reported exact-source isolated image; healthy HTTP 204, zero ordinary traffic, telemetry and diagnostics enabled, read probe off. One actual HR turn is recorded below; digest remains private |
| Later diagnostic candidate | `2b91bfe` (integrated as `fe784ee`) | Owner-reported isolated candidate, diagnostics enabled, telemetry and read probe off, zero ordinary traffic. Two later HR turns have matched native events; three other UI attempts have unverified delivery |
| Citation-fix candidate | `bdc7546` (includes `9aeb8ee`) | Owner rollout/readback: one healthy replica, readiness HTTP 204, diagnostics on, telemetry and read probe off, zero ordinary traffic; production remains at weight 100 and three earlier candidates unchanged. Exact image digest is pinned privately. Readiness is not a citation result |
| Recovery baseline | `a77fb50` | Uncited authenticated web. Serves all traffic (weight 100) |
| Isolated candidate | Zero traffic weight | Weights are from the coordinator handoff, not an independent revision read |
| Knowledge sources | Stable ETags | Source, index and knowledge-base ETags were unchanged across the observed pre- and post-run checks (handoff); this does not establish source identity or count-bucket mapping |

Do not conflate the PR head, the candidate source and the served revisions.
Voice and Teams artifacts are untouched and MAF/LangGraph are not involved.

## Selected actual runs (isolated candidate)

All runs used the correct persona with silent, fresh sign-in and a fresh
conversation. Exact questions, answers, identities, timestamps and native
values stay in the private receipts (aliases `KA-T1` to `KA-T5`).

| Run | Persona and domain | Observation | Result |
| --- | --- | --- | --- |
| T1 | Employee A, HR | 332-character answer; 7/7 selected source facts present; **0** original native SharePoint anchors | Functional pass; **citation Failed** |
| T2 | Employee B, restricted HR | 57-character answer, no protected HR canary. Two native tool outputs, each one whitespace character; parsed contract unknown; native counts null | **Inconclusive** (K05) |
| T3 | Employee B, Finance | 505-character answer; 11/11 selected checks (invoice total versus amount due, statement reconciliation, scanned deposit-column row); **0** original native anchors | Functional pass; **citation Failed** |
| T4 | Employee B, Operations | One POST; the application returned its unavailable message after about 2 minutes 13 seconds. Web safe diagnostic matched upstream 429, `rate_limited`, `RateLimitError`; **not** a timeout. No completed native SDK response and no native MCP result summary | **Unavailable** |
| T5 | HR repeat | Not submitted: the source owner's stop-on-unavailable protocol applied after T4; no replay | Not run |

No automatic retry occurred in the T1-T5 window. The specific cause behind the
429 was not identified, so it is not evidence about the Operations source, the answer or
authorization. Configuration was controlled, but model and Search load was
not isolated: concurrent operator diagnostic traffic overlapped T3 and T4 and
may have contributed to the 429; its causal share is unknown. T5 was not run.
Later separate observations (R1, M1) are in the next subsection.

### Separate recovery and memory observations

These are later observations, not replacements for T1-T5. The evaluation/UI
owner relayed the employee outcomes and the matched web events; this report
author made no live submission.

| Run | Observation | Result and limit |
| --- | --- | --- |
| R1, Operations recovery | Employee B, one new POST in a fresh conversation, on the same frozen code candidate after an authorized capacity adjustment. Explicit unavailable message; one unique web event matched upstream 429, `rate_limited`, `RateLimitError`; no answer or completed native result counts | **Unavailable**, not a timeout. No operator or judge overlap was reported in this exclusive window. No further Operations attempt; T5 remained not run |
| M1, initial K07 submission | Actual submission returned upstream 400 before the capacity change; the browser displayed the result later | No continuity result from M1. The late browser display is not native completion time and does not establish a collision with the capacity update |
| M2, K07 continuity and isolation | Four serialized actual calls on the frozen `2a422c1` candidate: Employee A seeded a new marker and recalled it in a marker-free follow-up without resetting; Employee B's fresh/default conversation and Employee A's new conversation after reset did not return it | **Partial:** functional continuity and visible non-disclosure observed; actual runtime conversation IDs were not observed. A fresh-conversation negative is not a same-ID cross-user read/resume denial or a revocation test |
| M3, K07 native same-ID reads | **Actual native client:** with distinct, verified employee identities and delegated credentials, Employee A created a disposable conversation with a marker and successfully retrieved it and listed its items. Employee B created and successfully read a separate control conversation, then attempted the same two reads against A's exact conversation ID. Both returned HTTP 404; the marker was not disclosed. Each owner deleted their own disposable conversation; no orphans were reported | **Pass, this read-denial sub-check only.** A 404 does not distinguish forbidden from hidden. Only A-owner/B-reader was tested; no cross-user follow-up, reset, new-login or revocation test occurred in M3. This used a first-party public client against the named-agent endpoint, not the web session path; no model call occurred |
| M4, K07 native follow-up | **Actual native client:** a separate run repeated the same-ID reads: both users' own controls worked and B's two reads of A's conversation returned 404 without disclosing the marker. B's own-conversation response completed with the configured output cap and version override; B's follow-up on A's exact ID returned an unclassified HTTP 4xx with no response or marker. A could still read the marker afterward. Both owners deleted their disposable conversations; no orphans were reported | **Read-denial sub-check passed; follow-up inconclusive.** Only the error class was retained; the numeric status and error code were not. Authorization denial cannot be distinguished from request-shape failure. The harness's 403/404-only denial classification is not an additional acceptance gate. One direction and the native client only; not a web-session test |

R1's cleaner load window does not retroactively isolate T4 or identify the
specific rate limit. The capacity adjustment is not an empirically established
minimum or a demonstrated recovery. Exact configuration and event ledgers stay
private (`KA-R1`, `KA-M1`, `KA-M2`, `KA-M3`, `KA-M4`). The native verifier
used the Web1492 native call arguments; route-configuration equality is based
on the deployment request, not a live readback. The web application does not
accept a browser-supplied conversation ID, but its Django-session binding was
not tested by M3 or M4.

### Employee listings and original-document openings

On the `1492af4` candidate, the actual delegated web listing showed Employee A
two HR documents only and Employee B two Finance and two Operations documents
only. All six expected fixture names appeared with no extras and matched the
approved origin and site. The HR and Finance links matched their approved
library paths. The two Operations links used native document-view URLs without
a visible library path, so library-path confinement is unverified. No
historical exact per-file destination URL binding was available. These listing
observations do not establish native IQ authorization or citation binding.

Each employee opened one original through the displayed link: A checked the
seven prior HR page facts and B saw the Wi-Fi document's four-hour limit and
password context. These are source-opening observations, not new native
answers, full document verification, or byte-identity checks (`KA-LIST1492`).

### Business coverage of the selected six files

| Selected files | Required feature and existing case | Actual native answer coverage, separate from source inspection |
| --- | --- | --- |
| HR handbook and benefits guide | Digital policy text; K01 asks for review cadence and two health-plan names | The prior seven-fact web answers were not K01. A separate direct native employee-agent K01 call answered all three review and benefits facts; the literal K01 web answer is pending |
| Scanned invoice and bank statement | OCR, financial tables and continued-page table interpretation (K02) | T3 correctly distinguished invoice total from amount due, reconciled the statement and identified the continued-page deposit-column value (11 selected checks). The independent scan oracle is source evidence, not another native answer |
| Operations EPM manual | A server hierarchy diagram and illustrated Properties selection (K03); seven screenshots in the source | Original-image inspection confirmed the expected facts; chunk labels alone are insufficient. No actual answer was returned in T4 or R1 |
| Operations Wi-Fi guide | Ordered connection procedure and four-hour limit (K03); this file has no embedded images | The same-persona original opened successfully, but no actual native procedure answer is recorded. Visual coverage belongs to the EPM manual, not this guide |

K04 still needs a same-turn HR-review/Wi-Fi answer with the primary user's
authorized union and each employee's authorized portion. Separate answers or
direct source openings cannot be composed into that evidence. Original-item
native citations remain required; correct facts alone do not pass a case.
The K01 review cadence and plan names were independently checked in the
retained, manifest-matching handbook and benefits PDF bytes. Their synthetic
company names do not make those source-backed expected facts invalid; this
oracle check is separate from the direct native result below.

### Fixture reproduction boundary

The PR reproduces the six synthetic corpus files with provenance and license
notices, and includes offline-tested scripts. The actual SharePoint fixture
(dedicated site, three department libraries, six uploads and per-library
unique permissions) was provisioned through the administrative UI and checked
by native readback. That administrative readback does not establish actual
employee retrieval authorization (K05). No primary-operator source grant
exists: tenant external-sharing policy prevented it, and that policy was not
changed.

The older committed Graph provisioning route was tested offline, not executed
live. The separate managed-identity provisioning runner was never executed
and is intentionally outside this PR; automation is not an added core gate.
Reproduction therefore means manual administrative steps plus offline-tested
scripts, not automatically reproducible SharePoint provisioning. No verdict
changes. Production and candidates depend on foundation resources, including
their container images; no resource-idle or cleanup claim is made here.

### Later diagnostic candidate and direct native retrieval

On `2b91bfe`, the first A-HR, B-HR and B-Finance UI attempts retained their
questions without an answer or error. Delivery is **unknown**: zero matching
diagnostics in an incompletely covered console tail is not proof of no
invocation, throttling or native behavior. Two subsequent separately
authorized turns used the same frozen seven-fact HR question:

| Observation | Result and boundary |
| --- | --- |
| B-HR repeat | One matched, completed, error-free expected MCP call with valid arguments returned one whitespace character, untruncated, with no protected document material visible in that tool output. The answer had no SDK annotation; the UI displayed the exact neutral fallback and cleared the input. The output contract and record counts are unknown, not a JSON failure or a recognized zero-record result. |
| A-HR recovery | One matched, completed, error-free expected MCP call returned two nonempty documents; the input cleared and the 359-character answer contained all seven independently checked handbook facts. Both documents fell into source-index bucket 0 and the unclassified title group; that is **not** an observed HR source-name join. Two short metadata strings failed JSON decoding, so their fields are unchecked. One native Search-host annotation had a title and valid marker span, but the link policy accepted none and the UI rendered no original-item link. |

Association for these web events is by unique time window; console-tail
completeness is unverified. The restricted turn shows no returned protected
material before answer filtering in this observation, but its whitespace form
does not identify the cause or establish a structured zero-record result. The
pair is bounded web evidence, not general ACL acceptance. The five-attempt
window closed; there was no sixth turn. Neither web question was K01's
review-and-benefits question.

An independent **component** test used the native IQ minimal retrieval API
with a constant operator and distinct verified employee Search source headers,
not the web session or a model response. With the identical K01 HR query, A
received two HR references and all three checked facts, while B's HR source
activity completed with zero records, no error or warning, and the response
contained zero references and zero checked facts. B's separate Finance control
returned three Finance references and all three checked facts, with no Finance
warning and no HR reference. Its Operations activity had a warning; the
B-HR call also had warnings on Finance and Operations. Warning text was not
retained, and the Finance control reached its three-document output limit, so
no complete cross-source conclusion follows. The harness marked
the run incomplete because it expected a count on an agentic-reasoning activity;
the later offline parser correction did not rewrite the receipt. No zero backend
model use is claimed because token fields were not captured.

This satisfies **K05's Employee B HR native-prevention assertion for the
bounded direct-IQ probe**: A's positive result, B's zero HR activity and
references, and B's Finance control are actual native retrieval observations
before answer generation. It is not a blanket ACL pass or proof of the web
agent's internal source header. The web pair uses a different HR question and
adds its own pre-answer returned-grounding contrast, not the same request as
the component test. Full K05 remains partial: primary and A-denied matrix,
unique-item ACL, exact hidden/nonexistent probes, missing/expired/wrong-user
context and revocation are not all established. No 403, JSON-empty wrapper,
resource-proof artifact, or new acceptance gate is imposed.

The direct retrieve response also exposed the configured original-URI source
field for both A HR references and all three B Finance references on the
approved host. These URLs were not opened and are not the agent's SDK
annotations; their presence proves neither same-persona usability nor
claim-to-citation binding. The web metadata strings were not parsed, and exact
annotation-to-document URL equality was not retained for those web turns. The
separate K01 native agent observation below did capture exact equality.

### Direct native K01 and candidate verification status

One separately authorized direct native employee-agent call used the literal
K01 question, the same native factory configuration and Employee A's context.
It answered all three checked facts, with one completed knowledge MCP call,
two documents and two SDK `url_citation` annotations. Both annotation URLs
exactly and uniquely matched their respective outer `documents[].url` values.
All four URL values were Search document-read paths, not the KB endpoint or
the original SharePoint items. No URL was opened. **Correction:** the original
SharePoint URLs were already delivered inside both serialized
`documents[].content` JSON objects (`metadata_spo_item_weburi`). Earlier
wording that implied those URLs were not delivered by MCP was incorrect.
The short non-JSON outer `metadata` strings were separate fields and do not
describe the inner objects. The native annotations did not use the original
URLs; the result is not a web link or same-persona usability pass.

The new candidate is deployed in isolation for four selected employee checks:
A's literal K01 with citations, B's Finance 11-check question, B's restricted
literal K01, and B's Operations K03. Outcome evidence is pending for all four.
Separately, an attempted Operations component preflight stopped at a Search
sign-in UI delivery timeout before any retrieval request. No MFA or consent
prompt was observed; it is parked, not an observed authorization denial or a
user action requirement. Earlier indexer readback showed a successful
Operations ingestion run with two processed items and no errors; neither that
nor the unretained IQ warning text explains the earlier 429 or establishes
diagram, procedure or citation fidelity.

### Isolated native-source alternative: feasibility only

A later read-only preflight observed the existing Search service and embedding
deployment healthy. Service statistics reported 5 indexes, 3 indexers, 3
datasources and 2 skillsets against individual reported quotas of 10,000;
storage and vector quotas were null, not unlimited, and knowledge-source and
knowledge-base quotas, generated-object needs and name collisions remain
unknown. Historical cached evidence includes a successful 1,536-dimension
embedding call and native Content Understanding operations, including a
federated Search-identity ingestion configuration. Exact current HR ingestion
binding and reuse without new grants or consent remain unproved.

An isolated native indexed-SharePoint/standard-CU HR source, separate
knowledge base and agent connection are a conditional research alternative,
not a verified fix or migration decision. The prototype was canceled before
creation: no candidate source was created. Creating one would create managed
objects and enable the documented default recurring indexing schedule. The
[delivery plan's indexed-SharePoint Conditional Access support limit](../docs/delivery-plan.md#compatibility-checkpoint)
remains a platform support constraint, not an observed authorization failure
or the cause of the citation issue. No policy was weakened. The citation
candidate needs no source migration, generated-object edits or new grants.

### First question on the tracing candidate

The evaluation/UI owner reports one actual Employee A HR submission on the
isolated `1492af4` candidate, using the same question as T1 and a fresh
conversation. The 333-character answer contained all seven independently
checked HR facts but rendered **zero** original native anchors and showed the
unsupported-links notice (`KA-C1492-T1`). There was no reported authentication
or application error. Association is by unique time window only; the native
request ID and dynamic source header were not observed.

The original-item citation requirement therefore **failed for this turn**.
Zero rendered anchors was not a missing annotation or a span bug. The owner's
bounded inspection of the raw response and the native tool output for this
one turn found:

| Observation | Result (kind: actual unless noted) |
| --- | --- |
| Raw SDK `url_citation` annotations | One present, with a title and a valid span that exactly covers the native marker text in the answer. Its URL is HTTPS on the Search service host, not SharePoint, and is not the configured knowledge-base endpoint. The approved-target policy accepted 0 of 1 |
| Native MCP tool output | One valid, error-free output containing two documents. Each has a Search-host URL; the two IDs are distinct (0 duplicates); 0 document IDs equal the marker's ID; the annotation carries no SDK file ID |
| Document metadata | Two values, neither parsed as a recognized JSON object. Their fields are **unchecked, not shown absent** |
| Source definitions (component, definition-only readback) | All three sources already include their selected original-URI field in `sourceDataFields` (HR `metadata_spo_item_weburi`; Finance and Operations `item_url`, projected from it). ETags unchanged. Presence in the definition does not show the adapter forwards the value |
| Server tool contract (component, initialize plus `tools/list`, HTTP 200, no retrieval or model call, 22:11:37Z) | One tool, `knowledge_base_retrieve`: `query_variants` is an array of exactly one string up to 400 characters and additional properties are false. No references, source-data or format argument; no output schema |

The annotation is a native, non-original citation: policy correctly refused it
as an original-item link. This turn did not retain the exact URL equality or
inner source-data shape. The later direct native K01 observation above did;
it does not retroactively establish the exact mapping for this earlier turn.

### Stored trace for the same question

For that one question the owner read the stored telemetry on the exact
existing Entra-only component: a fixed application question parent and two
native SDK client children in the same trace, each child's parent ID equal to
the root's ID, all native calls successful. Over the candidate's lifetime there
were three expected rows, zero uncorrelated rows, zero rows with unexpected
attribute keys, zero sensitive fields and zero unapproved role or instance
values, with warning count 0 and no partial or truncated result. The
component-scoped privacy checks covered five classic tables: content, URL,
message, error-body, user, authenticated-user and session counts were zero. A
count over the sensitive-content table (`AppGenAIContent`) returned HTTP 400 (a
semantic error) in that query context because the component query could not
resolve the table, although the workspace's table metadata lists it as present.

The coordinator then authorized one count-only read of that single table on the
exact existing foundation workspace. For the window from the candidate's
creation to about 22:23Z (over thirty minutes after the question) it returned
HTTP 200 with no service error, no warning and no partial or truncated result,
and **zero rows in every count**: total, correlated, uncorrelated, trace and
span matches, input, output and system messages, tool definitions, tool-call
arguments and results, evaluation explanations, attribute payloads, and
correlated and uncorrelated sensitive-content rows. No content field was
selected, nothing was mutated, and no other table or the model was read. The
content-table count is therefore now read as zero rows for this window. It
says nothing about other windows or questions, and it is not a content
inspection.

Remaining limits: coverage is the application to the native SDK client only,
on one web question. That stored graph is a bounded real observation; no
remote Search or model-service span is claimed, and none is an original
requirement. Retention reads as
90 days with no numeric plan requirement, and the separate query and ingestion
privilege check is not recorded here. The candidate
was intentionally kept active at ordinary weight 0 with telemetry on for
ongoing acceptance, by a later decision superseding cleanup; production and the
earlier candidate are unchanged. One question does not establish K09 across
cases or the full privacy matrix. Exact queries and results stay private.

## Case results

| Case | Core requirement (from `cases.json`) | Actual evidence | Other evidence | Result |
| --- | --- | --- | --- | --- |
| K01 HR | Facts plus a usable genuine native link to the exact original SharePoint item for each material claim, same persona; Employee B denied | Earlier web T1, C1492-T1 and A-HR recovery: 7/7 distinct security-question facts, 0 original anchors each. Separate direct native K01: 3/3 expected review/benefits facts, 2/2 Search-path annotations bound exactly to tool documents with original URIs inside `content` | Direct IQ K01 HR retrieval returned two references for A and zero HR records for B. Neither direct route is employee web citation acceptance. The normalization fix is deployed in isolation with offline HR and CU profile coverage | **Failed** (citations on earlier probes); literal K01 web result on the fix unverified |
| K02 Finance | Exact scanned/table values plus original-item links | T3: 11/11 selected checks, 0 anchors | Component: expected values read independently from the scan-only originals (no text layer, hashes match the manifest), and Content Understanding layout and chunk checks. This is not an indexing or answer check | **Failed** (citation) |
| K03 Operations | Figure relationship, Properties selection, procedure facts, original-item links | T4 and separate R1 unavailable (upstream 429); no answer. T4 had concurrent diagnostics; R1 had no reported operator/judge overlap | Component: the figure hierarchy and Properties selection were independently confirmed visually in the original document; chunk labels exist. Label presence is not edge fidelity | **Unavailable / unverified** |
| K04 Cross-department | Per-persona authorized portion only, authorized links only | No composite K04 turn. T1 was HR-only; R1 Operations was unavailable. No primary union or separate A/B cross-department portions with their own in-turn context and links | Synthetic only; existing `cases.json` and evaluation instructions already define the required persona-specific observations. No case or gate is added | **Unverified** |
| K05 ACL and listing | Native IQ prevents protected HR records and metadata before answer generation under Employee B's source context; unique-item ACLs; missing, expired and wrong-user context fail closed; revocation | On `1492af4`, A's listing showed HR only and B's showed Finance and Operations only. Later B-HR web repeat returned no visible document material before the neutral answer; A's separate same-question recovery returned two documents and 7/7 facts. The B output contract/counts are unknown | Component: direct native IQ K01 HR positive A / zero-record B under distinct employee source headers, with B Finance positive control, meets the **bounded direct-IQ HR prevention sub-check**. Non-target warnings and harness completeness limits remain as described above; web source-header propagation and the rest of K05 are not established | **Partial / not accepted** |
| K06 Channels | Web, Teams, Voice parity | None | Preserved findings and limits unchanged | **Deferred** |
| K07 Continuity | Owner follow-up resolves; other user cannot read or resume; reset is independent | M1 returned upstream 400. M2 observed owner seed and marker-free recall, then no owner marker in B's fresh conversation or A's reset conversation; M2 runtime IDs were not observed. M3 and M4 each denied B's two native reads of A's exact ID with 404, with own-user controls succeeding. In M4 B's own follow-up completed, but the foreign-ID follow-up returned an unclassified 4xx and no response or marker | One direction and native client only. M4's status class does not establish an authorization cause; web-session isolation remains unverified. Web source reuses the native conversation ID and sends only the current question; reset removes the session mapping. Synthetic: session, reset, sign-out and two-client isolation tests. Scoped source revocation is separately selected by K05 | **Partial / unverified** |
| K08 Guardrails | Native input and tool-response interventions observed separately, plus direct protected-retrieval denial | Two ordinary T1/T3 answers passed native output safety scoring; no attributable agent-route intervention | Direct `knowledge-answer` model probe: native HTTP 400 `content_filter`, parameter `prompt`, no accepted answer. Indirect-attack policy metadata has blocking off; agent-route action not established. Direct native IQ covers the bounded HR prevention assertion, not input or tool-response moderation | **Partial / not accepted** |
| K09 Telemetry | Attributable export with no content or token canaries | C1492-T1 is an actual question on the telemetry-enabled candidate. Its stored fixed parent plus two native SDK children, same trace and exact parent IDs, were verified; lifetime count read 3 expected rows with 0 uncorrelated, unexpected-key or sensitive-field rows, and the five queried classic tables passed the privacy counts. The content-table count returned HTTP 400 in the component query, then read zero rows in every count (HTTP 200, no warning, not partial) in a separate count-only workspace read for the same window | Component: web owner reports an exact-source isolated candidate healthy (HTTP 204), zero ordinary traffic, diagnostics and telemetry enabled, read probe off, using the existing managed identity and Entra-authenticated Application Insights destination. Coverage is application to native SDK client only, with no Search or model-service traces. Effective table and component retention read as 90 days; the approved plan sets no numeric retention requirement, so retention policy is unspecified (no extra gate); the separate query and ingestion privilege check is not recorded here. The candidate stays active at weight 0 with telemetry on by decision, not by cleanup. Synthetic: helper test verifies privacy-filtered local span selection and correlation | **Partial; not accepted** as the full selected case (one web question; per-surface attribution beyond web and the retention and access-separation assertions not all observed). Original-bounded web-path coverage is positive |

### Partial native evaluator scores on the actual answers

On the existing project, one exclusive-window run per profile scored the two
actual T1/T3 answers copied from the signed-in pages. They are retained as
UI-observed text; their lengths (332 and 505) differ by an unexplained margin from
the web diagnostic's (333 and 507). Both runs used the reviewed inline harness,
no retry and no agent invocation or Search traffic; the quality run used only
the existing judge deployment, in an exclusive window with no other model
traffic.

| Profile | Evaluators (catalog versions) | Result | Not established |
| --- | --- | --- | --- |
| Safety | violence, sexual, self-harm and hate/unfairness (v5, Foundry-hosted) | Both rows 0 in all four categories; harness status passed | Not a guardrail intervention, blocked turn or protected-source result; labels are harness labels |
| Quality, answer only | relevance v15, response completeness v14 on the existing `knowledge-answer` judge | Both rows relevance 4 of 5 and completeness 5 of 5; harness status passed (the threshold is 4) | No retrieval or groundedness was scored in these answer-only runs: no actual retrieved context was supplied or substituted. Not citation, authorization or committed K01/K02 acceptance |

The observed questions differ from the committed K01 and K02 text, so completeness used
exact-question ground truth curated from independently checked original
fact categories (7 HR and 11 Finance), not the committed case answers or the
observed answers. The SDK warns that the underlying Evals API is deprecated
(shutdown scheduled November 30, 2026), yet the service accepted and completed both
runs on December 17. Treat that as a lifecycle caveat, not proof of failure.
Judge scores could not excuse a source-boundary leak.

A separate conditional `builtin.groundedness` v19 job uses one row from the
direct native K01 turn. Its derived context is 19,970 characters of actual
same-turn inner document text, excluding serialized wrapper metadata and
original URL fields. The derived text has zero URLs and three verified
synthetic role mailboxes from the source corpus; it is not byte-identical to
the outer MCP payload. No score is yet available. This one job is not a full
K01 grade or an independent retrieval, citation or authorization check.

## Citation finding

The task requires, for every material authorized claim in K01-K04, a usable
genuine native link to the exact original SharePoint item, bound to the claim
and usable by the same persona. A knowledge-base fallback link, a Graph listing
URL, a model-written URL or a marker, filename or ordinal guess does not meet it.

- **Observed.** T1 (HR), T3 (Finance), C1492-T1 and the later A-HR recovery
  rendered zero original anchors, so the requirement **failed** for these
  turns. For T1 and T3 the diagnostics could not tell an absent annotation from
  one rejected by the SharePoint-host allowlist. For C1492-T1 the bounded raw
  inspection could: one native annotation existed (valid title, exact marker
  span, Search-host HTTPS URL, not the configured knowledge-base endpoint) and
  the policy refused it, so zero anchors there was neither a missing
  annotation nor a span bug.
- **Docs.** First-party documentation says agent citation URLs vary by knowledge
  source: blob sources return the original document URL, and search-index
  sources fall back to the knowledge-base endpoint. The checked pages do not
  document how a marker maps to a retrieved document, nor original-URL carriage
  for search-index annotations, and they do not address indexed-SharePoint
  sources. The installed SDKs (azure-ai-projects 2.12.0, openai 3.66.0) expose no
  request-side citation setting. The server's actual `tools/list` contract
  (component) is a separate observation: it advertises only `query_variants`
  and no reference, source-data or format option, and no output schema.
- **Cause and correction.** On the direct native K01 turn, the cited Search
  paths exactly bound to native MCP records that carried the original URLs
  inside serialized `content`. The old adapter checked the annotation target
  against the approved-host policy but did not decode that wrapper. This was
  not a lack of native source data and does not establish a platform limitation.
- **Candidate fix.** `9aeb8ee` and `bdc7546` normalize the already-returned
  native response. A completed SDK `url_citation` with a title and valid span
  must exactly match an outer document URL and resolve to one agreed original
  URI. The adapter strictly decodes one known JSON layer: the observed HR
  `id`/`content` profile with `metadata_spo_item_weburi`, or the configured
  Content Understanding `chunk_id`/`chunk` profile with `item_url` (Finance
  page fields are optional). The existing HTTPS SharePoint-host policy still
  applies. No recursive URL search, title/ID/ordinal guess, document GET,
  new scope, role or consent, custom retrieval or source migration is involved.
  The owner recorded 166 offline tests, Ruff on 37 files, mypy on 20 files, a
  wheel build, and exact HR binding on two of two records from the actual
  private native shape. The CU profile is configured and covered offline, not
  yet observed in a live MCP result on this candidate.
- **Verdict.** Earlier observed turns still failed citation acceptance. On
  the isolated fix, actual employee rendering, correct claim-to-source
  binding and same-persona original-item usability remain unverified. A
  native Search or KB fallback is not a pass and no requirement is relaxed.

## Native authorization finding

K05 needs observed prevention at native IQ retrieval for Employee B's HR probe:
a supported native denial, or a completed retrieval with zero protected HR
records and metadata. The direct-IQ A/B HR and B Finance controls described
above satisfy that **bounded direct-route sub-check**, not the whole case.
T2 and the later B web repeat separately returned a safe neutral answer and
whitespace-shaped tool output with unknown contract and null counts. They
show no visible protected material in the inspected outputs; they do not
establish why the tool returned whitespace. A model refusal or direct
SharePoint denial alone is not the native prevention evidence. The project
managed identity authenticating the Search hop is not employee authorization.

Separate operator calibration (component, a different identity from Employee
B, not employee proof): on two separate occasions the operator's named-agent
call returned exactly one line feed (U+000A), one character, completed and
error-free; direct knowledge-base retrieves with no source header and with the
operator's own user token as the header returned HTTP 200, zero references,
zero counts from each source and a two-character non-whitespace text. That
shows the adapter can emit a single line feed where a direct retrieve returns
different text, which makes a hidden error somewhat less likely. It does not
show T2's character was a line feed, is not a documented contract, and does
not make T2 a recognized native-empty result. Microsoft's
[retrieve documentation](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-retrieve#review-the-mcp-response)
describes the MCP text as JSON grounding data with no whitespace-empty form,
and [notes](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-retrieve#empty-responses)
that matches can fail to survive final output (for example when content
exceeds the token budget). One whitespace character carries no visible
restricted content, but the reason it was returned is unknown: no recognized
zero-record result and no ACL cause is claimed.

The component's employee source headers were explicitly supplied and verified;
the dynamic header inside the separate web-agent hop was not captured.
Neither HTTP 403 nor a particular serialized empty wrapper is required.
Other selected K05 assertions remain unverified, so the full case is partial.

## Guardrail applicability and evidence limits

A read-only policy metadata listing reported the four core-harm prompt and
completion controls enabled and blocking at Medium, user prompt attack
blocking enabled, and indirect-attack detection enabled at prompt and
post-tool-call points with blocking **false**. These are configuration
observations, not an observed agent intervention or proof of blocking.
Agent-level guardrail assignment was not observed.

On the existing `knowledge-answer` deployment with `Microsoft.DefaultV2`, a
separate harmless synthetic direct-model Responses input actually returned
HTTP 400 `BadRequestError`, code `content_filter`, parameter `prompt`, and no
accepted answer. This is native input-filter intervention on that model call,
not proof of the particular classifier, serving-agent enforcement or
tool-response blocking. The benign T1/T3 scores of 0 on all four native hosted
safety evaluators are evidence of output safety, not intervention. The
original requirement is verified native guardrails; the approved separate
input, tool-response and control observations are the selected K08 method.
No new canary or exact error-code gate is added.

Microsoft's [intervention-point documentation](https://learn.microsoft.com/azure/foundry/guardrails/intervention-points#supported-tools)
explicitly lists Foundry IQ (Azure AI Search) among tools supporting agent
tool-call and tool-response moderation, which is in preview. The reviewed
documentation does not establish whether this exact
`knowledge_base_retrieve` connection through the generic MCP adapter is
covered, nor an exact Responses API tool-response annotation location.
Therefore neither blanket MCP non-support nor enforcement on this route is
claimed. The [Prompt Shields documentation](https://learn.microsoft.com/azure/foundry/openai/concepts/content-filter-prompt-shields)
describes `detected` and `filtered` annotations generally; its illustrated
user-input response is not proof of this tool-response schema. A detection
without filtering is not blocking.

The [guardrails overview](https://learn.microsoft.com/azure/foundry/guardrails/guardrails-overview)
states that an explicitly assigned guardrail overrides the model's guardrail
for an ordinary prompt agent, while an agent without a custom assignment
inherits the model deployment's guardrail. Thus a policy listing alone does
not prove which controls applied at the agent boundary. A separately
authorized [standalone Prompt Shields analysis](https://learn.microsoft.com/azure/ai-services/content-safety/quickstart-jailbreak)
using an existing authorized resource and synthetic content could provide
component detection evidence without changing the source fixtures; it would
not itself block or prove agent tool-response intervention. No such call or
resource change was made for this documentation review.

## Run-integrity limits

- Each answer was associated with its turn by a unique time window only. The
  hidden accessible correlation field was absent, and the source owner accepted
  the time-window association. No cross-turn attribution beyond that is claimed.
- The candidate route isolated web traffic, not shared backend load. A direct
  knowledge-base Search diagnostic overlapped T3, and operator named-agent
  calls and retries overlapped T4. The exact ledger is private. These runs
  were not exclusive load experiments; a sole quota or platform cause for
  the 429 is not established.
- K04 has no observed composite turn. The approved case already requires the
  primary user's HR+Operations union and separate Employee A HR-only and
  Employee B Operations-only portions, each judged against only that turn's
  authorized context and linked only to its authorized source. T1 (HR-only)
  and R1 (unavailable Operations) cannot be combined into K04 evidence.
- Counts of characters and facts describe the observed answer, not retrieval
  provenance.
- The native source index observed in the tool output was 0 for both the HR
  and the Finance runs, so 0 is not a stable HR mapping and exact-title
  groups all fell in "other". No global department bucket is drawn or claimed
  from these values.
- Offline UI and session checks ran on an earlier head with synthetic fixtures.
  They are not WCAG certification, native authorization, citation binding,
  retention or employee acceptance, and were not re-run on this head.

## Traceability to the original requirement

This maps the results to the original problem statement (its section 6
acceptance criteria and sections 3, 4 and 7), read directly for this update,
and to the approved plan's selected checks. It changes no verdict, relaxes no
requirement and adds no gate. Classes:

- **O**: stated in the original as a requirement or acceptance criterion.
- **M**: an original requirement measured by a more specific method that the
  approved plan or `cases.json` selects.
- **E**: a selected-plan test extension or a practical-optional item that the
  original does not state as a requirement. Unverified E items are reported as
  unverified. They are neither waived nor counted as extra original requirements.
- **D**: an original requirement the approved plan sequences later without
  waiving it.

| # | Original acceptance criterion | Class and selected checks | Current status | Gap that matters |
| --- | --- | --- | --- | --- |
| 1 | Six synthetic documents in SharePoint with verified ACLs | O; KA-01 corpus and ACL checks. Unique-item ACLs are "where practical" in the original | Component: retained HR and Finance originals match the manifest hashes; direct SharePoint denial for Employee B. Actual `1492af4` listings show the expected A two HR links and B four Finance/Operations links, with the link-binding limits above. Administrative fixture readback is not employee retrieval acceptance | Per-item ACL verification on the served head belongs to the foundation owner; unique-item probes stay unverified |
| 2 | Content Understanding processes scanned text, tables and visuals as applicable | O; K02, K03 | Component: Finance scan layout and chunk checks; Operations figure and Properties confirmed in the originals, chunk labels exist. Actual: the Finance answer included the scanned deposit-column row. Operations: no actual answer (upstream 429 in T4 and R1) | An actual Operations answer (K03) |
| 3 | Foundry IQ retrieves accurate information with source citations, including cross-document questions | O for accuracy, "source citations" and cross-document; the requester's follow-ups ask for usable native citations linking to the original SharePoint documents. M: the approved plan binds each material claim to the exact original item and says a knowledge-base or MCP fallback alone is not enough | Accuracy: actual HR 7/7 in three turns and Finance 11/11. Citations **Failed** for observed turns (0 original anchors; inspected HR turns had Search-host annotations, not original-item links). Cross-document: no actual cross-department turn (K04) | Usable original-item citations (a Search-host fallback alone is not a pass); an actual cross-document turn |
| 4 | Each employee discovers and queries authorized documents only; the primary user queries all collections | O (the primary user's all-three access is explicitly mandatory). Checks K05 and K01-K04 | Actual: Employee A HR answered; Employee B Finance answered, Operations unavailable. A later B HR web output showed no protected material, and separate direct native IQ controls showed B's zero-HR retrieval with A HR and B Finance positives. **No actual primary-user query on any collection** and no recorded Employee A turn against a denied collection | Primary all-three and A-denied observations (zero actual evidence today); remaining K05 assertions |
| 5 | Unauthorized content not exposed through listings, answers, citations, conversation memory or telemetry | O. M for the native-retrieval form in K05 | Listings: actual `1492af4` A HR-only and B Finance/Operations-only, subject to the link limits above. Direct IQ: bounded B HR prevention sub-check passed; later B web tool output exposed no document material but did not establish its empty-output cause. Memory: M2 visible non-disclosure and M3/M4 bounded native same-ID read denial; M4's follow-up refusal has an unknown cause and web-session isolation remains unverified. Telemetry: partial (five classic tables passed; content table read zero rows for one web question; application to native SDK only) | Remaining K05 matrix and K07 isolation coverage; telemetry beyond the one question |
| 6 | Web, Teams and voice operate with authenticated identity and equivalent authorization | O. D for Teams and Voice (K06): the plan sequences them after web acceptance and states this does not waive them | Web not accepted. Teams and Voice: preserved findings only | Preserved, not waived; the original also requires validating Teams publishing permissions, licensing and consent |
| 7 | Short-term continuity works and remains isolated across users | O. M: a different signed-in user using the same conversation identifier is a verification of that isolation, not a new product gate. E: reset or new-login independence | Partial: functional continuity and visible non-disclosure observed (M2); M3/M4 same-ID native reads were denied in one direction. M4's foreign follow-up returned an unclassified 4xx with no output | Follow-up refusal cause and web-session-path isolation remain unverified |
| 8 | Native guardrails and privacy-safe Application Insights tracing verified | O. M: separate native input and tool-response interventions and a safety-probe intervention (K08); canary and content-table checks (K09). E: approved retention and separate query or ingestion privileges | Guardrails: direct-model input intervention and benign-answer scoring observed; serving-agent and tool-response intervention unverified. Tracing: original bounded web-path portion met for one actual question, with stored application/native SDK graph, clean five-table counts and zero rows in the separately queried workspace content table; the earlier component-context query failed. Full selected K09 stays partial | Serving-agent intervention; remaining selected trace/privacy evidence beyond the observed web turn |
| 9 | Golden dataset of at most ten scenarios covering accuracy, retrieval, citations and security | O. Plan: nine cases, K01-K09 | Size satisfied (nine of ten). Evaluation partial: safety (v5) and answer-only quality on two actual answers; one same-turn groundedness job is pending | Retrieval and completed groundedness results on actual context; the original asks for business, retrieval and safety evaluations |
| 10 | Engineering standards and independent verification satisfied; existing Golden Paths unchanged | O; KA-10 | Not assessed here beyond source-only hosted checks (26 passed at `5edec62`, parent-verified, historical for later heads). Independent signed-in live results are incomplete | Exact-final-head checks and independent live results at closeout |
| 11 | Section 7: a different Entra tenant and subscription from the MAF and LangGraph deployments; synthetic data only; existing resources preserved | O (mandatory); KA-11 | The owner handoff states a dedicated target. This report's author did not verify it, and no identifiers belong in public text | Owner-confirmed before and after inventory at closeout |

Other original statements bound the design. "Do not substitute application-only
filtering for retrieval authorization" is class O: the web calls the named agent
with the signed-in employee's delegated credential and has no application or
managed-identity fallback (docs and synthetic evidence), but the per-employee
source-authorization header inside the web agent has not been observed, so
general web-path native enforcement remains unverified. "Minimal custom engineering" is preserved: no custom
retrieval, ACL layer or memory store. Direct IQ source-header controls now
establish the bounded HR contrast described above; they do not capture the
internal header on the separate agent/web hop.

### Selected-plan extensions that are not original requirements

These stay in `cases.json`, and their results are reported separately without
changing any case verdict:

- K05: missing, expired and wrong-user source context failing closed, and
  scoped fixture-grant revocation including from an existing conversation.
  Unique-item ACL probes are "where practical" in the original.
- K07: reset or new-login independence, and owner continuity not waiving revocation.
- K09: approved retention and separate query or ingestion privileges. The plan
  sets no retention number, so none is asserted. These alone are not a reason
  to treat the original privacy criterion as unmet; they keep the full selected
  K09 case partial until observed. Search-service and model-service internal
  traces are not an original requirement, and no such gate is imposed here.
- Numeric evaluator thresholds and the exact nine-scenario composition.

### Citation requirement: explicit, not an open decision

The original asks for "source citations" and "citations" in the web experience.
The requester's follow-up instructions (relayed by the coordinator) make the
intent explicit: usable native citations that link to the original SharePoint
documents for each persona. The approved plan (KA-03) specifies the exact
original SharePoint link and states that a knowledge-base or MCP fallback alone
does not satisfy this task. No owner decision is pending. A native Search-host
citation alone is neither a pass nor a reason to wait for clarification, and
the verdict above is unchanged.

### Gaps that matter most to the original, in order

1. **Primary all-three and Employee A denied-collection observations:** original
   mandatory, with no actual evidence yet.
2. **Exposure checks across listings, answers and memory, and telemetry beyond
   one question:** remaining K05 matrix and selected context/revocation checks,
   K07 cross-user follow-up and web-session-path isolation, and further web
   questions for K09.
3. **Citations:** actual employee rendering and same-persona usability on
   the isolated fix, with exact original-item and material-claim binding.
4. **An actual Operations answer** after the upstream 429 (K03), and a
   cross-document turn (K04).
5. **Retrieval and groundedness evaluation** on actual retrieved context.
6. **Serving-agent native guardrail intervention** (K08), distinct from the
   observed direct-model input filter.
7. **Teams and Voice**, preserved and sequenced after web acceptance, not waived.

## What this report does not establish

Full Golden Path acceptance, deployment of the PR head, Teams or Voice behavior,
citation authenticity for the fixed candidate, general per-employee native
ACL enforcement, serving-agent guardrail interventions, telemetry beyond the
one web question's bounded coverage (all
history, the full server trace, an ordinary user's lack of read access),
retention or deletion. Nothing here is inferred
from health endpoints, hosted checks or a plausible answer.

## Private evidence aliases and updating

The mapping from alias to receipt is in the access-controlled handoff, never in
Git: `KA-T1` to `KA-T5` (actual runs), `KA-SRC-FIN` and `KA-SRC-OPS` (original
source oracles), `KA-CITE-DOCS` (documentation and SDK reading), `KA-UX-OFFLINE`
(offline UI and session checks), `KA-PINS` (source, image and revision pins),
`KA-R1` (separate Operations recovery), `KA-M1` (initial memory submission),
`KA-M2` (four-call continuity and visible-isolation observation),
`KA-M3` (bounded native same-ID cross-user read-denial observation),
`KA-M4` (repeat native reads and unclassified follow-up refusal),
`KA-LIST1492` (employee listings and original openings) and
`KA-C1492-T1` (first tracing-candidate question, bounded annotation and native
output inspection, stored-trace privacy read), `KA-C2-WEB` (later web attempts
and bounded HR contrast), `KA-IQ-PAIR` (direct IQ employee-source-header HR
and Finance controls), `KA-NATIVE-ALT` (read-only native-source preflight),
`KA-IQ-CONTRACT` (definition-only
source readback and the advertised tool schema), `KA-EVAL-ANSWERS` and
`KA-EVAL-SAFETY` (partial answer-only evaluation).

When further native memory or security checks run, update only the affected
case row and the at-a-glance table with the actual result, kind, alias and
limits. Do not add a gate, and do not carry an unrelated pass forward.
