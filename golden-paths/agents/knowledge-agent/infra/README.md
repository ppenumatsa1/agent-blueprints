# Foundation IaC — deployment is not application acceptance

`foundation.bicep` defines an isolated Foundry account/project, one or two explicitly
versioned model deployments, **Search Serverless only**, and Entra-only
Application Insights/Log Analytics resources. It assigns scoped operator access,
project-to-Search read access, and Search-to-model/extraction access. No existing environment is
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

Provision only with explicit scoped authorization, compatible regional
offerings, validated parameters, ARM validation and a reviewed preview.
An unsupported ingestion dependency does not authorize an alternative or
prevent a separately authorized independent foundation deployment. A compile
alone is not region availability, quota, cost approval, or runtime evidence.
Parameter values and deployment output belong outside Git.
`namePrefix` must be a lowercase alphanumeric/hyphen resource-name prefix.
Supply `operatorPrincipalId` as the explicitly authorized operator's user object
ID, not an application/client ID; the template creates `User` role assignments.
These include Search service-management access as well as data access, scoped
to the dedicated resources.

## Historical foundation-only checkpoint

The observations below describe the initial foundation checkpoint, not the
current isolated web deployment. The later selected ordinary prompt-agent
version 2 and preserved production version 1 are described in the
[operations guide](../docs/operations.md#native-deployment-and-channels);
current case observations remain only in the
[acceptance table](../verification/core-acceptance-report.md#result-at-a-glance).
The documented indexed-SharePoint Conditional Access limitation remains a
platform compatibility constraint, not proof of an actual SSO failure or
general production support.

The authorized isolated foundation passed ARM validation and deployed
successfully. Resource/model readback confirms Foundry account/project,
Search Serverless, telemetry resources, identities/scoped RBAC and
`text-embedding-3-small` version `1`. A live Entra-authenticated embedding call
returned 1,536 finite values. Account child writes are serialized to avoid
concurrent project/model control-plane conflicts.

The requested `gpt-4o-mini` version `2024-07-18` was rejected by actual ARM
validation with `ServiceModelDeprecating`; a catalog listing and available
quota did not establish deployability. It was not replaced. The template permits
deploying the available embedding independently rather than falsely reporting
the requested chat deployment as successful.

`iq-connection.bicep` also passed ARM validation and deployed the native
project-managed-identity connection. The Projects SDK created and read back an
ordinary prompt-agent version, but definition creation accepted its absent chat
deployment. A live Responses request using `agent_reference` returned HTTP 404:
the API deployment does not exist. Agent creation is therefore **not** a
successful model invocation or working retrieval.

The IQ operator stopped at the documented Conditional Access compatibility
preflight **before any Search create**. No live indexed SharePoint
application-credential test, generated indexer, CU extraction, source/KB
synchronization, or per-user retrieval has passed. See the
[IQ operator runbook](../docs/foundry-iq-definitions.md) for the application-grant
and evidence boundaries. No guardrail assignment or native privacy-safe trace
export is established by these resources. Channel and web acceptance remain
separate workstreams. There is no Blob or remote-SharePoint fallback; every
remaining Phase 1 requirement is retained.
