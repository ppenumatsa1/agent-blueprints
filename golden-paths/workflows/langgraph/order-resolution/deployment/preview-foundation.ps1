[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$SubscriptionId,
    [Parameter(Mandatory)][string]$TenantId,
    [Parameter(Mandatory)][string]$ResourceGroupName,
    [Parameter(Mandatory)][string]$ParameterFile,
    [string]$Location = 'eastus2'
)

$ErrorActionPreference = 'Stop'
$template = Join-Path $PSScriptRoot '..\infra\main.bicep'
$parameterPath = (Resolve-Path -LiteralPath $ParameterFile).Path
$parameters = Get-Content -LiteralPath $parameterPath -Raw | ConvertFrom-Json
if ($parameters.parameters.resourceGroupName.value -cne $ResourceGroupName) {
    throw 'The private ARM parameter file must name the exact requested resource group.'
}
if ($Location -cne 'eastus2') {
    throw 'This candidate is scoped to East US 2.'
}
if ($null -ne $parameters.parameters.location -and $parameters.parameters.location.value -cne $Location) {
    throw 'Parameter-file location does not match the requested location.'
}

$accountJson = az account show --subscription $SubscriptionId --output json
if ($LASTEXITCODE -ne 0) { throw 'Azure subscription lookup failed.' }
$account = $accountJson | ConvertFrom-Json
if ($account.id -ine $SubscriptionId -or $account.tenantId -ine $TenantId -or $account.state -ne 'Enabled') {
    throw 'Azure subscription, tenant or state does not match the requested target.'
}

$exists = az group exists --subscription $SubscriptionId --name $ResourceGroupName --output tsv
if ($LASTEXITCODE -ne 0 -or $exists -notin @('true', 'false')) {
    throw 'Resource group existence could not be verified.'
}
if ($exists -eq 'true') { throw 'The target group already exists; refusing this new-foundation preview.' }

$result = az deployment sub what-if --subscription $SubscriptionId --name 'langgraph-foundation-preview' `
    --location $Location --template-file $template --parameters "@$parameterPath" `
    --result-format ResourceIdOnly --no-pretty-print --output json
if ($LASTEXITCODE -ne 0) { throw 'Azure what-if failed; no preview has been accepted.' }
$preview = $result | ConvertFrom-Json
if ($preview.status -ne 'Succeeded' -or $null -eq $preview.changes -or $preview.changes.Count -eq 0) {
    throw 'Azure did not return a successful nonempty preview.'
}
$groupId = "/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroupName"
foreach ($change in $preview.changes) {
    if ($change.changeType -ne 'Create' -or
        ($change.resourceId -ine $groupId -and -not $change.resourceId.StartsWith("$groupId/", [StringComparison]::OrdinalIgnoreCase))) {
        throw 'Preview contains a non-create or out-of-scope change; inspect it privately.'
    }
}
$preview | ConvertTo-Json -Depth 100
