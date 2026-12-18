"""Source/contract checks for Owner-managed provisioning; no Docker/PostgreSQL execution."""

import ast
import importlib.util
import unittest
from pathlib import Path

from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_persistence.fp005_target import FP005TargetVerifier
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[2]


def _load_harness():
    path = ROOT / "scripts/fp005_postgresql.py"
    spec = importlib.util.spec_from_file_location("fp005_postgresql_contract", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class OwnerHarnessContract(unittest.TestCase):
    def test_requires_exact_owner_confirmation_and_never_falls_back(self):
        source = (ROOT / "scripts/fp005_postgresql.py").read_text("utf-8")
        for token in (
            "FP005-OWNER-PREFLIGHT", "FP005-OWNER-PROVISION", "FP005-OWNER-MIGRATE",
            "FP005-OWNER-VALIDATE-POSTGRES", "FP005-OWNER-VALIDATE-HTTP",
            "FP005-OWNER-VALIDATE-CAPACITY", "FP005-OWNER-RESTART-APPLICATION",
            "FP005-OWNER-RESTART-POSTGRES", "FP005-OWNER-VERIFY-DURABILITY",
            "FP005-OWNER-SHUTDOWN",
        ):
            self.assertIn(token, source)
        for protected in (
            "eaag-slice02-postgres-1", "eaag-s0726-policy-postgres-1", "eaag-fp004-postgres",
        ):
            self.assertIn(protected, source)

    def test_unimplemented_protected_stages_deny_not_fake_pass(self):
        harness = _load_harness()
        for stage in (
            "validate-postgres", "validate-http", "validate-capacity",
            "restart-application",
        ):
            with self.subTest(stage=stage):
                with self.assertRaisesRegex(RuntimeError, "not-yet-implemented"):
                    harness._not_yet(stage)

    def test_dedicated_target_verifier_rejects_fp004_and_wrong_endpoint(self):
        verifier = FP005TargetVerifier(55485)
        for url in (
            URL.create("postgresql+psycopg", username="eaag_s03_identity", host="127.0.0.1",
                       port=55484, database="eaag_fp004_controlled"),
            URL.create("postgresql+psycopg", username="eaag_s03_identity", host="127.0.0.1",
                       port=55485, database="eaag_fp005_controlled", query={"sslmode": "disable"}),
            URL.create("postgresql+psycopg", username="postgres", host="127.0.0.1",
                       port=55485, database="eaag_fp005_controlled"),
        ):
            with self.assertRaises(AuthorizationDenied):
                verifier.require_endpoint(url)
        with self.assertRaises(InvalidValue):
            FP005TargetVerifier(55484)

    def test_new_baseline_preserves_historical_migrations_and_target_guard(self):
        path = ROOT / "infrastructure/database/migrations/versions/fp005_000_platform_baseline.py"
        source = path.read_text("utf-8")
        module = ast.parse(source)
        assignments = {
            node.targets[0].id: ast.literal_eval(node.value)
            for node in module.body if isinstance(node, ast.Assign)
        }
        self.assertEqual(assignments["revision"], "fp005_000")
        self.assertEqual(assignments["down_revision"], "s072_001")
        self.assertIn("eaag_fp005_controlled", source)
        self.assertIn("eaag-fp005-controlled-synthetic-only-v1", source)
        self.assertIn("fp004_001_platform_identity_audit.sql", source)
        self.assertIn("fp004_002_platform_outbox_integrity.sql", source)

    def test_future_stage_functions_are_explicitly_denied_not_memory_paths(self):
        harness = _load_harness()
        self.assertFalse(hasattr(harness, "create"))
        self.assertNotIn("memory", harness.ROLE.lower())
        for name in ("restart_postgres", "verify_durability", "shutdown"):
            self.assertTrue(callable(getattr(harness, name)))
        restart = (ROOT / "scripts/fp005_postgresql.py").read_text("utf-8")
        self.assertIn('run_docker("stop", "--time", "15"', restart)
        self.assertIn('run_docker("start", state["containerId"])', restart)
        self.assertNotIn("volume rm", restart)
        self.assertNotIn("volume prune", restart)
        self.assertNotIn("docker system prune", restart)


if __name__ == "__main__":
    unittest.main()
