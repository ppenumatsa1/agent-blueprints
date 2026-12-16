# Isolated Azure operations

This is a **foundation candidate, not an end-to-end deployment**. There is
no verified hosted image or complete application deployment manifest in this
branch. Do not provision until the selected hosted probe, authenticated
caller and thread binding, PostgreSQL managed-identity/TLS access, target,
cost and full what-if are verified. The local synthetic probe is not a
deployable host.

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

For orientation only, the runtime owner reported these **provisional** inputs
at source `657a6b5`: `ORDER_RESOLUTION_API_ENDPOINT`,
`ORDER_RESOLUTION_API_SCOPE`, `ORDER_RESOLUTION_CHECKPOINT_HOST`,
`ORDER_RESOLUTION_CHECKPOINT_DATABASE`, `ORDER_RESOLUTION_CHECKPOINT_USER`,
`ORDER_RESOLUTION_CHECKPOINT_CA_FILE`, `ORDER_RESOLUTION_CHECKPOINT_PORT`,
optional `AZURE_CLIENT_ID`, `FOUNDRY_PROJECT_ENDPOINT`, `TOOLBOX_ENDPOINT`,
`TOOLBOX_BUSINESS_SERVER_LABEL` and `AZURE_AI_MODEL_DEPLOYMENT_NAME`.
That source has no deployable packaging or startup entry point, and its model
helper is not integrated. Verify the final contract and platform-injected
values against the selected runtime revision; do not assume a `FOUNDRY_`
variable can be overridden. Never put tokens or credentials in image layers,
build arguments, logs or committed configuration.

The selected custom MCP connection and Toolbox are not yet provisioned.
Once the exact Business MCP endpoint, allowed tools, connection and
delegated OBO scopes are implemented and authorized, verify the connection's
user delegation, immutable Toolbox version and agent binding. Exercise
authorized and denied calls at the Business boundary; a tool being listed
does not prove user authorization. Retain the previous verified version and
route for recovery. No generic Toolbox creation or grant command is provided
until these inputs are established.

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
