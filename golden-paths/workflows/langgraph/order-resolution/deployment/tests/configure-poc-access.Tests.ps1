#Requires -Version 7.2
$ErrorActionPreference = 'Stop'
$scriptUnderTest = Join-Path $PSScriptRoot '..\configure-poc-access.ps1'
$ids = @{}
$index = 1
foreach ($key in @('Subscription', 'Tenant', 'ApiApp', 'ApiSp', 'StudioApp', 'StudioSp',
        'BlueprintApp', 'BlueprintSp', 'AgentApp', 'AgentSp', 'Alice', 'Bob',
        'WorkflowUser', 'Support', 'Supervisor', 'Read', 'Write', 'Approve',
        'Orders', 'Payments', 'AccessAgent', 'OtherUser')) {
    $ids[$key] = '00000000-0000-4000-8000-{0:d12}' -f $index++
}
$target = @{
    SubscriptionId = $ids.Subscription; ResourceGroup = 'rg-synthetic'
    NamePrefix = 'synthetic'; StudioClientId = $ids.StudioApp
    AliceUpn = 'alice@example.test'; BobUpn = 'bob@example.test'
}

function Assert($Condition, [string]$Message) {
    if (!$Condition) { throw $Message }
}

function Reset-Fixture {
    $script:state = @{
        Calls = [System.Collections.Generic.List[object]]::new()
        Writes = [System.Collections.Generic.List[object]]::new()
        Assignments = [System.Collections.Generic.List[object]]::new()
        Grants = [System.Collections.Generic.List[object]]::new()
        Account = @{ id = $ids.Subscription; tenantId = $ids.Tenant; state = 'Enabled' }
        Tag = 'langgraph-order-resolution'; Tenant = $ids.Tenant
    }
}

function Argument([object[]]$Arguments, [string]$Name) {
    $position = [array]::IndexOf($Arguments, $Name)
    if ($position -lt 0) { return $null }
    return [string]$Arguments[$position + 1]
}

function az {
    $fixture = $state
    $a = @($args | ForEach-Object { [string]$_ })
    $fixture.Calls.Add($a)
    $global:LASTEXITCODE = 0
    Assert ((Argument $a '--subscription') -eq $ids.Subscription) 'CLI call lacks the selected subscription.'
    $result = switch ($a[0]) {
        'account' {
            Assert ($a[1] -eq 'show') 'Shared CLI state must not change.'
            $fixture.Account
        }
        'containerapp' {
            Assert ((Argument $a '-g') -eq $target.ResourceGroup) 'Unexpected resource group.'
            $name = Argument $a '-n'
            Assert ($name -in @('synthetic-api', 'synthetic-web')) 'Unexpected Container App.'
            if ($name -eq 'synthetic-web') {
                @{ tag = $fixture.Tag; environment = 'synthetic-environment'; host = 'studio.example.test' }
            } else {
                $config = @{
                    ENTRA_TENANT_ID = $fixture.Tenant; ENTRA_API_CLIENT_ID = $ids.ApiApp
                    ORDER_RESOLUTION_APPROVAL_MODE = 'app_users'; ORDER_RESOLUTION_POC_SCOPE = 'isolated-development'
                    ORDER_RESOLUTION_REVIEW_BLUEPRINT_SCOPE = "api://$($ids.BlueprintApp)/access_agent"
                    HOSTED_SERVICE_PRINCIPAL_ID = $ids.AgentSp; BUSINESS_ALLOWED_CLIENT_IDS = $ids.AgentApp
                }
                @{ tag = $fixture.Tag; environment = 'synthetic-environment'
                   env = @($config.GetEnumerator() | ForEach-Object { @{ name = $_.Key; value = $_.Value } }) }
            }
        }
        'ad' {
            $id = Argument $a '--id'
            switch ($a[1]) {
                'sp' {
                    switch ($id) {
                        $ids.ApiApp {
                            @{ id = $ids.ApiSp; appId = $ids.ApiApp
                               oauth2PermissionScopes = @(
                                   @{ value = 'workflow.read'; id = $ids.Read; isEnabled = $true },
                                   @{ value = 'workflow.write'; id = $ids.Write; isEnabled = $true },
                                   @{ value = 'workflow.approve'; id = $ids.Approve; isEnabled = $true },
                                   @{ value = 'Orders.Read'; id = $ids.Orders; isEnabled = $true },
                                   @{ value = 'Payments.Read'; id = $ids.Payments; isEnabled = $true })
                               appRoles = @(
                                   @{ value = 'Workflow.User'; id = $ids.WorkflowUser; isEnabled = $true; allowedMemberTypes = @('User') },
                                   @{ value = 'Order.Support'; id = $ids.Support; isEnabled = $true; allowedMemberTypes = @('User') },
                                   @{ value = 'Order.Supervisor'; id = $ids.Supervisor; isEnabled = $true; allowedMemberTypes = @('User') }) }
                        }
                        $ids.StudioApp { @{ id = $ids.StudioSp; appId = $ids.StudioApp } }
                        $ids.BlueprintApp {
                            @{ id = $ids.BlueprintSp; appId = $ids.BlueprintApp
                               oauth2PermissionScopes = @(@{ value = 'access_agent'; id = $ids.AccessAgent; isEnabled = $true }) }
                        }
                        $ids.AgentSp { @{ id = $ids.AgentSp; appId = $ids.AgentApp } }
                        default { throw "Unexpected service principal: $id" }
                    }
                }
                'app' {
                    Assert ($id -eq $ids.StudioApp) 'Unexpected application.'
                    @{ redirects = @('https://studio.example.test')
                       permissions = @(@{ resourceAppId = $ids.ApiApp; resourceAccess = @(
                           @{ type = 'Scope'; id = $ids.Read }, @{ type = 'Scope'; id = $ids.Write },
                           @{ type = 'Scope'; id = $ids.Approve }) }) }
                }
                'user' {
                    switch ($id) {
                        'alice@example.test' { $ids.Alice }
                        'bob@example.test' { $ids.Bob }
                        default { throw 'Unexpected user.' }
                    }
                }
                default { throw 'Unexpected directory operation.' }
            }
        }
        'rest' {
            $url = Argument $a '--url'
            $method = Argument $a '--method'
            if ($method -ne 'get') {
                $bodyPath = (Argument $a '--body').Substring(1)
                $body = Get-Content -LiteralPath $bodyPath -Raw | ConvertFrom-Json
                $fixture.Writes.Add(@{ Method = $method; Url = $url; Body = $body })
                if ($url.EndsWith('/appRoleAssignedTo') -and $method -eq 'post') {
                    $body | Add-Member principalType 'User'
                    $fixture.Assignments.Add($body)
                } elseif ($url.EndsWith('/oauth2PermissionGrants') -and $method -eq 'post') {
                    $body | Add-Member id "grant-$($fixture.Grants.Count)"
                    $fixture.Grants.Add($body)
                } elseif ($url -match '/oauth2PermissionGrants/([^/]+)$' -and $method -eq 'patch') {
                    $grant = $fixture.Grants | Where-Object id -eq $Matches[1]
                    Assert ($null -ne $grant) 'PATCH must use an existing grant.'
                    $grant.scope = $body.scope
                } else { throw "Unexpected write: $method $url" }
                return
            }
            if ($url -match '/users/([^/?]+)\?') {
                $userId = $Matches[1]
                $upn = if ($userId -eq $ids.Alice) { $target.AliceUpn } else { $target.BobUpn }
                @{ id = $userId; userPrincipalName = $upn; accountEnabled = $true; userType = 'Member' }
            } elseif ($url.EndsWith('/appRoleAssignedTo')) {
                @{ value = @($fixture.Assignments) }
            } elseif ($url.Contains('/oauth2PermissionGrants?')) {
                $filter = [uri]::UnescapeDataString(([uri]$url).Query)
                Assert ($filter -match "clientId eq '([^']+)' and resourceId eq '([^']+)'") 'Consent lookup must be scoped.'
                $client = $Matches[1]; $resource = $Matches[2]
                @{ value = @($fixture.Grants | Where-Object { $_.clientId -eq $client -and $_.resourceId -eq $resource }) }
            } else { throw "Unexpected read: $url" }
        }
        default { throw "Unexpected CLI operation: $($a -join ' ')" }
    }
    $result | ConvertTo-Json -Depth 20 -Compress
}

function Expect-Rejection([string]$Pattern) {
    $caught = $null
    try { & $scriptUnderTest @target -Apply -Confirm:$false | Out-Null } catch { $caught = $_ }
    Assert ($null -ne $caught -and [string]$caught -match $Pattern) "Expected rejection matching '$Pattern', got '$caught'."
    Assert ($script:state.Writes.Count -eq 0) 'Invalid target or consent must fail before any write.'
}

Reset-Fixture
& $scriptUnderTest @target | Out-Null
Assert ($script:state.Writes.Count -eq 0) 'Preview must not write.'
& $scriptUnderTest @target -Apply -WhatIf | Out-Null
Assert ($script:state.Writes.Count -eq 0) 'WhatIf must not write.'
Write-Output 'PASS: preview and WhatIf make no writes; every CLI call is explicitly scoped.'

$otherGrant = [pscustomobject]@{
    id = 'other-user-grant'; clientId = $ids.AgentSp; resourceId = $ids.ApiSp
    principalId = $ids.OtherUser; consentType = 'Principal'; scope = 'Orders.Read'
}
$script:state.Grants.Add($otherGrant)
& $scriptUnderTest @target -Apply -Confirm:$false | Out-Null
Assert ($script:state.Writes.Count -eq 10) 'Expected four user roles and six per-user grants.'
$aliceRoles = @($script:state.Assignments | Where-Object principalId -eq $ids.Alice | ForEach-Object appRoleId)
Assert ($aliceRoles.Count -eq 2 -and $ids.WorkflowUser -in $aliceRoles -and $ids.Support -in $aliceRoles) 'Alice roles broadened.'
$bobRoles = @($script:state.Assignments | Where-Object principalId -eq $ids.Bob | ForEach-Object appRoleId)
Assert ($bobRoles.Count -eq 2 -and $ids.WorkflowUser -in $bobRoles -and $ids.Supervisor -in $bobRoles) 'Bob roles changed.'
$downstream = @($script:state.Grants | Where-Object { $_.clientId -eq $ids.AgentSp -and $_.principalId -ne $ids.OtherUser })
Assert (($downstream | Where-Object principalId -eq $ids.Alice).scope -ceq 'Orders.Read') 'Alice downstream access broadened.'
Assert (($downstream | Where-Object principalId -eq $ids.Bob).scope -ceq 'Orders.Read Payments.Read workflow.approve') 'Bob downstream access changed.'
Assert (($script:state.Grants | Where-Object id -eq 'other-user-grant').scope -ceq 'Orders.Read') 'Other user consent changed.'
Assert (@($script:state.Grants | Where-Object consentType -ne 'Principal').Count -eq 0) 'Tenant-wide consent is forbidden.'
& $scriptUnderTest @target -Apply -Confirm:$false | Out-Null
Assert ($script:state.Writes.Count -eq 10) 'Repeat apply must be a no-op.'
Write-Output 'PASS: exact persona assignments/grants, other-user preservation and repeat-apply idempotency.'

$partial = $script:state.Grants | Where-Object { $_.clientId -eq $ids.AgentSp -and $_.principalId -eq $ids.Bob }
$partial.scope = 'Orders.Read'
& $scriptUnderTest @target -Apply -Confirm:$false | Out-Null
Assert ($script:state.Writes.Count -eq 11 -and $script:state.Writes[-1].Method -eq 'patch') 'Existing partial grant must PATCH, not POST.'
Assert ($partial.scope -ceq 'Orders.Read Payments.Read workflow.approve') 'Partial grant did not converge.'
Write-Output 'PASS: existing partial Principal grant is patched without duplicate consent.'

Reset-Fixture
$script:state.Account.id = $ids.Tenant
Expect-Rejection 'subscription could not be verified'
Reset-Fixture
$script:state.Tenant = $ids.Subscription
Expect-Rejection 'not the selected isolated LangGraph'
Reset-Fixture
$script:state.Tag = 'maf-order-resolution'
Expect-Rejection 'not the selected isolated LangGraph'
Write-Output 'PASS: wrong subscription, tenant and MAF target are rejected before writes.'

Reset-Fixture
$script:state.Grants.Add([pscustomobject]@{
    id = 'broader'; clientId = $ids.AgentSp; resourceId = $ids.ApiSp
    principalId = $ids.Alice; consentType = 'Principal'; scope = 'Orders.Read Payments.Read'
})
Expect-Rejection 'unexpected consent'
Reset-Fixture
$script:state.Grants.Add([pscustomobject]@{
    id = 'tenant-wide'; clientId = $ids.AgentSp; resourceId = $ids.ApiSp
    principalId = $null; consentType = 'AllPrincipals'; scope = 'Orders.Read'
})
Expect-Rejection 'Non-principal consent'
Write-Output 'PASS: broader Alice consent and tenant-wide consent are rejected before writes.'
