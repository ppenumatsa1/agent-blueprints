# Deploy Order Resolution

Use the [deployment flow](deployment-flow.md) to select the new-foundation
or existing-environment path. This page owns the operator commands. Execute
only operations and dependencies selected in the approved plan and covered by
scoped authorization; the [historical deployment record](plan.md) is neither
instructions nor authorization. Run PowerShell commands from the Golden Path
root unless noted. `$` variables are verified operator-supplied values, not
values to infer from examples. Keep IDs, credentials, connection strings,
parameters and evidence private. Use PowerShell 7, Azure CLI, and the
operation-specific tools listed below. Run only the selected commands, inspect
their results before continuing, and stop dependent work after a failed or
unconfirmed command.

## Scope and preflight

Use an already authenticated authorized principal. Check the selected
subscription, tenant, operator, region and required providers without changing
the active subscription:

```powershell
.\deployment\azure\preflight.ps1 -DeploymentMode AzureCli -SubscriptionId $SubscriptionId `
  -TenantId $TenantId -ExpectedUser $ExpectedUser -Location $Location
```

Privately verify actual resource IDs, identities, registry and targets before
any write; management-plane visibility does not prove data-plane privileges.
Record affected starting app revisions, traffic, images and fixed Foundry
route, and assess active cases and mixed-revision compatibility. Check
database, model and identity dependencies only when selected or needed by the
operation. Do not quiesce or drain traffic unless needed and authorized.

Azure script `-ValuesFile` parameters in Azure CLI mode expect a private flat
JSON object, **not** an ARM parameters file. Supply `AZURE_SUBSCRIPTION_ID`,
`AZURE_TENANT_ID`, `AZURE_EXPECTED_USER`, `AZURE_LOCATION` and the target
keys read by the selected script. `-DeploymentMode Azd` instead reads the
selected azd environment. Do not mix these inputs or use azd provisioning for
an existing rollout.

## New isolated environment: foundation checkpoint

This is not a complete clean-environment bootstrap. Verify a budget and
region/model quota, choose fresh names and one cloud-write owner, and use
the [infrastructure guide](../infra/README.md) for offline Bicep validation.
Check the exact API and SPA registration names first. The script without
`-Apply` checks existing state and may stop when an expected object is absent;
it is not an end-to-end preview. Confirm missing objects and scope, then add
`-Apply` only for authorized directory changes:

```powershell
.\deployment\azure\configure-entra.ps1 -SubscriptionId $SubscriptionId -TenantId $TenantId `
  -ExpectedUser $ExpectedUser -Location $Location -ApiDisplayName $ApiDisplayName `
  -SpaDisplayName $SpaDisplayName
```

The authorized administrator and users complete their own consent and MFA.
Inspect exact returned IDs and existing permissions; reconcile an interrupted
or unconfirmed create before more writes. Later, if selected, the script's
`-FrontendRedirectUri`, `-HostedServicePrincipalObjectId` and
`-OperatorObjectId` parameters target the exact observed redirect, hosted
service principal and operator. Review those changes separately.
The operator option targets both `Workflow.Approver` and `Acceptance.Operator`;
do not use it as a generic one-role reviewer setup.

Create a private ARM JSON parameter file for [`infra/main.bicep`](../infra/main.bicep)
with `environmentName`, `resourceGroupName`, `location`, `apiEntraClientId`,
`apiEntraAppIdUri`, `spaEntraClientId`, `postgresAdministratorObjectId`,
`postgresAdministratorPrincipalName` and `postgresAdministratorPrincipalType`.
Omit `appDeployment` for the foundation. Preview before the separately
authorized subscription write:

```powershell
.\deployment\azure\what-if.ps1 -Location $Location -ParameterFile $ParameterFile `
  -SubscriptionId $SubscriptionId -TenantId $TenantId -ExpectedUser $ExpectedUser `
  -DeploymentName $PreviewName
```

After reviewing the preview and confirming the authorized target and changes:

```powershell
az deployment sub create --subscription $SubscriptionId --name $DeploymentName `
  --location $Location --template-file .\infra\main.bicep --parameters "@$ParameterFile"
```

Inspect resulting resource IDs and database state privately. The planned
Container Apps FQDNs do not establish that apps or ingress exist.
Provisioning can incur continuing charges. If PostgreSQL fails at
`ServerIsBusy`, inspect terminal operations and effective server settings
using [operations](operations.md#troubleshooting), not replay of the template.

Before any separate first hosted create, verify effective endpoint invocation
including inherited [Azure RBAC](https://learn.microsoft.com/en-us/azure/foundry/concepts/rbac-foundry)
at project, account, resource group, subscription and management group scopes.
[Foundry activates an endpoint on agent creation](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-agent)
and defaults to the latest version. Do not create if principals outside the
approved bootstrap boundary could invoke, or if the plan requires the
endpoint to remain unavailable to everyone. Neither an isolated resource
group, a versions lookup returning `404`, a fixed route nor a later grant
change proves first-create isolation.

The foundation does not create the Blueprint/connection, first hosted
version and fixed route, or ready API/Toolbox dependencies. The complete
ordering and permissions remain manual and unverified as an end-to-end
bootstrap. Only in an authorized app deployment with these dependencies
resolved, use the `appDeployment` inputs in the [infrastructure guide](../infra/README.md).
Use HTTPS-only API ingress with FastAPI auth; do not enable Container Apps
Easy Auth, and verify the absence of any residual `authConfigs/current` on the
selected API. Incremental Bicep does not remove it. For selected hosted
reads, enable the paired API tool flags only after migrations 0010–0012 and
their runtime grants are verified. Preserve the approved `approvalMode` on
redeploy and the exact Blueprint scope in the OBO allowlist. See
[identity flow](../docs/identity-flow.md) and [data and state](../docs/data-and-state.md).

## Existing POC

Do not reprovision or reconcile the subscription template against the existing
POC as part of an image roll. Use only the selected sections below. Independently
read back affected resources after each change; stop dependent writes on an
unresolved error, without blocking unrelated authorized work.

### Build and push selected images

Use a clean export of the selected source. Docker builds the API and the SPA
from the Golden Path root. Build and push only the selected image(s). `$ImageTag`
is a fresh tag and `$RegistryServer` is the verified login server of
`$RegistryName`. SPA arguments contain public configuration only:

```powershell
docker build --platform linux/amd64 -f .\backend\Dockerfile `
  -t "$RegistryServer/${ApiRepository}:$ImageTag" .
```

```powershell
docker build --platform linux/amd64 -f .\frontend\Dockerfile `
  --build-arg "VITE_ENTRA_TENANT_ID=$TenantId" `
  --build-arg "VITE_ENTRA_SPA_CLIENT_ID=$SpaClientId" `
  --build-arg "VITE_ENTRA_API_APP_ID_URI=$ApiAppIdUri" `
  -t "$RegistryServer/${WebRepository}:$ImageTag" .
```

The hosted image uses a separate generated build context, not the raw
`hosted-agent` directory. From the candidate root use Python 3.13; the local
packaging step makes the archive and a **new** context directory outside the
project. Its parent must already exist. Both are private and credential-free:

```powershell
python .\deployment\foundry\publish_order_resolution_hosted.py . `
  --archive $HostedArchive --container-context $HostedContext
docker build --platform linux/amd64 -t "$RegistryServer/${HostedRepository}:$ImageTag" $HostedContext
```

After the selected [image checks](../verification/README.md#isolated-checks),
push only if authorized. Set `$Repository` to each selected image repository,
not an arbitrary existing tag:

```powershell
az acr login --name $RegistryName --subscription $SubscriptionId
if ($LASTEXITCODE -ne 0) { throw 'Registry authentication failed.' }
docker push "$RegistryServer/${Repository}:$ImageTag"
if ($LASTEXITCODE -ne 0) { throw 'Push not confirmed; inspect registry state before another write.' }
az acr repository show --name $RegistryName --subscription $SubscriptionId `
  --image "${Repository}:$ImageTag" --query digest --output tsv
```

Use the verified `registry/repository@sha256:…` references for deployment.
Record binding from the selected build and separately observe the running
image. Registry metadata, a tag, digest or producer label alone proves
neither. Do not pass secrets through build arguments or include private
configuration/evidence in any build context.

### Selected database preparation or migration

Check server readiness, TLS and the two passwordless runtime logins and
effective permissions. Use the candidate migration inspector and a permitted
connection on an already approved network path; never use `migrate.ps1` for
inspection. From `backend` with locked dependencies and approved `DATABASE_URL`
or `MIGRATION_DATABASE_URL` and verified TLS:

```powershell
uv run --locked python -m app.order_resolution.migrations inspect-existing
uv run --locked python -m app.order_resolution.migrations inspect-tooling
uv run --locked python -m app.order_resolution.migrations inspect-hosted-tools
uv run --locked python -m app.order_resolution.migrations inspect-checkpoints
```

Select only checks applicable to the intended features: existing event and
approval schema (0007–0009), tooling (0010–0011), hosted tooling (0012) or
checkpoints (0013). These inspections show installed schema, not the
effective writer or reader privilege set.
Verify their Entra mappings and grants separately from an authorized data
plane. If the selected API needs a separate Business reader attached or a
login mapped, resolve those explicitly; do not substitute the API writer.
`configure-postgres.ps1` needs an existing API Container App, a supported
`psql` with `sslrootcert=system`, and an authorized PostgreSQL Entra
administrator. It can create permanent per-outbound-IP rules and map both
runtime roles; it does not attach an identity to the app. `migrate.ps1`
needs the schema owner, candidate backend environment and a public operator
IPv4; it runs platform and Order Resolution upgrades, initializes hosted
checkpoints, and applies grants. These are separate, write-enabled operations:

```powershell
.\deployment\azure\configure-postgres.ps1 -Apply -DeploymentMode AzureCli `
  -ValuesFile $ValuesFile -OperatorIp $OperatorIp
```

```powershell
.\deployment\azure\migrate.ps1 -Apply -DeploymentMode AzureCli `
  -ValuesFile $ValuesFile -OperatorIp $OperatorIp
```

Their private values include `AZURE_RESOURCE_GROUP`, `AZURE_POSTGRES_SERVER_NAME`,
`AZURE_POSTGRESQL_HOST`, `AZURE_POSTGRES_ADMIN_PRINCIPAL_NAME`,
`AZURE_API_IDENTITY_NAME` and `AZURE_BUSINESS_DATABASE_READER_ROLE`. Add
`AZURE_API_CONTAINER_APP_NAME`, `AZURE_API_IDENTITY_PRINCIPAL_ID` and
`AZURE_BUSINESS_READER_PRINCIPAL_ID` for role mapping;
`AZURE_POSTGRESQL_DATABASE` for migration. Verify the reader role and
`BUSINESS_DATABASE_DSN` and `BUSINESS_DATABASE_MI_CLIENT_ID` settings.
[`database-grants.sql`](azure/database-grants.sql) grants named privileges,
not a repair for overly broad existing grants; assess their consumers
separately. Use a schema owner only for authorized preparation, never for
ordinary runtime writes. Do not reapply compatible migrations or assume
rollback undoes a migration.

The checkpoint upgrade in the wrapper checks the administrator used by the
wrapper. The checked-in grant file gives the runtime writer checkpoint
`SELECT`, `INSERT` and `UPDATE`, not the `DELETE` checked by
`upgrade-checkpoints` when pointed at that writer. A successful wrapper
does not prove runtime checkpoint privileges. If the selected operation
requires a missing privilege, stop and reconcile the exact requirement
before proceeding; do not add broader grants by default.

Temporary operator rules are uniquely named, read back, and removed only if
acknowledged and unchanged. Leave stale or unrelated firewall rules alone.
Reconcile ambiguous creation, readback or deletion before another write.
Do not bypass TLS or open broad access to make an inspection succeed.

If synthetic records are missing and seed work is separately selected and
authorized, use the candidate backend from `backend` with a verified,
appropriately scoped seed connection (`DATABASE_URL`):

```powershell
uv run --locked python -m app.order_resolution.seed_demo_data --tenant-id $TenantId --confirm-authorized
```

The seed validates existing values and stops on conflicts; do not overwrite
existing records or run it against nonsynthetic data.

### Selected hosted publication

Use the [pinned hosted SDK environment](../docs/development.md#hosted-agent-environment)
and a single publication owner. Provide
`FOUNDRY_PROJECT_ENDPOINT`, `FOUNDRY_PROJECT_ID`,
`AZURE_AI_MODEL_DEPLOYMENT_NAME`, `APPLICATIONINSIGHTS_CONNECTION_STRING`,
`SOURCE_REVISION`, `DEPLOYMENT_REVISION`, `ORDER_RESOLUTION_API_ENDPOINT`
(HTTPS, ending in `/api/internal/hosted/v1`), `ORDER_RESOLUTION_API_SCOPE`
(`api://…/.default`), and bounded `ORDER_RESOLUTION_API_TIMEOUT_SECONDS`
in the private process environment. The
[publisher](foundry/publish_order_resolution_hosted.py) validates optional
workflow flags; delegated review also needs the immutable `TOOLBOX_ENDPOINT`
from the selected [Toolbox](#delegated-business-toolbox). Image mode validates
runtime inputs but omits platform-reserved project/monitoring values from the
definition; verify the platform injects what the image needs. Verify registry
pull and hosted runtime identities separately.

Current image publication requires an existing concrete 100% fixed route.
Use `--image-reference` and `--expected-route-version` together with a
stable `$OperationId`. Use the exact same source and archive digest as
packaging, with a private archive path; the publisher regenerates it:

```powershell
python .\deployment\foundry\publish_order_resolution_hosted.py . --archive $HostedArchive `
  --publish --image-reference $HostedDigestRef --expected-route-version $ExpectedRouteVersion `
  --agent-name $HostedAgentName --operation-id $OperationId --require-active
```

The existing **source** mode is a different operation: if separately selected
and authorized, use the same publisher with `--publish` and without either
image/route argument. It submits a ZIP for remote build, does **not** check
the route, and can expose a newly created version on an `@latest` endpoint.
It is not a fallback for a failed image publish or an automatic first-create
step. Packaging without `--publish` makes local artifacts only.

Image-mode routing checks and creation are not atomic; serialize conflicting
writes. Publication does not promote the fixed route. For unknown creation
or an acknowledged version awaiting readiness, append `--reconcile-only`
to the original publication command with the same operation ID and inputs.
This reads Foundry state, not another create. A missing or ambiguous match
does not prove absence; stop for manual reconciliation, not replay.

### Selected Container Apps image update

Before the write, read the current revision, traffic and image. Apply only the
selected image and explicitly authorized settings. Use `$AppName` and
`$DigestRef` for one app at a time:

```powershell
az containerapp show --subscription $SubscriptionId --resource-group $ResourceGroup `
  --name $AppName --query '{latest:properties.latestRevisionName,ready:properties.latestReadyRevisionName,traffic:properties.configuration.ingress.traffic}'
```

```powershell
az containerapp update --subscription $SubscriptionId --resource-group $ResourceGroup `
  --name $AppName --image $DigestRef
```

Then independently identify `$ObservedRevision` from the serving state:

```powershell
az containerapp revision show --subscription $SubscriptionId --resource-group $ResourceGroup `
  --name $AppName --revision $ObservedRevision `
  --query '{active:properties.active,health:properties.healthState,image:properties.template.containers[0].image}'
```

Read the app and serving traffic again, not just the revision named by the
update command. Preserve identities, secret references, networking and
unrelated settings. For an authorized SPA upstream correction, include
`--set-env-vars "API_UPSTREAM_SCHEME=https" "API_UPSTREAM_HOST=$ApiIngressHost"`
in that SPA update only; the HTTPS host is the actual ingress hostname with
no scheme/path/port. Nginx verifies upstream TLS against it and preserves
the request path. Use [verification](../verification/README.md) for selected
smoke and functional checks and [operations](operations.md) for recovery.

### Selected hosted route change

After publication and compatibility checks, a separately selected route change
can use the native Projects SDK merge-patch below. Supply the verified project,
agent name, expected starting version and acknowledged active target through
process environment. This changes only the selector, not endpoint consent,
authorization schemes, identities or protocol configuration.

```python
import os
from azure.ai.projects import AIProjectClient
from azure.identity import AzureCliCredential

name = os.environ["HOSTED_AGENT_NAME"]
expected = os.environ["EXPECTED_HOSTED_ROUTE_VERSION"]
target = os.environ["TARGET_HOSTED_ROUTE_VERSION"]
selector = {"version_selection_rules": [
    {"type": "FixedRatio", "agent_version": target, "traffic_percentage": 100}
]}
with AIProjectClient(
    endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=AzureCliCredential()
) as project:
    before = project.agents.get(agent_name=name).agent_endpoint.as_dict()
    rules = before["version_selector"]["version_selection_rules"]
    if rules != [{"type": "FixedRatio", "agent_version": expected, "traffic_percentage": 100}]:
        raise RuntimeError("The fixed route changed; reconcile before writing.")
    if project.agents.get_version(agent_name=name, agent_version=target).status != "active":
        raise RuntimeError("The selected target is not active.")
    project.agents.update_details(
        agent_name=name, body={"agent_endpoint": {"version_selector": selector}}
    )
    after = project.agents.get(agent_name=name).agent_endpoint.as_dict()
    if after != {**before, "version_selector": selector}:
        raise RuntimeError("Route readback differs; reconcile without repeating the patch.")
    print("Fixed route and preserved endpoint configuration verified.")
```

Use one routing owner: the read and patch are not atomic. After interruption or
an unknown write outcome, read the authoritative agent endpoint first. Do not
repeat the patch to poll it, or assume restoring an image also restores a route.

### Selected per-user delegated consent

Inspect grants by client, resource, **consent type and principal**; application
permissions and role assignments are not delegated consent. Use Microsoft
Graph through the authenticated CLI with verified service-principal object
IDs and the exact user's object ID, supplied privately. `$GrantBodyPath`
must be a new file in a restricted directory outside the project. Begin
with read-only inspection:

```powershell
$filter = "clientId eq '$ClientServicePrincipalId' and resourceId eq '$ResourceServicePrincipalId' and consentType eq 'Principal' and principalId eq '$UserObjectId'"
$grantUrl = 'https://graph.microsoft.com/v1.0/oauth2PermissionGrants'
$lookup = $grantUrl + '?$filter=' + [uri]::EscapeDataString($filter)
$raw = az rest --method GET --url $lookup --output json --only-show-errors
if ($LASTEXITCODE -ne 0) { throw 'Grant inspection failed.' }
$existing = @(($raw | ConvertFrom-Json).value)
```

Use the POST only for a confirmed missing grant. Resolve duplicates or
ambiguous results manually:

```powershell
if ($existing.Count -ne 0) { throw 'This command is for a missing grant only.' }
$grantBody = @{
    clientId = $ClientServicePrincipalId
    resourceId = $ResourceServicePrincipalId
    consentType = 'Principal'
    principalId = $UserObjectId
    scope = $RequiredScopes
}
if (Test-Path -LiteralPath $GrantBodyPath) { throw 'Use a new private body path.' }
try {
    $grantBody | ConvertTo-Json -Compress | Set-Content -LiteralPath $GrantBodyPath -Encoding utf8NoBOM
    az rest --method POST --url $grantUrl --headers 'Content-Type=application/json' --body "@$GrantBodyPath" --output none --only-show-errors
    if ($LASTEXITCODE -ne 0) { throw 'Grant outcome not confirmed; inspect before retrying.' }
}
finally {
    if (Test-Path -LiteralPath $GrantBodyPath) { Remove-Item -LiteralPath $GrantBodyPath -Force }
}
az rest --method GET --url $lookup --output json --only-show-errors
```

For the first hop, the client is `$ApiServicePrincipalId`, the resource is
`$BlueprintServicePrincipalId`, and `$RequiredScopes` is `access_agent`.
For the second, the client is `$HostedServicePrincipalId`, the resource is
`$ApiServicePrincipalId`, and scopes are `workflow.approve Payments.Read`.
Directory audit confirmed that the observed `az ad app permission grant`
helper removed existing client/resource grants before adding its selected
principal. Do not use that helper to
add another user to these shared clients; an acknowledged grant alone does
not prove other users' grants were preserved. Record the starting grant set
and compare all unrelated principal/scope pairs after each change, following
pagination when enumerating grants.

The existing shared review/payment connection requests both second-hop scopes,
including during discovery. Granting only `Payments.Read` does not satisfy
that connection. Neither scope assigns `Order.Supervisor`; payment reads and
high-risk approvals still enforce that role at the Business API.
For an existing principal grant, inspect its exact scopes and update that grant
instead of creating another. Preserve unrelated existing scopes:

```powershell
# VerifiedGrantId identifies this exact client/resource/user Principal grant.
# VerifiedScopeUnion contains its existing scopes plus the selected required scopes.
if (Test-Path -LiteralPath $GrantBodyPath) { throw 'Use a new private body path.' }
try {
    @{ scope = $VerifiedScopeUnion } | ConvertTo-Json -Compress |
        Set-Content -LiteralPath $GrantBodyPath -Encoding utf8NoBOM
    az rest --method PATCH --url "$grantUrl/$VerifiedGrantId" `
        --headers 'Content-Type=application/json' --body "@$GrantBodyPath" --output none --only-show-errors
    if ($LASTEXITCODE -ne 0) { throw 'Grant outcome not confirmed; inspect before retrying.' }
}
finally {
    if (Test-Path -LiteralPath $GrantBodyPath) { Remove-Item -LiteralPath $GrantBodyPath -Force }
}
az rest --method GET --url $lookup --output json --only-show-errors
```

Read back the exact client, resource, principal, consent type and scopes after
each acknowledged change. Reconcile an unknown outcome before another write.
Do not grant `AllPrincipals`, replace another user's grant, or assign a payment
role merely to make a negative case pass. A payment scope permits requesting
the operation; the Business API still requires `Order.Supervisor` and the
case binding. If the signed-in operator cannot perform scoped consent,
leave that operation for an authorized administrator and continue other work.

### Optional generic development reviewer

Do not create a reviewer for shared-user `app_users` just to simulate
independence. If the selected assigned-reviewer case needs a distinct actor,
prefer an existing authorized synthetic identity and only the required
`Workflow.Approver` role. For optional development provisioning, the
[reviewer tool](identity/reconcile_reviewer.py) owns a credential-free preview,
read-only inspection and explicit apply:

```powershell
python .\deployment\identity\reconcile_reviewer.py --enable
$ReviewerTarget = @('--tenant-id', $TenantId, '--api-client-id', $ApiClientId,
  '--requester-id', $RequesterId, '--reviewer-upn', $ReviewerUpn)
python .\deployment\identity\reconcile_reviewer.py --enable --inspect --confirm-isolated-development @ReviewerTarget
python .\deployment\identity\reconcile_reviewer.py --enable --apply --confirm-isolated-development @ReviewerTarget --journal $ReviewerJournal
```

Verify adoption and existing assignments; pass `--expected-reviewer-id` for
the exact existing identity when adopting it. Keep the journal private
outside the project, and reconcile ambiguous changes from that journal.
Users complete their own credential and MFA steps; two accounts controlled by
one person are not independent human review. See [identity flow](../docs/identity-flow.md).

## Delegated Business Toolbox

The `order-resolution-delegated-review` service in [`azure.yaml`](../azure.yaml)
allows only `verify_resume_review` and `get_payment_summary`. It uses an
existing project connection; its transport approval setting does not grant
users Business roles, consent or case-level approval. Use the selected private
azd environment and exact verified values below.
Verify that connection uses `AgentOnBehalfOfUser` and the selected Business
MCP endpoint (`https://<api-host>/api/business/mcp`) before deploying. The
application's `BUSINESS_RESOURCE_URL` is the mount (`/api/business`), not
the MCP transport target.

From the Golden Path root, deploy only that service with
the command below. Do not run `azd provision` against an existing POC.

```powershell
azd env set AZURE_AI_PROJECT_ENDPOINT $FoundryProjectEndpoint
if ($LASTEXITCODE -ne 0) { throw 'Could not set the selected project endpoint.' }
azd env set ORDER_RESOLUTION_BUSINESS_MCP_ENDPOINT $BusinessMcpEndpoint
if ($LASTEXITCODE -ne 0) { throw 'Could not set the selected Business MCP endpoint.' }
azd env set ORDER_RESOLUTION_BUSINESS_CONNECTION $BusinessConnection
if ($LASTEXITCODE -ne 0) { throw 'Could not set the selected Business connection.' }
```

After verifying resolved values and credential context:

```powershell
azd deploy order-resolution-delegated-review --no-prompt
```

Read back the resulting immutable
version and its exact allowlist before updating a dependent hosted version's
`TOOLBOX_ENDPOINT`; promotion of a default does not change pinned consumers.
An interrupted create must be reconciled against the remote version list
before another deployment. Keep the old pinned versions for rollback.

If azd and Azure CLI resolve different signed-in principals, verify the CLI
principal has the existing scoped access before using the supported
`azd config set auth.useAzCliAuth true` setting. Preserve its previous value
and restore it after the selected command (or unset it if previously absent).
This selects credentials; it does not grant access. Do not add roles merely
to make a different cached identity work. See the
[azd authentication reference](https://github.com/Azure/azure-dev/blob/main/cli/azd/docs/authentication.md).
