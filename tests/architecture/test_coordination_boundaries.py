"""Coordinator uses only public context facades/ports and cannot enable production."""

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

from eaag_control_plane.coordination_test import compose_coordination_test
from eaag_control_plane.identity_test import compose_atomic_bootstrap_test
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.configuration import TestDatabase

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "coord_checker", ROOT / "scripts/check_import_boundaries.py"
)
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


class CoordinationBoundaries(unittest.TestCase):
    def test_coordinator_private_context_import_denies(self):
        for target in (
            "eaag_application.identity.service",
            "eaag_application.governance.repository",
            "eaag_persistence",
            "sqlalchemy",
            "psycopg",
        ):
            self.assertTrue(CHECKER.violations("eaag_application.coordination.service", {target}))

    def test_production_hosts_reject_before_connect(self):
        with self.assertRaises(AuthorizationDenied):
            compose_coordination_test(
                mode="production",
                database=TestDatabase("invalid"),
                authority=None,
                audit=None,
                security_audit=None,
                operator=None,
                clock=None,
            )
        with self.assertRaises(AuthorizationDenied):
            compose_atomic_bootstrap_test(
                mode="production",
                database=TestDatabase("invalid"),
                clock=None,
                security=None,
                policy=None,
            )

    def test_import_starts_no_services_or_migrations(self):
        bootstrap = str(ROOT / "tests/architecture/isolated_workspace.py")
        code = (
            f"import runpy; workspace=runpy.run_path({bootstrap!r}); "
            "workspace['bootstrap'](); "
            "import socket; from unittest.mock import patch; "
            "guard=patch.object(socket,'socket',side_effect=AssertionError('network on import')); "
            "guard.start(); import eaag_control_plane.coordination_test; import sys; "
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
