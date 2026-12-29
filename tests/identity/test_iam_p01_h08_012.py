"""H08/012 offline PowerShell output-contract regressions.

Uses the actual production helper `scripts/iam-p01-output-contract.ps1` and
nested pwsh subprocesses with synthetic JSON only. No Docker, database, SQL,
runtime, browser or credentials are involved.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import iam_p01_authorization_successor as authorization_successor
import iam_p01_permission_successor as permission_successor
from eaag_domain.errors import AuthorizationDenied
from isolated_validation import plan

PWSH = shutil.which("pwsh")
HELPER = ROOT / "scripts" / "iam-p01-output-contract.ps1"
FAILED_011_RUN = "nexus-val-40fd9436803d477bb6a26df99d36661d"


def ps_quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def runner_script(*, extra="", arguments=None):
    argument_text = ""
    if arguments is not None:
        argument_text = " -Arguments @(" + ",".join(ps_quote(item) for item in arguments) + ")"
    return (
        "$ErrorActionPreference = 'Stop'\n"
        "Set-StrictMode -Version Latest\n"
        ". " + ps_quote(HELPER) + "\n"
        "$pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName\n"
        "$capture = Invoke-IsolatedOwnerCapture -PowerShellPath $pwsh "
        "-ScriptPath (Join-Path $PSScriptRoot 'child.ps1')" + argument_text + "\n"
        + extra
        + "\n$parseError = $null\n$parsed = $null\n$parsedOk = $false\n"
        "try {\n"
        "    $parsed = ConvertFrom-SingleJsonDocument -Text $capture.StandardOutput -StageName 'Synthetic'\n"
        "    $parsedOk = $true\n"
        "} catch { $parseError = $_.Exception.Message }\n"
        "[ordered]@{ code = $capture.Code; stdout = $capture.StandardOutput; "
        "stderr = $capture.StandardError; parsedOk = $parsedOk; "
        "parseError = $parseError; parsed = $parsed } | ConvertTo-Json -Depth 12 -Compress\n"
    )


class PowerShellOutputContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not PWSH:
            raise AssertionError("pwsh executable is required for offline output-contract tests")

    def capture(self, child_script, *, arguments=None):
        with tempfile.TemporaryDirectory(prefix="h08-012-ps-") as directory:
            base = Path(directory)
            (base / "child.ps1").write_text(child_script, encoding="utf-8")
            (base / "runner.ps1").write_text(
                runner_script(arguments=arguments), encoding="utf-8")
            completed = subprocess.run(
                [PWSH, "-NoProfile", "-File", str(base / "runner.ps1")],
                capture_output=True, text=True, encoding="utf-8", timeout=60,
                cwd=str(ROOT),
            )
            self.assertEqual(completed.returncode, 0,
                             "runner failed: " + completed.stderr + completed.stdout)
            return json.loads(completed.stdout)

    def test_exact_h08_011_contamination_is_reproduced_and_rejected(self):
        # The pre-fix isolated-owner diagnostic was Write-Host: under a captured
        # child process it lands on stdout after the JSON document.
        result = self.capture(
            "Write-Output '{\"schemaVersion\":\"synthetic-v1\",\"passed\":true}'\n"
            "Write-Host 'AuthorizationCatalog diagnostics: C:\\synthetic\\authorization-catalog-diagnostics.json sha256=0000000000000000000000000000000000000000000000000000000000000000'\n"
        )
        self.assertEqual(result["code"], 0)
        self.assertIn("AuthorizationCatalog diagnostics:", result["stdout"])
        self.assertFalse(result["parsedOk"])
        self.assertIn("not a single strict JSON document", result["parseError"])

    def test_stderr_diagnostic_preserves_single_json_stdout_and_evidence_message(self):
        child = (
            "[Console]::Out.WriteLine('{');\n"
            "[Console]::Out.WriteLine('  \"schemaVersion\": \"synthetic-v1\",');\n"
            "[Console]::Out.WriteLine('  \"passed\": true, \"runId\": \"synthetic-run\"');\n"
            "[Console]::Out.WriteLine('}');\n"
            "[Console]::Error.WriteLine('AuthorizationCatalog diagnostics: "
            "C:\\synthetic\\authorization-catalog-diagnostics.json sha256="
            + "a" * 64 + "');\n"
        )
        result = self.capture(child)
        self.assertEqual(result["code"], 0)
        self.assertTrue(result["parsedOk"], result["parseError"])
        self.assertEqual(result["parsed"]["passed"], True)
        self.assertEqual(result["parsed"]["runId"], "synthetic-run")
        self.assertNotIn("AuthorizationCatalog diagnostics:", result["stdout"])
        self.assertIn("AuthorizationCatalog diagnostics:", result["stderr"])
        self.assertIn("authorization-catalog-diagnostics.json", result["stderr"])
        self.assertIn("a" * 64, result["stderr"])

    def test_multiline_json_and_large_pretty_document_capture(self):
        result = self.capture(
            "$payload = [ordered]@{ schemaVersion = 'synthetic-v1'; passed = $true;\n"
            "  nested = [ordered]@{ items = @(1, 2, 3); name = 'multi line value' } }\n"
            "$payload | ConvertTo-Json -Depth 6\n"
        )
        self.assertTrue(result["parsedOk"], result["parseError"])
        self.assertEqual(result["parsed"]["nested"]["items"], [1, 2, 3])
        self.assertIn("\n", result["stdout"].strip())

    def test_argument_list_preserves_paths_and_values(self):
        result = self.capture(
            "param([string]$Label)\n"
            "[ordered]@{ label = $Label } | ConvertTo-Json -Compress\n",
            arguments=["-Label", "value with spaces and \"quotes\""],
        )
        self.assertTrue(result["parsedOk"], result["parseError"])
        self.assertEqual(result["parsed"]["label"], "value with spaces and \"quotes\"")

    def test_nonzero_exit_code_and_stderr_diagnostic_are_preserved(self):
        result = self.capture(
            "[Console]::Error.WriteLine('AuthorizationCatalog diagnostics: "
            "C:\\synthetic\\authorization-catalog-diagnostics.json sha256=" + "b" * 64 + "');\n"
            "exit 2\n"
        )
        self.assertEqual(result["code"], 2)
        self.assertIn("AuthorizationCatalog diagnostics:", result["stderr"])
        self.assertIn("b" * 64, result["stderr"])
        self.assertEqual(result["stdout"], "")
        self.assertFalse(result["parsedOk"])

    def test_malformed_json_is_rejected(self):
        result = self.capture("Write-Output '{\"broken\":'\n")
        self.assertFalse(result["parsedOk"])
        self.assertIn("not a single strict JSON document", result["parseError"])

    def test_multiple_json_documents_are_rejected(self):
        result = self.capture(
            "Write-Output '{\"a\":1}'\nWrite-Output '{\"b\":2}'\n"
        )
        self.assertFalse(result["parsedOk"])

    def test_unexpected_trailing_content_is_rejected(self):
        result = self.capture(
            "Write-Output '{\"a\":1}'\nWrite-Output 'unexpected trailing content'\n"
        )
        self.assertFalse(result["parsedOk"])

    def test_trailing_comment_and_trailing_comma_are_rejected(self):
        for child in (
            "Write-Output '{\"a\":1} // comment'\n",
            "Write-Output '{\"a\":1,}'\n",
        ):
            with self.subTest(child=child):
                result = self.capture(child)
                self.assertFalse(result["parsedOk"])

    def test_non_object_json_is_rejected(self):
        for child in ("Write-Output 'null'\n", "Write-Output '[1,2]'\n"):
            with self.subTest(child=child):
                result = self.capture(child)
                self.assertFalse(result["parsedOk"])
                self.assertIn("Root JSON value must be an object", result["parseError"])

    def test_authorization_catalog_binding_predicates_reject_mismatches(self):
        script = (
            "$ErrorActionPreference = 'Stop'\n"
            "Set-StrictMode -Version Latest\n"
            ". " + ps_quote(HELPER) + "\n"
            "$owned = [pscustomobject]@{ runId = 'run-A'; candidateSha256 = ('a' * 64) }\n"
            "$base = [ordered]@{\n"
            "  schemaVersion = 'iam-p01-authorization-contracts-v1'; passed = $true;\n"
            "  readOnly = $true; productionAllowed = $false; revision = 'acc01_008';\n"
            "  catalogEnvelopeVerified = $true; installedBodiesMatchPinnedSource = $true;\n"
            "  diagnosticsFile = 'authorization-catalog-diagnostics.json';\n"
            "  authorizationBodiesSha256 = ('b' * 64); runId = 'run-A';\n"
            "  candidateSha256 = ('a' * 64)\n"
            "}\n"
            "$cases = [ordered]@{ valid = $base; schema = @{ schemaVersion = 'wrong' };\n"
            "  passed = @{ passed = $false }; readOnly = @{ readOnly = $false };\n"
            "  production = @{ productionAllowed = $true }; revision = @{ revision = 'acc01_007' };\n"
            "  envelope = @{ catalogEnvelopeVerified = $false };\n"
            "  bodies = @{ installedBodiesMatchPinnedSource = $false };\n"
            "  diagnosticsFile = @{ diagnosticsFile = 'other.json' };\n"
            "  bodyHash = @{ authorizationBodiesSha256 = 'bad' };\n"
            "  runId = @{ runId = 'run-B' }; candidate = @{ candidateSha256 = ('c' * 64) } }\n"
            "$out = [ordered]@{}\n"
            "foreach ($name in $cases.Keys) {\n"
            "  $doc = [ordered]@{}\n"
            "  foreach ($key in $base.Keys) { $doc[$key] = $base[$key] }\n"
            "  foreach ($key in $cases[$name].Keys) { $doc[$key] = $cases[$name][$key] }\n"
            "  $obj = $doc | ConvertTo-Json -Depth 5 | ConvertFrom-Json\n"
            "  try { Assert-AuthorizationCatalogSuccessDocument -Document $obj -Owned $owned; "
            "$out[$name] = 'passed' } catch { $out[$name] = $_.Exception.Message }\n"
            "}\n"
            "$out | ConvertTo-Json -Compress\n"
        )
        with tempfile.TemporaryDirectory(prefix="h08-012-bind-") as directory:
            path = Path(directory) / "binding.ps1"
            path.write_text(script, encoding="utf-8")
            completed = subprocess.run(
                [PWSH, "-NoProfile", "-File", str(path)],
                capture_output=True, text=True, encoding="utf-8", timeout=60,
                cwd=str(ROOT),
            )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        results = json.loads(completed.stdout)
        self.assertEqual(results["valid"], "passed")
        for name in ("schema", "passed", "readOnly", "production", "revision",
                     "envelope", "bodies", "diagnosticsFile", "bodyHash", "runId",
                     "candidate"):
            self.assertEqual(results[name],
                             "Authorization catalog evidence has incorrect binding.", name)

    def test_production_workflow_wiring_uses_capture_and_stderr_diagnostics(self):
        helper = HELPER.read_text("utf-8")
        self.assertIn("function Invoke-IsolatedOwnerCapture", helper)
        self.assertIn("function ConvertFrom-SingleJsonDocument", helper)
        self.assertIn("[System.Text.Json.JsonDocument]::Parse", helper)
        self.assertIn("function Assert-AuthorizationCatalogSuccessDocument", helper)
        self.assertNotIn("Write-Host", helper)

        isolated = (ROOT / "scripts" / "iam-p01-isolated-owner.ps1").read_text("utf-8")
        self.assertIn("[Console]::Error.WriteLine('AuthorizationCatalog diagnostics: '", isolated)
        self.assertNotIn("Write-Host ('AuthorizationCatalog diagnostics: '", isolated)

        owner = (ROOT / "scripts" / "iam-p01-h08-owner.ps1").read_text("utf-8")
        self.assertIn(". (Join-Path $root 'scripts\\iam-p01-output-contract.ps1')", owner)
        self.assertIn("Invoke-IsolatedOwnerCapture -PowerShellPath $pwsh -ScriptPath $isolated",
                      owner)
        self.assertIn("ConvertFrom-SingleJsonDocument -Text $authorization.StandardOutput", owner)
        self.assertIn("ConvertFrom-SingleJsonDocument -Text $sql.StandardOutput", owner)
        self.assertIn("Assert-AuthorizationCatalogSuccessDocument -Document $authorizationDocument "
                      "-Owned $owned", owner)
        self.assertNotIn("($authorization.Output -join", owner)
        self.assertNotIn("($sql.Output -join", owner)

    def test_h08_011_failed_run_is_denied_by_preservation_controls(self):
        self.assertIn(FAILED_011_RUN, permission_successor.PRESERVED_RUNS)
        ownership = plan("a" * 64, "postgres@sha256:" + "b" * 64)
        ownership["runId"] = FAILED_011_RUN
        from unittest.mock import Mock, patch
        for module, function in (
            (permission_successor, "apply_isolated_successor"),
            (authorization_successor, "apply_authorization_successor"),
        ):
            with self.subTest(module=module.__name__), \
                    patch("isolated_validation.validate_plan"), \
                    patch("isolated_validation_docker.verify_all") as docker:
                with self.assertRaises(AuthorizationDenied):
                    getattr(module, function)(Mock(), ownership)
                docker.assert_not_called()


if __name__ == "__main__":
    unittest.main()
