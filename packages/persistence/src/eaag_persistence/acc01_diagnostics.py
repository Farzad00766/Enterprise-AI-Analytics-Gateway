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

# Shared closed diagnostic allowlists. These are structural names only; raw
# driver messages, SQL text, parameters, row contents and credentials are never
# copied into diagnostic metadata by either persistence or validation layers.
DIAGNOSTIC_SCHEMAS = frozenset({
    "acc01_target", "audit", "governance", "identity", "organization",
})
DIAGNOSTIC_FUNCTIONS = frozenset({
    "audit.append_event", "audit.fp004_append_platform",
    "audit.fp005_append_management", "audit.fp005_platform_chain_advance",
    "audit.fp005_platform_chain_lock", "audit.fp005_platform_history_bound",
    "audit.fp005_platform_history_page", "audit.iam_p01_activity",
    "audit.iam_p01_append_platform", "audit.iam_p01_append_scoped",
    "audit.iam_p01_integrity_block_fence",
    "audit.iam_p01_integrity_status_serializable",
    "audit.iam_p01_scoped_head", "audit.iam_p01_touch_integrity_fence",
    "audit.integrity_lock", "audit.integrity_status", "audit.require_scope",
    "governance.acc01_roles", "governance.acc01_workspace_roles",
    "governance.assert_subject_continuity", "governance.coordinated_writer_guard",
    "governance.iam_p01_admit_subject", "governance.iam_p01_assert_coverage",
    "governance.iam_p01_emit_audit", "governance.iam_p01_enroll_platform",
    "governance.iam_p01_execute", "governance.iam_p01_facts",
    "governance.iam_p01_has_permission", "governance.iam_p01_platform_permissions",
    "governance.iam_p01_platforms", "governance.iam_p01_require",
    "governance.lock_subject_organizations", "governance.subject_is_managed",
    "identity.context_session", "identity.iam_p01_authenticate",
    "identity.iam_p01_directory", "identity.iam_p01_lifecycle",
    "identity.iam_p01_read", "identity.iam_p01_receipt",
    "identity.iam_p01_record_receipt", "identity.managed_disable_guard",
    "identity.principal_eligibility", "organization.acc01_membership",
    "organization.context_membership", "organization.iam_p01_eligible_scopes",
    "organization.iam_p01_member", "organization.iam_p01_organization_active",
    "organization.iam_p01_subject_organizations",
    "organization.iam_p01_workspace_effective",
    "organization.managed_lifecycle_guard", "organization.valid_identifier",
    "organization.valid_timezone",
})
DIAGNOSTIC_RELATIONS = frozenset({
    "audit.claim_ids", "audit.events", "audit.iam_p01_integrity_fences",
    "audit.integrity_blocks", "audit.outbox", "audit.platform_chain_state",
    "governance.administrative_coverage", "governance.assignments",
    "governance.iam_p01_admissions", "governance.iam_p01_platform_authorities",
    "governance.permissions", "governance.role_permissions", "governance.roles",
    "identity.capabilities", "identity.credentials", "identity.iam_operation_receipts",
    "identity.installation", "identity.principals", "identity.sessions",
    "identity.throttles", "organization.organization_memberships",
    "organization.organizations", "organization.workspace_memberships",
    "organization.workspaces",
})
DIAGNOSTIC_SEQUENCES = frozenset({"audit.audit_sequence"})
DIAGNOSTIC_ROLES = frozenset({
    "eaag_fp005_execution_owner", "eaag_fp005_management", "eaag_fp005_operator",
    "eaag_s02_owner", "eaag_s03_identity", "eaag_s041_governance_cap",
    "eaag_s041_identity_cap", "eaag_s051_governance_read",
    "eaag_s051_identity_read", "eaag_s051_organization_read",
    "eaag_s06_audit_delivery", "eaag_s06_audit_reader", "eaag_s06_audit_writer",
    "nexus_validation_owner", "unknown",
})
DIAGNOSTIC_OPERATIONS = frozenset({
    "SQL statement", "RAISE", "PERFORM", "RETURN QUERY", "RETURN", "IF", "assignment",
})
REJECTION_CATEGORIES = {
    "22P02": "invalid_text_representation",
    "22023": "invalid_parameter_value",
    "23502": "not_null_violation",
    "23503": "foreign_key_violation",
    "23505": "unique_violation",
    "23514": "check_violation",
    "40001": "serialization_failure",
    "40P01": "deadlock_detected",
    "42501": "insufficient_privilege",
    "42601": "syntax_error",
    "42703": "undefined_column",
    "42883": "undefined_function",
    "42P01": "undefined_table",
    "53000": "insufficient_resources",
    "55P03": "lock_not_available",
}
ALLOWED_REJECTION_CATEGORIES = frozenset(REJECTION_CATEGORIES.values()) | {"unclassified"}
ALLOWED_ORIGIN_CERTAINTIES = frozenset({"confirmed", "inferred"})
ALLOWED_ORIGIN_EVIDENCE = frozenset({
    "raw-driver-diag", "driver-sqlstate", "persistence-translation-metadata",
    "exception-type-inference", "unclassified",
})
_DIAGNOSTIC_FUNCTION_CONTEXT = re.compile(
    r'\s*PL/pgSQL function ([A-Za-z_][A-Za-z_0-9.]*)(?:\([^)\n]*\))? '
    r'line ([0-9]{1,6}) at (SQL statement|RAISE|PERFORM|RETURN QUERY|RETURN|IF|assignment)\s*'
)
_DIAGNOSTIC_DENIED = re.compile(
    r'permission denied for (schema|table|relation|sequence|function) '
    r'(?:"([A-Za-z_][A-Za-z_0-9.]*)"|([A-Za-z_][A-Za-z_0-9.]*))'
)


def _safe_object_identifier(kind, name):
    """Return an allowlisted structural object identifier, never raw text."""
    allowed = {
        "schema": DIAGNOSTIC_SCHEMAS,
        "table": DIAGNOSTIC_RELATIONS,
        "relation": DIAGNOSTIC_RELATIONS,
        "sequence": DIAGNOSTIC_SEQUENCES,
        "function": DIAGNOSTIC_FUNCTIONS,
    }.get(kind, frozenset())
    if not isinstance(name, str) or not SAFE_TOKEN.fullmatch(name):
        return None
    if name in allowed:
        return {"kind": kind, "identifier": name}
    matches = sorted(item for item in allowed if item.rsplit(".", 1)[-1] == name)
    if matches:
        return {"kind": kind, "unqualifiedIdentifier": name,
                "sourceCandidates": matches, "schemaResolved": False}
    return {"kind": kind, "identifierExcluded": True}


def _safe_function_contexts(context_text):
    contexts = []
    if not isinstance(context_text, str):
        return contexts
    for line in context_text.splitlines():
        if len(contexts) >= 16:
            break
        match = _DIAGNOSTIC_FUNCTION_CONTEXT.fullmatch(line)
        if not match:
            continue
        name = match[1]
        names = [name] if name in DIAGNOSTIC_FUNCTIONS else [
            item for item in DIAGNOSTIC_FUNCTIONS
            if item.rsplit(".", 1)[-1] == name
        ]
        if len(names) != 1:
            continue
        row = {"function": names[0], "functionLine": int(match[2]),
               "operation": match[3]}
        if row not in contexts:
            contexts.append(row)
    return contexts


def _boundary_from_context(denied_object, contexts):
    if isinstance(denied_object, dict) and not denied_object.get("identifierExcluded"):
        kind = denied_object.get("kind")
        identifier = denied_object.get("identifier")
        if identifier is None:
            candidates = denied_object.get("sourceCandidates") or []
            if len(candidates) == 1:
                identifier = candidates[0]
        if isinstance(identifier, str):
            prefix = {
                "function": "function-execute:",
                "table": "table-access:", "relation": "table-access:",
                "sequence": "sequence-access:", "schema": "schema-access:",
            }.get(kind)
            if prefix is not None and identifier in {
                "function": DIAGNOSTIC_FUNCTIONS,
                "table": DIAGNOSTIC_RELATIONS, "relation": DIAGNOSTIC_RELATIONS,
                "sequence": DIAGNOSTIC_SEQUENCES, "schema": DIAGNOSTIC_SCHEMAS,
            }[kind]:
                return prefix + identifier
    if contexts:
        return "function-context:" + contexts[0]["function"]
    return "unclassified"


def _safe_denied_object_value(value):
    if not isinstance(value, dict):
        return None
    kind = value.get("kind")
    if kind not in {"schema", "table", "relation", "sequence", "function"}:
        return None
    identifier = value.get("identifier")
    if isinstance(identifier, str):
        allowed = {
            "schema": DIAGNOSTIC_SCHEMAS, "table": DIAGNOSTIC_RELATIONS,
            "relation": DIAGNOSTIC_RELATIONS, "sequence": DIAGNOSTIC_SEQUENCES,
            "function": DIAGNOSTIC_FUNCTIONS,
        }[kind]
        return {"kind": kind, "identifier": identifier} if identifier in allowed else None
    unqualified = value.get("unqualifiedIdentifier")
    if isinstance(unqualified, str) and SAFE_TOKEN.fullmatch(unqualified):
        allowed = {
            "schema": DIAGNOSTIC_SCHEMAS, "table": DIAGNOSTIC_RELATIONS,
            "relation": DIAGNOSTIC_RELATIONS, "sequence": DIAGNOSTIC_SEQUENCES,
            "function": DIAGNOSTIC_FUNCTIONS,
        }[kind]
        candidates = value.get("sourceCandidates")
        if not isinstance(candidates, list | tuple):
            candidates = [
                item for item in allowed if item.rsplit(".", 1)[-1] == unqualified
            ]
        safe_candidates = sorted({
            item for item in candidates
            if isinstance(item, str) and item in allowed
        })
        if safe_candidates and value.get("schemaResolved") is False:
            return {"kind": kind, "unqualifiedIdentifier": unqualified,
                    "sourceCandidates": safe_candidates, "schemaResolved": False}
        if not safe_candidates:
            return {"kind": kind, "identifierExcluded": True}
    if value.get("identifierExcluded") is True:
        return {"kind": kind, "identifierExcluded": True}
    return None


def _safe_function_context_value(value):
    if not isinstance(value, list | tuple):
        return []
    contexts = []
    for item in value:
        if len(contexts) >= 16:
            break
        if not isinstance(item, dict):
            continue
        function = item.get("function")
        line = item.get("functionLine")
        operation = item.get("operation")
        if (function in DIAGNOSTIC_FUNCTIONS
                and type(line) is int and 1 <= line <= 999999
                and operation in DIAGNOSTIC_OPERATIONS):
            row = {"function": function, "functionLine": line, "operation": operation}
            if row not in contexts:
                contexts.append(row)
    return contexts


def _safe_boundary_id(value, denied_object, contexts):
    if isinstance(value, str) and len(value) <= 200:
        if value == "unclassified":
            return value
        prefix, separator, suffix = value.partition(":")
        allowed_prefix = {
            "function-execute": DIAGNOSTIC_FUNCTIONS,
            "function-context": DIAGNOSTIC_FUNCTIONS,
            "table-access": DIAGNOSTIC_RELATIONS,
            "schema-access": DIAGNOSTIC_SCHEMAS,
            "sequence-access": DIAGNOSTIC_SEQUENCES,
        }.get(prefix)
        if separator and allowed_prefix is not None and suffix in allowed_prefix:
            return value
    return _boundary_from_context(denied_object, contexts)


def _safe_rejection_category(value, sqlstate):
    if value in ALLOWED_REJECTION_CATEGORIES:
        return value
    if isinstance(sqlstate, str):
        return REJECTION_CATEGORIES.get(sqlstate, "unclassified")
    return "unclassified"


def _origin_fields(error, sqlstate, *, raw_diag, metadata=None):
    metadata = metadata if isinstance(metadata, dict) else {}
    certainty = metadata.get("originCertainty")
    if certainty not in ALLOWED_ORIGIN_CERTAINTIES:
        certainty = "confirmed" if (raw_diag or sqlstate is not None) else "inferred"
    evidence = metadata.get("originEvidenceSource")
    if evidence not in ALLOWED_ORIGIN_EVIDENCE:
        if raw_diag:
            evidence = "raw-driver-diag"
        elif sqlstate is not None:
            evidence = "driver-sqlstate"
        elif metadata:
            evidence = "persistence-translation-metadata"
        else:
            evidence = "exception-type-inference"
    return certainty, evidence


def safe_authorization_metadata(error):
    """Extract bounded raw-derived authorization metadata before translation.

    Reads only allowlisted structural driver diagnostics; never messages, SQL,
    bind values, row contents or credentials. Returns a closed dict.
    """
    fallback = {
        "sqlstate": None, "deniedObject": None, "functionContext": [],
        "authorizationBoundaryId": "unclassified",
        "rejectionCategory": "unclassified", "effectiveRoleCategory": None,
        "originCertainty": "inferred", "originEvidenceSource": "unclassified",
    }
    try:
        existing = getattr(error, "authorization_diagnostic", None)
        if isinstance(existing, dict):
            return sanitize_authorization_metadata(existing)
        node = getattr(error, "orig", None) or error
        diag = getattr(node, "diag", None)
        message_primary = getattr(diag, "message_primary", None) if diag is not None else None
        context = getattr(diag, "context", None) if diag is not None else None
        raw_diag = isinstance(message_primary, str) or isinstance(context, str)
        denied_object = None
        if isinstance(message_primary, str):
            match = _DIAGNOSTIC_DENIED.search(message_primary)
            if match:
                denied_object = _safe_object_identifier(
                    match[1], match[2] or match[3],
                )
        contexts = _safe_function_contexts(context)
        sqlstate = safe_sqlstate(error)
        authorized = {
            "sqlstate": sqlstate,
            "deniedObject": denied_object,
            "functionContext": contexts,
            "authorizationBoundaryId": _boundary_from_context(denied_object, contexts),
            "rejectionCategory": _safe_rejection_category(None, sqlstate),
            "effectiveRoleCategory": None,
            "originCertainty": _origin_fields(
                error, sqlstate, raw_diag=raw_diag,
            )[0],
            "originEvidenceSource": _origin_fields(
                error, sqlstate, raw_diag=raw_diag,
            )[1],
        }
        role = getattr(error, "effectiveRoleCategory", None)
        if not isinstance(role, str):
            diagnostic = getattr(error, "diagnostic", None)
            if isinstance(diagnostic, dict):
                role = diagnostic.get("effectiveRoleCategory")
        if role in DIAGNOSTIC_ROLES:
            authorized["effectiveRoleCategory"] = role
        return sanitize_authorization_metadata(authorized)
    except BaseException:
        return fallback


def sanitize_authorization_metadata(value):
    """Re-validate metadata through closed allowlists; never raise."""
    empty = {
        "sqlstate": None, "deniedObject": None, "functionContext": [],
        "authorizationBoundaryId": "unclassified",
        "rejectionCategory": "unclassified", "effectiveRoleCategory": None,
        "originCertainty": "inferred", "originEvidenceSource": "unclassified",
    }
    try:
        if not isinstance(value, dict):
            return empty
        sqlstate = value.get("sqlstate")
        if not (isinstance(sqlstate, str) and SQLSTATE.fullmatch(sqlstate)):
            sqlstate = None
        denied_object = _safe_denied_object_value(value.get("deniedObject"))
        contexts = _safe_function_context_value(value.get("functionContext"))
        boundary = _safe_boundary_id(
            value.get("authorizationBoundaryId"), denied_object, contexts,
        )
        rejection = _safe_rejection_category(value.get("rejectionCategory"), sqlstate)
        role = value.get("effectiveRoleCategory")
        if role not in DIAGNOSTIC_ROLES:
            role = None
        normalized = {
            "sqlstate": sqlstate, "deniedObject": denied_object,
            "functionContext": contexts, "authorizationBoundaryId": boundary,
            "rejectionCategory": rejection, "effectiveRoleCategory": role,
        }
        certainty, evidence = _origin_fields(
            None, sqlstate, raw_diag=False, metadata=value,
        )
        normalized["originCertainty"] = certainty
        normalized["originEvidenceSource"] = evidence
        return normalized
    except BaseException:
        return empty


def sanitized_authorization_diagnostic(error):
    """Stable legacy-compatible sanitized diagnostic for any exception layer."""
    try:
        metadata = safe_authorization_metadata(error)
        return {
            "sqlstate": metadata["sqlstate"],
            "deniedObject": metadata["deniedObject"],
            "functionContext": metadata["functionContext"],
            "authorizationBoundaryId": metadata["authorizationBoundaryId"],
            "rejectionCategory": metadata["rejectionCategory"],
            "effectiveRoleCategory": metadata["effectiveRoleCategory"],
            "originCertainty": metadata["originCertainty"],
            "originEvidenceSource": metadata["originEvidenceSource"],
            "rawExceptionExcluded": True,
            "sqlAndParameterValuesExcluded": True,
        }
    except BaseException:
        return {
            "sqlstate": None, "deniedObject": None, "functionContext": [],
            "authorizationBoundaryId": "unclassified",
            "rejectionCategory": "unclassified", "effectiveRoleCategory": None,
            "originCertainty": "inferred", "originEvidenceSource": "unclassified",
            "rawExceptionExcluded": True, "sqlAndParameterValuesExcluded": True,
        }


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
    if isinstance(error, InvalidValue | InvariantViolation):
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
