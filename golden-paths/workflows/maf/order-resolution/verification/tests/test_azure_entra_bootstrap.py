import os
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class EntraBootstrapTests(unittest.TestCase):
    def test_service_principal_lookup_failure_never_creates(self):
        executable = os.environ.get("PWSH") or shutil.which("pwsh")
        if not executable:
            self.skipTest("PowerShell unavailable")
        script = r"""
$ErrorActionPreference = 'Stop'
$tokens = $null; $errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($env:ENTRA_SCRIPT, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw 'PowerShell parser rejected bootstrap' }
$fn = $ast.Find({ param($x) $x -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $x.Name -eq 'Ensure-ServicePrincipal' }, $true)
. ([scriptblock]::Create($fn.Extent.Text))
$script:creates = 0
function az {
    if ($args[2] -eq 'list') { $global:LASTEXITCODE = 1; return }
    if ($args[2] -eq 'create') { $script:creates++; $global:LASTEXITCODE = 0; return }
    throw 'unexpected Azure command'
}
$Apply = $true
$blocked = $false
try { Ensure-ServicePrincipal -ApplicationId '11111111-1111-4111-8111-111111111111' } catch { $blocked = $true }
if (-not $blocked -or $script:creates -ne 0) { throw 'failed lookup must not trigger create' }
"""
        environment = dict(os.environ)
        environment["ENTRA_SCRIPT"] = str(
            ROOT / "deployment" / "azure" / "configure-entra.ps1"
        )
        result = subprocess.run(
            [executable, "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            env=environment,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_powershell_bootstrap_merge_is_idempotent_and_preserves_unrelated(self):
        executable = os.environ.get("PWSH") or shutil.which("pwsh")
        if not executable:
            self.skipTest("PowerShell unavailable")
        script = r"""
$ErrorActionPreference = 'Stop'
$file = $env:ENTRA_SCRIPT
$tokens = $null; $errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($file, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw 'PowerShell parser rejected bootstrap' }
$fn = $ast.Find({ param($x) $x -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $x.Name -eq 'Get-StableId' }, $true)
$guard = $ast.Find({ param($x) $x -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $x.Name -eq 'Assert-DemoRoles' }, $true)
$source = [IO.File]::ReadAllText($file)
$start = $source.IndexOf('$existingScopes = @(')
$end = $source.IndexOf("`nif (`$Apply) {", $start)
if ($start -lt 0 -or $end -lt 0) { throw 'Bootstrap merge block not found' }
if ($source.IndexOf('Assert-DemoRoles -Items @($apiApplication.appRoles)') -gt $source.IndexOf('$spaApplication = Ensure-Application')) { throw 'role guard is too late' }
$merge = [scriptblock]::Create($fn.Extent.Text + "`n" + $guard.Extent.Text + "`nAssert-DemoRoles -Items @(`$apiApplication.appRoles)`n" + $source.Substring($start, $end-$start) + @'
return @{ roles = $roles; scopes = $scopes; preauth = $preauthorizations; access = $spaResourceAccess; uris = $identifierUris }
'@)
$existingRole = '11111111-1111-4111-8111-111111111111'
$existingScope = '22222222-2222-4222-8222-222222222222'
$otherRole = '33333333-3333-4333-8333-333333333333'
$otherScope = '44444444-4444-4444-8444-444444444444'
$supportRole = '66666666-6666-4666-8666-666666666666'
$apiApplication = [pscustomobject]@{
    appId = '55555555-5555-4555-8555-555555555555'
    identifierUris = @('api://other')
    appRoles = @(@{id=$existingRole;value='Workflow.User'}, @{id=$otherRole;value='Unrelated'}, @{id=$supportRole;value='Order.Support';displayName='Existing support';description='Keep description';isEnabled=$true;allowedMemberTypes=@('User')})
    api = @{oauth2PermissionScopes=@(@{id=$existingScope;value='workflow.read'}, @{id=$otherScope;value='unrelated.read'});preAuthorizedApplications=@(@{appId='other-client';delegatedPermissionIds=@($otherScope)}, @{appId='operator-client';delegatedPermissionIds=@($otherScope)})}
}
$spaApplication = [pscustomobject]@{
    appId='spa-client'
    requiredResourceAccess=@(@{resourceAppId='other-resource';resourceAccess=@(@{id=$otherRole;type='Role'})}, @{resourceAppId='55555555-5555-4555-8555-555555555555';resourceAccess=@(@{id=$otherRole;type='Role'}, @{id=$otherScope;type='Scope'})})
}
$operatorClientIds = @('operator-client')
$resolvedApiAppIdUri = 'api://55555555-5555-4555-8555-555555555555'
$one = & $merge
if (($one.roles | Where-Object value -eq 'Workflow.User').id -ne $existingRole) { throw 'existing role ID changed' }
$support = $one.roles | Where-Object value -eq 'Order.Support'
if ($support.id -ne $supportRole -or $support.displayName -ne 'Existing support' -or $support.description -ne 'Keep description' -or !$support.isEnabled -or $support.allowedMemberTypes[0] -ne 'User') { throw 'existing demo role changed' }
if (($one.scopes | Where-Object value -eq 'workflow.read').id -ne $existingScope) { throw 'existing scope ID changed' }
if (-not ($one.roles | Where-Object id -eq $otherRole)) { throw 'unrelated role lost' }
if (-not ($one.scopes | Where-Object id -eq $otherScope)) { throw 'unrelated scope lost' }
if (-not ($one.preauth | Where-Object appId -eq 'other-client')) { throw 'unrelated preauthorization lost' }
if (-not ($one.access | Where-Object resourceAppId -eq 'other-resource')) { throw 'unrelated resource access lost' }
if ($otherScope -notin @((($one.preauth | Where-Object appId -eq 'operator-client').delegatedPermissionIds))) { throw 'existing operator scope lost' }
$apiAccess = $one.access | Where-Object resourceAppId -eq $apiApplication.appId
if (-not ($apiAccess.resourceAccess | Where-Object { $_.id -eq $otherRole -and $_.type -eq 'Role' })) { throw 'existing API role access lost' }
if (-not ($apiAccess.resourceAccess | Where-Object { $_.id -eq $otherScope -and $_.type -eq 'Scope' })) { throw 'existing API scope access lost' }
if ('api://other' -notin $one.uris) { throw 'unrelated URI lost' }
foreach ($p in ($one.preauth | Where-Object appId -eq 'spa-client')) {
    if ($otherScope -in $p.delegatedPermissionIds) { throw 'unrelated scope newly granted' }
}
$apiApplication.appRoles = $one.roles
$apiApplication.api.oauth2PermissionScopes = $one.scopes
$apiApplication.api.preAuthorizedApplications = $one.preauth
$spaApplication.requiredResourceAccess = $one.access
$two = & $merge
foreach ($value in @('Order.Support','Order.Supervisor','Workflow.User')) {
    if (($one.roles | Where-Object value -eq $value).id -ne ($two.roles | Where-Object value -eq $value).id) { throw 'role ID changed on rerun' }
}
if (@($two.roles | Group-Object id | Where-Object Count -ne 1).Count) { throw 'duplicate role IDs' }
if (@($two.scopes | Group-Object id | Where-Object Count -ne 1).Count) { throw 'duplicate scope IDs' }
$apiApplication.appRoles = @($one.roles | Where-Object value -ne 'Order.Support')
$apiApplication.appRoles += @{id='c0f1c53e-4e16-54bc-908c-92a05d57a6ca';value='Collision'}
$collisionBlocked = $false
try { $null = & $merge } catch { $collisionBlocked = $true }
if (-not $collisionBlocked) { throw 'preferred role ID collision was accepted' }
foreach ($bad in @(
    @{id=$supportRole;value='Order.Support';isEnabled=$false;allowedMemberTypes=@('User')},
    @{id=$supportRole;value='Order.Supervisor';isEnabled=$true;allowedMemberTypes=@('User','Application')}
)) {
    $apiApplication.appRoles = @($one.roles | Where-Object { $_.value -cnotin @('Order.Support','Order.Supervisor') }) + @($bad)
    $blocked = $false
    try { $null = & $merge } catch { $blocked = $true }
    if (-not $blocked) { throw 'incompatible demo role was accepted' }
}
"""
        environment = dict(os.environ)
        environment["ENTRA_SCRIPT"] = str(
            ROOT / "deployment" / "azure" / "configure-entra.ps1"
        )
        result = subprocess.run(
            [executable, "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            env=environment,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
