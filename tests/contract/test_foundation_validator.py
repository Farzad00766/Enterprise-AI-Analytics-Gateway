"""Tests of foundation-check tooling, not production analytical behavior."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("foundation_validator", ROOT / "scripts/validate_foundation.py")
assert SPEC is not None and SPEC.loader is not None
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)


class FoundationValidatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.original_root = validator.ROOT
        self.temp = tempfile.TemporaryDirectory()
        validator.ROOT = Path(self.temp.name).resolve()
        validator.ERRORS.clear()
        validator.COUNTS.clear()

    def tearDown(self) -> None:
        validator.ROOT = self.original_root
        validator.ERRORS.clear()
        validator.COUNTS.clear()
        self.temp.cleanup()

    def page(self, name: str, text: str) -> Path:
        path = validator.ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def archive_contract(self, snapshots=None, manifests=None) -> Path:
        contract = {
            "schemaVersion": "eaag-historical-archive-integrity-v1",
            "snapshots": snapshots or [],
            "historicalManifests": manifests or [],
        }
        return self.page(
            "docs/historical-archive-integrity.json",
            json.dumps(contract, indent=2) + "\n",
        )

    def snapshot_manifest_entry(self, relative: str, duplicates=None) -> dict:
        path = validator.ROOT / relative
        return {
            "path": relative,
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "duplicateProperties": duplicates or [],
        }

    def test_archived_snapshot_uses_integrity_not_live_links(self) -> None:
        snapshot = self.page(
            "docs/source-snapshots/iam-example/docs/history.md",
            "[Historical link outside archive](../../../absent.md)\n",
        )
        active = self.page("active.md", "[Broken](absent.md)\n")
        self.archive_contract([{
            "root": "docs/source-snapshots/iam-example",
            "files": [self.snapshot_manifest_entry(
                "docs/source-snapshots/iam-example/docs/history.md"
            )],
        }])
        archived = validator.validate_historical_archives()
        self.assertEqual(validator.ERRORS, [])
        self.assertEqual(archived, {"docs/source-snapshots/iam-example/docs/history.md"})
        active_files = [
            path for path in (active, snapshot)
            if path.relative_to(validator.ROOT).as_posix() not in archived
        ]
        validator.validate_links(active_files)
        self.assertEqual(validator.ERRORS, ["Broken link: active.md -> absent.md"])
        self.assertEqual(validator.COUNTS["historicalSnapshotFilesVerified"], 1)

    def test_archived_snapshot_tamper_and_extra_file_rejected(self) -> None:
        archived = self.page("docs/source-snapshots/iam-example/doc.md", "original\n")
        self.archive_contract([{
            "root": "docs/source-snapshots/iam-example",
            "files": [self.snapshot_manifest_entry(
                "docs/source-snapshots/iam-example/doc.md"
            )],
        }])
        self.page("docs/source-snapshots/iam-example/extra.md", "unregistered\n")
        archived.write_text("tampered\n", encoding="utf-8")
        validator.validate_historical_archives()
        self.assertTrue(any("integrity mismatch" in error for error in validator.ERRORS))
        self.assertTrue(any("Unregistered historical snapshot file" in error for error in validator.ERRORS))

    def test_missing_archive_contract_never_grants_exception(self) -> None:
        archived = validator.validate_historical_archives()
        self.assertEqual(archived, set())
        self.assertTrue(any("Missing historical archive integrity contract" in error for error in validator.ERRORS))

    def test_declared_historical_duplicate_json_requires_equal_primitive_values(self) -> None:
        relative = "docs/acc01-iam-p01-h05-source-delta.json"
        self.page(
            relative,
            '{"totalTaskPaths": 65, "runtimeValidationExecuted": false, '
            '"runtimeValidationExecuted": false, "productionAllowed": false}\n',
        )
        self.archive_contract(manifests=[self.snapshot_manifest_entry(
            relative, duplicates=["runtimeValidationExecuted"]
        )])
        value = validator.validate_historical_archives()
        self.assertEqual(value, set())
        self.assertEqual(validator.ERRORS, [])

        self.page(
            relative,
            '{"runtimeValidationExecuted": false, '
            '"runtimeValidationExecuted": true, "productionAllowed": false}\n',
        )
        self.archive_contract(manifests=[self.snapshot_manifest_entry(
            relative, duplicates=["runtimeValidationExecuted"]
        )])
        validator.validate_historical_archives()
        self.assertTrue(any("Conflicting duplicate JSON property" in error for error in validator.ERRORS))

        validator.ERRORS.clear()
        self.page(
            relative,
            '{"runtimeValidationExecuted": false, "productionAllowed": false, '
            '"productionAllowed": false}\n',
        )
        self.archive_contract(manifests=[self.snapshot_manifest_entry(
            relative, duplicates=["runtimeValidationExecuted"]
        )])
        validator.validate_historical_archives()
        self.assertTrue(any("Undeclared duplicate JSON property" in error for error in validator.ERRORS))

    def test_hardening_duplicate_allowlist_remains_strict_outside_contract(self) -> None:
        spec = importlib.util.spec_from_file_location(
            "hardening_checks_duplicate", self.original_root / "scripts/validate_hardening.py"
        )
        assert spec is not None and spec.loader is not None
        checks = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checks)
        with self.assertRaises(ValueError):
            checks.parse_historical_json('{"a": false, "a": false}', set())
        with self.assertRaises(ValueError):
            checks.parse_historical_json('{"a": false, "a": true}', {"a"})
        self.assertEqual(
            checks.parse_historical_json('{"a": false, "a": false}', {"a"})["a"], False
        )

    def test_valid_relative_link_and_fragment(self) -> None:
        source = self.page("source.md", "[Target](nested/target.md#initial-node-registry-contract)")
        self.page("nested/target.md", "## Initial node registry contract\n")
        validator.validate_links([source])
        self.assertEqual(validator.ERRORS, [])

    def test_missing_target_rejected(self) -> None:
        source = self.page("source.md", "[Missing](missing.md)")
        validator.validate_links([source])
        self.assertTrue(any("Broken link" in e for e in validator.ERRORS))

    def test_missing_fragment_rejected(self) -> None:
        source = self.page("source.md", "[Target](target.md#absent)")
        self.page("target.md", "# Existing\n")
        validator.validate_links([source])
        self.assertTrue(any("Missing fragment" in e for e in validator.ERRORS))

    def test_path_escape_rejected(self) -> None:
        source = self.page("source.md", "[Escape](../outside.md)")
        validator.validate_links([source])
        self.assertTrue(any("Escaping link" in e for e in validator.ERRORS))

    def test_missing_local_schema_pointer_rejected(self) -> None:
        schema = self.page("schemas/example.schema.json", '{"$defs": {}}')
        validator.walk_refs({"$ref": "#/$defs/absent"}, schema)
        self.assertTrue(any("Missing schema pointer" in e for e in validator.ERRORS))

    def test_remote_schema_reference_rejected_without_fetch(self) -> None:
        schema = self.page("schemas/example.schema.json", "{}")
        validator.walk_refs({"$ref": "https://example.invalid/schema"}, schema)
        self.assertTrue(any("External schema fetch prohibited" in e for e in validator.ERRORS))

    def test_source_mutations_do_not_change_original_fixture(self) -> None:
        fixture = {"spec": {"readOnly": True, "tlsRequired": True, "port": 5432}}
        mutations = validator.security_shape_mutations("connector-configuration.schema.json", fixture)
        self.assertEqual(len(mutations), 4)
        self.assertEqual(fixture, {"spec": {"readOnly": True, "tlsRequired": True, "port": 5432}})
        self.assertFalse(mutations[0]["spec"]["readOnly"])


if __name__ == "__main__":
    unittest.main()
