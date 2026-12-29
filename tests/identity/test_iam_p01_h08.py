"""H08 Owner-run source/port tests. No Docker, SQL or protected effects."""
import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import iam_p01_permission_successor as successor  # noqa: E402
from iam_p01_h08_permission_inspect import (  # noqa: E402
    policy_form,
    policy_tree,
    row_policy_decision,
    successor_policy_expression,
)
from iam_p01_h08_sql_validation import policy_cases  # noqa: E402
from iam_p01_isolated_owner import validate_p01_inventory  # noqa: E402
from isolated_validation import ValidationRejected, plan  # noqa: E402


class SuccessorContracts(unittest.TestCase):
    def test_h08_inventory_status_baseline_count_and_preservation_are_pinned(self):
        manifest_path = ROOT / "docs/acc01-iam-p01-source-delta.json"
        manifest = json.loads(manifest_path.read_text("utf-8"))
        self.assertEqual(validate_p01_inventory(manifest), hashlib.sha256(
            manifest_path.read_bytes()
        ).hexdigest())
        self.assertEqual(manifest["totalTaskPaths"], 245)
        preserved = {row["path"] for row in manifest["preservedFiles"]}
        self.assertFalse(set(manifest["h08ChangedPaths"]) & preserved)
        self.assertNotIn("docs/acc01-iam-p01-h07-source-delta.json",
                         manifest["h08ChangedPaths"])

    def test_h08_inventory_rejects_unapproved_lifecycle_and_fingerprint_changes(self):
        manifest = json.loads(
            (ROOT / "docs/acc01-iam-p01-source-delta.json").read_text("utf-8")
        )
        for field, unauthorized in (
            (
                "status",
                "ACC-01-IAM-P01-H08_VALIDATION_INFRASTRUCTURE_COMPLETE_"
                "PENDING_OWNER_EXECUTION",
            ),
            ("baselineCommit", "0" * 40),
            ("targetRevision", "acc01_006"),
            ("totalTaskPaths", 92),
        ):
            candidate = copy.deepcopy(manifest)
            candidate[field] = unauthorized
            with self.subTest(field=field), self.assertRaises(ValidationRejected):
                validate_p01_inventory(candidate)
        candidate = copy.deepcopy(manifest)
        candidate["changedFiles"][0]["sha256"] = "0" * 64
        with self.assertRaises(ValidationRejected):
            validate_p01_inventory(candidate)
        candidate = copy.deepcopy(manifest)
        candidate["h08ChangedPaths"].append(
            "docs/acc01-iam-p01-h07-source-delta.json"
        )
        with self.assertRaises(ValidationRejected):
            validate_p01_inventory(candidate)

    def test_owner_source_gates_only_stops_before_any_deployment_path(self):
        source = (ROOT / "scripts/iam-p01-h08-owner.ps1").read_text("utf-8")
        branch = source.split("if ($SourceGatesOnly) {", 1)[1].split(
            "} elseif (-not [string]::IsNullOrWhiteSpace($RunDirectory))", 1
        )[0]
        stages = (
            "SourceIntegrity", "Preservation", "Application", "Boundaries",
            "Contracts", "MemoryHTTP", "Domain", "Console",
        )
        positions = [branch.index("'" + stage + "'") for stage in stages]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("return", branch)
        self.assertNotIn("docker image inspect", branch)
        self.assertNotIn("-Stage','Prepare", branch)

    def test_upgrade_candidate_boundaries_and_run_capture_are_not_007_stale(self):
        owner = (ROOT / "scripts/iam_p01_isolated_owner.py").read_text("utf-8")
        self.assertIn(
            'require_permission_successor=(target_revision in {"acc01_007", "acc01_008"})',
            owner,
        )
        self.assertIn(
            'if target_revision == "acc01_008":\n                with audit_reader',
            owner,
        )
        self.assertIn('self.value["revision"] = "acc01_008"', owner)
        preparation = (ROOT / "scripts/iam_p01_preparation.py").read_text("utf-8")
        self.assertIn("upgrade-[a-z0-9-]+", preparation)
        sql = (ROOT / "scripts/iam_p01_h06_sql_validation.py").read_text("utf-8")
        self.assertIn('"artifacts-published", "upgraded-to-008"', sql)
        wrapper = (ROOT / "scripts/iam-p01-h08-owner.ps1").read_text("utf-8")
        self.assertIn("Matches[0].Groups[3]", wrapper)
        self.assertIn("Always re-run the read-only regression", wrapper)

    def test_hash_pinned_007_preserves_006_and_historical_policy_bytes(self):
        sql = successor.verified_successor()
        self.assertIn("IS DISTINCT FROM 'acc01_006'", sql)
        self.assertNotIn("ALTER POLICY", sql)
        self.assertNotIn("DROP POLICY", sql)
        self.assertNotIn("GRANT SELECT", sql)
        self.assertNotIn("CREATE ROLE", sql)
        self.assertNotIn("BYPASSRLS", sql)
        self.assertIn(
            "FROM PUBLIC,eaag_s03_identity,eaag_fp005_management,eaag_fp005_operator",
            sql,
        )
        path = ROOT / "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         "62eb5dc2be0b02fa2c17438c54625f7004de94814e56d451774934afb38407f1")

    def test_corrected_policy_is_exact_and_unknowns_fail_closed(self):
        expression = successor_policy_expression()
        self.assertEqual(policy_form(expression), "PINNED_IAM_PLATFORM_INSERT_V2")
        # PostgreSQL deparses IN as = ANY(ARRAY[...]); both have the same AST.
        self.assertEqual(policy_tree("action IN ('a','b')"),
                         policy_tree("(action)::text = ANY(ARRAY['a'::text,'b'::text])"))
        for candidate_expression in (
            expression.replace("'iam-p01'", "'other-reason'"),
            expression + " OR true",
            expression.replace("organization_id IS NULL", "organization_id IS NOT NULL"),
            "arbitrary_function()",
        ):
            self.assertEqual(policy_form(candidate_expression), "UNKNOWN")
        self.assertEqual(row_policy_decision([{
            "appliesToWriter": True, "command": "a", "permissive": True,
            "form": "PINNED_IAM_PLATFORM_INSERT_V2",
        }], "role-assignment")["decision"], "UNKNOWN")

    def test_read_policy_forms_resolve_without_collapsing_expression_semantics(self):
        self.assertEqual(policy_form(
            "(((scope_type)::text = 'platform'::text) AND (organization_id IS NULL))"
        ), "PINNED_PLATFORM_SELECT")
        self.assertEqual(policy_form(
            "((organization_id)::text = NULLIF(current_setting("
            "'eaag.organization_id'::text,true),''::text))"
        ), "PINNED_ORGANIZATION_SCOPE_EQUALITY")
        self.assertEqual(policy_form(
            "scope_type='platform' OR organization_id IS NULL"
        ), "UNKNOWN")

    def test_closed_policy_fixtures_cover_roles_types_and_invalid_scopes(self):
        for role, expected in (("eaag_fp005_operator", 1), ("eaag_fp005_management", 6),
                               ("eaag_s03_identity", 0)):
            cases = policy_cases(role)
            self.assertEqual(sum(allowed for _, allowed in cases), expected)
            self.assertTrue(any(row["schema_version"] == "v1alpha2" and not allowed
                                for row, allowed in cases))
            self.assertTrue(any(row["scope_type"] == "workspace" and not allowed
                                for row, allowed in cases))

    def test_fresh_installer_order_and_007_runtime_readiness(self):
        source = (ROOT / "scripts/acc01_migrate.py").read_text("utf-8")
        self.assertLess(source.index('_advance_acc01_ledger(connection, "acc01_005", "acc01_006")'),
                        source.index('diagnostic("migration-acc01-007")'))
        self.assertLess(source.index('diagnostic("migration-acc01-007")'),
                        source.index('diagnostic("installer-attestation-installation")'))
        from eaag_persistence.acc01_target import IAM_P01_REVISION, verify_iam_permission_envelope
        self.assertEqual(IAM_P01_REVISION, "acc01_008")
        connection = Mock()
        connection.exec_driver_sql.return_value.scalar_one.return_value = False
        with self.assertRaises(AuthorizationDenied):
            verify_iam_permission_envelope(connection)
        connection.exec_driver_sql.return_value.scalar_one.return_value = True
        verify_iam_permission_envelope(connection)

    def ownership(self):
        value = plan("a" * 64, "postgres@sha256:" + "b" * 64)
        value["port"] = 32779
        value["clusterId"] = "12345678901234567"
        return value

    def test_upgrade_positive_no_commit_and_no_old_target_adoption(self):
        value = self.ownership()
        connection = Mock()
        connection.engine.url = URL.create(
            "postgresql+psycopg", username="nexus_validation_owner",
            host="127.0.0.1", port=value["port"], database=value["database"],
        )
        identity = (value["database"], "nexus_validation_owner", "nexus_validation_owner",
                    value["clusterId"], value["marker"], 170007)
        connection.exec_driver_sql.side_effect = [
            SimpleNamespace(one=lambda: identity),
            SimpleNamespace(all=lambda: [(value["runId"], value["clusterId"])]),
            SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: ["acc01_006"])),
            Mock(),
        ]
        connection.execute.return_value.rowcount = 1
        with patch("isolated_validation_docker.verify_all") as verify, \
                patch.object(successor, "verify_permission_successor") as readiness:
            successor.apply_isolated_successor(connection, value)
            verify.assert_called_once_with(value)
            readiness.assert_called_once_with(connection)
        connection.commit.assert_not_called()
        connection.rollback.assert_not_called()
        for run in successor.PRESERVED_RUNS:
            value = self.ownership()
            value["runId"] = run
            with patch("isolated_validation.validate_plan"), \
                    patch("isolated_validation_docker.verify_all") as verify:
                with self.assertRaises(AuthorizationDenied):
                    successor.apply_isolated_successor(Mock(), value)
                verify.assert_not_called()

    def test_upgrade_rejects_non006_before_sql_application(self):
        value = self.ownership()
        connection = Mock()
        connection.engine.url = URL.create(
            "postgresql+psycopg", username="nexus_validation_owner",
            host="127.0.0.1", port=value["port"], database=value["database"],
        )
        connection.exec_driver_sql.side_effect = [
            SimpleNamespace(one=lambda: (value["database"], "nexus_validation_owner",
                "nexus_validation_owner", value["clusterId"], value["marker"], 170007)),
            SimpleNamespace(all=lambda: [(value["runId"], value["clusterId"])]),
            SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: ["acc01_007"])),
        ]
        with patch("isolated_validation_docker.verify_all"), \
                patch.object(successor, "verified_successor") as sql:
            with self.assertRaises(AuthorizationDenied):
                successor.apply_isolated_successor(connection, value)
            sql.assert_not_called()


if __name__ == "__main__":
    unittest.main()
