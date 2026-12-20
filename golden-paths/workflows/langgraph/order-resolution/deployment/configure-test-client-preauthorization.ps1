#Requires -Version 7.2
<#
.SYNOPSIS
Reconciles the delegated API test client's pre-authorization on the LangGraph API app.

.DESCRIPTION
Implements the Factory delegated API test authentication standard
(factory/standards/delegated-api-test-authentication.md) for this Golden Path.
The default is a read-only preview. -Apply writes only the listed change to
api.preAuthorizedApplications. -Revoke previews, or with -Apply performs, the
scoped rollback that removes only the named test client's entry.

The script never creates or assigns roles, service principals, secrets or consent,
never grants a scope the API does not own, and never prints a token.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)][guid]$SubscriptionId,
    [Parameter(Mandatory)][string]$ResourceGroup,
    [Parameter(Mandatory)][ValidatePattern('^[a-z][a-z0-9-]+$')][string]$NamePrefix,
    [guid]$TestClientId = '04b07795-8ddb-461a-bbee-02f9e1bf7b46',
    [ValidateSet('workflow.read', 'workflow.write', 'workflow.approve', IgnoreCase = $false)]
    [string[]]$Scopes = @('workflow.read', 'workflow.write', 'workflow.approve'),
    [string]$SnapshotPath,
    [ValidateRange(1, 12)][int]$ReadbackAttempts = 6,
    [ValidateRange(0, 30)][int]$ReadbackDelaySeconds = 5,
    [switch]$Apply,
    [switch]$Revoke
)

$ErrorActionPreference = 'Stop'
$graph = 'https://graph.microsoft.com/v1.0'
# The API's own delegated scopes: the only permissions this script can ever pre-authorize.
$workflowScopes = @('workflow.read', 'workflow.write', 'workflow.approve')
$requiredRole = 'Workflow.User'

function Read-AzJson {
    $result = az @args --subscription $SubscriptionId --only-show-errors --output json
    if ($LASTEXITCODE -ne 0) { throw 'Azure CLI read failed; no write may use that result.' }
    return ($result | ConvertFrom-Json)
}

function Invoke-GraphRequest([string]$Method, [string]$Url, $Body = $null) {
    $graphUri = [uri]$Url
    if ($graphUri.Scheme -cne 'https' -or $graphUri.Authority -cne 'graph.microsoft.com' -or
        !$graphUri.AbsolutePath.StartsWith('/v1.0/')) {
        throw 'Unexpected Graph request target.'
    }
    $request = @{
        Method = $Method; Uri = $Url; Headers = @{ Authorization = "Bearer $($graphToken.accessToken)" }
        MaximumRedirection = 0; ErrorAction = 'Stop'; Verbose = $false; Debug = $false
    }
    if ($null -ne $Body) {
        $request.Body = $Body | ConvertTo-Json -Depth 20 -Compress
        $request.ContentType = 'application/json'
    }
    Invoke-RestMethod @request
}

function Read-GraphList([string]$Url) {
    $path = ([uri]$Url).AbsolutePath
    $pages = 0
    do {
        $next = [uri]$Url
        if ($next.Scheme -cne 'https' -or $next.Authority -cne 'graph.microsoft.com' -or
            $next.AbsolutePath -cne $path -or $Url.Contains('&') -or ++$pages -gt 100) {
            throw 'Cannot verify the complete Graph collection from its paging link.'
        }
        $page = Invoke-GraphRequest 'get' $Url
        if ($null -eq $page.value) { throw 'Graph collection response is incomplete.' }
        $page.value
        $Url = $page.'@odata.nextLink'
    } while ($Url)
}

function Read-GraphByAppId([string]$Collection, [guid]$AppId) {
    $filter = [uri]::EscapeDataString("appId eq '$AppId'")
    $objects = @(Read-GraphList ("$graph/$Collection" + '?$filter=' + $filter))
    if ($objects.Count -ne 1 -or $objects[0].appId -ne $AppId -or
        $objects[0].id -notmatch '^[0-9a-fA-F-]{36}$') {
        throw "The selected $Collection application identity could not be verified."
    }
    return $objects[0]
}

function Get-Strings($Values) {
    return @($Values | Where-Object { $null -ne $_ } | ForEach-Object { [string]$_ })
}

function Get-IdKey($Ids) {
    return (@(Get-Strings $Ids | ForEach-Object { $_.ToLowerInvariant() } | Sort-Object -Unique) -join ',')
}

function Get-PreAuthorizationKey($Entries) {
    return (@($Entries | Where-Object { $null -ne $_ } | ForEach-Object {
        '{0}:{1}' -f ([string]$_.appId).ToLowerInvariant(), (Get-IdKey $_.delegatedPermissionIds)
    } | Sort-Object) -join ';')
}

# Everything this script must leave untouched, so readback can prove the exact diff.
function Get-ApiFingerprint($Application) {
    $state = [ordered]@{
        signInAudience = $Application.signInAudience
        identifierUris = @(Get-Strings $Application.identifierUris | Sort-Object)
        appRoles = @($Application.appRoles | Where-Object { $null -ne $_ } | Sort-Object id | ForEach-Object {
            [ordered]@{ id = $_.id; value = $_.value; enabled = $_.isEnabled
                        members = @(Get-Strings $_.allowedMemberTypes | Sort-Object) }
        })
        scopes = @($Application.api.oauth2PermissionScopes | Where-Object { $null -ne $_ } | Sort-Object id | ForEach-Object {
            [ordered]@{ id = $_.id; value = $_.value; enabled = $_.isEnabled; type = $_.type }
        })
        tokenVersion = $Application.api.requestedAccessTokenVersion
        knownClients = @(Get-Strings $Application.api.knownClientApplications | Sort-Object)
    }
    $json = $state | ConvertTo-Json -Depth 10 -Compress
    return [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($json)))
}

function Get-Plan {
    $application = Read-GraphByAppId 'applications' $apiClientId
    if ($application.signInAudience -cne 'AzureADMyOrg') {
        throw 'The API application must be single-tenant before it accepts a test-client pre-authorization.'
    }
    $scopeIds = @{}
    foreach ($scope in $workflowScopes) {
        $definition = @($application.api.oauth2PermissionScopes | Where-Object {
            $_.isEnabled -and $_.type -ceq 'User' -and $_.value -ceq $scope
        })
        if ($definition.Count -ne 1 -or $definition[0].id -cnotmatch '^[0-9a-fA-F-]{36}$') {
            throw "The API does not expose exactly one enabled delegated scope $scope."
        }
        $scopeIds[$scope] = ([string]$definition[0].id).ToLowerInvariant()
    }
    $approvedIds = @($scopeIds.Values)
    $desiredIds = @($Scopes | Sort-Object -Unique | ForEach-Object { $scopeIds[$_] } | Sort-Object)
    if (!$desiredIds.Count) { throw 'At least one workflow scope is required.' }

    $existing = @()
    foreach ($item in $application.api.preAuthorizedApplications) {
        if ($null -eq $item) { continue }
        $existing += , @{ appId = [string]$item.appId; delegatedPermissionIds = @(Get-Strings $item.delegatedPermissionIds) }
    }
    $matching = @($existing | Where-Object { $_.appId -ieq [string]$TestClientId })
    if ($matching.Count -gt 1) {
        throw 'Several pre-authorization entries name the test client; reconcile them separately.'
    }
    $currentIds = @()
    if ($matching.Count) {
        $currentIds = @($matching[0].delegatedPermissionIds | ForEach-Object { $_.ToLowerInvariant() } | Sort-Object -Unique)
        if ($currentIds | Where-Object { $_ -cnotin $approvedIds }) {
            throw 'The test client already holds permissions outside the approved workflow scopes; reconcile them separately.'
        }
    }
    $label = ($Scopes | Select-Object -Unique) -join ', '
    $changes = @()
    $updated = @()
    foreach ($entry in $existing) {
        if ($entry.appId -ine [string]$TestClientId) { $updated += , $entry; continue }
        if ($Revoke) { continue }
        $updated += , @{ appId = $entry.appId; delegatedPermissionIds = $desiredIds }
    }
    if ($Revoke) {
        if ($matching.Count) { $changes += "remove pre-authorization of $TestClientId" }
    } elseif (!$matching.Count) {
        $updated += , @{ appId = [string]$TestClientId; delegatedPermissionIds = $desiredIds }
        $changes += "add pre-authorization of $TestClientId for $label"
    } elseif ((Get-IdKey $currentIds) -cne (Get-IdKey $desiredIds)) {
        $changes += "update pre-authorization of $TestClientId to $label"
    }
    return @{
        Application = $application
        Existing = $existing
        Updated = $updated
        Changes = $changes
        BaseKey = Get-PreAuthorizationKey $existing
        ExpectedKey = Get-PreAuthorizationKey $updated
        Fingerprint = Get-ApiFingerprint $application
    }
}

$account = Read-AzJson account show --query '{id:id,tenantId:tenantId,state:state}'
if ($account.id -ne $SubscriptionId -or $account.state -cne 'Enabled' -or !$account.tenantId) {
    throw 'The selected Azure subscription could not be verified.'
}
$api = Read-AzJson containerapp show -g $ResourceGroup -n "$NamePrefix-api" `
    --query "{tag:tags.workload,env:properties.template.containers[0].env[?name=='ENTRA_TENANT_ID' || name=='ENTRA_API_CLIENT_ID' || name=='ORDER_RESOLUTION_APPROVAL_MODE' || name=='ORDER_RESOLUTION_POC_SCOPE']}"
$config = @{}
foreach ($entry in $api.env) { $config[$entry.name] = $entry.value }
if ($api.tag -cne 'langgraph-order-resolution' -or $config.ENTRA_TENANT_ID -ne $account.tenantId -or
    $config.ORDER_RESOLUTION_APPROVAL_MODE -cne 'app_users' -or
    $config.ORDER_RESOLUTION_POC_SCOPE -cne 'isolated-development') {
    throw 'The target is not the selected isolated LangGraph app_users deployment.'
}
if ($config.ENTRA_API_CLIENT_ID -cnotmatch '^[0-9a-fA-F-]{36}$') {
    throw 'The serving API does not identify one API application.'
}
$apiClientId = [guid]$config.ENTRA_API_CLIENT_ID
if ($TestClientId -eq $apiClientId) { throw 'The API application cannot pre-authorize itself.' }
$graphToken = Read-AzJson account get-access-token --resource-type ms-graph
if ($graphToken.subscription -ne $SubscriptionId -or $graphToken.tenant -ne $account.tenantId -or
    [string]::IsNullOrWhiteSpace($graphToken.accessToken)) {
    throw 'The selected subscription Graph credential could not be verified.'
}

$plan = Get-Plan
$apiSp = Read-GraphByAppId 'servicePrincipals' $apiClientId
$me = Invoke-GraphRequest 'get' ("$graph/me" + '?$select=id,accountEnabled')
$meId = [guid]::Empty
if (![guid]::TryParse([string]$me.id, [ref]$meId) -or $meId -eq [guid]::Empty -or $me.accountEnabled -eq $false) {
    throw 'The signed-in Azure CLI identity must be an enabled user.'
}
$role = @($plan.Application.appRoles | Where-Object {
    $_.isEnabled -and $_.value -ceq $requiredRole -and $_.allowedMemberTypes -contains 'User'
})
if ($role.Count -ne 1) { throw "Missing or ambiguous user role: $requiredRole." }
$assignments = @(Read-GraphList "$graph/servicePrincipals/$($apiSp.id)/appRoleAssignedTo")
$groups = @()
if (@($assignments | Where-Object principalType -eq 'Group').Count) {
    $groups = @(Read-GraphList "$graph/users/$($me.id)/memberOf/microsoft.graph.group" | ForEach-Object { $_.id })
}
$enrolled = @($assignments | Where-Object {
    $_.appRoleId -eq $role[0].id -and ($_.principalId -eq $me.id -or $_.principalId -in $groups)
}).Count -gt 0

if ($enrolled) {
    Write-Output "The signed-in Azure CLI identity holds $requiredRole on the API."
} else {
    Write-Output "Blocked: the signed-in Azure CLI identity is not enrolled with $requiredRole; this script never assigns it."
}
if (!$plan.Changes.Count) {
    Write-Output $(if ($Revoke) { 'The test client has no pre-authorization; nothing to revoke.' }
                   else { 'The test client pre-authorization already matches; nothing to change.' })
    return
}
$plan.Changes | ForEach-Object { Write-Output $_ }
if (!$Apply) { return }
if (!$Revoke -and !$enrolled) {
    throw "The signed-in identity must already hold $requiredRole; enrollment is a separate authorization."
}
if (!$PSCmdlet.ShouldProcess("$ResourceGroup/$NamePrefix", 'Apply only the listed test-client pre-authorization change')) {
    return
}

# The write replaces the whole collection, so refuse to build on a stale read.
$fresh = Get-Plan
if ($fresh.BaseKey -cne $plan.BaseKey -or $fresh.Fingerprint -cne $plan.Fingerprint) {
    throw 'The API application changed after the preview; run the preview again.'
}
if (!$SnapshotPath) {
    $SnapshotPath = Join-Path ([IO.Path]::GetTempPath()) ('langgraph-test-client-preauth-{0}.json' -f
        (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmss'))
}
if (Test-Path -LiteralPath $SnapshotPath) { throw 'The rollback snapshot path already exists; choose a new path.' }
[ordered]@{
    capturedAtUtc = (Get-Date).ToUniversalTime().ToString('o')
    applicationObjectId = $plan.Application.id
    testClientId = [string]$TestClientId
    previousPreAuthorizedApplications = @($plan.Existing)
} | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $SnapshotPath -Encoding utf8
try {
    Invoke-GraphRequest 'patch' "$graph/applications/$($plan.Application.id)" @{
        api = @{ preAuthorizedApplications = @($plan.Updated) }
    } | Out-Null
} catch {
    throw "The Graph write did not complete; run the preview again to reconcile before retrying. $($_.Exception.Message)"
}
$verified = $false
for ($attempt = 1; $attempt -le $ReadbackAttempts -and !$verified; $attempt++) {
    $after = Read-GraphByAppId 'applications' $apiClientId
    $verified = (Get-PreAuthorizationKey $after.api.preAuthorizedApplications) -ceq $plan.ExpectedKey -and
        (Get-ApiFingerprint $after) -ceq $plan.Fingerprint
    if (!$verified -and $attempt -lt $ReadbackAttempts -and $ReadbackDelaySeconds -gt 0) {
        Start-Sleep -Seconds $ReadbackDelaySeconds
    }
}
if (!$verified) { throw 'Graph readback has not converged; inspect before retrying.' }
Write-Output "Verified the exact test-client pre-authorization; unrelated pre-authorizations and API settings are unchanged. Rollback snapshot: $SnapshotPath"
