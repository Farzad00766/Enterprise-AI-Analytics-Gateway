"""Narrow FP004-SEC-01 host allowance must not authorize other adapters or source effects."""

import ast
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("fp004_boundaries", ROOT / "scripts/check_import_boundaries.py")
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


class Boundaries(unittest.TestCase):
    def test_only_explicit_controlled_identity_host_can_compose(self):
        for root in ("eaag_identity_adapters.controlled", "eaag_policy_engine.reference"):
            self.assertFalse(CHECKER.violations("eaag_control_plane.identity_runtime", {root}))
            self.assertTrue(CHECKER.violations("eaag_control_plane.other_host", {root}))

    def test_no_database_or_http_credentials_bootstrap_on_import(self):
        source = (ROOT / "apps/control-plane/src/eaag_control_plane/identity_runtime.py").read_text()
        imports = CHECKER.imported_modules(source, "eaag_control_plane.identity_runtime")
        self.assertNotIn("eaag_persistence", imports)
        self.assertFalse(any(x.startswith(("sqlalchemy", "psycopg")) for x in imports))
        tree = ast.parse(source)
        # All service/bootstrap/network construction is inside explicit functions.
        calls = [node for node in tree.body if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)]
        self.assertFalse(calls)


if __name__ == "__main__":
    unittest.main()
