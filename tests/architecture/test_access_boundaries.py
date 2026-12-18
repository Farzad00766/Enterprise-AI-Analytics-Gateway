"""RBAC cannot reverse dependencies or access private Identity context implementations."""

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "access_checker", ROOT / "scripts/check_import_boundaries.py"
)
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


class AccessBoundaries(unittest.TestCase):
    def test_domain_and_application_no_infrastructure(self):
        for module in (
            "eaag_domain.governance.model",
            "eaag_domain.organizations.membership",
            "eaag_application.governance.service",
        ):
            for target in (
                "sqlalchemy",
                "psycopg",
                "alembic",
                "eaag_persistence",
                "eaag_control_plane",
            ):
                self.assertTrue(CHECKER.violations(module, {target}))

    def test_private_context_dependencies_rejected(self):
        for module, target in (
            ("eaag_application.governance.service", "eaag_application.identity.internal"),
            ("eaag_application.identity.service", "eaag_application.governance.repository"),
        ):
            self.assertTrue(CHECKER.violations(module, {target}))

    def test_import_has_no_network_or_migrations(self):
        bootstrap = str(ROOT / "tests/architecture/isolated_workspace.py")
        code = (
            f"import runpy; workspace=runpy.run_path({bootstrap!r}); "
            "workspace['bootstrap'](); "
            "import socket; from unittest.mock import patch; "
            "guard=patch.object(socket,'socket',side_effect=AssertionError('network on import')); "
            "guard.start(); import eaag_control_plane.access_test; import sys; "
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
