"""FP005 S01 private resource persistence on a borrowed SQL transaction.

The resource primitives have no runtime EXECUTE grant and are SECURITY INVOKER.
This module is not an authorization boundary or a runnable ManagementStore.
A later reviewed coordinator must provide authoritative scope, Policy, grants,
canonical Audit and the sole transaction owner before runtime activation.
"""

from collections.abc import Callable, Mapping
from typing import Any

from eaag_application.organizations.ports import OrganizationScope
from eaag_domain.errors import (
    ConcurrencyConflict,
    DependencyUnavailable,
    InvalidValue,
    InvariantViolation,
    ScopeMismatch,
)
from eaag_domain.organizations import (
    Organization,
    OrganizationRepository,
    OrganizationStatus,
    Workspace,
    WorkspaceRepository,
    WorkspaceStatus,
)
from eaag_domain.values import ConcurrencyVersion, WorkspaceId
from sqlalchemy import Connection, bindparam, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.types import Text

from eaag_persistence.mapping import (
    organization_domain,
    organization_record,
    workspace_domain,
    workspace_record,
)
from eaag_persistence.repositories import database_call

# Only these constant statements are used; identifiers are never client input.
_ORG_GET = text("SELECT * FROM organization.fp005_resource_org_get(:organization_id)")
_WS_GET = text(
    "SELECT * FROM organization.fp005_resource_ws_get(:organization_id,:workspace_id)"
)
_WS_SELECTED = text(
    "SELECT * FROM organization.fp005_resource_ws_selected(:organization_id,:workspace_ids)"
).bindparams(bindparam("workspace_ids", type_=ARRAY(Text())))
_ORG_ADD = text(
    "SELECT organization.fp005_resource_org_add("
    ":organization_id,:name,:owner_id,:owner_type,:status,:version,:created_at,:updated_at,"
    ":business_timezone,:locale,:retention_policy_ref,:locality_policy_ref)"
)
_ORG_SAVE = text(
    "SELECT organization.fp005_resource_org_save("
    ":organization_id,:name,:owner_id,:owner_type,:status,:version,:created_at,:updated_at,"
    ":business_timezone,:locale,:retention_policy_ref,:locality_policy_ref,:expected)"
)
_WS_ADD = text(
    "SELECT organization.fp005_resource_ws_add("
    ":organization_id,:workspace_id,:name,:owner_id,:owner_type,:status,:version,"
    ":created_at,:updated_at,:business_timezone,:policy_refs)"
).bindparams(bindparam("policy_refs", type_=JSONB()))
_WS_SAVE = text(
    "SELECT organization.fp005_resource_ws_save("
    ":organization_id,:workspace_id,:name,:owner_id,:owner_type,:status,:version,"
    ":created_at,:updated_at,:business_timezone,:policy_refs,:expected)"
).bindparams(bindparam("policy_refs", type_=JSONB()))
_WS_ADD_HIERARCHY = text(
    "SELECT organization.acc01_resource_ws_add("
    ":organization_id,:workspace_id,:parent_workspace_id,:name,:owner_id,:owner_type,:status,:version,"
    ":created_at,:updated_at,:business_timezone,:policy_refs)"
).bindparams(bindparam("policy_refs", type_=JSONB()))
_WS_SAVE_HIERARCHY = text(
    "SELECT organization.acc01_resource_ws_save("
    ":organization_id,:workspace_id,:parent_workspace_id,:name,:owner_id,:owner_type,:status,:version,"
    ":created_at,:updated_at,:business_timezone,:policy_refs,:expected)"
).bindparams(bindparam("policy_refs", type_=JSONB()))


class BorrowedResourceTransaction:
    """One shared failure latch for all resource participants in a single UoW.

    The owner must make ``mark_failed`` irrevocably mark the OUTER transaction
    rollback-only. No participant begins, commits, rolls back or closes it.
    The supplied scope is a selector, NOT evidence of a grant.
    """

    def __init__(
        self,
        connection: Connection,
        require_active: Callable[[], None],
        mark_failed: Callable[[], None],
    ) -> None:
        if not callable(require_active) or not callable(mark_failed):
            raise InvalidValue("Owning transaction callbacks are required")
        self._connection = connection
        self._require_active = require_active
        self._mark_failed = mark_failed
        self._failed = False

    def perform[T](self, operation: Callable[[], T]) -> T:
        if self._failed:
            raise InvariantViolation("Resource transaction is rollback-only")
        try:
            self._require_active()
            if not self._connection.in_transaction():
                raise InvariantViolation("Owning transaction is not active")
            return database_call(operation)
        except BaseException:
            self._failed = True
            self._mark_failed()
            raise

    def _execute(self, statement, parameters: dict[str, Any]):
        return self._connection.execute(statement, parameters)


class _ScopedRepository:
    def __init__(self, transaction: BorrowedResourceTransaction, scope: OrganizationScope):
        if not isinstance(transaction, BorrowedResourceTransaction):
            raise InvalidValue("Borrowed resource transaction required")
        if not isinstance(scope, OrganizationScope):
            raise ScopeMismatch("Explicit organization scope required")
        self._transaction = transaction
        self._scope = scope

    def _check_scope(self, value: Organization | Workspace) -> None:
        if value.organization_id != self._scope.organization_id:
            raise ScopeMismatch("Resource scope does not match")

    def _parameters(self) -> dict[str, Any]:
        return {"organization_id": self._scope.organization_id.value}

    @staticmethod
    def _check_new(value: Organization | Workspace) -> None:
        if (
            value.version != ConcurrencyVersion(1)
            or value.created_at != value.updated_at
            or value.status.value != "active"
        ):
            raise InvariantViolation("New active aggregate at initial revision required")

    @staticmethod
    def _check_revision(value: Organization | Workspace, expected: ConcurrencyVersion) -> None:
        if not isinstance(expected, ConcurrencyVersion) or value.version != expected.next():
            raise ConcurrencyConflict("Update must increment the expected version")

    def _write(self, statement, record: dict[str, Any], *, updating: bool) -> None:
        result = self._transaction._execute(statement, record).scalar_one()
        if result is not True:
            if updating:
                raise ConcurrencyConflict("Resource unavailable or expected version conflicts")
            raise InvariantViolation("Persistence rejected the new aggregate")

    def _organization(self, row: Mapping[str, Any]) -> Organization:
        value = organization_domain(row)
        self._check_scope(value)
        return value

    def _workspace(self, row: Mapping[str, Any]) -> Workspace:
        value = workspace_domain(row)
        self._check_scope(value)
        return value


class FP005OrganizationRepository(_ScopedRepository, OrganizationRepository):
    """Canonical OrganizationRepository over private FP005 resource primitives."""

    def get(self) -> Organization | None:
        def read():
            row = self._transaction._execute(_ORG_GET, self._parameters()).mappings().one_or_none()
            return self._organization(row) if row is not None else None

        return self._transaction.perform(read)

    def add(self, organization: Organization) -> None:
        def write():
            if not isinstance(organization, Organization):
                raise InvalidValue("Typed organization required")
            self._check_scope(organization)
            self._check_new(organization)
            self._write(_ORG_ADD, organization_record(organization), updating=False)

        self._transaction.perform(write)

    def save(self, organization: Organization, expected: ConcurrencyVersion) -> None:
        def write():
            if not isinstance(organization, Organization):
                raise InvalidValue("Typed organization required")
            self._check_scope(organization)
            self._check_revision(organization, expected)
            if organization.status not in (OrganizationStatus.ACTIVE, OrganizationStatus.SUSPENDED):
                raise InvariantViolation("Unsupported organization status")
            record = organization_record(organization) | {"expected": expected.value}
            self._write(_ORG_SAVE, record, updating=True)

        self._transaction.perform(write)


class FP005WorkspaceRepository(_ScopedRepository, WorkspaceRepository):
    """Canonical WorkspaceRepository over private FP005 resource primitives."""

    def get(self, workspace_id: WorkspaceId) -> Workspace | None:
        def read():
            if not isinstance(workspace_id, WorkspaceId):
                raise InvalidValue("Typed workspace identifier required")
            row = self._transaction._execute(
                _WS_GET, self._parameters() | {"workspace_id": workspace_id.value},
            ).mappings().one_or_none()
            if row is None:
                return None
            value = self._workspace(row)
            if value.workspace_id != workspace_id:
                raise ScopeMismatch("Resource scope does not match")
            return value

        return self._transaction.perform(read)

    def get_selected(self, workspace_ids: tuple[WorkspaceId, ...]) -> tuple[Workspace, ...]:
        """Bounded hydration of IDs supplied by a future authoritative discovery owner.

        This does NOT authorize IDs, enumerate a tenant, count visible resources
        or implement A19. S04 must filter grants before any public pagination.
        """
        def read():
            if (
                not isinstance(workspace_ids, tuple)
                or len(workspace_ids) > 100
                or any(not isinstance(item, WorkspaceId) for item in workspace_ids)
                or len(set(workspace_ids)) != len(workspace_ids)
            ):
                raise InvalidValue("Bounded distinct typed workspace identifiers required")
            if not workspace_ids:
                return ()
            rows = self._transaction._execute(
                _WS_SELECTED,
                self._parameters() | {"workspace_ids": [item.value for item in workspace_ids]},
            ).mappings().all()
            values = tuple(self._workspace(row) for row in rows)
            found = {item.workspace_id for item in values}
            if len(found) != len(values) or not found.issubset(set(workspace_ids)):
                raise DependencyUnavailable("Scoped resource projection unavailable")
            return tuple(sorted(values, key=lambda item: item.workspace_id.value))

        return self._transaction.perform(read)

    def add(self, workspace: Workspace) -> None:
        def write():
            if not isinstance(workspace, Workspace):
                raise InvalidValue("Typed workspace required")
            self._check_scope(workspace)
            self._check_new(workspace)
            record = workspace_record(workspace)
            if workspace.parent_workspace_id is None:
                # Historical fp005_008 targets keep their exact root-workspace primitive.
                record = {key: value for key, value in record.items() if key != "parent_workspace_id"}
                self._write(_WS_ADD, record, updating=False)
            else:
                self._write(_WS_ADD_HIERARCHY, record, updating=False)

        self._transaction.perform(write)

    def save(self, workspace: Workspace, expected: ConcurrencyVersion) -> None:
        def write():
            if not isinstance(workspace, Workspace):
                raise InvalidValue("Typed workspace required")
            self._check_scope(workspace)
            self._check_revision(workspace, expected)
            if workspace.status not in (WorkspaceStatus.ACTIVE, WorkspaceStatus.SUSPENDED):
                raise InvariantViolation("Unsupported workspace status")
            record = workspace_record(workspace) | {"expected": expected.value}
            if workspace.parent_workspace_id is None:
                record = {key: value for key, value in record.items() if key != "parent_workspace_id"}
                self._write(_WS_SAVE, record, updating=True)
            else:
                self._write(_WS_SAVE_HIERARCHY, record, updating=True)

        self._transaction.perform(write)
