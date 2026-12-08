"""Persistence-only test transactions; protected application commits stay disabled."""

from types import TracebackType
from typing import Self

from eaag_application.organizations.ports import (
    AuditIntent,
    OrganizationScope,
    PlatformScope,
    UnitOfWork,
    UnitOfWorkFactory,
)
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvariantViolation
from eaag_domain.organizations import AdministratorFact
from sqlalchemy import Connection, Engine, text

from eaag_persistence.configuration import verify_target
from eaag_persistence.repositories import (
    PostgresOrganizationRepository,
    PostgresWorkspaceRepository,
    database_call,
)


class PostgresUnitOfWork(UnitOfWork):
    def __init__(
        self,
        engine: Engine,
        scope: OrganizationScope,
        *,
        platform_scope: PlatformScope | None = None,
    ) -> None:
        if not isinstance(scope, OrganizationScope):
            raise AuthorizationDenied("Explicit organization scope is required")
        if platform_scope is not None and not isinstance(platform_scope, PlatformScope):
            raise AuthorizationDenied("Invalid explicit platform selection")
        self._engine = engine
        self._scope = scope
        self._platform = platform_scope is not None
        self._connection: Connection | None = None
        self._used = False
        self._finished = False

    def __enter__(self) -> Self:
        if self._used:
            raise InvariantViolation("A unit of work cannot be reused")
        self._used = True
        role = "eaag_s02_platform" if self._platform else "eaag_s02_runtime"
        verify_target(self._engine, role)
        try:
            self._connection = database_call(self._engine.connect)
            database_call(self._connection.begin)
            # true means transaction-local. Bind values, never SQL identifiers.
            database_call(
                lambda: self._connection_required().execute(
                    text("SELECT set_config('eaag.organization_id', :organization, true)"),
                    {"organization": self._scope.organization_id.value},
                )
            )
        except BaseException:
            self._close()
            raise
        return self

    def _connection_required(self) -> Connection:
        if self._connection is None or self._finished or not self._connection.in_transaction():
            raise InvariantViolation("Unit of work is not active")
        return self._connection

    def _require_active(self) -> None:
        self._connection_required()

    @property
    def organizations(self) -> PostgresOrganizationRepository:
        return PostgresOrganizationRepository(
            self._connection_required(),
            self._scope,
            self._require_active,
            platform_insert=self._platform,
        )

    @property
    def workspaces(self) -> PostgresWorkspaceRepository:
        return PostgresWorkspaceRepository(
            self._connection_required(), self._scope, self._require_active
        )

    def register_audit_intent(self, intent: AuditIntent) -> None:
        raise DependencyUnavailable("Durable audit intent is not implemented")

    def register_initial_administrator(self, fact: AdministratorFact) -> None:
        raise DependencyUnavailable("Authoritative administrator persistence is not implemented")

    def commit(self) -> None:
        raise DependencyUnavailable("Protected command commits are disabled in Slice 02")

    def commit_persistence_for_test(self) -> None:
        """Explicit synthetic persistence test effect, not application authorization."""
        connection = self._connection_required()
        try:
            database_call(connection.commit)
        finally:
            self._finished = True
            self._close()

    def rollback(self) -> None:
        self._finished = True
        self._close()

    def _close(self) -> None:
        connection, self._connection = self._connection, None
        if connection is not None:
            try:
                connection.rollback()
            finally:
                connection.close()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.rollback()


class PostgresUnitOfWorkFactory(UnitOfWorkFactory):
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def begin(self, scope: OrganizationScope) -> PostgresUnitOfWork:
        return PostgresUnitOfWork(self._engine, scope)
