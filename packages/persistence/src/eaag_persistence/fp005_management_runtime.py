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


class FP005ManagementExecutor:
    """Single-use executor over an explicitly injected clean connection factory."""

    def __init__(self, connection_factory, verifier=None):
        if not callable(connection_factory):
            raise InvalidValue("Explicit management connection factory required")
        self._factory = connection_factory
        self._verifier = verifier or FP005TargetVerifier(55485)

    def run(self, operation):
        if not callable(operation):
            raise InvalidValue("Typed management operation callback required")
        connection = self._factory()
        if connection is None:
            raise DependencyUnavailable("Management connection unavailable")
        completion = None
        root = None
        try:
            if (
                connection.closed or connection.invalidated
                or connection.in_transaction() or connection.in_nested_transaction()
            ):
                raise InvariantViolation("Clean dedicated management connection required")
            root = connection.begin()
            self._verifier.verify_management_profile(connection)
            isolation = connection.exec_driver_sql("SHOW transaction_isolation").scalar_one()
            if isolation != "serializable":
                raise AuthorizationDenied("Management SERIALIZABLE profile required")
            adapter = FP005ManagementExecutionBinding(connection)
            try:
                result = operation(adapter)
            except Exception as error:
                diagnostic = _safe_diagnostic(error)
                try:
                    root.rollback()
                except Exception:
                    connection.invalidate()
                    completion = Completion.INDETERMINATE
                    return ManagementExecutionOutcome(
                        completion, None,
                        DependencyUnavailable("Management rollback outcome unavailable"),
                        diagnostic,
                    )
                completion = Completion.ROLLED_BACK
                return ManagementExecutionOutcome(
                    completion, None, _domain_error(error, diagnostic), diagnostic,
                )
            try:
                root.commit()
            except Exception as error:
                diagnostic = _safe_diagnostic(error)
                completion = Completion.INDETERMINATE
                connection.invalidate()
                return ManagementExecutionOutcome(
                    completion, None,
                    DependencyUnavailable("Transaction outcome unavailable"), diagnostic,
                )
            if connection.in_transaction() or connection.in_nested_transaction():
                completion = Completion.INDETERMINATE
                connection.invalidate()
                return ManagementExecutionOutcome(
                    completion, None,
                    DependencyUnavailable("Transaction outcome unavailable"),
                    "transaction=indeterminate",
                )
            completion = Completion.COMMITTED
            return ManagementExecutionOutcome(completion, result, None, None)
        except InvariantViolation:
            raise
        except DomainError as error:
            if root is not None:
                try:
                    root.rollback()
                    completion = Completion.ROLLED_BACK
                except Exception:
                    connection.invalidate()
                    completion = Completion.INDETERMINATE
            if not hasattr(error, "diagnostic"):
                error.diagnostic = {
                    "step": "management_runtime", "sqlstate": None,
                    "category": type(error).__name__,
                }
            raise
        except Exception:
            if root is not None:
                try:
                    root.rollback()
                    completion = Completion.ROLLED_BACK
                except Exception:
                    connection.invalidate()
                    completion = Completion.INDETERMINATE
            failure = DependencyUnavailable("Management execution unavailable")
            failure.diagnostic = {
                "step": "management_runtime", "sqlstate": None,
                "category": "RuntimeUnavailable",
            }
            raise failure from None
        finally:
            try:
                if completion is Completion.INDETERMINATE:
                    connection.invalidate()
            finally:
                connection.close()

    @staticmethod
    def adapter(connection):
        return FP005ManagementExecutionBinding(connection)
