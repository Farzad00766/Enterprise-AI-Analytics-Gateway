"""H04 isolated plan dispatch regressions; Owner-executed, no Docker required."""
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import iam_p01_isolated_owner as owner
import isolated_validation
from eaag_domain.errors import InvalidValue
from eaag_persistence.iam_isolated_target import IsolatedTargetVerifier
from isolated_validation import ValidationRejected


class IsolatedOwnerPlanTests(unittest.TestCase):
    def test_plan_action_dispatches_and_creates_private_owned_directory(self):
        image = "postgres@sha256:" + "a" * 64
        with tempfile.TemporaryDirectory() as parent:
            with patch.object(owner, "p01_candidate_identity", return_value="b" * 64), \
                    patch.object(sys, "argv", [
                        "iam_p01_isolated_owner.py", "--owner-run", "--action", "plan",
                        "--directory", parent, "--image", image,
                    ]), redirect_stdout(io.StringIO()) as out:
                owner.main()
            run_dir = Path(out.getvalue().strip())
            self.assertTrue(run_dir.is_dir())
            ownership = json.loads((run_dir / "ownership.json").read_text("utf-8"))
            self.assertEqual(ownership["runId"], run_dir.name)
            self.assertEqual(ownership["image"], image)
            self.assertEqual(ownership["state"], "VALIDATION_ENVIRONMENT_PLANNED")
            self.assertEqual(
                {path.name for path in (run_dir / "credentials").iterdir()},
                set(owner.CREDENTIALS),
            )
            self.assertTrue((run_dir / "compose.env").is_file())

    def test_plan_failure_diagnostic_is_action_bound_and_hides_raw_text(self):
        image = "postgres@sha256:" + "c" * 64
        with tempfile.TemporaryDirectory() as parent:
            with patch.object(owner, "p01_candidate_identity",
                              side_effect=RuntimeError("postgresql://secret-value-must-not-leak")), \
                    patch.object(sys, "argv", [
                        "iam_p01_isolated_owner.py", "--owner-run", "--action", "plan",
                        "--directory", parent, "--image", image,
                    ]), redirect_stderr(io.StringIO()) as err:
                with self.assertRaises(SystemExit) as raised:
                    owner.main()
            self.assertEqual(raised.exception.code, 2)
            message = err.getvalue()
            self.assertIn("action=plan", message)
            self.assertIn("category=RuntimeError", message)
            self.assertIn("source=", message)
            self.assertNotIn("secret-value-must-not-leak", message)

    def test_isolated_target_verifier_rejects_demo_and_retained_attestation(self):
        with self.assertRaises(InvalidValue):
            IsolatedTargetVerifier({
                "schemaVersion": "iam-p01-isolated-attestation-v1",
                "profile": "acc01-demo-v1", "taskId": "acc01-" + "a" * 32,
                "database": "eaag_acc01_demo", "marker": "eaag-acc01-task-owned-demo-v1",
                "port": 55489, "clusterId": "7720300443366457382",
                "revision": "acc01_006", "productionAllowed": False,
            })

    def test_real_p01_candidate_inventory_is_constructed_from_iam_manifest(self):
        manifest = ROOT / "docs/acc01-iam-p01-source-delta.json"
        expected = hashlib.sha256(manifest.read_bytes()).hexdigest()
        actual = owner.p01_candidate_identity()
        self.assertEqual(actual, expected)
        self.assertRegex(actual, r"^[0-9a-f]{64}$")

    def test_legacy_org_manifest_guard_exposes_expected_candidate_size_mismatch(self):
        # This is the exact H05 failure guard on the real working tree: the
        # superseded ORG manifest still expects pre-IAM file sizes. The IAM
        # P01 candidate path must not call this legacy validator.
        with self.assertRaises(ValidationRejected) as raised:
            isolated_validation.candidate_identity(ROOT)
        self.assertEqual(str(raised.exception), "candidate-size")

    def test_candidate_size_guard_boundary_and_hash_mismatch_without_docker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            migrations = root / "deployments/local/acc01/migrations"
            migrations.mkdir(parents=True)
            for name in isolated_validation.FROZEN:
                shutil.copy2(ROOT / "deployments/local/acc01/migrations" / name,
                             migrations / name)
            changed = root / "candidate.txt"
            changed.write_bytes(b"abc")
            manifest = {
                "changedFiles": [{
                    "path": "candidate.txt", "afterBytes": 3,
                    "afterSha256": hashlib.sha256(b"abc").hexdigest(),
                }],
                "preservedFiles": [],
            }
            manifest_path = root / "docs/acc01-org-source-delta.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            self.assertEqual(
                isolated_validation.candidate_identity(root),
                hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            )
            changed.write_bytes(b"abcd")
            with self.assertRaises(ValidationRejected) as raised:
                isolated_validation.candidate_identity(root)
            self.assertEqual(str(raised.exception), "candidate-size")
            changed.write_bytes(b"abd")
            with self.assertRaises(ValidationRejected) as raised:
                isolated_validation.candidate_identity(root)
            self.assertEqual(str(raised.exception), "candidate-hash")

    def test_preflight_read_only_checks_real_repository(self):
        image = "postgres@sha256:" + "d" * 64
        with tempfile.TemporaryDirectory() as parent:
            report = owner.preflight(parent, image)
        self.assertEqual(report["status"], "passed", report)
        self.assertFalse(report["createdDirectories"])
        self.assertFalse(report["createdCredentials"])
        self.assertFalse(report["dockerTouched"])
        self.assertFalse(report["databaseTouched"])


if __name__ == "__main__":
    unittest.main()
