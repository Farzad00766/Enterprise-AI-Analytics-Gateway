"""008 source/fake-port regression tests; Owner execution only."""
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from sqlalchemy import URL
from eaag_domain.errors import AuthorizationDenied

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import iam_p01_authorization_successor as successor
from iam_p01_authorization_contracts import expected_bodies
from iam_p01_preparation import sanitized_postgresql_diagnostic
from eaag_persistence.iam_authorization_envelope import verify_iam_authorization_envelope
from isolated_validation import plan


def tokens(sql):
    return re.findall(r"'(?:''|[^'])*'|[A-Za-z_][A-Za-z_0-9]*|::|<>|>=|<=|:=|\S", sql)


class Authorization008SourceTests(unittest.TestCase):
    def test_exact_008_source_and_four_findings(self):
        sql = successor.verified_authorization_successor()
        self.assertIn("IS NOT NULL", sql)
        self.assertIn("organization.valid_identifier(text) TO eaag_s02_owner", sql)
        self.assertIn("TO eaag_s02_owner,eaag_s041_identity_cap,eaag_s03_identity", sql)
        self.assertIn("NOT audit.workspace_owned(p_org,p_ws)", sql)
        self.assertNotIn("CREATE OR REPLACE FUNCTION audit.integrity_lock", sql)
        self.assertIn("BEFORE INSERT OR UPDATE OR DELETE ON audit.integrity_blocks", sql)
        self.assertIn("DO UPDATE SET generation=f.generation+1", sql)
        self.assertIn("FORCE ROW LEVEL SECURITY", sql)
        self.assertNotIn("DISABLE ROW LEVEL SECURITY", sql)
        self.assertNotIn("CREATE ROLE", sql)
        self.assertNotIn("GRANT SELECT ON organization.workspaces", sql)

    def test_scoped_append_changes_only_the_two_reviewed_dependencies(self):
        old = (ROOT / "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql").read_text("utf-8")
        start = old.index("CREATE FUNCTION audit.iam_p01_append_scoped(")
        start = old.index("AS $$", start) + len("AS $$")
        end = old.index("$$;", start)
        body = old[start:end]
        body = re.sub(
            r"IF p_ws IS NOT NULL AND NOT EXISTS\(SELECT 1 FROM organization\.workspaces\s+"
            r"WHERE organization_id=p_org AND workspace_id=p_ws\) THEN",
            "IF p_ws IS NOT NULL AND NOT audit.workspace_owned(p_org,p_ws) THEN", body,
        ).replace("audit.integrity_status(p_org)", "audit.iam_p01_integrity_status_serializable(p_org)")
        new = successor.verified_authorization_successor()
        start = new.index("CREATE OR REPLACE FUNCTION audit.iam_p01_append_scoped(")
        start = new.index("AS $$", start) + len("AS $$")
        self.assertEqual(tokens(body), tokens(new[start:new.index("$$;", start)]))

    def test_fence_is_write_conflict_not_snapshot_refresh_or_guard_removal(self):
        sql = successor.verified_authorization_successor()
        self.assertIn("generation bigint", sql)
        self.assertIn("ON CONFLICT(organization_id)", sql)
        self.assertIn("pg_advisory_xact_lock(hashtextextended(p_org,6061))", sql)
        self.assertLess(sql.index("PERFORM audit.iam_p01_touch_integrity_fence(p_org)"),
                        sql.index("IF EXISTS(SELECT 1 FROM audit.integrity_blocks"))
        self.assertIn("current_setting('transaction_isolation')<>'serializable'", sql)
        self.assertIn("session_user NOT IN ('eaag_fp005_management','eaag_fp005_operator')", sql)
        self.assertIn("NEW.organization_id IS DISTINCT FROM OLD.organization_id", sql)
        self.assertIn("REVOKE CREATE ON SCHEMA audit FROM eaag_s06_audit_delivery", sql)

    def test_readiness_rejects_missing_catalog_envelope(self):
        connection = Mock()
        connection.exec_driver_sql.return_value.scalar_one.return_value = False
        with self.assertRaises(AuthorizationDenied):
            verify_iam_authorization_envelope(connection)
        connection.exec_driver_sql.return_value.scalar_one.return_value = True
        verify_iam_authorization_envelope(connection)

    def test_installer_and_all_runtime_revision_pins(self):
        source = (ROOT / "scripts/acc01_migrate.py").read_text("utf-8")
        self.assertLess(source.index('diagnostic("migration-acc01-007")'),
                        source.index('diagnostic("migration-acc01-008")'))
        self.assertLess(source.index('diagnostic("migration-acc01-008")'),
                        source.index('diagnostic("installer-attestation-installation")'))
        from eaag_persistence.acc01_target import IAM_P01_REVISION
        self.assertEqual(IAM_P01_REVISION, "acc01_008")
        self.assertEqual(len(expected_bodies(successor.verified_authorization_successor())), 4)

    def test_diagnostics_exclude_values_and_retain_denied_helper_context(self):
        error = SimpleNamespace(orig=SimpleNamespace(
            sqlstate="42501", diag=SimpleNamespace(
                message_primary="permission denied for function valid_identifier",
                context="PL/pgSQL function governance.iam_p01_enroll_platform(text,text,text,text,timestamptz,text) line 28 at SQL statement\n"
                        "SQL statement \"SELECT 'secret-token-and-personal-data'\"",
            ),
        ))
        report = sanitized_postgresql_diagnostic(error)
        self.assertEqual(report["deniedObject"]["sourceCandidates"], ["organization.valid_identifier"])
        self.assertEqual(report["functionContext"][0]["functionLine"], 28)
        self.assertNotIn("secret-token", json.dumps(report))

    def test_upgrade_positive_no_commit_and_wrong_predecessor_denial(self):
        value = plan("a" * 64, "postgres@sha256:" + "b" * 64)
        value.update(port=32779, clusterId="12345678901234567")
        connection = Mock()
        connection.engine.url = URL.create(
            "postgresql+psycopg", username="nexus_validation_owner",
            host="127.0.0.1", port=value["port"], database=value["database"],
        )
        identity = (value["database"], "nexus_validation_owner", "nexus_validation_owner",
                    value["clusterId"], value["marker"], 170007)
        def replies(revision):
            return [
                SimpleNamespace(one=lambda: identity),
                SimpleNamespace(all=lambda: [(value["runId"], value["clusterId"])]),
                SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: [revision])),
                Mock(),
            ]
        connection.exec_driver_sql.side_effect = replies("acc01_007")
        connection.execute.return_value.rowcount = 1
        with patch("isolated_validation_docker.verify_all"), \
                patch.object(successor, "verify_authorization_predecessor"), \
                patch.object(successor, "verify_iam_authorization_envelope"):
            successor.apply_authorization_successor(connection, value)
        connection.commit.assert_not_called()
        connection.rollback.assert_not_called()
        for revision in ("acc01_006", "acc01_008"):
            connection.exec_driver_sql.side_effect = replies(revision)
            with patch("isolated_validation_docker.verify_all"), \
                    patch.object(successor, "verified_authorization_successor") as sql:
                with self.assertRaises(AuthorizationDenied):
                    successor.apply_authorization_successor(connection, value)
                sql.assert_not_called()

    def test_preserved_h08_run_is_denied_before_docker_or_sql(self):
        value = plan("a" * 64, "postgres@sha256:" + "b" * 64)
        value["runId"] = successor.H08_FAILED_RUN
        with patch("isolated_validation.validate_plan"), \
                patch("isolated_validation_docker.verify_all") as docker:
            with self.assertRaises(AuthorizationDenied):
                successor.apply_authorization_successor(Mock(), value)
            docker.assert_not_called()


if __name__ == "__main__":
    unittest.main()
