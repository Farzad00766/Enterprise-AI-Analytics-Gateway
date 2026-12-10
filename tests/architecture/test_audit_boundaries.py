"""Audit-domain architecture and dependency-direction tests."""

import ast
import importlib.util
import unittest
from pathlib import Path

from eaag_control_plane.audit_test import compose_audit_test
from eaag_domain.errors import AuthorizationDenied

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "audit_boundary_checker", ROOT / "scripts/check_import_boundaries.py"
)
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


class AuditBoundaryTests(unittest.TestCase):
    def test_audit_domain_has_no_side_effect_or_framework_imports(self):
        for target in (
            "eaag_persistence.audit",
            "sqlalchemy",
            "fastapi",
            "socket",
            "subprocess",
            "os",
            "pathlib",
            "http",
        ):
            self.assertTrue(CHECKER.violations("eaag_domain.audit", {target}), target)
        # Standard-library hashing for the candidate digest is an allowed isolated primitive.
        self.assertFalse(CHECKER.violations("eaag_domain.audit", {"hashlib"}))

    def test_audit_application_uses_ports_not_persistence(self):
        for target in (
            "eaag_persistence.audit",
            "sqlalchemy",
            "eaag_application.identity.service",
            "eaag_application.policy.service",
        ):
            self.assertTrue(CHECKER.violations("eaag_application.audit.service", {target}), target)

    def test_persistence_may_use_only_audit_ports(self):
        self.assertFalse(
            CHECKER.violations("eaag_persistence.audit", {"eaag_application.audit.ports"})
        )
        self.assertTrue(
            CHECKER.violations("eaag_persistence.audit", {"eaag_application.audit.service"})
        )

    def test_production_composition_rejects_before_activating(self):
        with self.assertRaisesRegex(AuthorizationDenied, "Production audit composition disabled"):
            compose_audit_test(
                mode="production",
                writer=None,
                reader=None,
                outbox=None,
                transport=None,
                references=None,
                clock=None,
            )

    def test_synthetic_transport_required_in_test_composition(self):
        from eaag_application.testing.audit import SyntheticTransport

        class PersistenceTransport:
            def send(self, event):
                return True

        with self.assertRaises(AuthorizationDenied):
            compose_audit_test(
                mode="isolated-audit-test",
                writer=None,
                reader=None,
                outbox=None,
                transport=PersistenceTransport(),
                references=None,
                clock=None,
            )
        # A genuine synthetic transport is accepted by the isolated composition.
        from datetime import UTC, datetime

        from eaag_application.testing.audit import (
            FixedAuditClock,
            MemoryAuditStore,
            SyntheticAuditReferences,
        )

        store = MemoryAuditStore()
        service, worker = compose_audit_test(
            mode="isolated-audit-test",
            writer=store,
            reader=store,
            outbox=store,
            transport=SyntheticTransport(),
            references=SyntheticAuditReferences(),
            clock=FixedAuditClock(datetime(2026, 1, 1, tzinfo=UTC)),
        )
        self.assertIsNotNone(service)
        self.assertIsNotNone(worker)

    def test_audit_tree_has_no_dynamic_execution(self):
        for directory in (
            "packages/domain/src/eaag_domain/audit",
            "packages/application/src/eaag_application/audit",
            "packages/persistence/src/eaag_persistence/audit.py",
        ):
            for path in (ROOT / directory).rglob("*.py"):
                tree = ast.parse(path.read_text())
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                        self.assertNotIn(node.func.id, {"eval", "exec", "__import__", "open"})

    def test_new_graph_preserves_all_boundaries(self):
        _, failures = CHECKER.inspect_graph()
        self.assertEqual(failures, [])
