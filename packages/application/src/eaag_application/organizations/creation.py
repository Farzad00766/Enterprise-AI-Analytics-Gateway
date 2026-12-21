"""Isolated create orchestration only. No protected transport or production adapters."""

from collections.abc import Callable
from dataclasses import dataclass

from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
    DomainError,
    MissingReference,
    ScopeMismatch,
)
from eaag_domain.organizations import (
    MAX_WORKSPACE_DEPTH,
    AdministratorFact,
    Organization,
    OrganizationSettings,
    Workspace,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
    require_administrator_continuity,
    require_new_workspace_parent,
)
from eaag_domain.values import OrganizationId, PrincipalReference, ResourceName, WorkspaceId

from eaag_application.organizations.ports import (
    AuditIntent,
    Authorization,
    Clock,
    Decision,
    IdentifierGenerator,
    MembershipFact,
    MembershipLookup,
    OrganizationScope,
    PlatformScope,
    PrincipalFact,
    PrincipalLookup,
    UnitOfWorkFactory,
)


def required[T](operation: Callable[[], T]) -> T:
    """Unexpected boundary failures become unavailable, never permission to proceed."""
    try:
        return operation()
    except DomainError:
        raise
    except Exception as exc:
        raise DependencyUnavailable("A required isolated port failed") from exc


@dataclass(frozen=True, slots=True)
class CreateOrganization:
    name: ResourceName
    owner: PrincipalReference
    settings: OrganizationSettings


@dataclass(frozen=True, slots=True)
class CreateWorkspace:
    organization_id: OrganizationId
    name: ResourceName
    owner: PrincipalReference
    settings: WorkspaceSettings
    parent_workspace_id: WorkspaceId | None = None


class CreationService:
    def __init__(
        self,
        principals: PrincipalLookup,
        memberships: MembershipLookup,
        policy: Authorization,
        units: UnitOfWorkFactory,
        clock: Clock,
        identifiers: IdentifierGenerator,
    ) -> None:
        self._principals = principals
        self._memberships = memberships
        self._policy = policy
        self._units = units
        self._clock = clock
        self._identifiers = identifiers

    def _active_principal(self, principal: PrincipalReference) -> None:
        fact = required(lambda: self._principals.find(principal))
        if (
            not isinstance(fact, PrincipalFact)
            or fact.principal != principal
            or fact.active is not True
        ):
            raise AuthorizationDenied("Active principal is unavailable")

    def _authorize(
        self, actor: PrincipalReference, action: str, scope: PlatformScope | OrganizationScope
    ) -> None:
        self._active_principal(actor)
        decision = required(lambda: self._policy.decide(actor, action, scope))
        if not isinstance(decision, Decision):
            raise DependencyUnavailable("Policy port returned an invalid decision")
        # This slice implements no mandatory obligation handlers. Unknown obligations deny.
        if decision.effect != "allow" or decision.mandatory_obligations:
            raise AuthorizationDenied("Explicit enforceable authorization is required")

    def _membership(self, scope: OrganizationScope, principal: PrincipalReference) -> None:
        fact = required(lambda: self._memberships.find(scope.organization_id, principal))
        if (
            not isinstance(fact, MembershipFact)
            or fact.active is not True
            or fact.principal != principal
        ):
            raise AuthorizationDenied("Active membership is unavailable")
        if fact.organization_id != scope.organization_id:
            raise ScopeMismatch("Membership scope does not match")

    def create_organization(
        self, actor: PrincipalReference, scope: PlatformScope, command: CreateOrganization
    ) -> Organization:
        return self._create_organization(actor, scope, command, with_default=False)[0]

    def create_organization_with_default(
        self, actor: PrincipalReference, scope: PlatformScope, command: CreateOrganization
    ) -> tuple[Organization, Workspace]:
        """FP005 atomic create; authority/admin facts remain mandatory owning ports.

        This entrypoint does not itself mint memberships or roles. The explicit
        SEC-01 coordinator must supply authoritative initial administrator
        participation before this use case can be exposed through HTTP.
        """
        organization, workspace = self._create_organization(
            actor, scope, command, with_default=True,
        )
        if workspace is None:
            raise DependencyUnavailable("Default Workspace participation missing")
        return organization, workspace

    def _create_organization(
        self, actor: PrincipalReference, scope: PlatformScope, command: CreateOrganization,
        *, with_default: bool,
    ) -> tuple[Organization, Workspace | None]:
        if not isinstance(scope, PlatformScope):
            raise ScopeMismatch("Explicit platform scope is required")
        self._authorize(actor, "organization.create", scope)
        self._active_principal(command.owner)
        organization_id = required(self._identifiers.organization_id)
        admin = required(lambda: self._memberships.initial_administrator(organization_id))
        if not isinstance(admin, AdministratorFact):
            raise AuthorizationDenied("Initial administrator fact is required")
        require_administrator_continuity(organization_id, (admin,))
        self._active_principal(admin.principal)
        organization = Organization.create(
            organization_id,
            command.name,
            command.owner,
            command.settings,
            required(self._clock.now),
        )
        if (
            required(lambda: self._policy.organization_settings_compatible(organization))
            is not True
        ):
            raise AuthorizationDenied("Organization settings compatibility is not established")
        with required(lambda: self._units.begin(OrganizationScope(organization_id))) as unit:
            unit.organizations.add(organization)
            unit.register_initial_administrator(admin)
            workspace = None
            if with_default:
                # This is aggregate creation, not an implicit authorization grant.
                # Preserve the accepted generator/global repository identity model.
                # "Default Workspace" is a name, not a reused global workspace ID.
                workspace_id = required(self._identifiers.workspace_id)
                settings = WorkspaceSettings()
                compatibility = required(
                    lambda: self._policy.workspace_compatibility(
                        organization, workspace_id, settings,
                    )
                )
                if not isinstance(compatibility, WorkspacePolicyCompatibility):
                    raise DependencyUnavailable("Invalid Default Workspace compatibility")
                workspace = Workspace.create(
                    workspace_id, organization, ResourceName("Default Workspace"),
                    command.owner, settings, organization.created_at, compatibility,
                )
                unit.workspaces.add(workspace)
                unit.register_audit_intent(AuditIntent(
                    actor, organization_id, "workspace.create", workspace_id.value,
                ))
            unit.register_audit_intent(
                AuditIntent(actor, organization_id, "organization.create", organization_id.value)
            )
            required(unit.commit)
        return organization, workspace

    def create_workspace(
        self, actor: PrincipalReference, scope: OrganizationScope, command: CreateWorkspace
    ) -> Workspace:
        if (
            not isinstance(scope, OrganizationScope)
            or command.organization_id != scope.organization_id
        ):
            raise ScopeMismatch("Workspace request scope does not match")
        self._authorize(actor, "workspace.create", scope)
        self._active_principal(command.owner)
        self._membership(scope, actor)
        self._membership(scope, command.owner)
        with required(lambda: self._units.begin(scope)) as unit:
            organization = unit.organizations.get()
            if organization is None:
                raise MissingReference("Owning resource is unavailable")
            workspace_id = required(self._identifiers.workspace_id)
            parent_id = command.parent_workspace_id
            if parent_id is not None:
                catalog = {}
                cursor = parent_id
                while cursor is not None:
                    if not isinstance(cursor, WorkspaceId) or cursor in catalog:
                        raise MissingReference("Parent workspace is unavailable")
                    parent = required(lambda cursor=cursor: unit.workspaces.get(cursor))
                    if (
                        not isinstance(parent, Workspace)
                        or parent.organization_id != scope.organization_id
                    ):
                        raise MissingReference("Parent workspace is unavailable")
                    catalog[cursor] = parent
                    if len(catalog) > MAX_WORKSPACE_DEPTH:
                        raise MissingReference("Parent workspace is unavailable")
                    cursor = parent.parent_workspace_id
                require_new_workspace_parent(
                    organization, workspace_id, parent_id, catalog,
                )
            compatibility = required(
                lambda: self._policy.workspace_compatibility(
                    organization, workspace_id, command.settings
                )
            )
            if not isinstance(compatibility, WorkspacePolicyCompatibility):
                raise DependencyUnavailable("Policy port returned an invalid compatibility fact")
            workspace = Workspace.create(
                workspace_id,
                organization,
                command.name,
                command.owner,
                command.settings,
                required(self._clock.now),
                compatibility,
                parent_workspace_id=parent_id,
            )
            unit.workspaces.add(workspace)
            unit.register_audit_intent(
                AuditIntent(actor, scope.organization_id, "workspace.create", workspace_id.value)
            )
            required(unit.commit)
        return workspace
