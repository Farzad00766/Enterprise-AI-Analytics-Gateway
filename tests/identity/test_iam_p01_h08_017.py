"""H08/017 offline Browser stdin lifecycle and orchestration regressions.

Synthetic credentials, synthetic subprocess fixtures and temporary approved
evidence only. No Docker, live PostgreSQL/SQL, runtime server, real browser,
external service or preserved target is accessed. Real Browser journey
validation remains Owner-only and unexecuted.
"""
import hashlib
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
import iam_p01_authorization_successor as authorization_successor  # noqa: E402
import iam_p01_h08_live_harness as live_harness  # noqa: E402
import iam_p01_permission_successor as permission_successor  # noqa: E402
from eaag_domain.errors import AuthorizationDenied  # noqa: E402
from isolated_validation import plan  # noqa: E402

PWSH = shutil.which("pwsh")
NODE = ROOT / ".tools" / "node-v26.15.0-verified" / "node.exe"
PWSH_SHA256 = "833569f1bb586ea2e7547383f02b5f1fc3fb70fd9204399c40625603c3794588"
INPUT_MODULE = ROOT / "scripts" / "iam-p01-browser-input.mjs"
BROWSER_VALIDATOR = ROOT / "scripts" / "iam-p01-browser-validation.mjs"
RUNNER = ROOT / "scripts" / "acc01-iam-p01-owner-validation.ps1"
ISOLATED = ROOT / "scripts" / "iam-p01-isolated-owner.ps1"
OUTPUT_CONTRACT = ROOT / "scripts" / "iam-p01-output-contract.ps1"
H08_OWNER = ROOT / "scripts" / "iam-p01-h08-owner.ps1"
TARGETED_OWNER = ROOT / "scripts" / "iam-p01-h08-targeted-owner.ps1"
HARNESS = ROOT / "tests" / "identity" / "iam_p01_h08_017_browser_harness.ps1"
H08_016_ARCHIVE = ROOT / "docs" / "acc01-iam-p01-h08-016-source-delta.json"
CURRENT_MANIFEST = ROOT / "docs" / "acc01-iam-p01-source-delta.json"
FAILED_H08_016_RUN = "nexus-val-945ffd4aec9e417393d6092456e339f5"
H08_016_CANDIDATE = (
    "c8398d088d11328273653157d920e3683518d54617bf811c2e386743a321278f"
)
FROZEN_MIGRATIONS = {
    "acc01_001_runtime_reads.sql":
        "f35da44b2399558cbec0498bf67391644d6f8a39f159d1da012bc7e5e9e06a3f",
    "acc01_002_membership_execute.sql":
        "77f4aa4144c335d4dd66408929c9ea2bc79b1a131dd6e35320e5f28964402486",
    "acc01_003_organization_hierarchy.sql":
        "d8c806ecb421fe877709e242ed689cb86efbab91e1e71a9a4d19ebe2afc44067",
    "acc01_004_workspace_initial_administration.sql":
        "4afb9f94420222ef43a3ffbb463119f0905f5707416b785d54809c98672325e0",
    "acc01_005_principal_discovery.sql":
        "dfdd012e1865268636c2f039c3db3ec811c1a91ddb44ead2bac0281812ce776d",
    "acc01_006_iam_p01_primitives.sql":
        "62eb5dc2be0b02fa2c17438c54625f7004de94814e56d451774934afb38407f1",
    "acc01_007_iam_p01_permission_boundary.sql":
        "40bd174620eb59f9ccb6a4c19da973758734d4b1de78bbbfaaf7b90fbdfb8ceb",
    "acc01_008_iam_p01_authorization_closure.sql":
        "75dc104f0e7c790b16962affc503b55958f7b51c133e26b182868a3d3a7e400f",
}
CANARY = "SYNTHETIC-H08-017-CANARY-NEVER-DISCLOSE-0123456789"
RUN_ID = "nexus-val-" + ("7" * 32)


def _approved_temp_root():
    approved = Path(os.environ["LOCALAPPDATA"]) / "Temp" / "opencode"
    approved.mkdir(parents=True, exist_ok=True)
    return approved


def _run_node(code, stdin=b"", timeout=30):
    return subprocess.run(
        [str(NODE), "--input-type=module", "-e", code],
        input=stdin, capture_output=True, timeout=timeout, cwd=str(ROOT),
    )


def _input_driver():
    url = INPUT_MODULE.resolve().as_uri()
    return (
        'import { readBrowserPassword } from "' + url + '";\n'
        "try {\n"
        "  const value = await readBrowserPassword(process.stdin, { timeoutMs: 500 });\n"
        '  console.log("OK " + value.length);\n'
        "} catch (error) {\n"
        '  console.log("FAIL " + error.classification + " " + error.checkId);\n'
        "  process.exitCode = 1;\n"
        "}\n"
    )


class H08_017BrowserInputLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(NODE.is_file(), "pinned Node executable is required")
        self.assertEqual(
            hashlib.sha256(NODE.read_bytes()).hexdigest(), PWSH_SHA256,
        )

    def _assert_failure(self, completed, classification, check_id):
        text = completed.stdout.decode("utf-8", "replace")
        err = completed.stderr.decode("utf-8", "replace")
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(
            text.strip(), "FAIL " + classification + " " + check_id,
        )
        self.assertNotIn(CANARY, text + err)

    def test_successful_newline_and_eof_input_resolve_without_credential_echo(self):
        for label, stdin in (
            ("newline", (CANARY + "\n").encode("utf-8")),
            ("eof", CANARY.encode("utf-8")),
        ):
            with self.subTest(label=label):
                completed = _run_node(_input_driver(), stdin=stdin, timeout=10)
                stdout = completed.stdout.decode("utf-8", "replace")
                stderr = completed.stderr.decode("utf-8", "replace")
                self.assertEqual(completed.returncode, 0, stderr)
                self.assertRegex(stdout.strip(), r"^OK \d+$")
                self.assertNotIn(CANARY, stdout + stderr)
                self.assertEqual(stderr, "")

    def test_empty_eof_blank_line_short_multiline_control_and_encoding_rejected(self):
        cases = (
            ("empty-eof", b"", "INPUT_EOF", "input.eof"),
            ("blank-line", b"\n", "INPUT_INVALID", "input.empty"),
            ("short", b"short\n", "INPUT_INVALID", "input.length"),
            ("multiline", (CANARY + "\nsecond\n").encode("utf-8"),
             "INPUT_INVALID", "input.malformed"),
            ("control", ("bad\x00" + CANARY + "\n").encode("utf-8"),
             "INPUT_INVALID", "input.characters"),
            ("encoding", b"\xff" * 20 + b"\n",
             "INPUT_INVALID", "input.encoding"),
            ("oversize", (("a" * 5000) + "\n").encode("utf-8"),
             "INPUT_INVALID", "input.size"),
        )
        for label, stdin, classification, check_id in cases:
            with self.subTest(label=label):
                completed = _run_node(_input_driver(), stdin=stdin, timeout=10)
                self._assert_failure(completed, classification, check_id)

    def test_cancellation_stream_error_and_timeout_always_settle(self):
        url = INPUT_MODULE.resolve().as_uri()
        driver = (
            'import { EventEmitter } from "node:events";\n'
            'import { readBrowserPassword } from "' + url + '";\n'
            "function stream() {\n"
            "  const s = new EventEmitter();\n"
            "  s.resume = () => {}; s.pause = () => {};\n"
            '  s.destroy = () => { s.destroyed = true; s.emit("close"); };\n'
            "  return s;\n"
            "}\n"
            "for (const mode of ['close', 'aborted', 'error', 'abort', 'timeout']) {\n"
            "  const s = stream();\n"
            "  const controller = new AbortController();\n"
            "  const promise = readBrowserPassword(s, { timeoutMs: 150, "
            "signal: controller.signal });\n"
            "  if (mode === 'close') setImmediate(() => s.emit('close'));\n"
            "  if (mode === 'aborted') setImmediate(() => s.emit('aborted'));\n"
            "  if (mode === 'error') setImmediate(() => s.emit('error', "
            "new Error('synthetic-stream-secret')));\n"
            "  if (mode === 'abort') setImmediate(() => controller.abort());\n"
            "  try { await promise; console.log(mode + '=UNEXPECTED'); "
            "process.exitCode = 1; }\n"
            "  catch (e) { console.log(mode + '=' + e.classification + ' ' + "
            "e.checkId); }\n"
            "}\n"
        )
        completed = _run_node(driver, timeout=10)
        stdout = completed.stdout.decode("utf-8", "replace")
        stderr = completed.stderr.decode("utf-8", "replace")
        self.assertEqual(completed.returncode, 0, stderr)
        self.assertIn("close=INPUT_CANCELLED input.cancelled", stdout)
        self.assertIn("aborted=INPUT_CANCELLED input.cancelled", stdout)
        self.assertIn("error=INPUT_ERROR input.error", stdout)
        self.assertIn("abort=INPUT_CANCELLED input.cancelled", stdout)
        self.assertIn("timeout=INPUT_UNAVAILABLE input.timeout", stdout)
        self.assertNotIn("synthetic-stream-secret", stdout + stderr)
        self.assertNotIn("UNEXPECTED", stdout)


class H08_017ActualValidatorOfflineTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(NODE.is_file(), "pinned Node executable is required")

    def _invoke_validator(self, output_dir, browser_path, stdin):
        args = [
            str(NODE), str(BROWSER_VALIDATOR), "--owner-run",
            "--browser", str(browser_path), "--base-url", "http://127.0.0.1:1",
            "--account", "synthetic-account", "--output", str(output_dir),
            "--run-id", RUN_ID, "--candidate-sha256", "a" * 64,
        ]
        return subprocess.run(
            args, input=stdin, capture_output=True, timeout=30, cwd=str(ROOT),
        )

    def test_password_fixed_delivery_reaches_browser_launch_failure_without_leak(self):
        with tempfile.TemporaryDirectory(
            prefix="h08 017 validator ", dir=_approved_temp_root(),
        ) as directory:
            base = Path(directory)
            output = base / "evidence with spaces"
            output.mkdir()
            browser = base / "synthetic browser with spaces.exe"
            browser.write_text("not a real browser", encoding="utf-8")
            completed = self._invoke_validator(
                output, browser, (CANARY + "\n").encode("utf-8"),
            )
            stdout = completed.stdout.decode("utf-8", "replace")
            stderr = completed.stderr.decode("utf-8", "replace")
            self.assertEqual(completed.returncode, 1, stderr)
            self.assertEqual(stdout, "")
            self.assertNotIn("unsettled top-level await", stderr)
            self.assertIn("Browser validation diagnostic:", stderr)
            self.assertIn("BROWSER_LAUNCH_FAILED", stderr)
            self.assertNotIn(CANARY, stdout + stderr)
            journey_path = output / "browser-journeys.json"
            diagnostics_path = output / "browser-validation-diagnostics.json"
            for path in (journey_path, diagnostics_path):
                self.assertNotIn(CANARY, path.read_text("utf-8"))
                json.loads(path.read_text("utf-8"))
            journey = json.loads(journey_path.read_text("utf-8"))
            diagnostics = json.loads(diagnostics_path.read_text("utf-8"))
            self.assertEqual(journey["status"], "failed")
            self.assertEqual(journey["failureClassification"],
                             "BROWSER_LAUNCH_FAILED")
            self.assertEqual(journey["failedCheckId"], "browser.spawn")
            self.assertEqual(diagnostics["schemaVersion"],
                             "iam-p01-browser-validation-diagnostics-v1")
            self.assertEqual(diagnostics["stage"], "Browser")
            self.assertEqual(diagnostics["runId"], RUN_ID)
            self.assertEqual(diagnostics["candidateSha256"], "a" * 64)
            self.assertEqual(diagnostics["failureClassification"],
                             "BROWSER_LAUNCH_FAILED")
            self.assertEqual(
                diagnostics["browserExecutableName"],
                "synthetic browser with spaces.exe",
            )
            self.assertEqual(diagnostics["safeProcessExit"]["validatorExitCode"], 1)
            self.assertFalse(diagnostics["redaction"]["credentialValuesIncluded"])
            self.assertTrue(diagnostics["redaction"]["rawExceptionExcluded"])
            self.assertFalse(diagnostics["productionAllowed"])
            self.assertFalse(diagnostics["acceptanceGranted"])

    def test_empty_and_malformed_stdin_write_sanitized_failure_evidence(self):
        cases = (
            ("empty", b"", "INPUT_EOF", "input.eof"),
            ("short", b"short\n", "INPUT_INVALID", "input.length"),
            ("multi", (CANARY + "\nsecond\n").encode("utf-8"),
             "INPUT_INVALID", "input.malformed"),
        )
        with tempfile.TemporaryDirectory(
            prefix="h08 017 validator bad input ", dir=_approved_temp_root(),
        ) as directory:
            base = Path(directory)
            browser = base / "synthetic browser.exe"
            browser.write_text("not a real browser", encoding="utf-8")
            for label, stdin, classification, check_id in cases:
                with self.subTest(label=label):
                    output = base / ("evidence " + label)
                    output.mkdir()
                    completed = self._invoke_validator(output, browser, stdin)
                    stderr = completed.stderr.decode("utf-8", "replace")
                    self.assertEqual(completed.returncode, 1, stderr)
                    self.assertEqual(completed.stdout, b"")
                    self.assertNotIn("unsettled top-level await", stderr)
                    self.assertNotIn(CANARY, stderr)
                    journey_text = (output / "browser-journeys.json").read_text(
                        "utf-8",
                    )
                    diagnostics_text = (
                        output / "browser-validation-diagnostics.json"
                    ).read_text("utf-8")
                    self.assertNotIn(CANARY, journey_text + diagnostics_text)
                    journey = json.loads(journey_text)
                    diagnostics = json.loads(diagnostics_text)
                    self.assertEqual(journey["status"], "failed")
                    self.assertEqual(journey["failureClassification"],
                                     classification)
                    self.assertEqual(journey["failedCheckId"], check_id)
                    self.assertEqual(diagnostics["failureClassification"],
                                     classification)
                    self.assertEqual(diagnostics["failedCheckId"], check_id)
                    self.assertEqual(
                        diagnostics["safeProcessExit"]["validatorExitCode"], 1,
                    )

    def test_source_wiring_preserves_secure_input_and_output_contract(self):
        browser_source = BROWSER_VALIDATOR.read_text("utf-8")
        input_source = INPUT_MODULE.read_text("utf-8")
        runner_source = RUNNER.read_text("utf-8")
        contract_source = OUTPUT_CONTRACT.read_text("utf-8")
        isolated_source = ISOLATED.read_text("utf-8")
        self.assertIn("readBrowserPassword", browser_source)
        self.assertNotIn("process.stdin.on", browser_source)
        self.assertNotIn("process.stdin.destroy", browser_source)
        self.assertIn("UNEXPECTED_FAILURE", browser_source)
        self.assertIn("BROWSER_LAUNCH_FAILED", browser_source)
        self.assertIn("AUTHENTICATION_FAILED", browser_source)
        self.assertIn("EVIDENCE_GENERATION_FAILED", browser_source)
        self.assertIn("BrowserInputError", input_source)
        self.assertIn("INPUT_UNAVAILABLE", input_source)
        self.assertIn("INPUT_EOF", input_source)
        self.assertIn("INPUT_INVALID", input_source)
        self.assertIn("INPUT_CANCELLED", input_source)
        self.assertIn("INPUT_ERROR", input_source)
        self.assertNotIn("console.log", input_source)
        self.assertNotIn("console.error", input_source)
        self.assertIn("function Write-SanitizedBrowserFailureDiagnostics",
                      contract_source)
        self.assertIn("} elseif ($StageName -ceq 'Browser') {", contract_source)
        self.assertIn("browser-validation-diagnostics.json", contract_source)
        self.assertIn("StandardInputText", contract_source)
        block = runner_source.split("} elseif ($Stage -eq 'Browser') {", 1)[1]
        block = block.split("    }\n    if ($Stage -in", 1)[0]
        for fragment in (
            "Read-OwnerPassword", "browserStdout", "browserStderr",
            "1> $browserStdout 2> $browserStderr",
            "'--run-id', $RunId", "'--candidate-sha256', $CandidateSha256",
            "$script:browserPassword | & $node $browserScript @browserArgs",
            "Write-SanitizedBrowserFailureDiagnostics",
            "INPUT_UNAVAILABLE", "PROCESS_INVOCATION_FAILED",
        ):
            self.assertIn(fragment, block)
        self.assertNotIn("'--password'", block)
        self.assertNotIn("--password", browser_source)
        self.assertIn("diagnosticsExpected=($Stage -in @('PostgreSQL', 'Browser'))",
                      runner_source)
        isolated = isolated_source.split("$Stage -in @('DurableHTTP','Browser')",
                                         1)[1]
        for fragment in (
            "'-RunId'", "'-CandidateSha256'", "browserOwned.candidateSha256",
        ):
            self.assertIn(fragment, isolated)
        self.assertIn("$diagnosticsExpected = ($StageName -in @('PostgreSQL', 'Browser'))",
                      isolated_source)

    def test_node_syntax_is_valid(self):
        for path in (INPUT_MODULE, BROWSER_VALIDATOR):
            completed = subprocess.run(
                [str(NODE), "--check", str(path)], capture_output=True,
                text=True, encoding="utf-8", timeout=30, cwd=str(ROOT),
            )
            self.assertEqual(completed.returncode, 0,
                             completed.stderr + completed.stdout)


class H08_017OrchestrationHarnessTests(unittest.TestCase):
    def test_actual_production_browser_orchestration_harness(self):
        if not PWSH:
            self.fail("pwsh is required for Browser orchestration harness")
        completed = subprocess.run(
            [PWSH, "-NoProfile", "-File", str(HARNESS)],
            capture_output=True, text=True, encoding="utf-8", timeout=300,
            cwd=str(ROOT),
        )
        self.assertEqual(completed.returncode, 0,
                         completed.stderr + completed.stdout)
        report = json.loads(completed.stdout)
        self.assertEqual(report["schemaVersion"],
                         "iam-p01-h08-017-browser-offline-harness-v1")
        self.assertEqual(report["status"], "passed")
        self.assertTrue(report["syntheticFixturesOnly"])
        self.assertFalse(report["realBrowserJourneyValidated"])
        self.assertFalse(report["productionAllowed"])
        self.assertFalse(report["engineeringAcceptanceGranted"])
        expected = {
            "successfulCredentialDelivery",
            "inputCompletionAndEof",
            "emptyAndMalformedInputRejected",
            "inputLifecycleCancellationErrorsAndTimeout",
            "pathsWithSpaces",
            "browserExecutableArgumentForwarding",
            "strictJsonStreamSeparation",
            "noUnresolvedTopLevelAwait",
            "noIndefiniteWaitOrDeadlock",
            "nestedProcessStartInfoInvocation",
            "childProcessNonzeroExit",
            "browserStageRunnerFailureEvidence",
            "missingCredentialProducer",
            "failedStageEvidenceRegistration",
            "failedBrowserStageOrchestration",
            "successfulBrowserStageOrchestration",
            "sealEligibilityRequiresSuccessfulRequiredStages",
            "noCredentialDisclosure",
        }
        self.assertEqual(set(report["results"]), expected)
        for name, value in report["results"].items():
            self.assertIs(value, True, name)

    def test_manifest_preservation_and_failed_h08_016_target_denylist(self):
        self.assertEqual(hashlib.sha256(H08_016_ARCHIVE.read_bytes()).hexdigest(),
                         H08_016_CANDIDATE)
        archive = json.loads(H08_016_ARCHIVE.read_text("utf-8"))
        self.assertEqual(archive["schemaVersion"], "iam-p01-h08-016-source-v1")
        self.assertEqual(archive["totalTaskPaths"], 204)
        manifest = json.loads(CURRENT_MANIFEST.read_text("utf-8"))
        self.assertEqual(manifest["schemaVersion"], "iam-p01-h08-018-source-v1")
        self.assertEqual(
            manifest["status"],
            "IAM-P01-H08-018_OFFLINE_VALIDATED_PENDING_TARGETED_LIVE_BROWSER_VALIDATION",
        )
        self.assertEqual(manifest["predecessorManifest"],
                         "docs/acc01-iam-p01-h08-017-source-delta.json")
        self.assertEqual(manifest["predecessorManifestSha256"],
                         "118b03804b0614045acf913ef38ccc0eb8283364e5d806c507cf9fa854f86ef9")
        self.assertNotIn("docs/acc01-iam-p01-h08-016-source-delta.json",
                         manifest["h08ChangedPaths"])
        self.assertNotIn("docs/acc01-iam-p01-h08-017-source-delta.json",
                         manifest["h08ChangedPaths"])
        preserved = {row["path"] for row in manifest["preservedFiles"]}
        self.assertIn("docs/source-snapshots/iam-p01-h08-017/scripts/"
                      "iam-p01-browser-validation.mjs", preserved)
        self.assertIn("docs/acc01-iam-p01-h08-017-source-delta.json", preserved)
        self.assertIn("docs/source-snapshots/iam-p01-h08-018/scripts/"
                      "iam-p01-browser-validation.mjs", preserved)
        for name, digest in FROZEN_MIGRATIONS.items():
            path = ROOT / "deployments/local/acc01/migrations" / name
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                             digest)
        self.assertIn(FAILED_H08_016_RUN,
                      permission_successor.PRESERVED_RUNS)
        ownership = plan("a" * 64, "postgres@sha256:" + "b" * 64)
        ownership["runId"] = FAILED_H08_016_RUN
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
        with tempfile.TemporaryDirectory(
            prefix="h08 017 preserved ", dir=_approved_temp_root(),
        ) as directory:
            target = Path(directory) / FAILED_H08_016_RUN
            target.mkdir()
            manifest_hash = hashlib.sha256(CURRENT_MANIFEST.read_bytes()).hexdigest()
            (target / "ownership.json").write_text(json.dumps({
                "runId": FAILED_H08_016_RUN, "candidateSha256": manifest_hash,
                "revision": "acc01_008", "image": live_harness.PINNED_POSTGRESQL_IMAGE,
                "port": 32775, "database": "nexus_val_" + "1" * 32,
                "marker": "nexus-validation:" + FAILED_H08_016_RUN,
            }), encoding="utf-8")
            with self.assertRaises(ValueError) as raised:
                live_harness._ownership_for_owner(target)
            self.assertEqual(str(raised.exception), "harness-preserved-target-refused")


if __name__ == "__main__":
    unittest.main()
