"""Organization-owned independently versioned membership records, not Principal state."""

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Protocol

from eaag_domain.errors import InvalidValue, InvariantViolation
from eaag_domain.values import ConcurrencyVersion, OrganizationId, WorkspaceId, identifier


class MembershipStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


def _transition(value, status, expected):
    value.version.require(expected)
    if status is MembershipStatus.SUSPENDED and value.status is not MembershipStatus.ACTIVE:
        raise InvariantViolation("Only active membership can be suspended")
    if status is MembershipStatus.ACTIVE and value.status is not MembershipStatus.SUSPENDED:
        raise InvariantViolation("Only suspended membership can be reactivated")
    return replace(value, status=status, version=value.version.next())


@dataclass(frozen=True)
class OrganizationMembership:
    organization_id: OrganizationId
    principal_id: str
    status: MembershipStatus
    version: ConcurrencyVersion

    def __post_init__(self) -> None:
        identifier(self.principal_id)
        if (
            not isinstance(self.organization_id, OrganizationId)
            or not isinstance(self.status, MembershipStatus)
            or not isinstance(self.version, ConcurrencyVersion)
        ):
            raise InvalidValue("Typed membership scope/status/version required")

    def revoke(self, expected: ConcurrencyVersion) -> "OrganizationMembership":
        self.version.require(expected)
        if self.status is MembershipStatus.REVOKED:
            raise InvariantViolation("Membership already revoked")
        return replace(self, status=MembershipStatus.REVOKED, version=self.version.next())

    def suspend(self, expected: ConcurrencyVersion) -> "OrganizationMembership":
        return _transition(self, MembershipStatus.SUSPENDED, expected)

    def reactivate(self, expected: ConcurrencyVersion) -> "OrganizationMembership":
        return _transition(self, MembershipStatus.ACTIVE, expected)


@dataclass(frozen=True)
class WorkspaceMembership:
    organization_id: OrganizationId
    workspace_id: WorkspaceId
    principal_id: str
    status: MembershipStatus
    version: ConcurrencyVersion

    def __post_init__(self) -> None:
        identifier(self.principal_id)
        if (
            not isinstance(self.organization_id, OrganizationId)
            or not isinstance(self.workspace_id, WorkspaceId)
            or not isinstance(self.status, MembershipStatus)
            or not isinstance(self.version, ConcurrencyVersion)
        ):
            raise InvalidValue("Typed workspace membership required")

    def revoke(self, expected: ConcurrencyVersion) -> "WorkspaceMembership":
        self.version.require(expected)
        if self.status is MembershipStatus.REVOKED:
            raise InvariantViolation("Membership already revoked")
        return replace(self, status=MembershipStatus.REVOKED, version=self.version.next())

    def suspend(self, expected: ConcurrencyVersion) -> "WorkspaceMembership":
        return _transition(self, MembershipStatus.SUSPENDED, expected)

    def reactivate(self, expected: ConcurrencyVersion) -> "WorkspaceMembership":
        return _transition(self, MembershipStatus.ACTIVE, expected)


class MembershipRepository(Protocol):
    def organization(self, principal_id: str) -> OrganizationMembership | None: ...
    def workspace(
        self, workspace_id: WorkspaceId, principal_id: str
    ) -> WorkspaceMembership | None: ...
    def add_organization(self, value: OrganizationMembership) -> None: ...
    def add_workspace(self, value: WorkspaceMembership) -> None: ...
    def save_organization(
        self, value: OrganizationMembership, expected: ConcurrencyVersion
    ) -> None: ...
    def save_workspace(self, value: WorkspaceMembership, expected: ConcurrencyVersion) -> None: ...
