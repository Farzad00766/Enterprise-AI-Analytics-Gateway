"""Closed FP005 management decisions from current owning-port facts.

No membership store, role assembler or administrator provisioning lives here.
Candidate permission construction remains Governance's existing assemble_candidates.
"""

from eaag_application.policy.ports import ManagementFacts
from eaag_domain.governance import permission
from eaag_domain.organizations import (
    Organization,
    OrganizationSettings,
    OrganizationStatus,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
)
from eaag_domain.policy import Effect, Evaluation
from eaag_domain.values import WorkspaceId


def evaluate_organization_settings(
    organization: Organization, settings: OrganizationSettings,
) -> Evaluation:
    allowed = (
        isinstance(organization, Organization) and isinstance(settings, OrganizationSettings)
        and organization.status is OrganizationStatus.ACTIVE
    )
    return Evaluation(
        Effect.ALLOW if allowed else Effect.DENY,
        "isolated-scoped-permit" if allowed else "no-scoped-permit",
    )


def evaluate_workspace_settings(
    organization: Organization, workspace_id: WorkspaceId, settings: WorkspaceSettings,
) -> WorkspacePolicyCompatibility:
    valid = (
        isinstance(organization, Organization) and isinstance(workspace_id, WorkspaceId)
        and isinstance(settings, WorkspaceSettings)
        and organization.status is OrganizationStatus.ACTIVE
    )
    return WorkspacePolicyCompatibility(
        organization.organization_id, workspace_id, organization.version, settings, valid,
    )


def evaluate_management(facts, action, now, recovery=False):
    if type(facts) is not ManagementFacts:
        return Evaluation(Effect.DENY, "authorization-input-unavailable")
    try:
        permission(action, facts.scope)
        candidate, identity = facts.candidates, facts.identity
        auth = identity.authentication
        valid = (
            candidate.principal == identity.principal
            and candidate.scope == facts.scope
            and candidate.evaluated_at == now
            and candidate.status == "candidate-only-not-policy-allow"
            and action in candidate.permissions
            and identity.principal.principal_id == auth.subject
            and auth.issuer == "eaag-local-isolated"
            and auth.authenticated_at <= now < auth.expires_at
        )
        if facts.scope.kind != "platform":
            valid = valid and facts.memberships_active
            if not (recovery and action.endswith((".read", ".list", ".reactivate"))):
                valid = valid and facts.organization_active and facts.workspace_active
        return Evaluation(
            Effect.ALLOW if valid else Effect.DENY,
            "isolated-scoped-permit" if valid else "no-scoped-permit",
        )
    except Exception:
        return Evaluation(Effect.DENY, "authorization-input-unavailable")
