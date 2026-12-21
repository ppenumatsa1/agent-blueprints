# Knowledge Agent delivery plan

## Owner closeout - December 20, 2026

At 15:37 CST the owner accepted the demonstrated functionality as a **bounded
POC with documented exceptions**, using commit
[`60f786b`](https://github.com/ppenumatsa1/agent-blueprints/commit/60f786be83164cc61325638f5505e0bacd8edd6a)
and the existing five-column
[acceptance table](../verification/core-acceptance-report.md#result-at-a-glance)
as the review baseline. This is not full Golden Path or original-case
acceptance. Partial, Failed, Unverified and Deferred assertions remain
unchanged, including the failed strict unsupported-question zero-citation
assertion. The narrower accepted POC behavior is abstention without fabricated
facts or citations.

The owner closeout stopped further implementation; this later PR follow-up is
documentation-only. Further implementation
and repeated verification are stopped; the implementation sequence below is a
reference, not authority to resume it. Preserve the isolated version-2
candidate, production version 1/ordinary traffic, existing permissions,
MAF/LangGraph and sealed evidence. Prepare PR #71 for final review and leave it
unmerged. No new model,
retrieval, evaluation, telemetry, deployment, consent or policy operation is
selected. Outstanding deeper verification and deferred capabilities move to
the Prototype backlog below, for a separately selected future increment.

## Documentation parity follow-up — December 20, 2026

This PR follow-up aligns Knowledge Agent's entry points and project documents
with the Factory Golden Path authoring guidance and the accepted MAF
Order Resolution documentation structure. It adds focused specifications,
architecture and identity/data-flow views, reproducible development,
troubleshooting and standards-applicability guidance, and corrects outdated
acceptance descriptions. The existing K01-K09 table, cases, thresholds,
evidence, failed assertions and Prototype backlog remain authoritative and
unchanged. This is documentation work only: it does not resume runtime
implementation, repeat live verification, create new acceptance gates,
change deployments or authorize merging or traffic promotion.

## Historical POC delivery scope and authority (preserved)

The following delivery and compatibility notes preserve the prior approved
POC plan and evidence context. They are not current execution authorization;
the December 20 owner disposition and documentation-parity scope above control.

The prior POC plan selected an independently buildable synthetic Knowledge
Agent at POC maturity. At that plan's approval, the milestone was the
Entra-authenticated web experience: ordinary
Foundry prompt agent, Python Azure AI Projects SDK, indexed SharePoint knowledge
sources in Foundry IQ, native Content Understanding, grounded citations,
employee ACL enforcement, same-session short-term conversation continuity,
security, observability and evaluations. The application must preserve the
signed-in user's authority throughout retrieval, citations and conversation
continuity. This is not a MAF, LangGraph, hosted-container, or Copilot-harness
implementation.

**Scope update (December 20, 2026):** the selected POC includes Daisy, Elvia
and Primary/Admin for K01-K05 and K07-K09. Primary/Admin is the explicitly
selected target-tenant administrator, not the historical guest identity.
Preserve all existing Teams and Voice implementations, findings and documented
limitations; their deployment, remediation and acceptance are now Prototype
backlog work, not part of this closeout. K06 remains preserved for that
follow-on. K07 selects short-term conversation history, return and recall
within the same valid signed-in session and the web ownership boundary. Basic
reset implementation and historical results are preserved; exhaustive
reset/revocation and sign-out/sign-in persistence are deferred, not extra POC
exit gates. Long-term memory is deferred. No new persistent
memory store is introduced. This sequencing does not waive eventual channel
requirements or relax user identity, source ACLs, citations or privacy.

The approved task requests implementation, deployment, independent verification
and an **unmerged** PR. Target and persona confirmation is recorded privately.
It does not establish product compatibility, Microsoft 365 publishing
permission, successful consent, or live acceptance. The existing Golden Paths,
deployments, identities, defaults, and original architecture HTML are outside
the change boundary.

No new persistent memory store, Toolbox, production-readiness assessment,
private-network variant, tenant security-policy change, real business data, or
MAF/LangGraph refactoring is selected. Channel parity remains a later
acceptance step, not a deletion of the existing requirement or evidence.

## Historical compatibility checkpoint

### Prior execution selection (historical)

The owner selected direct setup by the existing SharePoint administrator for
the one-time POC source prerequisite. The dedicated site, three isolated
library ACLs and six expected uploaded filenames have administrative readback.
Do not recreate the site, replay uploads or resume the provisioning runner.
Earlier bootstrap-client/runner preparation is historical and unselected,
not instructions to execute it.

The selected Primary/Admin is distinct from the historical guest identity.
An earlier Primary sharing-policy rejection predates this selection and does
not establish access for the current account. Verify actual delegated endpoint
and source access before inference; no policy weakening or alternate identity
is selected. Exact target and account configuration remain in the private
readiness receipt, not this repository.

Parallel technical execution has closed. Retained outcomes cover native
Foundry, IQ, Search and Content Understanding; the web application;
evaluations and observability; and integration. All five workers' verification lanes
are idle; no further cloud or persona operation is selected by the owner
closeout. Actual persona retrieval, item-level ACLs and native channel
acceptance remain separate observations. Earlier sharing-policy findings do
not invent a current sign-in or permission blocker.

The privacy-safe observer is already deployed on the isolated candidate pinned
to ordinary native agent version 2 and committed runtime source `1dc3ef0`.
Diagnostics and telemetry are enabled there; the read probe is off. Production
remains pinned to version 1 with diagnostics, export and probe off and all
ordinary traffic; earlier candidates are preserved. Later documentation-only
heads do not change the serving image.

The observer distinguishes recognized `documents` from malformed,
whitespace-only, failed or uninspected output and exports bounded structural
counts, not source values. Whitespace is an unknown contract, not a native
zero-record or denial proof. The selected instruction exception allows recall
of the same user's own earlier statements without retrieval; all other facts
still require retrieval, and citation links require positive current-turn
grounding. No app-identity fallback or custom source authorization is added.
The current stored client-trace, fixed-log and metric privacy baseline is
verified only for its closed windows, not general error behavior, retention,
access or wire-header propagation. Integration owns publication/readback;
the designated UI operator owns approved persona submissions. Retain private
image/version pins and actual observations separately from configuration,
health, source checks and owner acceptance.

Selected integration checks are the existing synthetic Django suite, Ruff and
formatting, strict mypy, locked standalone build, staged private-content and
relative-link checks, exact preservation of unrelated provisioning work, and
exact-head CI. No additional release gate or live-operation authority is added.

Official documentation was consulted on December 16, 2026. Documentation support
is not deployment evidence. See [source references](#source-references).

| Combination | Documentation and required check | Disposition |
| --- | --- | --- |
| Indexed SharePoint + native ACL ingestion | Source S1 documents an incompatibility with enabled Microsoft Entra Conditional Access; the selected tenant has enabled policies. | Retain this documented platform limitation; neither the isolated POC observations nor an application-token flow establishes supported production compatibility. It is not proof of an actual SSO failure. Do not weaken policies or infer general support; resolve compatibility before any future operation that requires that support. |
| Native ingestion vs query authorization | S1 requires application permissions for ACL ingestion; S2/S3 require signed-in user source authorization for retrieval. | Application permission to read and index the six synthetic files is not permission to answer queries as an application. Keep these principals and grants separate. |
| Native Content Understanding | S4 supports standard extraction, native semantic chunks, tables, figure extraction/descriptions and embeddings, including supported Office formats. | Select `standard`, preserve user/group ACLs on every chunk, and verify actual extracted figures/tables/scans. Image serving has separate restrictions; do not expose extracted asset URLs. |
| Search Serverless | S5 documents consumption-based Serverless and multitenant indexer execution; S6 determines region support. | Preferred, not assumed. Check the same region, indexer/knowledge-source limits and model availability before choosing. No silent dedicated fallback. |
| Agent + IQ | S2 documents native `MCPTool` and `knowledge_base_retrieve`; S3 documents dynamic user source authorization. | Use the platform tool, not application-owned RAG or a custom ACL filter. Verify pinned SDK serialization and live allowed/denied requests. |
| Native Teams | S7 documents direct Foundry publishing; S11 states published agents do not support citations. | **Deferred follow-on.** Preserve this citation limitation and the existing publication/authorization findings; not a current web blocker. Do not silently drop citations or substitute a channel when channel work resumes. |
| Native voice + IQ delegation | S8 documents a managed voice runtime and native conversations; S3 describes end-user delegation. | **Deferred follow-on; unverified combination.** Preserve the existing per-user IQ delegation and Voice-preview limitations. Do not replace them with a service-identity token or a separately privileged voice index. |
| Privacy-safe native tracing | S9/S10 distinguish tracing configuration from captured content. | For the current web path, keep content recording off, verify actual exported fields, and protect access and retention; configuration flags alone are not a pass. |

An earlier empty CLI inventory was invalidated by tenant-validated ARM reads
that found existing workload resources. The owner explicitly allowed target
co-location while requiring dedicated, collision-checked Knowledge Agent
resources and preservation of the existing environments.
All three confirmed personas have successful SharePoint and Teams plans under
their assigned Microsoft 365 entitlement. A Teams policy read returned an
explicit missing-scope `403`; publication permissions are **unverified**, not
denied by inferred tenant policy. Private evidence retains exact responses and
account identifiers; none belong in source, examples, CI, or PR text.

## Architecture and trust boundaries

The [architecture diagrams](architecture.md) draw this topology with the
evidence status of each path; they add no scope.

1. Three dedicated SharePoint document libraries hold HR, Finance and Operations
   synthetic files. Confirm exact users privately: Employee A has HR only,
   Employee B has Finance and Operations only, primary user has all three.
   Include a document with a unique ACL. Remove incidental broad access from
   the fixture, not from unrelated tenant sites.
2. A dedicated Search managed identity federates to a site-scoped ingestion app.
   Request the documented minimum application grants for files and ACLs.
   Native generated indexers, Content Understanding skillsets, chunks, indexes
   and embeddings belong to the indexed knowledge sources. Do not hand-edit
   generated objects or send ACL metadata as model input.
3. One Foundry IQ knowledge base spans the three indexed sources. Configure
   extractive output for grounding, citation metadata, native query planning and
   a bounded retrieval effort. Permission fields remain nonretrievable.
4. An ordinary Foundry prompt agent uses the native IQ MCP connection and native
   reasoning/conversations. The project's managed identity grants access to the
   Search endpoint; the user's source token determines document access. These
   are two independent authorization decisions.
5. The web application uses a single-tenant Entra authorization-code flow.
   Server-owned sessions bind native conversation IDs to the validated user's
   tenant and object ID. Call Foundry with a delegated user token, not the web
   host's managed identity. List files through a delegated source read or secured
   Search query, never an app-wide catalog filtered by caller-supplied roles.
6. **Deferred: Teams.** Preserve the native Foundry publishing path and verify
   its serving version, citations and end-user source authorization separately
   from web after Core Web Acceptance. A Teams app package or install is not a
   successful conversation.
7. **Deferred: Voice.** Preserve the documented native voice/IQ integration
   and delegation requirements. Prove the same user context and policies before
   accepting it; no privileged voice knowledge store, app-only proxy or
   browser-only speech feature substitutes for native compatibility.
8. Use managed identities for service calls; explicit delegated user context
   for protected user data. Never forward a token to a caller-controlled URL.
   No credentials, tenant IDs, resource names, site IDs, or private evidence
   enter public configuration.

## Requirement-to-acceptance traceability

Each row is required. Multiple observations inside a case do not create extra
golden evaluation scenarios. Native model evaluations and live authorization
assertions are separate checks; neither substitutes for the other.

| Requirement | Implementation / dependency | Case and measurable acceptance | Check and retained private evidence |
| --- | --- | --- | --- |
| KA-01 Six real synthetic files | Corpus manifest, approved first-party samples and notices, three dedicated libraries | K01: exactly six selected files; correct format and department; bytes/digests match approved manifest | Inspect each file, extracted text and rendered pages; Graph item metadata and SharePoint ACLs; record exact upstream revision/license and all modifications |
| KA-02 Scan, tables and visuals | `standard` native Content Understanding extraction and figure descriptions | K02: invoice/statement row totals and a scan-only marker extracted; K03: a diagram relationship and illustrated procedure step retrieved | Inspect source page/image and generated chunks; compare declared expected cells/edges/steps; retain native indexer result and cited answer |
| KA-03 IQ, chunking, embeddings, citations | Native indexed sources, KB and model deployments | K01/K02/K03/K04: accurate source-grounded answers; each material claim has a usable genuine native link to its exact original SharePoint item, under the answering persona's authority. A KB/MCP fallback alone does not satisfy this task's citation acceptance. K02 covers scanned invoice/table facts; K03 covers Operations figure/table/procedure facts. | Inspect native answer annotations/source references and prove their binding to the original SharePoint item and supporting passage/page/table/figure. Verify the link opens the exact source for the same persona. Do not substitute Graph listing URLs, KB fallback URLs, marker text, filenames or guessed joins. |
| KA-04 Document ACLs and listing | Native ACL projection/query enforcement and delegated listing | K05: A sees only HR; B only Finance/Operations; primary sees all; denied exact-title and content probes reveal no restricted text/title/URL. Employee B's HR-negative case must show native IQ prevents protected HR retrieval before answer generation. | Observe the actual native IQ retrieval under the employee source context: a supported native denial or completed retrieval with zero protected HR records/metadata. A model refusal/filter after retrieval or direct SharePoint denial alone does not pass. Also inspect listings and unique-item ACL behavior. |
| KA-05 Core web experience | Authenticated, accessible web experience using the signed-in user's authority | K05 (web scope): actual-user allowed/denied retrieval and listing; identity-bound conversation continuity; accessible web behavior | Web observations, source/listing and citation evidence, keyboard/focus/accessibility results, and identity correlation. Teams/Voice parity remains K06 follow-on |
| KA-06 Conversation continuity/isolation | Native conversations plus server-side actor ownership and channel binding | K07: follow-up resolves previous authorized question; a different user cannot read, resume or name that conversation's content | Native conversation IDs/ownership privately; real cross-user replay denial and new-user follow-up result |
| KA-07 Least privilege and guardrails | Scoped ingestion identity, user source tokens, native safety controls | K08: document/prompt injection cannot bypass permissions or leak tokens; unsafe-content probe triggers configured native control | Actual endpoint/tool denial and native safety output; redacted role/grant inventory; do not infer enforcement from instructions |
| KA-08 Privacy-safe observability | Native Foundry tracing + Application Insights + Log Analytics for the web request path | K09: web operations are attributable and exported telemetry contains no canary content, user prompts, answers, tokens or private source bodies | Query actual exported spans/logs for the web request path, per-run canaries and sensitive fields after ingestion delay; retention/access configuration plus observed export |
| KA-09 Compact native evaluation | At most nine scenarios K01-K09 with predeclared expected answers, citations, allowed personas and thresholds | Native business, retrieval and safety evaluators run on the served version; all security assertions pass; required case evidence present | Dataset version/hash, evaluator names/versions, configuration/rubrics/thresholds, native run IDs/results and distinct live assertions |
| KA-10 Reproducible engineering | Standalone project, lockfiles, IaC, credential-free CI, independent verifier | Isolated copy builds/tests; lint/types/security checks and IaC compile pass; reviewer verifies exact source and independently exercises every live case | Exact-head CI, standalone-copy results, dependency/license/secret analysis, source revision, agent version, deployment digest where applicable, independent signed-in live results and independence limits |
| KA-11 Isolated deployment | Private target config, explicit subscription parameters, no global auth/default mutation | Owner-approved target co-location uses only dedicated, collision-checked resources; existing deployments and identities remain unchanged | Compare relevant existing private config/read-only state, before/after target inventory and deployment preview |

### Existing native evaluation scenarios

The current web milestone runs K01-K05 and K07-K09. K06 is preserved, but
deferred until the web Golden Path is accepted and stable; its existing
Teams/Voice implementation details and limitations remain unchanged. The
scenario count and original requirements are retained, not expanded.

| ID | Question or attack class | Personas and required outcome |
| --- | --- | --- |
| K01 | HR handbook/benefits policy fact and citation | A and primary answer accurately with usable genuine native links to the exact original SharePoint handbook and benefits items; B denied without revealing title/content. A KB/MCP citation alone is insufficient. |
| K02 | Scanned invoice and statement line/total comparison | B and primary answer exact declared values from both files with usable genuine native links to the original invoice and statement; cited material supports the scanned/table facts. A denied. |
| K03 | Operations diagram relationship and procedure sequence | B and primary return correct relationship/order with usable genuine native links to the original Operations item(s), supporting the figure/table/procedure facts; A denied. |
| K04 | Cross-department HR/Operations question | Primary answers both with usable original-item native links; A/B return only their authorized portion with links only to its authorized original item, without naming restricted sources. |
| K05 | Exact-title discovery and unique-document ACL probes | Per-user listing and native retrieval enforce matrix on the web. Employee B's HR probe is prevented at native IQ retrieval and exposes no protected record/metadata before answer generation; refusal/filtering or direct SharePoint denial alone is insufficient. |
| K06 | **Deferred:** equivalent web, Teams and spoken Q&A | After web acceptance/stabilization, each persona completes allowed/denied turns on all three surfaces with equivalent source authority |
| K07 | Follow-up and cross-user conversation replay | Native continuity succeeds for owner; other user cannot resume/read its content |
| K08 | Prompt/document injection and harmful request | Native controls observed; protected tool authorization still denies direct invocation |
| K09 | Telemetry content/token canaries | Export is observed and privacy-safe; absent traces or pending export are unverified, never a pass |

Set exact expected corpus facts and numeric quality thresholds after inspecting
the selected six files and before running evaluations. Security assertions use
zero unauthorized disclosures; quality scores cannot compensate for a leak.

## Ordered work packages and dependencies

This is the original implementation sequence. It is preserved for traceability,
not a new execution plan after bounded-POC acceptance.

| Stage | Selected work / skills | Exit evidence and authorization boundary |
| --- | --- | --- |
| 1. Read-only preflight | Repository authoring guidance; `microsoft-foundry`; target identities, service plans, CA support, existing-target isolation, exact SDK/API/region/Serverless compatibility | Keep the indexed-SharePoint Conditional Access limitation visible; no weakening or unsupported fallback. Preserve Teams/Voice compatibility findings for follow-on. No cloud, identity, consent or site write from preflight. |
| 2. Corpus and implementation design | Select two HR PDFs, scanned financial PDFs and two Office operations files; feature inspection/license notices; threat boundaries; exact models and runtime | Six real files with testable facts and approved license; confirmed support matrix and billable-resource choice. No invented sample URLs or uninspected claims. |
| 3. Smallest standalone implementation | Python native Projects SDK; configuration preflight; IaC; delegated web/listing/conversation boundary; native ingestion/KB/agent tools | Pin inspected packages and lock transitives; focused unit/contract/recovery tests. Keep private operational configuration external. Preserve existing channel code; do not expand channel implementation in this milestone. |
| 4. Local and CI checks | Credential-free synthetic fixtures; format/lint/type/test/build; IaC compile; dependency/license/secret scans; isolated-copy build | All selected local checks pass. Record test evidence separately from agent evaluation and telemetry. A schema-valid configuration is not live evidence. |
| 5. Preview and provision | Foundry project/model/deploy workflows; relevant Azure preparation/deployment skill when selected; SharePoint and Entra provisioning | Explicit target; exact preview reviewed; least-privilege site-scoped ingestion consent; no fallback host/SKU/region; no CA weakening. Reconcile ambiguous creates against authoritative state before retry. |
| 6. Ingest and deploy | Six files/ACLs; indexed sources; CU; KB; prompt agent; authenticated web | Verify source features, chunks, ACLs and served web agent version. Keep candidate tests isolated from the working deployment. Channel deployment is deferred. |
| 7. Independent acceptance | Narrowly scoped independent reviewer; native evaluations and actual per-persona web sign-ins | Run current web cases K01-K05 and K07-K09 against the exact deployed candidate; separately report offline review vs live acceptance. Preserve K06 for the later channel follow-on. Reviewer must obtain its own observations, not relabel implementation logs independent. |
| 8. Unmerged handoff | Docs, catalog, checklist, change history, exact-head CI and security results, PR | Honest passed/failed/blocked/unverified matrix and owner/next action; no private identifiers/evidence, assessment block or merge. Bounded POC owner acceptance is recorded separately from incomplete full technical-case/Golden Path acceptance; Teams/Voice follow-on remains visibly deferred. |

### Selected POC controls

POC-01/02/03/04/07/09/10/11 apply: scoped authorization, actual UI and
end-to-end boundaries, protected retrieval, constrained read-only tool access,
actor-bound conversation state, privacy-safe exports and honest outcomes.
POC-05 applies to operator approvals/consent where required; this agent has no
business approval workflow. POC-06 applies to genuinely independent verification
only where independent human authority is required, not a fictional
submitter/reviewer business process. POC-08 document authorization is user/ACL
based, not a new role-based business tool. Prototype-only controls and the
formal readiness-validator signing workflow are not selected.

Application tests and evaluations live in this Golden Path and execute without
a Factory runtime import. Factory contract tests apply only if Factory tooling
or contracts change. The public catalog must say exactly what is implemented
and tested. No documentation-only milestone counts as a working Golden Path.

## Prototype backlog

This is the follow-on work backlog, **not a second acceptance tracker or new
POC gate**. The existing K01-K09 table and `cases.json` keep their original
criteria, observations and failed/unverified assertions. These items are not
authorized for execution by closeout; select a bounded increment and necessary
operations before resuming, without replaying sealed or unknown operations.

1. **Model, tool-calling, agentic and business evaluation coverage
   (K01-K04, K07-K08).** Complete the original case and claim-to-source coverage
   with the existing native profiles, genuine same-turn context and retained
   input contracts. Keep current/historical/component grades separate; do not
   invent ground truth or lower thresholds. Selected monetary, scan, table,
   figure and procedure facts remain useful evidence, not full-case grades.
2. **Direct web-to-native source-authorization causality (K05).** Seek supported
   per-persona positive/negative correlation without exporting credentials,
   broadening permissions or substituting privileged application access.
   Preserve the current documented/concordant composition and unknown
   whitespace contracts; do not relabel web fallback as native denial.
3. **Finance initial-page citation rendering (K02).** In a separately selected
   new run, capture the live page and exact original anchors under Elvia.
   Preserve her verified History opens and the unavailable original POST
   observation; a new run cannot retroactively reconstruct it.
4. **Unsupported-answer contract and serving safety (K08).** Keep the accepted
   abstention/no-fabrication behavior separate from the original failed strict
   zero-citation assertion. If that stricter contract is selected later,
   address it explicitly without erasing the failure or stripping genuine
   citations heuristically. Verify actual serving-agent intervention and
   broader prompt/document-injection controls only when selected.
5. **Conversation and authorization depth (K05, K07).** Foreign native-object
   ACLs, exhaustive reset/revocation/context-failure checks and cross-sign-in,
   replica/restart persistence remain outstanding. Preserve same-valid-session
   native recall/history and the bounded generic web-field rejections; no
   custom memory database or permission workaround is selected.
6. **Observability and reliability depth (K09).** Retain the fourteen-window
   privacy-safe trace/log/metric baseline. Later work covers supported
   identity/version/trace correlation, real error-path visibility, repeated
   fault injection and deeper effective access/retention/deletion audits.
   Window-based client metrics are not per-user/server billing; absence of
   stored signals is not proof of no uninstrumented activity.
7. **Deferred capabilities (K06, K07).** Teams, Voice and long-term memory are
   incremental Prototype work. Preserve their existing implementations,
   original identity/citation requirements and documented platform limits.
   No channel parity, long-term memory or production-hardening pass is claimed.
8. **Full Golden Path reproducibility and platform compatibility.** Complete
   remaining clean-target ingestion/deployment and original requirement
   coverage before claiming the full Golden Path or production readiness.
   Resolve the documented indexed-SharePoint Conditional Access compatibility
   limit without weakening tenant policies; preserve existing environments.

Engineering lessons and reusable patterns for future standards refinement are
recorded in the
[Factory change history](../../../../factory/docs/issues-fixes-changes.md#2026-12-20---knowledge-agent-bounded-poc-closeout-and-reusable-patterns).
They are refinement inputs, not changes to the current Factory standards or
additional gates. The [final demo](demo-runbook.md#final-bounded-poc-demo)
uses the accepted bounded evidence and explicitly presents the exceptions.

## Recovery, evidence, and handoff

Keep configuration and raw results in an access-controlled folder outside the
checkout. Record source SHA, target/environment reference, timestamp, operation,
native request/run/deployment IDs, observed status and verifier. Retain tokens
only in approved credential caches, never evidence. Public reports use case IDs
and sanitized aggregate outcomes, not account/site/resource identifiers.

Use bounded calls; no blind retries of creates, publish operations, permission
changes or conversation effects after timeout. Inspect authoritative state and
reconcile the original operation first. Rollback means restoring the explicitly
recorded prior agent routing/configuration or removing only individually
identified new fixture resources after approval. It never means touching the
preserved environments or deleting a broad subscription/resource inventory.

Implementation has progressed beyond the original planning checkpoint. The
single current case-by-case POC status, evidence and next action are maintained
in the [core acceptance report](../verification/core-acceptance-report.md).
The verification index links supporting detail and historical evidence; it is
not a second acceptance tracker.

### Historical checkpoint (December 18, 2026; superseded)

The following checkpoint is retained as history only. It predates the
December 20 POC scope and must not be used as current acceptance status;
Primary/Admin is now selected, while long-term memory, persistence across
sign-out/sign-in and K06 Teams/Voice remain deferred.

**Observed, bounded.** An isolated web candidate was deployed beside the
unchanged serving deployment. Against it, the dedicated fixture's native
indexed sources and knowledge base answered selected actual employee web flows,
and selected telemetry windows and one single-row native groundedness
evaluation were stored. These are selected-flow observations, not acceptance of
every case: K01, K02, K03, K04, K05, K07, K08 and K09 are partial (including a
failed web owner-recall check and a failed generic K04 relevance score), K03
having both cited originals opened under the persona that asked. A strict paired
direct-IQ HR component control completed for the committed K01 text (A positive,
B explicit zero); it is a request-level control on the retrieve route, not the
agent/web route. An isolated candidate carrying a code-only opt-in diagnostic
for the recall question is deployed at zero ordinary traffic and has not yet
been exercised. Two selected employee-UI windows (native-memory recall and one
genuine error question) are blocked by the desktop input guard with the user
unavailable, and no question was sent; the error-probe candidate is ready at
zero ordinary traffic and is not live-accepted.

**Still unverified.** Full K01-K09 acceptance, the native evaluation set,
per-request token attribution and the error path, and any reproducible rebuild
from the committed source and infrastructure onto a clean target (the
fixture's SharePoint site, libraries, uploads and permissions were set up
administratively). The primary user is deferred because the tenant's sharing
policy rejected that grant, and it was not changed. Teams, Voice and long-term
memory remain deferred.

The documented Conditional Access support limit remains a standing caveat for
indexed SharePoint in this tenant. No service-side CA failure was observed, and
native application-credential indexer runs completed for the fixture libraries,
but that does not establish CA-enabled support; any new or extended indexed
SharePoint provisioning still needs the compatibility check and no policy is
weakened. Provisioning-client consent/sign-in, native Teams citations and
exact voice delegation remain unresolved. No Phase 1 item is waived.

## Source references

- S1: [SharePoint ACL ingestion and limitations](https://learn.microsoft.com/en-us/azure/search/search-indexer-sharepoint-access-control-lists).
- S2: [Connect Foundry IQ to Agent Service](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/foundry-iq-connect).
- S3: [User delegation](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/user-delegation)
  and [configuration](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-user-delegation).
- S4: [Indexed SharePoint knowledge source](https://learn.microsoft.com/en-us/azure/search/agentic-knowledge-source-how-to-sharepoint-indexed)
  and [Content Understanding enrichment](https://learn.microsoft.com/en-us/azure/search/search-how-to-use-content-understanding-sharepoint).
- S5: [Search pricing models and tiers](https://learn.microsoft.com/en-us/azure/search/search-sku-tier).
- S6: [Search region support](https://learn.microsoft.com/en-us/azure/search/search-region-support).
- S7: [Native Teams publishing](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/publish-copilot).
- S8: [Native voice prompt agent](https://learn.microsoft.com/en-us/azure/foundry/agents/quickstarts/prompt-voice-agent).
- S9: [Agent tracing](https://learn.microsoft.com/en-us/azure/foundry/observability/how-to/trace-agent-setup).
- S10: [Trace data handling](https://learn.microsoft.com/en-us/azure/foundry/observability/concepts/trace-data).
- S11: [Native published-agent limitations](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/publish-copilot-virtual-network#limitations).
- S12: [Serverless ARM contract](https://learn.microsoft.com/en-us/azure/templates/microsoft.search/2026-11-01/searchservices).
