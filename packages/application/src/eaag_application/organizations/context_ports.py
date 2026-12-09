"""Organization-owned scoped membership and eligibility facts for context acquisition."""

from dataclasses import dataclass

from eaag_domain.organizations import OrganizationMembership, WorkspaceMembership

from eaag_application.organizations.eligibility import ScopeEligibility


@dataclass(frozen=True)
class MembershipFacts:
    eligibility: ScopeEligibility
    organization: OrganizationMembership
    workspace: WorkspaceMembership | None
