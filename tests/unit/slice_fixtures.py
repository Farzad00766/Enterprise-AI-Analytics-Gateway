"""Explicit synthetic facts. Positive tests still execute every required security port."""

from datetime import UTC, datetime

from eaag_application.organizations import CreateOrganization, CreateWorkspace
from eaag_application.organizations.ports import (
    Decision,
    MembershipFact,
    OrganizationScope,
    PlatformScope,
    PrincipalFact,
)
from eaag_control_plane.isolated import compose_isolated
from eaag_domain.organizations import (
    AdministratorFact,
    Organization,
    OrganizationSettings,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
)
from eaag_domain.values import (
    BusinessTimezone,
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    WorkspaceId,
)

AT = datetime(2026, 1, 1, tzinfo=UTC)
ORG_A = OrganizationId("org-a")
ORG_B = OrganizationId("org-b")
WS_A = WorkspaceId("ws-a")
WS_B = WorkspaceId("ws-b")
ALICE = PrincipalReference("user-a", PrincipalType.HUMAN_USER)
BOB = PrincipalReference("user-b", PrincipalType.HUMAN_USER)
SETTINGS = OrganizationSettings(BusinessTimezone("UTC"), "en")
NAME = ResourceName("Same synthetic enterprise")


def organization(organization_id=ORG_A, owner=ALICE):
    return Organization.create(organization_id, NAME, owner, SETTINGS, AT)


def isolated():
    return compose_isolated(
        mode="isolated-test", at=AT, organization_ids=(ORG_A, ORG_B), workspace_ids=(WS_A, WS_B)
    )


def prepare_organization(composition, organization_id=ORG_A, owner=ALICE, actor=ALICE):
    for principal in (actor, owner):
        composition.principals.facts[principal] = PrincipalFact(principal, True)
    composition.policy.decisions[(actor, "organization.create", PlatformScope())] = Decision(
        "allow"
    )
    composition.memberships.administrators[organization_id] = AdministratorFact(
        organization_id, owner, True
    )
    composition.policy.organization_approvals.add(organization(organization_id, owner))
    composition.audit.available = True


def create_organization(composition, organization_id=ORG_A, owner=ALICE, actor=ALICE):
    prepare_organization(composition, organization_id, owner, actor)
    return composition.service.create_organization(
        actor, PlatformScope(), CreateOrganization(NAME, owner, SETTINGS)
    )


def prepare_workspace(composition, org, workspace_id=WS_A, owner=ALICE, actor=ALICE, settings=None):
    settings = settings or WorkspaceSettings()
    for principal in (actor, owner):
        composition.principals.facts[principal] = PrincipalFact(principal, True)
        composition.memberships.facts[(org.organization_id, principal)] = MembershipFact(
            org.organization_id, principal, True
        )
    scope = OrganizationScope(org.organization_id)
    composition.policy.decisions[(actor, "workspace.create", scope)] = Decision("allow")
    composition.policy.workspace_approvals.add(
        WorkspacePolicyCompatibility(org.organization_id, workspace_id, org.version, settings, True)
    )
    return CreateWorkspace(org.organization_id, ResourceName("Analytics"), owner, settings)
