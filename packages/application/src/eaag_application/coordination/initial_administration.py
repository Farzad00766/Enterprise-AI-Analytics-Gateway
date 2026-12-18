"""FP005-SEC01 explicit cross-context initial-administrator coordination.

The operator chooses the subject; the existing platform grant remains unchanged.
Participants share an owning transaction and cannot independently commit effects.
No HTTP endpoint, username convention, automatic workspace inheritance or FP006
administration is introduced here.
"""

from dataclasses import dataclass
from typing import Protocol

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, ScopeMismatch
from eaag_domain.governance import Scope
from eaag_domain.organizations import Organization, Workspace
from eaag_domain.values import PrincipalReference

from eaag_application.identity.ports import OperatorAuthorization


@dataclass(frozen=True)
class InitialAdministration:
    """Explicit subject/scope binding, never a self-authenticating permission."""

    principal: PrincipalReference
    organization_scope: Scope
    workspace_scope: Scope

    def __post_init__(self):
        if not isinstance(self.principal, PrincipalReference):
            raise AuthorizationDenied("Explicit initial administrator required")
        if (
            self.organization_scope.kind != "organization"
            or self.workspace_scope.kind != "workspace"
            or self.organization_scope.organization_id != self.workspace_scope.organization_id
        ):
            raise ScopeMismatch("Explicit matching initial organization/workspace scopes required")


class InitialAdministrationParticipant(Protocol):
    """Owning Governance/Organization/Identity participants on the outer transaction."""

    def require_active_principal(self, principal: PrincipalReference) -> None: ...
    def require_create_authority(self, actor: PrincipalReference) -> None: ...
    def stage_initial_administration(
        self, actor: PrincipalReference, administration: InitialAdministration
    ) -> None: ...
    def require_initial_policy(self, administration: InitialAdministration) -> None: ...
    def stage_initial_audit(
        self, actor: PrincipalReference, administration: InitialAdministration
    ) -> bool: ...


class InitialAdministrationCoordinator:
    """Stage only; the business UnitOfWork retains the sole commit/rollback owner."""

    def __init__(self, operator: OperatorAuthorization):
        self.operator = operator

    def stage(
        self, tx: InitialAdministrationParticipant, actor: PrincipalReference,
        organization: Organization, workspace: Workspace, administrator: PrincipalReference,
    ) -> InitialAdministration:
        if (
            workspace.organization_id != organization.organization_id
            or organization.owner != administrator or workspace.owner != administrator
        ):
            raise ScopeMismatch("Explicit initial administrator must match aggregate ownership")
        if self.operator.permit(
            "organization.initial-administration", administrator.principal_id,
        ) is not True:
            raise AuthorizationDenied("Explicit local operator authorization required")
        tx.require_active_principal(actor)
        tx.require_active_principal(administrator)
        tx.require_create_authority(actor)
        administration = InitialAdministration(
            administrator, Scope("organization", organization.organization_id),
            Scope("workspace", organization.organization_id, workspace.workspace_id),
        )
        tx.stage_initial_administration(actor, administration)
        tx.require_initial_policy(administration)
        if tx.stage_initial_audit(actor, administration) is not True:
            raise DependencyUnavailable("Mandatory initial administration Audit unavailable")
        return administration
