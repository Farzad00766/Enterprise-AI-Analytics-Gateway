"""Deliberately fail-closed synthetic facts; no real authentication or authorization."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Never

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, ScopeMismatch
from eaag_domain.organizations import (
    AdministratorFact,
    Organization,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
)
from eaag_domain.values import OrganizationId, PrincipalReference, WorkspaceId, aware_timestamp

from eaag_application.organizations.ports import (
    AuditIntent,
    Decision,
    MembershipFact,
    OrganizationScope,
    PlatformScope,
    PrincipalFact,
)


@dataclass
class FakePrincipalLookup:
    facts: dict[PrincipalReference, PrincipalFact] = field(default_factory=dict)

    def find(self, principal: PrincipalReference) -> PrincipalFact | None:
        return self.facts.get(principal)


@dataclass
class FakeMembershipLookup:
    facts: dict[tuple[OrganizationId, PrincipalReference], MembershipFact] = field(
        default_factory=dict
    )
    administrators: dict[OrganizationId, AdministratorFact] = field(default_factory=dict)

    def find(
        self, organization_id: OrganizationId, principal: PrincipalReference
    ) -> MembershipFact | None:
        return self.facts.get((organization_id, principal))

    def initial_administrator(self, organization_id: OrganizationId) -> AdministratorFact | None:
        return self.administrators.get(organization_id)


@dataclass
class FakeAuthorization:
    decisions: dict[tuple[PrincipalReference, str, PlatformScope | OrganizationScope], Decision] = (
        field(default_factory=dict)
    )
    # Explicit, exact proposals; no global allow-all compatibility flag.
    workspace_approvals: set[WorkspacePolicyCompatibility] = field(default_factory=set)
    organization_approvals: set[Organization] = field(default_factory=set)
    fail: bool = False

    def decide(
        self, actor: PrincipalReference, action: str, scope: PlatformScope | OrganizationScope
    ) -> Decision:
        if self.fail:
            raise DependencyUnavailable("Synthetic policy dependency is unavailable")
        return self.decisions.get((actor, action, scope), Decision())

    def workspace_compatibility(
        self, organization: Organization, workspace_id: WorkspaceId, settings: WorkspaceSettings
    ) -> WorkspacePolicyCompatibility:
        if self.fail:
            raise DependencyUnavailable("Synthetic policy dependency is unavailable")
        proposal = WorkspacePolicyCompatibility(
            organization.organization_id, workspace_id, organization.version, settings, True
        )
        if proposal in self.workspace_approvals:
            return proposal
        return WorkspacePolicyCompatibility(
            organization.organization_id, workspace_id, organization.version, settings, False
        )

    def organization_settings_compatible(self, organization: Organization) -> bool:
        if self.fail:
            raise DependencyUnavailable("Synthetic policy dependency is unavailable")
        return organization in self.organization_approvals


@dataclass
class FakeSecretAccess:
    """No secret material is supported in this slice, including when a reference looks valid."""

    def resolve(self, scope: OrganizationScope, reference: str) -> Never:
        raise AuthorizationDenied("Secret resolution is disabled in this isolated slice")


@dataclass
class FakeAuditIntent:
    available: bool = False

    def require_available(self, intents: tuple[AuditIntent, ...]) -> bool:
        if self.available is not True or not intents:
            raise DependencyUnavailable("Synthetic audit intent is unavailable")
        return True


@dataclass(frozen=True)
class DeterministicClock:
    value: datetime

    def __post_init__(self) -> None:
        aware_timestamp(self.value)

    def now(self) -> datetime:
        return self.value


@dataclass
class DeterministicIdentifiers:
    organizations: tuple[OrganizationId, ...] = ()
    workspaces: tuple[WorkspaceId, ...] = ()
    _organization_index: int = 0
    _workspace_index: int = 0

    def organization_id(self) -> OrganizationId:
        if self._organization_index >= len(self.organizations):
            raise DependencyUnavailable("No synthetic organization identifier configured")
        result = self.organizations[self._organization_index]
        self._organization_index += 1
        return result

    def workspace_id(self) -> WorkspaceId:
        if self._workspace_index >= len(self.workspaces):
            raise DependencyUnavailable("No synthetic workspace identifier configured")
        result = self.workspaces[self._workspace_index]
        self._workspace_index += 1
        return result


def require_scope(scope: OrganizationScope) -> None:
    if not isinstance(scope, OrganizationScope):
        raise ScopeMismatch("An explicit organization scope is mandatory")
