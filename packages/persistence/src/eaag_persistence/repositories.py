"""Scoped SQLAlchemy adapters. Transaction ownership remains with the UoW."""

from collections.abc import Callable
from typing import Any

from eaag_application.organizations.ports import OrganizationScope
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvariantViolation,
    MissingReference,
    ScopeMismatch,
)
from eaag_domain.organizations import (
    Organization,
    OrganizationRepository,
    Workspace,
    WorkspaceRepository,
)
from eaag_domain.values import ConcurrencyVersion, WorkspaceId
from sqlalchemy import Connection, Table, insert, select, update
from sqlalchemy.exc import DBAPIError, IntegrityError, SQLAlchemyError

from eaag_persistence.diagnostics import record_test_failure
from eaag_persistence.mapping import (
    organization_domain,
    organization_record,
    workspace_domain,
    workspace_record,
)
from eaag_persistence.tables import organizations, workspaces


def database_call[T](operation: Callable[[], T], *, capability: str = "owned-persistence") -> T:
    try:
        return operation()
    except IntegrityError as error:
        record_test_failure(error, capability)
        code = getattr(error.orig, "sqlstate", None)
        if code == "23505":
            raise ConcurrencyConflict("Resource conflict") from None
        if code == "23503":
            raise MissingReference("Required reference is unavailable") from None
        raise InvariantViolation("Persistence constraint rejected the change") from None
    except DBAPIError as error:
        record_test_failure(error, capability)
        if getattr(error.orig, "sqlstate", None) in {"40001", "40P01"}:
            raise ConcurrencyConflict(
                "Transaction concurrency conflict; no automatic retry"
            ) from None
        if getattr(error.orig, "sqlstate", None) == "42501":
            denied = AuthorizationDenied("Database operation denied")
            denied.diagnostic = {"sqlstate": "42501"}
            raise denied from None
        raise DependencyUnavailable("Persistence operation failed") from None
    except SQLAlchemyError:
        raise DependencyUnavailable("Persistence operation failed") from None


class _Repository:
    def __init__(
        self, connection: Connection, scope: OrganizationScope, require_active: Callable[[], None]
    ) -> None:
        if not isinstance(scope, OrganizationScope):
            raise ScopeMismatch("Organization scope is required")
        self._connection = connection
        self._scope = scope
        self._require_active = require_active

    def _database[T](self, operation: Callable[[], T]) -> T:
        try:
            return database_call(operation)
        except BaseException:
            # A caller catching a database failure cannot later "commit" an
            # aborted PostgreSQL transaction and mistake implicit rollback for success.
            self._connection.rollback()
            raise

    def _scope_check(self, value: Organization | Workspace) -> None:
        self._require_active()
        if value.organization_id != self._scope.organization_id:
            raise ScopeMismatch("Resource scope does not match")

    def _save(
        self, table: Table, record: dict[str, Any], expected: ConcurrencyVersion, key: str
    ) -> None:
        if record["version"] != expected.next().value:
            raise ConcurrencyConflict("Update must increment the expected version")
        # Identity, owner and creation metadata are never part of SET. The atomic
        # WHERE checks them too, so forged reconstituted snapshots cannot rewrite them.
        immutable = {key, "organization_id", "owner_id", "owner_type", "created_at"}
        conditions = [
            table.c.organization_id == self._scope.organization_id.value,
            table.c[key] == record[key],
            table.c.version == expected.value,
            table.c.owner_id == record["owner_id"],
            table.c.owner_type == record["owner_type"],
            table.c.created_at == record["created_at"],
            table.c.updated_at <= record["updated_at"],
        ]
        if "parent_workspace_id" in table.c:
            immutable.add("parent_workspace_id")
            conditions.append(
                table.c.parent_workspace_id.is_not_distinct_from(record.get("parent_workspace_id"))
            )
        statement = (
            update(table)
            .where(*conditions)
            .values(
                {
                    name: value
                    for name, value in record.items()
                    if name not in immutable
                }
            )
        )
        if self._database(lambda: self._connection.execute(statement)).rowcount != 1:
            self._connection.rollback()
            raise ConcurrencyConflict("Resource unavailable or expected version conflicts")


class PostgresOrganizationRepository(_Repository, OrganizationRepository):
    def __init__(
        self,
        connection: Connection,
        scope: OrganizationScope,
        require_active: Callable[[], None],
        *,
        platform_insert: bool = False,
    ) -> None:
        super().__init__(connection, scope, require_active)
        self._platform_insert = platform_insert

    def get(self) -> Organization | None:
        self._require_active()
        row = self._database(
            lambda: self._connection.execute(
                select(organizations).where(
                    organizations.c.organization_id == self._scope.organization_id.value
                )
            )
            .mappings()
            .one_or_none()
        )
        return organization_domain(dict(row)) if row is not None else None

    def add(self, organization: Organization) -> None:
        self._scope_check(organization)
        if not self._platform_insert:
            raise AuthorizationDenied(
                "Organization insertion requires explicit platform test access"
            )
        self._database(
            lambda: self._connection.execute(
                insert(organizations).values(organization_record(organization))
            )
        )

    def save(self, organization: Organization, expected: ConcurrencyVersion) -> None:
        self._scope_check(organization)
        self._save(organizations, organization_record(organization), expected, "organization_id")


class PostgresWorkspaceRepository(_Repository, WorkspaceRepository):
    def get(self, workspace_id: WorkspaceId) -> Workspace | None:
        self._require_active()
        row = self._database(
            lambda: self._connection.execute(
                select(workspaces).where(
                    workspaces.c.organization_id == self._scope.organization_id.value,
                    workspaces.c.workspace_id == workspace_id.value,
                )
            )
            .mappings()
            .one_or_none()
        )
        # Match the existing fake's sanitized foreign-reference outcome, without
        # querying foreign rows: unavailable IDs (missing OR foreign) are concealed.
        if row is None:
            return None
        return workspace_domain(dict(row))

    def add(self, workspace: Workspace) -> None:
        self._scope_check(workspace)
        self._database(
            lambda: self._connection.execute(insert(workspaces).values(workspace_record(workspace)))
        )

    def save(self, workspace: Workspace, expected: ConcurrencyVersion) -> None:
        self._scope_check(workspace)
        self._save(workspaces, workspace_record(workspace), expected, "workspace_id")
