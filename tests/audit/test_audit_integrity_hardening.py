"""Local evidence/inspection tests; actual SQL behavior awaits user PostgreSQL tests."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from audit_integrity_evidence import PATCH2_HASHES, load_patch2, require_reviewed_hardening  # noqa: E402
from audit_integrity_inspection import (  # noqa: E402
    INSERT_PREDICATE, SCOPE_PREDICATE, require_integrity_policies,
)
import run_slice064_preflight as preflight  # noqa: E402


def policies():
    return [
        ["audit", "integrity_blocks", "integrity_block_read", "PERMISSIVE",
         "{eaag_s06_audit_delivery}", "SELECT", SCOPE_PREDICATE, None],
        ["audit", "integrity_blocks", "integrity_block_insert", "PERMISSIVE",
         "{eaag_s06_audit_delivery}", "INSERT", None, INSERT_PREDICATE],
        ["audit", "integrity_blocks", "integrity_block_migrator_read", "PERMISSIVE",
         "{eaag_s02_migrator}", "SELECT", "true", None],
    ]


class AuditIntegrityHardeningTests(unittest.TestCase):
    def test_exact_policies_accepted(self):
        require_integrity_policies(policies())

    def test_read_policy_true_rejected(self):
        values = policies()
        values[0][6] = "true"
        with self.assertRaisesRegex(ValueError, "policy-expression"):
            require_integrity_policies(values)

    def test_insert_cross_scope_or_sequence_mutation_rejected(self):
        for original, altered in (
            ("integrity_blocks.organization_id", "e.organization_id"),
            ("integrity_blocks.event_sequence", "e.sequence"),
            (" AND ", " OR "),
            ("eaag.organization_id", "eaag.workspace_id"),
        ):
            values = policies()
            values[1][7] = values[1][7].replace(original, altered, 1)
            with self.subTest(original=original), self.assertRaisesRegex(ValueError, "policy-expression"):
                require_integrity_policies(values)

    def test_missing_extra_or_role_changed_policy_rejected(self):
        values = policies()
        for changed in (values[:2], values + [values[0]], [*values[:2], [*values[2][:4], "{public}", *values[2][5:]]]):
            with self.assertRaisesRegex(ValueError, "policy-expression"):
                require_integrity_policies(changed)

    def test_rejected_quarantine_precedes_latch_in_candidate_sql(self):
        sql = (ROOT / "infrastructure/database/migrations/versions/s064_001_audit_integrity.sql").read_text()
        body = sql.split("FUNCTION audit.transition(", 1)[1].split("$$;", 1)[0]
        guard = body.index("IF NOT ((locked.delivery_state='pending'")
        latch = body.index("PERFORM audit.integrity_block(")
        self.assertLess(body.index("FOR UPDATE OF o"), body.index("stamp := clock_timestamp()"))
        self.assertLess(body.index("stamp := clock_timestamp()"), guard)
        self.assertLess(guard, body.index("RETURN false;", guard))
        self.assertLess(body.index("RETURN false;", guard), latch)
        self.assertLess(latch, body.index("UPDATE audit.outbox SET delivery_state='quarantined'"))
        self.assertEqual(body.count("PERFORM audit.integrity_block("), 1)

    def test_original_patch2_bytes_and_population(self):
        off, all_ids, sources, prior = load_patch2(ROOT)
        self.assertEqual((len(off), len(all_ids), len(sources), len(prior)), (580, 776, 207, 4))
        self.assertTrue(off <= all_ids)

    def test_modified_historical_artifact_rejected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            for path in PATCH2_HASHES:
                (root / path).write_bytes((ROOT / path).read_bytes())
            victim = root / next(iter(PATCH2_HASHES))
            victim.write_bytes(victim.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "digest-mismatch"):
                load_patch2(root)

    def test_prior_execution_cannot_authorize_new_source(self):
        _, _, source_map, prior = load_patch2(ROOT)
        with self.assertRaisesRegex(ValueError, "source-binding-mismatch"):
            require_reviewed_hardening(ROOT, source_map, prior, {"offline": "off02", "discovery": "disc02", "foundation": "found02"})

    def test_preflight_validates_evidence_before_opening_database(self):
        with patch.object(preflight, "history"), patch.object(preflight, "sources", return_value={}), \
             patch.object(preflight, "prior_partial", return_value=(set(), set(), {})), \
             patch.object(preflight, "require_reviewed_hardening", side_effect=ValueError("rejected")), \
             patch.object(preflight, "preflight_state") as read:
            with self.assertRaisesRegex(ValueError, "rejected"):
                preflight.run({"offline": "off03", "discovery": "disc03", "foundation": "found03"})
            read.assert_not_called()

    def test_preflight_changed_readback_rejected(self):
        with patch.object(preflight, "history"), patch.object(preflight, "sources", return_value={}), \
             patch.object(preflight, "prior_partial", return_value=(set(), set(), {})), \
             patch.object(preflight, "require_reviewed_hardening", return_value={}), \
             patch.object(preflight, "preflight_state", side_effect=[{"sequence": [1, True]}, {"sequence": [2, True]}]):
            with self.assertRaisesRegex(ValueError, "state-changed"):
                preflight.run({"offline": "off03", "discovery": "disc03", "foundation": "found03"})

    def test_preflight_returns_matching_read_only_snapshots_and_bound_evidence(self):
        tags = {"offline": "off03", "discovery": "disc03", "foundation": "found03"}
        state = {"revision": "s063_001", "sequence": [6359, True]}
        with (
            patch.object(preflight, "history") as history,
            patch.object(preflight, "sources", return_value={"source": "hash"}),
            patch.object(preflight, "prior_partial", return_value=(set(), set(), {"prior": "hash"})),
            patch.object(preflight, "require_reviewed_hardening", return_value={"bound": "hash"}),
            patch.object(preflight, "preflight_state", return_value=state) as read,
        ):
            result = preflight.run(tags)
        self.assertEqual(read.call_count, 2)
        self.assertEqual(history.call_count, 2)
        self.assertEqual(result["before"], result["after"])
        self.assertEqual(result["reviewedEvidenceSha256"], {"bound": "hash"})

    def test_preflight_rechecks_prior_evidence_after_database_reads(self):
        tags = {"offline": "off03", "discovery": "disc03", "foundation": "found03"}
        with (
            patch.object(preflight, "history"),
            patch.object(preflight, "sources", return_value={}),
            patch.object(preflight, "prior_partial", side_effect=[(set(), set(), {"old": "hash"}), (set(), set(), {"old": "changed"})]),
            patch.object(preflight, "require_reviewed_hardening", return_value={}),
            patch.object(preflight, "preflight_state", return_value={}),
        ):
            with self.assertRaisesRegex(ValueError, "source-or-evidence-changed"):
                preflight.run(tags)

    def test_reviewed_hardening_binds_exact_fresh_population_and_companion(self):
        import hashlib
        import json

        _, _, historical_sources, prior = load_patch2(ROOT)
        binding = json.loads((ROOT / "docs/slice-06-4-hardening-source-bindings.json").read_text())
        off_ids = binding["testIdentifierSets"]["offline"]
        all_ids = binding["testIdentifierSets"]["all"]
        current = binding["sources"]
        self.assertNotEqual(current, historical_sources)
        tags = {"offline": "off03", "discovery": "disc03", "foundation": "found03"}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            for path in PATCH2_HASHES:
                (root / path).write_bytes((ROOT / path).read_bytes())
            (root / "docs/slice-06-4-hardening-source-bindings.json").write_text(json.dumps(binding))
            benchmark = root / "docs/slice-06-4-user-offline-off03-password-benchmark.json"
            benchmark.write_bytes(b'{"synthetic":true}')
            common = {"passed": True, "exitCode": 0, "postgresqlTestsExecuted": False,
                      "sources": current, "priorPartialEvidenceSha256": prior,
                      "priorBarrierEvidenceSha256": PATCH2_HASHES,
                      "historicalIdentifiersPreserved": True, "missingHistoricalIds": []}
            off = {**common, "stage": "offline", "tag": "off03", "discoveredTestIds": off_ids,
                   "testsRun": len(off_ids), "testsPassed": len(off_ids), "failures": [], "errors": [],
                   "skipped": [], "benchmarkSha256": hashlib.sha256(benchmark.read_bytes()).hexdigest()}
            disc = {**common, "stage": "discovery", "tag": "disc03", "discoveredTestIds": all_ids,
                    "testsRun": 0}
            foundation = {**common, "stage": "foundation", "tag": "found03", "foundationExitCode": 0,
                          "foundation": {"command": "python scripts/validate_foundation.py --require-jsonschema --require-openapi", "passed": True, "errors": [], "warnings": []}}
            paths = [root / f"docs/slice-06-4-user-{stage}-{tags[stage]}.json" for stage in tags]
            for path, report in zip(paths, (off, disc, foundation), strict=True):
                path.write_text(json.dumps(report))
            self.assertEqual(len(require_reviewed_hardening(root, current, prior, tags)), 12)
            off["discoveredTestIds"] = off_ids[:-1]
            off["testsRun"] -= 1
            off["testsPassed"] -= 1
            paths[0].write_text(json.dumps(off))
            with self.assertRaisesRegex(ValueError, "regression-incomplete"):
                require_reviewed_hardening(root, current, prior, tags)
            off["discoveredTestIds"] = off_ids
            off["testsRun"] = off["testsPassed"] = len(off_ids)
            paths[0].write_text(json.dumps(off))
            benchmark.write_bytes(b'{"changed":true}')
            with self.assertRaisesRegex(ValueError, "benchmark-digest-mismatch"):
                require_reviewed_hardening(root, current, prior, tags)
