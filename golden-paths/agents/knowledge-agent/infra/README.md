# Foundation IaC — not a deployed or complete application

`foundation.bicep` defines an isolated Foundry account/project, two explicitly
versioned model deployments, **Search Serverless only**, and Entra-only
Application Insights/Log Analytics resources. No existing environment is
referenced, no public API key is enabled, and no default region, model version,
SKU substitution, or upgrade is selected.

The Search provider contract is
[`2026-11-01`](https://learn.microsoft.com/azure/templates/microsoft.search/2026-11-01/searchservices),
which explicitly includes `serverless`. The older `2025-05-01` schema did not
establish that SKU. Replica/partition fields for dedicated services are omitted.
Foundry account/project/model provider contracts are `2025-06-01`. These are
native ARM resources, not a hosted-agent template or compatibility shim.

Compile without credentials:

```powershell
az bicep build --file infra\foundation.bicep --stdout > $null
```

**Do not provision this template in the selected tenant while the indexed
SharePoint/Conditional Access incompatibility is unresolved.** A compile is
not region availability, quota, cost approval, ARM what-if/validation, or
runtime evidence. Parameter values and deployment output belong outside Git.
`namePrefix` must be a lowercase alphanumeric/hyphen resource-name prefix.

This foundation intentionally does not pretend to finish unverified integrations:
site-scoped ingestion app/federation, least-privilege RBAC, native indexed
knowledge sources/CU/KB/connection, guardrail assignment, native trace connection,
web hosting/certificate injection, Teams publication, and voice are **not
deployed or fully automated**. There is no Blob or remote-SharePoint fallback.
Resolve the documented product/authorization boundaries before adding those
operations to a validated deployment. The approved delivery plan retains them
as Phase 1 requirements; they are not reclassified as Phase 2.
