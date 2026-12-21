$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Assert-Contract([bool] $Condition, [string] $Message) {
    if (-not $Condition) {
        throw $Message
    }
}

$templates = @{}
$resourceLists = @{}
foreach ($name in @('foundation', 'workloads', 'postgres-firewall')) {
    $path = Join-Path $PSScriptRoot "$name.bicep"
    $json = az bicep build --file $path --stdout --only-show-errors | Out-String
    Assert-Contract ($LASTEXITCODE -eq 0) "$name compilation failed"
    $templates[$name] = $json | ConvertFrom-Json
    if ($templates[$name].resources -is [array]) {
        $resourceLists[$name] = $templates[$name].resources
    } else {
        Assert-Contract ($templates[$name].PSObject.Properties.Name -contains 'languageVersion' -and $templates[$name].languageVersion -eq '2.0') "$name has an unsupported ARM resource shape"
        $resourceLists[$name] = @($templates[$name].resources.PSObject.Properties.Value)
    }
    az bicep lint --file $path --only-show-errors
    Assert-Contract ($LASTEXITCODE -eq 0) "$name lint failed"
}

$foundation = $templates.foundation
$workloads = $templates.workloads
$firewall = $templates['postgres-firewall']
$forbidden = @($resourceLists.foundation | Where-Object {
    $_.type -match '^Microsoft\.(Storage|Network)/'
})
Assert-Contract ($forbidden.Count -eq 0) 'Storage or private-network resources remain'
foreach ($name in @('storageName', 'virtualNetworkAddressPrefix', 'containerAppsSubnetPrefix', 'privateEndpointsSubnetPrefix', 'postgresFirewallRules')) {
    Assert-Contract (-not ($foundation.parameters.PSObject.Properties.Name -contains $name)) "Obsolete parameter: $name"
}
$environment = @($resourceLists.foundation | Where-Object type -eq 'Microsoft.App/managedEnvironments')[0]
Assert-Contract ($environment.properties.publicNetworkAccess -eq 'Enabled') 'ACA public networking is required'
Assert-Contract (-not ($environment.properties.PSObject.Properties.Name -contains 'vnetConfiguration')) 'ACA VNet dependency remains'
$postgres = @($resourceLists.foundation | Where-Object type -eq 'Microsoft.DBforPostgreSQL/flexibleServers')[0]
Assert-Contract ($postgres.properties.network.publicNetworkAccess -eq 'Enabled') 'PostgreSQL public networking is required'
Assert-Contract ($postgres.properties.authConfig.activeDirectoryAuth -eq 'Enabled') 'Entra DB auth is required'
Assert-Contract ($postgres.properties.authConfig.passwordAuth -eq 'Disabled') 'Password DB auth must stay disabled'
foreach ($setting in @{ require_secure_transport = 'ON'; ssl_min_protocol_version = 'TLSv1.2' }.GetEnumerator()) {
    $configuration = @($resourceLists.foundation | Where-Object {
        $_.type -eq 'Microsoft.DBforPostgreSQL/flexibleServers/configurations' -and $_.name -like "*'$($setting.Key)'*"
    })
    Assert-Contract ($configuration.Count -eq 1 -and $configuration[0].properties.value -eq $setting.Value) "Missing TLS setting: $($setting.Key)"
}
$rule = @($resourceLists['postgres-firewall'] | Where-Object type -eq 'Microsoft.DBforPostgreSQL/flexibleServers/firewallRules')[0]
Assert-Contract ($rule.properties.startIpAddress -eq $rule.properties.endIpAddress) 'Firewall ranges are forbidden'
Assert-Contract ($rule.properties.startIpAddress -match "parameters\('acaEgressIpAddresses'\)") 'Firewall must use ACA egress input'
Assert-Contract ($firewall.parameters.acaEgressIpAddresses.minLength -eq 1) 'Empty egress must fail closed'
$deployment = @($resourceLists.workloads | Where-Object type -eq 'Microsoft.Resources/deployments')[0]
$source = $deployment.properties.parameters.acaEgressIpAddresses.value
Assert-Contract ($source -match 'outboundIpAddresses' -and $source -notmatch 'staticIp') 'Firewall source must be workload egress'
Assert-Contract ($workloads.parameters.deployFulfillment.defaultValue -eq $false) 'Fulfillment must remain opt-in'
Assert-Contract ($workloads.parameters.enableFulfillmentSchedule.defaultValue -eq $false) 'Schedule must remain opt-in'
foreach ($name in @('foundation', 'workloads', 'postgres-firewall')) {
    $json = $templates[$name] | ConvertTo-Json -Depth 100
    Assert-Contract ($json -notmatch '0\.0\.0\.0|255\.255\.255\.255') 'Broad firewall sentinel detected'
}
Write-Output 'PASS: three Bicep templates compile/lint; public endpoints, Entra/TLS, no private/storage resources, single-IP workload-egress rules and opt-in schedule verified.'
