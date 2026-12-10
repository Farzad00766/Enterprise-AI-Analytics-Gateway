"""Offline-only validation of the staged Slice 06.4 orchestration boundaries."""
import copy
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import run_slice064_migration as runner  # noqa: E402
from audit_integrity_inspection import without_migration_membership  # noqa: E402


class IntegrityLiveHarnessTests(unittest.TestCase):
    def test_exact_consent_profiles(self):
        for stage in runner.ORDER:
            with self.subTest(stage=stage):
                values = [stage, None if stage == "review" else "previous", stage in runner.MIGRATION_STAGES,
                          stage in runner.TEST_STAGES, stage == "migrate",
                          stage in {"verify-migration", "verify-before", "capture-after", "verify-after"}]
                runner.validate_consent(*values)
                for n in range(2, 6):
                    changed = values.copy()
                    changed[n] = not changed[n]
                    with self.assertRaises(ValueError):
                        runner.validate_consent(*changed)

    def test_exact_source_delta_and_unrelated_mutation_rejected(self):
        old = {next(iter(runner.CHANGED)): "old", "unchanged": "same"}
        new = {**old, **dict.fromkeys(runner.CHANGED, "new"), **dict.fromkeys(runner.ADDED, "new")}
        runner.source_delta(old, new)
        for changed in ({**new, "unchanged": "different"}, {**new, "unexpected": "new"}, old):
            with self.assertRaises(ValueError):
                runner.source_delta(old, changed)

    def test_exact_uploaded_preflight_and_seed(self):
        pre = json.loads((ROOT / runner.PREFLIGHT).read_bytes())
        self.assertEqual(runner.digest(ROOT / runner.PREFLIGHT), runner.PREFLIGHT_SHA256)
        runner.validate_preflight(pre, pre["sources"], pre["reviewedEvidenceSha256"])

    def test_preflight_execution_flags_rejected(self):
        pre = json.loads((ROOT / runner.PREFLIGHT).read_bytes())
        for key in ("migrationExecuted", "fixturesCreated", "postgresqlTestsExecuted"):
            changed = {**pre, key: True}
            with self.assertRaises(ValueError):
                runner.validate_preflight(changed, pre["sources"], pre["reviewedEvidenceSha256"])

    def test_preflight_seed_or_history_change_rejected(self):
        pre = json.loads((ROOT / runner.PREFLIGHT).read_bytes())
        for field, value in (("expectedIntegritySeed", {"count": 1}), ("sequence", [1, True])):
            changed = copy.deepcopy(pre)
            for k in ("before", "after"):
                changed[k][field] = value
            with self.assertRaises(ValueError):
                runner.validate_preflight(changed, pre["sources"], pre["reviewedEvidenceSha256"])

    def test_temporary_membership_only_exact_set_only(self):
        entry = ["eaag_s06_audit_delivery", "eaag_s02_migrator", False, False, True]
        original = {"memberships": [["other", "member", False, True, True]], "roles": []}
        provisional = {**original, "memberships": original["memberships"] + [entry]}
        self.assertEqual(without_migration_membership(provisional), original)
        for altered in (original, {**original, "memberships": [entry, entry]},
                        {**original, "memberships": [[*entry[:3], True, True]]}):
            with self.assertRaises(ValueError):
                without_migration_membership(altered)

    def test_preservation_accepts_only_new_table_and_seed(self):
        before = {"revision": runner.PREVIOUS, "snapshot": {"old": {"count": 1, "sha256": "x"}},
                  "sequence": [6359, True], "expectedIntegritySeed": {"count": 0, "sha256": "y"}}
        after = {"revision": runner.TARGET, "snapshot": {**before["snapshot"], "audit.integrity_blocks": {"count": 0}},
                 "sequence": before["sequence"], "integrityBlockProjection": before["expectedIntegritySeed"]}
        runner.migration_preserved(before, after)
        for field, value in (("sequence", [1, True]), ("integrityBlockProjection", {"count": 1}),
                             ("snapshot", {"audit.integrity_blocks": {"count": 0}})):
            with self.assertRaises(ValueError):
                runner.migration_preserved(before, {**after, field: value})

    def test_review_rejects_bad_source_before_reading_private_configuration(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            with patch.object(runner, "ROOT", root), patch.object(runner, "evidence", side_effect=ValueError("bad")), \
                 patch.object(runner, "load_config") as config, patch.object(sys, "argv", ["runner", "--stage", "review", "--tag", "r"]):
                self.assertEqual(runner.main(), 1)
                config.assert_not_called()
            record = json.loads((root / "docs/slice-06-4-user-live-r.json").read_bytes())
            self.assertFalse(record["passed"])
            self.assertFalse(record["migrationExecuted"])

    def test_review_with_valid_evidence_never_opens_database(self):
        pre = json.loads((ROOT / runner.PREFLIGHT).read_bytes())
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            def fake_review(files, *_):
                for path in files:
                    path.write_text('{}')
            with patch.object(runner, "ROOT", root), patch.object(runner, "evidence", return_value=(pre, {}, {}, {"o"}, {"o", "p"})), \
                 patch.object(runner, "offline_review", side_effect=fake_review), patch.object(runner, "load_config") as config, \
                 patch.object(sys, "argv", ["runner", "--stage", "review", "--tag", "r"]):
                self.assertEqual(runner.main(), 0)
                config.assert_not_called()
            record = json.loads((root / "docs/slice-06-4-user-live-r.json").read_bytes())
            self.assertTrue(record["passed"])
            self.assertFalse(record["databaseConnected"])
            self.assertTrue(record["snapshotsReused"])

    def test_test_report_rejects_missing_or_skipped_identifiers(self):
        valid = {"discoveredTestIds": ["a", "b"], "sources": {}, "stage": "integrity", "testsRun": 2,
                 "testsPassed": 2, "postgresqlTestsExecuted": True, "exitCode": 0, "failures": [], "errors": [], "skipped": []}
        runner.validate_test_report(valid, "integrity", {}, {"a", "b"})
        for changed in ({**valid, "discoveredTestIds": ["a", "a"]}, {**valid, "skipped": ["b"]},
                        {**valid, "postgresqlTestsExecuted": False}):
            with self.assertRaises(ValueError):
                runner.validate_test_report(changed, "integrity", {}, {"a", "b"})

    def test_migration_precommit_failure_attempts_membership_cleanup(self):
        from unittest.mock import MagicMock
        from sqlalchemy.engine import make_url
        pre = json.loads((ROOT / runner.PREFLIGHT).read_bytes())["after"]
        before = copy.deepcopy(pre)
        security = copy.deepcopy(pre["security"])
        security["projection"]["memberships"].append(
            ["eaag_s06_audit_delivery", "eaag_s02_migrator", False, False, True]
        )
        c, admin, engine, admin_c = (MagicMock() for _ in range(4))
        engine.begin.return_value.__enter__.return_value = c
        admin.begin.return_value.__enter__.return_value = admin_c
        admin_c.execute.return_value.scalar_one.return_value = False
        c.execute.return_value.one.return_value = tuple(before["sequence"])
        report = {}
        with TemporaryDirectory() as tmp:
            state = Path(tmp)
            (state / "admin-password").write_text("synthetic-fixture-only")
            with (patch.object(runner, "STATE", state), patch.object(runner, "TestDatabase") as config,
                  patch.object(runner, "create_engine", return_value=admin),
                  patch.object(runner, "verify_admin"), patch.object(runner, "local_settings"),
                  patch.object(runner, "security_projection", return_value=security),
                  patch.object(runner, "revision", return_value=runner.PREVIOUS),
                  patch.object(runner, "snapshot", return_value=before["snapshot"]),
                  patch.object(runner, "seed_projection", return_value=before["expectedIntegritySeed"]),
                  patch.object(runner, "upgrade", side_effect=ValueError("synthetic-precommit-fault")) as upgrade):
                config.return_value.parsed.return_value = make_url(
                    "postgresql+psycopg://eaag_s02_migrator@127.0.0.1:55432/eaag_slice02_test"
                )
                with self.assertRaisesRegex(ValueError, "synthetic-precommit-fault"):
                    runner.apply_migration({"migrator": "synthetic"}, engine, before, report)
                upgrade.assert_called_once_with(c)
        statements = [str(call.args[0]) for call in admin_c.execute.call_args_list]
        self.assertTrue(any(x.startswith("GRANT eaag_s06_audit_delivery") for x in statements))
        self.assertTrue(any(x.startswith("REVOKE eaag_s06_audit_delivery") for x in statements))
        self.assertIs(report["temporaryMembershipCleanupRequired"], False)
        self.assertEqual(report["migrationCommitOutcome"], "not-confirmed")
        self.assertIsNone(report["migrationExecuted"])
        admin.dispose.assert_called_once()
