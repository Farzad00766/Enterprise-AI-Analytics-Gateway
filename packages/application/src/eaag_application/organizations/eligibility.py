"""Organization-owned current scope facts, not caller assertions or cached authority."""

from dataclasses import dataclass
from typing import Protocol

from eaag_domain.values import ConcurrencyVersion, OrganizationId, WorkspaceId


@dataclass(frozen=True)
class ScopeEligibility:
    organization_id: OrganizationId
    workspace_id: WorkspaceId | None
    organization_version: ConcurrencyVersion
    workspace_version: ConcurrencyVersion | None
    active: bool


class ScopeEligibilityReader(Protocol):
    def scope_eligibility(
        self, organization_id: OrganizationId, workspace_id: WorkspaceId | None = None
    ) -> ScopeEligibility | None: ...
