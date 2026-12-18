"""Persistence edges extend, never reverse, the original core dependency graph."""

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "persistence_boundaries", ROOT / "scripts/check_import_boundaries.py"
)
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


class PersistenceBoundaries(unittest.TestCase):
    def test_core_forbids_all_persistence_frameworks(self):
        for layer in ("eaag_domain.organizations.example", "eaag_application.organizations.ports"):
            for target in ("eaag_persistence", "sqlalchemy", "psycopg", "alembic"):
                with self.subTest(layer=layer, target=target):
                    self.assertTrue(CHECKER.violations(layer, {target}))

    def test_adapters_forbid_hosts_and_other_context_state(self):
        for target in (
            "eaag_control_plane",
            "eaag_application.testing.security",
            "eaag_application.identity.repository",
        ):
            self.assertTrue(CHECKER.violations("eaag_persistence.repositories", {target}))

    def test_new_composition_import_does_not_connect_or_migrate(self):
        bootstrap = str(ROOT / "tests/architecture/isolated_workspace.py")
        code = (
            f"import runpy; workspace=runpy.run_path({bootstrap!r}); "
            "workspace['bootstrap'](); "
            "from unittest.mock import patch; import socket; "
            "guard=patch.object(socket,'socket',side_effect=AssertionError('network on import')); "
            "guard.start(); import eaag_control_plane.postgresql_test; import sys; "
            "assert 'alembic.context' not in sys.modules; workspace['verify_origins']()"
        )
        result = subprocess.run(
            [sys.executable, "-I", "-c", code],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
