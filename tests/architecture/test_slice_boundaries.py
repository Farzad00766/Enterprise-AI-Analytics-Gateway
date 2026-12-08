"""Actual-source AST graph plus import smoke tests; not a runtime security sandbox."""

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

from eaag_control_plane.isolated import compose_isolated
from eaag_domain.errors import AuthorizationDenied

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "slice_boundary_checker", ROOT / "scripts/check_import_boundaries.py"
)
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


class ImportBoundaryTests(unittest.TestCase):
    def test_actual_graph_has_no_forbidden_edges_or_cycles(self):
        graph, failures = CHECKER.inspect_graph()
        self.assertGreater(len(graph), 0)
        self.assertEqual(failures, [])
        self.assertFalse(CHECKER.cycle_in(graph))

    def test_prohibited_domain_imports_detected(self):
        for module in (
            "fastapi",
            "sqlalchemy",
            "celery",
            "mcp",
            "openai",
            "duckdb",
            "polars",
            "ibis",
            "eaag_application",
            "eaag_control_plane",
            "oracle_ai",
            "socket",
            "subprocess",
        ):
            with self.subTest(module=module):
                imports = CHECKER.imported_modules(
                    f"import {module}", "eaag_domain.organizations.test"
                )
                self.assertTrue(CHECKER.violations("eaag_domain.organizations.test", imports))

    def test_application_cannot_import_host(self):
        self.assertTrue(
            CHECKER.violations("eaag_application.organizations.test", {"eaag_control_plane"})
        )

    def test_foreign_context_internals_detected(self):
        self.assertTrue(
            CHECKER.violations(
                "eaag_domain.organizations.test", {"eaag_domain.semantic.internal.repository"}
            )
        )
        self.assertTrue(
            CHECKER.violations(
                "eaag_application.organizations.test",
                {"eaag_application.identity.internal.repository"},
            )
        )

    def test_relative_imports_are_resolved(self):
        imports = CHECKER.imported_modules(
            "from .model import Organization", "eaag_domain.organizations.ports"
        )
        self.assertIn("eaag_domain.organizations.model", imports)
        self.assertEqual(CHECKER.violations("eaag_domain.organizations.ports", imports), [])

    def test_from_import_alias_cannot_hide_foreign_internal_module(self):
        module = "eaag_application.organizations.example"
        for source in (
            "from eaag_domain.semantic import repositories as hidden",
            "from eaag_domain.organizations import model as hidden",
            "from eaag_control_plane import isolated as hidden",
        ):
            with self.subTest(source=source):
                self.assertTrue(
                    CHECKER.violations(module, CHECKER.imported_modules(source, module))
                )

    def test_dynamic_execution_imports_detected(self):
        for code in (
            "__import__('sqlalchemy')",
            "from importlib import import_module as load",
            "eval('unsafe')",
        ):
            with self.subTest(code=code):
                self.assertTrue(
                    CHECKER.violations(
                        "eaag_domain.organizations.test",
                        CHECKER.imported_modules(code, "eaag_domain.organizations.test"),
                    )
                )

    def test_cycle_fixture_detected(self):
        self.assertTrue(CHECKER.cycle_in({"a": {"b"}, "b": {"a"}}))
        self.assertFalse(CHECKER.cycle_in({"a": {"b"}, "b": set()}))

    def test_fake_import_only_in_explicit_isolated_host(self):
        target = {"eaag_application.testing.security"}
        self.assertTrue(CHECKER.violations("eaag_control_plane.production", target))
        self.assertEqual(CHECKER.violations("eaag_control_plane.isolated", target), [])

    def test_all_implemented_modules_import_without_network_initialization(self):
        graph, _ = CHECKER.inspect_graph()
        code = (
            "import importlib,json,socket,sys; from unittest.mock import patch; "
            "guard=patch.object(socket,'socket',"
            "side_effect=AssertionError('No network on import')); "
            "guard.start(); [importlib.import_module(name) for name in json.loads(sys.argv[1])]; "
            "blocked={'fastapi','sqlalchemy','openai','mcp','duckdb','polars','oracle_ai'}; "
            "assert not blocked & set(sys.modules); "
            "guard.stop()"
        )
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-c",
                code,
                json.dumps(
                    [
                        name
                        for name in graph
                        if not name.startswith("eaag_persistence")
                        and name
                        not in {
                            "eaag_control_plane.postgresql_test",
                            "eaag_control_plane.identity_test",
                            "eaag_control_plane.access_test",
                            "eaag_control_plane.coordination_test",
                        }
                        and not name.startswith("eaag_identity_adapters")
                    ]
                ),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_production_and_implicit_modes_cannot_wire_fakes(self):
        from datetime import UTC, datetime

        for mode in ("production", "development", "", None):
            with self.subTest(mode=mode), self.assertRaises(AuthorizationDenied):
                compose_isolated(mode=mode, at=datetime(2026, 1, 1, tzinfo=UTC))


if __name__ == "__main__":
    unittest.main()
