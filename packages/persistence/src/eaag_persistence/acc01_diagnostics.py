"""Bounded ACC-01 persistence/coordination diagnostics; never raw causes or values."""

import logging
import re

from eaag_application.audit.operation_ports import (
    current_management_operation,
    current_request_correlation,
)
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    DomainError,
    InvalidValue,
    InvariantViolation,
    MissingReference,
    ScopeMismatch,
)

LOGGER_NAME = "eaag.acc01.runtime"
SAFE_TOKEN = re.compile(r"^[a-z][a-z0-9_.-]{0,127}$")
REQUEST_ID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)
SQLSTATE = re.compile(r"^[0-9A-Z]{5}$")
ALLOWED_OPERATIONS = frozenset({
    "organization.discover", "workspace.discover",
    "organization.read", "organization.list", "workspace.read", "workspace.list",
    "http_dispatch", "organization.create", "organization.update",
    "organization.suspend", "organization.reactivate",
    "organization.settings.update", "organization.initial-administration",
    "workspace.create", "workspace.update", "workspace.suspend",
    "workspace.reactivate", "workspace.settings.update",
})
ALLOWED_STAGES = frozenset({
    "discovery_roles_projection", "discovery_roles_decode",
    "discovery_candidates_projection", "discovery_authorization",
    "discovery_resource_hydration",
    "discovery_membership_projection", "discovery_membership_binding",
    "configure_autocommit", "acquire_session_advisory_lock",
    "configure_serializable", "acquire_connection", "connection_acquire",
    "connection_validation", "transaction_begin", "profile_verification",
    "isolation_check", "operation_execute", "transaction_commit",
    "connection_cleanup", "operator_connection", "operator_connection_validation",
    "operator_transaction_begin", "operator_isolation_check", "approval_issue",
    "approval_commit", "operator_cleanup", "approval_binding",
    "management_execution", "unhandled_request_exception",
})
ALLOWED_CATEGORIES = frozenset({
    "authorization_denied", "dependency_unavailable", "invalid_input",
    "invalid_state", "conflict", "missing_reference", "scope_mismatch",
    "domain_rejected", "coordination_configuration", "coordination_failure",
    "persistence_failure", "transaction_indeterminate", "cleanup_failure",
    "unexpected_failure",
})
ALLOWED_OUTCOMES = frozenset({
    "unknown",
    "not_started", "rolled_back", "committed", "indeterminate", "not_established",
})


def safe_token(value, default="unknown"):
    return value if isinstance(value, str) and (
        SAFE_TOKEN.fullmatch(value) or REQUEST_ID.fullmatch(value)
    ) else default


def safe_sqlstate(error):
    candidates = []
    diagnostic = getattr(error, "diagnostic", None)
    if isinstance(diagnostic, dict):
        candidates.append(diagnostic.get("sqlstate"))
    for source in (
        error, getattr(error, "orig", None), getattr(getattr(error, "orig", None), "diag", None),
    ):
        if source is not None:
            candidates.append(getattr(source, "sqlstate", None))
    for value in candidates:
        if isinstance(value, str) and SQLSTATE.fullmatch(value):
            return value
    return None


def classify_failure(error):
    if isinstance(error, AuthorizationDenied):
        return "authorization_denied"
    if isinstance(error, MissingReference):
        return "missing_reference"
    if isinstance(error, ScopeMismatch):
        return "scope_mismatch"
    if isinstance(error, ConcurrencyConflict):
        return "conflict"
    if isinstance(error, (InvalidValue, InvariantViolation)):
        return "invalid_state"
    if isinstance(error, DependencyUnavailable):
        return "dependency_unavailable"
    if isinstance(error, DomainError):
        return "domain_rejected"
    state = safe_sqlstate(error)
    if state == "42501":
        return "authorization_denied"
    if state in {"40001", "40P01", "23505"}:
        return "conflict"
    if state in {"23514", "23503"}:
        return "invalid_state"
    if state in {"55P03", "53000"}:
        return "coordination_failure"
    return "unexpected_failure"


def _outcome_name(value):
    return safe_token(value, "not_established")


def report_failure(*, stage, error=None, operation=None, category=None,
                   transaction_outcome="not_established", cleanup_failures=()):
    correlation = current_request_correlation()
    request_id = (
        correlation if isinstance(correlation, str) and REQUEST_ID.fullmatch(correlation)
        else "unavailable"
    )
    operation_value = safe_token(
        operation if operation is not None else current_management_operation(),
    )
    operation_token = operation_value if operation_value in ALLOWED_OPERATIONS else "unknown"
    stage_value = safe_token(stage)
    stage_token = stage_value if stage_value in ALLOWED_STAGES else "unknown"
    chosen = safe_token(category, "") if category is not None else ""
    if chosen not in ALLOWED_CATEGORIES:
        chosen = classify_failure(error)
    if chosen not in ALLOWED_CATEGORIES:
        chosen = "unexpected_failure"
    state = safe_sqlstate(error) if error is not None else None
    outcome = _outcome_name(transaction_outcome)
    if outcome not in ALLOWED_OUTCOMES:
        outcome = "not_established"
    cleanup = []
    try:
        for item in tuple(cleanup_failures or ()):
            cleanup.append(classify_failure(item))
    except Exception:
        cleanup.append("cleanup_failure")
    cleanup_text = ",".join(cleanup) if cleanup else "none"
    try:
        logging.getLogger(LOGGER_NAME).error(
            "ACC-01 runtime diagnostic; request_id=%s; operation=%s; stage=%s; "
            "category=%s; sqlstate=%s; transaction=%s; cleanup=%s",
            request_id, operation_token, stage_token, chosen, state or "none",
            outcome, cleanup_text,
            extra={
                "request_id": request_id,
                "operation": operation_token,
                "stage": stage_token,
                "category": chosen,
                "sqlstate": state or "none",
                "transaction_outcome": outcome,
                "cleanup": cleanup_text,
            },
            exc_info=None,
            stack_info=False,
        )
    except Exception:
        # Diagnostics must never mask or alter fail-closed behavior.
        pass
