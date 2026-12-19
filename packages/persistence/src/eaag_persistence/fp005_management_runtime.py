"""Bounded runtime execution around the SERIALIZABLE management profile.

The caller injects a dedicated connection factory (never an implicit engine or
fallback). The executor owns only that single connection/root lifecycle, closes
it in all paths, discards it on unknown commit, and never retries. Business and
Audit success are the same commit.
"""

from dataclasses import dataclass

from eaag_application.audit.operation_ports import Completion
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    DomainError,
    InvalidValue,
    InvariantViolation,
)

from eaag_persistence.acc01_diagnostics import (
    classify_failure,
    report_failure,
    safe_sqlstate,
)
from eaag_persistence.fp005_approval import FP005ManagementExecutionBinding
from eaag_persistence.fp005_target import FP005TargetVerifier

_SAFE_STATES = {
    "40001": "serialization",
    "40P01": "deadlock",
    "42501": "denied",
    "23514": "invalid",
    "23505": "conflict",
}


@dataclass(frozen=True, slots=True)
class ManagementExecutionOutcome:
    completion: Completion
    value: object | None = None
    error: DomainError | None = None
    diagnostic: str | None = None

    @property
    def succeeded(self) -> bool:
        return self.completion is Completion.COMMITTED


def _safe_diagnostic(error):
    original = getattr(error, "orig", error)
    state = getattr(original, "sqlstate", None)
    if isinstance(state, str) and state in _SAFE_STATES:
        return f"sqlstate={state}:{_SAFE_STATES[state]}"
    return "sqlstate=unclassified"


def _domain_error(error, diagnostic):
    if isinstance(error, DomainError):
        error.diagnostic = diagnostic
        return error
    original = getattr(error, "orig", error)
    state = getattr(original, "sqlstate", None)
    if state in {"40001", "40P01", "23505"}:
        mapped = ConcurrencyConflict("Management transaction conflict")
    elif state == "42501":
        mapped = AuthorizationDenied("Management execution denied")
    elif state == "23514":
        mapped = InvalidValue("Management execution rejected")
    else:
        mapped = DependencyUnavailable("Protected management operation unavailable")
    mapped.diagnostic = diagnostic
    return mapped


def _invalidate_safely(connection):
    try:
        connection.invalidate()
    except Exception as error:
        return error
    return None


class FP005ManagementExecutor:
    """Single-use executor over an explicitly injected clean connection factory."""

    def __init__(self, connection_factory, verifier=None):
        if not callable(connection_factory):
            raise InvalidValue("Explicit management connection factory required")
        self._factory = connection_factory
        self._verifier = verifier or FP005TargetVerifier(55485)

    @staticmethod
    def _outcome_name(completion):
        return "not_started" if completion is None else completion.value.replace("-", "_")

    def run(self, operation):
        if not callable(operation):
            raise InvalidValue("Typed management operation callback required")
        try:
            connection = self._factory()
        except Exception as error:
            if not getattr(error, "acc01_diagnostic_logged", False):
                report_failure(
                    stage="connection_acquire", error=error,
                    category=classify_failure(error), transaction_outcome="not_started",
                )
            if isinstance(error, DomainError):
                error.acc01_diagnostic_logged = True
                raise
            failure = DependencyUnavailable("Management connection unavailable")
            failure.diagnostic = {
                "step": "management_connection", "sqlstate": safe_sqlstate(error),
                "category": classify_failure(error),
            }
            failure.acc01_diagnostic_logged = True
            raise failure from None
        if connection is None:
            failure = DependencyUnavailable("Management connection unavailable")
            report_failure(
                stage="connection_acquire", error=failure,
                category="persistence_failure", transaction_outcome="not_started",
            )
            failure.diagnostic = {
                "step": "management_connection", "sqlstate": None,
                "category": "persistence_failure",
            }
            failure.acc01_diagnostic_logged = True
            raise failure
        completion = None
        root = None
        outcome = None
        stage = "connection_validation"
        try:
            try:
                if (
                    connection.closed or connection.invalidated
                    or connection.in_transaction() or connection.in_nested_transaction()
                ):
                    raise InvariantViolation("Clean dedicated management connection required")
                stage = "transaction_begin"
                root = connection.begin()
                stage = "profile_verification"
                self._verifier.verify_management_profile(connection)
                stage = "isolation_check"
                isolation = connection.exec_driver_sql("SHOW transaction_isolation").scalar_one()
                if isolation != "serializable":
                    raise AuthorizationDenied("Management SERIALIZABLE profile required")
                adapter = FP005ManagementExecutionBinding(connection)
                stage = "operation_execute"
                try:
                    result = operation(adapter)
                except Exception as error:
                    diagnostic = _safe_diagnostic(error)
                    cleanup_failures = []
                    try:
                        root.rollback()
                    except Exception as rollback_error:
                        completion = Completion.INDETERMINATE
                        cleanup_failures.append(rollback_error)
                        invalidation_error = _invalidate_safely(connection)
                        if invalidation_error is not None:
                            cleanup_failures.append(invalidation_error)
                        report_failure(
                            stage="operation_execute", error=error,
                            category=classify_failure(error),
                            transaction_outcome="indeterminate",
                            cleanup_failures=tuple(cleanup_failures),
                        )
                        outcome = ManagementExecutionOutcome(
                            completion, None,
                            DependencyUnavailable("Management rollback outcome unavailable"),
                            diagnostic,
                        )
                        outcome.error.acc01_diagnostic_logged = True
                    else:
                        completion = Completion.ROLLED_BACK
                        report_failure(
                            stage="operation_execute", error=error,
                            category=classify_failure(error),
                            transaction_outcome="rolled_back",
                        )
                        outcome = ManagementExecutionOutcome(
                            completion, None, _domain_error(error, diagnostic), diagnostic,
                        )
                        if outcome.error is not None:
                            outcome.error.acc01_diagnostic_logged = True
                else:
                    stage = "transaction_commit"
                    try:
                        root.commit()
                    except Exception as error:
                        diagnostic = _safe_diagnostic(error)
                        completion = Completion.INDETERMINATE
                        cleanup_failures = []
                        invalidation_error = _invalidate_safely(connection)
                        if invalidation_error is not None:
                            cleanup_failures.append(invalidation_error)
                        report_failure(
                            stage="transaction_commit", error=error,
                            category="transaction_indeterminate",
                            transaction_outcome="indeterminate",
                            cleanup_failures=tuple(cleanup_failures),
                        )
                        outcome = ManagementExecutionOutcome(
                            completion, None,
                            DependencyUnavailable("Transaction outcome unavailable"), diagnostic,
                        )
                        outcome.error.acc01_diagnostic_logged = True
                    else:
                        if connection.in_transaction() or connection.in_nested_transaction():
                            completion = Completion.INDETERMINATE
                            cleanup_failures = []
                            invalidation_error = _invalidate_safely(connection)
                            if invalidation_error is not None:
                                cleanup_failures.append(invalidation_error)
                            report_failure(
                                stage="transaction_commit", error=None,
                                category="transaction_indeterminate",
                                transaction_outcome="indeterminate",
                                cleanup_failures=tuple(cleanup_failures),
                            )
                            outcome = ManagementExecutionOutcome(
                                completion, None,
                                DependencyUnavailable("Transaction outcome unavailable"),
                                "transaction=indeterminate",
                            )
                            outcome.error.acc01_diagnostic_logged = True
                        else:
                            completion = Completion.COMMITTED
                            outcome = ManagementExecutionOutcome(completion, result, None, None)
            except InvariantViolation as error:
                report_failure(
                    stage=stage, error=error,
                    category=classify_failure(error),
                    transaction_outcome=self._outcome_name(completion),
                )
                error.acc01_diagnostic_logged = True
                raise
            except DomainError as error:
                rollback_failures = []
                if root is not None:
                    try:
                        root.rollback()
                        completion = Completion.ROLLED_BACK
                    except Exception as rollback_error:
                        completion = Completion.INDETERMINATE
                        rollback_failures.append(rollback_error)
                        invalidation_error = _invalidate_safely(connection)
                        if invalidation_error is not None:
                            rollback_failures.append(invalidation_error)
                if not hasattr(error, "diagnostic"):
                    error.diagnostic = {
                        "step": "management_runtime", "sqlstate": None,
                        "category": type(error).__name__,
                    }
                report_failure(
                    stage=stage, error=error, category=classify_failure(error),
                    transaction_outcome=self._outcome_name(completion),
                    cleanup_failures=tuple(rollback_failures),
                )
                error.acc01_diagnostic_logged = True
                raise
            except Exception as error:
                rollback_failures = []
                if root is not None:
                    try:
                        root.rollback()
                        completion = Completion.ROLLED_BACK
                    except Exception as rollback_error:
                        completion = Completion.INDETERMINATE
                        rollback_failures.append(rollback_error)
                        invalidation_error = _invalidate_safely(connection)
                        if invalidation_error is not None:
                            rollback_failures.append(invalidation_error)
                report_failure(
                    stage=stage, error=error, category=classify_failure(error),
                    transaction_outcome=self._outcome_name(completion),
                    cleanup_failures=tuple(rollback_failures),
                )
                failure = DependencyUnavailable("Management execution unavailable")
                failure.diagnostic = {
                    "step": "management_runtime", "sqlstate": safe_sqlstate(error),
                    "category": "RuntimeUnavailable",
                }
                failure.acc01_diagnostic_logged = True
                raise failure from None
        finally:
            cleanup_failures = []
            if completion is Completion.INDETERMINATE:
                invalidation_error = _invalidate_safely(connection)
                if invalidation_error is not None:
                    cleanup_failures.append(invalidation_error)
            try:
                connection.close()
            except Exception as cleanup_error:
                cleanup_failures.append(cleanup_error)
            if cleanup_failures:
                report_failure(
                    stage="connection_cleanup", error=cleanup_failures[0],
                    category="cleanup_failure",
                    transaction_outcome=self._outcome_name(completion),
                    cleanup_failures=tuple(cleanup_failures),
                )
                if outcome is not None and outcome.succeeded:
                    cleanup_failure = DependencyUnavailable(
                        "Management connection cleanup unavailable"
                    )
                    cleanup_failure.diagnostic = {
                        "step": "management_cleanup", "sqlstate": None,
                        "category": "cleanup_failure",
                    }
                    cleanup_failure.acc01_diagnostic_logged = True
                    outcome = ManagementExecutionOutcome(
                        outcome.completion, None, cleanup_failure, "cleanup=failed",
                    )
        return outcome

    @staticmethod
    def adapter(connection):
        return FP005ManagementExecutionBinding(connection)
