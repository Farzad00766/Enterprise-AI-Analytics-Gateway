"""Single SERIALIZABLE PostgreSQL transaction; participants cannot commit the connection."""

from types import TracebackType
from typing import Self

from eaag_application.identity.eligibility import PrincipalEligibility
from eaag_application.organizations.eligibility import ScopeEligibility
from eaag_domain.errors import AuthorizationDenied, InvariantViolation
from eaag_domain.governance import Scope
from eaag_domain.values import ConcurrencyVersion, OrganizationId, PrincipalReference, WorkspaceId
from sqlalchemy import Connection, Engine, text

from eaag_persistence.configuration import verify_target
from eaag_persistence.eligibility import EligibilityReader
from eaag_persistence.governance import AccessTransaction, Roles
from eaag_persistence.membership import Memberships
from eaag_persistence.repositories import database_call


class AccessParticipant(AccessTransaction):
    """Borrowed business capability: commit request is evidence, never physical commit."""

    def __init__(self, owner: "CoordinatedPostgresTransaction") -> None:
        self.owner = owner
        self.scope = owner.scope
        self.staged = False
        self.requested = False

    def __enter__(self) -> Self:
        self.owner.active()
        return self

    def active(self) -> Connection:
        return self.owner.active()

    @property
    def memberships(self) -> Memberships:
        if self.scope.organization_id is None:
            raise AuthorizationDenied("Tenant participant unavailable")
        return Memberships(self.active(), self.scope.organization_id)

    @property
    def roles(self) -> Roles:
        return Roles(self.active(), self.scope)

    def evidence(self, action: str, actor: PrincipalReference) -> None:
        self.owner.stage_audit(action, actor)
        self.staged = True

    def commit_isolated(self) -> None:
        if not self.staged:
            raise AuthorizationDenied("Mandatory audit intent missing")
        self.requested = True

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if kind is not None:
            self.owner.failed = True

    def required_coverage(self) -> frozenset[str]:
        row = (
            self.active()
            .execute(
                text(
                    "SELECT permissions FROM governance.administrative_coverage "
                    "WHERE organization_id=:org"
                ),
                {"org": self.scope.organization_id.value if self.scope.organization_id else ""},
            )
            .scalar_one_or_none()
        )
        return frozenset(row) if row else frozenset()

    def enroll_coverage(self, permissions: frozenset[str]) -> None:
        import json

        if self.scope.organization_id is None:
            raise AuthorizationDenied("Organization required")
        self.active().execute(
            text(
                "INSERT INTO governance.administrative_coverage "
                "(organization_id,permissions,coordinated) "
                "VALUES (:org,CAST(:permissions AS jsonb),true)"
            ),
            {
                "org": self.scope.organization_id.value,
                "permissions": json.dumps(sorted(permissions)),
            },
        )


class CoordinatedPostgresTransaction:
    def __init__(self, engine: Engine, scope: Scope) -> None:
        if not isinstance(scope, Scope):
            raise AuthorizationDenied("Explicit coordination scope required")
        self.engine, self.scope = engine, scope
        self.connection: Connection | None = None
        self.used = self.failed = self.finished = self.audited = self.mutated = False
        self.access = AccessParticipant(self)

    def __enter__(self) -> Self:
        if self.used:
            raise InvariantViolation("Coordinator cannot be reused")
        self.used = True
        verify_target(self.engine, "eaag_s041_coordination")
        try:
            self.connection = self.engine.connect().execution_options(
                isolation_level="SERIALIZABLE"
            )
            self.connection.begin()
            self.connection.execute(text("SET LOCAL lock_timeout='5s'"))
            if self.scope.organization_id is not None:
                self.connection.execute(
                    text("SELECT set_config('eaag.organization_id',:org,true)"),
                    {"org": self.scope.organization_id.value},
                )
                self.connection.execute(
                    text("SELECT pg_advisory_xact_lock(hashtextextended(:org,404))"),
                    {"org": self.scope.organization_id.value},
                )
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def active(self) -> Connection:
        if (
            self.failed
            or self.finished
            or self.connection is None
            or not self.connection.in_transaction()
        ):
            raise InvariantViolation("Coordinated transaction inactive")
        return self.connection

    def principal_eligibility(self, principal: PrincipalReference) -> PrincipalEligibility | None:
        return EligibilityReader(self.active()).principal_eligibility(principal)

    def scope_eligibility(
        self, organization_id: OrganizationId, workspace_id: WorkspaceId | None = None
    ) -> ScopeEligibility | None:
        if self.scope.organization_id != organization_id:
            raise AuthorizationDenied("Foreign scope denied")
        return EligibilityReader(self.active()).scope_eligibility(organization_id, workspace_id)

    def disable(self, principal: PrincipalReference, expected: ConcurrencyVersion) -> None:
        if self.scope != Scope("platform"):
            raise AuthorizationDenied("Explicit platform security operation required")
        database_call(
            lambda: self.active().execute(
                text("SELECT identity.disable_coordinated(:id,:type,:version)"),
                {
                    "id": principal.principal_id,
                    "type": principal.principal_type.value,
                    "version": expected.value,
                },
            ),
            capability="identity.disable_coordinated",
        )
        self.mutated = True

    def stage_audit(self, action: str, actor: PrincipalReference) -> None:
        self.active().execute(
            text("INSERT INTO s041_test.audit_intents(action,actor) VALUES (:a,:p)"),
            {"a": action, "p": actor.principal_id},
        )
        self.audited = True

    def finish(self) -> None:
        if not self.audited or not (self.mutated or self.access.requested):
            raise AuthorizationDenied("Mandatory participant completion missing")
        try:
            database_call(self.active().commit)
        finally:
            self.finished = True

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self.connection is not None:
            try:
                self.connection.rollback()
            finally:
                self.connection.close()
                self.connection = None


class CoordinatedStore:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def begin(self, scope: Scope) -> CoordinatedPostgresTransaction:
        return CoordinatedPostgresTransaction(self.engine, scope)

    def close(self) -> None:
        self.engine.dispose()
