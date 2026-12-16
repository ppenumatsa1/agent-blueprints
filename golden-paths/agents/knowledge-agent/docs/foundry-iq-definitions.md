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

This is not a deployment interface. The cloud operator must first establish a
supported target, explicit authorization, approved resource identities,
site-scoped ingestion grants, compatible model deployments, service roles,
supported regions and quotas. Review actual source and knowledge-base definitions
before any authorized mutation, and reconcile uncertain writes before retrying.
The documented SharePoint ACL indexer excludes Conditional Access-enabled
tenants; the selected target was observed to have enabled policies. Neither
these offline definitions nor application permissions resolve that incompatibility.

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
