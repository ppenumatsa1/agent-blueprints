# Azure application release

This release uses the already reviewed, dedicated LangGraph foundation. It adds
two Consumption Container Apps: FastAPI with cohosted Business REST/MCP, and
Studio. It does not create directory registrations, a Toolbox, a Foundry
version, database grants, or a migration job. Those are separate operator
steps below. The Azure operator is the only writer. Do not target MAF, use the
local Compose configuration in Azure, or add Easy Auth.

This guide separates release procedures from dated observations. The
[single acceptance table](../docs/parity-matrix.md#acceptance-tracker)
records December 20 hosted v7/live outcomes and the unresolved exact
ORS-009 denial cause; the December 17 v6 record below is historical,
not the current full PR source. The reviewed API correction was released,
and a fresh Alice attempt produced a live API 403 and denial audit; the exact
role or scope cause was not captured. The owner closed testing. This
documentation work performs no deployment and changes no identity,
permission, runtime configuration or resource.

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
| `postgresHost`, `postgresDatabase`, `apiDatabasePrincipal` | Foundation's FQDN and database and exact mapped API Entra PostgreSQL role name. No passwords. The template uses `verify-full` and `sslrootcert=system`. |
| `apiEntraClientId` | Dedicated API **client ID**, required in every stage. Do not use MAF registrations. |
| `release` | Explicit discriminated stage and its real stage-specific inputs, described below. Never substitute client IDs for object IDs, invent inputs, or grant wildcard access. |
| `approvalMode`, `applicationInsightsConnectionString` | Select `assigned_reviewer` or approved isolated `app_users` explicitly; do not switch while cases are in flight. Optional existing Insights connection string only if export is selected and authorized; pass it privately. Export still needs deployed evidence. |

`infra/applications.example.bicepparam` is a synthetic compile fixture, not a
deployable target. Supply a private ARM parameters JSON file. Before each
preview verify the actual inputs for that stage, image manifest hashes of the
intended source, and the same tenant for the group, Entra applications, and
database mappings.

The required `release` object admits only these stages:

- `bootstrap`: supply only `stage`. The API runs `api-only`, without hosted
  endpoints, OBO, callback principal/role or Business cohost. Studio and the
  authenticated API can establish their actual origins; workflow submissions
  and decisions return 503 before case mutation. This is not a working
  workflow release.
- `discovery`: supply `stage`, `businessDatabasePrincipal` and a nonempty
  `businessAllowedClientIds` array of actual, explicitly authorized
  downstream delegated `azp` client IDs. API execution remains disabled, but
  Business REST/MCP is enabled with the distinct reader identity and its
  `verify-full` DSN. Only use this stage once the exact real client, delegated
  permissions and reader grants are established; do not insert a dummy client
  to make discovery work. Review-resume tooling is not enabled at this stage.
- `hosted`: supply those discovery inputs plus `reviewBlueprintClientId`,
  `hostedRuntimePrincipalId`, `hostedResponsesEndpoint` and
  `hostedConversationsEndpoint`. These are respectively the verified Blueprint
  client ID, Foundry agent instance service-principal **object ID**, and exact
  verified HTTPS Responses and Conversations URLs with the selected API version.
  Route responses to the acknowledged, pinned agent version via the supported
  platform route, not an assumed URL, default route or `@latest`. The
  application's normal hosted and OBO authorization is enabled. For
  `businessAllowedClientIds`, use the authorized AgentIdentity client UUID
  independently matched across authoritative identity readbacks as the exact
  expected delegated `azp`. This is a configuration candidate, not proof of
  live delegation; do not substitute its object ID or the Blueprint client ID.
  The optional `protectedSummariesEnabled` field defaults to `false`; select
  `true` only for the protected-summary release described below. It enables both
  native summary intents through `ORDER_RESOLUTION_NATIVE_SUMMARIES_ENABLED`
  and is not available in the other stages. Both legacy tool flags stay false.

The Business reader role must be distinct from the writer and map to the
same database. Its DSN and client allowlist are required only when Business is
enabled. Missing real values are not authorization to guess or to bypass
startup checks. Selecting `hosted` while active cases use another version also
requires the approved compatibility and in-flight work assessment.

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

- **API writer:** non-owner, no persistent-schema DDL. `SELECT` schema markers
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
  tools tables for native summaries. No native LangGraph
  checkpoint access belongs to the API writer.
- **Business reader:** `SELECT` only on `wf_cases`,
  `order_resolution_proposals`, `order_resolution_hosted_decision_intents`,
  `order_resolution_hosted_bindings`, `order_demo_case_orders`,
  `order_demo_orders`, `order_demo_customers`, and `order_demo_payments`.
  No writer/owner membership, case or checkpoint mutation, broad role
  membership or continuation-table access. Test effective denial with this
  exact identity, not merely a different client.
- **Hosted runtime:** the pilot uses the directly mapped AgentIdentity
  PostgreSQL service principal with only native checkpoint schema privileges;
  the [group role](../docs/hosted-publication.md#1-prepare-the-isolated-app-and-database-boundary)
  is an alternative. Mapping and catalog grants do not prove hosted token,
  TLS, checkpoint CRUD or Business denial. An authorized migration
  identity runs the pinned `AsyncPostgresSaver.setup()` before hosted startup; runtime
  connects with refreshable MI tokens and `verify-full` using the trusted CA
  file. All runtime replicas must use the same checkpoint database/schema
  and advisory-lock namespace; no application database grants for the host.
  Verify checkpoint reads/writes, advisory locking and no access to the
  application schema from that role.

Create and verify the dedicated single-tenant SPA/API registrations before
bootstrap; establish the Blueprint and actual hosted identity before the
hosted stage:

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

### Provision existing Alice and Bob accounts

When distinct-user acceptance is selected for the hosted `app_users` POC,
reconcile the two authorized test accounts explicitly. Role definitions,
Studio consent, and a working pilot do not assign a role or consent to either
persona. Run [configure-poc-access.ps1](configure-poc-access.ps1) from the
project root with PowerShell 7 and an authenticated CLI in the selected
tenant. Supply the verified Studio client ID and test account UPNs privately.

```powershell
$AccessTarget = @{
    SubscriptionId = $SubscriptionId
    ResourceGroup = $ResourceGroup
    NamePrefix = $NamePrefix
    StudioClientId = $StudioClientId
    AliceUpn = $AliceUpn
    BobUpn = $BobUpn
}
.\deployment\configure-poc-access.ps1 @AccessTarget
.\deployment\configure-poc-access.ps1 @AccessTarget -Apply
```

The first command is read-only. Apply only the reviewed changes. Azure CLI
reads and Graph credential acquisition use the explicit subscription; the
script verifies the credential's subscription and tenant before using it for
Graph requests. The Graph bearer remains in process memory, redirects are
disabled, and the script never switches the shared CLI default. It binds the
tenant to the serving LangGraph configuration and the selected Studio
redirect, refuses MAF or conflicting consent, and adds only missing
assignments and exact `Principal` grants. It does not create users, grant
tenant-wide consent, or remove permissions. Inspect again before retrying an
unconfirmed write.

| Account | API roles | Studio to API | API to Blueprint | Agent to Business |
| --- | --- | --- | --- | --- |
| Alice | `Workflow.User`, `Order.Support` | `workflow.read`, `workflow.write`, `workflow.approve` | `access_agent` | `Orders.Read` |
| Bob | `Workflow.User`, `Order.Supervisor` | `workflow.read`, `workflow.write`, `workflow.approve` | `access_agent` | `Orders.Read`, `Payments.Read`, `workflow.approve` |

`workflow.approve` on Studio-to-API is part of the existing shared
workflow-admission contract. Alice does not receive the downstream review
scope, payment scope, or supervisor role. An approved review also requires
Business to authorize the bound payment. Consent is not an app-role
assignment or proof of a tool result. The script does not enable summary
paths or change Blueprint inheritance, Foundry endpoint authorization,
Toolbox scopes, or database grants.

For cross-account review without summaries, reconcile Bob's **user object ID**
in the existing
[Foundry endpoint authorization procedure](../docs/hosted-publication.md#3-wire-blueprint-delegation-and-toolbox).
An exact `access_agent` grant can issue a token even when the endpoint
rejects its principal. Preserve the existing authorized reviewers and the
workload scheme; add only Bob if the isolated LangGraph reviewer list is
missing him. Do not remove the filter or add Alice solely to enable review.
The separately selected protected-summary setup below adds Alice for her
delegated summary starts, not for supervisor access.

For every new isolated deployment, run the persona preview explicitly rather
than assuming app-role definitions or the operator's consent assign either
user. Applying the same completed configuration again makes no writes.
Offline script checks, without Azure credentials or network calls:

```powershell
.\deployment\tests\configure-poc-access.Tests.ps1
```

After role and consent readback, both users must start fresh browser sign-ins
before running the [manual cases](../verification/manual-testing.md#alice-and-bob-acceptance-in-the-isolated-app_users-deployment).

### Authorize the Azure CLI as the delegated API test client

Studio cannot repeat an idempotency key or choose the scopes of a request. When
a selected case needs the API directly, authorize the public Azure CLI client
for this API so the signed-in operator can call it with a delegated token. This
procedure applies the
[delegated API test authentication standard](../../../../../factory/standards/delegated-api-test-authentication.md).
Run [configure-test-client-preauthorization.ps1](configure-test-client-preauthorization.ps1)
from the project root with PowerShell 7 and the CLI signed in to the selected
tenant as the operator.

```powershell
$TestClientTarget = @{
    SubscriptionId = $SubscriptionId
    ResourceGroup = $ResourceGroup
    NamePrefix = $NamePrefix
}
.\deployment\configure-test-client-preauthorization.ps1 @TestClientTarget
.\deployment\configure-test-client-preauthorization.ps1 @TestClientTarget -Apply
```

The first command is read-only. It binds the subscription and tenant to the
serving LangGraph API, requires a single-tenant registration, resolves the
scope IDs from that registration, and verifies that the signed-in operator
already holds `Workflow.User` on this API, directly or through a group. It
never assigns a role. It pre-authorizes only the Azure CLI client
(`04b07795-8ddb-461a-bbee-02f9e1bf7b46`, or `-TestClientId`) for
`workflow.read`, `workflow.write`, and `workflow.approve`, the API's existing
admission contract. It preserves unrelated pre-authorized applications and
every other API setting. It does not create a service principal, grant
consent, add a Blueprint, Toolbox, or Business permission, or change Alice or
Bob. Apply saves a private snapshot (`-SnapshotPath` chooses it), writes once,
reads the registration back, and fails closed on an unconfirmed write: inspect
again before retrying. Applying the same completed configuration again makes
no writes. Keep the snapshot outside Git.

Confirm the result from token claims. Print claims only, never the token:

```powershell
$Token = az account get-access-token --subscription $SubscriptionId --scope "api://$ApiClientId/workflow.read api://$ApiClientId/workflow.write api://$ApiClientId/workflow.approve" --query accessToken --output tsv
$Payload = $Token.Split('.')[1].Replace('-', '+').Replace('_', '/')
$Payload = $Payload.PadRight($Payload.Length + (4 - $Payload.Length % 4) % 4, '=')
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($Payload)) |
    ConvertFrom-Json | Select-Object aud, azp, ver, scp, roles
Remove-Variable Token, Payload
```

The audience must be the API client ID, `azp` the test client, and `scp` and
`roles` must include the three scopes and `Workflow.User`. The `scp` claim
lists every scope the client is authorized for, so requesting fewer scopes
does not produce a reduced-scope token. A missing-scope case that needs a
token without `workflow.approve` is not runnable with this configuration and
is deferred to the Prototype maturity. Do not substitute another check for it;
a role-based denial from an enrolled user in Studio is a separate result. The
API scales to zero by default, so the first request after idle can take longer
than 30 seconds. Warm it with a read, use timeouts of at least 120 seconds,
and never resend a write after a 503 or a timeout.

Remove the access when the acceptance window ends unless the plan keeps it.
Preview first; revoke removes only the test client's entry without requiring
the operator to hold `Workflow.User`, and preserves everything else:

```powershell
.\deployment\configure-test-client-preauthorization.ps1 @TestClientTarget -Revoke
.\deployment\configure-test-client-preauthorization.ps1 @TestClientTarget -Revoke -Apply
```

Offline script checks, without Azure credentials or network calls:

```powershell
.\deployment\tests\configure-test-client-preauthorization.Tests.ps1
```

The [API-level cases](../verification/manual-testing.md#api-level-cases-with-the-delegated-test-client)
use this access.

### Enable protected summaries without broadening persona access

Both `order_summary` and `payment_summary` start synchronously with a fresh
submitter OBO token for the exact Blueprint `access_agent` scope. Only
conversation creation and requests without a summary retain the API workload
lane. The incoming API token is never forwarded to Toolbox or Business.
Review still uses the current reviewer's separate, fresh delegated request;
starting an order read does not authorize payment access or approval.

Use the existing dedicated Blueprint and Agent Identity. Preserve all
existing endpoint authorization schemes and exact restrictions; add Alice's
verified user object ID to the `AgentBlueprint` allowed principals for her
summary starts, retaining Bob and existing authorized reviewers. Do not remove
the principal filter or give Alice `Payments.Read`, `workflow.approve` on the
downstream agent grant, or `Order.Supervisor`. The three Studio workflow
scopes and API-to-Blueprint grant remain as in the persona table above.

Connection scopes are requested on each delegated tool call, not selected
automatically from a tool's business authorization rule. For Alice's
order-only consent, add a separate `AgentOnBehalfOfUser` project connection
to the **same** Business MCP URL with only
`api://<API-client-id>/Orders.Read`. In a new immutable Toolbox version,
expose only `get_order_summary` through that connection under a distinct
server label. Set the hosted version's `TOOLBOX_ORDER_SERVER_LABEL` to that
label. Keep `TOOLBOX_BUSINESS_SERVER_LABEL` on the existing payment/review
source, its exact connection scopes (`Payments.Read`, `workflow.approve`)
and allowlist (`get_payment_summary`, `verify_resume_review`). Do not widen
the shared connection's scope request or Alice's consent just to enable her
order read. The new label changes only the fully qualified order tool name;
the same native Toolbox endpoint, MI token and platform call ID are used.
If the optional order label is omitted, the existing common-label behavior
is preserved; that is not the selected Alice/Bob least-privilege setup.

Use the [reusable provisioning payloads](protected-summary-provisioning.md)
for the supported project-connection API, immutable Toolbox version body,
and Graph declaration/inheritance operations. They use private operator
inputs, not copied MAF registrations, permission IDs or grants. Read existing
state first; reuse exact matching resources and retain the prior connection,
Toolbox default and hosted route until the separately authorized cutover.

Verify Blueprint delegated declarations and **enumerated** inheritance cover
exactly `Orders.Read`, `Payments.Read` and `workflow.approve` for the selected
Business resource, retaining `inheritableRoles.kind=none` and unrelated
reviewed entries. Read the Graph `inheritablePermissions` navigation collection;
a null or omitted application-object property is not evidence that inheritance
is absent. Preserve Alice's exact downstream `Orders.Read` grant and Bob's
`Orders.Read`, `Payments.Read`,
`workflow.approve` grant; preserve other users' grants. Pin the new Toolbox
version and hosted version together. No new application role, app-only
Business grant, registration, identity or Business database write grant is
needed for this source change.

Select `release.protectedSummariesEnabled=true` to enable only
`ORDER_RESOLUTION_NATIVE_SUMMARIES_ENABLED=true`. Keep
`ORDER_RESOLUTION_TOOL_MCP_ENABLED=false` and
`ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED=false`: they select the separate legacy
MCP/grant implementation, not native Toolbox delegation. Native activation
must not mount `/api/order-tools`, issue stored-human tool grants during
no-summary starts, or add legacy hosted-tool schema validation. Existing
explicit legacy opt-ins remain supported separately; they are not the
selected protected-summary release.

No new API tool-table privileges or schema migrations are required by the
native opt-in. Preserve and verify the baseline writer, Business read-only
projection and hosted checkpoint privileges. Do not replay a fresh-schema
`upgrade`, grant legacy tool-table writes or broaden identity access to
activate native summaries. Readiness or catalog grants alone are not live
summary evidence.

Build the changed API and hosted runtime from the integrated revision; no
Studio rebuild is required solely for these source changes. The operator
owns publication and the existing in-flight-case assessment. Run the
manual summary matrix only after that release: Alice order allowed/payment
denied, Bob order/payment allowed, with no protected disclosure or effect on
denial. Keep the existing no-summary automatic resolution and Alice-submit/
Bob-review scenarios. Corroborate the actual Toolbox and Business boundary,
case/order binding, and authoritative effect counts; do not count a disabled
flag, missing consent, missing tool, or failed transport as a Business
authorization denial. Neither these instructions nor local fixtures attest
to deployed acceptance.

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

Deploy `bootstrap` first only after its own prerequisites, what-if, and
authorization are satisfied. Read back the actual FQDNs and compare them to
the derived names before using either as a redirect or resource URL. Confirm
health and the disabled workflow boundary; bootstrap does not authorize or
invoke the hosted agent.

Once an actual, authorized Business delegated client and reader identity are
available, `discovery` can expose the same cohosted MCP endpoint without
enabling workflow execution. Its optional intermediate release does not
establish that Foundry can discover the final review tool, obtain an agent
identity, or complete delegated consent. Confirm those steps using the
platform's supported interfaces; stop dependent operations if the identities
or permissions cannot be verified.

The custom MCP connection uses `AgentOnBehalfOfUser` and the API's
`https://<api-fqdn>/api/business/mcp` resource; the origin-root discovery URL
is `/.well-known/oauth-protected-resource/api/business/mcp`. Publish only the
needed `verify_resume_review`, `get_order_summary`, and `get_payment_summary`
tools. Configure the exact independently matched, authorized AgentIdentity
client UUID as the expected downstream `azp`, and verify delegated grants
on the API resource (client, resource, principal, `Principal` consent type,
and scope set), keeping other principals' grants unchanged. Do not assume
the Blueprint resource client ID or the callback MI equals the downstream
delegated client. After hosted activation, observe actual delegation and
caller context during the normal synthetic review without summaries; record
the outcome separately from the configuration candidate. Existing Business
authentication and authorization remain fail-closed. Users complete their
own consent and MFA.

The hosted runtime uses `ORDER_RESOLUTION_API_ENDPOINT` with the **full**
`https://<api-fqdn>/api/internal/hosted/v1` suffix, the API `.default`
scope above, its verified checkpoint settings, `FOUNDRY_PROJECT_ENDPOINT`,
`TOOLBOX_BUSINESS_SERVER_LABEL`, and the verified versioned
`TOOLBOX_ENDPOINT` on the same project
(`/toolboxes/<name>/versions/<version>/mcp?api-version=v1`).
Foundry injects `FOUNDRY_PROJECT_ENDPOINT`; do not declare it or other
reserved keys in the version environment. Verify the runtime-injected
endpoint identifies the selected project and matches the Toolbox target;
see the [publication contract](../docs/hosted-publication.md#4-publish-and-verify-the-final-version).
After the final runtime version and its exact endpoints, identity, Toolbox and
grants are verified, preview and apply `hosted` as a separate reviewed
release. Observe native Toolbox delegation and the platform-supplied caller
context in the normal synthetic review after activation; do not treat the
candidate allowlist as live proof. Do not use the intermediate `api-only`
stages as a substitute for hosted workflow acceptance or publish an
unrestricted host.

Offline checks from the project root:

```powershell
az bicep build --file .\infra\applications.bicep --stdout
bicep build-params .\infra\applications.example.bicepparam --stdout
```

For each selected stage, after the operator verifies its actual inputs, preview
only the two expected Container Apps (no unexpected resource/identity/permission
changes).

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
what-if, live protection, first-publication isolation, end-to-end rollout,
or a supported Foundry/Toolbox staging order.

## 5. Isolated POC release evidence

The pilot used the hosted Responses v5 image from `21fd53aa` at 100% and
the API/Business release from `01fd6c73` at 100%. The image digests, exact
source, routing readbacks and approval/rejection evidence are recorded in the
[Factory issues log](../../../../../factory/docs/issues-fixes-changes.md#delegated-review-root-cause-summary).
The Studio entry point returned HTTP 200, direct and proxied `/healthz`
returned 204, and the proxied anonymous case route returned 401. These checks
do not establish authenticated function by themselves.

Fresh same-user delegated approval and rejection exercised the native
checkpoint and review paths. The original unknown review outcomes were not
replayed. Fresh distinct-account approval and rejection also passed the
[no-summary Studio cases](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-cross-account-review).
The [acceptance evidence review](../../../../../factory/docs/issues-fixes-changes.md#december-16-langgraph-acceptance-evidence-review)
records the deployed checkpoint-role inspection and why the protected-summary
flags remained off. A grant or a Toolbox allowlist entry alone is not a
safe activation of the API path. Use the
[parity evidence ledger](../docs/parity-matrix.md#evidence-ledger)
to distinguish the live outcomes from remaining telemetry, database, recovery
and evaluation evidence. Use the [manual acceptance cases](../verification/manual-testing.md#alice-and-bob-acceptance-in-the-isolated-app_users-deployment)
for distinct-user acceptance. Keep the environment URL and private runtime
identifiers in the operator handoff, not in this runbook.

### December 17 native-summary candidate

The separately authorized candidate was deployed at the December 17 snapshot.
This section does not attest to the later hosted v7 or final PR source. The earlier pilot
results above remain evidence for that pilot, not automatic passes for the
new artifacts.

| Component | Source | Immutable image digest | Observed release |
| --- | --- | --- | --- |
| API / Business | `570667c40fc02db26a75cf65c6dd55aa8785ea77` | `sha256:b88d9ec152a3fbeb4729d16226cad0e902287c201fc1d5d2c952a812a4ed1279` | Latest revision Running/Healthy, single-revision mode, 100%; health `204`, anonymous protected case `401`. |
| Hosted runtime | `570667c40fc02db26a75cf65c6dd55aa8785ea77` | `sha256:07500fddb77f5b11189167a8c8a2634d688ff574afac4d413756e1f538289b44` | v6 active, stable route 100%, explicitly pinned Toolbox v2 and separate order label; endpoint authorization and instance identity unchanged. |
| Studio | `774e4f9fd17e17d53ffd171c2c02a165087866f4` | `sha256:82a6f16759a8ec02a2290faf56b6bfc093efebb3b3bdaa9ed599e2a07d056a34` | Revision suffix `0000002` Running/Healthy at 100%; served JavaScript matches the image. Both profiles subsequently displayed signed-in history and enabled submission. |

These are OCI index digests; Linux AMD64 child manifests and configuration
digests were independently recorded, not conflated with the index. The API
has `ORDER_RESOLUTION_NATIVE_SUMMARIES_ENABLED=true`, both legacy tool flags
remain false, and `DEPLOYMENT_REVISION` identifies the archived API source.
No migration or database privilege change accompanied this release. API
identity, ingress, probes, resource sizing and 0–2 replica bounds were
preserved.

API telemetry now uses Azure Monitor and the existing API managed identity.
Its connection string is held only as a Container App secret reference.
A live anonymous probe was exported with its supplied W3C parent and without
the probe's query, bogus bearer, custom header, baggage or tracestate canaries.
This is bounded API export evidence, not by itself authenticated workflow or
hosted graph/tool/effect correlation; see the later authenticated observations
in the
[telemetry evidence](../docs/observability.md#december-17-bounded-api-export-evidence).

The four [protected-summary acceptance rows](../verification/manual-testing.md#alice-and-bob-acceptance-in-the-isolated-app_users-deployment)
received specific user authorization, stopping before approval, rejection or
any refund. Bob submitted each summary case once. His order read has an
exported Business `get_order_summary` success after authorization and typed
result validation; the case reached native HITL with no decision or effect.
His payment case also exported an actual Business `get_payment_summary`
success after scope, supervisor and case checks. Independent readback of
both cases found acknowledged operations, native HITL checkpoints and zero
decisions, continuations or business effects. Each of Alice's authorized
summaries was later submitted once; both returned HTTP 503 with unknown start outcomes.
Her order read succeeded at Business, but independent readback found a
`tool_stage` error before policy, proposal or review and zero effects. The
payment platform call failed; independent readback found an incomplete start
and tool error before policy or HITL, with zero decisions or effects. An
actual Business denial is not established. Do not replay either operation
or broaden grants. See the
[investigation](../../../../../factory/docs/issues-fixes-changes.md#december-17-alice-protected-summary-starts)
for the platform evidence and its limits.

A 120-second sample overlapping Bob's order invocation observed the actual
checkpoint AgentIdentity connected to the dedicated checkpoint database
using TLS 1.3. Native checkpoint writes and the HITL interrupt fell inside
that session. The new API writer's actual TLS 1.3 sessions were also observed.
The host's CA-backed `verify-full` configuration and identity-to-role mapping
were read back separately; server-side SSL statistics cannot attest to client
hostname verification. The Business reader's runtime connection was not
observed in the bounded sample.

Effective catalog checks found the documented writer grants, the reader's
eight application-table `SELECT` grants, migration-owned native checkpoint
tables, and no cross-database access for those runtime roles. No persistent
DDL, ownership or broad role membership was found. PostgreSQL's default
`TEMPORARY` privilege was effective; this release did not change database
ACLs or establish that temporary-table creation is forbidden. Live recovery
at the exact committed-decision/pre-continuation fault window remains
unverified; do not terminate shared processes or replay historical decisions
to manufacture that evidence.

The initial active-only revision list did not show a predecessor. A later
all-revision read found the prior API revision inactive and stopped, not
deleted. Any rollback requires separate authorization and verification of
that revision's image and environment, or a new revision of the recorded prior
configuration. Do not assume a stopped revision is serving or execute a
rollback as a smoke test. Keep PR #70 draft and unmerged pending the
remaining acceptance evidence and owner disposition.

### December 20 evidence boundary

The recorded hosted v7 release uses source `0f6f678` and image digest prefix
`sha256:514e7d82`; the observed API/Business revision is
`order-b88d9ec152a3` and Studio is `0000002`. The acceptance table records
which observations establish each POC criterion, including routing-based
version attribution and unresolved completion/authorization results.

The later reviewed API source `04c6eb6` was released as revision
`lgors261215-api--pr70-04c6eb6-1833` with the image digest recorded in the
[acceptance tracker](../docs/parity-matrix.md#acceptance-tracker). A fresh
Alice approval attempt produced a live API 403 and one authorization-denial
audit without a decision or effect; the generic reason does not prove which
role or scope caused it. Bob's review controls were available without a
decision. The prior 503/unknown resume was a different case and was not
replayed.

The API's `DEPLOYMENT_REVISION` log label still reported `570667c` and its
`AppRoleName` label still named `agent-blueprints.maf-workflow` after the
release. These are stale diagnostic labels, not evidence of MAF runtime
dependency or proof of the serving source. Label correction is a Prototype
follow-up, not a POC gate. Preserve the historical v5/v6 records, serving
environment and unknown cases; do not replay or deploy to manufacture parity.
