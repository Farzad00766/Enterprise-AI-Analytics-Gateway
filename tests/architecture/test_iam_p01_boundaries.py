"""Source boundary regressions for the incomplete, uncomposed P01 application seam."""

import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class P01BoundaryTests(unittest.TestCase):
    def test_directory_has_no_host_persistence_provider_or_framework_imports(self):
        source = ROOT / "packages/application/src/eaag_application/identity/directory.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        allowed = {"dataclasses", "types", "typing", "eaag_domain"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertIn(alias.name.split(".")[0], allowed)
            elif isinstance(node, ast.ImportFrom):
                self.assertIn((node.module or "").split(".")[0], allowed)

    def test_principal_domain_stays_framework_independent(self):
        source = ROOT / "packages/domain/src/eaag_domain/identity/__init__.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        allowed = {"re", "dataclasses", "datetime", "enum", "typing", "eaag_domain"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertIn(alias.name.split(".")[0], allowed)
            elif isinstance(node, ast.ImportFrom):
                self.assertIn((node.module or "").split(".")[0], allowed)

    def test_management_orchestration_uses_no_persistence_or_host(self):
        source = ROOT / "packages/application/src/eaag_application/identity/management.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        allowed = {"hashlib", "json", "contextlib", "dataclasses", "typing", "eaag_domain", "eaag_application"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertIn(alias.name.split(".")[0], allowed)
            elif isinstance(node, ast.ImportFrom):
                self.assertIn((node.module or "").split(".")[0], allowed)
