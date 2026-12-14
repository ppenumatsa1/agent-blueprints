[CmdletBinding()]
param(
    [switch]$Apply,
    [ValidateSet('AzureCli', 'Azd')]
    [string]$DeploymentMode = 'AzureCli',
    [string]$ValuesFile,
    [Parameter(Mandatory)]
    [string]$OperatorIp
)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\common.ps1"

if (-not $Apply) {
    throw 'Database migration is disabled by default. Re-run with -Apply.'
}

$values = Get-DeploymentValues -DeploymentMode $DeploymentMode -ValuesFile $ValuesFile
Invoke-DeploymentPreflight -DeploymentMode $DeploymentMode -Values $values
$subscriptionId = Get-RequiredValue $values 'AZURE_SUBSCRIPTION_ID'
$resourceGroup = Get-RequiredValue $values 'AZURE_RESOURCE_GROUP'
$postgresHost = Get-RequiredValue $values 'AZURE_POSTGRESQL_HOST'
$postgresName = Get-RequiredValue $values 'AZURE_POSTGRES_SERVER_NAME'
$database = Get-RequiredValue $values 'AZURE_POSTGRESQL_DATABASE'
$adminName = Get-RequiredValue $values 'AZURE_POSTGRES_ADMIN_PRINCIPAL_NAME'
$apiIdentityName = Get-RequiredValue $values 'AZURE_API_IDENTITY_NAME'
$readerIdentityName = Get-RequiredValue $values 'AZURE_BUSINESS_DATABASE_READER_ROLE'

if ($adminName -notmatch '^[A-Za-z0-9._#@-]+$' -or
    $apiIdentityName -notmatch '^[A-Za-z0-9._-]+$' -or
    $readerIdentityName -notmatch '^[A-Za-z0-9._-]+$' -or
    $readerIdentityName -eq $apiIdentityName) {
    throw 'Database principal name contains unsupported characters.'
}

Assert-PublicIpv4 -Address $OperatorIp
Assert-PostgresClientSupportsSystemRoot
Assert-PostgresServerReady -SubscriptionId $subscriptionId -ResourceGroup $resourceGroup -ServerName $postgresName

$token = az account get-access-token `
    --subscription $subscriptionId `
    --resource-type oss-rdbms `
    --query accessToken `
    --output tsv
if ($LASTEXITCODE -ne 0 -or -not $token) {
    throw 'Unable to obtain a PostgreSQL Entra access token.'
}

$encodedUser = [uri]::EscapeDataString($adminName)
$projectRoot = (Resolve-Path "$PSScriptRoot\..\..").Path
$backend = Join-Path $projectRoot 'backend'
$databaseTlsRootCert = 'system'
if ($IsWindows) {
    Push-Location $backend
    try {
        $databaseTlsRootCert = (
            uv run python -c 'import certifi; print(certifi.where())'
        ).Trim()
        if ($LASTEXITCODE -ne 0 -or -not $databaseTlsRootCert) {
            throw 'Unable to resolve the backend trusted CA bundle.'
        }
    }
    finally {
        Pop-Location
    }
    $databaseTlsRootCert = (Resolve-Path -LiteralPath $databaseTlsRootCert).Path
}
$encodedTlsRootCert = [uri]::EscapeDataString(
    $databaseTlsRootCert.Replace('\', '/')
)
$databaseUrl =
    "postgresql://$encodedUser@$postgresHost`:5432/${database}?sslmode=verify-full&sslrootcert=$encodedTlsRootCert"

$previousDatabaseUrl = $env:DATABASE_URL
$previousMigrationDatabaseUrl = $env:MIGRATION_DATABASE_URL
$previousDatabaseAuthMode = $env:DATABASE_AUTH_MODE
$previousDatabasePassword = $env:DATABASE_PASSWORD
$previousDatabaseTlsMode = $env:DATABASE_TLS_MODE
$previousDatabaseTlsRootCert = $env:DATABASE_TLS_ROOT_CERT
$previousRuntimeRole = $env:ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE
$previousPgSslRootCert = $env:PGSSLROOTCERT
$previousPassword = $env:PGPASSWORD
$operatorRuleName = $null
try {
    $operatorRuleName = Add-PostgresOperatorFirewallRule `
        -SubscriptionId $subscriptionId `
        -ResourceGroup $resourceGroup `
        -ServerName $postgresName `
        -OperatorIp $OperatorIp
    $env:DATABASE_URL = $databaseUrl
    $env:MIGRATION_DATABASE_URL = $databaseUrl
    $env:DATABASE_AUTH_MODE = 'password'
    $env:DATABASE_PASSWORD = $token
    $env:DATABASE_TLS_MODE = 'verify-full'
    $env:DATABASE_TLS_ROOT_CERT = $databaseTlsRootCert
    $env:PGSSLROOTCERT = $databaseTlsRootCert
    $env:ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE = $adminName
    Push-Location $backend
    try {
        uv run python -m app.infrastructure.migrations upgrade
        if ($LASTEXITCODE -ne 0) { throw 'Platform database migration failed.' }
        uv run python -m app.order_resolution.migrations upgrade
        if ($LASTEXITCODE -ne 0) { throw 'Order Resolution database migration failed.' }
        uv run python -m app.order_resolution.migrations upgrade-checkpoints --confirm-authorized
        if ($LASTEXITCODE -ne 0) { throw 'Hosted checkpoint schema initialization failed.' }
    }
    finally {
        Pop-Location
    }

    $env:PGPASSWORD = $token
    psql $databaseUrl `
        --set ON_ERROR_STOP=1 `
        --set "database_name=$database" `
        --set "writer_role=$apiIdentityName" `
        --set "reader_role=$readerIdentityName" `
        --file "$PSScriptRoot\database-grants.sql"
    if ($LASTEXITCODE -ne 0) { throw 'Runtime database grants failed.' }
}
finally {
    $env:DATABASE_URL = $previousDatabaseUrl
    $env:MIGRATION_DATABASE_URL = $previousMigrationDatabaseUrl
    $env:DATABASE_AUTH_MODE = $previousDatabaseAuthMode
    $env:DATABASE_PASSWORD = $previousDatabasePassword
    $env:DATABASE_TLS_MODE = $previousDatabaseTlsMode
    $env:DATABASE_TLS_ROOT_CERT = $previousDatabaseTlsRootCert
    $env:ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE = $previousRuntimeRole
    $env:PGSSLROOTCERT = $previousPgSslRootCert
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
