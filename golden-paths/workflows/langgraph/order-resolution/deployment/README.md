# Isolated Azure operations

This runbook covers **foundation procedures, not current acceptance**. The
[application release](applications.md) and
[native hosted publication contract](../docs/hosted-publication.md) cover
separate operations. Neither offline compilation nor a registry image
establishes live readiness. Before the selected writes, verify the integrated
probe and its caller/thread binding, PostgreSQL managed-identity/TLS approach,
target, cost and applicable full what-if. Verify actual Azure access before
sending workflow traffic. The local synthetic probe is not a deployable host.

The dedicated application and Foundry candidate have recorded deployment
and live evidence; use the [single acceptance table](../docs/parity-matrix.md#acceptance-tracker)
for their actual sources, versions and remaining limits. The initial
foundation and pilot notes below retain their historical context. They are
not instructions to provision another group or rerun earlier operations.
The later ORS-009 release and bounded live denial are recorded separately.
No deployment or live test is authorized by this documentation update.

## Deployment and operations index

For a selected operation, use the relevant procedure rather than executing
the whole sequence: [foundation](#1-target-and-foundation), [database and
identity prerequisites](#2-database-and-identity-prerequisites), [images and
hosted publication](#3-images-hosted-agent-and-toolbox), or
[readback and recovery](#4-readback-telemetry-and-recovery). The
[application release](applications.md) owns application deployment and
identity details; [hosted publication](../docs/hosted-publication.md) owns
native Responses publication and checkpoint boundaries. The
[operations guide](operations.md) indexes observation and incident handling.

Use one authorized cloud-write operator and the already authenticated Azure
CLI principal. Do not sign in for another person, switch the shared CLI
subscription, modify MAF or adopt another existing resource group. Keep
resource IDs, names, private parameters, credentials and evidence outside
the repository. Run commands below in PowerShell from this project directory.
Variables are independently verified, privately supplied operator inputs;
examples do not authorize a write.

At foundation source `81b3b77`, an East US 2 full-payload what-if showed
21 creates confined to a fresh group, including the four expected scoped
role assignments. Bicep compilation and preview target rejection passed.
This is historical preflight evidence, not proof for a later source or
changed target. Runtime identities, service defaults, app images, Toolbox,
database reachability, telemetry export and the hosted probe are unverified.

## 1. Target and foundation

Verify subscription, tenant, principal, region, permissions and fresh group.
The operator needs the relevant resource creation and scoped role-assignment
permissions; directory and data-plane permissions are separate. Check actual
effective permissions, not just role names. Confirm region/model availability,
quota, reviewed egress and the approved cost envelope. Repeat the preview
only when its source, parameters or target no longer match current evidence.

```powershell
az account show --subscription $SubscriptionId `
  --query '{subscription:id,tenant:tenantId,state:state}' --output json
az group exists --subscription $SubscriptionId --name $ResourceGroup
```

The second command must return `false`. The private ARM parameters file must
name that exact new group and include `namePrefix`, PostgreSQL administrator
object ID/name/type, and the verified model name, version and deployment
name. `location` defaults to `eastus2`, model capacity to 10, and
`postgresFirewallRules` to an empty list. No application registrations,
apps, hosted version, Toolbox or database runtime roles are created here.
Review the parameters and both the guarded preview and full payload:

```powershell
.\deployment\preview-foundation.ps1 -SubscriptionId $SubscriptionId `
  -TenantId $TenantId -ResourceGroupName $ResourceGroup -ParameterFile $ParameterFile
if (-not $?) { throw 'Guarded preview failed; stop.' }
az deployment sub what-if --subscription $SubscriptionId --location eastus2 `
  --name $PreviewName --template-file .\infra\main.bicep `
  --parameters "@$ParameterFile" --result-format FullResourcePayloads --no-pretty-print
if ($LASTEXITCODE -ne 0) { throw 'Full preview failed; stop.' }
```

Review **every** create, property, identity and role scope. The preview
does not prove service defaults, effective permissions, name availability or
data-plane access. Only once the selected operation's prerequisites and
authorization are satisfied, use a unique deployment name:

The project depends on completion of the model deployment to avoid concurrent
writes to the Foundry account. If a deployment fails with `RequestConflict`,
inspect the account, model, project, and deployment operations before choosing
a scoped recovery; do not replay already successful resources blindly.

```powershell
az deployment sub create --subscription $SubscriptionId --location eastus2 `
  --name $DeploymentName --template-file .\infra\main.bicep `
  --parameters "@$ParameterFile" --output none
```

Read the deployment state and outputs privately; independently verify the
actual resources, identities and settings. A failed or interrupted create
requires inspecting deployment operations and authoritative resource state
before any recovery. Do not replay an unknown outcome.

```powershell
az deployment sub show --subscription $SubscriptionId --name $DeploymentName --output json
az deployment operation sub list --subscription $SubscriptionId --name $DeploymentName --output json
```

## 2. Database and identity prerequisites

Check PostgreSQL is running before diagnosing network or authentication; a
tenant automation can stop it. Inspect the selected server, Entra
administrator, firewall rules and TLS settings; the empty firewall list
does not establish any reachable client. Use actual observed egress addresses,
not an Azure-wide firewall exception. Check access from both intended
workloads and the operator. Read-only management-plane examples:

```powershell
az postgres flexible-server show --subscription $SubscriptionId `
  --resource-group $ResourceGroup --name $PostgresServer `
  --query '{state:state,version:version,sku:sku,host:fullyQualifiedDomainName}' --output json
az postgres flexible-server firewall-rule list --subscription $SubscriptionId `
  --resource-group $ResourceGroup --server-name $PostgresServer --output json
```

Provide a compatible PostgreSQL client on an approved network path. The
template does not map runtime managed identities to database principals or
grant schema/checkpoint privileges. Inspect actual schema and effective
permissions before applying only the selected, authorized migrations and
least-privilege grants. Separate the API writer and Business reader. Use
refreshable Entra tokens and `sslmode=verify-full` with a trusted CA and
the actual server hostname; never add a password or disable TLS verification.
Verify both successful access and denial of unauthorized access. Do not
replay an uncertain migration or overwrite existing records.

Create separate dedicated SPA/API registrations, Blueprint and runtime
identities only after their actual application contracts and exact scopes
are verified. Record their object/client IDs privately. Review app roles,
federated credentials, redirect URIs, audiences and effective inherited
permissions before scoped changes. Per-user delegated consent is distinct
from application permissions: inspect the exact client, resource, principal
and consent type, preserve existing grants and reconcile unknown writes.
Users complete their own consent and MFA. Do not grant roles to make a
negative test pass.

## 3. Images, hosted agent and Toolbox

Build only the selected, reviewed source revision with its real Dockerfile
and credential-free build context. Preserve the source revision, image digest
and registry readback separately. After scoped authorization, push to the
dedicated registry and resolve the immutable digest; a tag is not proof of
the running image. Docker login changes local Docker credentials and does
not grant registry permission.

```powershell
az acr login --subscription $SubscriptionId --name $RegistryName
if ($LASTEXITCODE -ne 0) { throw 'Registry login failed; stop.' }
docker push "${RegistryServer}/${Repository}:${ImageTag}"
if ($LASTEXITCODE -ne 0) { throw 'Push outcome unconfirmed; inspect the registry before retrying.' }
az acr repository show --subscription $SubscriptionId --name $RegistryName `
  --image "${Repository}:${ImageTag}" --query digest --output tsv
if ($LASTEXITCODE -ne 0) { throw 'Registry digest readback failed; stop.' }
```

Stop on an unconfirmed push and inspect the registry before retrying. Do not
deploy placeholders or the local synthetic host. A separately verified
Responses 2.0 image, startup command, protocol, ingress trust, API callbacks,
checkpoint identity, telemetry privacy and endpoint access boundary are
prerequisites. Before first hosted creation, inspect effective Foundry
invocation permissions including inherited grants: first creation can expose
an endpoint and an `@latest` route. Serialize publication and routing; pin a
verified version and reconcile ambiguous creates before any retry.

For hosted source `c8d130d`, the image starts
`python -m order_resolution_langgraph` as UID/GID 10001 and exposes port
8088; the runtime owner reports `PORT` selects the listening port.
`GET /readiness` is process readiness only, not a dependency or security
check. Startup also starts a review-recovery worker, so the probe must use
the dedicated synthetic environment and verified recovery boundaries; it
is not a passive connectivity test. The required runtime inputs are:

| Input | Required value |
| --- | --- |
| `ORDER_RESOLUTION_API_ENDPOINT` | HTTPS API endpoint ending in `/api/internal/hosted/v1` |
| `ORDER_RESOLUTION_API_SCOPE` | `api://<verified-api-client-id>/.default` |
| `ORDER_RESOLUTION_CHECKPOINT_HOST`, `ORDER_RESOLUTION_CHECKPOINT_DATABASE`, `ORDER_RESOLUTION_CHECKPOINT_USER` | Actual PostgreSQL FQDN, checkpoint database and mapped Entra principal |
| `ORDER_RESOLUTION_CHECKPOINT_CA_FILE` | Absolute readable trusted CA bundle; the image contains `/etc/ssl/certs/ca-certificates.crt` |
| `TOOLBOX_ENDPOINT`, `TOOLBOX_BUSINESS_SERVER_LABEL` | Selected project's Toolbox MCP endpoint and business server label |

Foundry injects `FOUNDRY_PROJECT_ENDPOINT`; the runtime reads it. Do not
declare it or other reserved keys in the hosted version environment. Verify
the injected endpoint targets the selected project and matches the Toolbox
target; see the [publication contract](../docs/hosted-publication.md#4-publish-and-verify-the-final-version).

`ORDER_RESOLUTION_CHECKPOINT_PORT` defaults to 5432. Leave `AZURE_CLIENT_ID`
unset unless selecting an allowed agent identity has been verified. In Foundry,
the hosted token service defaults to the current agent instance identity and
does not permit selecting an unrelated user-assigned or project identity
([identity selection](https://learn.microsoft.com/azure/foundry/agents/concepts/hosted-agent-token-service#identity-selection)).
Verify that actual identity's effective permissions at each boundary. The
project managed identity used for
[image pulls](https://learn.microsoft.com/azure/foundry/agents/how-to/deploy-hosted-agent#required-permissions)
is a separate identity; verify its registry access without assuming a grant
is authorized.

The Toolbox endpoint must be on the selected project host and
include `?api-version=v1`; prefer a verified immutable version. Verify
platform-injected values rather than assuming a `FOUNDRY_` variable can be
overridden. The model helper is not a runtime model dependency in this
revision. Never put tokens or credentials in image layers, build arguments,
logs or committed configuration.

The reported local image ID is not a registry manifest digest. A local
comparison of its 22 source/lockfile entries against `c8d130d` found matching
content after CRLF-to-LF normalization, but different raw bytes; this does not
attest an exact-byte build or a pushed image. After a successful authorized
push, bind the selected source and actual ACR digest independently.

Provision the selected custom MCP connection and Toolbox separately from the
foundation. The [protected-summary operator payloads](protected-summary-provisioning.md)
capture the split orders-only and review/payment connections, immutable
Toolbox and Blueprint declaration/inheritance inputs for new deployments.
Once the exact Business MCP endpoint, allowed tools, connection and
delegated OBO scopes are verified and authorized, verify the connection's
user delegation, immutable Toolbox version and agent binding. Exercise
authorized and denied calls at the Business boundary; a tool being listed
does not prove user authorization. Retain the previous verified version and
route for recovery. These payloads do not authorize grants or activation;
retain the per-user persona provisioning and selected publication procedures.

### Shortest isolated live-probe sequence

**Historical first-publication design notes.** The following text preserves
the initial candidate's unresolved staging dependencies, not the current
deployment status. Use the [application runbook](applications.md) for a
separately authorized release and the acceptance table for verified outcomes.

The steps below are **not yet executable end to end**: the exact integrated
source and image must first be verified and handed over, and the application,
directory and Toolbox resources below are not created by this foundation.
Use only a fresh group and the approved scope; do not rerun an unchanged
what-if merely to poll it. The list identifies dependencies, not a proven
executable order: if identity, Toolbox and application inputs are circular,
stop until a supported, authorized bootstrap resolves them.

1. Reconcile the integrated API and hosted revisions and their image
   provenance, the reviewed foundation preview, target, cost and privileges.
   Verify the deployment design can restrict trusted user/session/call
   context to Foundry; the container does not independently authenticate
   those headers. Verify the actual ingress before workflow traffic.
2. Provision and read back the authorized foundation, then configure the
   dedicated identities and public API/Business deployment from the verified
   integrated manifest. Only after the hosted agent instance identity is
   created and verified, grant that identity its selected
   `Hosted.Workflow.Invoke` API role. Confirm exact
   callback audience, case/conversation binding and denial behavior. The
   runtime owner identifies API source `a061b27` as the matching candidate;
   the final integrated revision and image remain subject to handoff.
3. Verify PostgreSQL state, approved actual egress, FQDN and CA. The isolated
   pilot uses the actual hosted AgentIdentity mapped directly as a PostgreSQL
   service principal; its mapping and catalog grants were read back, not its
   hosted login or CRUD. The [group-mediated mapping](../docs/hosted-publication.md#1-prepare-the-isolated-app-and-database-boundary)
   is an alternative. Prepare the native checkpoint schema and only required
   permissions separately.
   All hosted workers must use that checkpoint database for per-case locking.
   Apply only the integrated API's authorized migrations, including `0014`
   when required by the selected API revision.
4. Configure the dedicated delegated Business MCP connection and Toolbox
   with the verified allowlist and per-user consent. Confirm the selected
   version and permissions before binding the host. Runtime `c8d130d`
   recognizes `verify_resume_review`, `get_order_summary` and
   `get_payment_summary`; expose only those needed for the selected cases.
   Push verified images to
   the dedicated ACR and record returned manifest digests; verify effective
   image-pull access for the Foundry project managed identity separately from
   the hosted agent instance identity.
5. Before first hosted publication, review inherited endpoint invocation
   access and establish a supported, authorized first-create boundary. A
   disabled-on-create request is not sufficient without proof of atomic
   denial and identity provisioning; do not assume a draft, route pin or
   immediate disable isolates first creation. Publish the exact integrated image
   as Responses 2.0, pin the acknowledged version and read back its identity,
   endpoint and settings.
   Reconcile any ambiguous publication before retrying.
6. Exercise the selected synthetic start and review, including delegated
   denial, actual database effects and stored/background status
   reconciliation. Check deployed recovery and sanitized exported telemetry.
   Record observed revision, image digest and each unverified boundary
   separately; readiness alone is not a live workflow pass.

## 4. Readback, telemetry and recovery

For a selected Container App rollout, record the starting revision, image
digest and serving traffic, then deploy only the reviewed compatible image
and settings. Read back the serving revision and traffic independently:

```powershell
az containerapp show --subscription $SubscriptionId --resource-group $ResourceGroup `
  --name $AppName --query '{latest:properties.latestRevisionName,ready:properties.latestReadyRevisionName,traffic:properties.configuration.ingress.traffic}' --output json
az containerapp revision show --subscription $SubscriptionId --resource-group $ResourceGroup `
  --name $AppName --revision $ObservedRevision --output json
```

Verify selected authenticated and denial cases, database effects, response
and approval behavior, and sanitized exported telemetry on the actual source
and deployment revision. A healthy endpoint, local fixture or successful
resource deployment alone is not end-to-end, security or telemetry evidence.
Do not expose prompts, tokens, SQL parameters or customer data in logs.

For an authorized image-only rollback, first assess active cases, approvals,
schema and mixed-version compatibility. Use the exact previously observed
compatible digest for the selected app; read back the serving image, traffic
and health after the change:

```powershell
az containerapp update --subscription $SubscriptionId --resource-group $ResourceGroup `
  --name $AppName --image $PriorDigestRef
```

This does not restore routes, Toolbox pins, registrations, grants, database
or checkpoint state. A route or database recovery is a distinct, scoped
operation; reconcile actual state and assess data loss first. Never delete
resource groups, identities or data as routine rollback. Teardown requires
separate explicit authorization.
