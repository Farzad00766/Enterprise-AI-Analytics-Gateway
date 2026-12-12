"""Offline proof of the frozen functions projection mismatch; no database imports."""

import ast
import hashlib
import json
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = "090126ab8d50435c8f8973226229e612624b7d42fb966a847cdceb9813cad2d2"
ACTUAL = "b189d368a0a730905d6e4bbe68ff36f4a0a1aca9678076ad0497ec6c4f8270a8"
DIAGNOSTIC = "a36664b41beb457dec39c2400ad02a2f9a6db4608bb91f866cbe0648266f647c"
COORDINATION = "eaag_s041_coordination=X/eaag_s02_migrator"
IDENTITY = "eaag_s041_identity_cap=X/eaag_s02_migrator"


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


class FunctionCatalogProofTests(unittest.TestCase):
    def test_exact_frozen_hash_is_reproduced_by_one_acl_order_change(self):
        evidence = ROOT / "docs/slice-07-2-6-target-diagnostic-owner01.json"
        self.assertEqual(hashlib.sha256(evidence.read_bytes()).hexdigest(), DIAGNOSTIC)
        frozen = json.loads(evidence.read_bytes())
        self.assertEqual(
            frozen["catalogSectionMismatches"],
            [
                {
                    "section": "functions",
                    "expectedSha256": EXPECTED,
                    "actualSha256": ACTUAL,
                }
            ],
        )
        expected = json.loads((ROOT / "docs/slice-06-4-user-live-ver03.json").read_bytes())[
            "after"
        ]["security"]["projection"]["functions"]
        self.assertEqual(digest(expected), EXPECTED)
        reconstructed = deepcopy(expected)
        row = next(
            r
            for r in reconstructed
            if r[:3]
            == [
                "organization",
                "valid_identifier",
                "value text",
            ]
        )
        self.assertEqual(row[7].count(COORDINATION + "," + IDENTITY), 1)
        before = row[7]
        row[7] = before.replace(COORDINATION + "," + IDENTITY, IDENTITY + "," + COORDINATION)
        self.assertEqual(digest(reconstructed), ACTUAL)
        # Compare complete ACL entries, including grantee, grant option and grantor.
        self.assertEqual(Counter(before[1:-1].split(",")), Counter(row[7][1:-1].split(",")))
        differences = [
            (r[:3], index)
            for r, s in zip(expected, reconstructed, strict=True)
            for index in range(len(r))
            if r[index] != s[index]
        ]
        self.assertEqual(differences, [(["organization", "valid_identifier", "value text"], 7)])

    def test_fresh_migration_order_explains_acl_order(self):
        tree = ast.parse((ROOT / "scripts/run_slice0726_target.py").read_bytes())
        migration = next(
            n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "migrations"
        )
        calls = [
            (n.func.id, n.args[1].value)
            for n in ast.walk(migration)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id in {"upgrade", "support"}
            and len(n.args) == 2
            and isinstance(n.args[1], ast.Constant)
        ]
        self.assertLess(calls.index(("upgrade", "s041_003")), calls.index(("support", "041")))
        repair = ast.parse(
            (
                ROOT
                / (
                    "infrastructure/database/migrations/versions/s041_003_identifier_check_privilege.py"
                )
            ).read_bytes()
        )
        strings = [
            n.value
            for n in ast.walk(repair)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
        ]
        self.assertIn(
            "GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) "
            "TO eaag_s041_identity_cap",
            strings,
        )
        support = (ROOT / "infrastructure/database/testing/s0726_support_041.sql").read_text()
        self.assertIn(
            "GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) "
            "TO eaag_s041_coordination;",
            support,
        )

    def test_reviewed_sources_and_historical_functions_are_unchanged(self):
        manifest_path = ROOT / "docs/slice-07-2-6-source-review-manifest.json"
        self.assertEqual(
            hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            "91a50e16001eb48ffeb1d965543cd1da3946b737b1777ab1d8c09eab9b8a4f87",
        )
        manifest = json.loads(manifest_path.read_bytes())
        for name, fingerprint in manifest["reviewPackageFiles"].items():
            with self.subTest(path=name):
                self.assertEqual(
                    hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), fingerprint
                )


if __name__ == "__main__":
    unittest.main()
