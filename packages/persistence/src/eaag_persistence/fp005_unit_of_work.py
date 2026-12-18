"""S02 private root transaction boundary; no runtime factory or successful commit.

The composition must supply a clean, dedicated FP005 connection. This boundary
owns its root transaction, not the connection lifetime. It is not an authority
source. The current target verifier still lacks the final FP005 capabilities;
real entry is intentionally fail-closed until the reviewed composition is ready.
"""

from types import TracebackType
from typing import Self

from eaag_application.organizations.ports import AuditIntent, OrganizationScope, UnitOfWork
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvariantViolation
from eaag_domain.organizations import AdministratorFact
from sqlalchemy import Connection, RootTransaction, text

from eaag_persistence.fp005_resources import (
    BorrowedResourceTransaction,
    FP005OrganizationRepository,
    FP005WorkspaceRepository,
)
from eaag_persistence.fp005_target import PORT, FP005TargetVerifier
from eaag_persistence.repositories import database_call


class FP005ResourceUnitOfWork(UnitOfWork):
    """Single-use transaction owner for the existing S01 resource ports.

    No factory, engine acquisition, authorization claims, fake Audit or test
    commit escape hatch. The caller retains connection cleanup responsibility.
    A later composition must use this same root (not another Identity root).
    """

    def __init__(self, connection: Connection, scope: OrganizationScope) -> None:
        if not isinstance(scope, OrganizationScope):
            raise AuthorizationDenied("Explicit organization scope required")
        self._connection = connection
        self._scope = scope
        self._verifier = FP005TargetVerifier(PORT)
        self._root: RootTransaction | None = None
        self._driver = None
        self._used = False
        self._finished = False
        self._failed = False
        self._participant: BorrowedResourceTransaction | None = None

    def __enter__(self) -> Self:
        if self._used or self._finished or self._failed:
            self._mark_failed()
            raise InvariantViolation("Resource unit of work cannot be reused")
        self._used = True
        try:
            # Endpoint check before beginning any transaction. A selector is
            # not authority. The full verifier runs on the same root.
            self._verifier.require_endpoint(self._connection.engine.url)
            if self._connection.closed or self._connection.invalidated:
                raise DependencyUnavailable("Resource connection unavailable")
            if self._connection.in_transaction() or self._connection.in_nested_transaction():
                raise InvariantViolation("A clean dedicated connection is required")
            # SQLAlchemy's logical begin alone is insufficient in DBAPI
            # autocommit mode. Deny before any verifier or resource SQL.
            self._driver = self._connection.connection.driver_connection
            if self._driver.autocommit is not False:
                raise AuthorizationDenied("Autocommit connection is not permitted")
            self._root = database_call(self._connection.begin)
            self._require_active()
            self._verifier.verify_on(self._connection, require_management_capabilities=True)
            self._require_active()
            # Transaction-local RLS selection only, never an authorization grant.
            database_call(lambda: self._connection.execute(
                text("SELECT set_config('eaag.organization_id', :organization, true)"),
                {"organization": self._scope.organization_id.value},
            ))
            self._require_active()
            self._participant = BorrowedResourceTransaction(
                self._connection, self._require_active, self._mark_failed,
            )
        except BaseException:
            self._mark_failed()
            self.rollback()
            raise
        return self

    def _mark_failed(self) -> None:
        self._failed = True

    def _require_active(self) -> None:
        if (
            self._finished or self._failed or self._root is None
            or not self._root.is_active or self._connection.closed
            or self._connection.invalidated or not self._connection.in_transaction()
            or self._connection.get_transaction() is not self._root
            or self._connection.in_nested_transaction()
            or self._connection.connection.driver_connection is not self._driver
            or self._driver.autocommit is not False
        ):
            self._mark_failed()
            raise InvariantViolation("Resource unit of work is inactive or rollback-only")

    def _resources(self) -> BorrowedResourceTransaction:
        self._require_active()
        if self._participant is None:
            self._mark_failed()
            raise InvariantViolation("Resource participant unavailable")
        return self._participant

    @property
    def organizations(self) -> FP005OrganizationRepository:
        return FP005OrganizationRepository(self._resources(), self._scope)

    @property
    def workspaces(self) -> FP005WorkspaceRepository:
        return FP005WorkspaceRepository(self._resources(), self._scope)

    def register_initial_administrator(self, fact: AdministratorFact) -> None:
        self._require_active()
        self._mark_failed()
        raise DependencyUnavailable("Authoritative SEC01 participation is unavailable")

    def register_audit_intent(self, intent: AuditIntent) -> None:
        self._require_active()
        self._mark_failed()
        raise DependencyUnavailable("Canonical transactional Audit is unavailable")

    def commit(self) -> None:
        self._require_active()
        self._mark_failed()
        raise DependencyUnavailable("Protected management commit is unavailable")

    def rollback(self) -> None:
        if self._finished:
            return
        self._finished = True
        self._mark_failed()
        root, self._root = self._root, None
        self._participant = None
        self._driver = None
        if root is None:
            return
        # Never roll back a transaction belonging to another owner. An external
        # replacement/end is a contract failure, not a successful rollback.
        if self._connection.get_transaction() is not root or not root.is_active:
            raise InvariantViolation("Resource root transaction ownership changed")
        try:
            database_call(root.rollback)
        except BaseException:
            # A failed rollback must not return a usable physical connection
            # to the pool. The outer composition must still close its handle.
            self._connection.invalidate()
            raise

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        # Even clean exit is rollback-only until S03/S05 secure commit exists.
        self.rollback()
