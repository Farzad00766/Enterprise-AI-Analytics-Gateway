"""Organization-owned scoped facts, guarded in SQL by current session/membership."""

from eaag_application.organizations.context_ports import MembershipFacts
from eaag_application.organizations.eligibility import ScopeEligibility
from eaag_domain.errors import AuthorizationDenied
from eaag_domain.governance import Scope
from eaag_domain.organizations import MembershipStatus, OrganizationMembership, WorkspaceMembership
from eaag_domain.values import ConcurrencyVersion, OrganizationId, WorkspaceId
from sqlalchemy import Connection, text


def membership_projection(
    connection: Connection, parameters: dict[str, object], scope: Scope
) -> MembershipFacts:
    row = (
        connection.execute(
            text("SELECT * FROM organization.context_membership(:digest,:org,:ws)"), parameters
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise AuthorizationDenied("Scoped context unavailable")
    org = OrganizationId(row["organization_id"])
    ws = WorkspaceId(row["workspace_id"]) if row["workspace_id"] else None
    if org != scope.organization_id or ws != scope.workspace_id:
        raise AuthorizationDenied("Scoped context unavailable")
    return MembershipFacts(
        ScopeEligibility(
            org,
            ws,
            ConcurrencyVersion(row["organization_version"]),
            ConcurrencyVersion(row["workspace_version"]) if ws else None,
            True,
        ),
        OrganizationMembership(
            org,
            row["principal_id"],
            MembershipStatus.ACTIVE,
            ConcurrencyVersion(row["organization_membership_version"]),
        ),
        WorkspaceMembership(
            org,
            ws,
            row["principal_id"],
            MembershipStatus.ACTIVE,
            ConcurrencyVersion(row["workspace_membership_version"]),
        )
        if ws
        else None,
    )
