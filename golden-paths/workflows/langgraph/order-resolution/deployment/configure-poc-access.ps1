#Requires -Version 7.2
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)][guid]$SubscriptionId,
    [Parameter(Mandatory)][string]$ResourceGroup,
    [Parameter(Mandatory)][ValidatePattern('^[a-z][a-z0-9-]+$')][string]$NamePrefix,
    [Parameter(Mandatory)][guid]$StudioClientId,
    [Parameter(Mandatory)][string]$AliceUpn,
    [Parameter(Mandatory)][string]$BobUpn,
    [switch]$Apply
)

$ErrorActionPreference = 'Stop'
$graph = 'https://graph.microsoft.com/v1.0'

function Read-AzJson {
    $result = az @args --subscription $SubscriptionId --only-show-errors --output json
    if ($LASTEXITCODE -ne 0) { throw 'Azure CLI read failed; no write may use that result.' }
    return ($result | ConvertFrom-Json)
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
        $page = Read-AzJson rest --method get --url $Url
        if ($null -eq $page.value) { throw 'Graph collection response is incomplete.' }
        $page.value
        $Url = $page.'@odata.nextLink'
    } while ($Url)
}

function Read-ScopeGrant($Hop, $User) {
    $filter = "clientId eq '$($Hop.Client)' and resourceId eq '$($Hop.Resource)'"
    $url = "$graph/oauth2PermissionGrants?" + '$filter=' + [uri]::EscapeDataString($filter)
    $grants = @(Read-GraphList $url)
    if ($grants | Where-Object { $_.clientId -ne $Hop.Client -or $_.resourceId -ne $Hop.Resource }) {
        throw "Graph returned an unexpected consent target for $($Hop.Name)."
    }
    if ($grants | Where-Object consentType -ne 'Principal') {
        throw "Non-principal consent exists for $($Hop.Name); inspect before making changes."
    }
    $matches = @($grants | Where-Object principalId -eq $User.id)
    if ($matches.Count -gt 1) { throw "Ambiguous per-user consent for $($Hop.Name)." }
    return $matches | Select-Object -First 1
}

function Write-GraphChange($Change) {
    $temporary = New-TemporaryFile
    try {
        $Change.Body | ConvertTo-Json -Compress | Set-Content -LiteralPath $temporary.FullName -Encoding utf8NoBOM
        az rest --subscription $SubscriptionId --method $Change.Method --url $Change.Url --headers 'Content-Type=application/json' `
            --body "@$($temporary.FullName)" --only-show-errors --output none
        if ($LASTEXITCODE -ne 0) {
            throw "Graph did not confirm $($Change.Label); inspect before retrying."
        }
    } finally {
        Remove-Item -LiteralPath $temporary.FullName -Force
    }
}

$account = Read-AzJson account show --query '{id:id,tenantId:tenantId,state:state}'
if ($account.id -ne $SubscriptionId -or $account.state -cne 'Enabled' -or !$account.tenantId) {
    throw 'The selected Azure subscription could not be verified.'
}
$api = Read-AzJson containerapp show -g $ResourceGroup -n "$NamePrefix-api" `
    --query "{tag:tags.workload,environment:properties.managedEnvironmentId,env:properties.template.containers[0].env[?name=='ENTRA_TENANT_ID' || name=='ENTRA_API_CLIENT_ID' || name=='ORDER_RESOLUTION_APPROVAL_MODE' || name=='ORDER_RESOLUTION_POC_SCOPE' || name=='ORDER_RESOLUTION_REVIEW_BLUEPRINT_SCOPE' || name=='HOSTED_SERVICE_PRINCIPAL_ID' || name=='BUSINESS_ALLOWED_CLIENT_IDS']}"
$web = Read-AzJson containerapp show -g $ResourceGroup -n "$NamePrefix-web" `
    --query '{tag:tags.workload,environment:properties.managedEnvironmentId,host:properties.configuration.ingress.fqdn}'
$config = @{}
foreach ($entry in $api.env) { $config[$entry.name] = $entry.value }
if ($api.tag -cne 'langgraph-order-resolution' -or $web.tag -cne $api.tag -or
    !$api.environment -or $api.environment -ne $web.environment -or !$web.host -or
    $config.ENTRA_TENANT_ID -ne $account.tenantId -or $config.ORDER_RESOLUTION_APPROVAL_MODE -cne 'app_users' -or
    $config.ORDER_RESOLUTION_POC_SCOPE -cne 'isolated-development') {
    throw 'The target is not the selected isolated LangGraph app_users deployment.'
}
if ($config.ORDER_RESOLUTION_REVIEW_BLUEPRINT_SCOPE -cnotmatch '^api://([0-9a-fA-F-]{36})/access_agent$') {
    throw 'The serving API does not identify one review Blueprint.'
}
$blueprintClientId = [guid]$Matches[1]
$apiSp = Read-AzJson ad sp show --id ([guid]$config.ENTRA_API_CLIENT_ID)
$studioSp = Read-AzJson ad sp show --id $StudioClientId
$studioApp = Read-AzJson ad app show --id $StudioClientId --query '{redirects:spa.redirectUris,permissions:requiredResourceAccess}'
$blueprint = Read-AzJson ad sp show --id $blueprintClientId
$agent = Read-AzJson ad sp show --id ([guid]$config.HOSTED_SERVICE_PRINCIPAL_ID)
if ($studioSp.id -eq $apiSp.id -or $studioApp.redirects -cnotcontains "https://$($web.host)" -or
    $agent.id -ne $config.HOSTED_SERVICE_PRINCIPAL_ID -or
    @($config.BUSINESS_ALLOWED_CLIENT_IDS -split ',') -notcontains $agent.appId) {
    throw 'The Studio or hosted identity does not match the serving deployment.'
}

$workflowScopes = @('workflow.read', 'workflow.write', 'workflow.approve')
$resourcePermissions = @($studioApp.permissions | Where-Object resourceAppId -eq $apiSp.appId)
foreach ($scope in $workflowScopes) {
    $definition = @($apiSp.oauth2PermissionScopes | Where-Object { $_.isEnabled -and $_.value -ceq $scope })
    if ($definition.Count -ne 1 -or $definition[0].id -notin @(
        $resourcePermissions.resourceAccess | Where-Object type -eq 'Scope' | ForEach-Object { $_.id }
    )) { throw "Studio does not declare the enabled API scope $scope." }
}

$persona = @(
    @{ Label = 'Alice'; Upn = $AliceUpn; Roles = @('Workflow.User', 'Order.Support')
       Business = @('Orders.Read') },
    @{ Label = 'Bob'; Upn = $BobUpn; Roles = @('Workflow.User', 'Order.Supervisor')
       Business = @('Orders.Read', 'Payments.Read', 'workflow.approve') }
)
foreach ($person in $persona) {
    $userId = [guid](Read-AzJson ad user show --id $person.Upn --query id)
    $userUrl = "$graph/users/$userId" + '?$select=id,userPrincipalName,accountEnabled,userType'
    $person.User = Read-AzJson rest --method get --url $userUrl
    if ($person.User.id -ne $userId -or $person.User.userPrincipalName -ine $person.Upn -or
        !$person.User.accountEnabled -or $person.User.userType -cne 'Member') {
        throw "$($person.Label) is not the expected existing enabled member account."
    }
}
if ($persona[0].User.id -eq $persona[1].User.id) { throw 'Alice and Bob must be distinct accounts.' }

$assignmentsUrl = "$graph/servicePrincipals/$($apiSp.id)/appRoleAssignedTo"
function Get-Changes {
    $assignments = @(Read-GraphList $assignmentsUrl)
    $groupAssignments = @($assignments | Where-Object principalType -eq 'Group')
    foreach ($person in $persona) {
        $user = $person.User
        $groups = @()
        if ($groupAssignments.Count) {
            $groups = @(Read-GraphList "$graph/users/$($user.id)/memberOf/microsoft.graph.group" | ForEach-Object { $_.id })
        }
        $effective = @($assignments | Where-Object { $_.principalId -eq $user.id -or $_.principalId -in $groups })
        $requiredIds = foreach ($role in $person.Roles) {
            $definition = @($apiSp.appRoles | Where-Object {
                $_.isEnabled -and $_.value -ceq $role -and $_.allowedMemberTypes -contains 'User'
            })
            if ($definition.Count -ne 1) { throw "Missing or ambiguous user role: $role." }
            $definition[0].id
        }
        if ($effective | Where-Object { $_.appRoleId -notin $requiredIds }) {
            throw "$($person.Label) has an unexpected API role; reconcile it separately."
        }
        for ($i = 0; $i -lt $requiredIds.Count; $i++) {
            if ($requiredIds[$i] -notin $effective.appRoleId) {
                @{ Label = "assign $($person.Roles[$i]) to $($person.Label)"; Method = 'post'; Url = $assignmentsUrl
                   Body = @{ principalId = $user.id; resourceId = $apiSp.id; appRoleId = $requiredIds[$i] } }
            }
        }

        $hops = @(
            @{ Name = 'Studio to API'; Client = $studioSp.id; Resource = $apiSp.id
               Scopes = $workflowScopes; Exposed = $apiSp.oauth2PermissionScopes },
            @{ Name = 'API to Blueprint'; Client = $apiSp.id; Resource = $blueprint.id
               Scopes = @('access_agent'); Exposed = $blueprint.oauth2PermissionScopes },
            @{ Name = 'Agent to Business'; Client = $agent.id; Resource = $apiSp.id
               Scopes = $person.Business; Exposed = $apiSp.oauth2PermissionScopes }
        )
        foreach ($hop in $hops) {
            $exposed = @($hop.Exposed | Where-Object isEnabled | ForEach-Object { $_.value })
            if ($hop.Scopes | Where-Object { $_ -cnotin $exposed }) { throw "Missing enabled scope for $($hop.Name)." }
            $grant = Read-ScopeGrant $hop $user
            $have = @(([string]$grant.scope -split '\s+') | Where-Object { $_ })
            if ($have | Where-Object { $_ -cnotin $hop.Scopes }) {
                throw "$($person.Label) has unexpected consent for $($hop.Name); reconcile it separately."
            }
            if (!($hop.Scopes | Where-Object { $_ -cnotin $have })) { continue }
            $body = @{ scope = ($hop.Scopes -join ' ') }
            $url = "$graph/oauth2PermissionGrants"
            $method = 'patch'
            if ($null -eq $grant) {
                $method = 'post'
                $body += @{ clientId = $hop.Client; resourceId = $hop.Resource
                            consentType = 'Principal'; principalId = $user.id }
            } else {
                if ($grant.id -cnotmatch '^[A-Za-z0-9_-]+$') { throw 'Invalid Graph grant ID.' }
                $url += "/$($grant.id)"
            }
            @{ Label = "grant $($hop.Scopes -join ', ') to $($person.Label) on $($hop.Name)"
               Method = $method; Url = $url; Body = $body }
        }
    }
}

$changes = @(Get-Changes)
if (!$changes.Count) { Write-Output 'LangGraph Alice/Bob roles and per-user consent already match.'; return }
$changes | ForEach-Object { Write-Output $_.Label }
if (!$Apply) { return }
if ($PSCmdlet.ShouldProcess("$ResourceGroup/$NamePrefix", 'Apply only the listed Alice/Bob role and consent changes')) {
    foreach ($change in $changes) { Write-GraphChange $change }
    if (@(Get-Changes).Count) { throw 'Graph readback has not converged; inspect before retrying.' }
    Write-Output 'Verified the exact LangGraph Alice/Bob roles and per-user consent.'
}
