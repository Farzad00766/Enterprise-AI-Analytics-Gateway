"""Regression source for ACC-01 Owner config environment precedence.

Executes only the configuration helper/PowerShell functions extracted from
scripts/acc01-owner-validation.ps1 in an isolated PowerShell process. No
Docker, database, runtime, migration, build or secret-content loading occurs.
"""

import json
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/acc01-owner-validation.ps1"
TASK_ID = "acc01-" + "b" * 32


def _power_shell():
    return shutil.which("pwsh") or shutil.which("powershell")


class OwnerConfigEnvironmentRegression(unittest.TestCase):
    def test_config_precedence_derived_cluster_and_restoration(self):
        shell = _power_shell()
        if shell is None:
            self.skipTest("PowerShell is required for ACC-01 Owner validation regression")
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            repo = base / "repo"
            secrets = base / "secrets"
            config_dir = base / "config"
            evidence = base / "evidence"
            for directory in (repo, secrets, config_dir, evidence):
                directory.mkdir()
            secret_sentinel = "SECRET_SENTINEL_ACC01_0123456789abcdef"
            for name in (
                "provisioner_password", "identity_password",
                "management_password", "operator_password",
            ):
                (secrets / name).write_text(secret_sentinel + "x" * 32, encoding="utf-8")
            env_lines = [
                f"NEXUS_DEMO_TASK_ID={TASK_ID}",
                "NEXUS_DEMO_CLUSTER_ID=0",
                "NEXUS_DEMO_INITIAL_ADMIN=acc01-admin",
                "NEXUS_DEMO_OPERATOR=acc01-operator",
                "NEXUS_NODE_IMAGE=node:22-bookworm-slim@sha256:" + "a" * 64,
                "NEXUS_PYTHON_IMAGE=python:3.12-slim-bookworm@sha256:" + "c" * 64,
                "NEXUS_POSTGRES_IMAGE=postgres@sha256:" + "d" * 64,
                "NEXUS_DEMO_APP_IMAGE=acc01-demo-app:acc01-test",
                "NEXUS_DEMO_MIGRATOR_IMAGE=acc01-demo-migrator:acc01-test",
                f"NEXUS_ACC01_SECRETS_DIR={secrets}",
                f"NEXUS_ACC01_CONFIG_DIR={config_dir}",
                f"NEXUS_ACC01_EVIDENCE_DIR={evidence}",
            ]
            config_path = base / "owner.env"
            config_path.write_text("\n".join(env_lines) + "\n", encoding="utf-8")
            attestation = config_dir / "attestation.json"
            attestation.write_text(json.dumps({
                "profile": "acc01-demo-v1",
                "productionAllowed": False,
                "taskId": TASK_ID,
                "clusterId": "123456789",
                "dockerOwnershipVerified": True,
                "volumeOwnershipVerified": True,
            }), encoding="utf-8")
            derived_env = base / "derived.env"
            result_path = base / "result.json"
            harness = base / "environment-harness.ps1"
            harness.write_text(textwrap.dedent(r"""
                param(
                    [string]$SourcePath, [string]$RootPath, [string]$ConfigPath,
                    [string]$DerivedEnvPath, [string]$ResultPath
                )
                $ErrorActionPreference = 'Stop'
                $tokens = $null
                $errors = $null
                $ast = [System.Management.Automation.Language.Parser]::ParseInput(
                    [IO.File]::ReadAllText($SourcePath), [ref]$tokens, [ref]$errors
                )
                if ($errors -and $errors.Count -ne 0) { throw 'PowerShell source parse error' }
                $wanted = @(
                    'Get-OwnerConfigNames', 'Read-OwnerConfig',
                    'Set-OwnerConfigEnvironment', 'Restore-OwnerEnvironment',
                    'Resolve-OwnerConfigCluster', 'Write-ComposeEnv'
                )
                $defs = @($ast.FindAll({
                    $args[0] -is [System.Management.Automation.Language.FunctionDefinitionAst]
                }, $true) | Where-Object { $wanted -contains $_.Name } |
                    ForEach-Object { $_.Extent.Text })
                if ($defs.Count -ne $wanted.Count) { throw 'Configuration helper extraction failed' }
                foreach ($definition in $defs) { Invoke-Expression $definition }
                $root = $RootPath
                $rootPrefix = $root.TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
                $configNames = Get-OwnerConfigNames
                $names = @((@(
                    'PYTHONPATH', 'PYTHONHOME', 'PYTHONNOUSERSITE', 'PYTHONDONTWRITEBYTECODE'
                ) + $configNames) | Select-Object -Unique)
                $before = @{}
                foreach ($name in $names) {
                    $before[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
                }
                [Environment]::SetEnvironmentVariable('PYTHONPATH', 'prior-python-path', 'Process')
                [Environment]::SetEnvironmentVariable('NEXUS_DEMO_PASSWORD', 'do-not-touch', 'Process')
                foreach ($name in $configNames) {
                    [Environment]::SetEnvironmentVariable($name, 'STALE-' + $name, 'Process')
                }
                $cfg = Read-OwnerConfig $ConfigPath
                Set-OwnerConfigEnvironment $cfg '0'
                $precedence = $true
                foreach ($name in $configNames) {
                    $expected = if ($name -eq 'NEXUS_DEMO_CLUSTER_ID') { '0' } else { [string]$cfg[$name] }
                    if ([Environment]::GetEnvironmentVariable($name, 'Process') -cne $expected) {
                        $precedence = $false
                    }
                }
                if ([Environment]::GetEnvironmentVariable('NEXUS_DEMO_PASSWORD', 'Process') -cne 'do-not-touch') {
                    $precedence = $false
                }
                $secretLeaked = $false
                foreach ($entry in [Environment]::GetEnvironmentVariables('Process').GetEnumerator()) {
                    if ([string]$entry.Value -like '*SECRET_SENTINEL_ACC01*') { $secretLeaked = $true }
                }
                $derived = Resolve-OwnerConfigCluster $cfg
                Write-ComposeEnv $cfg $DerivedEnvPath $derived
                Set-OwnerConfigEnvironment $cfg $derived
                $derivedOk = (
                    $derived -eq '123456789' -and
                    [Environment]::GetEnvironmentVariable('NEXUS_DEMO_CLUSTER_ID', 'Process') -ceq '123456789' -and
                    (Get-Content -LiteralPath $DerivedEnvPath -Raw) -match 'NEXUS_DEMO_CLUSTER_ID=123456789'
                )
                Restore-OwnerEnvironment $before $names
                $restored = $true
                foreach ($name in $names) {
                    $expected = if ($null -eq $before[$name]) { '' } else { [string]$before[$name] }
                    $actual = [Environment]::GetEnvironmentVariable($name, 'Process')
                    if ($null -eq $actual) { $actual = '' }
                    if ($actual -cne $expected) { $restored = $false }
                }
                $result = [ordered]@{
                    precedence = $precedence
                    secretNotInEnvironment = (-not $secretLeaked)
                    derivedCluster = $derived
                    derivedEnvironment = $derivedOk
                    environmentRestored = $restored
                }
                [IO.File]::WriteAllText(
                    $ResultPath, ($result | ConvertTo-Json -Compress) + "`n",
                    [Text.UTF8Encoding]::new($false)
                )
            """), encoding="utf-8")
            completed = subprocess.run(
                [
                    shell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                    "-File", str(harness), "-SourcePath", str(SCRIPT), "-RootPath", str(repo),
                    "-ConfigPath", str(config_path), "-DerivedEnvPath", str(derived_env),
                    "-ResultPath", str(result_path),
                ],
                capture_output=True, text=True, timeout=30, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(result_path.read_text("utf-8"))
            self.assertTrue(result["precedence"])
            self.assertTrue(result["secretNotInEnvironment"])
            self.assertEqual(result["derivedCluster"], "123456789")
            self.assertTrue(result["derivedEnvironment"])
            self.assertTrue(result["environmentRestored"])

    def test_config_allowlist_and_cluster_validation_remain_fail_closed(self):
        source = SCRIPT.read_text("utf-8")
        for required in (
            "NEXUS_DEMO_TASK_ID", "NEXUS_DEMO_CLUSTER_ID", "NEXUS_DEMO_INITIAL_ADMIN",
            "NEXUS_DEMO_OPERATOR", "NEXUS_ACC01_SECRETS_DIR", "NEXUS_ACC01_CONFIG_DIR",
            "NEXUS_ACC01_EVIDENCE_DIR", "Set-OwnerConfigEnvironment",
            "Restore-OwnerEnvironment", "Resolve-OwnerConfigCluster",
        ):
            self.assertIn(required, source)
        self.assertIn("Restore-OwnerEnvironment $beforeEnv $names", source)
        self.assertIn("Set-OwnerConfigEnvironment $cfg $derivedCluster", source)
        self.assertIn("COMPOSE_PROJECT_NAME", source)
        self.assertIn("fresh-compose-config", source)
        self.assertIn("'Continue'", source)
        self.assertIn("Invoke-Continue", source)
        self.assertIn("continue-bootstrap", source)
        self.assertIn("continue-build-app", source)
        self.assertIn("'up','--no-build','-d','app'", source)
        self.assertIn("historicalSourceRevisions", source)
        self.assertNotIn("Get-Content -LiteralPath (Join-Path $secrets", source)
        self.assertNotIn("Get-Content $secrets", source)
