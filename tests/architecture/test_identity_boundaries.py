"""Identity does not introduce an infrastructure edge or authorization bypass into core."""

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "identity_boundary_checker", ROOT / "scripts/check_import_boundaries.py"
)
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


class IdentityBoundaries(unittest.TestCase):
    def test_domain_and_application_reject_identity_adapters(self):
        for module in ("eaag_domain.identity.model", "eaag_application.identity.service"):
            for target in (
                "sqlalchemy",
                "psycopg",
                "alembic",
                "argon2",
                "eaag_identity_adapters.security",
                "eaag_control_plane",
            ):
                self.assertTrue(CHECKER.violations(module, {target}))

    def test_cross_context_identity_internals_are_forbidden(self):
        self.assertTrue(
            CHECKER.violations(
                "eaag_application.organizations.creation",
                {"eaag_application.identity.internal.repository"},
            )
        )

    def test_identity_imports_start_no_network_or_migration(self):
        bootstrap = str(ROOT / "tests/architecture/isolated_workspace.py")
        code = (
            f"import runpy; workspace=runpy.run_path({bootstrap!r}); "
            "workspace['bootstrap'](); "
            "from unittest.mock import patch; import socket; "
            "guard=patch.object(socket,'socket',side_effect=AssertionError('network on import')); "
            "guard.start(); import eaag_control_plane.identity_test; import sys; "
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
