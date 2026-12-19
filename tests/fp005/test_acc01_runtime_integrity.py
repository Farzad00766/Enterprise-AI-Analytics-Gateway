"""Source-only ACC-01 runtime integrity, persistence diagnostics and workflow guards.

No Docker, PostgreSQL, database, build, migration, network or runtime process is
executed here. All tests use synthetic connections, temporary files and source
inspection only.
"""

import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import acc01_durable_probe as probe
import acc01_runtime_fingerprint as fingerprint
from eaag_application.audit.operation_ports import (
    Completion,
    current_request_correlation,
    reset_management_operation,
    reset_request_correlation,
    set_management_operation,
    set_request_correlation,
)
from eaag_control_plane.acc01_postgresql import _prepare_management_connection
from eaag_domain.errors import DependencyUnavailable
from eaag_domain.governance import Scope
from eaag_domain.policy import Effect
from eaag_domain.values import OrganizationId, PrincipalReference, PrincipalType
from eaag_persistence.acc01_management import PostgreSQLManagementTransaction
from eaag_policy_engine.reference import ReferenceEvaluator
from eaag_persistence.acc01_diagnostics import (
    report_failure,
    safe_sqlstate,
    safe_token,
)
from eaag_persistence.fp005_management_runtime import (
    FP005ManagementExecutor,
    ManagementExecutionOutcome,
)

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/acc01-owner-validation.ps1"
DOCKERFILE = ROOT / "deployments/local/acc01/Dockerfile"
COMPOSE = ROOT / "deployments/local/acc01/compose.yaml"


def _runtime_fixture(base):
    for relative in fingerprint.RUNTIME_FILES:
        path = base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture:" + relative, encoding="utf-8")
    for directory in fingerprint.RUNTIME_DIRS:
        path = base / directory
        path.mkdir(parents=True, exist_ok=True)
        (path / "sample.txt").write_text("fixture:" + directory, encoding="utf-8")


class RuntimeFingerprintContracts(unittest.TestCase):
    def test_fingerprint_covers_runtime_inputs_only_and_is_deterministic(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            _runtime_fixture(base)
            baseline = fingerprint.compute_fingerprint(base)
            self.assertEqual(baseline["schemaVersion"], "acc01-runtime-inputs-v1")
            self.assertRegex(baseline["fingerprint"], r"^[a-f0-9]{64}$")
            self.assertGreaterEqual(baseline["inputs"], len(fingerprint.RUNTIME_FILES))
            self.assertEqual(fingerprint.compute_fingerprint(base), baseline)

            for relative in (
                "scripts/acc01_durable_probe.py",
                "tests/fp005/test_acc01_runtime_integrity.py",
                "docs/acc01-source-delta.json",
            ):
                path = base / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("probe-only or evidence change", encoding="utf-8")
            changed = fingerprint.compute_fingerprint(base)
            self.assertEqual(changed, baseline)

            runtime_source = base / "apps/control-plane/src/runtime_change.py"
            runtime_source.write_text("changed runtime", encoding="utf-8")
            changed = fingerprint.compute_fingerprint(base)
            self.assertNotEqual(changed["fingerprint"], baseline["fingerprint"])
            runtime_source.unlink()
            self.assertEqual(fingerprint.compute_fingerprint(base)["fingerprint"], baseline["fingerprint"])

            dockerfile = base / "deployments/local/acc01/Dockerfile"
            original = dockerfile.read_bytes()
            dockerfile.write_bytes(original + b"\n# runtime input changed\n")
            self.assertNotEqual(
                fingerprint.compute_fingerprint(base)["fingerprint"],
                baseline["fingerprint"],
            )
            dockerfile.write_bytes(original)

            cache = base / "apps/control-plane/src/__pycache__/ignored.pyc"
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(b"ignored")
            (base / "apps/control-plane/src/ignored.pyc").write_bytes(b"ignored")
            self.assertEqual(fingerprint.compute_fingerprint(base)["fingerprint"], baseline["fingerprint"])

    def test_missing_required_runtime_input_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            _runtime_fixture(base)
            (base / ".dockerignore").unlink()
            with self.assertRaises(RuntimeError):
                fingerprint.compute_fingerprint(base)


class SanitizedRuntimeDiagnostics(unittest.TestCase):
    def test_request_correlation_and_allowlisted_fields_without_raw_detail(self):
        request_id = "949e9999-901b-4e71-871f-e6300d01046e"
        request_token = set_request_correlation(request_id)
        operation_token = set_management_operation("organization.create")
        try:
            self.assertEqual(current_request_correlation(), request_id)
            error = RuntimeError(
                "postgresql://user:SUPER_SECRET_SENTINEL@127.0.0.1/db SELECT secret"
            )
            error.orig = SimpleNamespace(sqlstate="23514")
            cleanup = RuntimeError("private cleanup detail SUPER_SECRET_SENTINEL")
            with self.assertLogs("eaag.acc01.runtime", level="ERROR") as captured:
                report_failure(
                    stage="operation_execute", error=error,
                    transaction_outcome="rolled_back",
                    cleanup_failures=(cleanup,),
                )
            rendered = "\n".join(captured.output)
            self.assertIn("request_id=" + request_id, rendered)
            self.assertIn("operation=organization.create", rendered)
            self.assertIn("stage=operation_execute", rendered)
            self.assertIn("category=invalid_state", rendered)
            self.assertIn("sqlstate=23514", rendered)
            self.assertIn("transaction=rolled_back", rendered)
            self.assertIn("cleanup=unexpected_failure", rendered)
            self.assertNotIn("SUPER_SECRET_SENTINEL", rendered)
            self.assertNotIn("postgresql://", rendered)
            self.assertNotIn("SELECT secret", rendered)
            record = captured.records[0]
            self.assertEqual(record.request_id, request_id)
            self.assertEqual(record.operation, "organization.create")
            self.assertEqual(record.category, "invalid_state")
            self.assertEqual(record.sqlstate, "23514")
            self.assertEqual(record.transaction_outcome, "rolled_back")
            self.assertIsNone(record.exc_info)
            self.assertNotIn("SUPER_SECRET_SENTINEL", str(record.__dict__))
        finally:
            reset_management_operation(operation_token)
            reset_request_correlation(request_token)

    def test_unsafe_tokens_and_sqlstates_are_replaced(self):
        self.assertEqual(safe_token("organization-create"), "organization-create")
        self.assertEqual(safe_token("operation_execute"), "operation_execute")
        self.assertEqual(safe_token("organization.create"), "organization.create")
        self.assertEqual(safe_token("949e9999-901b-4e71-871f-e6300d01046e"),
                         "949e9999-901b-4e71-871f-e6300d01046e")
        self.assertEqual(safe_token("secret value"), "unknown")
        self.assertEqual(safe_token("UPPER"), "unknown")
        self.assertEqual(probe._safe_token("organization.rename.a"), "organization.rename.a")
        self.assertEqual(probe._safe_token("checkpoint.validate"), "checkpoint.validate")
        self.assertEqual(probe._safe_token("secret step"), "unknown")
        error = RuntimeError("private")
        error.orig = SimpleNamespace(diag=SimpleNamespace(sqlstate="40001"))
        self.assertEqual(safe_sqlstate(error), "40001")
        error.orig = SimpleNamespace(diag=SimpleNamespace(sqlstate="unsafe"))
        error.diagnostic = {"sqlstate": "private-sqlstate"}
        self.assertIsNone(safe_sqlstate(error))

    def test_syntactically_valid_arbitrary_values_cannot_enter_log_fields(self):
        sentinel = "syntactically.valid-secret"
        token = set_request_correlation(sentinel)
        operation_token = set_management_operation(sentinel)
        try:
            with self.assertLogs("eaag.acc01.runtime", level="ERROR") as captured:
                report_failure(
                    stage=sentinel, category=sentinel,
                    transaction_outcome=sentinel,
                )
            record = captured.records[0]
            self.assertEqual(record.request_id, "unavailable")
            self.assertEqual(record.operation, "unknown")
            self.assertEqual(record.stage, "unknown")
            self.assertEqual(record.category, "unexpected_failure")
            self.assertEqual(record.transaction_outcome, "not_established")
            self.assertNotIn(sentinel, str(record.__dict__))
        finally:
            reset_management_operation(operation_token)
            reset_request_correlation(token)


class _FakeCursor:
    def __init__(self, driver):
        self.driver = driver

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.driver.events.append(("cursor_close", None))
        return False

    def execute(self, statement):
        self.driver.events.append(("sql", statement))

    def fetchone(self):
        self.driver.events.append(("fetchone", None))
        return (None,)


class _FakeDriver:
    def __init__(self, connection):
        self.connection = connection
        self.events = connection.events

    def cursor(self):
        return _FakeCursor(self)


class _FakeManagementConnection:
    def __init__(self, *, fail_serializable=False, invalidate_error=None, close_error=None):
        self.events = []
        self.fail_serializable = fail_serializable
        self.invalidate_error = invalidate_error
        self.close_error = close_error
        self.invalidated = False
        self.closed = False
        self.connection = SimpleNamespace(driver_connection=_FakeDriver(self))

    def execution_options(self, **options):
        level = options.get("isolation_level")
        self.events.append(("isolation", level))
        if level == "SERIALIZABLE" and self.fail_serializable:
            raise RuntimeError("private serialization detail")
        return self

    def exec_driver_sql(self, *_):
        raise AssertionError("SQLAlchemy execution must not be used for the advisory lock")

    def invalidate(self):
        self.events.append(("invalidate", None))
        self.invalidated = True
        if self.invalidate_error is not None:
            raise self.invalidate_error

    def close(self):
        self.events.append(("close", None))
        self.closed = True
        if self.close_error is not None:
            raise self.close_error


class ManagementConnectionContracts(unittest.TestCase):
    def test_session_advisory_lock_uses_raw_dbapi_before_serializable_snapshot(self):
        connection = _FakeManagementConnection()
        prepared = _prepare_management_connection(connection)
        self.assertIs(prepared, connection)
        self.assertEqual(connection.events, [
            ("isolation", "AUTOCOMMIT"),
            ("sql", "SELECT pg_advisory_lock(310016)"),
            ("fetchone", None),
            ("cursor_close", None),
            ("isolation", "SERIALIZABLE"),
        ])
        self.assertFalse(connection.invalidated)
        self.assertFalse(connection.closed)

    def test_connection_configuration_failure_preserves_primary_and_cleanup_logs(self):
        connection = _FakeManagementConnection(
            fail_serializable=True,
            close_error=RuntimeError("private close detail"),
        )
        with self.assertLogs("eaag.acc01.runtime", level="ERROR") as captured:
            with self.assertRaises(DependencyUnavailable) as caught:
                _prepare_management_connection(connection)
        self.assertTrue(connection.invalidated)
        self.assertTrue(connection.closed)
        self.assertEqual(caught.exception.diagnostic["step"], "configure_serializable")
        self.assertEqual(caught.exception.diagnostic["category"], "coordination_configuration")
        self.assertIsNone(caught.exception.diagnostic["sqlstate"])
        rendered = "\n".join(captured.output)
        self.assertIn("stage=configure_serializable", rendered)
        self.assertIn("category=coordination_configuration", rendered)
        self.assertIn("cleanup=unexpected_failure", rendered)
        self.assertNotIn("private serialization detail", rendered)
        self.assertNotIn("private close detail", rendered)

    def test_executor_factory_failure_is_logged_and_translated_without_raw_detail(self):
        error = RuntimeError("postgresql://user:SUPER_SECRET_SENTINEL@127.0.0.1/db")
        executor = FP005ManagementExecutor(lambda: (_ for _ in ()).throw(error))
        with self.assertLogs("eaag.acc01.runtime", level="ERROR") as captured:
            with self.assertRaises(DependencyUnavailable) as caught:
                executor.run(lambda _adapter: True)
        self.assertEqual(caught.exception.diagnostic["step"], "management_connection")
        self.assertEqual(caught.exception.diagnostic["category"], "unexpected_failure")
        self.assertNotIn("SUPER_SECRET_SENTINEL", str(caught.exception))
        rendered = "\n".join(captured.output)
        self.assertIn("request_id=unavailable", rendered)
        self.assertIn("operation=unknown", rendered)
        self.assertIn("stage=connection_acquire", rendered)
        self.assertNotIn("SUPER_SECRET_SENTINEL", rendered)
        self.assertNotIn("postgresql://", rendered)

    def test_commit_failure_preserves_primary_when_invalidation_and_close_fail(self):
        class _Root:
            def __init__(self, connection):
                self.connection = connection

            def commit(self):
                raise RuntimeError("private commit detail")

            def rollback(self):
                self.connection.events.append(("rollback", None))

        class _Connection(_FakeManagementConnection):
            def begin(self):
                self.events.append(("begin", None))
                return _Root(self)

            def in_transaction(self):
                return False

            def in_nested_transaction(self):
                return False

            def exec_driver_sql(self, sql):
                if sql != "SHOW transaction_isolation":
                    raise AssertionError("unexpected SQL")
                return SimpleNamespace(scalar_one=lambda: "serializable")

        connection = _Connection(
            invalidate_error=RuntimeError("private invalidate detail"),
            close_error=RuntimeError("private close detail"),
        )
        executor = FP005ManagementExecutor(
            lambda: connection,
            verifier=SimpleNamespace(verify_management_profile=lambda _c: None),
        )
        with self.assertLogs("eaag.acc01.runtime", level="ERROR") as captured:
            outcome = executor.run(lambda _adapter: True)
        self.assertIsInstance(outcome, ManagementExecutionOutcome)
        self.assertIs(outcome.completion, Completion.INDETERMINATE)
        self.assertIsInstance(outcome.error, DependencyUnavailable)
        self.assertEqual(outcome.diagnostic, "sqlstate=unclassified")
        self.assertFalse(outcome.succeeded)
        self.assertIsNone(outcome.value)
        self.assertEqual(connection.events.count(("begin", None)), 1)
        self.assertNotIn(("rollback", None), connection.events)
        self.assertGreaterEqual(connection.events.count(("invalidate", None)), 1)
        self.assertIn(("close", None), connection.events)
        rendered = "\n".join(captured.output)
        self.assertIn("stage=transaction_commit", rendered)
        self.assertIn("category=transaction_indeterminate", rendered)
        self.assertIn("cleanup=unexpected_failure", rendered)
        commit_record = next(r for r in captured.records if r.stage == "transaction_commit")
        self.assertEqual(commit_record.category, "transaction_indeterminate")
        self.assertEqual(commit_record.sqlstate, "none")
        self.assertEqual(commit_record.transaction_outcome, "indeterminate")
        self.assertTrue(any(r.stage == "connection_cleanup" for r in captured.records))
        for private in ("private commit detail", "private invalidate detail", "private close detail"):
            self.assertNotIn(private, rendered)


class DurableDiscoveryProjectionContracts(unittest.TestCase):
    """Real adapter/decoder/Policy; synthetic owning-port rows, not SQL proof."""

    def transaction(self, *, membership=True, grants=True):
        now = datetime(2026, 12, 19, tzinfo=UTC)
        principal = PrincipalReference("admin", PrincipalType.HUMAN_USER)
        tx = PostgreSQLManagementTransaction(
            SimpleNamespace(
                tokens=SimpleNamespace(digest=lambda _: "a" * 64),
                evaluator=ReferenceEvaluator(),
            ), object(),
        )
        tx.now = now
        tx.identity = SimpleNamespace(
            principal=principal,
            authentication=SimpleNamespace(
                subject="admin", methods=("password",), strength="single-factor",
                issuer="eaag-local-isolated", authenticated_at=now - timedelta(minutes=1),
                expires_at=now + timedelta(hours=1),
            ),
        )

        def run(sql, params):
            org = params["org"]
            if "acc01_roles" in sql:
                rows = [{
                    "principal_id": "admin", "principal_type": "human-user",
                    "assignment_id": "assignment-" + org, "assignment_version": 1,
                    "role_id": "role-" + org, "role_name": "Exact initial management",
                    "role_version": 1,
                    "permissions": [{
                        "id": "organization.read", "action": "organization.read",
                        "scope": "organization",
                    }],
                }] if grants and org in {"org-a", "org-b"} else []
                return SimpleNamespace(mappings=lambda: SimpleNamespace(all=lambda: rows))
            if "acc01_membership" in sql:
                row = {
                    "principal_id": "admin", "organization_id": org, "workspace_id": None,
                    "organization_status": "active", "workspace_status": None,
                    "organization_membership_version": 1, "workspace_membership_version": None,
                } if membership and org in {"org-a", "org-b"} else None
                return SimpleNamespace(mappings=lambda: SimpleNamespace(one_or_none=lambda: row))
            raise AssertionError("Unexpected projection")

        tx.idtx = SimpleNamespace(run=run)
        return tx

    def test_two_independent_exact_scope_projections_use_real_policy(self):
        tx = self.transaction()
        for org in ("org-a", "org-b"):
            scope = Scope("organization", OrganizationId(org))
            self.assertIs(tx.decide("organization.read", scope, recovery=True).effect, Effect.ALLOW)
        foreign = Scope("organization", OrganizationId("foreign"))
        self.assertIs(tx.decide("organization.read", foreign, recovery=True).effect, Effect.DENY)

    def test_absent_membership_or_revoked_grants_denies_without_invalid_candidate_tuple(self):
        scope = Scope("organization", OrganizationId("org-a"))
        for membership, grants in ((False, True), (True, False)):
            tx = self.transaction(membership=membership, grants=grants)
            self.assertIs(tx.decide("organization.read", scope, recovery=True).effect, Effect.DENY)


class OwnerWorkflowSourceContracts(unittest.TestCase):
    def test_runtime_fingerprint_build_wiring_and_workflow_guards(self):
        dockerfile = DOCKERFILE.read_text("utf-8")
        compose = COMPOSE.read_text("utf-8")
        script = SCRIPT.read_text("utf-8")
        self.assertIn("ARG NEXUS_RUNTIME_FINGERPRINT", dockerfile)
        self.assertIn('LABEL eaag.acc01.runtime.fingerprint="${NEXUS_RUNTIME_FINGERPRINT}"', dockerfile)
        self.assertGreaterEqual(compose.count("NEXUS_RUNTIME_FINGERPRINT"), 2)
        for token in (
            "'tests/fp005/test_acc01_runtime_integrity.py'",
            "Assert-SourceValidationReport",
            "acc01-source-validation-v1",
            "source-validation.json",
            "candidateDeltaSha256",
            "Get-RuntimeFingerprint",
            "acc01_runtime_fingerprint.py",
            "acc01-runtime-inputs-v1",
            "Ensure-ApplicationRuntime",
            "Assert-RunningApplication",
            "Assert-ProbeEvidence",
            "existing_app_ready",
            "'--force-recreate'",
            "'--no-deps'",
            "Invoke-DurableHTTP -Resume",
            "Invoke-Restart",
            "runtimeEvidence",
            "runtimeFingerprintExpected",
            "runtimeFingerprintActual",
            "runtimeImageId",
        ):
            self.assertIn(token, script)
        self.assertIn("'up','--no-build','-d','app'", script)
        self.assertIn("NEXUS_RUNTIME_FINGERPRINT", script)
        self.assertIn("Get-CandidateManifestHash", script)
        self.assertNotIn("down -v", script)
        self.assertNotIn("Remove-Item -Recurse", script)

    def test_source_report_verification_and_continue_ordering_are_fail_closed(self):
        script = SCRIPT.read_text("utf-8")
        continue_block = script.split("function Invoke-Continue {", 1)[1].split(
            "function Invoke-DurableHTTP {", 1
        )[0]
        ordered = (
            "Invoke-SourceContracts",
            "Assert-SourceValidationReport",
            "Ensure-ApplicationRuntime",
            "Invoke-DurableHTTP -Resume",
            "Invoke-Restart",
        )
        positions = [continue_block.index(token) for token in ordered]
        self.assertEqual(positions, sorted(positions))

        source_block = script.split("function Invoke-SourceContracts {", 1)[1].split(
            "function Invoke-MemoryHTTP {", 1
        )[0]
        for token in (
            "source-contracts.junit.xml",
            "testsCount -gt $skippedCount",
            "failuresCount -eq 0",
            "errorsCount -eq 0",
            "$foundationReport.passed -eq $true",
            "$sourceExitCode",
            "Write-JsonFileExclusive",
        ):
            self.assertIn(token, source_block)

        report_block = script.split("function Assert-SourceValidationReport {", 1)[1].split(
            "function Get-RuntimeFingerprint {", 1
        )[0]
        for token in (
            "acc01-source-validation-v1",
            "status -ne 'passed'",
            "candidateDeltaSha256 -cne $currentCandidate",
            "sourceContracts.status -ne 'passed'",
            "foundation.status -ne 'passed'",
            "[int]$report.foundation.errors -ne 0",
        ):
            self.assertIn(token, report_block)

        runtime_block = script.split("function Ensure-ApplicationRuntime {", 1)[1].split(
            "function Assert-PortFree {", 1
        )[0]
        for token in (
            "--profile','bootstrap','build','app'",
            "'--force-recreate'",
            "'--no-deps'",
            "Assert-RunningApplication",
            "existing_app_ready_runtime_verified",
        ):
            self.assertIn(token, runtime_block)
        self.assertNotIn("postgres", runtime_block)
        self.assertNotIn("migrate", runtime_block)


if __name__ == "__main__":
    unittest.main()
