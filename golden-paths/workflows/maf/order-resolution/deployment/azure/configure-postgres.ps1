[CmdletBinding()]
param(
    [switch]$Apply,
    [ValidateSet('AzureCli', 'Azd')]
    [string]$DeploymentMode = 'AzureCli',
    [string]$ValuesFile,
    [string]$OperatorIp
)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\common.ps1"

if (-not $Apply) {
    throw 'PostgreSQL configuration is disabled by default. Re-run with -Apply.'
}

$values = Get-DeploymentValues -DeploymentMode $DeploymentMode -ValuesFile $ValuesFile
Invoke-DeploymentPreflight -DeploymentMode $DeploymentMode -Values $values
$subscriptionId = Get-RequiredValue $values 'AZURE_SUBSCRIPTION_ID'
$tenantId = Get-RequiredValue $values 'AZURE_TENANT_ID'
$resourceGroup = Get-RequiredValue $values 'AZURE_RESOURCE_GROUP'
$apiAppName = Get-RequiredValue $values 'AZURE_API_CONTAINER_APP_NAME'
$postgresName = Get-RequiredValue $values 'AZURE_POSTGRES_SERVER_NAME'
$postgresHost = Get-RequiredValue $values 'AZURE_POSTGRESQL_HOST'
$adminName = Get-RequiredValue $values 'AZURE_POSTGRES_ADMIN_PRINCIPAL_NAME'
$apiIdentityName = Get-RequiredValue $values 'AZURE_API_IDENTITY_NAME'
$apiIdentityObjectId = Get-RequiredValue $values 'AZURE_API_IDENTITY_PRINCIPAL_ID'
$readerIdentityName = Get-RequiredValue $values 'AZURE_BUSINESS_DATABASE_READER_ROLE'
$readerIdentityObjectId = Get-RequiredValue $values 'AZURE_BUSINESS_READER_PRINCIPAL_ID'

$apiIdentityGuid = [guid]::Empty
$readerIdentityGuid = [guid]::Empty
$tenantGuid = [guid]::Empty
if (
    $apiIdentityName -notmatch '^[A-Za-z0-9._-]+$' -or
    $readerIdentityName -notmatch '^[A-Za-z0-9._-]+$' -or
    -not [guid]::TryParse($apiIdentityObjectId, [ref]$apiIdentityGuid) -or
    -not [guid]::TryParse($readerIdentityObjectId, [ref]$readerIdentityGuid) -or
    -not [guid]::TryParse($tenantId, [ref]$tenantGuid) -or
    $apiIdentityName -eq $readerIdentityName -or
    $apiIdentityGuid -eq $readerIdentityGuid
) {
    throw 'Writer and reader must be distinct managed-identity names and object IDs.'
}
if (-not $OperatorIp) {
    throw 'OperatorIp is required to create the PostgreSQL managed-identity principals.'
}
Assert-PublicIpv4 -Address $OperatorIp
Assert-PostgresClientSupportsSystemRoot
Assert-PostgresServerReady -SubscriptionId $subscriptionId -ResourceGroup $resourceGroup -ServerName $postgresName

$outbound = az containerapp show `
    --subscription $subscriptionId `
    --resource-group $resourceGroup `
    --name $apiAppName `
    --query properties.outboundIpAddresses `
    --output tsv
if ($LASTEXITCODE -ne 0 -or -not $outbound) {
    throw 'Container Apps outbound IP addresses were not returned.'
}

$containerAppAddresses = @(
    $outbound -split '[,\s]+' | Where-Object { $_ } | Sort-Object -Unique
)
$desiredRules = [ordered]@{}
foreach ($address in $containerAppAddresses) {
    Assert-PublicIpv4 -Address $address
    $desiredRules["container-apps-$($address.Replace('.', '-'))"] = $address
}

$managedRules = @(
    az postgres flexible-server firewall-rule list `
        --subscription $subscriptionId `
        --resource-group $resourceGroup `
        --server-name $postgresName `
        --query "[].{name:name,startIpAddress:startIpAddress,endIpAddress:endIpAddress}" `
        --output json |
        ConvertFrom-Json
)
if ($LASTEXITCODE -ne 0) {
    throw 'Unable to list managed PostgreSQL firewall rules.'
}
$existingRules = @{}
foreach ($rule in $managedRules) {
    $existingRules[$rule.name] = $rule
}

foreach ($ruleName in $desiredRules.Keys) {
    $address = $desiredRules[$ruleName]
    $existingRule = $existingRules[$ruleName]
    if (
        $existingRule -and
        $existingRule.startIpAddress -ceq $address -and
        $existingRule.endIpAddress -ceq $address
    ) {
        continue
    }
    if ($existingRule) {
        throw "PostgreSQL firewall rule $ruleName differs from the intended address; reconcile without overwriting it."
    }
    az postgres flexible-server firewall-rule create `
        --subscription $subscriptionId `
        --resource-group $resourceGroup `
        --server-name $postgresName `
        --name $ruleName `
        --start-ip-address $address `
        --end-ip-address $address `
        --only-show-errors | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL firewall rule $ruleName create outcome is unconfirmed; reconcile before retrying." }
    $created = @(Get-PostgresFirewallRules -SubscriptionId $subscriptionId -ResourceGroup $resourceGroup -ServerName $postgresName |
            Where-Object { $_.name -ceq $ruleName })
    if ($created.Count -ne 1 -or $created[0].startIpAddress -cne $address -or $created[0].endIpAddress -cne $address) {
        throw "PostgreSQL firewall rule $ruleName readback differs; reconcile before retrying."
    }
}

$token = az account get-access-token `
    --subscription $subscriptionId `
    --resource-type oss-rdbms `
    --query accessToken `
    --output tsv
if ($LASTEXITCODE -ne 0 -or -not $token) {
    throw 'Unable to obtain a PostgreSQL Entra access token.'
}

$previousPassword = $env:PGPASSWORD
$operatorRuleName = $null
try {
    $operatorRuleName = Add-PostgresOperatorFirewallRule `
        -SubscriptionId $subscriptionId `
        -ResourceGroup $resourceGroup `
        -ServerName $postgresName `
        -OperatorIp $OperatorIp
    $env:PGPASSWORD = $token
    $sql = @"
DO `$body`$
DECLARE
  principal record;
BEGIN
  FOR principal IN SELECT * FROM (VALUES
    ('$apiIdentityName', '$apiIdentityObjectId'),
    ('$readerIdentityName', '$readerIdentityObjectId')
  ) AS identities(role_name, object_id)
  LOOP
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = principal.role_name) THEN
      PERFORM * FROM pg_catalog.pgaadauth_create_principal_with_oid(
        principal.role_name, principal.object_id, 'service', false, false
      );
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM pg_catalog.pgaadauth_list_principals(false) mapping
      JOIN pg_roles r ON r.rolname = mapping.rolename
      WHERE mapping.rolename = principal.role_name
        AND lower(mapping.objectId) = lower(principal.object_id)
        AND lower(mapping.tenantId) = lower('$tenantId')
        AND mapping.principalType = 'service'
        AND mapping.isAdmin = 0 AND mapping.isMfa = 0
        AND r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls
        AND NOT r.rolcreaterole AND NOT r.rolcreatedb AND NOT r.rolreplication
    ) THEN
      RAISE EXCEPTION 'Managed identity role % has an unexpected mapping or privilege', principal.role_name;
    END IF;
  END LOOP;
END
`$body`$;
"@
    psql "host=$postgresHost dbname=postgres user=$adminName sslmode=verify-full sslrootcert=system" `
        --set ON_ERROR_STOP=1 `
        --command $sql
    if ($LASTEXITCODE -ne 0) { throw 'Managed-identity PostgreSQL principal creation failed.' }
}
finally {
    $env:PGPASSWORD = $previousPassword
    if ($operatorRuleName) {
        Remove-PostgresOperatorFirewallRule `
            -SubscriptionId $subscriptionId `
            -ResourceGroup $resourceGroup `
            -ServerName $postgresName `
            -RuleName $operatorRuleName `
            -OperatorIp $OperatorIp
    }
}
