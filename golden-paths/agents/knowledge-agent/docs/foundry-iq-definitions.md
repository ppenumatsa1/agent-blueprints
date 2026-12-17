# Foundry IQ offline definitions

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

## Operator workflow

The operator must first establish a supported target, explicit authorization,
approved resource identities, site-scoped ingestion grants, compatible model
deployments, service roles, supported regions and quotas.
The documented SharePoint ACL indexer excludes Conditional Access-enabled
tenants; the selected target was observed to have enabled policies. Neither
these offline definitions nor application permissions resolve that incompatibility.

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

On the supported path only, compile and validate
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
user-context propagation for user callers, but also warns that protected
sources can return unfiltered results without the source token. Do not expose
retrieval until real allowed, denied, missing, expired and cross-user source
context tests verify the exact deployed path. The definitions and offline tests
cannot establish this, ACL synchronization, figure or table extraction,
citations, Teams/voice support, guardrails, or telemetry.

Sources: [indexed SharePoint knowledge source](https://learn.microsoft.com/en-us/azure/search/agentic-knowledge-source-how-to-sharepoint-indexed),
[SharePoint selection and federated connection](https://learn.microsoft.com/en-us/azure/search/search-how-to-index-sharepoint-online),
[Content Understanding](https://learn.microsoft.com/en-us/azure/search/search-how-to-use-content-understanding-sharepoint),
[SharePoint ACL limitations](https://learn.microsoft.com/en-us/azure/search/search-indexer-sharepoint-access-control-lists),
[agent and query authorization](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/foundry-iq-connect),
and [knowledge base API](https://learn.microsoft.com/en-us/rest/api/searchservice/knowledge-bases/create-or-update?view=rest-searchservice-2026-11-01-preview).
