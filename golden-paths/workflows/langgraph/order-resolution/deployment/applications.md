# Azure application release

This release uses the already reviewed, dedicated LangGraph foundation. It adds
two Consumption Container Apps: FastAPI with cohosted Business REST/MCP, and
Studio. It does not create directory registrations, a Toolbox, a Foundry
version, database grants, or a migration job. Those are separate operator
steps below. The Azure operator is the only writer. Do not target MAF, use the
local Compose configuration in Azure, or add Easy Auth.

## 1. Resolve the release inputs

Use the exact integrated source revision and record the foundation deployment
and outputs privately. Verify the group, subscription, tenant, region and the
identities' effective permissions. Use the existing environment's name,
location and `properties.defaultDomain`, not an invented DNS suffix. The
template expects the standard external names `<namePrefix>-api.<defaultDomain>`
and `<namePrefix>-web.<defaultDomain>`; stop if service readback differs.

| Template input | Operator source |
|---|---|
| `namePrefix`, `containerEnvironmentName`, `location` | Reviewed foundation parameters and actual `containerEnvironmentId`/location. Do not rename or adopt unrelated apps. |
| `registryLoginServer`, `apiIdentityName`, `businessIdentityName`, `webIdentityName` | Existing foundation outputs (`registryLoginServer`, `apiIdentityId`, `businessIdentityId`, `webIdentityId`); verify the two ACR pull assignments for API and web at that registry. API attaches both the writer and Business reader identity, but pulls as the writer. |
| `apiRepository`, `apiDigestHex`, `webRepository`, `webDigestHex`, `deploymentRevision` | Verified private ACR readback and matching source/image evidence. Supply only the 64 lowercase hex characters after `sha256:` for each digest. Use a privacy-safe revision label, normally the exact source SHA. |
| `postgresHost`, `postgresDatabase`, `apiDatabasePrincipal`, `businessDatabasePrincipal` | Foundation's FQDN and database and the exact separately mapped Entra PostgreSQL role names. No passwords. The template constructs two `verify-full` DSNs using `sslrootcert=system`, on the same host, port and database, with distinct identities. |
| `apiEntraClientId`, `reviewBlueprintClientId`, `hostedRuntimePrincipalId`, `businessAllowedClientIds` | Dedicated API and Blueprint **client IDs**, verified Foundry agent instance **service principal object ID** and exact Business downstream delegated **`azp` client IDs**. Never substitute one kind for another, grant wildcard access, or use MAF registrations. |
| `hostedResponsesEndpoint`, `hostedConversationsEndpoint` | Exact verified Foundry Responses and conversation HTTPS URLs (including the selected API version where required). Route the response requests to the acknowledged, pinned LangGraph agent version using the platform's supported route; do not use an assumed `/responses` path, an unverified default route or `@latest`. |
| `approvalMode`, `applicationInsightsConnectionString` | Select `assigned_reviewer` or approved isolated `app_users` explicitly; do not switch while cases are in flight. Optional existing Insights connection string only if export is selected and authorized; pass it privately. Export still needs deployed evidence. |

`infra/applications.example.bicepparam` is a synthetic compile fixture, not a
deployable target. Supply a private ARM parameters JSON file. Before preview,
verify distinct identities and DB roles, an exact no-wildcard client allowlist,
HTTPS Foundry URLs, image manifest hashes of the intended source, and the
same tenant for the group, Entra applications, and database mappings.

## 2. Establish the data and identity boundaries

Check PostgreSQL is running before diagnosing access. Verify actual operator,
ACA, and hosted egress and authorize only the required network paths; an empty
foundation firewall permits no clients. A reachable server does not prove
login or role access. Use a scoped migration Entra identity from an approved
network path and the same CA-backed FQDN. From `backend` in the locked Python
environment (or the matching API image), set:

```powershell
# $MigrationDsn is a private passwordless postgresql:// URI with the
# authorized principal and actual host/db, sslmode=verify-full&sslrootcert=system.
$env:MIGRATION_DATABASE_URL = $MigrationDsn
$env:DATABASE_AUTH_MODE = 'managed-identity'
$env:DATABASE_MANAGED_IDENTITY_CLIENT_ID = $MigrationIdentityClientId
$env:DATABASE_TLS_MODE = 'verify-full'
$env:DATABASE_TLS_ROOT_CERT = 'system'
python -m app.order_resolution.migrations upgrade
if ($LASTEXITCODE -ne 0) { throw 'Migration outcome not confirmed; inspect PostgreSQL.' }
```

Use an existing, approved execution environment where the specified migration
MI is available; local `az login` does not supply a managed identity. Run
`upgrade` only for the fresh, selected application schema; it applies the
base and application migrations including `0013` threads and `0014` review
continuations. It does not seed data and is not an in-place migration recipe
for an existing workload. For the selected synthetic lane only, set
`DATABASE_URL` to the authorized seed principal's passwordless, verified DSN
(and select that principal's MI client ID), then run:

```powershell
python -m app.order_resolution.seed_demo_data --tenant-id $TenantId --confirm-authorized
if ($LASTEXITCODE -ne 0) { throw 'Seed outcome not confirmed; inspect PostgreSQL.' }
```

Map the API writer and Business reader by verified Entra object ID with
`pgaadauth_create_principal_with_oid` on the selected server; read the
mapping back. Give both `CONNECT` and `USAGE` on the application database
and schema. Review effective grants, including inherited/default `PUBLIC`
grants, before enabling the app:

- **API writer:** non-owner, no DDL. `SELECT` schema markers
  (`alembic_version`, `order_resolution_event_schema`,
  `order_resolution_observation_schema`) and reference demo customer/order/payment
  tables. Grant `SELECT, INSERT` on `wf_decisions`, `wf_audit`,
  `wf_action_ledger`, `order_resolution_requests`, `order_resolution_decisions`,
  `order_resolution_synthetic_effects`, `order_resolution_actions`,
  `order_resolution_audit`, `order_resolution_events`, `order_demo_case_orders`,
  `order_resolution_observation_batches`, `order_resolution_observations`, and
  `order_resolution_hosted_decision_intents`. Grant `SELECT, INSERT, UPDATE` on
  `wf_cases`, `order_resolution_proposals`, `order_resolution_effects`,
  `order_resolution_event_heads`, `order_resolution_hosted_operations`,
  `order_resolution_hosted_bindings`, `order_resolution_hosted_threads`, and
  `order_resolution_review_continuations`. Do not grant the legacy hosted
  tools tables or native LangGraph checkpoint access as part of this grant.
- **Business reader:** `SELECT` only on `wf_cases`,
  `order_resolution_proposals`, `order_resolution_hosted_decision_intents`,
  `order_resolution_hosted_bindings`, `order_demo_case_orders`,
  `order_demo_orders`, `order_demo_customers`, and `order_demo_payments`.
  No writer/owner membership, case or checkpoint mutation, broad role
  membership or continuation-table access. Test effective denial with this
  exact identity, not merely a different client.
- **Hosted runtime:** separate Entra PostgreSQL principal with only its
  native checkpoint schema privileges. An authorized migration identity runs
  the pinned `AsyncPostgresSaver.setup()` before hosted startup; runtime
  connects with refreshable MI tokens and `verify-full` using the trusted CA
  file. All runtime replicas must use the same checkpoint database/schema
  and advisory-lock namespace; no application database grants for the host.
  Verify checkpoint reads/writes, advisory locking and no access to the
  application schema from that role.

Create and verify the dedicated single-tenant SPA/API and Blueprint
registrations and the actual hosted identity:

- **Studio:** SPA redirect is the exact `window.location.origin` for the
  web FQDN; register it as a SPA redirect. Build the image with
  `VITE_ENTRA_TENANT_ID`, `VITE_ENTRA_SPA_CLIENT_ID` and
  `VITE_ENTRA_API_APP_ID_URI=api://<API-client-id>`; they are public build
  settings, not secrets or runtime Nginx environment variables. Scope
  Studio's delegated access to `workflow.read`, `workflow.write`,
  `workflow.approve` as authorized for the selected identities.
- **API and Business:** require v2 tokens with tenant issuer and API client
  GUID `aud`; `api://<API-client-id>` is the resource URI used when requesting
  scopes, not a replacement for the verified JWT audience. Provide
  `Workflow.Approver` for assigned reviewers or `Workflow.User` with the
  three workflow scopes in isolated `app_users` mode. Business additionally
  requires `Orders.Read` + `Order.Support` or `Order.Supervisor` for order
  reads, and `Payments.Read` + `Order.Supervisor` for payment reads and
  an approved review. Never grant a role to make a negative test pass.
- **Review OBO:** configure the API app's federated client assertion for
  the exact API UAMI using the tenant v2 issuer, the MI's principal as
  subject and `api://AzureADTokenExchange` as audience. Grant only the
  authorized delegated API-to-Blueprint `access_agent` scope and verify its
  grant. The API uses `api://<Blueprint-client-id>/access_agent` as its
  exact OBO allowlist. The API MI's Foundry `https://ai.azure.com/.default`
  workload lane and the fresh human review lane are separate.
- **App-only callbacks:** set `HOSTED_SERVICE_PRINCIPAL_ID` to the verified
  Foundry agent instance service principal object ID. Assign the API's
  application role `Hosted.Workflow.Invoke` to that principal only; the
  runtime requests `api://<API-client-id>/.default`. The API requires a
  signed Entra v2 token with the expected tenant and audience, matching `oid`,
  the role in `roles`, and no `scp`. The Graph assignment and actual token
  claims remain unverified until live readback; verify without logging
  tokens. Do not substitute the Foundry project image-pull MI or any ACA
  UAMI for the agent instance principal. Verify effective Foundry invocation
  and ACR pull rights separately. The runtime trusts invocation context only
  through the verified Foundry boundary; never expose it as a generic HTTP
  endpoint.

## 3. Pin the hosted and application release

Follow the [native hosted publication contract](../docs/hosted-publication.md)
for the isolated bootstrap, Blueprint/Toolbox delegation, endpoint readback
and version pin. Resolve the staging order before any live application write.

Build both application images from the integrated project root with
`docker build -f .\backend\Dockerfile ... .` and
`docker build -f .\frontend\Dockerfile ... .` (include the three Studio build
args above). Follow the [foundation runbook](README.md#3-images-hosted-agent-and-toolbox)
for approved registry push and digest readback. Keep the existing API
0.5 CPU/1 GiB and Studio 0.25 CPU/0.5 GiB with 0–2 replicas each;
no separate Business app or new orchestration service.

Plan both application FQDNs before registering redirect and resource URLs.
The custom MCP connection uses `AgentOnBehalfOfUser` and the API's
`https://<api-fqdn>/api/business/mcp` resource; the origin-root discovery URL
is `/.well-known/oauth-protected-resource/api/business/mcp`. Publish only the
needed `verify_resume_review`, `get_order_summary`, and `get_payment_summary`
tools. Verify the exact downstream agent/client `azp` and delegated grants
on the API resource (client, resource, principal, `Principal` consent type,
and scope set), keeping other principals' grants unchanged. Do not assume
the Blueprint resource client ID or the callback MI equals the downstream
delegated client. Users complete their own consent and MFA.

The hosted runtime uses `ORDER_RESOLUTION_API_ENDPOINT` with the **full**
`https://<api-fqdn>/api/internal/hosted/v1` suffix, the API `.default`
scope above, its verified checkpoint settings, `FOUNDRY_PROJECT_ENDPOINT`,
`TOOLBOX_BUSINESS_SERVER_LABEL`, and the verified versioned
`TOOLBOX_ENDPOINT` on the same project
(`/toolboxes/<name>/versions/<version>/mcp?api-version=v1`). Verify native
Toolbox delegation and the platform-supplied caller context, or stop.
If the platform requires a deployed MCP server for discovery before it can
pin a host and that pin is needed for API rollout, resolve the staging order
with the Azure operator before deploying; don't point a live app at fake
endpoints, publish an unrestricted host, or substitute `api-only`.

Offline checks from the project root:

```powershell
az bicep build --file .\infra\applications.bicep --stdout
bicep build-params .\infra\applications.example.bicepparam --stdout
```

After the operator verifies actual inputs, preview only the two expected
Container Apps (no unexpected resource/identity/permission changes).

Offline verification with Bicep 0.49.2 compiled both files and checked the two
mutable Container Apps, HTTPS-only ingress, expected ports/readiness probes,
0–2 replica bounds and `@sha256:` image references. Subscription what-if for
the foundation does not cover this release.

```powershell
az deployment group what-if --subscription $SubscriptionId --resource-group $ResourceGroup `
  --name $ApplicationPreviewName --template-file .\infra\applications.bicep `
  --parameters "@$ApplicationParameterFile" --result-format FullResourcePayloads
```

Only the authorized operator may apply that exact reviewed payload using
`az deployment group create` (same scope/template/parameters, a unique
deployment name and `--output none`). On uncertain outcomes, inspect ARM
deployment operations and actual revisions before retrying. Do not reapply
grants or migrate on a failed readiness probe.

## 4. Record live evidence separately

Read both applications' actual FQDNs, latest ready and serving revisions,
identities, ingress settings and immutable image references. Confirm direct
API and Studio-proxied `/healthz` return `204`, anonymous `/api/cases/<uuid>`
returns `401`, and Studio-to-API TLS verifies the expected hostname. Studio's
own readiness probes `/index.html`; health is not proof of auth or DB writes.
Check authenticated Studio/SSE, Business metadata and allow/deny paths, real
API writer/reader/checkpoint identities, hosted ingress and delegated review,
and approved evidence for effect/recovery and telemetry. Record failures or
gaps separately. Offline template compilation does not establish a cloud
what-if, live protection, end-to-end rollout, or supported staging order.
