"""Minimal orchestration ports, not identity/policy/secret implementations."""

from dataclasses import dataclass
from datetime import datetime
from types import TracebackType
from typing import Never, Protocol, Self

from eaag_domain.errors import InvalidValue, ScopeMismatch
from eaag_domain.organizations import (
    AdministratorFact,
    Organization,
    OrganizationRepository,
    WorkspacePolicyCompatibility,
    WorkspaceRepository,
    WorkspaceSettings,
)
from eaag_domain.values import OrganizationId, PrincipalReference, WorkspaceId


@dataclass(frozen=True, slots=True)
class PlatformScope:
    """Explicit platform selection, not proof of platform authorization."""


@dataclass(frozen=True, slots=True)
class OrganizationScope:
    organization_id: OrganizationId

    def __post_init__(self) -> None:
        if not isinstance(self.organization_id, OrganizationId):
            raise ScopeMismatch("A verified organization scope is required")


@dataclass(frozen=True, slots=True)
class PrincipalFact:
    principal: PrincipalReference
    active: bool


@dataclass(frozen=True, slots=True)
class MembershipFact:
    organization_id: OrganizationId
    principal: PrincipalReference
    active: bool


@dataclass(frozen=True, slots=True)
class Decision:
    effect: str = "deny"
    mandatory_obligations: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.effect, str) or not isinstance(self.mandatory_obligations, tuple):
            raise InvalidValue("Decision outcome and obligations must be explicit")
        if any(not isinstance(item, str) or not item for item in self.mandatory_obligations):
            raise InvalidValue("Invalid mandatory obligation descriptor")


@dataclass(frozen=True, slots=True)
class AuditIntent:
    actor: PrincipalReference
    organization_id: OrganizationId
    action: str
    resource_id: str


class PrincipalLookup(Protocol):
    def find(self, principal: PrincipalReference) -> PrincipalFact | None: ...


class MembershipLookup(Protocol):
    def find(
        self, organization_id: OrganizationId, principal: PrincipalReference
    ) -> MembershipFact | None: ...
    def initial_administrator(
        self, organization_id: OrganizationId
    ) -> AdministratorFact | None: ...


class Authorization(Protocol):
    def decide(
        self, actor: PrincipalReference, action: str, scope: PlatformScope | OrganizationScope
    ) -> Decision: ...
    def workspace_compatibility(
        self, organization: Organization, workspace_id: WorkspaceId, settings: WorkspaceSettings
    ) -> WorkspacePolicyCompatibility: ...
    def organization_settings_compatible(self, organization: Organization) -> bool: ...


class SecretAccess(Protocol):
    """Disabled slice boundary, not the future provider resolution-result contract."""

    def resolve(self, scope: OrganizationScope, reference: str) -> Never: ...


class AuditIntentPort(Protocol):
    def require_available(self, intents: tuple[AuditIntent, ...]) -> bool: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class IdentifierGenerator(Protocol):
    def organization_id(self) -> OrganizationId: ...
    def workspace_id(self) -> WorkspaceId: ...


class UnitOfWork(Protocol):
    @property
    def organizations(self) -> OrganizationRepository: ...
    @property
    def workspaces(self) -> WorkspaceRepository: ...
    def __enter__(self) -> Self: ...
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...
    def register_audit_intent(self, intent: AuditIntent) -> None: ...
    def register_initial_administrator(self, fact: AdministratorFact) -> None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def begin(self, scope: OrganizationScope) -> UnitOfWork: ...
