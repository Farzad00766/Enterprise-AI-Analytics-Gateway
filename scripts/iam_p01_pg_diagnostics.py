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

from eaag_persistence.acc01_diagnostics import (
    ALLOWED_ORIGIN_CERTAINTIES,
    ALLOWED_ORIGIN_EVIDENCE,
    ALLOWED_REJECTION_CATEGORIES,
    DIAGNOSTIC_ROLES,
    classify_failure,
    safe_sqlstate,
    sanitize_authorization_metadata,
)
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
_TRANSLATION_CATEGORIES = frozenset({
    "conflict", "missing_reference", "invalid_state", "authorization_denied",
    "dependency_unavailable",
})
_EXCEPTION_CATEGORIES = frozenset({
    "integrity_error", "dbapi_error", "sqlalchemy_error", "domain_error",
    "validation_error", "unexpected_exception",
})
_CAUSE_CATEGORIES = frozenset({
    "integrity_error", "dbapi_error", "sqlalchemy_error", "invalid_text_representation",
    "undefined_function", "check_violation", "unique_violation", "foreign_key_violation",
    "not_null_violation", "insufficient_privilege", "serialization_failure", "deadlock",
    "lock_unavailable", "capacity_exhausted", "invalid_parameter_value", "raise_exception",
    "operational_error", "data_error", "programming_error", "internal_error",
    "interface_error", "driver_error", "domain_error", "validation_error",
    "unexpected_exception",
})
_ALLOWED_CONTRACTS = frozenset({"owned-persistence", "identity.disable_coordinated"})
_ALLOWED_COMPONENTS = frozenset({
    "eaag_persistence.repositories", "eaag_persistence.iam_postgresql",
    "eaag_application.identity.management", "database-driver", "validation-harness",
    "application", "unknown",
})
_ORIGIN_LAYERS = frozenset({
    "validation-harness", "application", "persistence-translation", "database-driver",
    "unknown",
})
_TYPE_CAUSE_CATEGORIES = {
    "IntegrityError": "integrity_error",
    "DBAPIError": "dbapi_error",
    "SQLAlchemyError": "sqlalchemy_error",
    "InvalidTextRepresentation": "invalid_text_representation",
    "UndefinedFunction": "undefined_function",
    "CheckViolation": "check_violation",
    "UniqueViolation": "unique_violation",
    "ForeignKeyViolation": "foreign_key_violation",
    "NotNullViolation": "not_null_violation",
    "InsufficientPrivilege": "insufficient_privilege",
    "SerializationFailure": "serialization_failure",
    "DeadlockDetected": "deadlock",
    "LockNotAvailable": "lock_unavailable",
    "RaiseException": "raise_exception",
    "InvalidParameterValue": "invalid_parameter_value",
    "OperationalError": "operational_error",
    "DataError": "data_error",
    "ProgrammingError": "programming_error",
    "InternalError": "internal_error",
    "InterfaceError": "interface_error",
    "AssertionError": "validation_error",
    "DomainError": "domain_error",
    "AuthorizationDenied": "domain_error",
    "DependencyUnavailable": "domain_error",
    "ConcurrencyConflict": "domain_error",
    "InvariantViolation": "domain_error",
    "MissingReference": "domain_error",
    "InvalidValue": "domain_error",
}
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


def _text_tuple(value, allowed, limit=8):
    if not isinstance(value, list | tuple):
        return []
    result = []
    for item in value:
        if isinstance(item, str) and item in allowed and item not in result:
            result.append(item)
        if len(result) >= limit:
            break
    return result


def _safe_metadata(error):
    """Read optional persistence metadata through a closed allowlist; never raise."""
    empty = {
        "sqlstate": None, "exceptionCategory": None, "translationCategory": None,
        "contractId": None, "dependencyComponentId": None, "causeChain": [],
        "deniedObject": None, "functionContext": [],
        "authorizationBoundaryId": None, "rejectionCategory": None,
        "effectiveRoleCategory": None, "originCertainty": None,
        "originEvidenceSource": None,
    }
    try:
        metadata = getattr(error, "diagnostic", None)
        result = dict(empty)
        if isinstance(metadata, dict):
            sqlstate = metadata.get("sqlstate")
            sqlstate = sqlstate if (
                isinstance(sqlstate, str) and re.fullmatch(r"[0-9A-Z]{5}", sqlstate)
            ) else None
            exception_category = metadata.get("exceptionCategory")
            if exception_category not in _EXCEPTION_CATEGORIES:
                exception_category = None
            translation = metadata.get("translationCategory")
            if translation not in _TRANSLATION_CATEGORIES:
                translation = None
            contract = metadata.get("contractId")
            if contract not in _ALLOWED_CONTRACTS:
                contract = None
            component = metadata.get("dependencyComponentId")
            if component not in _ALLOWED_COMPONENTS:
                component = None
            result.update({
                "sqlstate": sqlstate, "exceptionCategory": exception_category,
                "translationCategory": translation, "contractId": contract,
                "dependencyComponentId": component,
                "causeChain": _text_tuple(metadata.get("causeChain"), _CAUSE_CATEGORIES),
            })
        authorization = getattr(error, "authorization_diagnostic", None)
        if isinstance(authorization, dict):
            safe = sanitize_authorization_metadata(authorization)
            result.update({
                "deniedObject": safe["deniedObject"],
                "functionContext": safe["functionContext"],
                "authorizationBoundaryId": safe["authorizationBoundaryId"] or None,
                "rejectionCategory": (
                    safe["rejectionCategory"]
                    if safe["rejectionCategory"] in ALLOWED_REJECTION_CATEGORIES
                    else None
                ),
                "effectiveRoleCategory": (
                    safe["effectiveRoleCategory"]
                    if safe["effectiveRoleCategory"] in DIAGNOSTIC_ROLES
                    else None
                ),
                "originCertainty": (
                    safe["originCertainty"]
                    if safe["originCertainty"] in ALLOWED_ORIGIN_CERTAINTIES
                    else None
                ),
                "originEvidenceSource": (
                    safe["originEvidenceSource"]
                    if safe["originEvidenceSource"] in ALLOWED_ORIGIN_EVIDENCE
                    else None
                ),
            })
        return result
    except BaseException:
        return empty


def _fallback_category(value, *, top_level=False):
    try:
        kind = type(value)
        for base in kind.__mro__:
            name = base.__name__
            if name in _TYPE_CAUSE_CATEGORIES:
                return _TYPE_CAUSE_CATEGORIES[name]
    except BaseException:
        pass
    if top_level:
        return "validation_error" if isinstance(value, AssertionError) else "unexpected_exception"
    return "driver_error"


def _fallback_cause_chain(error):
    try:
        nodes = []
        seen = set()
        queue = [error]
        while queue and len(nodes) < 8:
            node = queue.pop(0)
            if node is None or id(node) in seen:
                continue
            seen.add(id(node))
            nodes.append(node)
            for name in ("orig", "__cause__", "__context__"):
                try:
                    candidate = getattr(node, name, None)
                except BaseException:
                    candidate = None
                if candidate is not None and id(candidate) not in seen:
                    queue.append(candidate)
        result = []
        for index, node in enumerate(nodes):
            category = _fallback_category(node, top_level=index == 0)
            if category in _CAUSE_CATEGORIES and category not in result:
                result.append(category)
            if len(result) >= 8:
                break
        return result
    except BaseException:
        return []


def _has_orig(error):
    try:
        return getattr(error, "orig", None) is not None
    except BaseException:
        return False


def _fallback_origin(error):
    if isinstance(error, AssertionError):
        return "validation-harness"
    if _has_orig(error):
        return "database-driver"
    return "application"


def _fallback_component(error, origin):
    if origin == "validation-harness":
        return "validation-harness"
    if origin == "database-driver":
        return "database-driver"
    return "application"


def _safe_legacy_diagnostic(error):
    fallback = {
        "sqlstate": _safe_sqlstate(error),
        "deniedObject": None,
        "functionContext": [],
        "authorizationBoundaryId": "unclassified",
        "rejectionCategory": "unclassified",
        "effectiveRoleCategory": None,
        "originCertainty": "inferred",
        "originEvidenceSource": "exception-type-inference",
        "rawExceptionExcluded": True,
        "sqlAndParameterValuesExcluded": True,
    }
    try:
        value = sanitized_postgresql_diagnostic(error)
        if isinstance(value, dict):
            state = value.get("sqlstate")
            denied = value.get("deniedObject")
            contexts = value.get("functionContext")
            boundary = value.get("authorizationBoundaryId")
            rejection = value.get("rejectionCategory")
            role = value.get("effectiveRoleCategory")
            certainty = value.get("originCertainty")
            evidence = value.get("originEvidenceSource")
            return {
                "sqlstate": state if isinstance(state, str) else None,
                "deniedObject": denied if isinstance(denied, dict) else None,
                "functionContext": contexts if isinstance(contexts, list) else [],
                "authorizationBoundaryId": (
                    boundary if isinstance(boundary, str) else "unclassified"
                ),
                "rejectionCategory": (
                    rejection if rejection in ALLOWED_REJECTION_CATEGORIES
                    else "unclassified"
                ),
                "effectiveRoleCategory": (
                    role if role in DIAGNOSTIC_ROLES else None
                ),
                "originCertainty": (
                    certainty if certainty in ALLOWED_ORIGIN_CERTAINTIES
                    else "inferred"
                ),
                "originEvidenceSource": (
                    evidence if evidence in ALLOWED_ORIGIN_EVIDENCE
                    else "exception-type-inference"
                ),
                "rawExceptionExcluded": True,
                "sqlAndParameterValuesExcluded": True,
            }
    except BaseException:
        pass
    return fallback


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
        self.fixture_transaction_outcome = "not_started"
        self.application_transaction_outcome = "not_started"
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

    @staticmethod
    def _phase_scope(phase):
        if phase == "fixture-init":
            return "fixture"
        if phase == "application-scenarios":
            return "application"
        return "other"

    def _current_transaction_scope(self):
        if self.current is not None:
            return self._phase_scope(self.current.get("phase"))
        if self.transaction_events:
            return self.transaction_events[-1].get("scope", "other")
        return None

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
            scope = self._phase_scope(phase)
            if scope == "fixture":
                self.fixture_transaction_outcome = "unknown"
            elif scope == "application":
                self.application_transaction_outcome = "unknown"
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
        scope = self._phase_scope(phase)
        self.transaction_outcome = outcome
        if scope == "fixture":
            self.fixture_transaction_outcome = outcome
        elif scope == "application":
            self.application_transaction_outcome = outcome
        if len(self.transaction_events) < 64:
            self.transaction_events.append({
                "phase": phase, "outcome": outcome, "scope": scope,
            })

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
            except BaseException:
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
        outcome = (
            self.transaction_outcome
            if self.transaction_outcome in _TRANSACTION_OUTCOMES else "unknown"
        )
        confirmed = outcome in {"not_started", "committed", "rolled_back"}
        fixture_outcome = (
            self.fixture_transaction_outcome
            if self.fixture_transaction_outcome in _TRANSACTION_OUTCOMES else "unknown"
        )
        application_outcome = (
            self.application_transaction_outcome
            if self.application_transaction_outcome in _TRANSACTION_OUTCOMES else "unknown"
        )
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
            "deniedObject": None,
            "functionContext": [],
            "catalogObject": None,
            "dependencyComponentId": None,
            "contractId": None,
            "applicationOperationId": None,
            "failureOriginLayer": None,
            "failureOriginCertainty": None,
            "failureOriginEvidence": None,
            "exceptionCategory": None,
            "translationCategory": None,
            "causeChain": [],
            "recoveredSqlstate": None,
            "authorizationBoundaryId": None,
            "rejectionCategory": None,
            "effectiveRoleCategory": None,
            "transactionPhase": (
                (self.current or {}).get("phase")
                or (self.transaction_events[-1]["phase"] if self.transaction_events else None)
            ),
            "transactionOutcomeScope": self._current_transaction_scope(),
            "transactionOutcome": outcome,
            "transactionOutcomeConfirmed": confirmed,
            "transactionOutcomeCertainty": "confirmed" if confirmed else "indeterminate",
            "fixtureTransactionOutcome": fixture_outcome,
            "fixtureTransactionOutcomeConfirmed": (
                fixture_outcome in {"not_started", "committed", "rolled_back"}
            ),
            "applicationTransactionOutcome": application_outcome,
            "applicationTransactionOutcomeConfirmed": (
                application_outcome in {"not_started", "committed", "rolled_back"}
            ),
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
        report["transactionOutcomeConfirmed"] = True
        report["transactionOutcomeCertainty"] = "confirmed"
        return report

    def failure_report(self, error):
        self.status = "failed"
        current = self.current or {}
        report = self._base_report("failed")
        legacy = _safe_legacy_diagnostic(error)
        metadata = _safe_metadata(error)
        recovered = _safe_sqlstate(error) or legacy.get("sqlstate")
        if recovered is None:
            recovered = metadata.get("sqlstate")
        translation = metadata.get("translationCategory")
        metadata_origin = "persistence-translation" if translation is not None else None
        origin = metadata_origin or _fallback_origin(error)
        if origin not in _ORIGIN_LAYERS:
            origin = "unknown"
        component = metadata.get("dependencyComponentId") or _fallback_component(error, origin)
        if component not in _ALLOWED_COMPONENTS:
            component = "unknown"
        exception_category = metadata.get("exceptionCategory") or _fallback_category(
            error, top_level=True,
        )
        if exception_category not in _EXCEPTION_CATEGORIES:
            exception_category = "unexpected_exception"
        cause_chain = metadata.get("causeChain") or _fallback_cause_chain(error)
        denied_object = metadata.get("deniedObject") or legacy.get("deniedObject")
        function_context = (
            metadata.get("functionContext") or legacy.get("functionContext") or []
        )
        boundary = (
            metadata.get("authorizationBoundaryId")
            or legacy.get("authorizationBoundaryId")
            or "unclassified"
        )
        rejection = metadata.get("rejectionCategory") or legacy.get("rejectionCategory")
        if rejection not in ALLOWED_REJECTION_CATEGORIES:
            rejection = "unclassified"
        role = metadata.get("effectiveRoleCategory") or legacy.get("effectiveRoleCategory")
        if role not in DIAGNOSTIC_ROLES:
            role = None
        certainty = metadata.get("originCertainty") or legacy.get("originCertainty")
        if certainty not in ALLOWED_ORIGIN_CERTAINTIES:
            certainty = (
                "confirmed"
                if (translation is not None or recovered is not None)
                else "inferred"
            )
        evidence_source = (
            metadata.get("originEvidenceSource") or legacy.get("originEvidenceSource")
        )
        if evidence_source not in ALLOWED_ORIGIN_EVIDENCE:
            evidence_source = (
                "persistence-translation-metadata"
                if translation is not None
                else "exception-type-inference"
            )
        outcome = report["transactionOutcome"]
        confirmed = outcome in {"not_started", "committed", "rolled_back"}
        report.update({
            "failedCheckId": current.get("checkId"),
            "fixtureInitializationPhase": current.get("fixturePhase") or self.fixture_phase,
            "operationCategory": current.get("operationCategory"),
            "expectedOutcomeCategory": current.get("expectedOutcomeCategory"),
            "observedOutcomeCategory": _safe_observed(error),
            "failureClassification": _safe_classification(error),
            "sqlstate": recovered,
            "diagnostic": legacy,
            "deniedObject": denied_object,
            "functionContext": function_context,
            "catalogObject": _safe_catalog_object(error),
            "dependencyComponentId": component,
            "contractId": metadata.get("contractId"),
            "applicationOperationId": current.get("checkId"),
            "failureOriginLayer": origin,
            "failureOriginCertainty": certainty,
            "failureOriginEvidence": evidence_source,
            "exceptionCategory": exception_category,
            "translationCategory": translation,
            "causeChain": cause_chain,
            "recoveredSqlstate": recovered,
            "authorizationBoundaryId": boundary,
            "rejectionCategory": rejection,
            "effectiveRoleCategory": role,
            "transactionOutcomeConfirmed": confirmed,
            "transactionOutcomeCertainty": "confirmed" if confirmed else "indeterminate",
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
