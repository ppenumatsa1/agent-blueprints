# Knowledge Agent architecture

This page shows the **selected and implemented topology** of the Knowledge Agent
candidate and which parts of it have evidence. It is not an acceptance result,
a deployment procedure or an authorization to change anything. The
[consolidated core acceptance report](../verification/core-acceptance-report.md)
holds case results; the [delivery plan](delivery-plan.md) is the approved scope.
Primary-user acceptance, Teams, Voice and long-term memory are explicitly
**deferred**, not passed or failed. Employee A/B short-term conversation
continuity, visible history, reset and isolation remain selected. MAF/LangGraph
are not part of this Golden Path.

How to read the diagrams:

- A solid box or arrow is part of the implemented design. Its evidence level is
  in the [status table](#evidence-status-by-path), not implied by the drawing.
- A **dashed orange** box or arrow is experimental, unverified or not passed.
- A **dotted gray** box is preserved but deferred.
- Names, hosts, identifiers and digests are deliberately absent; they stay in
  the access-controlled private handoff.

## 1. Runtime topology

```mermaid
flowchart LR
    Emp["Employee browser<br/>signed-in persona"]
    Entra["Microsoft Entra<br/>single-tenant sign-in"]

    subgraph Web["Web frontend: Entra-authenticated Django on Container Apps"]
        App["Server-side session<br/>actor-bound conversation mapping<br/>no app-identity fallback"]
        Adapter["Native response adapter<br/>exact annotation URL to MCP document URL<br/>decode SourceData JSON once; no retrieval"]
    end

    Graph["Microsoft Graph<br/>delegated file listing"]
    SP[("SharePoint libraries<br/>HR, Finance, Operations")]

    subgraph Foundry["Microsoft Foundry project"]
        Agent["Ordinary Prompt agent<br/>no harness, not hosted<br/>native reasoning and conversations"]
        MCP["Native Foundry IQ MCP tool<br/>knowledge_base_retrieve"]
    end

    subgraph Search["Azure AI Search: Foundry IQ"]
        KB["One knowledge base<br/>extractive output, three sources"]
        HR["HR: searchIndex source<br/>SharePoint-origin index<br/>native permission projection"]
        FO["Finance and Operations: searchIndex<br/>over Content Understanding chunks<br/>native permission projection"]
    end

    PMI["Project managed identity<br/>authenticates the Search hop only"]
    SrcAuth["Employee source authorization<br/>explicit headers tested at direct IQ<br/>web-agent header not observed"]
    Cite["Original-item native citation links<br/>Employee A HR: two exact originals opened<br/>Finance and Operations acceptance incomplete"]
    Tel["Application Insights and Log Analytics<br/>opt-in closed traces, operation logs and metrics<br/>new logs/metrics verified offline only<br/>historical trace export observed"]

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
- The project managed identity authenticating the IQ connection is a **service
  hop**. It is not the employee's source authorization.

## 2. One question turn: who is authorized for what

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
    A->>K: knowledge_base_retrieve through the native MCP tool
    Note over A,K: Project managed identity authenticates the service hop.<br/>The agent's internal employee source header was not observed.
    K-->>A: Retrieved passages (native ACL expected)
    A-->>W: Native answer annotations and MCP documents
    W->>R: Normalize the returned response in memory
    Note over R: Exact annotation URL to outer document URL binding.<br/>Decode the known SourceData JSON wrapper once.<br/>Apply existing original-link policy; no retrieval or URL lookup.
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
HR evidence, not Finance, Operations or general citation acceptance (see the
[report](../verification/core-acceptance-report.md#citation-finding)).

## 3. Ingestion and source authority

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
    ACL["Direct IQ HR prevention sub-check passed<br/>general and web-hop ACL coverage partial"]

    Lib --> Ing --> Idx --> Chunks --> KS --> KB
    CA -.-> Ing
    KB -.-> ACL

    classDef unverified stroke-dasharray: 6 4,stroke:#c2410c,stroke-width:2px
    class CA,ACL unverified
```

Configured ACL fields and component indexing alone do not prove query-time
filtering. Direct IQ employee-header controls observed a bounded HR retrieval
contrast; the separate agent's internal header was not observed. Search-managed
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

## 4. Source, deployment and evidence states

These are different things and must not be conflated.

```mermaid
flowchart LR
    PR["Public PR head<br/>source and docs<br/>draft, unmerged"]
    Cand["Code candidate bdc7546<br/>native response normalization<br/>offline tests"]

    subgraph Rev["Web revisions (private image digests)"]
        Base["Recovery baseline<br/>uncited authenticated web<br/>all traffic weight"]
        Iso["Isolated citation-fix candidate bdc7546<br/>zero ordinary traffic, telemetry off<br/>bounded HR citation verification passed"]
        Obs["Observability source 05bdcfe<br/>closed logs, metrics and numeric usage<br/>offline verified; not yet deployed"]
    end

    Cand -->|"built into"| Iso
    PR -.-> Obs
    PR -.->|"not deployed as such"| Rev

    classDef unverified stroke-dasharray: 6 4,stroke:#c2410c,stroke-width:2px
    class Iso,Obs unverified
```

The baseline serves users; the candidate is exercised only through its isolated
route, with diagnostics on and telemetry and read probe off. This isolates
the web route, not shared model or Search load. Historical pre-fix Operations
turns returned 429, and one overlapped diagnostics; its causal share is unknown.
The later `bdc7546` Operations attempt has **unknown delivery**, not a proven
429: its retained console tail was incomplete. Traffic weights come from the coordinator handoff, not from an
independent revision read here. Health, a green check or a plausible answer
establishes none of the cases.

## 5. Privacy-safe observability boundary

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
lifecycle and privacy canaries. This proves implementation only. The historical
`1492af4` question is the only stored graph/privacy observation recorded here.
The `bdc7546` business candidate intentionally has telemetry **off**. A separate
TEL1 rollout and actual stored trace/log/metric/usage/latency/error/privacy
observations remain necessary; code, configuration and successful flush are
not themselves proof of Azure ingestion.

Resource attributes intentionally identify only the fixed service and
`managed-runtime`, not the source revision, image or user. A future stored
result can therefore be attributed by a verified isolated runtime and closed
exclusive observation window, not by an intrinsic immutable image tag in each
span. Older zero-traffic TEL1 candidates remain separate; overlap must be
reported rather than silently attributed to the new image. Metrics may cover
the whole observed candidate batch and are not reassigned to one request.

## Identity and authorization lanes

| Boundary | Credential | What grants access | Not established |
| --- | --- | --- | --- |
| Browser to web | Entra authorization code, single tenant, server-side session | Validated tenant and object ID bind the actor; only delegated AI scopes accepted | Browser-chosen actors or conversation IDs are rejected, not accepted |
| Web to Graph listing | Signed-in employee's delegated Graph token | Graph enforces the employee's own access to server-configured libraries | Listing is not retrieval authorization or an answer citation |
| Web to Foundry agent | Signed-in employee's delegated AI token on the named-agent endpoint | Native endpoint authorization on the Prompt agent | No app or managed-identity fallback exists; none is permitted |
| Agent to Search through IQ | Project managed identity on the IQ connection | Search service access | This is not the employee's document access |
| Employee source authority | Documented dynamic source-authorization header | Native permission-projected indexes should filter by the caller | Direct IQ controls used distinct actual employee headers and observed a bounded HR prevention contrast; the web agent's internal header was not captured |
| Ingestion | Dedicated app with Search managed-identity federation | Documented native application minimum: `Files.Read.All` plus `Sites.Selected` or `Sites.FullControl.All`; effective site grant and source binding are separate checks | Not the web's employee-delegated `Files.Read.All`. Separate from retrieval; general Conditional Access support is not established |
| Telemetry export | Web managed identity; default off | Closed trace/log/metric projection; fixed resource and dimensions | New operation logs, metrics and usage are offline verified only. Historical `1492af4`: one stored parent/two native children and clean scoped privacy counts. `bdc7546` is TEL0, not new export proof. No remote-service span or numeric-retention requirement is invented |

## Evidence status by path

Evidence kinds: **actual** (signed-in employee on the served or isolated web),
**component** (administrative or direct service check), **synthetic** (offline
tests), **docs** (first-party contracts), **historical** (earlier head).

| Path | Best evidence | Status |
| --- | --- | --- |
| Entra sign-in and delegated listing | Actual on the tracing candidate: A saw HR only; B saw Finance and Operations only. All six expected fixture names matched the approved site, without extras; Operations library-path confinement remains unverified | Observed; this is not retrieval acceptance |
| Delegated agent call and answer | `bdc7546`: A literal K01 returned 3/3 facts; B Finance returned seven monetary checks plus seven continued-row tuples and reconciliation. Earlier pre-fix Operations calls returned 429; the later bdc Operations delivery is unknown | HR and Finance bounded functional checks passed; Operations unverified |
| Original-item native citation links | `bdc7546`: A's K01 rendered two native links, both opened as the exact supporting HR PDFs under A. Finance had four server-accepted native documents, but actual link rendering/opening is unknown | **HR bounded citation sub-check passed**; Finance and Operations remain unverified. A server document count is not a UI-link count |
| Per-employee native ACL | Component: direct IQ with distinct actual employee source headers returned two HR references to A and zero HR activity records/references to B for the same query, with B Finance positive control. Separate actual web HR turns showed two documents for A and whitespace/no visible document material for B before answer filtering; the web empty contract/counts and internal header are unknown | **Bounded direct-IQ HR prevention sub-check passed**; full K05 remains partial, including A-denied and selected context/revocation checks. Primary acceptance is explicitly deferred. Warnings on other sources limit broader claims |
| Conversation continuity, reset, owner isolation | Actual on the frozen earlier candidate: owner seed and marker-free follow-up recalled the marker; a different user's fresh/default conversation and the owner's reset conversation did not return it. Two separate delegated native-client runs returned 404 for cross-user reads of the owner's exact ID. In the later run, B's own follow-up completed, while the foreign-ID follow-up returned an unclassified 4xx with no output | Partial: native same-ID read denial observed in one direction; the follow-up refusal cause and web-session binding remain unverified. The native tests did not use the web session. The initial prior attempt returned upstream 400; no collision is inferred from its late browser display |
| Guardrails | Direct model input filtering and historical benign-answer safety scores observed. A later single operator-agent request returned HTTP 400 `content_filter`/`ContentFiltered`, jailbreak filtered, without generation; mild control completed without an intervention | Bounded serving-agent **input** intervention observed, not employee/web or distinct agent-policy proof. Tool-response interception remains unverified; listed indirect blocking is false |
| Observability | Historical `1492af4` stored graph and scoped privacy counts; new `05bdcfe` real SDK/Azure log and metric envelopes verified offline only | Current candidate storage of logs, metrics, usage, latency and errors remains unverified; bdc TEL0 is not a failed export |
| Teams and Voice | Preserved findings; operator-only Voice turns with empty retrieval | Deferred, not accepted |
