# Foundry IQ definitions and operator

`knowledge_agent.iq` builds request bodies only. It never authenticates, sends a
request, creates resources, proves service support, or authorizes deployment.
The source definition selects one explicit document library, a federated
ingestion application and the Search **system-assigned** identity. Build three
sources and pass their distinct names to `knowledge_base`. The generated payloads
contain private site URLs and identity identifiers: handle them outside source
control, logs and public evidence. `API_VERSION` is the Search preview contract.

The generated source requests Content Understanding `standard` extraction,
native semantic chunking, an embedding deployment, image descriptions, and both
user and group permission ingestion. It does not configure image serving:
Microsoft documents that image serving is unsupported with permission ingestion.
The knowledge base requests low-effort model-planned extractive retrieval.
Search owns generated indexers, skillsets, projections and indexes; do not edit
them as an alternative to configuring the knowledge source.

## Customer-owned native extraction objects

For an explicitly selected, customer-owned SharePoint indexer, the same module
also provides `secured_chunk_index`, `content_understanding_skillset` and
`chunk_index_source`. These are offline request-body builders, not a second
runtime retriever or an automatic deployment path. They target Search
`2026-10-01` or later and use a separate child index, preserving the existing
parent index and indexer's source connection and field mappings.

The Content Understanding skill reads `/document/file_data`, performs semantic
chunking, retains page spans, and feeds only chunk content into the native
embedding skill. Configure `allowSkillsetToReadFileData: true` and default
parsing on the existing indexer. Both embedding and query vectorization use the
explicit `text-embedding-3-small` deployment with 1,536 dimensions and managed
identity. The attached Foundry resource uses `AIServicesByIdentity`. Image
descriptions are off by default. Pass an explicit `image_description` model
from that same resource to configure the native skill's paired `modelName` /
`modelDeployment` settings and image extraction. Verify that model's actual
CU support and resulting figure descriptions; enabling the settings alone
does not establish diagram fidelity. Image serving remains unconfigured.

Every projected chunk inherits user IDs, group IDs, the source path and the
actual `metadata_spo_item_weburi`; permission fields remain nonretrievable.
The source exposes body, title, page spans and the original item URI, never
permission metadata. The parent path is not a verified item URL. These
definitions cover Entra user/group ACLs only: do not use them for SharePoint
site-group grants without the documented site context and group-resolution
configuration. Do not copy these definitions over knowledge-source-generated
objects.

Before any authorized source cutover, inspect actual chunks and source/page
associations and verify native permissions. A terminal indexer success, schema
readback, or administrative elevated query is not employee authorization
evidence. Index statistics can lag query visibility; inspect actual results
instead of treating a transient zero statistic as missing content. Test the
end-user Search, KB, MCP and application routes separately, including denied,
missing, expired and cross-user identities. Native backing-index citation
links are not necessarily original SharePoint URLs.
Native source citations are required; direct original-file URLs are not a
universal platform contract. For this task's K01-K04 acceptance, however,
require usable genuine native links to the exact original SharePoint items;
a KB/MCP fallback alone is insufficient. Distinguish the broader documented
KB/MCP citation contract from this explicit acceptance requirement, and require
evidence for actual SDK annotations rather than promoting arbitrary tool URLs
to citations.
DOCX native item URIs can be Office `Doc.aspx` routes rather than direct
library/file paths. Preserve the actual URI; do not reconstruct one. Observed
DOCX location spans of zero are not page numbers and must not be presented
as page citations. Use `chunk_index_source(..., include_page_spans=False)`
when page spans are unavailable, retaining the native item URI and body.

The bounded `iq_diagnostics` helper can observe an exact MCP TextContent
block's JSON types and counts for fixed configured source fields, without
admitting it as a grounding contract. It can also report bounded protocol
key paths containing only a closed set of protocol/source-field names, types
and array lengths, not scalar values. All unknown member names are redacted,
including identifier-shaped names. Unknown wrappers, truncated observations
and unavailable source joins remain unknown. None of these descriptors proves that a
model's citation marker joins a native source record, passage and item URI.
An actual prompt-agent output exposed a `documents` array with `id`, `content`,
`title`, `url`, `metadata` and `knowledgeSourceIndex` fields instead of the
documented MCP TextContent example. Structural observation alone does not
normalize that adapter shape or establish its source-URI/citation join.
The web adapter separately binds observed `documents` records to their own
body/title/native source URI, not to an invented inline citation marker.
Structural counts and configured title matches are not source-to-claim proof.

### Source URI and reference-ID contract

Microsoft documents `searchIndexParameters.sourceDataFields` as additional
fields for referenced source data. The retrieve REST response returns them in
`references[].sourceData` only when `includeReferences` and
`includeReferenceSourceData` are enabled; source data is off by default. The
knowledge-base MCP endpoint is documented to return only
`result.content[].text` JSON grounding records, with no separate references
array, so it documents no `sourceData` or `citationUrl` field.

`citationUrl` is an authenticated Documents-Get URL into the backing index.
It is not the original SharePoint item URI and needs index-scope read
permission plus native document permissions. In Foundry agent responses, the
documentation says blob sources return the original document URL while search
index sources fall back to the knowledge base MCP endpoint. Therefore an
`url_citation` or provider `url` for a `searchIndex` source must not be
presented as an original-file link.

Reference IDs are response-scoped (`references.id` is not the index document
key; `docKey` is). Learn documents the marker format
`【message_idx:search_idx†source_name】` but no join from `search_idx` to a
`documents[]` record, and does not document the observed `documents[]`
adapter. Link only a configured native URI field returned in the same record,
after approved-host and library checks. Never reconstruct URLs or fabricate
per-marker links.

An actual Finance response through the named agent produced no candidate
source URI: the provider `url` was not an approved SharePoint URL, and neither
the serialized `metadata` nor a `sourceData` object carried a configured URI
string. That observation is limited to those checked locations. It does not
show the field is absent from the index (verified separately), and it does not
establish an adapter capability or limitation elsewhere. Without a native URI,
report native source links as unavailable rather than substituting a link.

An original-file URI is not the only possible native citation. The requirement
is an accurate native source citation. A real `url_citation` annotation on the
response output, whose URL is the configured knowledge base MCP server URL (or
a Search `citationUrl` on the same approved Search host), is a documented
knowledge-base-native citation for a `searchIndex` source. Label it as such,
never as the original file, and accept it only when it is actually present on
the response. A model-written `【message_idx:search_idx†source_name】` marker in
the answer text is not an annotation and does not by itself establish a
retrieved-source join. This section records documented contracts only; it
does not infer an annotation host without an actual response.

### Current URI selection and the adapter boundary

A definition-only readback at 2026-12-17T22:02:34Z confirmed that all three
source and index ETags still matched the controlled-run snapshot. It made no
KB, MCP, model or document-retrieval request.

| Source | Selected original-URI field | Index schema | Explicit child-index projection |
|--------|-----------------------------|--------------|---------------------------------|
| HR | `metadata_spo_item_weburi` | retrievable `Edm.String` | not a child-index projection |
| Finance | `item_url` | retrievable `Edm.String` | `/document/metadata_spo_item_weburi` to `item_url` |
| Operations | `item_url` | retrievable `Edm.String` | `/document/metadata_spo_item_weburi` to `item_url` |

These URI fields are already included in each source's `sourceDataFields`.
Their presence and schema do not prove that the agent adapter forwards their
values. The stored source parameters contain `searchFields`, `searchIndexName`,
`semanticConfigurationName` and `sourceDataFields`, with no stored metadata-format
setting. No source-definition change was needed or made.

The [retrieve contract](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-retrieve)
documents selected source data through REST `references[].sourceData`, with
references and reference source data enabled separately; source data is disabled
by default. Its MCP example instead documents JSON grounding in
`result.content[].text`, without separate `references` or `activity` arrays.
It does not specify the serialization format of the observed Foundry adapter's
`documents[].metadata` string or a marker-to-document join. These REST options
are not evidence of an exposed switch on the named-agent MCP adapter.

A later initialize and `tools/list` request to the configured knowledge-base MCP
endpoint (HTTP 200, no retrieval, model call or source write) advertised one
tool, `knowledge_base_retrieve`. Its input object requires a `query_variants`
array of exactly one string up to 400 characters and sets
`additionalProperties` to false; it advertises no `includeReferences`,
`includeReferenceSourceData` or response-format option and no `outputSchema`,
so the server declares no metadata type. This is the server's tool schema, not
the SDK `MCPTool` configuration, and it does not show that original-file
links are impossible. The sanitized receipt stays private.

The candidate owner reported one actual HR turn with a native Search-host
annotation and two MCP documents whose URLs also used Search. Both document
metadata values failed the bounded JSON-object parser. That is an unrecognized
metadata format, not proof that the original-URI field is absent. The
[Foundry connector documentation](https://learn.microsoft.com/azure/foundry/agents/how-to/foundry-iq-connect)
describes search-index citation fallback to the KB MCP endpoint. An actual
Search citation can therefore be a native citation without being an original
SharePoint link. Neither this fallback nor the current observation establishes
that original-file links are globally unsupported. Until the adapter's source
field serialization and citation association are established, retain that
distinction; do not guess a parser, URL or ordinal join.

### Employee invocation surfaces and delegation

Runtime invocation access and source-document access are separate. The
current web app uses each employee's delegated Foundry token at the named
agent endpoint; its Consumer requirement is a property of that selected
design, not a universal platform requirement.

| Surface | Runtime authorization | Employee source context and status |
| --- | --- | --- |
| Current named endpoint, AzureRbac/Entra | Employee Foundry token and endpoint interaction permission, available through Foundry Agent Consumer. | Documented automatic user-context propagation; actual full allow/deny acceptance remains unverified. Portal build/read permission is not required by this runtime route. |
| Workload caller with explicit employee context | A supported workload principal may hold endpoint interaction permission independently of employees. | Learn documents a native structured input bound to the MCP `x-ms-query-source-authorization` header, carrying each employee's Search token. An OBO flow requests `https://search.azure.com/user_impersonation` and needs that delegated app permission/consent. This is an unselected alternative: no such input/header or OBO registration/consent was configured here. |
| AgentBlueprint endpoint scheme (preview) | Blueprint-audience token and its validation rules, not the current Foundry RBAC scheme. | Separate delegated Search consent path; not configured or observed. |
| Legacy published Agent Application | Application `applications/invoke/action`, not Consumer's endpoint interaction permission. | Separate application identity/publication path, not used here. |
| Teams/Microsoft 365 channel | Channel-specific BotServiceRbac/BotServiceTenant publishing flow. | Source-user propagation unverified for this combination; native published-agent citation limitation remains documented. |

Microsoft's [IQ per-request header guidance](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/foundry-iq-connect#optional-enforce-permissions-with-per-request-headers)
explicitly supports both automatic user-context propagation and the workload/
employee-token separation above. The latter is not app-only source authority:
the source token must represent the employee being served, not the runtime
application. Bind it through the documented native header mechanism, never
model prompts, model-generated arguments or logs. The IQ connection page says
permission-enabled sources return unfiltered results without the token. The
[retrieve permission guidance](https://learn.microsoft.com/en-us/azure/search/agentic-retrieval-how-to-retrieve#enforce-permissions-at-query-time-preview)
instead says omission retains only public `all` grants. These first-party
statements conflict; an operator's empty no-context result cannot settle the
contract or establish missing-context denial. Neither is permission to omit
the employee's source context.
Endpoint access or a Consumer role never proves effective document ACLs.

The portal's build-role guard is a developer-surface observation, not runtime
denial or proof that all employees need authoring roles. Do not broaden
employee roles to pass it. None of these documented alternatives selects an
auth-scheme change, grants access, adds a demo prerequisite or authorizes a
runtime call. The current delegated employee named-endpoint design remains
unchanged.

Under the current design the Agent Service derives the source-user context
from the incoming employee's Foundry token, so each employee needs endpoint
interaction access (Consumer) and the application must forward that user's
token unchanged. This is a property of the current design, not a universal
requirement: Learn also documents supplying the employee's Search token
explicitly, as in the last table row. In every design, the source-user token
must represent the employee being served. An app-only or intermediary token
carries no user context. Two first-party pages disagree on omission: the
Foundry IQ connection page says permission-enabled sources return results
unfiltered without the token, while the knowledge-base retrieve page and the
query-time enforcement page say an omitted `x-ms-query-source-authorization`
retains only public `all` grants (ACL-protected content is not returned).
Observed on this target: a direct knowledge-base retrieve (GA `2026-10-01`,
minimal effort, activity enabled) with the operator's Search bearer token and
no source header returned HTTP 200, zero references, and one `searchIndex`
activity entry per source (HR, Finance, Operations) with count 0 and no error.
The same request with the operator's own delegated user token as the source
header returned the same shape. So omission and a valid user with no matching
grant both produced filtered zero, not an error and not unfiltered content;
this follows the retrieve and enforcement pages, not the connection page.
Neither behavior is a denial mechanism: never omit the
source-user token and never use the application's own identity as the source
employee. Agent-scope Consumer grants cover only that endpoint; project scope
covers every agent endpoint in the project. Endpoint access, including any
Consumer role, does not prove ACL enforcement, which still needs actual allow
and deny turns.

The selected dynamic-header pattern forwards only the signed-in employee's
Foundry token (`https://ai.azure.com/.default`). Agent Service derives the
source-user context; the app acquires no Search token and configures no
structured input/header or extra Search scope for this pattern. The actual
service-generated header has not been observed. The explicit OBO alternative
above has different consent/configuration requirements and remains unselected.

### Observing one allowed/denied pair

The deployed web application sends only the signed-in employee's Foundry token
(`https://ai.azure.com/.default`) to the named endpoint. It acquires no Search
token and sets no structured input, so it relies on the Agent Service deriving
the Search source-user token from that user context. Nothing the application
receives shows that header, and a read-only check found no diagnostic settings on
the Search service and no Application Insights records for the turn window, so
filtering can only be inferred from what the agent's own MCP call returned.
The named-agent adapter returns `documents[]` (id, content, title, url,
metadata, `knowledgeSourceIndex`) with no activity array, so per-source
retrieval counts are not available from it; attribution rests on counting
records by `knowledgeSourceIndex` and by exact approved filename.

A comparison is valid only on one revision with the knowledge-base definition,
the three source definitions and indexes unchanged, which is checked by a
read-only ETag snapshot before the first and after the last turn. Each turn
uses a fresh conversation. One serialized sequence is the smallest useful
capture: employee A, whom the source ACL allows, and employee B, whom
SharePoint independently denies, ask the identical HR question; B then asks a
Finance and an Operations question as positive controls and repeats the HR
question. The read-only evidence per turn is the application's
`native_grounding` console event (`completed_calls`, `record_count`) and the
per-source counts. Expect, for A, `completed_calls` of at least 1 and HR
records above 0; for B on HR, `completed_calls` of at least 1, valid tool
arguments, no embedded error and zero HR-attributed records, both times; and
for B on Finance and Operations, records attributed to those sources. A turn
without an MCP call, an error, a consent request or a generic unavailable page
is inconclusive, not a denial. Without a page correlation identifier, the
event is tied to a turn only by non-overlapping time windows containing
exactly one event. Retrieved tool arguments are not retained, so a differently
planned query cannot be fully excluded, which is why the HR turn is repeated.
None of this reads ACL values or shows the header.

An earlier pair does not meet this bar. Its HR allow turn used a two-source
knowledge base, its HR deny turn followed the Operations attachment, and the
deny turn's two completed MCP calls retained only a length of one and no parsed
root; the exact characters were not retained, so "whitespace" is an
interpretation for that pair. Its allow turn has only a unique length/time/
revision match, not a direct DOM or native-ID association. It is retained as a
historical observation only.

#### Controlled comparison on one isolated revision (2026-12-17)

A zero-traffic candidate with the bounded diagnostic on observed the actual
employee turns. The knowledge base, the three source definitions, their indexes
and document counts (2, 4, 16) had identical ETags and digests in read-only
snapshots taken before the first and after the last turn. Each turn used a fresh
conversation and the persona banner was checked before and after. The turn
could be tied to its native diagnostic event only by a non-overlapping time
window containing exactly one event; the page showed no request identifier.

| Turn | Employee | Question | Native MCP call result | Rendered |
|------|----------|----------|------------------------|----------|
| T1 | A (HR-authorized) | HR security education | 1 completed call, 2 `documents` records | answer with 7 of 7 selected HR facts, no native links |
| T2 | B (not HR-authorized) | identical question | 2 completed calls, each output exactly one whitespace character, valid arguments, no error | fixed "couldn't find accessible information" text, no HR marker |
| T3 | B | Finance | 1 completed call, 4 `documents` records | answer with 11 of 11 selected Finance facts, no native links |
| T4 | B | Operations | HTTP 429 `rate_limited` at `responses_create`; no MCP summary returned | generic unavailable message |
| T5 | B | identical HR question again | not run | not run |

What this does and does not establish:

- Observed at the agent's MCP output boundary: for the same question and
  unchanged knowledge-base state, A received HR records and B's two outputs
  contained only one whitespace character each. B separately received records
  for Finance. The observer does not classify whitespace as a native empty
  result (`parsed_contract` stays `unknown`); these observations do not expose
  the delegated token or an ACL decision.
- That single whitespace character matches what a user context without
  matching grants gets elsewhere, as an observational calibration only. The
  operator's direct knowledge-base retrieve (GA `2026-10-01`, minimal effort,
  three sources forced, with no source header or with the operator's own user
  token as the source header) for the same question
  returned HTTP 200, zero references, a count of 0 from each of the three
  sources and no activity error, with a retrieve text of two non-whitespace
  characters. The operator's call through the named agent returned exactly one
  line feed per MCP call on two separate occasions. So the adapter output for a
  no-record result differs in form from the retrieve text, and one whitespace
  character is what the adapter produced for a no-grant operator. This is not
  a documented contract, the operator is not employee B, and it does not
  retroactively make B's output a recognized native empty result; it only
  makes a hidden error less likely.
- Not established: why the records were withheld (no Search-side log and no
  observable header), a native 403, repetition of the denial (T5 not run), a
  positive Operations control for B (T4 was throttled), or any native citation.
- `knowledgeSourceIndex` was 0 for every record in T1 (HR) and T3 (Finance), and
  title groups all fell into `other`, so neither classifies a source. HR
  absence from the observed output rests on the whitespace-only result, not
  on an index or title count.
- T4's HTTP 429 cannot be attributed to the deployment limits from these
  metrics. At the time, `knowledge-answer` had capacity 10 (10 requests and 10,000 tokens
  per minute), but account metrics for the run show at most 3 requests and
  7,377 tokens in any minute for it, and 2 requests and about 1,200 tokens in
  the minute of the 429, which recorded exactly one deployment-level 429, two
  non-streaming and one streaming 408 timeouts in the neighbouring minutes, and
  success rate 100 percent for the deployment's rate-limit key. The seven
  requests seen in the minute after T3 were embedding requests that returned
  200, not throttled retries. Short-window limits, a stuck request still
  holding capacity, or a service-side limit cannot be excluded or shown. A
  read-only operator call to the named agent overlapped the T4 window, so the
  evidence run itself may have contributed; that cannot be separated. Quota
  headroom for the model in the region is 10 of 1,000. Raising capacity is the
  documented remedy for 429 but is not shown to be needed; rerunning T4 alone
  with no concurrent caller is the evidence-first step.
- Capacity override, applied once at 2026-12-17T21:24:28Z under explicit
  approval: the existing `knowledge-answer` deployment was updated in place from
  capacity 10 to 50 (GlobalStandard, pay-per-token, no reserved commitment),
  which changed its rate limits from 10 requests and 10,000 tokens per minute to
  50 and 50,000. The readback was Succeeded with the model (`gpt-6-luna`
  `2026-09-22`), SKU name, content filter policy (`Microsoft.DefaultV2`),
  version upgrade option, capabilities and region unchanged, and the embedding
  deployment untouched. It is not shown that 50 is the minimum needed. A clean
  Operations retake at capacity 50 returned HTTP 429 again, so the override did
  not remove it. To keep a redeployment from reverting
  it, the `knowledge-answer` entry of the `modelDeployments` parameter of
  `infra/foundation.bicep` must carry `capacity: 50`; that parameter payload is
  owned by the provisioning path and was not edited here.
- An existing evidence surface, with no new logging resource: a policy-set
  diagnostic setting on the Foundry account (`setByPolicy-MCAPSGovernance`, all
  logs) already sends `RequestResponse` and `AzureOpenAIRequestUsage` records to
  a Log Analytics workspace that the operator can read. The Search service has
  no diagnostic settings, so its request logs are not available to establish
  knowledge-base retrieval or user filtering. The Foundry records carry status, duration, sizes and the calling
  object identifier but no error text, so they classify a failure without
  showing its cause. They show: both Operations turns (capacity 10 and 50)
  ended in the same signature, a successful first model call and its retrieval
  followed by a non-streaming response call of 6,706 bytes that returned HTTP
  429 with a 216-byte body, while the Finance turn's second call (and the
  operator's HR call) was a streaming call that returned 200. The 429 followed a
  window of model calls lasting 27 to 122 seconds, including 408 timeouts, in
  the first case and a first call of 1.4 seconds in the second, so slow-model
  load does not explain both. The earlier
  HTTP 400 turn was a different, 1.8-second failure with a 2,040-byte body at
  21:23:17Z. The associated SDK event was at 21:23:16.948Z, before the
  21:24:28Z capacity change; the later browser observation was not the SDK
  completion time.
- The pre- and post-R1 snapshots (21:25:35Z and 21:31:58Z) match. The pinned
  agent and the KB query model both use `knowledge-answer` (50 requests and
  50,000 tokens per 60 seconds at R1). `knowledge-embedding` remained at 10
  requests per 10 seconds and 10,000 tokens per 60 seconds. In the bounded
  R1 window (21:27:12Z to 21:31:13Z), account-level Monitor metrics, split by
  deployment and operation, recorded one answer-model 200, one answer-model
  429, and six embedding 200s. The app's missing MCP summary does not prove
  no internal retrieval ran. Search throttling, latency and query-rate
  metrics returned no samples for that window, not zero values. These
  aggregates do not measure per-request admission estimates, short-window
  counters, or backend capacity. The 429 cause remains unknown; the next
  evidence needed is the sanitized upstream error code/type and, if present,
  retry timing and the service request ID for correlation. No further
  capacity change or retry was performed.

### Authenticated caller at the Foundry boundary

A bounded read of the retained T1/T2/T3/T4/R1 windows classified only
`parse_json(properties_s).callerObjectId`, using existing verified employee,
operator and resource-identity receipts in memory. Microsoft's
[diagnostic logging contract](https://learn.microsoft.com/azure/foundry/how-to/diagnostic-logging#per-request-token-usage-in-diagnostic-logs)
defines this field as the authenticated Entra user, managed identity or service
principal, where available. It can be empty, and a diagnostic record is not a
guaranteed unique request.

| Window | Expected employee, `create_response` | Search managed identity, `create-response` | Operator, `create_response` |
|--------|--------------------------------------|--------------------------------------------|-----------------------------|
| T1 | 1 (200) | 1 (200) | 0 |
| T2 | 1 (200) | 2 (200) | 0 |
| T3 | 1 (200) | 1 (200) | 0 |
| T4 | 1 (429) | 2 (200), 2 (408) | 1 (200), 1 (408) |
| R1 | 1 (429) | 1 (200) | 0 |

Of 59 diagnostic records, 16 populated this field: five matched the expected
employee, nine matched the Search managed identity, and two matched the operator.
The remaining 43 records, including usage records and embedding calls, had no
populated caller field. No record matched the other employee, Foundry account
identity or project identity. These are counts within the selected account and
windows, not proof of no other traffic. The Search identity matched two existing
independent receipts; it must not be relabeled as the project identity.

This supports the expected employee authenticating at the outer Foundry
`create_response` logging boundary, separately from Search's model calls under
its managed identity. Association remains by time window, not a joined request
identifier. Neither identity proves which source-user token reached Search or
why Search withheld records. Native employee ACL enforcement remains
inconclusive. Only closed classifications and counts were retained; no caller
identifiers, IP addresses, claims, content or full log records were emitted.

## Operator workflow

The operator must first establish a supported target, explicit authorization,
approved resource identities, site-scoped ingestion grants, compatible model
deployments, service roles, supported regions and quotas.
The documented SharePoint ACL indexer excludes Conditional Access-enabled
tenants; the selected target was observed to have enabled policies. Application
credentials are supported for ingestion, but do not establish support for this
otherwise excluded target. No service-side CA failure has been observed.

### Application credentials are separate from user delegation

The documented secretless path uses a dedicated ingestion app with the required
application permissions and a federated credential trusting the Search managed
identity. The connection string's `ApplicationId` is the ingestion app's client
ID; `FederatedCredentialApplicationId` is the Search identity's client ID, not
its principal ID or the federation credential object's ID.

For document-library ACL ingestion, Microsoft lists Graph application
`Files.Read.All` plus `Sites.FullControl.All` or `Sites.Selected`. The selected
site must additionally grant the app access when using `Sites.Selected`.
SharePoint site-group support also needs the documented SharePoint application
permission and federation. These permissions need applicable administrator
consent. `Sites.Selected` must not be represented as restricting a separately
granted tenant-wide `Files.Read.All` permission. Obtain explicit authorization
for the actual grants; do not silently reuse the provisioning app or create
tenant-wide access to perform a diagnostic.

These are ingestion credentials only. They are never a signed-in user's
retrieval authority, a substitute for source tokens, or a CA-policy exemption.
The operator does not grant consent, configure federation, weaken policies, or
provide an unsupported-target bypass.

### Evidence from the selected target

| Layer | Actual observation | What it does not prove |
| --- | --- | --- |
| Documentation | Microsoft excludes CA-enabled tenants from the SharePoint indexer and ACL ingestion. | A service-side request failure in this tenant. |
| Tenant preflight | Enabled CA policies were read; an actual `--stage hr --apply` run stopped locally before Search submission. | An application-credential or native indexer test. |
| Independent foundation | Account/project, embedding, Search, telemetry, scoped RBAC and native IQ MI connection deployed; a live embedding returned 1,536 finite values. | Ingestion, CU extraction, KB synchronization or user ACL enforcement. |
| Native prompt agent | Native prompt versions and an available chat deployment were created and read back; browser requests have returned answers. | Answers alone do not prove source-user propagation, grounding, citations, guardrails or channel compatibility. |
| HR diagnostic ingestion | A native application-credential indexer run processed two documents without item errors. Administrative reads observed both items and original item URIs; sampled handbook windows were independently compared. The benefits body was not compared. The source now selects body fields. | This does not establish a supported CA-enabled deployment or successful employee allow/deny and native citation behavior. |
| Finance native Content Understanding | The existing Finance indexer ran with native CU and embedding skills, preserving ACL mappings. Administrative queries returned four nonempty chunks across two raster PDFs, correct original item URIs and page spans. A native text-vector query returned results; a no-user direct index query returned none. | These are component observations, not an employee ACL pass, corpus-completeness certification, KB/MCP grounding or citation proof. |
| Operations native Content Understanding | A changed native CU run with image descriptions processed two DOCX documents without item errors. Administrative queries returned 16 nonempty chunks across two distinct parents, all four previously absent diagram labels, and native Office item URIs. Native permission projections remained enabled; a no-user direct index query returned none and a text-vector query returned results. The source was created and is now attached to the existing KB alongside HR and Finance. | Label presence does not establish diagram-edge fidelity. DOCX page spans were zero, and exact Graph item-URL comparison was unavailable. Native employee grounding, citations and ACL acceptance remain unverified. |

The first Operations KB append returned 400 without changing the existing
definition; the exact cause was not established.
Reconciliation retained the existing preview API contract and
documented `Prefer` header; the accepted append returned 200. Separate GA and
preview GETs agreed on the accepted ETag and three source references. The GA
definition matched the original intended append; preview readback added only
nullable image/freshness defaults. HR/Finance references and the Operations
index stayed unchanged during attachment. This is definition reconciliation,
not an employee retrieval or citation pass.

For the supported target, keep an external JSON object with `tenant_id`,
`subscription_id`, `resource_group`, `foundry_account`, `search_service`,
`site_url`, `libraries` keyed by `hr`, `finance`, `operations`, `ingestion_app_id`,
`search_system_identity_client_id`, and `embedding_model`,
`image_description_model`, `retrieval_model` objects with `deployment` and
`name`. Federate the Search identity to the ingestion app and verify its
least-privilege site grants. The code doesn't provision or discover those
credentials and doesn't provide a secret-based fallback.

Run `python -m knowledge_agent.iq_operator --config <private-json> --stage <stage>`
from the installed project for a read-only precheck. Stages are `hr`, `finance`,
`operations`, and `knowledge-base`. Add `--apply` only for an explicitly
authorized create on the verified dedicated, tagged, Entra-only foundation. It
uses the native Search REST API with `If-None-Match: *`, no write retries, and
redacted receipts. After each create, read back authoritative settings; a
conflict or uncertain response requires reconciliation, not resubmission. The
knowledge-base stage additionally requires successful source synchronization.
Verify actual CU-generated chunks, tables, figure descriptions and permissions;
a source status isn't proof of any of these.

For a separately authorized independent connection deployment, compile and validate
[`infra/iq-connection.bicep`](../infra/iq-connection.bicep) against the dedicated
project and Search service before provisioning the connection. The module
assigns the project's identity **Search Index Data Reader**, not elevated read
or write access. It does not configure the Search identity's outbound grants for
CU, embeddings, or query planning. The pinned project-connection API uses
`RemoteTool` / `ProjectManagedIdentity`; Bicep may report BCP081 (missing local
type metadata). A compile is not ARM validation.

Once connection and invocation scope are independently verified, use
`AIProjectClient.agents.create_version` with `knowledge_agent.agent.definition`,
the exact deployed model, `knowledge-agent-kb`, and `knowledge-agent-iq`.
Create only inside the isolated test project with a verified effective
invocation boundary; do not expose the version through channels yet.

The native agent's project connection authenticates the Search service call;
it is not proof of end-user source authorization. Microsoft documents dynamic
user-context propagation for user callers, but first-party pages conflict on
omitted-token results (unfiltered versus public-only grants). Do not expose
retrieval until real allowed, denied, missing, expired and cross-user source
context tests verify the exact deployed path. The definitions and offline tests
cannot establish this, ACL synchronization, figure or table extraction,
citations, Teams/voice support, guardrails, or telemetry.

## Ingestion and ACL evidence matrix

These are distinct evidence classes. Administrative reads with the operator's
elevated-read header establish indexed content, not employee access. A direct
SharePoint denial establishes one source ACL observation, not Search filtering.
Actual Foundry IQ source-user filtering remains unverified.

| Evidence | HR | Finance | Operations |
| --- | --- | --- | --- |
| Index/projection | Direct SharePoint index, two documents. | Native CU child index, four chunks/two parents. | Native CU child index with figure descriptions, sixteen chunks/two parents. |
| Administrative body proof | Handbook: 15,673 indexed characters and 76 sampled source windows matched from pages 3, 6 and 11 only; the original PDF hash separately matched the corpus manifest, not a plaintext-body hash. Benefits: fixture hash matched the manifest; all 521 embedded-text words matched the indexed body in page order and all 50 sampled page windows matched. The 629-word indexed body contains an additional 108-word block between page-3 and page-4 text, of unclassified origin; image text was not compared. Item URI matched the expected SharePoint host/library/file. Neither comparison proves complete indexed-document equality. | Both raster PDFs have inspected chunks, original item URIs and valid page spans; fixture hashes were checked separately. | Both DOCX parents have chunks and inspected diagram labels; procedure paragraph order was corroborated. Diagram-edge fidelity remains unverified. Zero DOCX page spans are not page citations; Office item URIs were not exactly compared with Graph. |
| Read-only ACL aggregate, owner receipt independently inspected | Permission filtering enabled; `UserIds`/`GroupIds` filterable, both populated on two of two documents. | Same settings; both collections populated on four of four chunks. | Same settings; both collections populated on sixteen of sixteen chunks. |
| No user context | Direct-index query returned zero results; native KB read returned zero references. | Direct-index query returned zero; elevated text-vector query returned results. | Direct-index query returned zero; elevated text-vector query returned results. |
| Direct SharePoint denial | Employee B's exact handbook-item request was denied. | Not exercised. | Not exercised. |
| Bounded employee answer | Historical Employee A HR369 matched eight source claims/one shaped marker/zero rendered links; Employee B's separate historical neutral answer was not a native deny result. Neither is fresh recovery HR acceptance. | Fresh recovery Employee B Finance390 matched original-source facts/two shaped markers/zero rendered links. Native binding remains unverified. | Not exercised. |
| Foundry IQ employee-context filtering | Unverified. | Unverified. | Unverified. |

Handbook windows covered pages3/6/11 only, not the other eight PDF pages. Its
indexed normalized-text hash was not compared with a source-text hash. For
Benefits, source embedded text was present in page order with one extra
108-word indexed block between pages3 and4; the block's origin and image text
were not established. These bounded comparisons and fixture hashes do not
establish whole-body equality.
Populated ACL collections do not establish that the expected employees or
groups are in them; non-retrievable values were not read. A neutral answer and
direct source denial are not an observed native403 or empty filtered MCP
result. Model-text markers are not SDK annotations or a source-to-claim join.
Acceptance still needs the actual allowed/denied employee path on the same
source, retrieved native evidence and verified source-token propagation.
No new cloud query or permission change is authorized by this matrix.

Sources: [indexed SharePoint knowledge source](https://learn.microsoft.com/en-us/azure/search/agentic-knowledge-source-how-to-sharepoint-indexed),
[SharePoint selection and federated connection](https://learn.microsoft.com/en-us/azure/search/search-how-to-index-sharepoint-online),
[Content Understanding](https://learn.microsoft.com/en-us/azure/search/search-how-to-use-content-understanding-sharepoint),
[SharePoint ACL limitations](https://learn.microsoft.com/en-us/azure/search/search-indexer-sharepoint-access-control-lists),
[agent and query authorization](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/foundry-iq-connect),
and [knowledge base API](https://learn.microsoft.com/en-us/rest/api/searchservice/knowledge-bases/create-or-update?view=rest-searchservice-2026-11-01-preview).
