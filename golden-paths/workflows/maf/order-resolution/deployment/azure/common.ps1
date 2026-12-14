function Get-AzdEnvironmentValues {
    $previousUserAgent = $env:AZURE_DEV_USER_AGENT
    try {
        $env:AZURE_DEV_USER_AGENT = 'microsoft_foundry_skill'
        $lines = azd env get-values --no-prompt
        if ($LASTEXITCODE -ne 0) { throw 'Unable to read the selected azd environment.' }
    }
    finally {
        $env:AZURE_DEV_USER_AGENT = $previousUserAgent
    }

    $values = @{}
    foreach ($line in $lines) {
        if ($line -match '^([A-Z][A-Z0-9_]*)=(.*)$') {
            $values[$Matches[1]] = $Matches[2].Trim('"')
        }
    }
    return $values
}

function Get-DeploymentValues {
    param(
        [ValidateSet('AzureCli', 'Azd')]
        [string]$DeploymentMode,
        [string]$ValuesFile
    )
    if ($DeploymentMode -ceq 'Azd') {
        return Get-AzdEnvironmentValues
    }
    if (-not $ValuesFile) {
        throw 'ValuesFile is required in AzureCli mode.'
    }
    $resolved = Resolve-Path -LiteralPath $ValuesFile
    $values = Get-Content -LiteralPath $resolved -Raw | ConvertFrom-Json -AsHashtable
    if (-not ($values -is [hashtable])) {
        throw 'ValuesFile must contain one JSON object.'
    }
    return $values
}

function Invoke-DeploymentPreflight {
    param(
        [ValidateSet('AzureCli', 'Azd')]
        [string]$DeploymentMode,
        [hashtable]$Values
    )
    if ($DeploymentMode -ceq 'Azd') {
        & "$PSScriptRoot\preflight.ps1" `
            -DeploymentMode Azd `
            -FromAzdEnvironment | Out-Null
        return
    }
    & "$PSScriptRoot\preflight.ps1" `
        -DeploymentMode AzureCli `
        -SubscriptionId (Get-RequiredValue $Values 'AZURE_SUBSCRIPTION_ID') `
        -TenantId (Get-RequiredValue $Values 'AZURE_TENANT_ID') `
        -ExpectedUser (Get-RequiredValue $Values 'AZURE_EXPECTED_USER') `
        -Location (Get-RequiredValue $Values 'AZURE_LOCATION') | Out-Null
}

function Get-RequiredValue {
    param(
        [hashtable]$Values,
        [string]$Name
    )
    $value = $Values[$Name]
    if (-not $value) { throw "Missing azd environment value: $Name" }
    return $value
}

function Assert-PublicIpv4 {
    param(
        [Parameter(Mandatory)]
        [string]$Address
    )
    $parsed = $null
    if (
        -not [System.Net.IPAddress]::TryParse($Address, [ref]$parsed) -or
        $parsed.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork
    ) {
        throw 'Address must be one public IPv4 address.'
    }
    $bytes = $parsed.GetAddressBytes()
    $isPrivateOrReserved = (
        $bytes[0] -eq 0 -or
        $bytes[0] -eq 10 -or
        $bytes[0] -eq 127 -or
        ($bytes[0] -eq 100 -and $bytes[1] -ge 64 -and $bytes[1] -le 127) -or
        ($bytes[0] -eq 169 -and $bytes[1] -eq 254) -or
        ($bytes[0] -eq 172 -and $bytes[1] -ge 16 -and $bytes[1] -le 31) -or
        ($bytes[0] -eq 192 -and $bytes[1] -eq 168) -or
        $bytes[0] -ge 224
    )
    if ($isPrivateOrReserved) {
        throw 'Address must be one public IPv4 address.'
    }
}

function Assert-PostgresClientSupportsSystemRoot {
    if (-not (Get-Command psql -ErrorAction SilentlyContinue)) {
        throw 'PostgreSQL client 17 or later is required.'
    }
    $version = psql --version
    if (
        $LASTEXITCODE -ne 0 -or
        $version -notmatch 'PostgreSQL\)\s+(\d+)' -or
        [int]$Matches[1] -lt 17
    ) {
        throw 'PostgreSQL client 17 or later is required for sslrootcert=system.'
    }
}

function Assert-PostgresServerReady {
    param(
        [Parameter(Mandatory)]
        [string]$SubscriptionId,
        [Parameter(Mandatory)]
        [string]$ResourceGroup,
        [Parameter(Mandatory)]
        [string]$ServerName
    )
    $state = az postgres flexible-server show `
        --subscription $SubscriptionId `
        --resource-group $ResourceGroup `
        --name $ServerName `
        --query state `
        --output tsv `
        --only-show-errors
    if ($LASTEXITCODE -ne 0 -or -not $state) {
        throw 'Unable to verify PostgreSQL server state; no database changes attempted.'
    }
    if ($state.Trim() -cne 'Ready') {
        throw "PostgreSQL server is not ready (state: $state); no database changes attempted."
    }
}

function Add-PostgresOperatorFirewallRule {
    param(
        [Parameter(Mandatory)]
        [string]$SubscriptionId,
        [Parameter(Mandatory)]
        [string]$ResourceGroup,
        [Parameter(Mandatory)]
        [string]$ServerName,
        [Parameter(Mandatory)]
        [string]$OperatorIp
    )
    Assert-PublicIpv4 -Address $OperatorIp
    $ruleName = 'deployment-operator-' + [guid]::NewGuid().ToString('N')
    $existing = @(Get-PostgresFirewallRules -SubscriptionId $SubscriptionId -ResourceGroup $ResourceGroup -ServerName $ServerName |
            Where-Object { $_.name -ceq $ruleName })
    if ($existing.Count -ne 0) {
        throw "Temporary PostgreSQL firewall rule $ruleName already exists; no write attempted."
    }
    az postgres flexible-server firewall-rule create `
        --subscription $SubscriptionId `
        --resource-group $ResourceGroup `
        --server-name $ServerName `
        --name $ruleName `
        --start-ip-address $OperatorIp `
        --end-ip-address $OperatorIp `
        --only-show-errors | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Temporary PostgreSQL firewall rule $ruleName create outcome is unconfirmed; reconcile before retrying or cleanup."
    }
    $created = @(Get-PostgresFirewallRules -SubscriptionId $SubscriptionId -ResourceGroup $ResourceGroup -ServerName $ServerName |
            Where-Object { $_.name -ceq $ruleName })
    if ($created.Count -ne 1 -or $created[0].startIpAddress -cne $OperatorIp -or $created[0].endIpAddress -cne $OperatorIp) {
        throw "Temporary PostgreSQL firewall rule $ruleName readback differs; reconcile before cleanup."
    }
    return $ruleName
}

function Get-PostgresFirewallRules {
    param(
        [Parameter(Mandatory)]
        [string]$SubscriptionId,
        [Parameter(Mandatory)]
        [string]$ResourceGroup,
        [Parameter(Mandatory)]
        [string]$ServerName
    )
    $raw = az postgres flexible-server firewall-rule list `
        --subscription $SubscriptionId `
        --resource-group $ResourceGroup `
        --server-name $ServerName `
        --output json `
        --only-show-errors
    if ($LASTEXITCODE -ne 0) {
        throw 'Unable to inspect PostgreSQL firewall rules.'
    }
    return @($raw | ConvertFrom-Json)
}

function Remove-PostgresOperatorFirewallRule {
    param(
        [Parameter(Mandatory)]
        [string]$SubscriptionId,
        [Parameter(Mandatory)]
        [string]$ResourceGroup,
        [Parameter(Mandatory)]
        [string]$ServerName,
        [Parameter(Mandatory)]
        [string]$RuleName,
        [Parameter(Mandatory)]
        [string]$OperatorIp
    )
    if ($RuleName -cnotmatch '^deployment-operator-[0-9a-f]{32}$') {
        throw 'Invalid temporary PostgreSQL firewall rule name.'
    }
    $rules = @(Get-PostgresFirewallRules -SubscriptionId $SubscriptionId -ResourceGroup $ResourceGroup -ServerName $ServerName |
            Where-Object { $_.name -ceq $RuleName })
    if ($rules.Count -ne 1 -or $rules[0].startIpAddress -cne $OperatorIp -or $rules[0].endIpAddress -cne $OperatorIp) {
        throw "Temporary PostgreSQL firewall rule $RuleName changed or is absent; reconcile before cleanup."
    }
    az postgres flexible-server firewall-rule delete `
        --subscription $SubscriptionId `
        --resource-group $ResourceGroup `
        --server-name $ServerName `
        --name $RuleName `
        --yes `
        --only-show-errors | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Temporary PostgreSQL firewall rule $RuleName deletion outcome is unconfirmed; reconcile before retrying."
    }
}
