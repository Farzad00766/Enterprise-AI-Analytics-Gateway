"""Synthetic evidence fixtures test the Patch 1 binding; never fabricate live evidence."""

import hashlib
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import run_slice064_offline as runner  # noqa: E402


class AuditIntegrityPriorEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        (self.root / "docs").mkdir()
        self.enterContext(patch.object(runner, "ROOT", self.root))
        self.sources = {"synthetic.py": "a" * 64}
        bound = hashlib.sha256(json.dumps(
            self.sources, sort_keys=True, separators=(",", ":")
        ).encode()).hexdigest()
        self.enterContext(patch.object(runner, "PATCH1_SOURCE_SHA256", bound))
        off_ids = [f"offline-{i}" for i in range(535)]
        all_ids = off_ids + [f"postgresql-{i}" for i in range(186)]
        common = {"passed": True, "exitCode": 0, "postgresqlTestsExecuted": False,
                  "sources": self.sources}
        self.values = {
            "offline": {**common, "discoveredTestIds": off_ids, "testsRun": 535,
                        "testsPassed": 535, "failures": [], "errors": [], "skipped": [],
                        "historicalIdentifiersPreserved": True, "missingHistoricalIds": []},
            "discovery": {**common, "discoveredTestIds": all_ids, "testsRun": 0,
                          "historicalIdentifiersPreserved": True, "missingHistoricalIds": []},
            "foundation": {**common, "foundationExitCode": 0, "foundation": {
                "passed": True, "errors": [], "warnings": [],
                "command": "python scripts/validate_foundation.py --require-jsonschema --require-openapi",
            }},
        }
        for stage in self.values:
            self.write(stage)

    def write(self, stage):
        tag = runner.PRIOR_STAGES[stage]
        path = self.root / f"docs/slice-06-4-user-{stage}-{tag}.json"
        path.write_text(json.dumps({**self.values[stage], "stage": stage, "tag": tag}))

    def test_exact_prior_population_and_source_binding(self):
        offline, all_ids, artifacts = runner.prior_partial()
        self.assertEqual((len(offline), len(all_ids), len(artifacts)), (535, 721, 3))
        self.assertTrue(offline <= all_ids)

    def test_prior_source_mismatch_fails_closed(self):
        self.values["discovery"]["sources"] = {"synthetic.py": "b" * 64}
        self.write("discovery")
        with self.assertRaisesRegex(ValueError, "source-mismatch"):
            runner.prior_partial()

    def test_failed_prior_execution_cannot_be_reused(self):
        self.values["offline"]["errors"] = ["synthetic-error"]
        self.write("offline")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            runner.prior_partial()

    def test_duplicate_prior_ids_are_not_accepted(self):
        ids = self.values["discovery"]["discoveredTestIds"]
        ids[-1] = ids[0]
        self.write("discovery")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            runner.prior_partial()

    def test_new_postgresql_execution_cannot_be_claimed_by_prior_offline_stage(self):
        self.values["offline"]["postgresqlTestsExecuted"] = True
        self.write("offline")
        with self.assertRaisesRegex(ValueError, "source-mismatch"):
            runner.prior_partial()
