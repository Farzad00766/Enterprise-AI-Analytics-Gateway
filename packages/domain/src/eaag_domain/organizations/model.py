"""Organization Management aggregates; no identity/policy repository calls."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from eaag_domain.errors import AuthorizationDenied, InvalidValue, InvariantViolation, ScopeMismatch
from eaag_domain.organizations.events import EventType, OrganizationEvent
from eaag_domain.values import (
    BusinessTimezone,
    ConcurrencyVersion,
    OrganizationId,
    PrincipalReference,
    ResourceName,
    ResourceReference,
    WorkspaceId,
    aware_timestamp,
    bounded_text,
    identifier,
)


@dataclass(frozen=True, slots=True)
class OrganizationSettings:
    business_timezone: BusinessTimezone
    locale: str
    retention_policy_ref: str | None = None
    locality_policy_ref: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.business_timezone, BusinessTimezone):
            raise InvalidValue("A validated business timezone is required")
        bounded_text(self.locale)
        for policy in (self.retention_policy_ref, self.locality_policy_ref):
            if policy is not None:
                identifier(policy)


@dataclass(frozen=True, slots=True)
class WorkspaceSettings:
    policy_refs: tuple[ResourceReference, ...] = ()
    business_timezone: BusinessTimezone | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.policy_refs, tuple) or len(self.policy_refs) > 256:
            raise InvalidValue("Policy references must be an immutable bounded sequence")
        if any(not isinstance(ref, ResourceReference) for ref in self.policy_refs):
            raise InvalidValue("Validated policy references are required")
        if self.business_timezone is not None and not isinstance(
            self.business_timezone, BusinessTimezone
        ):
            raise InvalidValue("A validated timezone override is required")


class OrganizationStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


class WorkspaceStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    ARCHIVED = "archived"  # Reconstitution only; no archive command is enabled.


def _validate_record(
    name: ResourceName,
    owner: PrincipalReference,
    version: ConcurrencyVersion,
    created_at: datetime,
    updated_at: datetime,
) -> None:
    if not isinstance(name, ResourceName) or not isinstance(owner, PrincipalReference):
        raise InvalidValue("Validated name and owner reference are required")
    if not isinstance(version, ConcurrencyVersion):
        raise InvalidValue("A validated concurrency version is required")
    aware_timestamp(created_at)
    aware_timestamp(updated_at)
    if updated_at < created_at:
        raise InvariantViolation("Modification cannot precede creation")


def _validate_events(
    events: tuple[OrganizationEvent, ...],
    organization_id: OrganizationId,
    workspace_id: WorkspaceId | None,
    created_at: datetime,
    updated_at: datetime,
) -> None:
    if not isinstance(events, tuple) or any(not isinstance(e, OrganizationEvent) for e in events):
        raise InvalidValue("Pending events must be immutable typed transition facts")
    for event in events:
        if event.organization_id != organization_id or event.workspace_id != workspace_id:
            raise ScopeMismatch("Pending event is outside aggregate scope")
        if not created_at <= event.occurred_at <= updated_at:
            raise InvariantViolation("Transition event timestamp is outside aggregate history")


@dataclass(frozen=True, slots=True)
class Organization:
    organization_id: OrganizationId
    name: ResourceName
    owner: PrincipalReference
    settings: OrganizationSettings
    status: OrganizationStatus
    version: ConcurrencyVersion
    created_at: datetime
    updated_at: datetime
    pending_events: tuple[OrganizationEvent, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.organization_id, OrganizationId):
            raise InvalidValue("An organization identifier is required")
        if not isinstance(self.settings, OrganizationSettings) or not isinstance(
            self.status, OrganizationStatus
        ):
            raise InvalidValue("Invalid organization settings or status")
        _validate_record(self.name, self.owner, self.version, self.created_at, self.updated_at)
        _validate_events(
            self.pending_events, self.organization_id, None, self.created_at, self.updated_at
        )

    @classmethod
    def create(
        cls,
        organization_id: OrganizationId,
        name: ResourceName,
        owner: PrincipalReference,
        settings: OrganizationSettings,
        at: datetime,
    ) -> Organization:
        return cls(
            organization_id,
            name,
            owner,
            settings,
            OrganizationStatus.ACTIVE,
            ConcurrencyVersion(1),
            at,
            at,
            (OrganizationEvent(EventType.ORGANIZATION_CREATED, organization_id, at),),
        )

    def _check_update(self, expected: ConcurrencyVersion, at: datetime) -> None:
        self.version.require(expected)
        aware_timestamp(at)
        if at < self.updated_at:
            raise InvariantViolation("Modification timestamp cannot move backwards")

    def change_settings(
        self, settings: OrganizationSettings, expected: ConcurrencyVersion, at: datetime
    ) -> Organization:
        self._check_update(expected, at)
        if settings == self.settings:
            return self
        return replace(
            self,
            settings=settings,
            version=self.version.next(),
            updated_at=at,
            pending_events=self.pending_events
            + (
                OrganizationEvent(
                    EventType.ORGANIZATION_SETTINGS_CHANGED, self.organization_id, at
                ),
            ),
        )

    def suspend(self, expected: ConcurrencyVersion, at: datetime) -> Organization:
        self._check_update(expected, at)
        if self.status is OrganizationStatus.SUSPENDED:
            return self
        return replace(
            self,
            status=OrganizationStatus.SUSPENDED,
            version=self.version.next(),
            updated_at=at,
            pending_events=self.pending_events
            + (OrganizationEvent(EventType.ORGANIZATION_SUSPENDED, self.organization_id, at),),
        )

    def reactivate(self, expected: ConcurrencyVersion, at: datetime) -> Organization:
        self._check_update(expected, at)
        if self.status is not OrganizationStatus.SUSPENDED:
            raise InvariantViolation("Only suspended organizations can reactivate")
        return replace(
            self, status=OrganizationStatus.ACTIVE, version=self.version.next(), updated_at=at,
            pending_events=self.pending_events + (
                OrganizationEvent(EventType.ORGANIZATION_REACTIVATED, self.organization_id, at),
            ),
        )

    def rename(
        self, name: ResourceName, expected: ConcurrencyVersion, at: datetime,
    ) -> Organization:
        self._check_update(expected, at)
        if self.status is not OrganizationStatus.ACTIVE or not isinstance(name, ResourceName):
            raise InvariantViolation("Renaming requires active organization and validated name")
        if name == self.name:
            raise InvariantViolation("Organization name unchanged")
        return replace(
            self, name=name, version=self.version.next(), updated_at=at,
            pending_events=self.pending_events + (
                OrganizationEvent(EventType.ORGANIZATION_RENAMED, self.organization_id, at),
            ),
        )


@dataclass(frozen=True, slots=True)
class WorkspacePolicyCompatibility:
    """Supplied trusted fact, not a self-authenticating security capability."""

    organization_id: OrganizationId
    workspace_id: WorkspaceId
    organization_version: ConcurrencyVersion
    settings: WorkspaceSettings
    compatible: bool

    def __post_init__(self) -> None:
        if not isinstance(self.organization_id, OrganizationId) or not isinstance(
            self.workspace_id, WorkspaceId
        ):
            raise InvalidValue("Policy fact requires explicit validated scope")
        if (
            not isinstance(self.organization_version, ConcurrencyVersion)
            or not isinstance(self.settings, WorkspaceSettings)
            or type(self.compatible) is not bool
        ):
            raise InvalidValue("Policy fact requires typed current settings and outcome")

    def require(
        self, organization: Organization, workspace_id: WorkspaceId, settings: WorkspaceSettings
    ) -> None:
        if (
            self.organization_id != organization.organization_id
            or self.workspace_id != workspace_id
        ):
            raise ScopeMismatch("Policy approval scope does not match")
        if self.organization_version != organization.version or self.settings != settings:
            raise AuthorizationDenied("Policy approval does not cover current settings")
        if self.compatible is not True:
            raise AuthorizationDenied("Workspace policy compatibility is not established")


@dataclass(frozen=True, slots=True)
class Workspace:
    workspace_id: WorkspaceId
    organization_id: OrganizationId
    name: ResourceName
    owner: PrincipalReference
    settings: WorkspaceSettings
    status: WorkspaceStatus
    version: ConcurrencyVersion
    created_at: datetime
    updated_at: datetime
    pending_events: tuple[OrganizationEvent, ...] = ()
    parent_workspace_id: WorkspaceId | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.workspace_id, WorkspaceId) or not isinstance(
            self.organization_id, OrganizationId
        ):
            raise InvalidValue("Workspace and organization identifiers are mandatory")
        if self.parent_workspace_id is not None and (
            not isinstance(self.parent_workspace_id, WorkspaceId)
            or self.parent_workspace_id == self.workspace_id
        ):
            raise InvalidValue("Workspace parent must be a distinct validated identifier")
        if not isinstance(self.settings, WorkspaceSettings) or not isinstance(
            self.status, WorkspaceStatus
        ):
            raise InvalidValue("Invalid workspace settings or status")
        _validate_record(self.name, self.owner, self.version, self.created_at, self.updated_at)
        _validate_events(
            self.pending_events,
            self.organization_id,
            self.workspace_id,
            self.created_at,
            self.updated_at,
        )

    @classmethod
    def create(
        cls,
        workspace_id: WorkspaceId,
        organization: Organization,
        name: ResourceName,
        owner: PrincipalReference,
        settings: WorkspaceSettings,
        at: datetime,
        compatibility: WorkspacePolicyCompatibility,
        *,
        parent_workspace_id: WorkspaceId | None = None,
    ) -> Workspace:
        if organization.status is not OrganizationStatus.ACTIVE:
            raise InvariantViolation("Owning organization is not active")
        if parent_workspace_id is not None and (
            not isinstance(parent_workspace_id, WorkspaceId)
            or parent_workspace_id == workspace_id
        ):
            raise InvalidValue("Workspace parent must be a distinct validated identifier")
        compatibility.require(organization, workspace_id, settings)
        return cls(
            workspace_id,
            organization.organization_id,
            name,
            owner,
            settings,
            WorkspaceStatus.ACTIVE,
            ConcurrencyVersion(1),
            at,
            at,
            (
                OrganizationEvent(
                    EventType.WORKSPACE_CREATED, organization.organization_id, at, workspace_id
                ),
            ),
            parent_workspace_id,
        )

    def effective_timezone(self, organization: Organization) -> BusinessTimezone:
        if self.organization_id != organization.organization_id:
            raise ScopeMismatch("Organization reference is outside this workspace scope")
        return self.settings.business_timezone or organization.settings.business_timezone

    def require_effective_active(
        self, organization: Organization, ancestors: tuple[Workspace, ...] = ()
    ) -> None:
        if organization.organization_id != self.organization_id:
            raise ScopeMismatch("Workspace owner does not match")
        if organization.status is not OrganizationStatus.ACTIVE:
            raise InvariantViolation("Owning organization is not active")
        if self.status is not WorkspaceStatus.ACTIVE:
            raise InvariantViolation("Workspace is not active")
        if not isinstance(ancestors, tuple) or any(
            not isinstance(item, Workspace) for item in ancestors
        ):
            raise InvalidValue("Typed ancestor workspaces required")
        expected_parent = self.parent_workspace_id
        seen = {self.workspace_id}
        for ancestor in reversed(ancestors):
            if (
                ancestor.organization_id != self.organization_id
                or ancestor.workspace_id != expected_parent
                or ancestor.workspace_id in seen
                or ancestor.status is not WorkspaceStatus.ACTIVE
            ):
                raise InvariantViolation("Workspace hierarchy is not effective active")
            seen.add(ancestor.workspace_id)
            expected_parent = ancestor.parent_workspace_id
        if expected_parent is not None:
            raise InvariantViolation("Incomplete workspace hierarchy")

    def _transition(
        self, organization: Organization, expected: ConcurrencyVersion, at: datetime,
        source: WorkspaceStatus, target: WorkspaceStatus, event: EventType,
    ) -> Workspace:
        self.version.require(expected)
        aware_timestamp(at)
        if organization.organization_id != self.organization_id:
            raise ScopeMismatch("Workspace owner does not match")
        # Stored lifecycle transitions remain independent of ancestor/Organization
        # lifecycle state. Effective operational blocking is derived separately.
        if self.status is not source or at < self.updated_at:
            raise InvariantViolation("Invalid workspace lifecycle transition")
        return replace(
            self, status=target, version=self.version.next(), updated_at=at,
            pending_events=self.pending_events + (
                OrganizationEvent(event, self.organization_id, at, self.workspace_id),
            ),
        )

    def suspend(
        self, organization: Organization, expected: ConcurrencyVersion, at: datetime,
    ) -> Workspace:
        return self._transition(
            organization, expected, at, WorkspaceStatus.ACTIVE, WorkspaceStatus.SUSPENDED,
            EventType.WORKSPACE_SUSPENDED,
        )

    def reactivate(
        self, organization: Organization, expected: ConcurrencyVersion, at: datetime,
    ) -> Workspace:
        return self._transition(
            organization, expected, at, WorkspaceStatus.SUSPENDED, WorkspaceStatus.ACTIVE,
            EventType.WORKSPACE_REACTIVATED,
        )

    def change_settings(
        self,
        organization: Organization,
        settings: WorkspaceSettings,
        expected: ConcurrencyVersion,
        at: datetime,
        compatibility: WorkspacePolicyCompatibility,
        *,
        ancestors: tuple[Workspace, ...] = (),
    ) -> Workspace:
        self.version.require(expected)
        aware_timestamp(at)
        if self.organization_id != organization.organization_id:
            raise ScopeMismatch("Organization reference is outside this workspace scope")
        self.require_effective_active(organization, ancestors)
        if at < self.updated_at:
            raise InvariantViolation("Modification timestamp cannot move backwards")
        compatibility.require(organization, self.workspace_id, settings)
        if settings == self.settings:
            return self
        return replace(
            self,
            settings=settings,
            version=self.version.next(),
            updated_at=at,
            pending_events=self.pending_events
            + (
                OrganizationEvent(
                    EventType.WORKSPACE_SETTINGS_CHANGED,
                    self.organization_id,
                    at,
                    self.workspace_id,
                ),
            ),
        )

    def rename(
        self, organization: Organization, name: ResourceName,
        expected: ConcurrencyVersion, at: datetime,
        *,
        ancestors: tuple[Workspace, ...] = (),
    ) -> Workspace:
        self.require_effective_active(organization, ancestors)
        self.version.require(expected)
        aware_timestamp(at)
        if at < self.updated_at or not isinstance(name, ResourceName) or name == self.name:
            raise InvariantViolation("Invalid workspace rename")
        return replace(
            self, name=name, version=self.version.next(), updated_at=at,
            pending_events=self.pending_events + (
                OrganizationEvent(
                    EventType.WORKSPACE_RENAMED, self.organization_id, at, self.workspace_id,
                ),
            ),
        )


@dataclass(frozen=True, slots=True)
class AdministratorFact:
    """Externally supplied synthetic/authoritative fact; not membership management."""

    organization_id: OrganizationId
    principal: PrincipalReference
    active: bool

    def __post_init__(self) -> None:
        if (
            not isinstance(self.organization_id, OrganizationId)
            or not isinstance(self.principal, PrincipalReference)
            or type(self.active) is not bool
        ):
            raise InvalidValue("Administrator facts must be explicitly typed and scoped")


def require_administrator_continuity(
    organization_id: OrganizationId, remaining: tuple[AdministratorFact, ...]
) -> None:
    if any(fact.organization_id != organization_id for fact in remaining):
        raise ScopeMismatch("Administrator fact belongs to a different scope")
    if not any(fact.active is True for fact in remaining):
        raise InvariantViolation("An active effective administrator must remain")
