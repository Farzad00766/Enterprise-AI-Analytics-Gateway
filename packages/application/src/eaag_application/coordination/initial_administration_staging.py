"""Bind existing SEC-01 coordinator to staged resource and grant facts.

No new Policy engine, Identity session, Audit implementation or commit owner.
Concrete SQL-backed actor authority and mandatory canonical Audit are required
owning ports supplied by the future same-root S04/S05 composition. This module
has no runtime factory and cannot turn a staged grant into a committed grant.
"""

from collections.abc import Callable
from datetime import datetime
from typing import Protocol

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvariantViolation
from eaag_domain.governance import Role, RoleAssignment, Scope
from eaag_domain.identity import AuthenticatedIdentity
from eaag_domain.organizations import (
    MembershipStatus,
    Organization,
    OrganizationMembership,
    OrganizationSettings,
    Workspace,
    WorkspaceMembership,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
)
from eaag_domain.policy import Effect, Evaluation
from eaag_domain.values import ConcurrencyVersion, PrincipalReference, PrincipalType, WorkspaceId

from eaag_application.coordination.initial_administration import (
    InitialAdministration,
    InitialAdministrationCoordinator,
)
from eaag_application.governance import CandidatePermissions, assemble_candidates
from eaag_application.identity.eligibility import PrincipalEligibility
from eaag_application.identity.ports import Clock, OperatorAuthorization
from eaag_application.policy.ports import ManagementFacts

_ORG_PERMISSIONS = frozenset({
    "organization.list", "organization.read", "organization.update", "organization.suspend",
    "organization.reactivate", "workspace.create", "workspace.list",
})
_WS_PERMISSIONS = frozenset({
    "workspace.read", "workspace.update", "workspace.suspend", "workspace.reactivate",
})


class InitialGrantStorage(Protocol):
    def perform[T](self, operation: Callable[[], T]) -> T: ...
    def principal_eligibility(
        self, principal: PrincipalReference,
    ) -> PrincipalEligibility | None: ...
    def stage_new(
        self, organization: Organization, workspace: Workspace, administrator: PrincipalReference,
    ) -> tuple[
        OrganizationMembership, WorkspaceMembership, tuple[Role, ...], tuple[RoleAssignment, ...],
    ]: ...


class InitialActorAuthority(Protocol):
    """S04 owner: derive current actor/session/platform grant on the same root."""

    def platform_facts(self, now: datetime) -> ManagementFacts: ...


class InitialManagementPolicy(Protocol):
    """Existing management evaluator, including its initial-administration decision."""

    def evaluate_management(
        self, facts: ManagementFacts, action: str, now: datetime, recovery: bool = False,
    ) -> Evaluation: ...
    def evaluate_organization_settings(
        self, organization: Organization, settings: OrganizationSettings,
    ) -> Evaluation: ...
    def evaluate_workspace_settings(
        self, organization: Organization, workspace_id: WorkspaceId, settings: WorkspaceSettings,
    ) -> WorkspacePolicyCompatibility: ...
    def evaluate_initial_administration(
        self, actor_facts: ManagementFacts, organization_candidates: CandidatePermissions,
        workspace_candidates: CandidatePermissions, now: datetime,
    ) -> Evaluation: ...


class InitialCanonicalAudit(Protocol):
    """S05 owner: stage mandatory canonical events in the same root or deny."""

    def stage_initial_audit(
        self, actor: PrincipalReference, administration: InitialAdministration,
    ) -> bool: ...


class InitialAdministrationStager:
    """Use the approved application coordinator over a borrowed persistence participant.

    The outer transaction must own and bind all supplied ports. No booleans,
    client claims or isolated test Audit intents are acceptable runtime authority.
    """

    def __init__(
        self, storage: InitialGrantStorage, authority: InitialActorAuthority,
        policy: InitialManagementPolicy, audit: InitialCanonicalAudit,
        operator: OperatorAuthorization, clock: Clock,
    ) -> None:
        self._storage, self._authority, self._policy = storage, authority, policy
        self._audit, self._operator, self._clock = audit, operator, clock

    def stage(
        self, actor: PrincipalReference, organization: Organization, workspace: Workspace,
        administrator: PrincipalReference,
    ) -> InitialAdministration:
        def operation():
            participant = _InitialParticipant(
                self._storage, self._authority, self._policy, self._audit,
                organization, workspace, self._clock.now(),
            )
            return InitialAdministrationCoordinator(self._operator).stage(
                participant, actor, organization, workspace, administrator,
            )

        # Operator, Policy and Audit failures must latch the very same root even
        # when they occur outside SQL or the caller catches the domain error.
        return self._storage.perform(operation)


class _InitialParticipant:
    def __init__(self, storage, authority, policy, audit, organization, workspace, now):
        self.storage, self.authority, self.policy, self.audit = storage, authority, policy, audit
        self.organization, self.workspace, self.now = organization, workspace, now
        self.actor_facts = None
        self.staged = None
        self.policy_checked = False

    @staticmethod
    def _allow(decision):
        if (
            not isinstance(decision, Evaluation) or decision.effect is not Effect.ALLOW
            or decision.obligations
        ):
            raise AuthorizationDenied("Initial administration Policy denied")

    def require_active_principal(self, principal):
        if (
            not isinstance(principal, PrincipalReference)
            or principal.principal_type is not PrincipalType.HUMAN_USER
        ):
            raise AuthorizationDenied("Active human principal required")
        value = self.storage.principal_eligibility(principal)
        if (
            not isinstance(value, PrincipalEligibility) or value.principal != principal
            or not value.active
        ):
            raise AuthorizationDenied("Principal unavailable")

    def require_create_authority(self, actor):
        facts = self.authority.platform_facts(self.now)
        if (
            not isinstance(facts, ManagementFacts)
            or not isinstance(facts.identity, AuthenticatedIdentity)
            or not isinstance(facts.candidates, CandidatePermissions)
            or facts.identity.principal != actor
            or facts.scope != Scope("platform")
            or facts.candidates.scope != facts.scope or facts.candidates.principal != actor
            or facts.candidates.permissions != frozenset({"organization.create"})
        ):
            raise AuthorizationDenied("Explicit existing platform authority required")
        self._allow(self.policy.evaluate_management(facts, "organization.create", self.now))
        self.actor_facts = facts

    def stage_initial_administration(self, actor, administration):
        if self.actor_facts is None or self.actor_facts.identity.principal != actor:
            raise AuthorizationDenied("Current actor authority required")
        if self.staged is not None:
            raise InvariantViolation("Initial administration already staged")
        self._allow(self.policy.evaluate_organization_settings(
            self.organization, self.organization.settings,
        ))
        compatibility = self.policy.evaluate_workspace_settings(
            self.organization, self.workspace.workspace_id, self.workspace.settings,
        )
        if not isinstance(compatibility, WorkspacePolicyCompatibility):
            raise DependencyUnavailable("Workspace settings Policy fact unavailable")
        compatibility.require(
            self.organization, self.workspace.workspace_id, self.workspace.settings,
        )
        self.staged = self.storage.stage_new(
            self.organization, self.workspace, administration.principal,
        )

    def require_initial_policy(self, administration):
        if self.staged is None or self.actor_facts is None:
            raise DependencyUnavailable("Initial administration facts unavailable")
        org, ws, roles, assignments = self.staged
        principal, org_scope, ws_scope = (
            administration.principal, administration.organization_scope,
            administration.workspace_scope,
        )
        if (
            not isinstance(org, OrganizationMembership) or not isinstance(ws, WorkspaceMembership)
            or org.organization_id != org_scope.organization_id
            or ws.organization_id != org_scope.organization_id
            or ws.workspace_id != ws_scope.workspace_id
            or org.principal_id != principal.principal_id
            or ws.principal_id != principal.principal_id
            or org.status is not MembershipStatus.ACTIVE or ws.status is not MembershipStatus.ACTIVE
            or org.version != ConcurrencyVersion(1) or ws.version != ConcurrencyVersion(1)
            or not isinstance(roles, tuple) or not isinstance(assignments, tuple)
            or len(roles) != 2 or len(assignments) != 2
            or any(not isinstance(r, Role) for r in roles)
            or any(not isinstance(a, RoleAssignment) for a in assignments)
            or len({r.role_id for r in roles}) != 2
            or len({a.assignment_id for a in assignments}) != 2
            or {r.scope for r in roles} != {org_scope, ws_scope}
            or {a.scope for a in assignments} != {org_scope, ws_scope}
            or any(a.principal != principal or a.status != "active" for a in assignments)
            or any(r.version != ConcurrencyVersion(1) for r in roles)
            or any(a.version != ConcurrencyVersion(1) for a in assignments)
        ):
            raise AuthorizationDenied("Initial scoped facts unavailable")
        # Both sets are independently assembled; no organization-level workspace inheritance.
        org_candidates = assemble_candidates(
            principal, org_scope, (org.version.value,), assignments, roles, self.now,
        )
        ws_candidates = assemble_candidates(
            principal, ws_scope, (org.version.value, ws.version.value),
            assignments, roles, self.now,
        )
        if (
            org_candidates.permissions != _ORG_PERMISSIONS
            or ws_candidates.permissions != _WS_PERMISSIONS
        ):
            raise AuthorizationDenied("Initial permission set mismatch")
        self._allow(self.policy.evaluate_initial_administration(
            self.actor_facts, org_candidates, ws_candidates, self.now,
        ))
        self.policy_checked = True

    def stage_initial_audit(self, actor, administration):
        if not self.policy_checked or self.actor_facts.identity.principal != actor:
            raise AuthorizationDenied("Initial administration Policy required")
        return self.audit.stage_initial_audit(actor, administration)
