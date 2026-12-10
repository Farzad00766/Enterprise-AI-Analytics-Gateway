"""Offline tests for AUD-VALIDATION-003, without a database or private configuration."""

import json
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import audit_lease_recovery as recovery  # noqa: E402
import audit_lease_validation as harness  # noqa: E402
from audit_lease_evidence import decode_json, publish_bytes, publish_json, reserve  # noqa: E402
from validate_hardening import validate_hardening  # noqa: E402


def scan_json(root):
    errors = []
    try:
        validate_hardening(root, errors.append, [], {}, True)
    except FileNotFoundError as error:
        # The actual JSON scan precedes contract-specific reads absent in the synthetic repo.
        if Path(error.filename) != root / "schemas/platform/foundation.schema.json":
            raise
    return errors


class EvidencePublicationTests(unittest.TestCase):
    def setUp(self):
        scratch = self.enterContext(TemporaryDirectory())
        self.root = Path(scratch)
        (self.root / "docs").mkdir()
        self.final = self.root / "docs/slice-06-3-user-synthetic.json"

    def test_original_reservation_exposes_empty_report_to_foundation(self):
        with self.final.open("x", encoding="utf-8") as report:
            self.assertEqual(self.final.read_bytes(), b"")
            self.assertEqual(
                scan_json(self.root),
                [
                    f"Invalid JSON: {self.final.relative_to(self.root)}: "
                    "Expecting value: line 1 column 1 (char 0)"
                ],
            )
            report.write('{"passed": false}')
        self.assertEqual(scan_json(self.root), [])
        self.assertIs(decode_json(self.final.read_bytes())["passed"], False)

    def test_unpublished_reservation_is_invisible_to_foundation(self):
        with reserve(self.final):
            self.assertTrue(self.final.with_suffix(".reserved").is_dir())
            self.assertFalse(self.final.exists())
            self.assertEqual(scan_json(self.root), [])
            publish_json(self.final, {"passed": True, "message": "complete"})
            self.assertEqual(
                decode_json(self.final.read_bytes()), {"passed": True, "message": "complete"}
            )
        self.assertEqual(scan_json(self.root), [])

    def test_existing_evidence_is_never_replaced(self):
        publish_json(self.final, {"passed": False})
        original = self.final.read_bytes()
        with self.assertRaises(FileExistsError):
            with reserve(self.final):
                self.fail("Existing evidence was reserved")
        # Also exercise a conflicting final path after reservation has already succeeded.
        with self.assertRaises(FileExistsError):
            publish_json(self.final, {"passed": True})
        self.assertEqual(self.final.read_bytes(), original)

    def test_duplicate_reservation_is_rejected(self):
        with reserve(self.final):
            with self.assertRaises(FileExistsError), reserve(self.final):
                self.fail("Duplicate reservation succeeded")

    def test_concurrent_reservations_grant_only_one_owner(self):
        start = Barrier(2, timeout=5)
        release = Barrier(2, timeout=5)

        def claim():
            start.wait()
            try:
                with reserve(self.final):
                    release.wait()
                    publish_json(self.final, {"owned": True})
                    return True
            except FileExistsError:
                release.wait()
                return False

        with ThreadPoolExecutor(2) as pool:
            claims = [pool.submit(claim) for _ in range(2)]
            self.assertCountEqual([claim.result(10) for claim in claims], [False, True])

    def test_interruption_retains_reservation_without_incomplete_json(self):
        with self.assertRaises(KeyboardInterrupt), reserve(self.final):
            raise KeyboardInterrupt
        self.assertFalse(self.final.exists())
        self.assertEqual(scan_json(self.root), [])
        with self.assertRaises(FileExistsError), reserve(self.final):
            self.fail("Interrupted tag was reused")

    def test_interrupted_publication_never_creates_final_json(self):
        with patch("audit_lease_evidence._publish_candidate", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt), reserve(self.final):
                publish_json(self.final, {"passed": True})
        self.assertFalse(self.final.exists())
        self.assertEqual(scan_json(self.root), [])

    def test_malformed_evidence_never_publishes(self):
        for data in (b"", b'{"a":', b'{"a":1,"a":2}', b'{"a":NaN}', b"[]"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                publish_bytes(self.final, data)
        self.assertFalse(self.final.exists())

    def test_combined_success_publishes_complete_report_after_clean_scan(self):
        self.run_synthetic_combined(foundation_ok=True)

    def test_failed_foundation_retains_truthful_failure_and_raw_success(self):
        self.run_synthetic_combined(foundation_ok=False)

    def run_synthetic_combined(self, *, foundation_ok):
        raw = self.final.with_name(self.final.stem + "-tests.json")
        foundation = self.final.with_name(self.final.stem + "-foundation.json")
        scans = []

        def child(args, **_kwargs):
            target = self.root / args[-1]
            if "scripts/validate_foundation.py" in args:
                self.assertEqual(target.suffix, ".tmp")
                target.write_bytes(b'{"unfinished":')
                scans.append((self.final.exists(), foundation.exists(), scan_json(self.root)))
                target.write_text(json.dumps(clean_foundation(foundation_ok)), encoding="utf-8")
                return SimpleNamespace(returncode=int(not foundation_ok))
            self.assertEqual(target, raw)
            publish_json(
                target,
                {
                    "sources": {},
                    "postgresqlTestsExecuted": True,
                    "exitCode": 0,
                    "testsRun": 1,
                    "testsPassed": 1,
                    "failures": [],
                    "errors": [],
                    "skipped": [],
                },
            )
            return SimpleNamespace(returncode=0)

        argv = [
            "sandbox",
            "--stage",
            "combined",
            "--tag",
            "synthetic",
            "--reviewed",
            "synthetic-pg",
            "--authorize-fixtures",
        ]
        with (
            patch.object(harness, "ROOT", self.root),
            patch.object(harness, "fingerprints", return_value={}),
            patch.object(harness, "reviewed", return_value={}),
            patch.object(harness.subprocess, "run", side_effect=child),
            patch.object(sys, "argv", argv),
            patch("builtins.print"),
        ):
            self.assertEqual(harness.main(), int(not foundation_ok))
        self.assertEqual(scans, [(False, False, [])])
        self.assertEqual(scan_json(self.root), [])
        self.assertIs(decode_json(self.final.read_bytes())["passed"], foundation_ok)
        self.assertIs(decode_json(foundation.read_bytes())["passed"], foundation_ok)
        self.assertEqual(decode_json(raw.read_bytes())["exitCode"], 0)


def clean_foundation(passed=True):
    return {
        "command": recovery.FOUNDATION_COMMAND,
        "passed": passed,
        "errors": [] if passed else ["synthetic failure"],
        "warnings": [],
        "counts": {"positiveExamplesValidated": 1, "openapiOperations": 1, "jsonFilesParsed": 1},
    }


class EvidenceRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        (self.root / "docs").mkdir()
        self.docs = self.root / "docs"
        for name in recovery.HISTORICAL:
            (self.docs / name).write_bytes((ROOT / "docs" / name).read_bytes())
        # These tests model the closed Slice 06.3 recovery source state, not the
        # later Slice 06.4 checkout. The real recovery gate must still reject any
        # new product source. Pin the reviewed historical fixture, never relax it.
        closeout = (ROOT / "docs/slice-06-3-closeout-evidence.json").read_bytes()
        self.assertEqual(
            recovery.digest(closeout),
            "d5b27fc116f59dce847783c1424162a352529c118c191476aeffd75f37b9959c",
        )
        self.current = decode_json(closeout)["sourceBindings"]["remediated"]
        # All file/evidence mutation stays inside scratch. Product inventory is verified separately.
        self.enterContext(patch.object(recovery, "verify_product_metadata"))

    def history(self):
        return recovery.historical_execution(self.root, "pg01", self.current)

    def mutate(self, name, change, *, rebind=True):
        evidence = self.docs / name
        value = decode_json(evidence.read_bytes())
        change(value)
        evidence.write_bytes(json.dumps(value).encode())
        if rebind:
            # Exercise semantic guards in isolation from the production hash pin.
            self.enterContext(
                patch.dict(recovery.HISTORICAL, {name: recovery.digest(evidence.read_bytes())})
            )

    def test_historical_review_accepts_the_bound_populations(self):
        history, offline, pg = self.history()
        self.assertEqual((len(offline), len(pg)), (489, 180))
        self.assertEqual(history["reviewedPostgresqlTag"], "pg01")
        self.assertEqual(history["reusedTests"]["historicalIds"], 624)

    def test_modified_historical_raw_test_bytes_are_rejected(self):
        self.mutate("slice-06-3-user-all01-tests.json", lambda _: None, rebind=False)
        with self.assertRaisesRegex(ValueError, "historical-evidence-digest-mismatch"):
            self.history()

    def test_missing_historical_identifier_is_rejected_even_with_same_count(self):
        name = "slice-06-3-user-all01-tests.json"
        historical = decode_json((self.docs / "slice-06-2-user-all01.json").read_bytes())

        def replace_id(value):
            ids = value["discoveredTestIds"]
            ids[ids.index(historical["discoveredTestIds"][0])] = "synthetic.replacement"

        self.mutate(name, replace_id)
        with self.assertRaisesRegex(ValueError, "historical-test-population-mismatch"):
            self.history()

    def test_unsuccessful_test_result_is_rejected(self):
        self.mutate("slice-06-3-user-all01-tests.json", lambda report: report.update(exitCode=1))
        with self.assertRaisesRegex(ValueError, "unsuccessful-or-incomplete-test-evidence"):
            self.history()

    def test_unrelated_product_source_change_is_rejected(self):
        self.current["packages/persistence/src/eaag_persistence/audit.py"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "source-differences-outside-approved-remediation"):
            self.history()

    def test_advanced_source_state_cannot_reuse_closed_slice063_evidence(self):
        self.current = harness.fingerprints()
        with self.assertRaisesRegex(ValueError, "source-differences-outside-approved-remediation"):
            self.history()

    def test_unsupported_foundation_failure_is_rejected(self):
        self.mutate(
            "slice-06-3-user-all01-foundation.json",
            lambda report: report.update(errors=["other Foundation error"]),
        )
        with self.assertRaisesRegex(ValueError, "unsupported-historical-foundation-failure"):
            self.history()

    def downstream_record(self):
        history, historical_offline, pg = self.history()
        output = self.docs / "slice-06-3-user-synthetic.json"
        discovery, offline, foundation = recovery.recovery_outputs(output)
        offline_ids = historical_offline | {"test_audit_lease_evidence.Tests.test_synthetic"}
        publish_json(
            discovery,
            {
                "command": "scripts/run_slice063_tests.py --suite all --discover-only --output "
                + discovery.relative_to(self.root).as_posix(),
                "discoveredTestIds": sorted(offline_ids | pg),
                "scope": "discovery only",
                "postgresqlTestsExecuted": False,
                "testsRun": 0,
                "exitCode": 0,
            },
        )
        publish_json(
            offline,
            {
                "command": "scripts/run_slice063_tests.py --suite offline --output "
                + offline.relative_to(self.root).as_posix(),
                "discoveredTestIds": sorted(offline_ids),
                "postgresqlTestsExecuted": False,
                "testsRun": 490,
                "testsPassed": 490,
                "exitCode": 0,
                "failures": [],
                "errors": [],
                "skipped": [],
            },
        )
        publish_json(foundation, clean_foundation())
        result = {
            "tag": "synthetic",
            "stage": recovery.RECOVERY_STAGE,
            "passed": True,
            "outcome": recovery.RECOVERY_OUTCOME,
            "postgresqlTestsExecuted": False,
            "sources": self.current,
            "historicalExecution": history,
            "newValidation": recovery.new_execution(self.root, output, historical_offline, pg),
        }
        self.enterContext(patch.object(harness, "ROOT", self.root))
        self.enterContext(patch.object(harness, "fingerprints", return_value=self.current))
        return output, result

    def test_downstream_accepts_complete_recovery_only_for_capture_after(self):
        output, result = self.downstream_record()
        publish_json(output, result)
        self.assertEqual(harness.reviewed("synthetic", "capture-after"), result)
        with self.assertRaisesRegex(ValueError, "preceding-evidence-or-source-mismatch"):
            harness.reviewed("synthetic", "combined")

    def test_recovery_cannot_claim_new_postgresql_execution(self):
        output, result = self.downstream_record()
        publish_json(output, dict(result, postgresqlTestsExecuted=True))
        with self.assertRaisesRegex(ValueError, "incomplete-or-inconsistent-recovery-evidence"):
            harness.reviewed("synthetic", "capture-after")

    def test_downstream_rejects_missing_foundation(self):
        output, result = self.downstream_record()
        publish_json(output, result)
        recovery.recovery_outputs(output)[2].unlink()
        with self.assertRaises(FileNotFoundError):
            harness.reviewed("synthetic", "capture-after")

    def test_downstream_rejects_replaced_foundation_even_when_it_parses_and_passes(self):
        output, result = self.downstream_record()
        publish_json(output, result)
        foundation = recovery.recovery_outputs(output)[2]
        foundation.write_text(json.dumps(clean_foundation()), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "incomplete-or-inconsistent-recovery-evidence"):
            harness.reviewed("synthetic", "capture-after")

    def test_recovery_orchestration_only_runs_offline_checks(self):
        output = self.docs / "slice-06-3-user-synthetic.json"
        result = {"postgresqlTestsExecuted": False}
        with (
            patch.object(harness, "ROOT", self.root),
            patch.object(harness, "fingerprints", return_value=self.current),
            patch.object(
                harness.subprocess, "run", return_value=SimpleNamespace(returncode=0)
            ) as run,
            patch.object(harness, "run_foundation") as foundation,
            patch.object(harness, "new_execution", return_value={"foundationPassed": True}),
        ):
            harness.recover_combined(output, "synthetic", "pg01", self.current, result)
        discovery, offline, foundation_output = recovery.recovery_outputs(output)
        self.assertEqual(
            [call.args[0][2:] for call in run.call_args_list],
            [
                [
                    "scripts/run_slice063_tests.py",
                    "--suite",
                    "all",
                    "--discover-only",
                    "--output",
                    str(discovery.relative_to(self.root)),
                ],
                [
                    "scripts/run_slice063_tests.py",
                    "--suite",
                    "offline",
                    "--output",
                    str(offline.relative_to(self.root)),
                ],
            ],
        )
        foundation.assert_called_once_with(foundation_output)
        self.assertIs(result["postgresqlTestsExecuted"], False)
        self.assertEqual(result["historicalExecution"]["reusedTests"]["postgresql"], 180)
        self.assertEqual(result["outcome"], recovery.RECOVERY_OUTCOME)
