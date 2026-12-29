"""Owner-executable H06 source/fake-port regressions; no Docker/PostgreSQL."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from sqlalchemy import text
from eaag_domain.errors import AuthorizationDenied

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import acc01_migrate
import iam_p01_isolated_owner as owner
from iam_p01_h06_sql_validation import legacy_guard, parser_block, receipt_guard
from iam_p01_preparation import (
    HISTORY_SQL, PreparationTrace, audit_executor, audit_reader, verify_cleanup_catalog,
)
from isolated_validation import ValidationRejected


SQL_PATH = ROOT / "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql"


class H06SqlSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = SQL_PATH.read_text("utf-8")

    def section(self, name):
        return self.sql.split("CREATE FUNCTION " + name, 1)[1].split(
            "ALTER FUNCTION " + name, 1
        )[0]

    def test_exact_receipt_guard_has_two_parenthesized_case_expressions(self):
        guard = receipt_guard(self.sql)
        self.assertRegex(guard, r"IS DISTINCT FROM\s+\(CASE")
        self.assertIn("IS DISTINCT FROM (CASE", guard)
        self.assertEqual(guard.count("(CASE"), 2)
        self.assertNotEqual(guard, legacy_guard(guard))
        self.assertNotIn("(CASE", legacy_guard(guard))
        self.assertIn(guard, parser_block(guard))
        # Actual PostgreSQL compilation is separately exercised by SQLRegression.

    def test_update_values_are_unambiguous_and_null_record_is_not_dereferenced(self):
        root = self.section("governance.iam_p01_execute")
        self.assertNotIn("display_name=display_name", root)
        self.assertNotIn("verifier text;", root)
        self.assertIn("p.display_name=requested_display_name", root)
        self.assertIn("SET display_name=requested_display_name", root)
        read = self.section("identity.iam_p01_read")
        self.assertIn("'membershipStatus',member_status", read)
        self.assertLess(read.index("INTO member", read.index("'organization.identity.read'")),
                        read.index("member_status:=member.status"))

    def test_workspace_walks_ancestors_with_org_cycle_root_and_depth_guards(self):
        body = self.section("organization.iam_p01_workspace_effective")
        self.assertNotIn("p_ws AND parent_workspace_id IS NULL", body)
        for expected in (
            "w.organization_id=p_org AND w.workspace_id=chain.parent",
            "chain.depth<8", "NOT (w.workspace_id=ANY(chain.path))",
            "bool_and(status='active')", "bool_or(parent IS NULL)",
        ):
            self.assertIn(expected, body)
        self.assertIn(
            "ALTER FUNCTION organization.iam_p01_workspace_effective(text,text) "
            "OWNER TO eaag_s051_organization_read", self.sql,
        )

    def test_existing_capabilities_not_bypass_or_permissive_tenant_policies(self):
        for name in ("audit.iam_p01_append_platform", "audit.iam_p01_append_scoped"):
            self.assertIn("SECURITY DEFINER", self.section(name))
            self.assertIn("current_user<>'eaag_s06_audit_writer'", self.section(name))
        self.assertNotIn("DISABLE ROW LEVEL SECURITY", self.sql)
        self.assertNotIn("NO FORCE ROW LEVEL SECURITY", self.sql)
        self.assertNotIn(" BYPASSRLS;", self.sql)
        self.assertNotIn("CREATE ROLE", self.sql)
        # Only the existing actor-bound receipt policy is created by 006.
        self.assertEqual(self.sql.count("CREATE POLICY"), 1)
        self.assertNotIn("GRANT SELECT ON organization.organizations TO eaag_s02_owner", self.sql)
        for name in ("identity.iam_p01_directory", "identity.iam_p01_read",
                     "governance.iam_p01_execute", "governance.iam_p01_emit_audit"):
            self.assertIn("SET eaag.organization_id=''", self.section(name))
        root = self.section("governance.iam_p01_execute")
        self.assertLess(root.index("PERFORM governance.iam_p01_require"),
                        root.index("PERFORM set_config('eaag.organization_id'"))
        self.assertIn("organization.iam_p01_organization_active(org)", root)
        self.assertIn("organization.iam_p01_subject_organizations(p_digest,target,action)", root)

    def test_new_private_foreign_projections_have_no_runtime_grants(self):
        for name, signature in (
            ("organization.iam_p01_organization_active", "text"),
            ("organization.iam_p01_subject_organizations", "text,text,text"),
            ("audit.iam_p01_scoped_head", "text"),
        ):
            self.assertIn(f"REVOKE ALL ON FUNCTION {name}({signature}) FROM PUBLIC", self.sql)
            self.assertIn(f"GRANT EXECUTE ON FUNCTION {name}({signature}) TO eaag_s02_owner", self.sql)
        head = self.section("audit.iam_p01_scoped_head")
        self.assertIn("IS DISTINCT FROM p_org", head)
        self.assertIn("transaction_isolation", head)
        self.assertIn("WHERE e.organization_id=p_org", head)


class H06PreparationTests(unittest.TestCase):
    def test_creation_document_omits_absent_optional_keys(self):
        from eaag_domain.governance import Scope
        from eaag_persistence.iam_postgresql import _command_document
        command = SimpleNamespace(
            operation_id="h06-create", action="identity.create", scope=Scope("platform"),
            target="h06-subject", expected=None, display_name=SimpleNamespace(value="Subject"),
            session_id=None, preferences=None,
        )
        document = _command_document(command)
        self.assertNotIn("expectedVersion", document)
        self.assertNotIn("sessionId", document)
        self.assertNotIn("preferences", document)
        self.assertEqual(document["displayName"], "Subject")
        command.action, command.expected = "identity.update", SimpleNamespace(value=2)
        self.assertEqual(_command_document(command)["expectedVersion"], 2)

    def test_audit_history_routes_textclause_unchanged_to_identity(self):
        privileged, identity = Mock(), Mock()
        execute = audit_executor(privileged, identity)
        statement = text(next(iter(HISTORY_SQL)))
        execute(statement, {})
        identity.execute.assert_called_once_with(statement, {})
        privileged.execute.assert_not_called()
        execute("SELECT pg_database_size(current_database())", {})
        privileged.execute.assert_called_once()
        with self.assertRaises(ValidationRejected):
            execute(text("SELECT unrelated"), {})

    def test_audit_reader_uses_identity_secret_and_target_verifier(self):
        connection = MagicMock()
        engine = MagicMock()
        engine.connect.return_value.execution_options.return_value.__enter__ = Mock(return_value=connection)
        engine.connect.return_value.execution_options.return_value.__exit__ = Mock(return_value=False)
        verifier = Mock()
        attestation = {"port": 32771, "database": "nexus_val_" + "a" * 32}
        with patch("iam_p01_preparation.IsolatedTargetVerifier", return_value=verifier), \
                patch("iam_p01_preparation.read_secret", return_value="not-printed"), \
                patch("iam_p01_preparation._engine", return_value=engine) as factory:
            with audit_reader(attestation, Path("credentials")) as actual:
                self.assertIs(actual, connection)
            self.assertEqual(factory.call_args.args[0].username, "eaag_s03_identity")
            verifier.require_endpoint.assert_called_once_with(engine.url)
            verifier.verify_on.assert_called_once_with(connection)
            connection.rollback.assert_called_once()
            engine.dispose.assert_called_once()

    def test_ledger_transition_requires_exactly_one_row(self):
        for rowcount in (0, 2, -1):
            connection = Mock()
            connection.execute.return_value.rowcount = rowcount
            with self.assertRaises(AuthorizationDenied):
                acc01_migrate._advance_acc01_ledger(connection, "acc01_005", "acc01_006")
        connection.execute.return_value.rowcount = 1
        acc01_migrate._advance_acc01_ledger(connection, "acc01_005", "acc01_006")

    def test_trace_primary_failure_secret_exclusion_and_source_attribution(self):
        with tempfile.TemporaryDirectory() as directory:
            trace = PreparationTrace(directory, {"runId": "unit-run", "candidateSha256": "a" * 64})
            trace.operation("migration-acc01-006")
            try:
                raise RuntimeError("postgresql://password credential-verifier raw-SQL")
            except RuntimeError as error:
                trace.failure(error)
            result = json.loads(trace.path.read_text("utf-8"))
            self.assertEqual(result["migration"], "acc01_006")
            self.assertEqual(result["source"]["path"], "tests/identity/test_iam_p01_h06.py")
            self.assertNotIn("password", trace.path.read_text("utf-8"))
            with self.assertRaises(ValidationRejected):
                PreparationTrace(directory, {"runId": "unit-run", "candidateSha256": "a" * 64})

    def test_transactions_record_commit_and_rollback_uncertainty(self):
        class Transaction:
            commit_failure = False
            rollback_failure = False
            close_failure = False
            def commit(self):
                if self.commit_failure:
                    raise OSError("private commit failure")
            def rollback(self):
                if self.rollback_failure:
                    raise OSError("private rollback failure")
        class Connection:
            def __enter__(self): return self
            def __exit__(self, *error): return False
            def begin(self): return transaction
            def close(self):
                if transaction.close_failure:
                    raise OSError("private close failure")
        transaction = Transaction()
        engine = SimpleNamespace(connect=lambda: Connection())
        with tempfile.TemporaryDirectory() as directory:
            trace = PreparationTrace(directory, {"runId": "unit-run", "candidateSha256": "b" * 64})
            with trace.transaction(engine, "schema"):
                trace.operation("installer-fresh-database")
            self.assertEqual(trace.value["transactions"]["schema"], "committed")
            transaction.commit_failure = True
            with self.assertRaises(OSError):
                with trace.transaction(engine, "fixtures"):
                    pass
            self.assertEqual(trace.value["transactions"]["fixtures"], "commit-indeterminate")
            transaction.rollback_failure = True
            transaction.close_failure = True
            with self.assertRaisesRegex(ValueError, "primary"):
                with trace.transaction(engine, "enrollment"):
                    raise ValueError("primary")
            self.assertEqual(trace.value["transactions"]["enrollment"], "rollback-indeterminate")
            self.assertEqual(trace.value["connectionCloseFailureCategory"], "OSError")

    def test_cleanup_all_installed_partial_phases_and_failed_fresh_transaction(self):
        value = {"runId": "unit-run", "clusterId": "12345678901234567", "marker": "unit-marker"}
        verify_cleanup_catalog(value, value["clusterId"], None, [], None)
        for phase in ("schema-committed", "fixtures-committed", "enrollment-committed",
                      "artifacts-published", "commit-indeterminate"):
            with self.subTest(phase=phase):
                value["prepareCheckpoint"] = phase
                verify_cleanup_catalog(value, value["clusterId"], "unit-marker", ["identity"],
                                       [("unit-run", value["clusterId"])])
        for cluster, marker, schemas, rows in (
            ("different-cluster", None, [], None),
            (value["clusterId"], None, ["identity"], None),
            (value["clusterId"], "foreign-marker", [], []),
            (value["clusterId"], "unit-marker", ["identity"], []),
            (value["clusterId"], "unit-marker", ["identity"], [("foreign-run", value["clusterId"])]),
        ):
            with self.assertRaises(ValidationRejected):
                verify_cleanup_catalog(value, cluster, marker, schemas, rows)

    def test_prepare_refuses_partial_run_before_creating_diagnostics_or_resources(self):
        run = object.__new__(owner.IsolatedRun)
        run.value = {"state": "VALIDATION_TARGET_ATTESTED"}
        with patch.object(owner, "PreparationTrace") as trace, patch.object(owner, "create") as create:
            with self.assertRaises(ValidationRejected):
                run.prepare("unused")
        trace.assert_not_called()
        create.assert_not_called()

    def test_cleanup_recovery_binds_original_set_without_provisioning(self):
        run = object.__new__(owner.IsolatedRun)
        run.value = {"state": "VALIDATION_ENVIRONMENT_PLANNED", "runId": "unit-run"}
        run.save = Mock()
        with patch.object(owner, "bind_existing") as bind, patch.object(owner, "create") as create:
            result = run.recover_cleanup_binding()
            bind.assert_called_once_with(run.value)
            create.assert_not_called()
        self.assertTrue(result["cleanupOnly"])
        self.assertTrue(result["sqlAttestationStillRequired"])
        with patch.object(owner, "bind_existing") as bind:
            with self.assertRaises(ValidationRejected):
                run.recover_cleanup_binding()
            bind.assert_not_called()


if __name__ == "__main__":
    unittest.main()
