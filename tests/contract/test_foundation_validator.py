"""Tests of foundation-check tooling, not production analytical behavior."""
from __future__ import annotations

import importlib.util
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

    def tearDown(self) -> None:
        validator.ROOT = self.original_root
        validator.ERRORS.clear()
        self.temp.cleanup()

    def page(self, name: str, text: str) -> Path:
        path = validator.ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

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
