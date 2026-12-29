"""H08 implicit authorization source contracts; no SQL or runtime effects."""
import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from isolated_validation import ValidationRejected
from iam_p01_authorization_contracts import (
    BODY_SIGNATURES, authorization_body_review, expected_bodies, inherited_catalog_contracts,
)


class ConstraintClosureContracts(unittest.TestCase):
    def test_exact_frozen_enrollment_statement_at_body_line_28(self):
        source = (ROOT / "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql").read_text("utf-8")
        start = source.index("CREATE FUNCTION governance.iam_p01_enroll_platform(")
        body = source[source.index("AS $$", start) + len("AS $$"):]
        self.assertIn("INSERT INTO governance.iam_p01_platform_authorities", body.splitlines()[27])
        self.assertIn("CHECK(organization.valid_identifier(assignment_id))", source)

    def test_008_maps_every_historical_implicit_edge_without_claiming_live_pass(self):
        historical = json.loads((ROOT / "docs/acc01-iam-p01-h08-constraint-closure-matrix.json").read_text("utf-8"))
        current = json.loads((ROOT / "docs/acc01-iam-p01-h08-008-authorization-matrix.json").read_text("utf-8"))
        self.assertEqual(set(current["implicitClosureMap"]), {row["id"] for row in historical["implicitEdges"]})
        rows = {row["id"]: row for row in current["sourceContracts"]}
        self.assertEqual(len(rows), len(current["sourceContracts"]))
        for targets in current["implicitClosureMap"].values():
            self.assertTrue(targets)
            self.assertTrue(set(targets) <= rows.keys())
        for row in rows.values():
            self.assertIsNone(row["observedLiveOutcome"])
            self.assertIn(row["classification"], {"ALLOWED", "INTENTIONALLY_DENIED"})
            self.assertTrue(row["coverage"])
            self.assertTrue(row["required"])
        self.assertFalse(current["productionAllowed"])
        self.assertFalse(current["acceptance"]["engineeringAcceptanceGranted"])

    def test_constraint_helpers_remain_invokers_and_all_three_timezone_writers_are_exact(self):
        historical = (ROOT / "infrastructure/database/migrations/versions/s02_001_organization.sql").read_text("utf-8")
        predicates = historical.split("CREATE FUNCTION organization.valid_policy_refs", 1)[0]
        self.assertNotIn("SECURITY DEFINER", predicates)
        self.assertIn("pg_catalog.pg_timezone_names", predicates)
        successor = (ROOT / "deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql").read_text("utf-8")
        self.assertIn("GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) TO eaag_s02_owner;", successor)
        self.assertIn("TO eaag_s02_owner,eaag_s041_identity_cap,eaag_s03_identity;", successor)
        self.assertNotIn("GRANT EXECUTE ON ALL", successor)
        self.assertNotIn("ALTER FUNCTION organization.valid_", successor)
        self.assertNotIn("valid_policy_refs", successor)
        identity = (ROOT / "packages/persistence/src/eaag_persistence/identity.py").read_text("utf-8")
        self.assertIn('UPDATE identity.principals SET display_name=', identity)
        self.assertIn('INSERT INTO identity.principals', identity)

    def test_independent_review_contains_installed_bodies_without_changing_digest_contract(self):
        connection = Mock()
        connection.execute.return_value.mappings.return_value.one.return_value = {
            "prosrc": "\nBEGIN RETURN; END ", "owner": "eaag_s06_audit_delivery",
            "prosecdef": True, "proconfig": ["search_path=pg_catalog"],
        }
        short = authorization_body_review(connection)
        full = authorization_body_review(connection, include_bodies=True)
        self.assertEqual(short["authorizationBodiesSha256"], full["authorizationBodiesSha256"])
        self.assertNotIn("authorizationInstalledBodies", short)
        self.assertEqual(len(full["authorizationInstalledBodies"]), len(BODY_SIGNATURES))
        self.assertEqual(full["authorizationInstalledBodies"][0]["body"], "\nBEGIN RETURN; END ")
        self.assertEqual(full["authorizationFunctionBodies"][0]["bodySha256"],
                         hashlib.sha256(b"\nBEGIN RETURN; END ").hexdigest())

    def test_body_parser_has_exact_closed_successor_set(self):
        source = (ROOT / "deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql").read_text("utf-8")
        self.assertEqual(set(expected_bodies(source)), {signature.split("(", 1)[0] for signature in BODY_SIGNATURES})

    def tracker(self):
        import tempfile
        from iam_p01_authorization_contracts import CatalogDiagnostics
        directory = tempfile.mkdtemp()
        tracker = CatalogDiagnostics("nexus-val-" + "0" * 32, "a" * 64, directory)
        tracker.begin()
        return tracker, directory

    def test_inherited_acl_failure_stops_before_function_checks_and_records_diagnostic(self):
        import json as json_module
        import shutil
        connection = Mock()
        tracker, directory = self.tracker()
        failing = {"id": "H08-OP-001", "kind": "schema", "role": "eaag_s02_owner",
                   "object": "audit", "privilege": "USAGE", "expected": True,
                   "observedLiveOutcome": False, "aclExpectationMatched": False}
        try:
            with patch("iam_p01_h08_permission_inspect.compare_operation_rules",
                       return_value=[failing]), \
                    patch("iam_p01_h08_permission_inspect.compare_policy_rules") as policies:
                with self.assertRaises(ValidationRejected) as raised:
                    inherited_catalog_contracts(connection, tracker)
                self.assertEqual(str(raised.exception), "008-inherited-acl-contract")
                policies.assert_not_called()
            connection.execute.assert_not_called()
            diagnostic = json_module.loads(
                (Path(directory) / "authorization-catalog-diagnostics.json").read_text("utf-8"))
            attempt = diagnostic["attempts"][-1]
            self.assertEqual(attempt["failedCheck"]["id"], "H08-OP-001")
            self.assertEqual(attempt["failedCheck"]["expected"]["granted"], True)
            self.assertEqual(attempt["failedCheck"]["observed"]["granted"], False)
            self.assertEqual(attempt["status"], "failed")
            self.assertEqual(attempt["failedCheck"]["id"], "H08-OP-001")
            # The completed ACL sub-stage is recorded, then the first failing
            # rule stops before policy comparisons or function-edge queries.
            self.assertEqual([row["id"] for row in attempt["checksPassed"]],
                             ["H08-010-ACL-000"])
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    def test_inherited_workspace_edges_are_explicit_denials_not_added_table_rights(self):
        tracker, directory = self.tracker()
        import shutil
        try:
            connection = Mock()
            connection.execute.return_value.mappings.return_value.one.return_value = {
                "namespace": True, "executable": True, "owner": "fixture_owner",
                "prosecdef": True, "proconfig": ["search_path=pg_catalog"], "restricted": True,
            }
            passing = [{"id": "H08-OP-001", "kind": "schema", "role": "eaag_s02_owner",
                        "object": "audit", "privilege": "USAGE", "expected": True,
                        "observedLiveOutcome": True, "aclExpectationMatched": True}]
            def check(_connection, _text, matrix):
                selected = [row for row in matrix["checks"]
                            if row["id"] in {"H08-OP-014", "H08-OP-015"}]
                self.assertEqual(len(selected), 2)
                self.assertTrue(all(row["expected"] is False for row in selected))
                return passing
            with patch("iam_p01_h08_permission_inspect.compare_operation_rules", side_effect=check), \
                    patch("iam_p01_h08_permission_inspect.compare_policy_rules",
                          return_value=[{"id": "H08-POLICY-001", "object": "audit.events",
                                          "policy": "fp004_platform_writer_read",
                                          "comparison": "MATCHED"}]), \
                    patch("iam_p01_h08_permission_inspect.CLOSURE_FUNCTION_EDGES",
                          (("fixture_caller", "fixture.function()", "fixture_owner"),)), \
                    patch("iam_p01_authorization_contracts.ROOT_SESSION_EDGES", ()):
                report = inherited_catalog_contracts(connection, tracker)
            self.assertEqual(len(report["inheritedFunctionEdges"]), 1)
            self.assertFalse(report["inheritedFunctionEdges"][0]["behavioralAuthorizationProven"])
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    def test_readiness_checks_hidden_block_and_fence_policy_drift(self):
        source = (ROOT / "packages/persistence/src/eaag_persistence/iam_authorization_envelope.py").read_text("utf-8")
        for fragment in ("integrity_block_read", "iam_p01_fence_scope", "polcmd IN ('r','*')",
                         "pg_get_expr(polwithcheck,polrelid)=pg_get_expr(polqual,polrelid)",
                         "tgqual IS NULL", "has_any_column_privilege", "aclexplode"):
            self.assertIn(fragment, source)

    def test_canonical_workflow_records_source_evidence_and_seals_only_after_runtime_stages(self):
        wrapper = (ROOT / "scripts/iam-p01-h08-owner.ps1").read_text("utf-8")
        self.assertIn("function Invoke-SourceGate", wrapper)
        self.assertIn("reportSha256", wrapper)
        self.assertLess(wrapper.index("'DurableHTTP','Restart','RestartValidation','Browser'"),
                        wrapper.index("$sealed = Invoke-Native"))
        self.assertIn("sealOutcomeRecordedInFinalCycleReport=$true", wrapper)
        self.assertNotIn("-Stage','Cleanup", wrapper)
        lifecycle = (ROOT / "scripts/iam-p01-isolated-owner.ps1").read_text("utf-8")
        self.assertIn("Exactly one PostgreSQL, DurableHTTP and Browser evidence set is required.", lifecycle)
        self.assertIn("Unexpected external evidence filename", lifecycle)
        self.assertIn("$document.sourceInventorySha256 -cne $owned.candidateSha256", lifecycle)

    def test_new_persistence_verifier_has_no_host_or_framework_imports(self):
        import ast
        path = ROOT / "packages/persistence/src/eaag_persistence/iam_authorization_envelope.py"
        tree = ast.parse(path.read_text("utf-8"))
        imports = [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        self.assertEqual(imports, ["eaag_domain.errors"])
        self.assertFalse(any(isinstance(node, ast.Import) for node in ast.walk(tree)))

    def test_upgrade_row_comparison_stays_private_and_precedes_enrollment(self):
        owner = (ROOT / "scripts/iam_p01_isolated_owner.py").read_text("utf-8")
        method = owner.split("    def upgrade(self):", 1)[1].split("    def audit_review(self):", 1)[0]
        self.assertIn("before_upgrade = upgrade_preservation_snapshot(connection)", method)
        self.assertLess(method.index('"upgrade-existing-rows-preserved"'), method.index("self._enroll_fixtures()"))
        self.assertNotIn('self.trace.value["before_upgrade"]', method)
        from iam_p01_authorization_successor import UPGRADE_PRESERVED_TABLES
        self.assertIn("identity.sessions", UPGRADE_PRESERVED_TABLES)
        self.assertIn("audit.integrity_blocks", UPGRADE_PRESERVED_TABLES)
        self.assertIn("identity.iam_operation_receipts", UPGRADE_PRESERVED_TABLES)

    def test_historical_body_drift_rejects_before_successor_application(self):
        from eaag_domain.errors import AuthorizationDenied
        from iam_p01_authorization_successor import verify_historical_participants
        connection = Mock()
        connection.execute.return_value.mappings.return_value.one.return_value = {
            "prosrc": "BEGIN RETURN 'clear'; END", "owner": "eaag_s06_audit_delivery",
            "prosecdef": True, "proconfig": ["search_path=pg_catalog"],
        }
        with self.assertRaises(AuthorizationDenied):
            verify_historical_participants(connection, include_scoped_predecessor=True)
        connection.exec_driver_sql.assert_not_called()
        connection.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
