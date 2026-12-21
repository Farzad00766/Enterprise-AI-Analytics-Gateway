"""Governance-owned scoped records and explicit local transaction coordinator."""

import json
from types import TracebackType
from typing import Any, Self

from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    InvariantViolation,
    ScopeMismatch,
)
from eaag_domain.governance import Role, RoleAssignment, Scope
from eaag_domain.values import (
    ConcurrencyVersion,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    WorkspaceId,
)
from sqlalchemy import Connection, Engine, text

from eaag_persistence.configuration import verify_target
from eaag_persistence.membership import Memberships
from eaag_persistence.repositories import database_call


class Roles:
    def __init__(self, connection: Connection, scope: Scope) -> None:
        self.connection, self.scope = connection, scope
        if scope.organization_id is None:
            raise AuthorizationDenied("Platform persistence blocked")
        self.org = scope.organization_id.value

    def run(self, sql: str, values: dict[str, Any] | None = None) -> Any:
        if not self.connection.in_transaction():
            raise InvariantViolation("Repository transaction inactive")
        try:
            return database_call(
                lambda: self.connection.execute(text(sql), (values or {}) | {"org": self.org})
            )
        except BaseException:
            self.connection.rollback()
            raise

    def role(self, role_id: str) -> Role | None:
        row = (
            self.run(
                "SELECT * FROM governance.roles WHERE organization_id=:org AND role_id=:id",
                {"id": role_id},
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        scope = Scope(
            row["scope_type"],
            self.scope.organization_id,
            WorkspaceId(row["workspace_id"]) if row["workspace_id"] else None,
        )
        if scope != self.scope:
            return None
        permissions = (
            self.run(
                "SELECT permission_id FROM governance.role_permissions "
                "WHERE organization_id=:org AND role_id=:id ORDER BY permission_id",
                {"id": role_id},
            )
            .scalars()
            .all()
        )
        return Role(
            role_id,
            ResourceName(row["name"]),
            scope,
            tuple(permissions),
            ConcurrencyVersion(row["version"]),
        )

    def _assignment(self, row: Any) -> RoleAssignment:
        scope = Scope(
            row["scope_type"],
            self.scope.organization_id,
            WorkspaceId(row["workspace_id"]) if row["workspace_id"] else None,
        )
        from eaag_domain.governance import AssignmentInheritanceScope

        return RoleAssignment(
            row["assignment_id"],
            PrincipalReference(row["principal_id"], PrincipalType(row["principal_type"])),
            row["role_id"],
            scope,
            ConcurrencyVersion(row["version"]),
            row["status"],
            AssignmentInheritanceScope(row.get("inheritance_scope", "self")),
        )

    def assignments(self, principal_id: str | None = None) -> tuple[RoleAssignment, ...]:
        sql = (
            "SELECT * FROM governance.assignments WHERE organization_id=:org "
            "AND scope_type=:kind AND workspace_id IS NOT DISTINCT FROM :ws"
        )
        values: dict[str, Any] = {
            "kind": self.scope.kind,
            "ws": self.scope.workspace_id.value if self.scope.workspace_id else None,
        }
        if principal_id is not None:
            sql += " AND principal_id=:pid"
            values["pid"] = principal_id
        return tuple(self._assignment(row) for row in self.run(sql, values).mappings())

    def assignment(self, assignment_id: str) -> RoleAssignment | None:
        return next((a for a in self.assignments() if a.assignment_id == assignment_id), None)

    def add_role(self, value: Role) -> None:
        if value.scope != self.scope:
            raise ScopeMismatch("Role scope mismatch")
        self.run(
            "INSERT INTO governance.roles VALUES (:org,:id,:name,:kind,:ws,:version)",
            {
                "id": value.role_id,
                "name": value.name.value,
                "kind": self.scope.kind,
                "ws": self.scope.workspace_id.value if self.scope.workspace_id else None,
                "version": value.version.value,
            },
        )
        for item in value.permissions:
            self.run(
                "INSERT INTO governance.role_permissions VALUES (:org,:id,:permission,:kind)",
                {"id": value.role_id, "permission": item, "kind": self.scope.kind},
            )

    def save_role(self, value: Role, expected: ConcurrencyVersion) -> None:
        if value.scope != self.scope:
            raise ScopeMismatch("Role scope mismatch")
        if self.role(value.role_id) is None:
            raise AuthorizationDenied("Role unavailable")
        if (
            self.run(
                "UPDATE governance.roles SET name=:name,version=:version "
                "WHERE organization_id=:org AND role_id=:id AND version=:expected "
                "AND scope_type=:kind AND workspace_id IS NOT DISTINCT FROM :ws",
                {
                    "id": value.role_id,
                    "name": value.name.value,
                    "version": value.version.value,
                    "expected": expected.value,
                    "kind": self.scope.kind,
                    "ws": self.scope.workspace_id.value if self.scope.workspace_id else None,
                },
            ).rowcount
            != 1
        ):
            raise ConcurrencyConflict("Role unavailable or stale")
        # Binding removal is owned child replacement, never role/assignment deletion.
        self.run(
            "DELETE FROM governance.role_permissions WHERE organization_id=:org AND role_id=:id",
            {"id": value.role_id},
        )
        for item in value.permissions:
            self.run(
                "INSERT INTO governance.role_permissions VALUES (:org,:id,:permission,:kind)",
                {"id": value.role_id, "permission": item, "kind": self.scope.kind},
            )

    def add_assignment(self, value: RoleAssignment) -> None:
        if value.scope != self.scope:
            raise ScopeMismatch("Assignment scope mismatch")
        role = self.role(value.role_id)
        if role is None:
            raise AuthorizationDenied("Role unavailable")
        self.run(
            "INSERT INTO governance.assignments(organization_id,assignment_id,principal_id,"
            "principal_type,role_id,scope_type,workspace_id,version,status,inheritance_scope) "
            "VALUES (:org,:id,:pid,:ptype,:role,:kind,:ws,:version,:status,:inheritance)",
            {
                "id": value.assignment_id,
                "pid": value.principal.principal_id,
                "ptype": value.principal.principal_type.value,
                "role": value.role_id,
                "kind": self.scope.kind,
                "ws": self.scope.workspace_id.value if self.scope.workspace_id else None,
                "version": value.version.value,
                "status": value.status,
                "inheritance": value.inheritance_scope.value,
            },
        )

    def save_assignment(self, value: RoleAssignment, expected: ConcurrencyVersion) -> None:
        if value.scope != self.scope:
            raise ScopeMismatch("Assignment scope mismatch")
        current = self.assignment(value.assignment_id)
        if (
            current is None
            or current.principal != value.principal
            or current.role_id != value.role_id
        ):
            raise AuthorizationDenied("Assignment unavailable")
        if (
            self.run(
                "UPDATE governance.assignments SET status=:status,version=:version "
                "WHERE organization_id=:org AND assignment_id=:id AND version=:expected",
                {
                    "id": value.assignment_id,
                    "status": value.status,
                    "version": value.version.value,
                    "expected": expected.value,
                },
            ).rowcount
            != 1
        ):
            raise ConcurrencyConflict("Assignment unavailable or stale")


class AccessTransaction:
    def __init__(self, engine: Engine, scope: Scope) -> None:
        if scope.kind not in {"organization", "workspace"} or scope.organization_id is None:
            raise AuthorizationDenied("Explicit tenant scope required")
        self.engine, self.scope = engine, scope
        self.organization_id = scope.organization_id
        self.connection: Connection | None = None
        self.staged = False
        self.used = False

    def __enter__(self) -> Self:
        if self.used:
            raise InvariantViolation("Transaction cannot be reused")
        self.used = True
        verify_target(self.engine, "eaag_s04_access")
        try:
            self.connection = database_call(self.engine.connect)
            self.connection.begin()
            self.connection.execute(text("SET LOCAL lock_timeout='5s'"))
            self.connection.execute(
                text("SELECT set_config('eaag.organization_id',:org,true)"),
                {"org": self.organization_id.value},
            )
            self.connection.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:key,404))"),
                {"key": self.organization_id.value},
            )
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def active(self) -> Connection:
        if self.connection is None or not self.connection.in_transaction():
            raise InvariantViolation("Transaction inactive")
        return self.connection

    @property
    def memberships(self) -> Memberships:
        assert self.scope.organization_id is not None
        return Memberships(self.active(), self.scope.organization_id)

    @property
    def roles(self) -> Roles:
        return Roles(self.active(), self.scope)

    @property
    def organization_coverage_roles(self) -> Roles:
        # AccessParticipant inherits this read view; active() returns its owner's very
        # same connection. No second transaction, scope GUC, grant or lock is introduced.
        return Roles(self.active(), Scope("organization", self.scope.organization_id))

    def required_coverage(self) -> frozenset[str]:
        row = (
            self.active()
            .execute(
                text(
                    "SELECT permissions FROM governance.administrative_coverage "
                    "WHERE organization_id=:org"
                ),
                {"org": self.organization_id.value},
            )
            .scalar_one_or_none()
        )
        return frozenset(row) if row else frozenset()

    def enroll_coverage(self, permissions: frozenset[str]) -> None:
        self.active().execute(
            text(
                "INSERT INTO governance.administrative_coverage(organization_id,permissions) "
                "VALUES (:org,CAST(:permissions AS jsonb))"
            ),
            {
                "org": self.organization_id.value,
                "permissions": json.dumps(sorted(permissions)),
            },
        )

    def evidence(self, action: str, actor: PrincipalReference) -> None:
        self.active().execute(
            text(
                "INSERT INTO s04_test.audit_intents(organization_id,action,actor) "
                "VALUES (:org,:action,:actor)"
            ),
            {
                "org": self.organization_id.value,
                "action": action,
                "actor": actor.principal_id,
            },
        )
        self.staged = True

    def commit_isolated(self) -> None:
        if not self.staged:
            raise AuthorizationDenied("Required audit evidence missing")
        database_call(self.active().commit)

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


class AccessStore:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def begin(self, scope: Scope) -> AccessTransaction:
        return AccessTransaction(self.engine, scope)

    def close(self) -> None:
        self.engine.dispose()
