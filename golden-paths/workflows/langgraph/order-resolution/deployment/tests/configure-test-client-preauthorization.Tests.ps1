#Requires -Version 7.2
$ErrorActionPreference = 'Stop'
$scriptUnderTest = Join-Path $PSScriptRoot '..\configure-test-client-preauthorization.ps1'
$ids = @{}
$index = 1
foreach ($key in @('Subscription', 'Tenant', 'ApiApp', 'ApiObject', 'ApiSp', 'Operator', 'OtherUser', 'Group',
        'TestClient', 'OtherClient', 'ThirdClient', 'Read', 'Write', 'Approve', 'Orders', 'Payments',
        'WorkflowUser', 'Support', 'Supervisor')) {
    $ids[$key] = '00000000-0000-4000-8000-{0:d12}' -f $index++
}
$target = @{
    SubscriptionId = $ids.Subscription; ResourceGroup = 'rg-synthetic'
    NamePrefix = 'synthetic'; TestClientId = $ids.TestClient
}
$approved = @($ids.Read, $ids.Write, $ids.Approve)
$scratch = Join-Path ([IO.Path]::GetTempPath()) "langgraph-preauth-tests-$([guid]::NewGuid())"
$snapshots = 0

function Assert($Condition, [string]$Message) {
    if (!$Condition) { throw $Message }
}

function New-SnapshotPath { Join-Path $scratch ('snapshot-{0}.json' -f ++$script:snapshots) }

function Join-Ids($Values) { (@($Values | Sort-Object) -join ',') }

function Reset-Fixture {
    $script:state = @{
        Calls = [System.Collections.Generic.List[object]]::new()
        GraphCalls = [System.Collections.Generic.List[object]]::new()
        Writes = [System.Collections.Generic.List[object]]::new()
        PreAuthorized = [System.Collections.Generic.List[object]]::new()
        Assignments = [System.Collections.Generic.List[object]]::new()
        Memberships = @()
        Me = @{ id = $ids.Operator; accountEnabled = $true }
        Account = @{ id = $ids.Subscription; tenantId = $ids.Tenant; state = 'Enabled' }
        Credential = @{ subscription = $ids.Subscription; tenant = $ids.Tenant; accessToken = 'synthetic-token' }
        Tag = 'langgraph-order-resolution'; Tenant = $ids.Tenant; Mode = 'app_users'
        SignInAudience = 'AzureADMyOrg'; ApiLookupAppId = $ids.ApiApp; KnownClients = @()
        FailGraph = $false; FailPatch = $false; DropPatch = $false; ClobberOnPatch = $false
        ApplicationReads = 0; ConcurrentOnRead = 0
    }
    $script:state.Assignments.Add(@{ principalId = $ids.Operator; principalType = 'User'; appRoleId = $ids.WorkflowUser })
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
            switch ($a[1]) {
                'show' { $fixture.Account }
                'get-access-token' {
                    Assert ((Argument $a '--resource-type') -eq 'ms-graph') 'Unexpected credential audience.'
                    $fixture.Credential
                }
                default { throw 'Shared CLI state must not change.' }
            }
        }
        'containerapp' {
            Assert ((Argument $a '-g') -eq $target.ResourceGroup) 'Unexpected resource group.'
            Assert ((Argument $a '-n') -eq 'synthetic-api') 'Unexpected Container App.'
            $config = @{
                ENTRA_TENANT_ID = $fixture.Tenant; ENTRA_API_CLIENT_ID = $ids.ApiApp
                ORDER_RESOLUTION_APPROVAL_MODE = $fixture.Mode; ORDER_RESOLUTION_POC_SCOPE = 'isolated-development'
            }
            @{ tag = $fixture.Tag; env = @($config.GetEnumerator() | ForEach-Object { @{ name = $_.Key; value = $_.Value } }) }
        }
        'ad' { throw 'Unscoped directory commands are forbidden.' }
        default { throw "Unexpected CLI operation: $($a -join ' ')" }
    }
    $result | ConvertTo-Json -Depth 20 -Compress
}

function Invoke-RestMethod {
    [CmdletBinding()]
    param($Method, $Uri, $Headers, $MaximumRedirection, $Body, $ContentType)
    $fixture = $state
    $url = [string]$Uri
    $method = ([string]$Method).ToLowerInvariant()
    $fixture.GraphCalls.Add(@{ Method = $method; Url = $url })
    Assert ($url.StartsWith('https://graph.microsoft.com/v1.0/')) 'Unexpected Graph target.'
    Assert ($Headers.Authorization -ceq 'Bearer synthetic-token') 'Graph credential mismatch.'
    Assert ($MaximumRedirection -eq 0) 'Graph redirects must be disabled.'
    Assert ($VerbosePreference -eq 'SilentlyContinue' -and $DebugPreference -eq 'SilentlyContinue') 'Graph request diagnostics must not expose credentials.'
    if ($fixture.FailGraph) { throw 'Synthetic Graph request failure.' }
    if ($method -eq 'patch') {
        Assert ($url -ceq "https://graph.microsoft.com/v1.0/applications/$($ids.ApiObject)") 'Unexpected application write target.'
        Assert ($ContentType -eq 'application/json') 'Unexpected Graph write type.'
        $body = $Body | ConvertFrom-Json
        Assert ((@($body.PSObject.Properties.Name) -join ',') -ceq 'api') 'Only the api property may be written.'
        Assert ((@($body.api.PSObject.Properties.Name) -join ',') -ceq 'preAuthorizedApplications') 'Only api.preAuthorizedApplications may be written.'
        foreach ($entry in @($body.api.preAuthorizedApplications)) {
            Assert ((@($entry.PSObject.Properties.Name | Sort-Object) -join ',') -ceq 'appId,delegatedPermissionIds') 'Unexpected pre-authorization shape.'
        }
        $fixture.Writes.Add(@{ Url = $url; Body = $body })
        if ($fixture.FailPatch) { throw 'Synthetic Graph write failure.' }
        if (!$fixture.DropPatch) {
            $fixture.PreAuthorized.Clear()
            foreach ($entry in @($body.api.preAuthorizedApplications)) {
                $fixture.PreAuthorized.Add(@{ appId = $entry.appId; delegatedPermissionIds = @($entry.delegatedPermissionIds) })
            }
        }
        if ($fixture.ClobberOnPatch) { $fixture.KnownClients = @($ids.OtherClient) }
        return
    }
    Assert ($method -eq 'get') 'Unexpected Graph method.'
    $result = if ($url -match '/(applications|servicePrincipals)\?') {
        $collection = $Matches[1]
        $filter = [uri]::UnescapeDataString(([uri]$url).Query)
        Assert ($filter -match "appId eq '([^']+)'") 'App identity lookup must be scoped.'
        Assert ($Matches[1] -eq $ids.ApiApp) 'Unexpected application lookup.'
        if ($collection -eq 'servicePrincipals') {
            @{ value = @(@{ id = $ids.ApiSp; appId = $fixture.ApiLookupAppId }) }
        } else {
            $fixture.ApplicationReads++
            if ($fixture.ConcurrentOnRead -eq $fixture.ApplicationReads) {
                $fixture.PreAuthorized.Add(@{ appId = $ids.ThirdClient; delegatedPermissionIds = @($ids.Orders) })
            }
            @{ value = @(@{
                id = $ids.ApiObject; appId = $fixture.ApiLookupAppId; signInAudience = $fixture.SignInAudience
                identifierUris = @("api://$($ids.ApiApp)")
                appRoles = @(
                    @{ value = 'Workflow.User'; id = $ids.WorkflowUser; isEnabled = $true; allowedMemberTypes = @('User') },
                    @{ value = 'Order.Support'; id = $ids.Support; isEnabled = $true; allowedMemberTypes = @('User') },
                    @{ value = 'Order.Supervisor'; id = $ids.Supervisor; isEnabled = $true; allowedMemberTypes = @('User') })
                api = @{
                    requestedAccessTokenVersion = 2; knownClientApplications = @($fixture.KnownClients)
                    oauth2PermissionScopes = @(
                        @{ value = 'workflow.read'; id = $ids.Read; isEnabled = $true; type = 'User' },
                        @{ value = 'workflow.write'; id = $ids.Write; isEnabled = $true; type = 'User' },
                        @{ value = 'workflow.approve'; id = $ids.Approve; isEnabled = $true; type = 'User' },
                        @{ value = 'Orders.Read'; id = $ids.Orders; isEnabled = $true; type = 'User' },
                        @{ value = 'Payments.Read'; id = $ids.Payments; isEnabled = $true; type = 'User' })
                    preAuthorizedApplications = @($fixture.PreAuthorized)
                }
            }) }
        }
    } elseif ($url -match '/me\?') {
        $fixture.Me
    } elseif ($url -eq "https://graph.microsoft.com/v1.0/servicePrincipals/$($ids.ApiSp)/appRoleAssignedTo") {
        @{ value = @($fixture.Assignments) }
    } elseif ($url -eq "https://graph.microsoft.com/v1.0/users/$($ids.Operator)/memberOf/microsoft.graph.group") {
        @{ value = @($fixture.Memberships | ForEach-Object { @{ id = $_ } }) }
    } else { throw "Unexpected read: $url" }
    $result | ConvertTo-Json -Depth 20 -Compress | ConvertFrom-Json
}

function Merge-Arguments([hashtable]$Extra) {
    $merged = $target.Clone()
    foreach ($name in $Extra.Keys) { $merged[$name] = $Extra[$name] }
    return $merged
}

function Expect-Rejection([string]$Pattern, [hashtable]$Extra = @{}, [switch]$AllowSnapshot) {
    $path = New-SnapshotPath
    $arguments = Merge-Arguments $Extra
    $caught = $null
    try { & $scriptUnderTest @arguments -Apply -Confirm:$false -SnapshotPath $path -ReadbackDelaySeconds 0 | Out-Null } catch { $caught = $_ }
    Assert ($null -ne $caught -and [string]$caught -match $Pattern) "Expected rejection matching '$Pattern', got '$caught'."
    if (!$AllowSnapshot) {
        Assert ($script:state.Writes.Count -eq 0) 'Invalid target or state must fail before any write.'
        Assert (!(Test-Path -LiteralPath $path)) 'Invalid target or state must fail before a snapshot.'
    }
}

function Invoke-Apply([hashtable]$Extra = @{}) {
    $arguments = Merge-Arguments $Extra
    & $scriptUnderTest @arguments -Apply -Confirm:$false -SnapshotPath (New-SnapshotPath) -ReadbackDelaySeconds 0 | Out-String
}

New-Item -ItemType Directory -Path $scratch | Out-Null
try {
    Reset-Fixture
    $preview = & $scriptUnderTest @target | Out-String
    Assert ($script:state.Writes.Count -eq 0) 'Preview must not write.'
    Assert ($preview -match 'holds Workflow\.User on the API') 'Preview must report the signed-in identity enrollment.'
    Assert ($preview -match 'add pre-authorization of \S+ for workflow\.read, workflow\.write, workflow\.approve') 'Preview must list the exact addition.'
    & $scriptUnderTest @target -Apply -WhatIf | Out-Null
    Assert ($script:state.Writes.Count -eq 0) 'WhatIf must not write.'
    Assert (!(Get-ChildItem -LiteralPath $scratch)) 'Preview and WhatIf must not create a snapshot.'
    Write-Output 'PASS: preview and WhatIf make no writes or snapshots; every CLI call is explicitly scoped.'

    $snapshot = New-SnapshotPath
    $output = & $scriptUnderTest @target -Apply -Confirm:$false -SnapshotPath $snapshot -ReadbackDelaySeconds 0 | Out-String
    Assert ($script:state.Writes.Count -eq 1) 'Apply must perform exactly one write.'
    $entries = @($script:state.PreAuthorized)
    Assert ($entries.Count -eq 1 -and $entries[0].appId -eq $ids.TestClient) 'Apply must add only the named test client.'
    Assert ((Join-Ids $entries[0].delegatedPermissionIds) -ceq (Join-Ids $approved)) 'Only the three workflow scopes may be pre-authorized.'
    Assert ($script:state.KnownClients.Count -eq 0) 'Other API settings must stay unchanged.'
    Assert ($output -match 'Verified the exact test-client pre-authorization') 'Apply must confirm the exact readback.'
    Assert (Test-Path -LiteralPath $snapshot) 'Apply must write a rollback snapshot before the change.'
    $saved = Get-Content -LiteralPath $snapshot -Raw
    Assert (@(($saved | ConvertFrom-Json).previousPreAuthorizedApplications).Count -eq 0) 'The snapshot must hold the prior state.'
    Assert ($output -notmatch 'synthetic-token' -and $saved -notmatch 'synthetic-token') 'No credential may be printed or stored.'
    Assert ((Invoke-Apply) -match 'already matches') 'A completed configuration must be a no-op.'
    Assert ($script:state.Writes.Count -eq 1) 'Repeat apply must not write.'
    Write-Output 'PASS: exact single-entry apply, rollback snapshot, claim-free output and repeat-apply idempotency.'

    Reset-Fixture
    $script:state.PreAuthorized.Add(@{ appId = $ids.OtherClient; delegatedPermissionIds = @($ids.Orders) })
    $script:state.PreAuthorized.Add(@{ appId = $ids.ThirdClient; delegatedPermissionIds = @($ids.Payments, $ids.Read) })
    $script:state.PreAuthorized.Add(@{ appId = $ids.TestClient.ToUpperInvariant(); delegatedPermissionIds = @($ids.Read) })
    Invoke-Apply | Out-Null
    $body = @($script:state.Writes[0].Body.api.preAuthorizedApplications)
    Assert ($script:state.Writes.Count -eq 1 -and $body.Count -eq 3) 'Widening must be one write that keeps every entry.'
    Assert ($body[0].appId -eq $ids.OtherClient -and (@($body[0].delegatedPermissionIds) -join ',') -ceq $ids.Orders) 'Unrelated entry changed.'
    Assert ($body[1].appId -eq $ids.ThirdClient -and (@($body[1].delegatedPermissionIds) -join ',') -ceq "$($ids.Payments),$($ids.Read)") 'Unrelated entry changed.'
    Assert ($body[2].appId -ieq $ids.TestClient -and (Join-Ids $body[2].delegatedPermissionIds) -ceq (Join-Ids $approved)) 'An existing subset must widen in place.'
    Write-Output 'PASS: unrelated pre-authorizations are preserved and an existing subset is widened in place.'

    Reset-Fixture
    Invoke-Apply @{ Scopes = @('workflow.read', 'workflow.write') } | Out-Null
    Assert ((Join-Ids $script:state.PreAuthorized[0].delegatedPermissionIds) -ceq (Join-Ids @($ids.Read, $ids.Write))) 'A reduced pre-authorization must hold only the requested scopes.'
    Invoke-Apply | Out-Null
    Assert ($script:state.Writes.Count -eq 2 -and (Join-Ids $script:state.PreAuthorized[0].delegatedPermissionIds) -ceq (Join-Ids $approved)) 'The default scopes must widen the entry.'
    Write-Output 'PASS: requested scope subsets are exact.'

    Reset-Fixture
    $before = $null
    foreach ($bad in @('Orders.Read', 'Payments.Read', 'WORKFLOW.READ', 'api://x/.default')) {
        $caught = $null
        try { & $scriptUnderTest @target -Scopes $bad | Out-Null } catch { $caught = $_ }
        Assert ($null -ne $caught -and [string]$caught -match 'does not belong to the set') "Scope $bad must be rejected by validation."
    }
    Assert ($script:state.Calls.Count -eq 0 -and $script:state.GraphCalls.Count -eq 0) 'A forbidden scope must be rejected before any Azure or Graph call.'
    Write-Output 'PASS: downstream, case-variant and resource-wide scopes are rejected before any call.'

    Reset-Fixture
    $script:state.PreAuthorized.Add(@{ appId = $ids.TestClient; delegatedPermissionIds = @($ids.Read, $ids.Orders) })
    Expect-Rejection 'outside the approved workflow scopes'
    Reset-Fixture
    $script:state.PreAuthorized.Add(@{ appId = $ids.TestClient; delegatedPermissionIds = @($ids.Read) })
    $script:state.PreAuthorized.Add(@{ appId = $ids.TestClient; delegatedPermissionIds = @($ids.Write) })
    Expect-Rejection 'Several pre-authorization entries'
    Write-Output 'PASS: broader or duplicated existing test-client entries stop before writes.'

    Reset-Fixture
    $script:state.PreAuthorized.Add(@{ appId = $ids.OtherClient; delegatedPermissionIds = @($ids.Orders) })
    $script:state.PreAuthorized.Add(@{ appId = $ids.TestClient; delegatedPermissionIds = @($approved) })
    $preview = & $scriptUnderTest @target -Revoke | Out-String
    Assert ($script:state.Writes.Count -eq 0 -and $preview -match 'remove pre-authorization of') 'Revoke must preview by default.'
    Invoke-Apply @{ Revoke = $true } | Out-Null
    $left = @($script:state.PreAuthorized)
    Assert ($script:state.Writes.Count -eq 1 -and $left.Count -eq 1 -and $left[0].appId -eq $ids.OtherClient) 'Revoke must remove only the test client.'
    Assert ((Invoke-Apply @{ Revoke = $true }) -match 'nothing to revoke' -and $script:state.Writes.Count -eq 1) 'Repeat revoke must be a no-op.'
    $script:state.Assignments.Clear()
    $script:state.PreAuthorized.Add(@{ appId = $ids.TestClient; delegatedPermissionIds = @($ids.Read) })
    Invoke-Apply @{ Revoke = $true } | Out-Null
    Assert ($script:state.Writes.Count -eq 2 -and @($script:state.PreAuthorized).Count -eq 1) 'Rollback must not require enrollment.'
    Write-Output 'PASS: scoped revoke previews first, removes only the test client and is idempotent.'

    Reset-Fixture
    $script:state.Assignments.Clear()
    $preview = & $scriptUnderTest @target | Out-String
    Assert ($preview -match 'Blocked: .* not enrolled with Workflow\.User' -and $preview -match 'add pre-authorization of') 'Preview must show the unenrolled signer and the plan.'
    Expect-Rejection 'must already hold Workflow\.User'
    Reset-Fixture
    $script:state.Assignments.Clear()
    $script:state.Assignments.Add(@{ principalId = $ids.OtherUser; principalType = 'User'; appRoleId = $ids.WorkflowUser })
    Expect-Rejection 'must already hold Workflow\.User'
    Reset-Fixture
    $script:state.Assignments.Clear()
    $script:state.Assignments.Add(@{ principalId = $ids.Operator; principalType = 'User'; appRoleId = $ids.Support })
    Expect-Rejection 'must already hold Workflow\.User'
    Reset-Fixture
    $script:state.Assignments.Clear()
    $script:state.Assignments.Add(@{ principalId = $ids.Group; principalType = 'Group'; appRoleId = $ids.WorkflowUser })
    $script:state.Memberships = @($ids.Group)
    Invoke-Apply | Out-Null
    Assert ($script:state.Writes.Count -eq 1) 'Group-assigned enrollment must satisfy the check.'
    Reset-Fixture
    $script:state.Me = @{ id = $ids.Operator; accountEnabled = $false }
    Expect-Rejection 'must be an enabled user'
    Assert ($script:state.Assignments.Count -ge 0 -and @($script:state.GraphCalls | Where-Object { $_.Method -ne 'get' }).Count -eq 0) 'Enrollment checks must never assign a role.'
    Write-Output 'PASS: an unenrolled signer is reported and blocks apply; the script never assigns a role.'

    Reset-Fixture
    $script:state.Account.id = $ids.Tenant
    Expect-Rejection 'subscription could not be verified'
    Reset-Fixture
    $script:state.Tenant = $ids.Subscription
    Expect-Rejection 'not the selected isolated LangGraph'
    Reset-Fixture
    $script:state.Tag = 'maf-order-resolution'
    Expect-Rejection 'not the selected isolated LangGraph'
    Reset-Fixture
    $script:state.Mode = 'assigned_reviewer'
    Expect-Rejection 'not the selected isolated LangGraph'
    Reset-Fixture
    $script:state.SignInAudience = 'AzureADMultipleOrgs'
    Expect-Rejection 'must be single-tenant'
    Reset-Fixture
    Expect-Rejection 'cannot pre-authorize itself' @{ TestClientId = $ids.ApiApp }
    Write-Output 'PASS: wrong subscription, tenant, MAF target, approval mode, multi-tenant app and self pre-authorization are rejected before writes.'

    Reset-Fixture
    $script:state.Credential.tenant = $ids.Subscription
    Expect-Rejection 'Graph credential could not be verified'
    Assert ($script:state.GraphCalls.Count -eq 0) 'Wrong-tenant token must never reach Graph.'
    Reset-Fixture
    $script:state.Credential.subscription = $ids.Tenant
    Expect-Rejection 'Graph credential could not be verified'
    Assert ($script:state.GraphCalls.Count -eq 0) 'Wrong-subscription token must never reach Graph.'
    Reset-Fixture
    $script:state.ApiLookupAppId = $ids.OtherClient
    Expect-Rejection 'application identity could not be verified'
    Reset-Fixture
    $script:state.FailGraph = $true
    Expect-Rejection 'Synthetic Graph request failure'
    Write-Output 'PASS: wrong credential tenant, subscription, Graph identity and Graph errors fail before writes.'

    Reset-Fixture
    $script:state.ConcurrentOnRead = 2
    Expect-Rejection 'changed after the preview'
    Write-Output 'PASS: a concurrent API change stops the collection-replacing write.'

    Reset-Fixture
    $script:state.FailPatch = $true
    Expect-Rejection 'Graph write did not complete; run the preview again' -AllowSnapshot
    Assert ($script:state.Writes.Count -eq 1) 'An unconfirmed write must not be retried.'
    Reset-Fixture
    $script:state.DropPatch = $true
    $caught = $null
    try { & $scriptUnderTest @target -Apply -Confirm:$false -SnapshotPath (New-SnapshotPath) -ReadbackAttempts 2 -ReadbackDelaySeconds 0 | Out-Null } catch { $caught = $_ }
    Assert ($null -ne $caught -and [string]$caught -match 'readback has not converged') 'A write that never reads back must fail.'
    Assert ($script:state.Writes.Count -eq 1 -and $script:state.ApplicationReads -ge 4) 'Readback must poll without re-sending the write.'
    Reset-Fixture
    $script:state.ClobberOnPatch = $true
    Expect-Rejection 'readback has not converged' -AllowSnapshot
    Write-Output 'PASS: unconfirmed, unread and collateral-changing writes fail closed without retry.'

    Reset-Fixture
    $defaulted = $target.Clone()
    $defaulted.Remove('TestClientId')
    $preview = & $scriptUnderTest @defaulted | Out-String
    Assert ($preview -match '04b07795-8ddb-461a-bbee-02f9e1bf7b46') 'The approved Azure CLI client must be the default test client.'
    Assert ($script:state.Writes.Count -eq 0) 'The default preview must not write.'
    Write-Output 'PASS: the default test client is the approved Azure CLI client ID.'
} finally {
    Remove-Item -LiteralPath $scratch -Recurse -Force -ErrorAction SilentlyContinue
}
