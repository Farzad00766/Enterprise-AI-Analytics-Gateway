import ast
import importlib.util
import unittest
from pathlib import Path

from eaag_control_plane.policy_test import compose_policy_test
from eaag_domain.errors import AuthorizationDenied

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "policy_boundary_checker", ROOT / "scripts/check_import_boundaries.py"
)
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


class PolicyBoundaryTests(unittest.TestCase):
    def test_policy_domain_cannot_import_framework_engine_or_effects(self):
        for target in (
            "eaag_policy_engine.reference",
            "eaag_application.policy.ports",
            "sqlalchemy",
            "fastapi",
            "socket",
            "subprocess",
            "os",
            "pathlib",
            "opa",
            "cedar",
        ):
            self.assertTrue(CHECKER.violations("eaag_domain.policy", {target}), target)

    def test_policy_application_uses_ports_not_concrete_adapters(self):
        for target in (
            "eaag_policy_engine.reference",
            "eaag_persistence.context_read",
            "eaag_application.identity.service",
            "eaag_application.governance.service",
            "eaag_control_plane.policy_test",
        ):
            self.assertTrue(CHECKER.violations("eaag_application.policy.service", {target}), target)
        self.assertFalse(
            CHECKER.violations("eaag_application.policy.service", {"eaag_application.policy.ports"})
        )

    def test_reference_adapter_cannot_reach_foreign_repositories_or_network(self):
        for target in (
            "eaag_persistence.repositories",
            "eaag_application.identity.service",
            "http",
            "os",
        ):
            self.assertTrue(CHECKER.violations("eaag_policy_engine.reference", {target}), target)

    def test_policy_adapters_only_in_explicit_host(self):
        self.assertTrue(
            CHECKER.violations("eaag_control_plane.api", {"eaag_policy_engine.reference"})
        )
        self.assertFalse(
            CHECKER.violations("eaag_control_plane.policy_test", {"eaag_policy_engine.reference"})
        )

    def test_production_composition_rejects_before_accessing_dependencies(self):
        with self.assertRaisesRegex(AuthorizationDenied, "Production policy composition disabled"):
            compose_policy_test(
                mode="production",
                resolver=None,
                clock=None,
                references=None,
                revisions=None,
                resources=None,
                operation=None,
                audit=None,
            )

    def test_policy_tree_has_no_dynamic_execution_or_environment_calls(self):
        for directory in (
            "packages/domain/src/eaag_domain/policy",
            "packages/application/src/eaag_application/policy",
            "packages/policy-engine/src/eaag_policy_engine",
        ):
            for path in (ROOT / directory).rglob("*.py"):
                tree = ast.parse(path.read_text())
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                        self.assertNotIn(node.func.id, {"eval", "exec", "__import__", "open"})

    def test_new_graph_preserves_all_boundaries(self):
        _, failures = CHECKER.inspect_graph()
        self.assertEqual(failures, [])
