# Deploy Order Resolution

## New isolated environment: foundation checkpoint

The existing-POC procedure below is not a clean-environment runbook. For a
separately approved new environment, obtain a budget and region/model quota
assessment, confirm fresh resource and directory names, and use one cloud-write
owner. Create the API and SPA registrations with unique `-ApiDisplayName` and
`-SpaDisplayName` values using `azure/configure-entra.ps1`; inspect exact
identities and permissions before `-Apply`. A directory administrator and
users complete their own consent and MFA. An interrupted or unconfirmed
create requires reconciliation, not replay.

Create a private JSON ARM parameter file for `infra/main.bicep` containing
`environmentName`, `resourceGroupName`, `location`, `apiEntraClientId`,
`apiEntraAppIdUri`, `spaEntraClientId`, `postgresAdministratorObjectId`,
`postgresAdministratorPrincipalName`, and the appropriate
`postgresAdministratorPrincipalType`. Leave `appDeployment` absent for the
foundation. Check the target and parameter file with
`azure/what-if.ps1 -Location <region> -ParameterFile <private-file>`, then only
an authorized owner may perform the reviewed subscription deployment. Verify
the resulting resource IDs and planned domain privately; the planned app FQDNs
are not evidence that ingress exists. Provisioning can incur ongoing charges.

Use HTTPS-only API ingress with the existing Entra configuration in FastAPI.
Do not configure Container Apps Easy Auth. FastAPI and the cohosted Business
service enforce their existing token and authorization checks. An incremental
deployment does not remove a previously configured `authConfigs/current`;
verify its absence on the selected API. Do not remove it from another
environment as part of this deployment.

For the app deployment, pass the verified Blueprint
`api://<client-id>/access_agent` scope as `appDeployment.reviewBlueprintScope`
and include that exact value in the comma-separated
`appDeployment.oboAllowedScopes` list. Set the top-level `approvalMode` to
`app_users` only for the authorized isolated synthetic POC, including on
redeploy; otherwise keep the `assigned_reviewer` default.

For selected hosted order and payment summary requests, set
`appDeployment.hostedToolsEnabled: true` once migrations 0010-0012 and the
API runtime grants are in place. Keep both existing API tool flags in sync.
The existing `/api/order-tools` mount remains authenticated, and the delegated
Toolbox still calls `/api/business/mcp`.

If PostgreSQL provisioning stops at a `ServerIsBusy` configuration write,
inspect the terminal deployment operations rather than replaying provisioning.
Check the server is `Ready` and has the intended Entra administrator,
`require_secure_transport=on`, and `ssl_min_protocol_version=TLSv1.2`.
If Azure's effective settings already meet those requirements, do not write
them again. Recover only the confirmed missing database with its original
charset and collation, then read it back. A partially recovered resource
group does not change the original deployment's failed status.

**Not an end-to-end bootstrap yet:** image-mode hosted publication requires an
existing fixed route; initial publication, Blueprint/connection creation,
reader identity and database permissions, and the complete API/Toolbox/route
ordering require further implementation and verification.

Foundry [activates an endpoint on agent creation](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-agent)
and defaults to the latest version. Before any separately authorized first
create, verify effective endpoint invocation access, including inherited
[Azure RBAC](https://learn.microsoft.com/en-us/azure/foundry/concepts/rbac-foundry)
at the project, account, resource group, subscription and management group
scopes. An isolated resource group does not remove inherited grants. Do not
create if principals outside the approved bootstrap boundary can invoke, or if
the plan requires the endpoint to remain unavailable even to those principals.
Pinning changes default routing, not invocation authorization. A draft, a
404 from a versions lookup, or an authorization change after creation is not
proof that the initial create is isolated.

PostgreSQL scripts
leave unrelated and stale firewall rules untouched. They create a uniquely
named operator rule, read it back, and remove only that unchanged acknowledged
rule. If creation, readback, or deletion is uncertain, reconcile it manually
before retrying. These local safeguards are not Azure what-if, deployment,
smoke, or security evidence.

## Existing POC

Select components and operations in the approved task plan. The
[deployment record](plan.md) retains evidence for the existing POC.
[`../azure.yaml`](../azure.yaml) and [`../infra`](../infra)
describe provisioning for a new environment; do not provision or reconcile
the infrastructure template against the existing POC as part of an image roll.

1. Select and verify the existing subscription, resource group, apps, registry
   and Foundry project with `azure/preflight.ps1` and Azure CLI. Record each
   affected starting revision and image digest and the fixed Foundry route.
   Assess unresolved cases and mixed revisions before changing traffic.
2. Build only affected images from the Golden Path root. API uses
   `backend/Dockerfile`; SPA uses `frontend/Dockerfile` with the approved public
   Entra build inputs. Set `API_UPSTREAM_SCHEME=https` and `API_UPSTREAM_HOST`
   to the existing API ingress hostname when rolling the SPA. Nginx uses
   that hostname for TLS verification and preserves the API request path.
   Verify the images, push to the approved registry, and record the digests.
3. Check that PostgreSQL is running. Confirm the two passwordless runtime
   logins and their effective permissions. Attach a separately authorized
   reader managed identity and create its Entra-mapped role if missing. Run
   `azure/migrate.ps1 -Apply` only when selected, with the schema owner and a
   private values file containing `AZURE_BUSINESS_DATABASE_READER_ROLE`.
   [`azure/database-grants.sql`](azure/database-grants.sql) grants only named
   tables; it does not revoke permissions from existing workloads. Resolve
   broader legacy grants separately after identifying their consumers. Set
   `BUSINESS_DATABASE_DSN` and `BUSINESS_DATABASE_MI_CLIENT_ID` using the verified
   reader role and identity; do not substitute the API writer.
4. Publish a hosted update only if selected, using
   `foundry/publish_order_resolution_hosted.py --help`. Use a stable operation
   ID and a digest-pinned candidate with the expected fixed route. Publication
   is not a route change. Reconcile an ambiguous create with `--reconcile-only`
   and the same original inputs; never repeat the create to poll it.
5. Update only the selected Container App's image and authorized settings
   using Azure CLI; verify the active revision and image before accepting it.
   Do not pass secrets or private evidence through build args or tracked files.
   Smoke and verify approved synthetic scenarios with their intended identities.

For recovery, `azure/rollback.ps1` restores images only, not routes, settings, or
schema. Reconcile uncertain writes, verify compatibility, and never replay a
business effect just because its acknowledgment was lost.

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
IDs and the exact user's object ID, supplied privately. For a missing grant:

```powershell
$filter = "clientId eq '$ClientServicePrincipalId' and resourceId eq '$ResourceServicePrincipalId' and consentType eq 'Principal' and principalId eq '$UserObjectId'"
$grantUrl = 'https://graph.microsoft.com/v1.0/oauth2PermissionGrants'
$lookup = $grantUrl + '?$filter=' + [uri]::EscapeDataString($filter)
$raw = az rest --method GET --url $lookup --output json --only-show-errors
if ($LASTEXITCODE -ne 0) { throw 'Grant inspection failed.' }
$existing = @(($raw | ConvertFrom-Json).value)
if ($existing.Count -ne 0) { throw 'Inspect the existing exact-principal grant before updating.' }
$grantBody = @{
    clientId = $ClientServicePrincipalId
    resourceId = $ResourceServicePrincipalId
    consentType = 'Principal'
    principalId = $UserObjectId
    scope = $RequiredScopes
}
$bodyPath = Join-Path ([System.IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString() + '.json')
try {
    $grantBody | ConvertTo-Json -Compress | Set-Content -LiteralPath $bodyPath -Encoding utf8NoBOM
    az rest --method POST --url $grantUrl --headers 'Content-Type=application/json' --body "@$bodyPath" --output none --only-show-errors
    if ($LASTEXITCODE -ne 0) { throw 'Grant outcome not confirmed; inspect before retrying.' }
}
finally {
    Remove-Item -LiteralPath $bodyPath -Force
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
and compare all unrelated principal/scope pairs after each change.

The existing shared review/payment connection requests both second-hop scopes,
including during discovery. Granting only `Payments.Read` does not satisfy
that connection. Neither scope assigns `Order.Supervisor`; payment reads and
high-risk approvals still enforce that role at the Business API.
For an existing principal grant, inspect its exact scopes and update that grant
instead of creating another. Preserve unrelated existing scopes:

```powershell
# VerifiedGrantId identifies this exact client/resource/user Principal grant.
# VerifiedScopeUnion contains its existing scopes plus the selected required scopes.
$grantBody = @{ scope = $VerifiedScopeUnion } | ConvertTo-Json -Compress
az rest --method PATCH --url "https://graph.microsoft.com/v1.0/oauth2PermissionGrants/$VerifiedGrantId" --body $grantBody
```

Read back the exact client, resource, principal, consent type and scopes after
each acknowledged change. Reconcile an unknown outcome before another write.
Do not grant `AllPrincipals`, replace another user's grant, or assign a payment
role merely to make a negative case pass. A payment scope permits requesting
the operation; the Business API still requires `Order.Supervisor` and the
case binding. If the signed-in operator cannot perform scoped consent,
leave that operation for an authorized administrator and continue other work.

## Delegated Business Toolbox

The `order-resolution-delegated-review` service in `../azure.yaml` owns the
exact review/payment tool allowlist. It uses an existing project connection;
it does not grant users Business roles or consent. Set the selected project's
Foundry endpoint, `ORDER_RESOLUTION_BUSINESS_MCP_ENDPOINT` and
`ORDER_RESOLUTION_BUSINESS_CONNECTION` in the private azd environment.
Verify that connection uses `AgentOnBehalfOfUser` and the selected Business
MCP endpoint (`https://<api-host>/api/business/mcp`) before deploying. The
application's `BUSINESS_RESOURCE_URL` is the mount (`/api/business`), not
the MCP transport target.

From the Golden Path root, deploy only that service with
`azd deploy order-resolution-delegated-review --no-prompt`. Do not run
`azd provision` against an existing POC. Read back the resulting immutable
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
