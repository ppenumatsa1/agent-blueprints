import os
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


class FirewallOwnershipTests(unittest.TestCase):
    def test_stopped_or_unknown_postgres_never_passes_readiness(self):
        executable = os.environ.get("PWSH") or shutil.which("pwsh")
        if not executable:
            self.skipTest("PowerShell unavailable")
        script = r"""
$ErrorActionPreference = 'Stop'
. $env:COMMON_SCRIPT
$script:state = 'Stopped'
function az { $global:LASTEXITCODE = 0; return $script:state }
$params = @{SubscriptionId='s'; ResourceGroup='r'; ServerName='p'}
foreach ($state in @('Stopped', 'Updating', '')) {
    $script:state = $state
    $blocked = $false
    try { Assert-PostgresServerReady @params } catch { $blocked = $true }
    if (-not $blocked) { throw "state '$state' was accepted" }
}
$script:state = 'Ready'
Assert-PostgresServerReady @params
"""
        environment = dict(os.environ)
        environment["COMMON_SCRIPT"] = str(ROOT / "deployment" / "azure" / "common.ps1")
        result = subprocess.run(
            [executable, "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            env=environment,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_only_acknowledged_unchanged_temporary_rule_is_removed(self):
        executable = os.environ.get("PWSH") or shutil.which("pwsh")
        if not executable:
            self.skipTest("PowerShell unavailable")
        script = r"""
$ErrorActionPreference = 'Stop'
. $env:COMMON_SCRIPT
$script:rules = @([pscustomobject]@{name='deployment-operator'; startIpAddress='8.8.8.8'; endIpAddress='8.8.8.8'})
$script:deletes = @()
$script:failCreate = $false
function az {
    $action = $args[3]
    $global:LASTEXITCODE = 0
    if ($action -eq 'list') {
        return ConvertTo-Json -InputObject @($script:rules) -Compress
    }
    if ($action -eq 'create') {
        $name = $args[[array]::IndexOf($args, '--name') + 1]
        if ($script:failCreate) { $global:LASTEXITCODE = 1; return }
        $script:rules += [pscustomobject]@{name=$name; startIpAddress='1.1.1.1'; endIpAddress='1.1.1.1'}
        return
    }
    if ($action -eq 'delete') {
        $name = $args[[array]::IndexOf($args, '--name') + 1]
        $script:deletes += $name
        $script:rules = @($script:rules | Where-Object name -cne $name)
        return
    }
    throw "unexpected command $action"
}
$params = @{SubscriptionId='s'; ResourceGroup='r'; ServerName='p'; OperatorIp='1.1.1.1'}
$owned = Add-PostgresOperatorFirewallRule @params
if ($owned -notmatch '^deployment-operator-[0-9a-f]{32}$') { throw 'not an owned rule' }
Remove-PostgresOperatorFirewallRule @params -RuleName $owned
if ($script:deletes.Count -ne 1 -or $script:deletes[0] -cne $owned -or $script:rules[0].name -cne 'deployment-operator') { throw 'incorrect cleanup' }
$owned = Add-PostgresOperatorFirewallRule @params
($script:rules | Where-Object name -ceq $owned).startIpAddress = '8.8.4.4'
$blocked = $false
try { Remove-PostgresOperatorFirewallRule @params -RuleName $owned } catch { $blocked = $true }
if (-not $blocked -or $script:deletes.Count -ne 1) { throw 'changed rule was deleted' }
$script:failCreate = $true
$blocked = $false
try { Add-PostgresOperatorFirewallRule @params } catch { $blocked = $_.Exception.Message -like '*reconcile*' }
if (-not $blocked -or $script:deletes.Count -ne 1) { throw 'ambiguous create was not stopped' }
"""
        environment = dict(os.environ)
        environment["COMMON_SCRIPT"] = str(ROOT / "deployment" / "azure" / "common.ps1")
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
