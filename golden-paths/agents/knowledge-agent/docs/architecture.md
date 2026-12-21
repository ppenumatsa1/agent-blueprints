# Knowledge Agent 4+1 architecture

This page organizes the selected Knowledge Agent design using the 4+1
architecture views: logical, process, development, physical and scenario.
It shows the **selected and implemented topology** and which parts have
evidence; it is not an acceptance result, deployment procedure or
authorization to change anything. The
[consolidated core acceptance report](../verification/core-acceptance-report.md)
holds case results; the [delivery plan](delivery-plan.md) is the approved scope.
Daisy, Elvia and Primary/Admin are selected for the current POC. K07 selects
same-valid-session history, return, recall and the web ownership boundary.
Basic reset implementation and historical observations are preserved;
exhaustive reset/revocation and sign-out/sign-in persistence are deferred,
not new POC exit gates. Teams and Voice remain preserved
follow-on work, not passed or failed. MAF/LangGraph are not part of this Golden
Path.

How to read the diagrams:

- A solid box or arrow is part of the implemented design. Its evidence level is
  in the [core acceptance table](../verification/core-acceptance-report.md#result-at-a-glance), not implied by the drawing.
- A **dashed orange** box or arrow is experimental, unverified or not passed.
- A **dotted gray** box is preserved but deferred.
- Real hosts, resource identifiers and image digests are deliberately absent; they stay in
  the access-controlled private handoff.

## 1. Logical view — runtime topology

```mermaid
flowchart LR
    Emp["Employee browser<br/>signed-in persona"]
    Entra["Microsoft Entra<br/>single-tenant sign-in"]

    subgraph Web["Web frontend: Entra-authenticated Django on Container Apps"]
        App["Server-side session<br/>actor-bound conversation mapping<br/>no app-identity fallback"]
        Adapter["Native response adapter<br/>current-turn positive grounding required for links<br/>exact annotation/document binding; no retrieval"]
    end

    Graph["Microsoft Graph<br/>delegated file listing"]
    SP[("SharePoint libraries<br/>HR, Finance, Operations")]

    subgraph Foundry["Microsoft Foundry project"]
        Agent["Ordinary Prompt agent, pinned version 2<br/>no harness, not hosted<br/>native reasoning and conversations"]
        MCP["Native Foundry IQ MCP tool<br/>knowledge_base_retrieve"]
    end

    subgraph Search["Azure AI Search: Foundry IQ"]
        KB["One knowledge base<br/>extractive output, three sources"]
        HR["HR: searchIndex source<br/>SharePoint-origin index<br/>native permission projection"]
        FO["Finance and Operations: searchIndex<br/>over Content Understanding chunks<br/>native permission projection"]
    end

    PMI["Project managed identity<br/>authenticates the Search hop only"]
    SrcAuth["Employee source authorization<br/>service-documented dynamic delegation<br/>direct native nine-cell controls; wire header unobserved"]
    Cite["Original-item native citation links<br/>Daisy HR, Elvia Finance/Operations, Primary mixed originals opened<br/>Finance opens via stored History, live POST unverified"]
    Tel["Application Insights and Log Analytics<br/>isolated candidate opt-in client traces, fixed logs and metrics<br/>14-window stored privacy baseline<br/>window attribution; real error path unverified"]

    subgraph Deferred["Preserved, deferred (K06)"]
        Teams["Native Teams<br/>unpublished"]
        Voice["Managed Voice agent v2<br/>separate agent"]
    end

    Emp -->|"HTTPS"| App
    App <-->|"authorization code"| Entra
    App -->|"delegated employee AI token<br/>named agent endpoint"| Agent
    Agent -->|"native annotations and MCP documents"| Adapter
    Agent --> MCP --> KB
    KB --> HR
    KB --> FO
    PMI --> KB
    SrcAuth -.-> KB
    App -->|"delegated employee Graph token"| Graph --> SP
    Adapter --> Cite
    App -.- Tel

    classDef unverified stroke-dasharray: 6 4,stroke:#c2410c,stroke-width:2px
    classDef deferred stroke-dasharray: 2 4,stroke:#6b7280
    class SrcAuth,Tel unverified
    class Teams,Voice deferred
```

Key properties:

- The web application is only the **frontend**. It authenticates its own
  confidential client to Entra with a client assertion from its dedicated managed
  identity; that authenticates the web client, not the person to Graph or Foundry.
- The agent is an **ordinary Foundry Prompt agent** called through the pinned
  Projects SDK's named-agent endpoint with the signed-in employee's delegated
  token. There is no custom retrieval loop, custom ACL filter, new memory store,
  harness or hosted agent.
- Graph listing is a **separate** delegated path. A source list is not an answer
  citation and is never used to authorize retrieval.
- Instructions require retrieval for corpus facts, including facts from earlier
  answers. The narrow exception is recall of what the same user said earlier in
  the same conversation; it uses native conversation context without retrieval.
  Absent or zero current-turn grounding produces no citation links. A genuine
  current-turn record is necessary, not proof of claim-to-passage correctness.
- The project managed identity authenticating the IQ connection is a **service
  hop**. It is not the employee's source authorization.

## 2. Process view — question and ingestion flows

### Question turn: who is authorized for what

```mermaid
sequenceDiagram
    actor U as Employee
    participant W as Web Django session
    participant A as Foundry Prompt agent
    participant K as IQ knowledge base (Search)
    participant R as Web native response adapter

    U->>W: Question (CSRF-protected POST)
    Note over W: Actor comes from the validated Entra identity.<br/>No actor or conversation ID is accepted from the browser.
    W->>W: Require delegated AI and Graph consent, otherwise stop
    W->>A: Create or reuse the actor's native conversation, then Responses<br/>delegated employee token, pinned agent version
    alt Corpus or other factual question
        A->>K: knowledge_base_retrieve through the native MCP tool
        Note over A,K: Project managed identity authenticates the service hop.<br/>Agent Service documents dynamic employee source authorization.<br/>The downstream header is not observed by this app.
        K-->>A: Native retrieved grounding
    else Recall of this user's own earlier statement
        A->>A: Use the same user's native conversation; no retrieval
    end
    A-->>W: Native answer annotations and MCP documents
    W->>R: Normalize the returned response in memory
    Note over R: Links require positive current-turn grounding.<br/>Exact annotation URL to outer document URL binding;<br/>decode the known SourceData JSON wrapper once.<br/>Apply original-link policy; no retrieval or URL lookup.
    R-->>W: Answer and policy-approved links
    W-->>U: Answer, plus links only if supported
```

Earlier employee HR and Finance answers rendered **zero original-item links**.
A separate direct native HR K01 call showed two Search-path annotations that
matched outer MCP document URLs exactly, with the original SharePoint URI
already present inside each serialized `documents[].content` object, not the
opaque outer `metadata`. The isolated fix reads only the known HR `id`/`content`
and CU `chunk_id`/`chunk` profiles and their original-URI fields. It requires a
titled annotation with a valid span and one agreed policy-approved original
URI; it never guesses from title, ID or ordinal, fetches a document, or changes
authorization. On `bdc7546`, Employee A's literal K01 web answer contained all
three expected facts and two rendered native citations; both opened the exact
supporting HR PDFs under that same employee. This is bounded cross-document
HR evidence, not a general citation acceptance (see the
[report](../verification/core-acceptance-report.md#citation-finding)). On the
selected version-2 candidate, Daisy opened the HR originals, Elvia opened the
Finance originals through her own stored History and both Operations originals
from the live answer, and Primary/Admin opened all three mixed-answer originals.
These observations do not prove every inline marker's passage binding. Finance's
original live POST citation rendering remains unverified; later Operations
rendering does not reconstruct that page.

### Ingestion and source authority

Ingestion is a different identity and operation from retrieval.

```mermaid
flowchart TB
    Lib[("SharePoint libraries<br/>HR, Finance, Operations<br/>item ACLs")]
    Ing["Dedicated ingestion app<br/>Graph application read grants<br/>plus Search managed-identity federation"]
    Idx["Native indexers and Content Understanding<br/>OCR, tables, figure descriptions"]
    Chunks[("Indexes with item URL, page spans<br/>and permission projection<br/>permission fields not retrievable")]
    KS["Knowledge sources<br/>HR, Finance, Operations: searchIndex<br/>SharePoint-origin indexes"]
    KB["Knowledge base"]
    CA["Conditional Access compatibility<br/>documented incompatibility, policy not weakened"]
    ACL["Native nine-cell access controls<br/>separate web observations concordant by effect<br/>no direct wire-header observation"]

    Lib --> Ing --> Idx --> Chunks --> KS --> KB
    CA -.-> Ing
    KB -.-> ACL

    classDef unverified stroke-dasharray: 6 4,stroke:#c2410c,stroke-width:2px
    class CA,ACL unverified
```

Configured ACL fields and component indexing alone do not prove query-time
filtering. Direct IQ controls used each persona's explicit delegated source
header across all nine access cells. The web uses the employee's delegated AI
token and has no app-identity fallback or department filter. Platform-documented
delegation, pre-projection web outputs, matching native controls and authorized
web positives form a documented/concordant composition, not direct proof of the
internal header or web-denial causality. Whitespace MCP outputs remain unknown
contracts, not recognized zero-record or denial envelopes. Search-managed
generated objects are not hand-edited; permission fields are nonretrievable.
The [documented Conditional Access support limit](delivery-plan.md) remains
for indexed SharePoint. It is not evidence of an actual sign-in failure or
the cause of missing citations. The separate source prototype was canceled
before creation.

The delegated web Graph scope `Files.Read.All` authorizes only files the signed-in
employee can access; it is not the ingestion application's tenant-wide
application role of the same name. The native ACL-ingestion recipe documents
Graph application `Files.Read.All` plus either `Sites.FullControl.All` or
`Sites.Selected`. It does not document `Sites.Selected` alone as a replacement
for `Files.Read.All` in this recipe. Assess the actual principal, permission
type and connector contract; the scope's name alone proves neither an access
failure nor a least-privilege violation. Site grants and source binding remain
separate source-owner evidence.

## 3. Development view — code and ownership

| Responsibility | Source |
|---|---|
| Prompt definition and native IQ tool | [`agent.py`](../src/knowledge_agent/agent.py) |
| Django routes and request handling | [`web/urls.py`](../src/knowledge_agent/web/urls.py), [`web/views.py`](../src/knowledge_agent/web/views.py) |
| Entra identity and delegated clients | [`web/identity.py`](../src/knowledge_agent/web/identity.py), [`web/settings.py`](../src/knowledge_agent/web/settings.py) |
| Native question call and document listing | [`web/services.py`](../src/knowledge_agent/web/services.py) |
| Response grounding and original citations | [`web/grounding.py`](../src/knowledge_agent/web/grounding.py) |
| Conversation history | [`web/history.py`](../src/knowledge_agent/web/history.py) |
| Privacy-safe telemetry | [`web/tracing.py`](../src/knowledge_agent/web/tracing.py), [`telemetry.py`](../src/knowledge_agent/telemetry.py) |
| Infrastructure and source fixtures | [`infra/`](../infra/README.md), [`corpus/`](../corpus/README.md) |
| Synthetic tests and acceptance evidence | [`tests/`](../verification/README.md), [`verification/`](../verification/README.md) |

Use the [technical specification](technical-specification.md) for the web
contract, [technology stack](technology-stack.md) for exact dependency
sources and [development guide](development.md) for reproducible commands.

## 4. Physical view — deployment and evidence states

These are different things and must not be conflated.

```mermaid
flowchart LR
    PR["Public PR head<br/>source and docs<br/>open for final review, unmerged"]
    Cand["Committed runtime source 1dc3ef0<br/>own-statement recall exception<br/>current-turn citation guard"]

    subgraph Rev["Web revisions (private image digests)"]
        Base["Recovery baseline<br/>uncited authenticated web<br/>all traffic weight"]
        Iso["Selected isolated candidate<br/>native agent version 2 explicitly pinned<br/>zero ordinary traffic; diagnostics/telemetry on; read probe off"]
        Obs["Earlier isolated candidates preserved<br/>historical observations remain separate"]
    end

    Cand -->|"built into"| Iso
    PR -.->|"not deployed as such"| Rev

    classDef unverified stroke-dasharray: 6 4,stroke:#c2410c,stroke-width:2px
    class Iso,Obs unverified
```

The production baseline remains pinned to native agent version 1 with all
ordinary traffic and diagnostics/export/probe off. The selected isolated
candidate pins version 2 and committed runtime source `1dc3ef0`; later
documentation-only heads do not imply a new image. Existing candidates are
preserved. These are provenance and routing boundaries, not acceptance. The
isolated route separates
the web route, not shared model or Search load. Historical pre-fix Operations
turns returned 429, and one overlapped diagnostics; its causal share is unknown.
The later `bdc7546` Operations attempt has **unknown delivery**, not a proven
429: its retained console tail was incomplete. Traffic weights and image/version pins are recorded in private readback receipts,
not independently discoverable from browser output. Health, a green check or a plausible answer
establishes none of the cases.

## +1. Scenario view — architecture exercised by acceptance

| Scenario family | Architecture boundaries exercised | Acceptance reference |
|---|---|---|
| Authorized HR, Finance and Operations questions | Delegated web identity, native agent endpoint, IQ/Search sources and citation adapter | K01-K03 |
| Mixed-department questions | Same-person source authorization, retrieval, answer projection and original links | K04 |
| Denied source probes | Native retrieval controls, web non-disclosure and source listing | K05; the direct web-to-native authorization cause remains unverified |
| Same-session follow-up, history and isolation | Django actor binding and native conversation/history | K07 |
| Unsupported evidence and safety | Retrieval/grounding validation and native content-safety observation | K08; strict zero-citation assertion remains Failed |
| Privacy-safe telemetry | SDK client spans, fixed logs, aggregate metrics and private export destination | K09; evidence is bounded to the recorded windows |

The [five-column acceptance table](../verification/core-acceptance-report.md#result-at-a-glance)
is the authority for observed outcomes and limitations. A scenario name or
diagram is not evidence that the full case passed.

## Cross-cutting: privacy-safe observability boundary

The default-off switch owns three dedicated native OpenTelemetry providers:
traces, a LoggerProvider with no application/root logging handler, and a
MeterProvider with no resource/system instruments. Existing pinned Azure Monitor
exporters use the web managed identity and existing destination; no new
dependency, resource, role or delegated export token is introduced.

The same closed projection drives the three outputs:

| Signal | Exported shape | Correlation and limit |
| --- | --- | --- |
| Spans | Fixed application question parent and native conversation/response children; timestamps, status, allowlisted SDK error class and validated native input/output token counts | Preserves local trace and parent IDs. No provider/Search server span or remote propagation is claimed |
| Operation logs | Only fixed completed/failed messages and projected fields | Native log context uses that exact sanitized span's trace/span ID, not a console time-window association. No arbitrary log messages or exception bodies are captured |
| Metrics | `knowledge.operation.count`, `knowledge.operation.errors`, `knowledge.operation.duration` (seconds), `knowledge.usage.input_tokens`, `knowledge.usage.output_tokens` | Standard aggregate time series, grouped only by the fixed operation name; not per-request trace metrics. Counts absent from the SDK are absent, never invented as zero |

Only exact nonnegative signed-64-bit integer token counts from native response
spans survive; booleans, negative values, strings, fractions and overflows do
not. Prompts, answers, tool payloads, source/identity/URL/native conversation
values, exceptions, stack traces, trace state and baggage remain excluded.
Export transport failures produce fixed diagnostics and failed results without
provider payloads; batch/exporter shutdown owns all three pipelines.

Real pinned SDK instrumentation and Azure envelope conversion were exercised
offline with transport mocked, including success, denial, transport failure,
lifecycle and privacy canaries. On the selected version-2 candidate, chained
stored reads cover 14 Ask windows and their gaps: 14 question traces, 32 client
spans, 32 correlated fixed completed logs, zero checked privacy flags and no
generative-content rows. The last Ask and its pre/post gaps were read separately
and hash-reconciled to the unchanged 13-Ask seal; metric sets were located for
all 14 asks, including late exports. Those samples are not per-user usage,
server/billing usage or a UI/native trace-ID join. Coverage ends at
21:01:37.310Z on December 20 and is adjacent at millisecond granularity, not
continuous at sub-millisecond resolution. The pre-gap has no returned classic
rows, so identity checks there are vacuous; absence does not prove no
uninstrumented calls or ingestion gaps. Later activity, the real error path
and general retention/access audits are not proven by this baseline.

The following `7ed11ed` result is historical and not the current runtime.
Separate actual storage reads covered the
`7ed11ed` fresh2 Finance window, December 18, 14:55:04.149-14:56:31.767Z:
three linked local spans in one trace and three fixed completed logs, each
joined to its exact trace/span context. The candidate-window aggregate metrics
contain one count per operation; duration sums in seconds are
12.960895615 (question), 1.181598263 (conversation) and 11.469609061 (response),
with native response input/output usage 5,802/743. These are not per-request
usage joins, all backend inference/billing or UI/HTTP end-to-end latency.

At 15:02:45Z, both first-party REST reads returned HTTP 200, no error/warning,
one table each and no partial/truncation indication. From candidate creation
at 14:39:20.963219Z to query time, the six-classic-table union returned 14
records (three spans, three logs, eight metrics), all checked privacy counts
zero; an explicit exact-workspace `AppGenAIContent` count row was all zero.
This is bounded successful-turn storage/privacy proof, not global content,
retention or deletion coverage. No genuine failure occurred or was injected;
the live error path and separate query/ingestion privilege coverage remain
unverified. Historical `1492af4` proof remains separate; bdc TEL0 is not an
export failure. Private queries, responses and verification are hash-recorded.

Resource attributes intentionally identify only the fixed service and
`managed-runtime`, not the source revision, image or user. The stored fresh2
result is therefore attributed by the verified isolated runtime and closed
exclusive observation window, not by an intrinsic immutable image tag in each
span. Older zero-traffic TEL1 candidates remain separate; overlap must be
reported rather than silently attributed to the new image. Metrics may cover
the whole observed candidate batch and are not reassigned to one request.

## Cross-cutting: identity and authorization lanes

| Boundary | Credential | What grants access | Not established |
| --- | --- | --- | --- |
| Browser to web | Entra authorization code, single tenant, server-side session | Validated tenant and object ID bind the actor; only delegated AI scopes accepted | Browser-chosen actors or conversation IDs are rejected, not accepted |
| Web to Graph listing | Signed-in employee's delegated Graph token | Graph enforces the employee's own access to server-configured libraries | Listing is not retrieval authorization or an answer citation |
| Web to Foundry agent | Signed-in employee's delegated AI token on the named-agent endpoint | Native endpoint authorization on the Prompt agent | No app or managed-identity fallback exists; none is permitted |
| Agent to Search through IQ | Project managed identity on the IQ connection | Search service access | This is not the employee's document access |
| Employee source authority | Agent Service's documented dynamic source-authorization header | Native permission-projected indexes filter by the employee source context | Nine direct-native access controls plus documented/concordant web observations; no direct header observation, recognized whitespace-denial contract or department attribution of opaque payloads |
| Ingestion | Dedicated app with Search managed-identity federation | Documented native application minimum: `Files.Read.All` plus `Sites.Selected` or `Sites.FullControl.All`; effective site grant and source binding are separate checks | Not the web's employee-delegated `Files.Read.All`. Separate from retrieval; general Conditional Access support is not established |
| Telemetry export | Web managed identity; default off, enabled on the isolated candidate | Closed trace/log/metric projection; fixed resource and dimensions | Current 14-window client-span/fixed-log/metric privacy baseline; no actor/revision stamp, MCP spans, server usage or general error/access audit proof |

## Cross-cutting: evidence references

The diagrams describe topology, credentials and projection boundaries, not an
acceptance scorecard. Actual UI observations, native component controls,
synthetic checks, documented contracts and historical evidence remain distinct
in the sole
[five-column core acceptance table](../verification/core-acceptance-report.md#result-at-a-glance).
That report retains earlier citation, continuity, guardrail and telemetry
observations and their limits. No diagram, successful transport, content-safety
score or healthy revision establishes owner acceptance or full-case completion.
