"""One bounded REPEATABLE READ READ ONLY snapshot; no scope GUC, locks or session writes."""

from datetime import datetime
from types import TracebackType
from typing import Self

from eaag_application.governance.ports import CandidatePermissions
from eaag_application.identity.session_ports import SessionFacts, SessionInput, SessionInputs
from eaag_application.organizations.context_ports import MembershipFacts
from eaag_domain.context import FactOrigin
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvariantViolation
from eaag_domain.governance import Scope
from sqlalchemy import Connection, Engine, text

from eaag_persistence.configuration import verify_target
from eaag_persistence.context_governance import candidate_projection
from eaag_persistence.context_identity import ContextIdentity
from eaag_persistence.context_organization import membership_projection
from eaag_persistence.repositories import database_call


class ContextRead:
    origin = FactOrigin.POSTGRESQL

    def __init__(self, engine: Engine, inputs: SessionInputs) -> None:
        self.engine, self.inputs = engine, inputs
        self.connection: Connection | None = None
        self.used = False

    def __enter__(self) -> Self:
        if self.used:
            raise InvariantViolation("Context snapshot cannot be reused")
        self.used = True
        verify_target(self.engine, "eaag_s051_context")
        try:
            self.connection = database_call(self.engine.connect).execution_options(
                isolation_level="REPEATABLE READ"
            )
            self.connection.begin()
            self.connection.execute(text("SET TRANSACTION READ ONLY"))
            self.connection.execute(text("SET LOCAL statement_timeout='5s'"))
        except BaseException:
            self.__exit__(None, None, None)
            raise DependencyUnavailable("Context facts unavailable") from None
        return self

    def active(self) -> Connection:
        if self.connection is None or not self.connection.in_transaction():
            raise InvariantViolation("Context snapshot inactive")
        return self.connection

    def parameters(self, value: SessionInput, scope: Scope) -> dict[str, object]:
        if scope.kind not in {"organization", "workspace"} or scope.organization_id is None:
            raise AuthorizationDenied("Supported explicit tenant scope required")
        return ContextIdentity(self.active(), self.inputs).parameters(value) | {
            "org": scope.organization_id.value,
            "ws": scope.workspace_id.value if scope.workspace_id else None,
        }

    def authentication(self, value: SessionInput) -> SessionFacts:
        return database_call(
            lambda: ContextIdentity(self.active(), self.inputs).authentication(value)
        )

    def membership(self, value: SessionInput, scope: Scope) -> MembershipFacts:
        return database_call(
            lambda: membership_projection(self.active(), self.parameters(value, scope), scope)
        )

    def candidates(
        self, value: SessionInput, scope: Scope, membership_versions: tuple[int, ...], now: datetime
    ) -> CandidatePermissions:
        principal = self.authentication(value).identity.principal
        return database_call(
            lambda: candidate_projection(
                self.active(),
                self.parameters(value, scope),
                principal,
                scope,
                membership_versions,
                now,
            )
        )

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


class ContextReadStore:
    def __init__(self, engine: Engine, inputs: SessionInputs) -> None:
        self.engine, self.inputs = engine, inputs

    def begin(self) -> ContextRead:
        return ContextRead(self.engine, self.inputs)

    def close(self) -> None:
        self.engine.dispose()
