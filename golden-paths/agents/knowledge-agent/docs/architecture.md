# Knowledge Agent architecture

This page shows the **selected and implemented topology** of the Knowledge Agent
candidate and which parts of it have evidence. It is not an acceptance result,
a deployment procedure or an authorization to change anything. The
[consolidated core acceptance report](../verification/core-acceptance-report.md)
holds case results; the [delivery plan](delivery-plan.md) is the approved scope.
Teams and Voice are preserved and **deferred** (K06), and MAF/LangGraph are not
part of this Golden Path.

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
    Cite["Original-item native citation links<br/>isolated fix; employee result unverified"]
    Tel["Application Insights and Log Analytics<br/>SDK trace export default off<br/>isolated candidate experiment enabled<br/>one question export observed"]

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
    Adapter -.-> Cite
    App -.- Tel

    classDef unverified stroke-dasharray: 6 4,stroke:#c2410c,stroke-width:2px
    classDef deferred stroke-dasharray: 2 4,stroke:#6b7280
    class SrcAuth,Cite,Tel unverified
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
authorization. Actual link rendering and same-persona opening on this candidate
are unverified (see the [report](../verification/core-acceptance-report.md#citation-finding)).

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

## 4. Source, deployment and evidence states

These are different things and must not be conflated.

```mermaid
flowchart LR
    PR["Public PR head<br/>source and docs<br/>draft, unmerged"]
    Cand["Code candidate bdc7546<br/>native response normalization<br/>offline tests"]

    subgraph Rev["Web revisions (private image digests)"]
        Base["Recovery baseline<br/>uncited authenticated web<br/>all traffic weight"]
        Iso["Isolated citation-fix candidate<br/>zero ordinary traffic<br/>employee verification pending"]
    end

    Cand -->|"built into"| Iso
    PR -.->|"not deployed as such"| Rev

    classDef unverified stroke-dasharray: 6 4,stroke:#c2410c,stroke-width:2px
    class Iso unverified
```

The baseline serves users; the candidate is exercised only through its isolated
route, with diagnostics on and telemetry and read probe off. This isolates
the web route, not shared model or Search load: operator diagnostic traffic
overlapped the earlier T3 and T4 turns. Configuration was controlled, but the
concurrent traffic may have contributed to T4's 429; its causal share is
unknown. Traffic weights come from the coordinator handoff, not from an
independent revision read here. Health, a green check or a plausible answer
establishes none of the cases.

## Identity and authorization lanes

| Boundary | Credential | What grants access | Not established |
| --- | --- | --- | --- |
| Browser to web | Entra authorization code, single tenant, server-side session | Validated tenant and object ID bind the actor; only delegated AI scopes accepted | Browser-chosen actors or conversation IDs are rejected, not accepted |
| Web to Graph listing | Signed-in employee's delegated Graph token | Graph enforces the employee's own access to server-configured libraries | Listing is not retrieval authorization or an answer citation |
| Web to Foundry agent | Signed-in employee's delegated AI token on the named-agent endpoint | Native endpoint authorization on the Prompt agent | No app or managed-identity fallback exists; none is permitted |
| Agent to Search through IQ | Project managed identity on the IQ connection | Search service access | This is not the employee's document access |
| Employee source authority | Documented dynamic source-authorization header | Native permission-projected indexes should filter by the caller | Direct IQ controls used distinct actual employee headers and observed a bounded HR prevention contrast; the web agent's internal header was not captured |
| Ingestion | Dedicated app with Search managed-identity federation | Application read grants to build the indexes: `Files.Read.All` plus `Sites.Selected` with an explicit site grant. `Sites.Selected` does not narrow the separately granted tenant-wide `Files.Read.All` | Separate from retrieval; general Conditional Access support is not established |
| Telemetry export | Web managed identity; default off outside the isolated candidate experiment | Fixed metadata projection only | Owner-reported candidate is healthy with telemetry enabled and zero ordinary traffic; one actual question stored a fixed application parent and two native SDK children, passed five classic-table privacy counts and read zero rows in the content table (separate count-only read). K09 stays partial as the full selected case: application to native SDK only (no remote-service span claimed), one question, per-surface attribution beyond web and retention and access-separation assertions not all observed. Original-bounded web-path privacy coverage is positive |

## Evidence status by path

Evidence kinds: **actual** (signed-in employee on the served or isolated web),
**component** (administrative or direct service check), **synthetic** (offline
tests), **docs** (first-party contracts), **historical** (earlier head).

| Path | Best evidence | Status |
| --- | --- | --- |
| Entra sign-in and delegated listing | Actual on the tracing candidate: A saw HR only; B saw Finance and Operations only. All six expected fixture names matched the approved site, without extras; Operations library-path confinement remains unverified | Observed; this is not retrieval acceptance |
| Delegated agent call and answer | Actual: Employee A HR (7/7) and Employee B Finance (11/11) answers contained all selected facts on the isolated candidate; both the original Operations turn and a separate recovery check returned unavailable after upstream 429. The recovery window had no reported operator/judge overlap; the original window did | Functional only; Operations unverified; rate-limit cause unknown |
| Original-item native citation links | Earlier web: zero rendered original anchors. Direct native K01: annotations exactly matched the two outer MCP URLs; two inner serialized `content` objects carried approved-host original URIs. Offline: exact HR binding against both observed records; configured CU profile covered synthetically | **Not yet accepted**; the fix is isolated, not an actual employee link or same-persona open result |
| Per-employee native ACL | Component: direct IQ with distinct actual employee source headers returned two HR references to A and zero HR activity records/references to B for the same query, with B Finance positive control. Separate actual web HR turns showed two documents for A and whitespace/no visible document material for B before answer filtering; the web empty contract/counts and internal header are unknown | **Bounded direct-IQ HR prevention sub-check passed**; full K05 remains partial, including primary/A-denied matrix and selected context/revocation checks. Warnings on other sources limit broader claims |
| Conversation continuity, reset, owner isolation | Actual on the frozen earlier candidate: owner seed and marker-free follow-up recalled the marker; a different user's fresh/default conversation and the owner's reset conversation did not return it. Two separate delegated native-client runs returned 404 for cross-user reads of the owner's exact ID. In the later run, B's own follow-up completed, while the foreign-ID follow-up returned an unclassified 4xx with no output | Partial: native same-ID read denial observed in one direction; the follow-up refusal cause and web-session binding remain unverified. The native tests did not use the web session. The initial prior attempt returned upstream 400; no collision is inferred from its late browser display |
| Guardrails | Actual direct-model input: HTTP 400 `content_filter` on `prompt`. Two actual benign employee answers scored 0 on all four native safety evaluators. Indirect-attack post-tool-call detection enabled but blocking false in listed policy | Bounded direct-model intervention and output scoring observed; serving-agent and tool-response intervention unverified |
| Trace export | Synthetic helper tests; component: owner-reported exact-source isolated candidate healthy (204), telemetry on, read probe off, existing managed identity and Entra-authenticated destination. One actual question stored a fixed application parent and two native SDK children (same trace, exact parent IDs) and passed five classic-table privacy counts; the content table read zero rows in a separate count-only workspace read (the component query returned HTTP 400). Application to native SDK only; no remote Search or model-service span is claimed | Partial as the full selected case (one web question; per-surface attribution beyond web and retention and access separation not all observed); original-bounded web-path privacy coverage positive |
| Teams and Voice | Preserved findings; operator-only Voice turns with empty retrieval | Deferred, not accepted |
