"""Owned narrow PostgreSQL projections, bound to the coordinator's physical transaction."""

from eaag_application.identity.eligibility import PrincipalEligibility
from eaag_application.organizations.eligibility import ScopeEligibility
from eaag_domain.identity import AccountStatus
from eaag_domain.values import ConcurrencyVersion, OrganizationId, PrincipalReference, WorkspaceId
from sqlalchemy import Connection, text


class EligibilityReader:
    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    def principal_eligibility(self, principal: PrincipalReference) -> PrincipalEligibility | None:
        row = (
            self.connection.execute(
                text("SELECT * FROM identity.principal_eligibility(:id)"),
                {"id": principal.principal_id},
            )
            .mappings()
            .one_or_none()
        )
        if row is None or row["principal_type"] != principal.principal_type.value:
            return None
        return PrincipalEligibility(
            principal, AccountStatus(row["status"]), ConcurrencyVersion(row["version"])
        )

    def scope_eligibility(
        self, organization_id: OrganizationId, workspace_id: WorkspaceId | None = None
    ) -> ScopeEligibility | None:
        row = (
            self.connection.execute(
                text("SELECT * FROM organization.scope_eligibility(:org,:ws)"),
                {"org": organization_id.value, "ws": workspace_id.value if workspace_id else None},
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        return ScopeEligibility(
            organization_id,
            workspace_id,
            ConcurrencyVersion(row["organization_version"]),
            ConcurrencyVersion(row["workspace_version"]) if workspace_id else None,
            row["organization_status"] == "active"
            and (workspace_id is None or row["workspace_status"] == "active"),
        )
