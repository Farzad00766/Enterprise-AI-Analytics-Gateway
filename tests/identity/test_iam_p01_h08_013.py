"""H08/013 offline invocation/orchestration regressions.

Synthetic fixtures and fake Python command shims only; no Docker, database,
SQL, runtime server, browser or preserved target is touched.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import iam_p01_authorization_successor as authorization_successor
import iam_p01_permission_successor as permission_successor
from eaag_domain.errors import AuthorizationDenied
from isolated_validation import plan

PWSH = shutil.which("pwsh")
ISOLATED = ROOT / "scripts" / "iam-p01-isolated-owner.ps1"
RUNNER = ROOT / "scripts" / "acc01-iam-p01-owner-validation.ps1"
HARNESS = ROOT / "tests" / "identity" / "iam_p01_h08_013_orchestration_harness.ps1"
FAILED_012_RUN = "nexus-val-34cc949f1d354b9c9dbadff676fc2e1a"


def run_pwsh(script, *args, env=None, timeout=180, cwd=ROOT):
    if not PWSH:
        raise AssertionError("pwsh is required for offline orchestration tests")
    return subprocess.run(
        [PWSH, "-NoProfile", "-File", str(script), *[str(item) for item in args]],
        capture_output=True, text=True, encoding="utf-8", timeout=timeout,
        cwd=str(cwd), env=env,
    )


def synthetic_python_shim(directory):
    """Fake native Python CLI (cmd shim) that records arguments and exits 0."""
    path = Path(directory) / "fake python shim.cmd"
    log_path = Path(directory) / "fake-python-args.log"
    path.write_text(
        "@echo off\r\n"
        ">>\"" + str(log_path) + "\" echo SYNTHETIC_PYTHON %*\r\n"
        "echo SYNTHETIC_PYTHON %*\r\n"
        "exit /b 0\r\n",
        encoding="ascii",
    )
    return path, log_path


class H08_013_InvocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not PWSH:
            raise AssertionError("pwsh is required")

    def test_offline_orchestration_harness_exercises_production_helpers(self):
        completed = run_pwsh(HARNESS)
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        report = json.loads(completed.stdout)
        self.assertEqual(report["schemaVersion"], "iam-p01-h08-013-offline-harness-v1")
        self.assertEqual(report["status"], "passed")
        self.assertTrue(report["syntheticFixturesOnly"])
        self.assertFalse(report["productionAllowed"])
        self.assertFalse(report["engineeringAcceptanceGranted"])
        for key in (
            "freshValidationOrchestration", "upgradeFrom007Orchestration",
            "upgradeFrom006Orchestration", "failureProgressionAndPreservation",
            "malformedJsonRejection", "candidateAndRunBindingRejection",
            "runnerStageNamedForwarding", "runnerFailureAndMissingEvidence",
            "ownerApprovalRejectionAndCancellation", "verbatimEvidenceNoTruncation",
        ):
            self.assertIs(report["results"].get(key), True, key)
        # Runner helper forwards child stderr to its own stderr stream.
        self.assertIn("synthetic runner diagnostic for PostgreSQL", completed.stderr)

    def test_actual_isolated_owner_postgresql_stage_with_fake_python_offline(self):
        with tempfile.TemporaryDirectory(prefix="h08 013 pg ") as directory:
            base = Path(directory)
            fake, fake_log = synthetic_python_shim(base)
            run_dir = base / "synthetic run directory"
            run_dir.mkdir()
            env = os.environ.copy()
            env["H08_013_FAKE_LOG"] = str(fake_log)
            approved_audit = "f" * 64
            approved_auth = "0" * 64
            bound = "536870912"
            completed = run_pwsh(
                ISOLATED, "-OwnerRun", "-Stage", "PostgreSQL",
                "-Directory", run_dir, "-Python", fake,
                "-ApprovedAuditBodySha256", approved_audit,
                "-ApprovedAuthorizationBodiesSha256", approved_auth,
                "-ApprovedMaxDatabaseBytes", bound, env=env,
            )
            self.assertEqual(completed.returncode, 0,
                             completed.stderr + completed.stdout)
            self.assertIn("Stage passed: PostgreSQL; external evidence:", completed.stdout)
            self.assertNotIn("Must validate", completed.stderr)
            registry_path = run_dir / "external-evidence.json"
            self.assertTrue(registry_path.is_file())
            registry = json.loads(registry_path.read_text("utf-8"))
            registry_rows = registry if isinstance(registry, list) else [registry]
            entries = [row for row in registry_rows if row["stage"] == "PostgreSQL"]
            self.assertEqual(len(entries), 1)
            evidence_dir = Path(entries[0]["directory"])
            self.assertTrue(evidence_dir.is_dir())
            files = {row["name"]: row for row in entries[0]["files"]}
            self.assertIn("report.json", files)
            report = json.loads((evidence_dir / "report.json").read_text("utf-8"))
            self.assertEqual(report["status"], "passed")
            stdout_text = (evidence_dir / "postgresql-validation.stdout.txt").read_text("utf-8")
            self.assertIn("SYNTHETIC_PYTHON", stdout_text)
            self.assertIn("iam_p01_postgresql_validation.py", stdout_text)
            self.assertIn("--attestation", stdout_text)
            self.assertIn("--secrets", stdout_text)
            self.assertIn(approved_audit, stdout_text)
            self.assertIn(approved_auth, stdout_text)
            self.assertIn(bound, stdout_text)
            self.assertIn("postgresql-validation.json", stdout_text)
            self.assertTrue(fake_log.is_file())
            self.assertIn(bound, fake_log.read_text("utf-8"))

    def test_actual_isolated_owner_durablehttp_stage_with_fake_python_offline(self):
        with tempfile.TemporaryDirectory(prefix="h08 013 http ") as directory:
            base = Path(directory)
            fake, fake_log = synthetic_python_shim(base)
            run_dir = base / "synthetic run dir"
            run_dir.mkdir()
            fixture = {
                "actorId": "synthetic-actor",
                "actorPasswordFile": "synthetic probe password.txt",
                "operatorId": "synthetic-operator",
                "initialAdministratorId": "synthetic-actor",
            }
            (run_dir / "fixtures.json").write_text(json.dumps(fixture), encoding="utf-8")
            (run_dir / "synthetic probe password.txt").write_text(
                "synthetic-password-long-enough", encoding="utf-8")
            attestation = {
                "taskId": "nexus-val-" + "4" * 32,
                "database": "nexus_val_" + "4" * 32,
                "marker": "nexus-validation:nexus-val-" + "4" * 32,
                "revision": "acc01_008",
                "port": 54321,
            }
            state = {
                "running": True, "port": 54321, "taskId": attestation["taskId"],
                "database": attestation["database"], "marker": attestation["marker"],
                "revision": attestation["revision"],
            }
            (run_dir / "attestation.json").write_text(json.dumps(attestation), encoding="utf-8")
            (run_dir / "runtime-process.json").write_text(json.dumps(state), encoding="utf-8")
            env = os.environ.copy()
            env["H08_013_FAKE_LOG"] = str(fake_log)
            completed = run_pwsh(
                ISOLATED, "-OwnerRun", "-Stage", "DurableHTTP", "-Directory", run_dir,
                "-Python", fake, "-OrganizationId", "synthetic-org",
                "-AdmittedSubject", "synthetic-subject", env=env,
            )
            self.assertEqual(completed.returncode, 0,
                             completed.stderr + completed.stdout)
            self.assertIn("Stage passed: DurableHTTP; external evidence:", completed.stdout)
            log_text = fake_log.read_text("utf-8")
            self.assertIn("--action ready", log_text)
            self.assertIn("--base-url http://127.0.0.1:54321", log_text)
            self.assertIn("--account synthetic-actor", log_text)
            self.assertIn("--organization-id synthetic-org", log_text)
            self.assertIn("--admitted-subject synthetic-subject", log_text)
            # Runner read the synthetic password file and ran the probe via the
            # fake Python shim without any network call.
            self.assertIn("iam_p01_durable_probe.py", log_text)
            registry = json.loads((run_dir / "external-evidence.json").read_text("utf-8"))
            registry_rows = registry if isinstance(registry, list) else [registry]
            self.assertEqual([row["stage"] for row in registry_rows], ["DurableHTTP"])

    def test_actual_owner_approval_rejection_and_unauthorized_stage_prevention(self):
        with tempfile.TemporaryDirectory(prefix="h08 013 guard ") as directory:
            run_dir = Path(directory) / "run dir"
            run_dir.mkdir()
            # Missing/blank approval values are rejected by the isolated owner
            # before any runner or database call.
            for extra in (
                [],
                ["-ApprovedAuditBodySha256", "f" * 64],
                ["-ApprovedMaxDatabaseBytes", "0", "-ApprovedAuditBodySha256", "f" * 64,
                 "-ApprovedAuthorizationBodiesSha256", "0" * 64],
            ):
                completed = run_pwsh(
                    ISOLATED, "-OwnerRun", "-Stage", "PostgreSQL",
                    "-Directory", run_dir, *extra,
                )
                self.assertNotEqual(completed.returncode, 0)
                self.assertIn("Explicit Owner-approved Audit body hash and database bound required.",
                              completed.stderr)
                self.assertFalse((run_dir / "external-evidence.json").exists())

            # Unauthorized (OwnerRun=false) stage execution never runs a stage.
            unauthorized = run_pwsh(
                ISOLATED, "-OwnerRun:$false", "-Stage", "PostgreSQL", "-Directory", run_dir,
            )
            self.assertNotEqual(unauthorized.returncode, 0)
            self.assertIn("OwnerRun required; no stage executed.", unauthorized.stderr)
            self.assertFalse((run_dir / "external-evidence.json").exists())
            unauthorized_runner = run_pwsh(
                RUNNER, "-OwnerRun:$false", "-Stage", "SourceIntegrity",
            )
            self.assertNotEqual(unauthorized_runner.returncode, 0)
            self.assertIn("OwnerRun required; no stage executed.", unauthorized_runner.stderr)

    def test_h08_012_failed_run_is_denied_by_preservation_controls(self):
        self.assertIn(FAILED_012_RUN, permission_successor.PRESERVED_RUNS)
        ownership = plan("a" * 64, "postgres@sha256:" + "b" * 64)
        ownership["runId"] = FAILED_012_RUN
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

    def test_source_wiring_and_powershell_syntax_validation(self):
        helper = (ROOT / "scripts" / "iam-p01-output-contract.ps1").read_text("utf-8")
        for symbol in ("function Invoke-IsolatedRunnerStageProcess",
                       "function New-IsolatedOwnerInvocationArguments",
                       "function Write-VerbatimJsonEvidence",
                       "function Assert-OwnerHashApproval",
                       "function ConvertTo-ApprovedDatabaseBound"):
            self.assertIn(symbol, helper)
        isolated = ISOLATED.read_text("utf-8")
        self.assertIn("Invoke-IsolatedRunnerStageProcess -PowerShellPath $pwsh -RunnerPath $runner",
                      isolated)
        self.assertNotIn("& $runner @Arguments", isolated)
        self.assertIn(". (Join-Path $root 'scripts\\iam-p01-output-contract.ps1')", isolated)
        owner = (ROOT / "scripts" / "iam-p01-h08-owner.ps1").read_text("utf-8")
        self.assertIn("New-IsolatedOwnerInvocationArguments -Stage 'PostgreSQL'", owner)
        self.assertIn("Write-VerbatimJsonEvidence -Path $authorizationEvidence "
                      "-Text $authorization.StandardOutput", owner)
        self.assertIn("Write-VerbatimJsonEvidence -Path $evidencePath -Text $sql.StandardOutput",
                      owner)
        self.assertIn("Assert-OwnerHashApproval", owner)
        self.assertIn("ConvertTo-ApprovedDatabaseBound", owner)
        self.assertNotIn("$authorizationDocument | ConvertTo-Json -Depth 12", owner)
        self.assertNotIn("$document | ConvertTo-Json -Depth 10", owner)

        with tempfile.TemporaryDirectory(prefix="h08-013-parse-") as directory:
            parse_script = Path(directory) / "parse-check.ps1"
            parse_script.write_text(
                "$failed = $false\n"
                "foreach ($file in $args) {\n"
                "  $tokens = $null; $errors = $null\n"
                "  $null = [System.Management.Automation.Language.Parser]::ParseFile("
                "(Resolve-Path $file).Path, [ref]$tokens, [ref]$errors)\n"
                "  if ($errors.Count -gt 0) { $failed = $true; "
                "Write-Output (\"${file}: ERRORS\"); $errors | ForEach-Object { "
                "Write-Output $_.Message } } else { Write-Output (\"${file}: OK\") }\n"
                "}\n"
                "if ($failed) { exit 1 }\n",
                encoding="utf-8",
            )
            files = [
                "scripts/iam-p01-output-contract.ps1",
                "scripts/iam-p01-isolated-owner.ps1",
                "scripts/iam-p01-h08-owner.ps1",
                "scripts/acc01-iam-p01-owner-validation.ps1",
                "tests/identity/iam_p01_h08_013_orchestration_harness.ps1",
            ]
            completed = run_pwsh(parse_script, *files)
            self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
            for relative in files:
                self.assertIn(relative + ": OK", completed.stdout)


if __name__ == "__main__":
    unittest.main()
