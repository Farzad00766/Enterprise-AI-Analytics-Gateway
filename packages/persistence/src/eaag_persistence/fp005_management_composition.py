"""Explicit source-only composition for FP005 management execution and issuance.

No implicit engine, credential, import-time connection, fallback persistence or
production activation exists here. Callers inject dedicated connection factories;
the owning runtime retains engine disposal and production activation responsibility.
"""

from eaag_application.audit.operation_ports import Completion
from eaag_domain.errors import (
    AuthorizationDenied,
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
from eaag_persistence.fp005_approval import FP005ApprovalIssuer
from eaag_persistence.fp005_management_runtime import (
    FP005ManagementExecutor,
    ManagementExecutionOutcome,
)
from eaag_persistence.fp005_target import FP005TargetVerifier


def _invalidate_safely(connection):
    try:
        connection.invalidate()
    except Exception as error:
        return error
    return None


class FP005ManagementComposition:
    production_allowed = False
    s07_activated = False

    def __init__(self, *, management_connection_factory,
                 operator_connection_factory, verifier=None):
        if not callable(management_connection_factory):
            raise InvalidValue("Explicit management connection factory required")
        if not callable(operator_connection_factory):
            raise InvalidValue("Explicit operator connection factory required")
        self._management_factory = management_connection_factory
        self._operator_factory = operator_connection_factory
        self._verifier = verifier or FP005TargetVerifier(55485)
        self._executor = FP005ManagementExecutor(
            management_connection_factory, self._verifier,
        )

    def execute(self, operation) -> ManagementExecutionOutcome:
        if self.s07_activated or self.production_allowed:
            raise AuthorizationDenied("FP005 production activation is disabled")
        return self._executor.run(operation)

    @staticmethod
    def _outcome_name(completion):
        return "not_started" if completion is None else completion.value.replace("-", "_")

    def issue(self, binding):
        if self.s07_activated or self.production_allowed:
            raise AuthorizationDenied("FP005 production activation is disabled")
        operation = getattr(binding, "operation", None)
        try:
            connection = self._operator_factory()
        except Exception as error:
            if not getattr(error, "acc01_diagnostic_logged", False):
                report_failure(
                    operation=operation, stage="operator_connection", error=error,
                    category=classify_failure(error), transaction_outcome="not_started",
                )
            if isinstance(error, DomainError):
                error.acc01_diagnostic_logged = True
                raise
            failure = DependencyUnavailable("Operator connection unavailable")
            failure.diagnostic = {
                "step": "operator_connection", "sqlstate": safe_sqlstate(error),
                "category": classify_failure(error),
            }
            failure.acc01_diagnostic_logged = True
            raise failure from None
        if connection is None:
            failure = DependencyUnavailable("Operator connection unavailable")
            report_failure(
                operation=operation, stage="operator_connection", error=failure,
                category="persistence_failure", transaction_outcome="not_started",
            )
            failure.diagnostic = {
                "step": "operator_connection", "sqlstate": None,
                "category": "persistence_failure",
            }
            failure.acc01_diagnostic_logged = True
            raise failure
        root = None
        completion = None
        value = None
        stage = "operator_connection_validation"
        cleanup_failure = None
        commit_cleanup_failures = []
        try:
            try:
                if (
                    connection.closed or connection.invalidated
                    or connection.in_transaction() or connection.in_nested_transaction()
                ):
                    raise InvariantViolation("Clean dedicated operator connection required")
                stage = "operator_transaction_begin"
                root = connection.begin()
                stage = "operator_isolation_check"
                if connection.exec_driver_sql(
                    "SHOW transaction_isolation"
                ).scalar_one() != "serializable":
                    raise AuthorizationDenied("Operator issuance SERIALIZABLE profile required")
                stage = "approval_issue"
                value = FP005ApprovalIssuer(connection).issue(binding)
                try:
                    stage = "approval_commit"
                    root.commit()
                except Exception as error:
                    completion = Completion.INDETERMINATE
                    invalidation_error = _invalidate_safely(connection)
                    if invalidation_error is not None:
                        commit_cleanup_failures.append(invalidation_error)
                    failure = DependencyUnavailable("Transaction outcome unavailable")
                    failure.diagnostic = {
                        "step": "approval_commit", "sqlstate": safe_sqlstate(error),
                        "category": "transaction_indeterminate",
                    }
                    raise failure from None
                if connection.in_transaction():
                    completion = Completion.INDETERMINATE
                    invalidation_error = _invalidate_safely(connection)
                    if invalidation_error is not None:
                        commit_cleanup_failures.append(invalidation_error)
                    failure = DependencyUnavailable("Transaction outcome unavailable")
                    failure.diagnostic = {
                        "step": "approval_commit", "sqlstate": None,
                        "category": "transaction_indeterminate",
                    }
                    raise failure
                completion = Completion.COMMITTED
            except (AuthorizationDenied, DependencyUnavailable, InvariantViolation) as error:
                rollback_failures = []
                if root is not None and completion is None:
                    try:
                        root.rollback()
                    except Exception as rollback_error:
                        completion = Completion.INDETERMINATE
                        rollback_failures.append(rollback_error)
                        invalidation_error = _invalidate_safely(connection)
                        if invalidation_error is not None:
                            rollback_failures.append(invalidation_error)
                category = (
                    "transaction_indeterminate"
                    if stage == "approval_commit" and completion is Completion.INDETERMINATE
                    else classify_failure(error)
                )
                report_failure(
                    operation=operation, stage=stage, error=error,
                    category=category,
                    transaction_outcome=self._outcome_name(completion),
                    cleanup_failures=tuple(rollback_failures + commit_cleanup_failures),
                )
                error.acc01_diagnostic_logged = True
                raise
            except Exception as error:
                rollback_failures = []
                if root is not None and completion is None:
                    try:
                        root.rollback()
                    except Exception as rollback_error:
                        completion = Completion.INDETERMINATE
                        rollback_failures.append(rollback_error)
                        invalidation_error = _invalidate_safely(connection)
                        if invalidation_error is not None:
                            rollback_failures.append(invalidation_error)
                report_failure(
                    operation=operation, stage=stage, error=error,
                    category=classify_failure(error),
                    transaction_outcome=self._outcome_name(completion),
                    cleanup_failures=tuple(rollback_failures + commit_cleanup_failures),
                )
                failure = DependencyUnavailable("Operator approval issuance unavailable")
                failure.diagnostic = {
                    "step": "operator_approval", "sqlstate": safe_sqlstate(error),
                    "category": classify_failure(error),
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
                    operation=operation, stage="operator_cleanup",
                    error=cleanup_failures[0], category="cleanup_failure",
                    transaction_outcome=self._outcome_name(completion),
                    cleanup_failures=tuple(cleanup_failures),
                )
                if completion is Completion.COMMITTED:
                    cleanup_failure = DependencyUnavailable(
                        "Operator connection cleanup unavailable"
                    )
                    cleanup_failure.diagnostic = {
                        "step": "operator_cleanup", "sqlstate": None,
                        "category": "cleanup_failure",
                    }
                    cleanup_failure.acc01_diagnostic_logged = True
        if cleanup_failure is not None:
            raise cleanup_failure
        return value
