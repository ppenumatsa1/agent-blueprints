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
Assert-Contract ($foundation.parameters.postgresLocation.defaultValue -eq "[parameters('location')]") 'Database region must default to the application region'
Assert-Contract ($postgres.location -eq "[parameters('postgresLocation')]") 'A database-only regional fallback must not move application resources'
Assert-Contract ($foundation.parameters.postgresServerName.defaultValue -eq "[format('{0}-pg', parameters('prefix'))]") 'Database name must retain the original prefix-based default'
Assert-Contract ($postgres.name -eq "[parameters('postgresServerName')]") 'A regional retry must allow a new database name without renaming application resources'
foreach ($resource in $resourceLists.foundation | Where-Object { $_.type -notmatch '^Microsoft.DBforPostgreSQL/' }) {
    if ($resource.PSObject.Properties.Name -contains 'location') {
        Assert-Contract ($resource.location -eq "[parameters('location')]") 'Database fallback must preserve the application region'
    }
}
Assert-Contract ($postgres.properties.network.publicNetworkAccess -eq 'Enabled') 'PostgreSQL public networking is required'
Assert-Contract ($postgres.properties.authConfig.activeDirectoryAuth -eq 'Enabled') 'Entra DB auth is required'
Assert-Contract ($postgres.properties.authConfig.passwordAuth -eq 'Disabled') 'Password DB auth must stay disabled'
foreach ($setting in @{ require_secure_transport = 'ON'; ssl_min_protocol_version = 'TLSv1.2' }.GetEnumerator()) {
    $configuration = @($resourceLists.foundation | Where-Object {
        $_.type -eq 'Microsoft.DBforPostgreSQL/flexibleServers/configurations' -and $_.name -like "*'$($setting.Key)'*"
    })
    Assert-Contract ($configuration.Count -eq 1 -and $configuration[0].properties.value -eq $setting.Value) "Missing TLS setting: $($setting.Key)"
}
$minimumTls = @($resourceLists.foundation | Where-Object {
    $_.type -eq 'Microsoft.DBforPostgreSQL/flexibleServers/configurations' -and $_.name -like '*ssl_min_protocol_version*'
})[0]
$postgresAdmin = @($resourceLists.foundation | Where-Object type -eq 'Microsoft.DBforPostgreSQL/flexibleServers/administrators')[0]
Assert-Contract (($minimumTls.dependsOn -join ' ') -match 'requireTls|require_secure_transport') 'PostgreSQL TLS configuration writes must be serialized'
Assert-Contract (($postgresAdmin.dependsOn -join ' ') -match 'minimumTls|ssl_min_protocol_version') 'Entra administration must follow completed TLS configuration'
$rules = @($resourceLists['postgres-firewall'] | Where-Object type -eq 'Microsoft.DBforPostgreSQL/flexibleServers/firewallRules')
foreach ($candidate in $rules) {
    Assert-Contract ($candidate.properties.startIpAddress -eq $candidate.properties.endIpAddress) 'Firewall ranges are forbidden'
}
$rule = @($rules | Where-Object { $_.properties.startIpAddress -match "parameters\('acaEgressIpAddresses'\)" })[0]
Assert-Contract ($rule.properties.startIpAddress -match "parameters\('acaEgressIpAddresses'\)") 'Firewall must use ACA egress input'
Assert-Contract ($rule.condition -eq "[not(parameters('allowAzureServices'))]") 'Approved Azure-services mode must replace per-egress rule fan-out'
Assert-Contract ($firewall.parameters.acaEgressIpAddresses.minLength -eq 1) 'Empty egress must fail closed'
$azureServices = @($rules | Where-Object { $_.properties.startIpAddress -eq '0.0.0.0' })
Assert-Contract ($azureServices.Count -eq 1) 'Exactly one Azure-services special rule is expected'
Assert-Contract ($azureServices[0].condition -eq "[parameters('allowAzureServices')]") 'Azure-services access must require explicit opt-in'
Assert-Contract ($firewall.parameters.allowAzureServices.defaultValue -eq $false) 'Azure-services access must default off'
$operator = @($rules | Where-Object { $_.properties.startIpAddress -eq "[parameters('operatorIpAddress')]" })
Assert-Contract ($operator.Count -eq 1 -and $operator[0].condition -eq "[not(empty(parameters('operatorIpAddress')))]") 'Operator access must be optional and restricted to one reviewed IP'
$deployment = @($resourceLists.workloads | Where-Object type -eq 'Microsoft.Resources/deployments')[0]
$source = $deployment.properties.parameters.acaEgressIpAddresses.value
Assert-Contract ($source -match 'outboundIpAddresses' -and $source -notmatch 'staticIp') 'Firewall source must be workload egress'
Assert-Contract ($workloads.parameters.postgresAllowAzureServices.defaultValue -eq $false) 'Workload Azure-services exception must default off'
Assert-Contract ($deployment.properties.parameters.allowAzureServices.value -eq "[parameters('postgresAllowAzureServices')]") 'Workloads must forward the explicit firewall exception'
Assert-Contract ($deployment.properties.parameters.operatorIpAddress.value -eq "[parameters('postgresOperatorIpAddress')]") 'Workloads must forward the reviewed operator IP'
Assert-Contract ($workloads.parameters.deployFulfillment.defaultValue -eq $false) 'Fulfillment must remain opt-in'
Assert-Contract ($workloads.parameters.enableFulfillmentSchedule.defaultValue -eq $false) 'Schedule must remain opt-in'
$web = @($resourceLists.workloads | Where-Object {
    $_.type -eq 'Microsoft.App/containerApps' -and $_.name -like '*-web*'
})[0]
$webEnvironment = $web.properties.template.containers[0].env
Assert-Contract ($webEnvironment -match 'API_UPSTREAM_HOST' -and $webEnvironment -match 'configuration.ingress.fqdn') 'Frontend proxy must use the authoritative deployed API hostname'
Assert-Contract ($webEnvironment -match 'API_UPSTREAM_SCHEME' -and $webEnvironment -match "'https'") 'Deployed frontend proxy must retain HTTPS'
foreach ($name in @('foundation', 'workloads', 'postgres-firewall')) {
    $json = $templates[$name] | ConvertTo-Json -Depth 100
    Assert-Contract ($json -notmatch '255\.255\.255\.255') 'All-IP-addresses firewall sentinel detected'
}
Write-Output 'PASS: three Bicep templates compile/lint; public endpoints, Entra/TLS, no private/storage resources, default egress rules, explicit Azure-services/operator exceptions and opt-in schedule verified.'
