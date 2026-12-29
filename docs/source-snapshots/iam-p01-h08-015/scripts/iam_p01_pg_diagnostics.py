"""Sanitized, versioned diagnostics for the isolated PostgreSQL validation path.

No database, network, credential or artifact access happens on import. The
tracker records stable check/phase identifiers and allowlisted structural error
metadata only. Diagnostic generation is best-effort and must never replace or
mask the primary validation failure or change its authoritative exit status.
"""
from __future__ import annotations

import json
import re
import sys
from contextlib import contextmanager
from pathlib import Path

from eaag_persistence.acc01_diagnostics import classify_failure, safe_sqlstate
from iam_p01_preparation import sanitized_postgresql_diagnostic

SCHEMA_VERSION = "iam-p01-pg-validation-diagnostics-v1"
STAGE_ID = "PostgreSQL"
DIAGNOSTICS_FILENAME = "postgresql-validation-diagnostics.json"
_MAX_COMPLETED_CHECKS = 256
_CHECK_ID = re.compile(r"^[a-z][a-z0-9._-]{0,127}$")
_PHASE_ID = re.compile(r"^[a-z][a-z0-9-]{0,63}$")
_REVISION = re.compile(r"^acc01_[0-9]{3}$")
_OPERATION_CATEGORIES = frozenset({
    "target-verification", "engine-construction", "fixture-insert", "fixture-update",
    "read-model", "identity-mutation", "membership-mutation", "session-mutation",
    "concurrency-regression", "rollback-regression", "constraint-regression",
    "fence-regression", "chain-verification", "evidence-write",
    "authorization-denial",
})
_EXPECTED_OUTCOMES = frozenset({
    "succeeded", "accepted", "rejected", "denied-expected",
})
_OBSERVED_OUTCOMES = frozenset({
    "succeeded", "database-rejected", "condition-failed", "exception", "not-started",
})
_FAILURE_CLASSIFICATIONS = frozenset({
    "authorization_denied", "dependency_unavailable", "invalid_input", "invalid_state",
    "conflict", "missing_reference", "scope_mismatch", "domain_rejected",
    "coordination_configuration", "coordination_failure", "persistence_failure",
    "transaction_indeterminate", "cleanup_failure", "unexpected_failure",
})
_TRANSACTION_OUTCOMES = frozenset({
    "not_started", "unknown", "active", "committed", "rolled_back",
    "rollback_indeterminate", "commit_indeterminate",
})
_ALLOWED_TABLES = {
    "organization": frozenset({
        "organizations", "workspaces", "organization_memberships",
        "workspace_memberships",
    }),
    "governance": frozenset({
        "roles", "role_permissions", "assignments", "administrative_coverage",
        "iam_p01_platform_authorities", "iam_p01_admissions",
    }),
    "identity": frozenset({
        "principals", "credentials", "sessions", "iam_operation_receipts",
    }),
    "audit": frozenset({
        "events", "outbox", "platform_chain_state", "integrity_blocks",
        "iam_p01_integrity_fences", "claim_ids",
    }),
}
_ALLOWED_CONSTRAINTS = frozenset({
    "organizations_pkey", "workspaces_pkey", "workspace_scoped_key",
    "workspace_org_fk", "workspace_parent_fk", "workspace_parent_not_self",
    "workspace_identifiers", "workspace_text", "workspace_status",
    "workspace_owner_type", "workspace_version", "workspace_timezone",
    "workspace_policies", "workspace_timestamps", "org_identifiers", "org_text",
    "org_status", "org_owner_type", "org_version", "org_timezone", "org_timestamps",
    "organization_memberships_pkey", "organization_memberships_status_check",
    "workspace_memberships_pkey", "workspace_memberships_status_check",
    "roles_pkey", "roles_organization_id_role_id_scope_type_key",
    "role_permissions_pkey", "assignments_pkey", "assignment_unique_org",
    "assignment_unique_workspace", "administrative_coverage_pkey",
    "principals_pkey", "credentials_pkey", "sessions_pkey", "sessions_session_id_key",
    "iam_operation_receipts_pkey", "iam_p01_platform_authorities_pkey",
    "iam_p01_platform_authorities_principal_id_key", "iam_p01_admissions_pkey",
    "iam_p01_integrity_fences_pkey", "events_pkey", "events_audit_event_id_key",
    "outbox_pkey", "claim_ids_pkey", "platform_chain_state_pkey",
    "integrity_blocks_pkey",
})
_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")


def _text(value, pattern):
    return value if isinstance(value, str) and pattern.fullmatch(value) else None


def _safe_catalog_object(error):
    """Keep only allowlisted schema/table/constraint identifiers, never messages."""
    try:
        diagnostic = getattr(getattr(error, "orig", error), "diag", None)
        schema = getattr(diagnostic, "schema_name", None)
        table = getattr(diagnostic, "table_name", None)
        constraint = getattr(diagnostic, "constraint_name", None)
        result = {}
        if isinstance(schema, str) and schema in _ALLOWED_TABLES:
            result["schema"] = schema
            if (
                isinstance(table, str)
                and table in _ALLOWED_TABLES[schema]
                and _IDENTIFIER.fullmatch(table)
            ):
                result["table"] = table
        if (
            isinstance(constraint, str)
            and constraint in _ALLOWED_CONSTRAINTS
            and _IDENTIFIER.fullmatch(constraint)
        ):
            result["constraint"] = constraint
        return result or None
    except BaseException:
        return None


def _safe_sqlstate(error):
    try:
        value = safe_sqlstate(error)
        return value if isinstance(value, str) else None
    except BaseException:
        return None


def _safe_classification(error):
    try:
        value = classify_failure(error)
        if value in _FAILURE_CLASSIFICATIONS:
            return value
    except BaseException:
        pass
    sqlstate = _safe_sqlstate(error)
    if sqlstate == "42501":
        return "authorization_denied"
    if sqlstate in {"40001", "40P01", "23505"}:
        return "conflict"
    if sqlstate in {"23514", "23503"}:
        return "invalid_state"
    return "unexpected_failure"


def _safe_observed(error):
    if _safe_sqlstate(error) is not None:
        return "database-rejected"
    if isinstance(error, AssertionError):
        return "condition-failed"
    return "exception"


def _safe_legacy_diagnostic(error):
    try:
        value = sanitized_postgresql_diagnostic(error)
        if isinstance(value, dict):
            return {
                "sqlstate": value.get("sqlstate") if isinstance(value.get("sqlstate"), str) else None,
                "deniedObject": value.get("deniedObject")
                if isinstance(value.get("deniedObject"), dict) else None,
                "functionContext": value.get("functionContext")
                if isinstance(value.get("functionContext"), list) else [],
                "rawExceptionExcluded": True,
                "sqlAndParameterValuesExcluded": True,
            }
    except BaseException:
        pass
    return {
        "sqlstate": _safe_sqlstate(error),
        "deniedObject": None,
        "functionContext": [],
        "rawExceptionExcluded": True,
        "sqlAndParameterValuesExcluded": True,
    }


class _DiagnosticTransaction:
    """Best-effort connection/transaction owner for confirmed outcome reporting."""

    def __init__(self, connection, transaction):
        self.connection = connection
        self.transaction = transaction


class PostgreSQLValidationDiagnostics:
    def __init__(
        self, *, installed_revision="acc01_008", run_id=None,
        candidate_sha256=None, max_completed_checks=_MAX_COMPLETED_CHECKS,
    ):
        self.installed_revision = _text(installed_revision, _REVISION)
        self.run_id = None
        self.candidate_sha256 = None
        self.bind(run_id=run_id, candidate_sha256=candidate_sha256)
        self.max_completed_checks = max_completed_checks
        self.completed = []
        self.current = None
        self.fixture_phase = None
        self.transaction_outcome = "not_started"
        self.database_scope_started = False
        self.transaction_events = []
        self.close_failure_category = None
        self.rollback_failure_category = None
        self.status = "in_progress"

    def bind(self, *, run_id=None, candidate_sha256=None, installed_revision=None):
        if isinstance(run_id, str) and re.fullmatch(r"nexus-val-[a-f0-9]{32}", run_id):
            self.run_id = run_id
        if isinstance(candidate_sha256, str) and re.fullmatch(r"[a-f0-9]{64}", candidate_sha256):
            self.candidate_sha256 = candidate_sha256
        if installed_revision is not None:
            self.installed_revision = _text(installed_revision, _REVISION)

    def mark_database_operations(self):
        self.database_scope_started = True
        if self.transaction_outcome == "not_started":
            self.transaction_outcome = "unknown"

    def begin(
        self, check_id, *, phase, operation, fixture_phase=None,
        expected="succeeded",
    ):
        check = _text(check_id, _CHECK_ID)
        phase = _text(phase, _PHASE_ID)
        operation = operation if operation in _OPERATION_CATEGORIES else "read-model"
        expected = expected if expected in _EXPECTED_OUTCOMES else "succeeded"
        fixture = _text(fixture_phase, _PHASE_ID) if fixture_phase is not None else None
        if check is None or phase is None:
            return False
        if self.current is not None:
            self.complete()
        if self.database_scope_started:
            self.transaction_outcome = "unknown"
        self.current = {
            "checkId": check, "phase": phase, "fixturePhase": fixture,
            "operationCategory": operation, "expectedOutcomeCategory": expected,
        }
        if fixture is not None:
            self.fixture_phase = fixture
        return True

    def set_fixture_phase(self, fixture_phase):
        fixture = _text(fixture_phase, _PHASE_ID)
        if fixture is not None:
            self.fixture_phase = fixture
            if self.current is not None:
                self.current["fixturePhase"] = fixture

    def complete(self):
        if self.current is None:
            return False
        if len(self.completed) < self.max_completed_checks:
            self.completed.append(self.current["checkId"])
        self.current = None
        self.fixture_phase = None
        return True

    @contextmanager
    def step(self, check_id, **options):
        started = self.begin(check_id, **options)
        try:
            yield
        except BaseException:
            raise
        if started:
            self.complete()

    def _record_transaction(self, phase, outcome):
        self.transaction_outcome = outcome
        if len(self.transaction_events) < 64:
            self.transaction_events.append({"phase": phase, "outcome": outcome})

    @contextmanager
    def transaction(self, engine, *, phase="database"):
        safe_phase = _text(phase, _PHASE_ID) or "database"
        connection = engine.connect()
        transaction = None
        try:
            transaction = connection.begin()
            self._record_transaction(safe_phase, "active")
            try:
                yield connection
            except BaseException as error:
                try:
                    transaction.rollback()
                except BaseException as rollback_error:
                    self.rollback_failure_category = type(rollback_error).__name__
                    self._record_transaction(safe_phase, "rollback_indeterminate")
                else:
                    self._record_transaction(safe_phase, "rolled_back")
                raise
            else:
                try:
                    transaction.commit()
                except BaseException:
                    self._record_transaction(safe_phase, "commit_indeterminate")
                    raise
                else:
                    self._record_transaction(safe_phase, "committed")
        finally:
            try:
                connection.close()
            except BaseException as close_error:
                self.close_failure_category = type(close_error).__name__
                if sys.exc_info()[0] is None:
                    raise

    def _base_report(self, status):
        return {
            "schemaVersion": SCHEMA_VERSION,
            "stageId": STAGE_ID,
            "status": status,
            "runId": self.run_id,
            "candidateSha256": self.candidate_sha256,
            "installedRevision": self.installed_revision,
            "completedCheckIds": list(self.completed),
            "completedCheckCount": len(self.completed),
            "completedCheckCountTruncated": len(self.completed) >= self.max_completed_checks,
            "failedCheckId": None,
            "fixtureInitializationPhase": None,
            "operationCategory": None,
            "expectedOutcomeCategory": None,
            "observedOutcomeCategory": None,
            "failureClassification": None,
            "sqlstate": None,
            "diagnostic": None,
            "catalogObject": None,
            "transactionOutcome": self.transaction_outcome
            if self.transaction_outcome in _TRANSACTION_OUTCOMES else "unknown",
            "transactionEvents": list(self.transaction_events),
            "rollbackFailureCategory": self.rollback_failure_category,
            "closeFailureCategory": self.close_failure_category,
            "redaction": {
                "rawExceptionExcluded": True,
                "sqlAndParameterValuesExcluded": True,
                "credentialsAndConnectionStringsExcluded": True,
                "rowContentsExcluded": True,
            },
            "productionAllowed": False,
        }

    def success_report(self):
        self.status = "passed"
        report = self._base_report("passed")
        report["transactionOutcome"] = (
            self.transaction_outcome
            if self.transaction_outcome in {"committed", "rolled_back"}
            else "committed"
        )
        return report

    def failure_report(self, error):
        self.status = "failed"
        current = self.current or {}
        report = self._base_report("failed")
        legacy = _safe_legacy_diagnostic(error)
        report.update({
            "failedCheckId": current.get("checkId"),
            "fixtureInitializationPhase": current.get("fixturePhase") or self.fixture_phase,
            "operationCategory": current.get("operationCategory"),
            "expectedOutcomeCategory": current.get("expectedOutcomeCategory"),
            "observedOutcomeCategory": _safe_observed(error),
            "failureClassification": _safe_classification(error),
            "sqlstate": _safe_sqlstate(error),
            "diagnostic": legacy,
            "catalogObject": _safe_catalog_object(error),
        })
        return report

    @staticmethod
    def serialize(report):
        return json.dumps(report, sort_keys=True, separators=(",", ":"))


def write_diagnostics_file(output_path, report):
    """Persist sanitized diagnostics beside the validator output; never raise."""
    try:
        output = Path(output_path)
        path = output.parent / DIAGNOSTICS_FILENAME
        if output.is_symlink() or not output.parent.is_dir() or path.is_symlink():
            return None
        with path.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        return path
    except BaseException:
        return None
