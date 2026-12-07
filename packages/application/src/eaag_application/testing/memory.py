"""Synthetic in-memory rollback/concurrency tests. Not PostgreSQL transactions or RLS."""

from dataclasses import dataclass, field, replace
from threading import RLock
from types import TracebackType
from typing import Self

from eaag_domain.errors import (
    ConcurrencyConflict,
    DependencyUnavailable,
    InvariantViolation,
    MissingReference,
    ScopeMismatch,
)
from eaag_domain.organizations import (
    AdministratorFact,
    Organization,
    Workspace,
    require_administrator_continuity,
)
from eaag_domain.values import ConcurrencyVersion, OrganizationId, WorkspaceId

from eaag_application.organizations.ports import AuditIntent, AuditIntentPort, OrganizationScope
from eaag_application.testing.security import require_scope


class MemoryOrganizationRepository:
    def __init__(
        self, scope: OrganizationScope, records: dict[OrganizationId, Organization]
    ) -> None:
        require_scope(scope)
        self._scope = scope
        self._records = records

    def get(self) -> Organization | None:
        return self._records.get(self._scope.organization_id)

    def add(self, organization: Organization) -> None:
        if organization.organization_id != self._scope.organization_id:
            raise ScopeMismatch("Organization reference is outside this scope")
        if organization.organization_id in self._records:
            raise ConcurrencyConflict("Cannot create resource with this identifier")
        self._records[organization.organization_id] = replace(organization, pending_events=())

    def save(self, organization: Organization, expected: ConcurrencyVersion) -> None:
        if organization.organization_id != self._scope.organization_id:
            raise ScopeMismatch("Organization reference is outside this scope")
        current = self.get()
        if current is None:
            raise MissingReference("Resource is unavailable")
        current.version.require(expected)
        if organization.version != expected.next():
            raise ConcurrencyConflict("An update must increment its expected version")
        if organization.owner != current.owner or organization.created_at != current.created_at:
            raise InvariantViolation("Ordinary updates cannot change immutable ownership metadata")
        self._records[organization.organization_id] = replace(organization, pending_events=())


class MemoryWorkspaceRepository:
    def __init__(
        self,
        scope: OrganizationScope,
        records: dict[WorkspaceId, Workspace],
        organizations: dict[OrganizationId, Organization],
    ) -> None:
        require_scope(scope)
        self._scope = scope
        self._records = records
        self._organizations = organizations

    def get(self, workspace_id: WorkspaceId) -> Workspace | None:
        value = self._records.get(workspace_id)
        if value is not None and value.organization_id != self._scope.organization_id:
            # Same outcome as an unavailable ID, no foreign metadata in errors.
            raise MissingReference("Resource is unavailable")
        return value

    def add(self, workspace: Workspace) -> None:
        if workspace.organization_id != self._scope.organization_id:
            raise ScopeMismatch("Workspace reference is outside this scope")
        if self._scope.organization_id not in self._organizations:
            raise MissingReference("Owning resource is unavailable")
        if workspace.workspace_id in self._records:
            raise ConcurrencyConflict("Cannot create resource with this identifier")
        self._records[workspace.workspace_id] = replace(workspace, pending_events=())

    def save(self, workspace: Workspace, expected: ConcurrencyVersion) -> None:
        if workspace.organization_id != self._scope.organization_id:
            raise ScopeMismatch("Workspace reference is outside this scope")
        current = self.get(workspace.workspace_id)
        if current is None:
            raise MissingReference("Resource is unavailable")
        current.version.require(expected)
        if workspace.version != expected.next():
            raise ConcurrencyConflict("An update must increment its expected version")
        if workspace.owner != current.owner or workspace.created_at != current.created_at:
            raise InvariantViolation("Ordinary updates cannot change immutable ownership metadata")
        self._records[workspace.workspace_id] = replace(workspace, pending_events=())


@dataclass(frozen=True)
class _Records:
    organizations: dict[OrganizationId, Organization] = field(default_factory=dict)
    workspaces: dict[WorkspaceId, Workspace] = field(default_factory=dict)
    administrators: tuple[AdministratorFact, ...] = ()
    audit_intents: tuple[AuditIntent, ...] = ()
    generation: int = 0


@dataclass(frozen=True)
class MemorySnapshot:
    organization_count: int
    workspace_count: int
    administrators: tuple[AdministratorFact, ...]
    audit_intents: tuple[AuditIntent, ...]


class MemoryStore:
    """Explicit test state, not a credential store or globally registered singleton."""

    def __init__(self) -> None:
        self._records = _Records()
        self._lock = RLock()

    def snapshot(self) -> MemorySnapshot:
        with self._lock:
            data = self._records
            return MemorySnapshot(
                len(data.organizations),
                len(data.workspaces),
                data.administrators,
                data.audit_intents,
            )


class MemoryUnitOfWork:
    def __init__(
        self, store: MemoryStore, scope: OrganizationScope, audit: AuditIntentPort
    ) -> None:
        require_scope(scope)
        self._store = store
        self._scope = scope
        self._audit = audit
        self._active = False
        self._committed = False
        self._base = _Records()
        self._orgs: dict[OrganizationId, Organization] = {}
        self._workspaces: dict[WorkspaceId, Workspace] = {}
        self._admins: tuple[AdministratorFact, ...] = ()
        self._intents: tuple[AuditIntent, ...] = ()

    def _require_active(self) -> None:
        if not self._active or self._committed:
            raise InvariantViolation("In-memory unit of work is not active")

    def __enter__(self) -> Self:
        if self._active or self._committed:
            raise InvariantViolation("A unit of work cannot be reused")
        with self._store._lock:
            self._base = self._store._records
            self._orgs = dict(self._base.organizations)
            self._workspaces = dict(self._base.workspaces)
        self._active = True
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.rollback()

    @property
    def organizations(self) -> MemoryOrganizationRepository:
        self._require_active()
        return MemoryOrganizationRepository(self._scope, self._orgs)

    @property
    def workspaces(self) -> MemoryWorkspaceRepository:
        self._require_active()
        return MemoryWorkspaceRepository(self._scope, self._workspaces, self._orgs)

    def register_audit_intent(self, intent: AuditIntent) -> None:
        self._require_active()
        if intent.organization_id != self._scope.organization_id:
            raise ScopeMismatch("Audit intent is outside this scope")
        self._intents += (intent,)

    def register_initial_administrator(self, fact: AdministratorFact) -> None:
        self._require_active()
        require_administrator_continuity(self._scope.organization_id, (fact,))
        self._admins += (fact,)

    def commit(self) -> None:
        self._require_active()
        with self._store._lock:
            if self._base.generation != self._store._records.generation:
                raise ConcurrencyConflict("Concurrent synthetic state changed")
            if self._scope.organization_id not in self._base.organizations and (
                self._scope.organization_id in self._orgs
            ):
                require_administrator_continuity(self._scope.organization_id, self._admins)
            if not self._intents:
                raise DependencyUnavailable("Required audit intent is missing")
            if self._audit.require_available(self._intents) is not True:
                raise DependencyUnavailable("Audit port returned an invalid success indication")
            self._store._records = _Records(
                dict(self._orgs),
                dict(self._workspaces),
                self._base.administrators + self._admins,
                self._base.audit_intents + self._intents,
                self._base.generation + 1,
            )
            self._committed = True

    def rollback(self) -> None:
        # Discard pending state; this cannot undo an already completed commit.
        self._orgs = {}
        self._workspaces = {}
        self._admins = ()
        self._intents = ()
        self._active = False


@dataclass(frozen=True)
class MemoryUnitOfWorkFactory:
    store: MemoryStore
    audit: AuditIntentPort

    def begin(self, scope: OrganizationScope) -> MemoryUnitOfWork:
        return MemoryUnitOfWork(self.store, scope, self.audit)
