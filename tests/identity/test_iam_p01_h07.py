"""H07 Owner-run source/fake-port checks; no Docker, database or provisioning."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from eaag_domain.errors import AuthorizationDenied

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from isolated_validation import ValidationRejected
import iam_p01_h07_enrollment_inspect as inspector
from iam_p01_postgresql_validation import _audit_digest, _require_enrollment_rollback


class EnrollmentPermissionTests(unittest.TestCase):
    def test_operator_fixture_audit_uses_typed_event_type(self):
        from datetime import UTC, datetime
        from eaag_domain.governance import Scope
        digest = _audit_digest(
            "h07-event", datetime(2026, 12, 24, tzinfo=UTC),
            "identity.management.enroll", "role-assignment",
            Scope("platform"), "h07-operator", "h07-subject",
        )
        self.assertRegex(digest, r"^[a-f0-9]{64}$")

    def test_namespace_usage_is_narrow_and_precedes_installer_postcondition(self):
        source = (ROOT / "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql").read_text("utf-8")
        grant = "GRANT USAGE ON SCHEMA audit TO eaag_s02_owner;"
        self.assertEqual(source.count(grant), 1)
        self.assertLess(source.index(grant), source.index("DO $h07_enrollment_envelope$"))
        self.assertNotIn("GRANT ALL", source)
        self.assertNotIn("GRANT CREATE ON SCHEMA audit TO eaag_s02_owner", source)
        self.assertNotIn("GRANT SELECT ON audit.events TO eaag_s02_owner", source)
        self.assertNotIn("NO FORCE ROW LEVEL SECURITY", source)

    def test_transitive_audit_grants_remain_private(self):
        source = (ROOT / "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql").read_text("utf-8")
        enrollment = source.split("CREATE FUNCTION governance.iam_p01_enroll_platform", 1)[1].split(
            "ALTER FUNCTION governance.iam_p01_enroll_platform", 1
        )[0]
        self.assertLess(enrollment.index("INSERT INTO governance.iam_p01_platform_authorities"),
                        enrollment.index("FROM audit.fp005_platform_chain_lock()"))
        self.assertIn("SELECT * INTO accepted FROM audit.iam_p01_append_platform", enrollment)
        self.assertIn("session_user<>'eaag_fp005_operator'", enrollment)
        self.assertNotIn("COMMIT", enrollment)
        for table in ("audit.events", "audit.outbox"):
            for privilege in ("SELECT", "INSERT"):
                self.assertIn(
                    f"has_table_privilege('eaag_s06_audit_writer','{table}','{privilege}')", source
                )
        self.assertNotIn("'SELECT,INSERT'", source)

    def test_guarded_inspection_refuses_any_other_run_before_docker_or_sql(self):
        class Run:
            value = {"runId": "foreign-run", "candidateSha256": inspector.CANDIDATE}
        with patch.object(inspector, "IsolatedRun", return_value=Run()), \
                patch.object(inspector, "verify_all") as docker:
            with self.assertRaises(ValidationRejected):
                inspector.inspect("not-opened")
        docker.assert_not_called()

    def test_atomic_rollback_checks_authority_audit_outbox_chain_and_tenant_state(self):
        before = {
            "authorities": 0, "events": 2, "outbox": 2, "head_sequence": 2,
            "head_digest": "a" * 64, "organization_memberships": 1,
            "workspace_memberships": 0, "assignments": 1,
        }
        _require_enrollment_rollback(before, dict(before))
        for key in before:
            changed = dict(before)
            changed[key] = "changed"
            with self.subTest(key=key), self.assertRaises(AuthorizationDenied):
                _require_enrollment_rollback(before, changed)
        with self.assertRaises(AuthorizationDenied):
            _require_enrollment_rollback({**before, "authorities": 1},
                                         {**before, "authorities": 1})

    def test_regression_distinguishes_force_rls_from_audit_nonowner_rls(self):
        source = (ROOT / "scripts/iam_p01_h06_sql_validation.py").read_text("utf-8")
        force = source.split("SELECT bool_and(relrowsecurity AND relforcerowsecurity)", 1)[1].split(
            ").scalar_one()", 1
        )[0]
        self.assertNotIn("'audit.events'::regclass", force)
        self.assertIn("count(*)=2 AND bool_and(c.relrowsecurity AND c.relowner<>r.oid)", source)
        self.assertIn("nexus-val-a17a9c8cc13d471aae1b9fcd069e79d1", source)


if __name__ == "__main__":
    unittest.main()
