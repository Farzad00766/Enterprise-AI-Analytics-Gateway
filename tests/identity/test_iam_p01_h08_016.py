"""H08/016 offline authorization RCA, diagnostics and evidence-tracking tests.

Synthetic driver/SQLSTATE/transaction fixtures and temporary PowerShell child
processes only. No Docker, live PostgreSQL, SQL, credential, browser, runtime
or preserved-target access is performed. Live integration harness validation is
static-only; liveExecuted remains false.
"""
import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
)
from eaag_persistence.acc01_diagnostics import (
    ALLOWED_REJECTION_CATEGORIES,
    DIAGNOSTIC_FUNCTIONS,
    safe_authorization_metadata,
    sanitize_authorization_metadata,
    sanitized_authorization_diagnostic,
)
from eaag_persistence.repositories import database_call
from sqlalchemy.exc import DBAPIError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import iam_p01_authorization_contracts as authorization_contracts  # noqa: E402
import iam_p01_authorization_successor as authorization_successor  # noqa: E402
import iam_p01_h08_live_harness as live_harness  # noqa: E402
import iam_p01_permission_successor as permission_successor  # noqa: E402
from iam_p01_pg_diagnostics import (  # noqa: E402
    DIAGNOSTICS_FILENAME,
    SCHEMA_VERSION,
    PostgreSQLValidationDiagnostics,
)
from isolated_validation import ValidationRejected, plan  # noqa: E402

SQL_006 = ROOT / "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql"
SQL_007 = ROOT / "deployments/local/acc01/migrations/acc01_007_iam_p01_permission_boundary.sql"
SQL_008 = ROOT / "deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql"
H08_015_ARCHIVE = ROOT / "docs/acc01-iam-p01-h08-015-source-delta.json"
H08_016_MANIFEST = ROOT / "docs/acc01-iam-p01-source-delta.json"
VALIDATOR = ROOT / "scripts/iam_p01_postgresql_validation.py"
ISOLATED_OWNER = ROOT / "scripts/iam-p01-isolated-owner.ps1"
H08_OWNER = ROOT / "scripts/iam-p01-h08-owner.ps1"
OUTPUT_CONTRACT = ROOT / "scripts/iam-p01-output-contract.ps1"
RUNNER = ROOT / "scripts/acc01-iam-p01-owner-validation.ps1"
H08_015_CANDIDATE = (
    "f39cd291318d6214317d698a96b8ea9132cb3557764acae66f3cf4ce5d8cfa4b"
)
FAILED_H08_015_RUN = "nexus-val-16756fc1113e4ac29e41eb43fcb8fe90"
FAILED_H08_014_RUN = "nexus-val-74e789dd49884f4e964a03cb81fe2ac6"
PWSH = shutil.which("pwsh")
TARGETED_OWNER_RUNNER = ROOT / "scripts/iam-p01-h08-targeted-owner.ps1"
TARGETED_OWNER_HARNESS = (
    ROOT / "tests/identity/iam_p01_h08_016_targeted_owner_harness.ps1"
)
EXPECTED_NARROW_GRANT = (
    "GRANT EXECUTE ON FUNCTION governance.subject_is_managed(text) TO eaag_s02_owner;"
)


class SyntheticDriverError(Exception):
    """Structural synthetic driver error; raw text is never safe output."""

    def __init__(self, sqlstate, message="raw-driver-secret-message"):
        super().__init__(message)
        self.sqlstate = sqlstate
        self.diag = SimpleNamespace(
            sqlstate=sqlstate, message_primary=message,
            context="PL/pgSQL function secret.injected_function() line 1 at RAISE",
            schema_name=None, table_name=None, constraint_name=None,
        )


def synthetic_dbapi_error(sqlstate="42501", primary=None, context=""):
    if primary is None:
        primary = "permission denied for function subject_is_managed"
    driver = SyntheticDriverError(sqlstate, primary)
    driver.diag.context = context or (
        "PL/pgSQL function governance.subject_is_managed(text) line 5 at RETURN\n"
        "PL/pgSQL function identity.managed_disable_guard() line 3 at IF\n"
        'SQL statement "UPDATE identity.principals SET display_name=\'secret-sql\'"'
    )
    return DBAPIError(
        "SELECT secret_table FROM secret_schema",
        {"secret": "parameter-secret"},
        driver, True,
    )


class FakeTransaction:
    def __init__(self, *, fail_rollback=False, fail_commit=False):
        self.fail_rollback = fail_rollback
        self.fail_commit = fail_commit
        self.committed = False
        self.rolled_back = False

    def rollback(self):
        self.rolled_back = True
        if self.fail_rollback:
            raise RuntimeError("rollback-secret-material")

    def commit(self):
        self.committed = True
        if self.fail_commit:
            raise RuntimeError("commit-secret-material")


class FakeConnection:
    def __init__(self, transaction):
        self.transaction = transaction
        self.closed = False

    def begin(self):
        return self.transaction

    def close(self):
        self.closed = True


class FakeEngine:
    def __init__(self, transaction=None):
        self.transaction = transaction or FakeTransaction()
        self.connection = FakeConnection(self.transaction)

    def connect(self):
        return self.connection


class H08_016RootCauseAndAuthorizationTests(unittest.TestCase):
    def test_frozen_migrations_and_h08_015_archive_are_exact(self):
        frozen = {
            "acc01_001_runtime_reads.sql":
                "f35da44b2399558cbec0498bf67391644d6f8a39f159d1da012bc7e5e9e06a3f",
            "acc01_002_membership_execute.sql":
                "77f4aa4144c335d4dd66408929c9ea2bc79b1a131dd6e35320e5f28964402486",
            "acc01_003_organization_hierarchy.sql":
                "d8c806ecb421fe877709e242ed689cb86efbab91e1e71a9a4d19ebe2afc44067",
            "acc01_004_workspace_initial_administration.sql":
                "4afb9f94420222ef43a3ffbb463119f0905f5707416b785d54809c98672325e0",
            "acc01_005_principal_discovery.sql":
                "dfdd012e1865268636c2f039c3db3ec811c1a91ddb44ead2bac0281812ce776d",
            "acc01_006_iam_p01_primitives.sql":
                "62eb5dc2be0b02fa2c17438c54625f7004de94814e56d451774934afb38407f1",
            "acc01_007_iam_p01_permission_boundary.sql":
                "40bd174620eb59f9ccb6a4c19da973758734d4b1de78bbbfaaf7b90fbdfb8ceb",
        }
        for name, digest in frozen.items():
            path = ROOT / "deployments/local/acc01/migrations" / name
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
        self.assertEqual(
            hashlib.sha256(H08_015_ARCHIVE.read_bytes()).hexdigest(),
            H08_015_CANDIDATE,
        )
        archive = json.loads(H08_015_ARCHIVE.read_text("utf-8"))
        self.assertEqual(archive["schemaVersion"], "iam-p01-h08-015-source-v1")
        self.assertEqual(archive["totalTaskPaths"], 178)
        self.assertFalse(archive["runtimeValidationExecuted"])

    def test_narrow_subject_is_managed_grant_and_postcondition_preserve_guard(self):
        sql = SQL_008.read_text("utf-8")
        self.assertEqual(sql.count(EXPECTED_NARROW_GRANT), 1)
        self.assertIn(
            "has_function_privilege('eaag_s02_owner',"
            "'governance.subject_is_managed(text)','EXECUTE')",
            sql,
        )
        self.assertIn(
            "a.grantee=0 AND a.privilege_type='EXECUTE'",
            sql,
        )
        self.assertNotIn("GRANT ALL ON FUNCTION", sql)
        self.assertNotIn("GRANT EXECUTE ON ALL FUNCTIONS", sql)
        self.assertNotIn(
            "GRANT EXECUTE ON FUNCTION governance.subject_is_managed(text) TO PUBLIC",
            sql,
        )
        self.assertIn(
            "OR (p_command->'preferences') - ARRAY['locale','timezone'] <> '{}'::jsonb",
            sql,
        )
        self.assertNotIn(
            "OR p_command->'preferences' - ARRAY['locale','timezone']",
            sql,
        )
        coordination = (
            ROOT / "infrastructure/database/migrations/versions/s041_001_coordination.sql"
        ).read_text("utf-8")
        self.assertIn(
            "NEW.status IS DISTINCT FROM OLD.status AND current_user<>'eaag_s041_identity_cap'",
            coordination,
        )
        self.assertIn(
            "AND governance.subject_is_managed(OLD.principal_id) THEN",
            coordination,
        )
        self.assertIn(
            "RAISE EXCEPTION 'coordinated Identity path required' USING ERRCODE='42501';",
            coordination,
        )
        self.assertIn(
            "GRANT EXECUTE ON FUNCTION governance.subject_is_managed(text) "
            "TO eaag_s03_identity,eaag_s041_identity_cap;",
            coordination,
        )
        self.assertNotIn(
            "GRANT EXECUTE ON FUNCTION governance.subject_is_managed(text) "
            "TO eaag_s02_owner;",
            coordination,
        )
        self.assertIn("LANGUAGE plpgsql SECURITY INVOKER", coordination)
        self.assertNotIn("BYPASSRLS", sql)

    def test_source_contract_enforces_exact_grant_and_rejects_broadening(self):
        candidate, sql = authorization_contracts.validate_source()
        self.assertEqual(candidate, hashlib.sha256(H08_016_MANIFEST.read_bytes()).hexdigest())
        self.assertIn(EXPECTED_NARROW_GRANT, sql)
        for path in (
            ROOT / "deployments/local/acc01/iam-p01-authorization-sources.json",
            ROOT / "deployments/local/acc01/migration-sources.json",
        ):
            self.assertIn(hashlib.sha256(SQL_008.read_bytes()).hexdigest(),
                          path.read_text("utf-8"))
        with patch(
            "iam_p01_isolated_owner.p01_candidate_identity", return_value="a" * 64,
        ), patch(
            "iam_p01_authorization_successor.verified_authorization_successor",
            return_value=sql + (
                "\nGRANT EXECUTE ON FUNCTION governance.subject_is_managed(text) "
                "TO PUBLIC;\n"
            ),
        ):
            with self.assertRaises(ValidationRejected) as raised:
                authorization_contracts.validate_source()
            self.assertEqual(str(raised.exception), "008-subject-managed-narrow-grant")
        with patch(
            "iam_p01_isolated_owner.p01_candidate_identity", return_value="a" * 64,
        ), patch(
            "iam_p01_authorization_successor.verified_authorization_successor",
            return_value=sql.replace(EXPECTED_NARROW_GRANT, ""),
        ):
            with self.assertRaises(ValidationRejected) as raised:
                authorization_contracts.validate_source()
            self.assertEqual(str(raised.exception), "008-source-authorization-contract")

    def test_positive_and_negative_authorization_regression_model(self):
        class SyntheticDenied(Exception):
            pass

        class GuardModel:
            """Closed model of planner-evaluated invoker trigger and root SQL."""

            def __init__(self, *, root_grant):
                self.grants = {
                    "governance.subject_is_managed": {
                        "eaag_s03_identity", "eaag_s041_identity_cap",
                    },
                }
                if root_grant:
                    self.grants["governance.subject_is_managed"].add("eaag_s02_owner")
                self.managed = {"managed-subject": True, "unmanaged-subject": False}
                self.profiles = {
                    "managed-subject": {
                        "display_name": "Original", "locale": "en",
                        "business_timezone": "UTC", "status": "active", "version": 1,
                    },
                }

            def subject_is_managed(self, role, subject):
                if role not in self.grants["governance.subject_is_managed"]:
                    raise SyntheticDenied("42501")
                return self.managed[subject]

            def update_profile(self, role, subject, *, display_name, locale, timezone,
                               expected_version):
                # PostgreSQL may evaluate immutable expressions in planner-chosen
                # order, so the invoker trigger's function call is not guaranteed
                # to be skipped when status is unchanged.
                managed = self.subject_is_managed(role, subject)
                principal = self.profiles[subject]
                if principal["status"] != "active":
                    raise SyntheticDenied("42501")
                if principal["version"] != expected_version:
                    raise SyntheticDenied("40001")
                if (principal["display_name"] == display_name
                        and principal["locale"] == locale
                        and principal["business_timezone"] == timezone):
                    raise SyntheticDenied("23514")
                principal.update(
                    display_name=display_name, locale=locale,
                    business_timezone=timezone,
                    version=principal["version"] + 1,
                )
                self.assert_guard_not_denied(role, subject, "active", "active", managed)
                return principal

            def update_status(self, role, subject, new_status):
                managed = self.subject_is_managed(role, subject)
                principal = self.profiles[subject]
                self.assert_guard_not_denied(
                    role, subject, principal["status"], new_status, managed,
                )
                principal["status"] = new_status
                principal["version"] += 1
                return principal

            @staticmethod
            def assert_guard_not_denied(role, subject, old_status, new_status, managed):
                if (old_status != new_status
                        and role != "eaag_s041_identity_cap"
                        and managed):
                    raise SyntheticDenied("42501")

        broken = GuardModel(root_grant=False)
        with self.assertRaises(SyntheticDenied) as failed:
            broken.update_profile(
                "eaag_s02_owner", "managed-subject",
                display_name="Updated", locale="fa",
                timezone="Asia/Tehran", expected_version=1,
            )
        self.assertEqual(str(failed.exception), "42501")
        self.assertEqual(broken.profiles["managed-subject"]["version"], 1)

        fixed = GuardModel(root_grant=True)
        updated = fixed.update_profile(
            "eaag_s02_owner", "managed-subject",
            display_name="Updated", locale="fa",
            timezone="Asia/Tehran", expected_version=1,
        )
        self.assertEqual(updated["version"], 2)
        self.assertEqual(updated["business_timezone"], "Asia/Tehran")
        # The guard still refuses a direct managed status change from the root,
        # and the runtime login never receives the function EXECUTE grant.
        with self.assertRaises(SyntheticDenied) as denied:
            fixed.update_status("eaag_s02_owner", "managed-subject", "disabled")
        self.assertEqual(str(denied.exception), "42501")
        self.assertNotIn("eaag_fp005_management",
                         fixed.grants["governance.subject_is_managed"])
        self.assertNotIn("public", fixed.grants["governance.subject_is_managed"])
        capability = fixed.update_status(
            "eaag_s041_identity_cap", "managed-subject", "disabled",
        )
        self.assertEqual(capability["status"], "disabled")
        self.assertIn("eaag_s03_identity",
                      fixed.grants["governance.subject_is_managed"])
        self.assertIn("eaag_s041_identity_cap",
                      fixed.grants["governance.subject_is_managed"])

    def test_failed_h08_015_run_denied_before_docker_sql_and_preserved_records(self):
        self.assertIn(FAILED_H08_015_RUN, permission_successor.PRESERVED_RUNS)
        self.assertIn(FAILED_H08_014_RUN, permission_successor.PRESERVED_RUNS)
        ownership = plan("a" * 64, "postgres@sha256:" + "b" * 64)
        ownership["runId"] = FAILED_H08_015_RUN
        for module, function in (
            (permission_successor, "apply_isolated_successor"),
            (authorization_successor, "apply_authorization_successor"),
        ):
            with self.subTest(module=module.__name__), \
                    patch("isolated_validation.validate_plan"), \
                    patch("isolated_validation_docker.verify_all") as docker:
                with self.assertRaises(AuthorizationDenied):
                    getattr(module, function)(Mock(), ownership)
                docker.assert_not_called()
        owner_source = (ROOT / "scripts/iam_p01_isolated_owner.py").read_text("utf-8")
        self.assertIn("PRESERVED_RUNS | {H08_FAILED_RUN}", owner_source)
        validator = VALIDATOR.read_text("utf-8")
        self.assertIn(
            'run.value["runId"] not in PRESERVED_RUNS | {H08_FAILED_RUN}', validator,
        )
        contracts = (ROOT / "scripts/iam_p01_authorization_contracts.py").read_text(
            "utf-8",
        )
        self.assertIn("run.value[\"runId\"] not in PRESERVED_RUNS | {H08_FAILED_RUN}",
                      contracts)
        manifest = json.loads(H08_016_MANIFEST.read_text("utf-8"))
        self.assertEqual(manifest["schemaVersion"], "iam-p01-h08-018-source-v1")
        self.assertEqual(
            manifest["status"],
            "IAM-P01-H08-018_OFFLINE_VALIDATED_PENDING_TARGETED_LIVE_BROWSER_VALIDATION",
        )
        self.assertEqual(manifest["totalTaskPaths"], 245)
        self.assertEqual(
            manifest["predecessorManifest"],
            "docs/acc01-iam-p01-h08-017-source-delta.json",
        )
        preserved = {row["path"] for row in manifest["preservedFiles"]}
        self.assertIn("docs/acc01-iam-p01-h08-015-source-delta.json", preserved)
        self.assertIn("docs/acc01-iam-p01-h08-016-source-delta.json", preserved)
        self.assertIn("docs/acc01-iam-p01-h08-017-source-delta.json", preserved)

    def test_live_harness_is_static_only_and_refuses_preserved_targets(self):
        report = live_harness.validate_static_contract()
        self.assertEqual(report["schemaVersion"],
                         "iam-p01-h08-live-integration-harness-v1")
        self.assertEqual(report["status"], "static-validated")
        self.assertFalse(report["liveExecuted"])
        self.assertFalse(report["productionAllowed"])
        self.assertFalse(report["engineeringAcceptanceGranted"])
        self.assertEqual(
            report["pinnedPostgresqlImage"],
            "postgres@sha256:"
            "86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd",
        )
        self.assertEqual(report["targetRevision"], "acc01_008")
        self.assertEqual(report["executionModes"],
                         ["static-only", "targeted", "full"])
        self.assertEqual(report["liveExecutionModes"], ["targeted", "full"])
        self.assertGreaterEqual(report["scenarioCount"], 8)
        self.assertGreaterEqual(report["targetedScenarioCount"], 15)
        for scenario_id in (
            "targeted.identity-create",
            "targeted.identity-update-preferences",
            "targeted.catalog-and-trigger-privileges",
            "targeted.negative-trigger-authorization",
            "targeted.negative-platform-authorization",
            "targeted.cross-tenant-denial",
            "targeted.audit-receipt-consistency",
            "targeted.transaction-atomicity",
        ):
            self.assertIn(scenario_id, report["targetedScenarioIds"])
        self.assertIn("application.identity-update-preferences",
                      json.dumps(report["scenarios"]))
        self.assertIn(FAILED_H08_015_RUN, report["preservedTargetsRejected"])
        source = (ROOT / "scripts/iam_p01_h08_live_harness.py").read_text("utf-8")
        tree = ast.parse(source)
        top_level = []
        for node in tree.body:
            if isinstance(node, ast.Import):
                top_level.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                top_level.append(node.module or "")
        for forbidden in ("docker", "psycopg", "sqlalchemy"):
            self.assertFalse(any(item.startswith(forbidden) for item in top_level))
        for fragment in (
            "def run_targeted(", "managed_principal_guard",
            "governance.subject_is_managed(OLD.principal_id)",
            "governance.iam_p01_enroll_platform",
            "PostgreSQLIdentityManagementStore", "fixture_engines",
            "admit_iam_workload", "write_diagnostics_file",
            "targeted-integration-attempt.json", "targeted.transaction-atomicity",
        ):
            self.assertIn(fragment, source)
        with tempfile.TemporaryDirectory(
            prefix="h08-016 preserved ", dir=_approved_temp_root(),
        ) as directory:
            target = Path(directory) / FAILED_H08_015_RUN
            target.mkdir()
            manifest_hash = hashlib.sha256(H08_016_MANIFEST.read_bytes()).hexdigest()
            (target / "ownership.json").write_text(json.dumps({
                "runId": FAILED_H08_015_RUN, "candidateSha256": manifest_hash,
                "revision": "acc01_008", "image": live_harness.PINNED_POSTGRESQL_IMAGE,
                "port": 32775, "database": "nexus_val_" + "1" * 32,
                "marker": "nexus-validation:" + FAILED_H08_015_RUN,
            }), encoding="utf-8")
            with self.assertRaises(ValueError) as raised:
                live_harness._ownership_for_owner(target)
            self.assertEqual(str(raised.exception), "harness-preserved-target-refused")
        if PWSH:
            completed = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts/iam_p01_h08_live_harness.py"),
                 "--static-only"],
                capture_output=True, text=True, encoding="utf-8", timeout=60,
                cwd=str(ROOT),
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(json.loads(completed.stdout)["status"], "static-validated")

    def test_targeted_owner_input_contract_refuses_stale_evidence_and_targets(self):
        from types import SimpleNamespace

        manifest_hash = hashlib.sha256(H08_016_MANIFEST.read_bytes()).hexdigest()
        run_id = "nexus-val-" + "3" * 32
        with tempfile.TemporaryDirectory(
            prefix="h08-016-targeted-input-", dir=_approved_temp_root(),
        ) as directory:
            base = Path(directory)
            run_dir = base / run_id
            run_dir.mkdir()
            credentials = run_dir / "credentials"
            credentials.mkdir()
            for name in (
                "bootstrap", "eaag_s03_identity", "eaag_fp005_management",
                "eaag_fp005_operator", "fixture_coordination", "fixture_dispatch",
            ):
                (credentials / name).write_text("synthetic-placeholder", encoding="utf-8")
            ownership = {
                "runId": run_id, "candidateSha256": manifest_hash,
                "revision": "acc01_008", "image": live_harness.PINNED_POSTGRESQL_IMAGE,
                "port": 32775, "database": "nexus_val_" + "3" * 32,
                "marker": "nexus-validation:" + run_id,
                "clusterId": "12345678901234567",
            }
            (run_dir / "ownership.json").write_text(
                json.dumps(ownership), encoding="utf-8",
            )
            (run_dir / "attestation.json").write_text(json.dumps({
                "schemaVersion": "iam-p01-isolated-attestation-v1",
                "profile": "nexus-isolated-validation-v1",
                "taskId": run_id, "database": ownership["database"],
                "port": 32775, "clusterId": "12345678901234567",
                "marker": ownership["marker"], "revision": "acc01_008",
                "candidateSha256": manifest_hash, "productionAllowed": False,
                "ownerRole": "nexus_validation_owner", "ownerSecret": "bootstrap",
                "runtimeRoles": [
                    "eaag_s03_identity", "eaag_fp005_management",
                    "eaag_fp005_operator",
                ],
            }), encoding="utf-8")
            output = base / "targeted.json"
            args = SimpleNamespace(
                owner_run=True, directory=str(run_dir), secrets=str(credentials),
                output=str(output),
                approved_audit_body_sha256="f" * 64,
                approved_authorization_bodies_sha256="0" * 64,
                approved_max_database_bytes=536870912,
            )
            validated = live_harness._validate_owner_inputs(args, ROOT)
            self.assertEqual(validated["output"], output)
            self.assertEqual(validated["attemptPath"],
                             run_dir / "targeted-integration-attempt.json")

            (run_dir / "targeted-integration-attempt.json").write_text(
                "{}", encoding="utf-8",
            )
            with self.assertRaises(ValueError) as raised:
                live_harness._validate_owner_inputs(args, ROOT)
            self.assertEqual(str(raised.exception), "harness-fresh-target-required")
            (run_dir / "targeted-integration-attempt.json").unlink()

            output.write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError) as raised:
                live_harness._validate_owner_inputs(args, ROOT)
            self.assertEqual(str(raised.exception), "harness-fresh-output-required")
            output.unlink()

            (base / "postgresql-validation-diagnostics.json").write_text(
                "{}", encoding="utf-8",
            )
            with self.assertRaises(ValueError) as raised:
                live_harness._validate_owner_inputs(args, ROOT)
            self.assertEqual(str(raised.exception),
                             "harness-fresh-diagnostics-required")
            (base / "postgresql-validation-diagnostics.json").unlink()

            invalid = SimpleNamespace(**{
                **vars(args), "approved_audit_body_sha256": "stale",
            })
            with self.assertRaises(ValueError) as raised:
                live_harness._validate_owner_inputs(invalid, ROOT)
            self.assertEqual(str(raised.exception),
                             "harness-explicit-owner-approvals-required")

    def test_targeted_cli_fail_closed_before_live_connection_on_missing_target(self):
        with tempfile.TemporaryDirectory(
            prefix="h08-016-targeted-cli-", dir=_approved_temp_root(),
        ) as directory:
            base = Path(directory)
            missing = base / "missing-run"
            output = base / "targeted.json"
            completed = subprocess.run(
                [
                    sys.executable, "-B",
                    str(ROOT / "scripts/iam_p01_h08_live_harness.py"),
                    "--owner-run", "--scenario-set", "targeted",
                    "--directory", str(missing), "--output", str(output),
                    "--approved-audit-body-sha256", "f" * 64,
                    "--approved-authorization-bodies-sha256", "0" * 64,
                    "--approved-max-database-bytes", "536870912",
                ],
                capture_output=True, text=True, encoding="utf-8", timeout=120,
                cwd=str(ROOT),
            )
            self.assertEqual(completed.returncode, 1)
            self.assertFalse(output.exists())
            self.assertIn("targeted PostgreSQL integration failed closed",
                          completed.stderr)
            self.assertIn('"schemaVersion":"iam-p01-pg-validation-diagnostics-v1"',
                          completed.stderr)
            diagnostics = base / "postgresql-validation-diagnostics.json"
            self.assertTrue(diagnostics.is_file())
            report = json.loads(diagnostics.read_text("utf-8"))
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["failedCheckId"], "targeted.input-and-attestation")
            self.assertFalse(report["productionAllowed"])
            self.assertIn("rawExceptionExcluded", report["redaction"])


class H08_016DiagnosticsTests(unittest.TestCase):
    def test_raw_driver_authorization_context_survives_translation_and_report(self):
        raw = synthetic_dbapi_error()
        with self.assertRaises(AuthorizationDenied) as caught:
            database_call(lambda: (_ for _ in ()).throw(raw), capability="identity.update")
        error = caught.exception
        self.assertEqual(str(error), "Database operation denied")
        self.assertIsNone(error.__cause__)
        # Legacy diagnostic shape remains compatible and secret-free.
        self.assertEqual(set(error.diagnostic), {
            "sqlstate", "exceptionCategory", "translationCategory",
            "contractId", "dependencyComponentId", "causeChain",
        })
        self.assertEqual(error.diagnostic["sqlstate"], "42501")
        self.assertEqual(error.diagnostic["translationCategory"], "authorization_denied")
        auth = error.authorization_diagnostic
        self.assertEqual(auth["sqlstate"], "42501")
        self.assertEqual(auth["deniedObject"], {
            "kind": "function", "unqualifiedIdentifier": "subject_is_managed",
            "sourceCandidates": ["governance.subject_is_managed"],
            "schemaResolved": False,
        })
        self.assertEqual([row["function"] for row in auth["functionContext"]], [
            "governance.subject_is_managed", "identity.managed_disable_guard",
        ])
        self.assertEqual(auth["authorizationBoundaryId"],
                         "function-execute:governance.subject_is_managed")
        self.assertEqual(auth["rejectionCategory"], "insufficient_privilege")
        self.assertEqual(auth["originCertainty"], "confirmed")
        self.assertEqual(auth["originEvidenceSource"], "raw-driver-diag")

        sanitized = sanitized_authorization_diagnostic(error)
        self.assertEqual(sanitized["deniedObject"], auth["deniedObject"])
        self.assertEqual(sanitized["functionContext"], auth["functionContext"])
        self.assertEqual(sanitized["authorizationBoundaryId"],
                         auth["authorizationBoundaryId"])

        tracker = PostgreSQLValidationDiagnostics(
            run_id="nexus-val-" + "a" * 32, candidate_sha256="b" * 64,
        )
        tracker.mark_database_operations()
        tracker.begin(
            "application.identity-update-preferences", phase="application-scenarios",
            operation="identity-mutation", expected="accepted",
        )
        report = tracker.failure_report(error)
        self.assertEqual(report["schemaVersion"], SCHEMA_VERSION)
        self.assertEqual(report["sqlstate"], "42501")
        self.assertEqual(report["failureClassification"], "authorization_denied")
        self.assertEqual(report["failureOriginLayer"], "persistence-translation")
        self.assertEqual(report["failureOriginCertainty"], "confirmed")
        self.assertEqual(report["failureOriginEvidence"], "raw-driver-diag")
        self.assertEqual(report["authorizationBoundaryId"],
                         "function-execute:governance.subject_is_managed")
        self.assertEqual(report["rejectionCategory"], "insufficient_privilege")
        self.assertEqual(report["deniedObject"], auth["deniedObject"])
        self.assertEqual(report["diagnostic"]["deniedObject"], auth["deniedObject"])
        self.assertEqual(report["diagnostic"]["functionContext"],
                         auth["functionContext"])
        serialized = PostgreSQLValidationDiagnostics.serialize(report)
        for secret in (
            "secret-sql", "secret_table", "secret_schema", "parameter-secret",
            "raw-driver-secret-message", "secret.injected_function",
        ):
            self.assertNotIn(secret, serialized)
        self.assertFalse(any(secret in repr(error.authorization_diagnostic)
                             for secret in ("secret-sql", "parameter-secret")))

    def test_untrusted_authorization_metadata_is_allowlisted_or_dropped(self):
        self.assertEqual(safe_authorization_metadata(
            SimpleNamespace(authorization_diagnostic={
                "sqlstate": "42501", "deniedObject": {
                    "kind": "function", "identifier": "secret.function",
                },
                "functionContext": [{
                    "function": "secret.injected", "functionLine": 1,
                    "operation": "SQL statement",
                }],
                "authorizationBoundaryId": "function-execute:secret.function",
                "rejectionCategory": "secret-category",
                "effectiveRoleCategory": "secret-role",
                "originCertainty": "secret", "originEvidenceSource": "secret",
                "rawMessage": "secret-message",
            }),
        ), {
            "sqlstate": "42501", "deniedObject": None, "functionContext": [],
            "authorizationBoundaryId": "unclassified",
            "rejectionCategory": "insufficient_privilege",
            "effectiveRoleCategory": None, "originCertainty": "confirmed",
            "originEvidenceSource": "driver-sqlstate",
        })
        valid = sanitize_authorization_metadata({
            "sqlstate": "42501",
            "deniedObject": {
                "kind": "function", "identifier": "governance.subject_is_managed",
            },
            "functionContext": [{
                "function": "identity.managed_disable_guard", "functionLine": 3,
                "operation": "IF",
            }],
            "authorizationBoundaryId":
                "function-execute:governance.subject_is_managed",
            "rejectionCategory": "insufficient_privilege",
            "effectiveRoleCategory": "eaag_s02_owner",
            "originCertainty": "confirmed",
            "originEvidenceSource": "persistence-translation-metadata",
        })
        self.assertEqual(valid["deniedObject"], {
            "kind": "function", "identifier": "governance.subject_is_managed",
        })
        self.assertEqual(valid["effectiveRoleCategory"], "eaag_s02_owner")
        self.assertEqual(valid["authorizationBoundaryId"],
                         "function-execute:governance.subject_is_managed")
        self.assertIn(valid["rejectionCategory"], ALLOWED_REJECTION_CATEGORIES)
        self.assertIn("governance.subject_is_managed", DIAGNOSTIC_FUNCTIONS)

        error = DependencyUnavailable("raw-secret-message")
        error.diagnostic = {
            "sqlstate": "42501", "exceptionCategory": "dbapi_error",
            "translationCategory": "authorization_denied",
            "contractId": "identity.update",
            "dependencyComponentId": "eaag_persistence.repositories",
            "causeChain": ["dbapi_error", "insufficient_privilege"],
        }
        error.authorization_diagnostic = {
            "sqlstate": "42501", "deniedObject": {
                "kind": "function", "identifier": "governance.subject_is_managed",
            },
            "functionContext": [{
                "function": "identity.managed_disable_guard", "functionLine": 3,
                "operation": "IF",
            }],
            "authorizationBoundaryId":
                "function-execute:governance.subject_is_managed",
            "rejectionCategory": "insufficient_privilege",
            "effectiveRoleCategory": "eaag_s02_owner",
            "originCertainty": "confirmed",
            "originEvidenceSource": "persistence-translation-metadata",
            "rawMessage": "must-not-leak",
        }
        report = PostgreSQLValidationDiagnostics().failure_report(error)
        self.assertEqual(report["effectiveRoleCategory"], "eaag_s02_owner")
        self.assertNotIn("must-not-leak",
                         PostgreSQLValidationDiagnostics.serialize(report))
        serialized = PostgreSQLValidationDiagnostics.serialize(report)
        for secret in ("raw-secret-message", "secret.function", "secret-category"):
            self.assertNotIn(secret, serialized)

    def test_fixture_and_application_transaction_outcomes_are_split(self):
        tracker = PostgreSQLValidationDiagnostics(
            run_id="nexus-val-" + "c" * 32, candidate_sha256="d" * 64,
        )
        tracker.mark_database_operations()
        tracker.begin(
            "fixture-init.transaction", phase="fixture-init",
            fixture_phase="principals", operation="fixture-insert",
            expected="accepted",
        )
        engine = FakeEngine(FakeTransaction())
        with tracker.transaction(engine, phase="fixture-init"):
            pass
        tracker.complete()
        tracker.begin(
            "application.identity-update-preferences", phase="application-scenarios",
            operation="identity-mutation", expected="accepted",
        )
        raw = synthetic_dbapi_error()
        with self.assertRaises(AuthorizationDenied) as caught:
            database_call(lambda: (_ for _ in ()).throw(raw))
        report = tracker.failure_report(caught.exception)
        self.assertEqual(report["fixtureTransactionOutcome"], "committed")
        self.assertTrue(report["fixtureTransactionOutcomeConfirmed"])
        self.assertEqual(report["applicationTransactionOutcome"], "unknown")
        self.assertFalse(report["applicationTransactionOutcomeConfirmed"])
        self.assertEqual(report["transactionOutcome"], "unknown")
        self.assertEqual(report["transactionOutcomeScope"], "application")
        self.assertEqual(
            [(row["phase"], row["outcome"], row["scope"])
             for row in report["transactionEvents"]],
            [("fixture-init", "active", "fixture"),
             ("fixture-init", "committed", "fixture")],
        )
        self.assertFalse(report["redaction"]["rawExceptionExcluded"] is False)

        rolled = PostgreSQLValidationDiagnostics()
        rolled.mark_database_operations()
        rolled.begin("application.scenario", phase="application-scenarios",
                     operation="identity-mutation", expected="accepted")
        application_transaction = FakeTransaction()
        primary = synthetic_dbapi_error()
        with self.assertRaises(DBAPIError):
            with rolled.transaction(
                FakeEngine(application_transaction), phase="application-scenarios",
            ):
                raise primary
        application_report = rolled.failure_report(primary)
        self.assertEqual(application_report["applicationTransactionOutcome"],
                         "rolled_back")
        self.assertTrue(application_report["applicationTransactionOutcomeConfirmed"])
        self.assertEqual(application_report["transactionOutcome"], "rolled_back")

    def test_validator_failure_message_reports_failed_outcome_not_stale(self):
        with tempfile.TemporaryDirectory(prefix="h08-016-validator-") as directory:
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
            self.assertIn(
                "ACC-01-IAM-P01 PostgreSQL validation diagnostic; sqlstate=none; outcome=failed",
                completed.stderr,
            )
            self.assertNotIn("outcome=not_started", completed.stderr)
            diagnostics = json.loads(
                (base / DIAGNOSTICS_FILENAME).read_text("utf-8")
            )
            self.assertEqual(diagnostics["status"], "failed")
            self.assertEqual(diagnostics["transactionOutcome"], "not_started")
            self.assertEqual(diagnostics["fixtureTransactionOutcome"], "not_started")
            self.assertEqual(diagnostics["applicationTransactionOutcome"], "not_started")
            self.assertEqual(diagnostics["failedCheckId"], "attestation.file-and-profile")


def _approved_temp_root():
    approved = Path(os.environ["LOCALAPPDATA"]) / "Temp" / "opencode"
    approved.mkdir(parents=True, exist_ok=True)
    return approved


def _run_pwsh(script, *args, env=None, timeout=180):
    if not PWSH:
        raise AssertionError("pwsh is required for offline evidence tests")
    return subprocess.run(
        [PWSH, "-NoProfile", "-File", str(script), *[str(item) for item in args]],
        capture_output=True, text=True, encoding="utf-8", timeout=timeout,
        cwd=str(ROOT), env=env,
    )


class H08_016TargetedOwnerRunnerTests(unittest.TestCase):
    def test_targeted_owner_runner_source_reuses_helpers_and_cli_is_owner_gated(self):
        source = TARGETED_OWNER_RUNNER.read_text("utf-8")
        for fragment in (
            ". (Join-Path $PSScriptRoot 'iam-p01-output-contract.ps1')",
            "Invoke-IsolatedOwnerCapture",
            "Invoke-IsolatedProcessCapture",
            "ConvertFrom-SingleJsonDocument",
            "Assert-AuthorizationCatalogSuccessDocument",
            "Write-VerbatimJsonEvidence",
            "Get-IsolatedStageEvidenceRecord",
            "Assert-OwnerHashApproval",
            "ConvertTo-ApprovedDatabaseBound",
            "New-IsolatedOwnerInvocationArguments",
            "Assert-TargetedOwnerScenarioInventory",
            "Assert-TargetedOwnerDiagnostics",
            "targeted-postgresql-integration.json",
            "postgresql-validation-diagnostics.json",
            "automaticRetry = $false",
            "automaticCleanup = $false",
            "targetedTargetReusableForFullValidation = $false",
            "C:\\OwnerProtected",
        ):
            self.assertIn(fragment, source)
        if not PWSH:
            self.fail("pwsh is required for targeted owner CLI tests")
        completed = subprocess.run(
            [PWSH, "-NoProfile", "-File", str(TARGETED_OWNER_RUNNER)],
            capture_output=True, text=True, encoding="utf-8", timeout=60,
            cwd=str(ROOT),
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("OwnerRun required", completed.stderr + completed.stdout)

    def test_actual_targeted_owner_runner_synthetic_orchestration_harness(self):
        if not PWSH:
            self.fail("pwsh is required for targeted owner harness")
        completed = subprocess.run(
            [PWSH, "-NoProfile", "-File", str(TARGETED_OWNER_HARNESS)],
            capture_output=True, text=True, encoding="utf-8", timeout=300,
            cwd=str(ROOT),
        )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        report = json.loads(completed.stdout)
        self.assertEqual(report["schemaVersion"],
                         "iam-p01-h08-016-targeted-owner-offline-harness-v1")
        self.assertEqual(report["status"], "passed")
        self.assertTrue(report["syntheticFixturesOnly"])
        self.assertFalse(report["productionAllowed"])
        self.assertFalse(report["engineeringAcceptanceGranted"])
        expected = {
            "successfulSyntheticOrchestration",
            "candidateManifestFailureBeforeEffects",
            "sourceGateNonzeroExitAndIsolation",
            "sourceGatePredicateAndEvidenceFailure",
            "prepareFailurePreservedAndExitCode",
            "authorizationCatalogPredicatePreserved",
            "sqlRegressionPredicatePreserved",
            "freshApprovalRejection",
            "targetedFailureEvidenceAndExitCode",
            "exactNineScenarioInventoryRejection",
            "diagnosticsInvariantAndMalformedEvidenceRejection",
            "pinnedImageAvailabilityRejected",
            "nonPinnedImageRejected",
            "existingParentNeverReused",
        }
        self.assertEqual(set(report["results"]), expected)
        for name, value in report["results"].items():
            self.assertIs(value, True, name)


class H08_016EvidenceTrackingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not PWSH:
            raise AssertionError("pwsh is required for H08/016 evidence tests")
        cls.temp = tempfile.TemporaryDirectory(
            prefix="h08-016-evidence-", dir=_approved_temp_root(),
        )
        cls.base = Path(cls.temp.name)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_runner_stage_failure_carries_safe_evidence_hashes_and_missing_flags(self):
        evidence_dir = self.base / "successful failure evidence"
        evidence_dir.mkdir()
        report_bytes = b'{"status":"failed","stageId":"PostgreSQL"}\n'
        diagnostics_bytes = (json.dumps({
            "status": "failed", "failedCheckId": "application.identity-update-preferences",
        }) + "\n").encode("utf-8")
        (evidence_dir / "report.json").write_bytes(report_bytes)
        (evidence_dir / "postgresql-validation-diagnostics.json").write_bytes(
            diagnostics_bytes,
        )
        report_sha = hashlib.sha256(report_bytes).hexdigest()
        diagnostics_sha = hashlib.sha256(diagnostics_bytes).hexdigest()
        runner = self.base / "synthetic runner.ps1"
        runner.write_text(
            "param([string]$Mode)\n"
            "if ($Mode -ceq 'evidence-fail') {\n"
            "  [Console]::Error.WriteLine('synthetic runner diagnostic for PostgreSQL')\n"
            "  Write-Output ('Evidence: ' + $env:H08_016_EVIDENCE)\n"
            "  exit 3\n"
            "}\n"
            "if ($Mode -ceq 'noevidence-fail') { exit 7 }\n"
            "if ($Mode -ceq 'noevidence-ok') {\n"
            "  [Console]::Error.WriteLine('synthetic runner missing evidence')\n"
            "  exit 0\n"
            "}\n"
            "if ($Mode -ceq 'success') {\n"
            "  [Console]::Error.WriteLine('synthetic runner diagnostic for DurableHTTP')\n"
            "  Write-Output ('Evidence: ' + $env:H08_016_EVIDENCE)\n"
            "  exit 0\n"
            "}\n"
            "exit 9\n",
            encoding="utf-8",
        )
        driver = self.base / "driver.ps1"
        driver.write_text(
            "$ErrorActionPreference='Stop'\nSet-StrictMode -Version Latest\n"
            ". '" + str(OUTPUT_CONTRACT).replace("'", "''") + "'\n"
            "$env:H08_016_EVIDENCE = '" +
            str(evidence_dir).replace("'", "''") + "'\n"
            "$pwsh=[Diagnostics.Process]::GetCurrentProcess().MainModule.FileName\n"
            "$cases = @(\n"
            "  @{name='evidenceFail'; stage='PostgreSQL'; mode='evidence-fail'},\n"
            "  @{name='noEvidenceFail'; stage='PostgreSQL'; mode='noevidence-fail'},\n"
            "  @{name='noEvidenceOk'; stage='DurableHTTP'; mode='noevidence-ok'},\n"
            "  @{name='success'; stage='DurableHTTP'; mode='success'}\n"
            ")\n"
            "$out=[ordered]@{}\n"
            "foreach($case in $cases){\n"
            "  try {\n"
            "    $result=Invoke-IsolatedRunnerStageProcess -PowerShellPath $pwsh "
            "-RunnerPath '" + str(runner).replace("'", "''") +
            "' -StageName $case.stage -Arguments @('-Mode',$case.mode)\n"
            "    $out[$case.name]=[ordered]@{ok=$true;code=$result.Code;"
            "evidenceDirectory=$result.EvidenceDirectory;record=$result.EvidenceRecord}\n"
            "  } catch {\n"
            "    $ex=$_.Exception; $data=$ex.Data\n"
            "    if (($null -eq $data -or -not $data.Contains('stage')) -and "
            "$null -ne $ex.InnerException -and $null -ne $ex.InnerException.Data) "
            "{ $data=$ex.InnerException.Data }\n"
            "    $row=[ordered]@{ok=$false;message=$ex.Message}\n"
            "    foreach($key in @('stage','exitCode','evidenceDirectory','reportSha256',"
            "'reportPresent','diagnosticsPath','diagnosticsSha256','diagnosticsPresent',"
            "'diagnosticsExpected','evidenceMissing')){\n"
            "      $row[$key]=if($null -ne $data -and $data.Contains($key)){"
            "$data[$key]}else{$null}\n"
            "    }\n"
            "    $out[$case.name]=$row\n"
            "  }\n"
            "}\n"
            "$out | ConvertTo-Json -Depth 10 -Compress\n",
            encoding="utf-8",
        )
        completed = _run_pwsh(driver)
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        results = json.loads(completed.stdout)
        failed = results["evidenceFail"]
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["message"], "Owner validation stage failed: PostgreSQL")
        self.assertEqual(failed["stage"], "PostgreSQL")
        self.assertEqual(failed["exitCode"], 3)
        self.assertEqual(Path(failed["evidenceDirectory"]).resolve(), evidence_dir.resolve())
        self.assertEqual(failed["reportSha256"], report_sha)
        self.assertEqual(failed["reportPresent"], True)
        self.assertEqual(Path(failed["diagnosticsPath"]).resolve(),
                         (evidence_dir / "postgresql-validation-diagnostics.json").resolve())
        self.assertEqual(failed["diagnosticsSha256"], diagnostics_sha)
        self.assertEqual(failed["diagnosticsPresent"], True)
        self.assertEqual(failed["diagnosticsExpected"], True)
        self.assertEqual(failed["evidenceMissing"], False)
        self.assertIn("synthetic runner diagnostic for PostgreSQL", completed.stderr)

        missing_fail = results["noEvidenceFail"]
        self.assertFalse(missing_fail["ok"])
        self.assertEqual(missing_fail["message"],
                         "Owner validation stage failed: PostgreSQL")
        self.assertEqual(missing_fail["exitCode"], 7)
        self.assertIsNone(missing_fail["evidenceDirectory"])
        self.assertIsNone(missing_fail["reportSha256"])
        self.assertIsNone(missing_fail["diagnosticsPath"])
        self.assertEqual(missing_fail["evidenceMissing"], True)

        missing_ok = results["noEvidenceOk"]
        self.assertFalse(missing_ok["ok"])
        self.assertEqual(
            missing_ok["message"],
            "Owner validation stage did not report evidence path: DurableHTTP",
        )
        self.assertEqual(missing_ok["evidenceMissing"], True)

        success = results["success"]
        self.assertTrue(success["ok"])
        self.assertEqual(success["code"], 0)
        self.assertEqual(Path(success["evidenceDirectory"]).resolve(),
                         evidence_dir.resolve())
        self.assertEqual(success["record"]["reportSha256"], report_sha)
        self.assertEqual(success["record"]["diagnosticsExpected"], False)
        self.assertEqual(success["record"]["diagnosticsPresent"], False)
        self.assertIn("synthetic runner diagnostic for DurableHTTP", completed.stderr)

    def test_isolated_owner_failed_runner_records_journal_and_stderr_marker(self):
        run_dir = self.base / "failed runner run dir"
        run_dir.mkdir()
        fake_python = self.base / "fake failing python.cmd"
        fake_python.write_text(
            "@echo off\r\n"
            "echo SYNTHETIC_FAILURE_OUTPUT\r\n"
            "exit /b 1\r\n",
            encoding="ascii",
        )
        completed = _run_pwsh(
            ISOLATED_OWNER, "-OwnerRun", "-Stage", "PostgreSQL",
            "-Directory", run_dir, "-Python", fake_python,
            "-ApprovedAuditBodySha256", "f" * 64,
            "-ApprovedAuthorizationBodiesSha256", "0" * 64,
            "-ApprovedMaxDatabaseBytes", "536870912",
        )
        self.assertNotEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        marker_lines = [
            line for line in completed.stderr.splitlines()
            if line.startswith("Stage failure evidence: ")
        ]
        self.assertEqual(len(marker_lines), 1, completed.stderr + completed.stdout)
        marker = json.loads(marker_lines[0].removeprefix("Stage failure evidence: "))
        self.assertEqual(marker["schemaVersion"], "iam-p01-h08-failed-stage-evidence-v1")
        self.assertEqual(marker["stage"], "PostgreSQL")
        self.assertNotEqual(marker["exitCode"], 0)
        evidence_dir = Path(marker["evidenceDirectory"])
        self.assertTrue(evidence_dir.is_dir())
        report_path = evidence_dir / "report.json"
        self.assertTrue(report_path.is_file())
        self.assertEqual(
            marker["reportSha256"],
            hashlib.sha256(report_path.read_bytes()).hexdigest(),
        )
        self.assertEqual(marker["reportPresent"], True)
        self.assertEqual(marker["diagnosticsExpected"], True)
        self.assertEqual(marker["diagnosticsPresent"], False)
        self.assertIsNone(marker["diagnosticsPath"])
        self.assertIsNone(marker["diagnosticsSha256"])
        self.assertEqual(marker["evidenceMissing"], False)
        self.assertEqual(completed.stdout.strip(), "")
        journal = json.loads(
            (run_dir / "stage-failure-evidence.json").read_text("utf-8")
        )
        self.assertEqual(journal["schemaVersion"],
                         "iam-p01-h08-failed-stage-evidence-journal-v1")
        self.assertEqual(len(journal["failures"]), 1)
        saved = journal["failures"][0]
        self.assertEqual(saved["evidenceDirectory"], marker["evidenceDirectory"])
        self.assertEqual(saved["reportSha256"], marker["reportSha256"])
        self.assertEqual(saved["diagnosticsExpected"], True)
        self.assertEqual(saved["diagnosticsPresent"], False)
        self.assertEqual(saved["evidenceMissing"], False)
        # Preserve the temporary evidence produced by this synthetic test only.
        self.assertTrue(Path(marker["evidenceDirectory"]).resolve().is_relative_to(
            _approved_temp_root().resolve()
        ))

    def test_source_wiring_registers_failed_evidence_fields_without_stdout_json_pollution(self):
        contract = OUTPUT_CONTRACT.read_text("utf-8")
        for symbol in (
            "function Resolve-ApprovedEvidenceDirectory",
            "function Get-ApprovedEvidenceFileRecord",
            "function Get-IsolatedStageEvidenceRecord",
            "function New-IsolatedStageFailureException",
            "function Get-StageFailureEvidenceFromStderr",
            "function Get-StageSuccessEvidenceDirectoryFromStdout",
        ):
            self.assertIn(symbol, contract)
        self.assertNotIn("Write-Host", contract)
        isolated = ISOLATED_OWNER.read_text("utf-8")
        for fragment in (
            "stage-failure-evidence.json",
            "Stage failure evidence: ",
            "Resolve-ApprovedEvidenceDirectory",
            "reportSha256",
            "diagnosticsSha256",
            "evidenceMissing",
        ):
            self.assertIn(fragment, isolated)
        owner = H08_OWNER.read_text("utf-8")
        for fragment in (
            "Get-IsolatedStageEvidenceRecord",
            "Get-StageFailureEvidenceFromStderr",
            "Get-StageSuccessEvidenceDirectoryFromStdout",
            "evidenceDirectory",
            "reportSha256",
            "diagnosticsPath",
            "diagnosticsSha256",
            "evidenceMissing",
        ):
            self.assertIn(fragment, owner)
        runner = RUNNER.read_text("utf-8")
        for fragment in (
            "evidenceDirectory=$out",
            "diagnosticsExpected=($Stage -in @('PostgreSQL', 'Browser'))",
            "diagnosticsPresent=$diagnosticsPresent",
            "diagnosticsPath=$diagnosticsPath",
            "diagnosticsSha256=$diagnosticsSha256",
        ):
            self.assertIn(fragment, runner)


if __name__ == "__main__":
    unittest.main()
