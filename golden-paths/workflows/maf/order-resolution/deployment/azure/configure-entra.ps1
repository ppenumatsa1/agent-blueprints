[CmdletBinding()]
param(
    [switch]$Apply,
    [ValidateSet('AzureCli', 'Azd')]
    [string]$DeploymentMode = 'AzureCli',
    [string]$SubscriptionId = $env:AZURE_SUBSCRIPTION_ID,
    [string]$TenantId = $env:AZURE_TENANT_ID,
    [string]$ExpectedUser = $env:AZURE_EXPECTED_USER,
    [string]$Location = $env:AZURE_LOCATION,
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string]$ApiDisplayName,
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string]$SpaDisplayName,
    [string]$ApiAppIdUri,
    [string]$FrontendRedirectUri,
    [string]$HostedServicePrincipalObjectId,
    [string]$OperatorObjectId,
    [string[]]$OperatorClientApplicationIds = @(
        '04b07795-8ddb-461a-bbee-02f9e1bf7b46'
    )
)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\common.ps1"

if ($ApiDisplayName -ieq $SpaDisplayName) {
    throw 'API and SPA application display names must be distinct.'
}

function Get-ExactApplication {
    param(
        [Parameter(Mandatory)]
        [string]$DisplayName
    )
    $raw = az ad app list --display-name $DisplayName --output json --only-show-errors
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to query Entra application $DisplayName."
    }
    $applications = @(
        $raw |
            ConvertFrom-Json |
            Where-Object { $_.displayName -ceq $DisplayName }
    )
    if ($applications.Count -gt 1) {
        throw "More than one Entra application uses display name $DisplayName."
    }
    return $applications | Select-Object -First 1
}

function Ensure-Application {
    param(
        [Parameter(Mandatory)]
        [string]$DisplayName
    )
    $application = Get-ExactApplication -DisplayName $DisplayName
    if (-not $application) {
        if (-not $Apply) {
            throw "Entra application $DisplayName is not configured."
        }
        az ad app create `
            --display-name $DisplayName `
            --sign-in-audience AzureADMyOrg `
            --output none `
            --only-show-errors
        if ($LASTEXITCODE -ne 0) {
            throw "Entra application create outcome is unconfirmed for $DisplayName; reconcile before retrying."
        }
        $application = Get-ExactApplication -DisplayName $DisplayName
        if (-not $application) {
            throw "Entra application create was acknowledged but readback failed for $DisplayName; reconcile before retrying."
        }
    }
    if ($application.signInAudience -cne 'AzureADMyOrg') {
        throw "Entra application $DisplayName must be single-tenant."
    }
    return $application
}

function Get-StableId {
    param(
        [AllowNull()]
        [object[]]$Items,
        [Parameter(Mandatory)]
        [string]$Value,
        [string]$PreferredId
    )
    $matchingItems = @($Items | Where-Object { $_.value -ceq $Value })
    if ($matchingItems.Count -gt 1) {
        throw "Duplicate Entra permission value: $Value"
    }
    if ($matchingItems.Count -eq 1) {
        return [string]$matchingItems[0].id
    }
    if ($PreferredId) {
        if (@($Items | Where-Object { $_.id -ieq $PreferredId }).Count -ne 0) {
            throw "Entra permission ID collision for $Value."
        }
        return $PreferredId
    }
    return [guid]::NewGuid().ToString()
}

function Assert-DemoRoles {
    param([AllowNull()][object[]]$Items)
    foreach ($value in @('Order.Support', 'Order.Supervisor')) {
        $matchingRoles = @($Items | Where-Object { $_.value -ceq $value })
        if ($matchingRoles.Count -gt 1) {
            throw "Duplicate Entra permission value: $value"
        }
        if ($matchingRoles.Count -eq 1) {
            $memberTypes = @($matchingRoles[0].allowedMemberTypes | Where-Object { $null -ne $_ })
            if ($matchingRoles[0].isEnabled -ne $true -or $memberTypes.Count -ne 1 -or $memberTypes[0] -cne 'User') {
                throw "Existing Entra demo role $value is disabled or not user-only."
            }
        }
    }
}

function Invoke-GraphJson {
    param(
        [Parameter(Mandatory)]
        [ValidateSet('patch', 'post')]
        [string]$Method,
        [Parameter(Mandatory)]
        [string]$Url,
        [Parameter(Mandatory)]
        [hashtable]$Body,
        [Parameter(Mandatory)]
        [int]$Depth,
        [ValidateSet('json', 'none')]
        [string]$Output = 'none'
    )
    $bodyPath = Join-Path ([System.IO.Path]::GetTempPath()) (
        "agent-blueprints-graph-{0}.json" -f [guid]::NewGuid().ToString('N')
    )
    try {
        $Body |
            ConvertTo-Json -Depth $Depth -Compress |
            Set-Content -LiteralPath $bodyPath -Encoding utf8NoBOM
        $bodyArgument = "@$bodyPath"
        $result = az rest `
            --method $Method `
            --url $Url `
            --headers 'Content-Type=application/json' `
            --body $bodyArgument `
            --output $Output `
            --only-show-errors
        if ($LASTEXITCODE -ne 0) {
            throw "Microsoft Graph $Method failed for $Url."
        }
        return $result
    }
    finally {
        Remove-Item -LiteralPath $bodyPath -Force -ErrorAction SilentlyContinue
    }
}

function Invoke-GraphPatch {
    param(
        [Parameter(Mandatory)]
        [string]$ObjectId,
        [Parameter(Mandatory)]
        [hashtable]$Body
    )
    try {
        Invoke-GraphJson `
            -Method patch `
            -Url "https://graph.microsoft.com/v1.0/applications/$ObjectId" `
            -Body $Body `
            -Depth 12
    }
    catch {
        throw "Unable to update Entra application object $ObjectId."
    }
}

function Invoke-GraphPost {
    param(
        [Parameter(Mandatory)]
        [string]$Url,
        [Parameter(Mandatory)]
        [hashtable]$Body
    )
    try {
        $result = Invoke-GraphJson `
            -Method post `
            -Url $Url `
            -Body $Body `
            -Depth 8 `
            -Output json
    }
    catch {
        throw "Unable to create Microsoft Graph resource at $Url."
    }
    return $result | ConvertFrom-Json
}

function Ensure-ServicePrincipal {
    param(
        [Parameter(Mandatory)]
        [string]$ApplicationId
    )
    $applicationGuid = [guid]::Empty
    if (-not [guid]::TryParse($ApplicationId, [ref]$applicationGuid)) {
        throw 'Service principal application ID must be a GUID.'
    }
    $raw = az ad sp list --filter "appId eq '$applicationGuid'" --output json --only-show-errors
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to inspect service principals for application $ApplicationId; no create was attempted."
    }
    $principals = @($raw | ConvertFrom-Json | Where-Object { $_.appId -ieq $ApplicationId })
    if ($principals.Count -gt 1) {
        throw "Multiple service principals match application $ApplicationId."
    }
    if ($principals.Count -eq 0) {
        if (-not $Apply) {
            throw "Service principal for application $ApplicationId is not configured."
        }
        az ad sp create --id $ApplicationId --output none --only-show-errors
        if ($LASTEXITCODE -ne 0) {
            throw "Service principal create outcome is unconfirmed for $ApplicationId; reconcile before retrying."
        }
        $raw = az ad sp show --id $ApplicationId --output json --only-show-errors
        if ($LASTEXITCODE -ne 0) {
            throw "Service principal create was acknowledged but readback failed for $ApplicationId; reconcile before retrying."
        }
        return $raw | ConvertFrom-Json
    }
    return $principals[0]
}

function Set-AzdEnvironmentValue {
    param(
        [Parameter(Mandatory)]
        [string]$Name,
        [Parameter(Mandatory)]
        [string]$Value
    )
    $previousUserAgent = $env:AZURE_DEV_USER_AGENT
    try {
        $env:AZURE_DEV_USER_AGENT = 'microsoft_foundry_skill'
        azd env set $Name $Value --no-prompt | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw "Unable to set azd environment value $Name."
        }
    }
    finally {
        $env:AZURE_DEV_USER_AGENT = $previousUserAgent
    }
}

function Assert-FrontendRedirectUri {
    param(
        [Parameter(Mandatory)]
        [string]$Value
    )
    $parsed = $null
    if (
        -not [uri]::TryCreate($Value, [System.UriKind]::Absolute, [ref]$parsed) -or
        $parsed.Scheme -cne 'https' -or
        $parsed.UserInfo -or
        $parsed.Query -or
        $parsed.Fragment -or
        $parsed.AbsolutePath -notin @('', '/')
    ) {
        throw 'FrontendRedirectUri must be one HTTPS origin without path, query, or fragment.'
    }
    return $parsed.GetLeftPart([System.UriPartial]::Authority)
}

if ($DeploymentMode -ceq 'Azd') {
    & "$PSScriptRoot\preflight.ps1" `
        -DeploymentMode Azd `
        -FromAzdEnvironment | Out-Null
    $values = Get-AzdEnvironmentValues
    $SubscriptionId = Get-RequiredValue $values 'AZURE_SUBSCRIPTION_ID'
    $TenantId = Get-RequiredValue $values 'AZURE_TENANT_ID'
}
else {
    & "$PSScriptRoot\preflight.ps1" `
        -DeploymentMode AzureCli `
        -SubscriptionId $SubscriptionId `
        -TenantId $TenantId `
        -ExpectedUser $ExpectedUser `
        -Location $Location | Out-Null
}

$activeTenant = az account show --query tenantId --output tsv --only-show-errors
if ($LASTEXITCODE -ne 0 -or $activeTenant -cne $TenantId) {
    throw 'Azure CLI tenant does not match the selected deployment context.'
}

$apiApplication = Ensure-Application -DisplayName $ApiDisplayName
Assert-DemoRoles -Items @($apiApplication.appRoles)
$spaApplication = Ensure-Application -DisplayName $SpaDisplayName
$operatorClientIds = @(
    $OperatorClientApplicationIds |
        ForEach-Object {
            $clientId = [guid]::Empty
            if (-not [guid]::TryParse($_, [ref]$clientId)) {
                throw 'OperatorClientApplicationIds must contain Entra application GUIDs.'
            }
            $clientId.ToString()
        } |
        Sort-Object -Unique
)
$resolvedApiAppIdUri = if ($ApiAppIdUri) { $ApiAppIdUri } else { "api://$($apiApplication.appId)" }
if ($resolvedApiAppIdUri -cne "api://$($apiApplication.appId)") {
    throw 'ApiAppIdUri must use the API application client ID.'
}

$redirectUris = @(
    'http://localhost:5173'
    'http://localhost:8080'
)
$redirectUris += @($spaApplication.spa.redirectUris | Where-Object { $null -ne $_ })
if ($FrontendRedirectUri) {
    $redirectUris += Assert-FrontendRedirectUri -Value $FrontendRedirectUri
}
$redirectUris = @($redirectUris | Sort-Object -Unique)

$existingScopes = @($apiApplication.api.oauth2PermissionScopes)
$scopeDefinitions = @(
    @{
        value                   = 'workflow.read'
        adminConsentDisplayName = 'Read workflow cases'
        adminConsentDescription = 'Read workflow cases available to the signed-in user.'
        userConsentDisplayName  = 'Read workflow cases'
        userConsentDescription  = 'Read workflow cases available to you.'
    }
    @{
        value                   = 'workflow.write'
        adminConsentDisplayName = 'Create workflow cases'
        adminConsentDescription = 'Create workflow cases for the signed-in user.'
        userConsentDisplayName  = 'Create workflow cases'
        userConsentDescription  = 'Create workflow cases for you.'
    }
    @{
        value                   = 'workflow.approve'
        adminConsentDisplayName = 'Decide authorized workflow cases'
        adminConsentDescription = 'Approve or reject workflow cases permitted by application policy.'
        userConsentDisplayName  = 'Decide authorized workflow cases'
        userConsentDescription  = 'Approve or reject workflow cases permitted by application policy.'
    }
)
$scopes = @(
    foreach ($definition in $scopeDefinitions) {
        @{
            id                      = Get-StableId -Items $existingScopes -Value $definition.value
            isEnabled               = $true
            type                    = 'User'
            value                   = $definition.value
            adminConsentDisplayName = $definition.adminConsentDisplayName
            adminConsentDescription = $definition.adminConsentDescription
            userConsentDisplayName  = $definition.userConsentDisplayName
            userConsentDescription  = $definition.userConsentDescription
        }
    }
)

$existingRoles = @($apiApplication.appRoles)
$roleDefinitions = @(
    @{
        value              = 'Workflow.User'
        displayName        = 'Workflow user'
        description        = 'Access workflow cases permitted by the application authorization policy.'
        allowedMemberTypes = @('User')
    }
    @{
        value              = 'Workflow.Approver'
        displayName        = 'Workflow approver'
        description        = 'Approve or reject assigned workflow cases.'
        allowedMemberTypes = @('User')
    }
    @{
        value              = 'Order.Support'
        preferredId        = 'c0f1c53e-4e16-54bc-908c-92a05d57a6ca'
        displayName        = 'Order support'
        description        = 'Access permitted order information.'
        allowedMemberTypes = @('User')
    }
    @{
        value              = 'Order.Supervisor'
        preferredId        = 'b7556710-1b1b-50b9-a887-6ef76a20253c'
        displayName        = 'Order supervisor'
        description        = 'Access permitted order and payment information.'
        allowedMemberTypes = @('User')
    }
    @{
        value              = 'Acceptance.Operator'
        displayName        = 'Acceptance operator'
        description        = 'Run bounded synthetic acceptance controls in an explicitly enabled environment.'
        allowedMemberTypes = @('User')
    }
    @{
        value              = 'Hosted.Workflow.Invoke'
        displayName        = 'Hosted workflow service'
        description        = 'Use internal hosted-workflow business-state operations.'
        allowedMemberTypes = @('Application')
    }
)
$roles = @(
    foreach ($definition in $roleDefinitions) {
        $id = Get-StableId -Items $existingRoles -Value $definition.value -PreferredId $definition.preferredId
        $existingDemoRole = @($existingRoles | Where-Object {
                $_.value -ceq $definition.value -and $_.value -cin @('Order.Support', 'Order.Supervisor')
            })
        if ($existingDemoRole.Count -eq 1) {
            $existingDemoRole[0]
            continue
        }
        @{
            id                 = $id
            allowedMemberTypes = $definition.allowedMemberTypes
            description        = $definition.description
            displayName        = $definition.displayName
            isEnabled          = $true
            value              = $definition.value
        }
    }
    $existingRoles | Where-Object { $null -ne $_ -and $_.value -cnotin @($roleDefinitions.value) }
)
$scopes += @($existingScopes | Where-Object { $null -ne $_ -and $_.value -cnotin @($scopeDefinitions.value) })
$bootstrapScopeIds = @($scopes | Where-Object { $_.value -cin @($scopeDefinitions.value) } | ForEach-Object { $_.id })
$identifierUris = @(@($apiApplication.identifierUris) + @($resolvedApiAppIdUri) | Where-Object { $null -ne $_ } | Sort-Object -Unique)
foreach ($collection in @(@{ name = 'role'; items = $roles }, @{ name = 'scope'; items = $scopes })) {
    $ids = @{}
    foreach ($item in $collection.items) {
        $id = [guid]::Empty
        if (-not [guid]::TryParse([string]$item.id, [ref]$id) -or $id -eq [guid]::Empty -or $ids.ContainsKey($id.ToString())) {
            throw "Invalid or duplicate Entra $($collection.name) ID."
        }
        $ids[$id.ToString()] = $true
    }
}

# Preserve unrelated preauthorizations and permissions when reconciling the API.
$preauthorizations = @(
    foreach ($entry in @($apiApplication.api.preAuthorizedApplications | Where-Object { $null -ne $_ })) {
        if ($entry.appId -cin (@($spaApplication.appId) + $operatorClientIds)) {
            @{
                appId                  = $entry.appId
                delegatedPermissionIds = @(@($entry.delegatedPermissionIds) + $bootstrapScopeIds | Sort-Object -Unique)
            }
        }
        else { $entry }
    }
    foreach ($clientId in @(@($spaApplication.appId) + $operatorClientIds | Sort-Object -Unique)) {
        if ($clientId -cnotin @($apiApplication.api.preAuthorizedApplications.appId)) {
            @{ appId = $clientId; delegatedPermissionIds = $bootstrapScopeIds }
        }
    }
)
$spaResourceAccess = @(
    foreach ($entry in @($spaApplication.requiredResourceAccess | Where-Object { $null -ne $_ })) {
        if ($entry.resourceAppId -cne $apiApplication.appId) { $entry }
    }
    @{
        resourceAppId  = $apiApplication.appId
        resourceAccess = @(
            foreach ($entry in @($spaApplication.requiredResourceAccess | Where-Object { $_.resourceAppId -ceq $apiApplication.appId })) {
                $entry.resourceAccess
            }
            foreach ($scope in @($scopes | Where-Object { $_.value -cin @($scopeDefinitions.value) })) {
                if ($scope.id -cnotin @($spaApplication.requiredResourceAccess | Where-Object { $_.resourceAppId -ceq $apiApplication.appId } | ForEach-Object { $_.resourceAccess } | Where-Object { $_.type -ceq 'Scope' } | ForEach-Object { $_.id })) {
                    @{ id = $scope.id; type = 'Scope' }
                }
            }
        )
    }
)

if ($Apply) {
    Invoke-GraphPatch -ObjectId $apiApplication.id -Body @{
        signInAudience = 'AzureADMyOrg'
        identifierUris = $identifierUris
        appRoles       = $roles
        api            = @{
            requestedAccessTokenVersion = 2
            oauth2PermissionScopes      = $scopes
            preAuthorizedApplications   = @($apiApplication.api.preAuthorizedApplications | Where-Object { $null -ne $_ })
        }
    }
    $scopeIds = @($scopes.id | Sort-Object)
    $publishedScopeIds = @()
    foreach ($attempt in 1..10) {
        $apiApplication = Get-ExactApplication -DisplayName $ApiDisplayName
        $publishedScopeIds = @(
            $apiApplication.api.oauth2PermissionScopes.id | Sort-Object
        )
        if (
            $publishedScopeIds.Count -eq $scopeIds.Count -and
            -not (Compare-Object $scopeIds $publishedScopeIds)
        ) {
            break
        }
        Start-Sleep -Seconds 1
    }
    if (
        $publishedScopeIds.Count -ne $scopeIds.Count -or
        (Compare-Object $scopeIds $publishedScopeIds)
    ) {
        throw 'Microsoft Graph did not publish the configured delegated scopes.'
    }
    Invoke-GraphPatch -ObjectId $apiApplication.id -Body @{
        signInAudience = 'AzureADMyOrg'
        identifierUris = $identifierUris
        appRoles       = $roles
        api            = @{
            requestedAccessTokenVersion = 2
            oauth2PermissionScopes      = $scopes
            preAuthorizedApplications   = $preauthorizations
        }
    }
    Invoke-GraphPatch -ObjectId $spaApplication.id -Body @{
        signInAudience         = 'AzureADMyOrg'
        spa                    = @{
            redirectUris = $redirectUris
        }
        requiredResourceAccess = $spaResourceAccess
    }

    if ($DeploymentMode -ceq 'Azd') {
        Set-AzdEnvironmentValue -Name 'AZURE_API_ENTRA_CLIENT_ID' -Value $apiApplication.appId
        Set-AzdEnvironmentValue -Name 'AZURE_API_ENTRA_APP_ID_URI' -Value $resolvedApiAppIdUri
        Set-AzdEnvironmentValue -Name 'AZURE_SPA_ENTRA_CLIENT_ID' -Value $spaApplication.appId
    }
}

$apiApplication = Get-ExactApplication -DisplayName $ApiDisplayName
$spaApplication = Get-ExactApplication -DisplayName $SpaDisplayName
$apiServicePrincipal = Ensure-ServicePrincipal -ApplicationId $apiApplication.appId
$configuredScopes = @($apiApplication.api.oauth2PermissionScopes)
$configuredRoles = @($apiApplication.appRoles)
$configuredHostedServiceRoles = @(
    $configuredRoles |
        Where-Object {
            $_.value -ceq 'Hosted.Workflow.Invoke' -and
            @($_.allowedMemberTypes).Count -eq 1 -and
            $_.allowedMemberTypes[0] -ceq 'Application'
        }
)
$configuredPreauthorization = @(
    $apiApplication.api.preAuthorizedApplications |
        Where-Object {
            $_.appId -cin (@($spaApplication.appId) + $operatorClientIds)
        }
)
$configuredAccess = @(
    $spaApplication.requiredResourceAccess |
        Where-Object { $_.resourceAppId -ceq $apiApplication.appId }
)
$requiredScopeIds = @($bootstrapScopeIds | Sort-Object)
$configuredClientIds = @($configuredPreauthorization.appId | Sort-Object)
$requiredClientIds = @(
    (@($spaApplication.appId) + $operatorClientIds) | Sort-Object -Unique
)
$configuredClientsHaveScopes = @(
    $configuredPreauthorization |
        Where-Object {
            $delegatedIds = @($_.delegatedPermissionIds)
            @($requiredScopeIds | Where-Object { $_ -notin $delegatedIds }).Count -gt 0
        }
).Count -eq 0
$configuredResourceScopeIds = @(
    $configuredAccess.resourceAccess |
        Where-Object { $_.type -ceq 'Scope' } |
        ForEach-Object { [string]$_.id } |
        Sort-Object
)
$configuredScopeValues = @($configuredScopes.value | Sort-Object)
$requiredScopeValues = @($scopeDefinitions.value | Sort-Object)
$configuredRoleValues = @($configuredRoles.value | Sort-Object)
$requiredRoleValues = @($roleDefinitions.value | Sort-Object)

$valid = (
    $apiApplication.signInAudience -ceq 'AzureADMyOrg' -and
    $spaApplication.signInAudience -ceq 'AzureADMyOrg' -and
    $resolvedApiAppIdUri -in @($apiApplication.identifierUris) -and
    @($requiredScopeValues | Where-Object { $_ -cnotin $configuredScopeValues }).Count -eq 0 -and
    @($requiredRoleValues | Where-Object { $_ -cnotin $configuredRoleValues }).Count -eq 0 -and
    $configuredHostedServiceRoles.Count -eq 1 -and
    @($redirectUris | Where-Object { $_ -notin @($spaApplication.spa.redirectUris) }).Count -eq 0 -and
    -not (Compare-Object $requiredClientIds $configuredClientIds) -and
    $configuredClientsHaveScopes -and
    @($requiredScopeIds | Where-Object { $_ -notin $configuredResourceScopeIds }).Count -eq 0
)
if (-not $valid) {
    throw 'Entra application validation failed.'
}

$hostedServiceRole = $configuredRoles |
    Where-Object { $_.value -ceq 'Hosted.Workflow.Invoke' } |
    Select-Object -First 1
$apiAssignmentUrl =
"https://graph.microsoft.com/v1.0/servicePrincipals/$($apiServicePrincipal.id)/appRoleAssignments"
$apiAssignmentPayload = az rest `
    --method get `
    --url $apiAssignmentUrl `
    --output json `
    --only-show-errors
if ($LASTEXITCODE -ne 0) {
    throw 'Unable to inspect API service-principal app-role assignments.'
}
$apiSelfAssignments = @(
    ($apiAssignmentPayload | ConvertFrom-Json).value |
        Where-Object {
            $_.resourceId -ceq $apiServicePrincipal.id -and
            $_.appRoleId -ceq $hostedServiceRole.id
        }
)
if ($apiSelfAssignments.Count -ne 0) {
    throw 'The API bootstrap service principal must not hold the hosted-service role.'
}
$hostedServiceAssignment = $null
if ($HostedServicePrincipalObjectId) {
    $hostedPrincipalGuid = [guid]::Empty
    if (-not [guid]::TryParse($HostedServicePrincipalObjectId, [ref]$hostedPrincipalGuid)) {
        throw 'HostedServicePrincipalObjectId must be one Entra object GUID.'
    }
    $assignmentUrl =
    "https://graph.microsoft.com/v1.0/servicePrincipals/$HostedServicePrincipalObjectId/appRoleAssignments"
    $assignmentPayload = az rest `
        --method get `
        --url $assignmentUrl `
        --output json `
        --only-show-errors
    if ($LASTEXITCODE -ne 0) {
        throw 'Unable to inspect hosted-service API app-role assignments.'
    }
    $hostedServiceAssignments = @(
        ($assignmentPayload | ConvertFrom-Json).value |
            Where-Object {
                $_.resourceId -ceq $apiServicePrincipal.id -and
                $_.appRoleId -ceq $hostedServiceRole.id
            }
    )
    if ($hostedServiceAssignments.Count -gt 1) {
        throw 'Duplicate hosted-service API app-role assignments exist.'
    }
    if ($hostedServiceAssignments.Count -eq 0) {
        if (-not $Apply) {
            throw 'Hosted-service API app-role assignment is not configured.'
        }
        $hostedServiceAssignment = Invoke-GraphPost -Url $assignmentUrl -Body @{
            principalId = $HostedServicePrincipalObjectId
            resourceId  = $apiServicePrincipal.id
            appRoleId   = $hostedServiceRole.id
        }
    }
    else {
        $hostedServiceAssignment = $hostedServiceAssignments[0]
    }
}

$operatorAssignments = @()
if ($OperatorObjectId) {
    $operatorGuid = [guid]::Empty
    if (-not [guid]::TryParse($OperatorObjectId, [ref]$operatorGuid)) {
        throw 'OperatorObjectId must be one Entra object GUID.'
    }
    $operatorRoles = @(
        $configuredRoles |
            Where-Object { $_.value -cin @('Workflow.Approver', 'Acceptance.Operator') }
    )
    if ($operatorRoles.Count -ne 2) {
        throw 'The operator app roles are not configured exactly once.'
    }
    $assignedPayload = az rest `
        --method get `
        --url "https://graph.microsoft.com/v1.0/servicePrincipals/$($apiServicePrincipal.id)/appRoleAssignedTo" `
        --output json `
        --only-show-errors
    if ($LASTEXITCODE -ne 0) {
        throw 'Unable to inspect operator API app-role assignments.'
    }
    $assigned = @((($assignedPayload | ConvertFrom-Json).value))
    foreach ($role in $operatorRoles) {
        $assignments = @(
            $assigned |
                Where-Object {
                    $_.principalId -ceq $OperatorObjectId -and
                    $_.appRoleId -ceq $role.id
                }
        )
        if ($assignments.Count -gt 1) {
            throw "Duplicate operator app-role assignments exist for $($role.value)."
        }
        if ($assignments.Count -eq 0) {
            if (-not $Apply) {
                throw "Operator app-role assignment is not configured for $($role.value)."
            }
            $assignments = @(
                Invoke-GraphPost `
                    -Url "https://graph.microsoft.com/v1.0/servicePrincipals/$($apiServicePrincipal.id)/appRoleAssignedTo" `
                    -Body @{
                    principalId = $OperatorObjectId
                    resourceId  = $apiServicePrincipal.id
                    appRoleId   = $role.id
                }
            )
        }
        $operatorAssignments += [ordered]@{
            role         = $role.value
            assignmentId = $assignments[0].id
        }
    }
}

[ordered]@{
    status                            = 'passed'
    mutationPerformed                 = [bool]$Apply
    tenantId                          = $TenantId
    apiClientId                       = $apiApplication.appId
    apiAppIdUri                       = $resolvedApiAppIdUri
    apiServicePrincipalObjectId       = $apiServicePrincipal.id
    spaClientId                       = $spaApplication.appId
    preAuthorizedClientApplicationIds = $requiredClientIds
    redirectUris                      = $redirectUris
    delegatedScopes                   = @($scopeDefinitions.value)
    appRoles                          = @($roleDefinitions.value)
    hostedServiceAppRoleId            = $hostedServiceRole.id
    hostedServiceRoleValue            = $hostedServiceRole.value
    hostedServiceAssignmentId         = $hostedServiceAssignment.id
    operatorObjectId                  = $OperatorObjectId
    operatorAssignments               = $operatorAssignments
} | ConvertTo-Json -Depth 5
