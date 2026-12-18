"""Explicit source-only composition for FP005 management execution and issuance.

No implicit engine, credential, import-time connection, fallback persistence or
production activation exists here. Callers inject dedicated connection factories;
the owning runtime retains engine disposal and production activation responsibility.
"""

from eaag_application.audit.operation_ports import Completion
from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
    InvalidValue,
    InvariantViolation,
)

from eaag_persistence.fp005_approval import FP005ApprovalIssuer
from eaag_persistence.fp005_management_runtime import (
    FP005ManagementExecutor,
    ManagementExecutionOutcome,
)
from eaag_persistence.fp005_target import FP005TargetVerifier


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

    def issue(self, binding):
        if self.s07_activated or self.production_allowed:
            raise AuthorizationDenied("FP005 production activation is disabled")
        connection = self._operator_factory()
        if connection is None:
            raise DependencyUnavailable("Operator connection unavailable")
        root = None
        completion = None
        try:
            if (
                connection.closed or connection.invalidated
                or connection.in_transaction() or connection.in_nested_transaction()
            ):
                raise InvariantViolation("Clean dedicated operator connection required")
            root = connection.begin()
            if connection.exec_driver_sql(
                "SHOW transaction_isolation"
            ).scalar_one() != "serializable":
                raise AuthorizationDenied("Operator issuance SERIALIZABLE profile required")
            value = FP005ApprovalIssuer(connection).issue(binding)
            try:
                root.commit()
            except Exception:
                completion = Completion.INDETERMINATE
                connection.invalidate()
                raise DependencyUnavailable("Transaction outcome unavailable") from None
            if connection.in_transaction():
                completion = Completion.INDETERMINATE
                connection.invalidate()
                raise DependencyUnavailable("Transaction outcome unavailable")
            completion = Completion.COMMITTED
            return value
        except (AuthorizationDenied, DependencyUnavailable, InvariantViolation):
            if root is not None and completion is None:
                try:
                    root.rollback()
                except Exception:
                    connection.invalidate()
            raise
        except Exception:
            if root is not None and completion is None:
                try:
                    root.rollback()
                except Exception:
                    connection.invalidate()
            raise DependencyUnavailable("Operator approval issuance unavailable") from None
        finally:
            try:
                if completion is Completion.INDETERMINATE:
                    connection.invalidate()
            finally:
                connection.close()
