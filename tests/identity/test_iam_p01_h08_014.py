"""H08/014 offline PostgreSQL RCA, fixture collision and diagnostics regressions.

Synthetic SQLSTATE/exception/transaction fixtures and source assertions only; no
Docker, live PostgreSQL, SQL execution, credential or preserved-target access.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import iam_p01_authorization_successor as authorization_successor
import iam_p01_permission_successor as permission_successor
from eaag_domain.errors import AuthorizationDenied
from iam_p01_postgresql_validation import workspace_fixture_plan
from iam_p01_pg_diagnostics import (
    DIAGNOSTICS_FILENAME, SCHEMA_VERSION, PostgreSQLValidationDiagnostics,
    write_diagnostics_file,
)
from isolated_validation import plan

PWSH = shutil.which("pwsh")
HARNESS = ROOT / "tests" / "identity" / "iam_p01_h08_013_orchestration_harness.ps1"
FAILED_013_RUN = "nexus-val-46b252d83ee541b2ad6a6ca16b03dac8"
VALIDATOR = ROOT / "scripts" / "iam_p01_postgresql_validation.py"
SCHEMA_SQL = ROOT / "infrastructure/database/migrations/versions/s02_001_organization.sql"


class SyntheticDBAPIError(Exception):
    def __init__(self, *, sqlstate="23505", schema="organization", table="workspaces",
                 constraint="workspaces_pkey", message="duplicate key value", context=""):
        super().__init__(message)
        self.orig = SimpleNamespace(diag=SimpleNamespace(
            sqlstate=sqlstate, schema_name=schema, table_name=table,
            constraint_name=constraint, message_primary=message, context=context,
        ))


class FakeTransaction:
    def __init__(self, fail_rollback=False):
        self.rolled_back = False
        self.committed = False
        self.fail_rollback = fail_rollback

    def rollback(self):
        self.rolled_back = True
        if self.fail_rollback:
            raise RuntimeError("rollback-secret-material")

    def commit(self):
        self.committed = True


class FakeConnection:
    def __init__(self, transaction):
        self.transaction = transaction
        self.closed = False

    def begin(self):
        return self.transaction

    def close(self):
        self.closed = True


class FakeEngine:
    def __init__(self, fail_rollback=False):
        self.transaction = FakeTransaction(fail_rollback=fail_rollback)
        self.connection = FakeConnection(self.transaction)

    def connect(self):
        return self.connection


def legacy_duplicate_workspace_rows(prefix, org, foreign_org, actor, operator):
    """The pre-H08/014 shape: primary IDs reused by the foreign organization."""
    root, child = prefix + "root", prefix + "child"
    return [
        {"workspace_id": root, "organization_id": org, "parent_workspace_id": None,
         "owner_id": actor, "status": "active"},
        {"workspace_id": child, "organization_id": org, "parent_workspace_id": root,
         "owner_id": actor, "status": "active"},
        {"workspace_id": root, "organization_id": foreign_org, "parent_workspace_id": None,
         "owner_id": operator, "status": "suspended"},
        {"workspace_id": child, "organization_id": foreign_org, "parent_workspace_id": root,
         "owner_id": operator, "status": "active"},
    ]


def insert_workspace_rows_with_primary_key(rows, diagnostics):
    """Offline model of organization.workspaces PRIMARY KEY(workspace_id)."""
    seen = set()
    with diagnostics.transaction(FakeEngine(), phase="fixture-init"):
        for row in rows:
            if row["workspace_id"] in seen:
                raise SyntheticDBAPIError(message="duplicate key value violates unique constraint")
            seen.add(row["workspace_id"])


class H08_014RootCauseTests(unittest.TestCase):
    def test_confirmed_workspace_primary_key_and_fixed_fixture_plan(self):
        schema = SCHEMA_SQL.read_text("utf-8")
        self.assertIn("workspace_id varchar(128) PRIMARY KEY", schema)
        self.assertIn("CONSTRAINT workspace_scoped_key UNIQUE (organization_id, workspace_id)", schema)
        for path in (ROOT / "infrastructure/database/migrations/versions").glob("*.sql"):
            source = path.read_text("utf-8")
            self.assertNotIn("DROP CONSTRAINT workspaces_pkey", source, path.name)
            self.assertNotIn("DROP CONSTRAINT workspace_scoped_key", source, path.name)
        prefix = "iv-" + "a" * 32 + "-"
        org, foreign_org = prefix + "org", prefix + "foreign"
        actor, operator = prefix + "actor", prefix + "operator"
        fixed = workspace_fixture_plan(prefix, org, foreign_org, actor, operator)
        rows = fixed["rows"]
        ids = [row["workspace_id"] for row in rows]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 4)
        by_id = {row["workspace_id"]: row for row in rows}
        self.assertEqual(by_id[fixed["primaryRoot"]]["organization_id"], org)
        self.assertEqual(by_id[fixed["primaryChild"]]["parent_workspace_id"], fixed["primaryRoot"])
        self.assertEqual(by_id[fixed["foreignRoot"]]["status"], "suspended")
        self.assertEqual(by_id[fixed["foreignChild"]]["parent_workspace_id"], fixed["foreignRoot"])
        self.assertEqual(by_id[fixed["foreignChild"]]["organization_id"], foreign_org)
        source = VALIDATOR.read_text("utf-8")
        self.assertIn("workspace_fixture_plan(prefix, org, foreign_org, actor, operator)", source)
        self.assertNotIn("for selected_org in (org, foreign_org):", source)

    def test_before_and_after_reproduction_offline(self):
        prefix = "iv-" + "b" * 32 + "-"
        org, foreign_org = prefix + "org", prefix + "foreign"
        actor, operator = prefix + "actor", prefix + "operator"
        legacy = legacy_duplicate_workspace_rows(prefix, org, foreign_org, actor, operator)
        legacy_diag = PostgreSQLValidationDiagnostics(
            run_id="nexus-val-" + "b" * 32, candidate_sha256="a" * 64)
        legacy_diag.mark_database_operations()
        legacy_diag.begin("fixture-init.transaction", phase="fixture-init",
                          fixture_phase="workspaces", operation="fixture-insert",
                          expected="accepted")
        with self.assertRaises(SyntheticDBAPIError) as before:
            insert_workspace_rows_with_primary_key(legacy, legacy_diag)
        report = legacy_diag.failure_report(before.exception)
        self.assertEqual(report["sqlstate"], "23505")
        self.assertEqual(report["failureClassification"], "conflict")
        self.assertEqual(report["transactionOutcome"], "rolled_back")

        fixed = workspace_fixture_plan(prefix, org, foreign_org, actor, operator)["rows"]
        fixed_diag = PostgreSQLValidationDiagnostics(
            run_id="nexus-val-" + "b" * 32, candidate_sha256="a" * 64)
        fixed_diag.mark_database_operations()
        fixed_diag.begin("fixture-init.transaction", phase="fixture-init",
                         fixture_phase="workspaces", operation="fixture-insert",
                         expected="accepted")
        insert_workspace_rows_with_primary_key(fixed, fixed_diag)
        fixed_diag.complete()
        success = fixed_diag.success_report()
        self.assertEqual(success["status"], "passed")
        self.assertIn("fixture-init.transaction", success["completedCheckIds"])


class H08_014DiagnosticsTests(unittest.TestCase):
    def test_structured_23505_diagnostic_catalog_allowlist_and_counts(self):
        diag = PostgreSQLValidationDiagnostics(
            run_id="nexus-val-" + "c" * 32, candidate_sha256="d" * 64,
            installed_revision="acc01_008")
        diag.mark_database_operations()
        diag.begin("attestation.file-and-profile", phase="attestation",
                   operation="target-verification", expected="accepted")
        diag.complete()
        diag.begin("fixture-init.transaction", phase="fixture-init",
                   fixture_phase="workspaces", operation="fixture-insert",
                   expected="accepted")
        engine = FakeEngine()
        error = SyntheticDBAPIError(
            message="duplicate key secret-token-23505",
            context='SQL statement "SELECT secret-param-value"',
        )
        with self.assertRaises(SyntheticDBAPIError):
            with diag.transaction(engine, phase="fixture-init"):
                diag.set_fixture_phase("workspaces")
                raise error
        report = diag.failure_report(error)
        self.assertEqual(report["schemaVersion"], SCHEMA_VERSION)
        self.assertEqual(report["stageId"], "PostgreSQL")
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["runId"], "nexus-val-" + "c" * 32)
        self.assertEqual(report["candidateSha256"], "d" * 64)
        self.assertEqual(report["installedRevision"], "acc01_008")
        self.assertEqual(report["completedCheckIds"], ["attestation.file-and-profile"])
        self.assertEqual(report["completedCheckCount"], 1)
        self.assertEqual(report["failedCheckId"], "fixture-init.transaction")
        self.assertEqual(report["fixtureInitializationPhase"], "workspaces")
        self.assertEqual(report["operationCategory"], "fixture-insert")
        self.assertEqual(report["expectedOutcomeCategory"], "accepted")
        self.assertEqual(report["observedOutcomeCategory"], "database-rejected")
        self.assertEqual(report["failureClassification"], "conflict")
        self.assertEqual(report["sqlstate"], "23505")
        self.assertEqual(report["catalogObject"], {
            "schema": "organization", "table": "workspaces",
            "constraint": "workspaces_pkey",
        })
        self.assertEqual(report["transactionOutcome"], "rolled_back")
        self.assertTrue(report["redaction"]["rawExceptionExcluded"])
        self.assertFalse(report["productionAllowed"])
        self.assertTrue(engine.transaction.rolled_back)
        self.assertFalse(engine.transaction.committed)
        self.assertEqual(report["diagnostic"]["rawExceptionExcluded"], True)
        self.assertEqual(report["diagnostic"]["sqlAndParameterValuesExcluded"], True)
        serialized = PostgreSQLValidationDiagnostics.serialize(report)
        for secret in ("secret-token-23505", "secret-param-value", "SELECT", "password"):
            self.assertNotIn(secret, serialized)

    def test_fixture_collision_and_duplicate_operation_classification(self):
        # Duplicate-operation/replay conflict stays an expected rejected conflict.
        diag = PostgreSQLValidationDiagnostics(
            run_id="nexus-val-" + "e" * 32, candidate_sha256="f" * 64)
        diag.mark_database_operations()
        diag.begin("application.enrollment-rollback-regressions",
                   phase="application-scenarios", operation="rollback-regression",
                   expected="rejected")
        engine = FakeEngine()
        error = SyntheticDBAPIError(
            schema="audit", table="events", constraint="events_audit_event_id_key",
            message="conflicting IAM Audit identity",
        )
        with self.assertRaises(SyntheticDBAPIError):
            with diag.transaction(engine, phase="application-scenarios"):
                raise error
        report = diag.failure_report(error)
        self.assertEqual(report["expectedOutcomeCategory"], "rejected")
        self.assertEqual(report["observedOutcomeCategory"], "database-rejected")
        self.assertEqual(report["failureClassification"], "conflict")
        self.assertEqual(report["catalogObject"], {
            "schema": "audit", "table": "events",
            "constraint": "events_audit_event_id_key",
        })
        self.assertEqual(report["transactionOutcome"], "rolled_back")
        source = ROOT / "scripts/iam_p01_postgresql_validation.py"
        text = source.read_text("utf-8")
        self.assertIn('(operator_engine, {}, True, "23505")', text)

    def test_diagnostic_redaction_and_secret_exclusion(self):
        diag = PostgreSQLValidationDiagnostics(
            run_id="nexus-val-" + "1" * 32, candidate_sha256="2" * 64)
        diag.begin("application.foreign-tenant-denial", phase="application-scenarios",
                   operation="authorization-denial", expected="denied-expected")
        context = (
            "PL/pgSQL function governance.iam_p01_enroll_platform(text,text,text) line 28 at SQL statement\n"
            "PL/pgSQL function secret.injected_function(text) line 7 at RAISE\n"
            'SQL statement "SELECT \'synthetic-secret-password\' FROM secret.secret_table"'
        )
        error = SyntheticDBAPIError(
            sqlstate="42501", schema="secret_schema", table="secret_table",
            constraint="secret_constraint", message="permission denied secret-key",
            context=context,
        )
        report = diag.failure_report(error)
        self.assertEqual(report["sqlstate"], "42501")
        self.assertEqual(report["failureClassification"], "authorization_denied")
        self.assertIsNone(report["catalogObject"])
        self.assertIsNone(report["diagnostic"]["deniedObject"])
        self.assertEqual(len(report["diagnostic"]["functionContext"]), 1)
        self.assertEqual(report["diagnostic"]["functionContext"][0]["function"],
                         "governance.iam_p01_enroll_platform")
        serialized = PostgreSQLValidationDiagnostics.serialize(report)
        for secret in ("secret_schema", "secret_table", "secret_constraint", "secret-key",
                       "synthetic-secret-password", "secret.injected_function", "SELECT"):
            self.assertNotIn(secret, serialized)
        allowed = diag.failure_report(SyntheticDBAPIError(
            message="duplicate key secret-key", context="",
        ))
        self.assertEqual(allowed["catalogObject"], {
            "schema": "organization", "table": "workspaces",
            "constraint": "workspaces_pkey",
        })
        self.assertNotIn("secret-key", PostgreSQLValidationDiagnostics.serialize(allowed))

    def test_fail_closed_transaction_outcome_and_diagnostics_never_mask_primary(self):
        diag = PostgreSQLValidationDiagnostics()
        engine = FakeEngine(fail_rollback=True)
        diag.begin("fixture-init.transaction", phase="fixture-init",
                   fixture_phase="workspaces", operation="fixture-insert",
                   expected="accepted")
        primary = SyntheticDBAPIError(message="secret primary")
        with self.assertRaises(SyntheticDBAPIError) as caught:
            with diag.transaction(engine, phase="fixture-init"):
                raise primary
        self.assertIs(caught.exception, primary)
        report = diag.failure_report(primary)
        self.assertEqual(report["transactionOutcome"], "rollback_indeterminate")
        self.assertEqual(report["rollbackFailureCategory"], "RuntimeError")
        self.assertNotIn("rollback-secret-material",
                         PostgreSQLValidationDiagnostics.serialize(report))

        class ExplodingError(Exception):
            @property
            def diagnostic(self):
                raise RuntimeError("diagnostic property secret")

            @property
            def orig(self):
                raise RuntimeError("orig property secret")

        exploded = diag.failure_report(ExplodingError("raw-secret-message"))
        self.assertEqual(exploded["status"], "failed")
        self.assertEqual(exploded["failureClassification"], "unexpected_failure")
        self.assertIsNone(exploded["sqlstate"])
        self.assertFalse(exploded["productionAllowed"])
        serialized = PostgreSQLValidationDiagnostics.serialize(exploded)
        self.assertNotIn("raw-secret-message", serialized)
        self.assertNotIn("diagnostic property secret", serialized)

        with patch("iam_p01_pg_diagnostics.sanitized_postgresql_diagnostic",
                   side_effect=RuntimeError("sanitizer-secret")):
            fallback = diag.failure_report(primary)
        self.assertTrue(fallback["diagnostic"]["rawExceptionExcluded"])
        self.assertNotIn("sanitizer-secret", PostgreSQLValidationDiagnostics.serialize(fallback))

        with tempfile.TemporaryDirectory(prefix="h08-014-diag-write-") as directory:
            missing_parent = Path(directory) / "missing" / "postgresql-validation.json"
            self.assertIsNone(write_diagnostics_file(missing_parent, fallback))

    def test_validator_failure_writes_sanitized_diagnostics_and_exits_nonzero(self):
        with tempfile.TemporaryDirectory(prefix="h08-014-validator-fail-") as directory:
            base = Path(directory)
            output = base / "postgresql-validation.json"
            completed = subprocess.run(
                [sys.executable, "-B", str(VALIDATOR), "--owner-run",
                 "--attestation", str(base / "missing-attestation.json"),
                 "--secrets", str(base / "missing-secrets"),
                 "--output", str(output),
                 "--approved-audit-body-sha256", "f" * 64,
                 "--approved-authorization-bodies-sha256", "0" * 64,
                 "--approved-max-database-bytes", "1024"],
                capture_output=True, text=True, encoding="utf-8", timeout=120,
                cwd=str(ROOT), env=os.environ.copy(),
            )
            self.assertEqual(completed.returncode, 1)
            self.assertFalse(output.exists())
            diagnostics_path = base / DIAGNOSTICS_FILENAME
            self.assertTrue(diagnostics_path.is_file())
            report = json.loads(diagnostics_path.read_text("utf-8"))
            self.assertEqual(report["schemaVersion"], SCHEMA_VERSION)
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["failedCheckId"], "attestation.file-and-profile")
            self.assertEqual(report["operationCategory"], "target-verification")
            self.assertEqual(report["transactionOutcome"], "not_started")
            self.assertFalse(report["productionAllowed"])
            self.assertIn("rawExceptionExcluded", report["redaction"])
            first_line = completed.stderr.splitlines()[0]
            stderr_report = json.loads(first_line)
            self.assertEqual(stderr_report["status"], "failed")
            self.assertEqual(stderr_report["schemaVersion"], SCHEMA_VERSION)
            for raw in ("missing-attestation.json", "missing-secrets",
                        "008-regular-attestation-required", "1024"):
                self.assertNotIn(raw, completed.stderr)
                self.assertNotIn(raw, diagnostics_path.read_text("utf-8"))
            self.assertIn("ACC-01-IAM-P01 PostgreSQL validation failed closed",
                          completed.stderr)


class H08_014PreservationTests(unittest.TestCase):
    def test_failed_h08_013_run_is_denied_by_preservation_controls(self):
        self.assertIn(FAILED_013_RUN, permission_successor.PRESERVED_RUNS)
        ownership = plan("a" * 64, "postgres@sha256:" + "b" * 64)
        ownership["runId"] = FAILED_013_RUN
        for module, function in (
            (permission_successor, "apply_isolated_successor"),
            (authorization_successor, "apply_authorization_successor"),
        ):
            with self.subTest(module=module.__name__), \
                    patch("isolated_validation.validate_plan"), \
                    patch("isolated_validation_docker.verify_all") as docker:
                with self.assertRaises(AuthorizationDenied):
                    getattr(module, function)(object(), ownership)
                docker.assert_not_called()

    def test_existing_h08_013_orchestration_harness_remains_passing(self):
        if not PWSH:
            self.fail("pwsh is required for offline orchestration tests")
        completed = subprocess.run(
            [PWSH, "-NoProfile", "-File", str(HARNESS)],
            capture_output=True, text=True, encoding="utf-8", timeout=180,
            cwd=str(ROOT),
        )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        report = json.loads(completed.stdout)
        self.assertEqual(report["schemaVersion"], "iam-p01-h08-013-offline-harness-v1")
        self.assertEqual(report["status"], "passed")
        self.assertTrue(report["syntheticFixturesOnly"])
        self.assertFalse(report["productionAllowed"])


if __name__ == "__main__":
    unittest.main()
