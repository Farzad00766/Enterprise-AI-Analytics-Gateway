"""Current-state exact-scope RBAC candidates; security decisions remain independent."""

from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
    InvariantViolation,
    ScopeMismatch,
)
from eaag_domain.governance import Role, RoleAssignment, Scope, permission
from eaag_domain.organizations import MembershipStatus, OrganizationMembership, WorkspaceMembership
from eaag_domain.values import ConcurrencyVersion, PrincipalReference

from eaag_application.governance.candidates import assemble_candidates
from eaag_application.governance.ports import (
    Audit,
    Authority,
    CandidatePermissions,
    Clock,
    CoverageRoles,
    Eligibility,
    MutationDecision,
    Store,
    Transaction,
)


class AccessService:
    def disable_principal(self, principal: PrincipalReference) -> None:
        raise DependencyUnavailable(
            "Cross-context administrator-safe disablement is not coordinated"
        )

    def suspend_organization(self, scope: Scope) -> None:
        raise DependencyUnavailable(
            "Cross-context administrator-safe suspension is not coordinated"
        )

    def __init__(
        self, store: Store, facts: Eligibility, authority: Authority, audit: Audit, clock: Clock
    ) -> None:
        self.store, self.facts, self.authority, self.audit, self.clock = (
            store,
            facts,
            authority,
            audit,
            clock,
        )

    def _active(self, principal: PrincipalReference, scope: Scope) -> None:
        if (
            self.facts.principal_active(principal) is not True
            or self.facts.scope_active(scope) is not True
        ):
            raise AuthorizationDenied("Scoped identity unavailable")

    def _authorize(
        self,
        actor: PrincipalReference,
        action: str,
        scope: Scope,
        permissions: frozenset[str] = frozenset(),
    ) -> None:
        self._active(actor, scope)
        decision = self.authority.decide(actor, action, scope, permissions)
        if (
            not isinstance(decision, MutationDecision)
            or decision.allowed is not True
            or decision.obligations
            or not permissions <= decision.delegable
        ):
            raise AuthorizationDenied("Explicit current delegation authority required")

    def _audit(self, tx: Transaction, action: str, actor: PrincipalReference) -> None:
        if self.audit.stage(tx, action, actor) is not True:
            raise DependencyUnavailable("Mandatory audit intent unavailable")

    def _member(
        self, tx: Transaction, principal: PrincipalReference, scope: Scope
    ) -> tuple[int, ...]:
        self._active(principal, scope)
        if scope.kind == "platform":
            return ()
        organization = tx.memberships.organization(principal.principal_id)
        if organization is None or organization.status is not MembershipStatus.ACTIVE:
            raise AuthorizationDenied("Active organization membership required")
        versions: tuple[int, ...] = (organization.version.value,)
        if scope.workspace_id is not None:
            workspace = tx.memberships.workspace(scope.workspace_id, principal.principal_id)
            if workspace is None or workspace.status is not MembershipStatus.ACTIVE:
                raise AuthorizationDenied("Active workspace membership required")
            versions += (workspace.version.value,)
        return versions

    def _resolve(
        self,
        tx: Transaction,
        principal: PrincipalReference,
        scope: Scope,
        *,
        coverage_roles: CoverageRoles | None = None,
    ) -> CandidatePermissions:
        versions = self._member(tx, principal, scope)
        repository = coverage_roles if coverage_roles is not None else tx.roles
        assignments = []
        roles = []
        for assignment in repository.assignments(principal.principal_id):
            if (
                assignment.scope != scope
                or assignment.status != "active"
                or assignment.principal != principal
            ):
                continue
            role = repository.role(assignment.role_id)
            if role is None or role.scope != scope:
                raise AuthorizationDenied("Role reference unavailable")
            assignments.append(assignment)
            roles.append(role)
        return assemble_candidates(
            principal, scope, versions, tuple(assignments), tuple(roles), self.clock.now()
        )

    def resolve(
        self, actor: PrincipalReference, target: PrincipalReference, scope: Scope
    ) -> CandidatePermissions:
        self._authorize(actor, "rbac.resolve", scope)
        with self.store.begin(scope) as tx:
            return self._resolve(tx, target, scope)

    def _continuity(self, tx: Transaction, scope: Scope) -> None:
        required = tx.required_coverage()
        if not required:
            return
        # Enrollment and storage support organization coverage only. The mutation scope
        # still governs _authorize and writes; this read view never grants workspace access.
        if scope.organization_id is None:
            raise InvariantViolation("Organization coverage requires an organization")
        coverage_scope = Scope("organization", scope.organization_id)
        repository = tx.organization_coverage_roles
        for assignment in repository.assignments():
            if assignment.status != "active" or assignment.scope != coverage_scope:
                continue
            try:
                resolved = self._resolve(
                    tx, assignment.principal, coverage_scope, coverage_roles=repository
                )
            except AuthorizationDenied:
                continue
            if required <= resolved.permissions:
                return
        raise InvariantViolation("Last effective administrative coverage cannot be removed")

    def enroll_continuity(
        self, actor: PrincipalReference, scope: Scope, required: frozenset[str]
    ) -> None:
        self._authorize(actor, "administration.enroll", scope, required)
        if scope.kind != "organization" or not required:
            raise AuthorizationDenied("Only explicit organization coverage is supported")
        for item in required:
            permission(item, scope)
        with self.store.begin(scope) as tx:
            tx.enroll_coverage(required)
            self._continuity(tx, scope)
            self._audit(tx, "administration.enroll", actor)
            tx.commit_isolated()

    def add_organization(
        self, actor: PrincipalReference, scope: Scope, target: PrincipalReference
    ) -> None:
        self._authorize(actor, "membership.add", scope)
        if scope.kind != "organization":
            raise ScopeMismatch("Organization scope required")
        self._active(target, scope)
        assert scope.organization_id is not None
        with self.store.begin(scope) as tx:
            tx.memberships.add_organization(
                OrganizationMembership(
                    scope.organization_id,
                    target.principal_id,
                    MembershipStatus.ACTIVE,
                    ConcurrencyVersion(1),
                )
            )
            self._audit(tx, "membership.add", actor)
            tx.commit_isolated()

    def add_workspace(
        self, actor: PrincipalReference, scope: Scope, target: PrincipalReference
    ) -> None:
        self._authorize(actor, "membership.add", scope)
        if scope.kind != "workspace":
            raise ScopeMismatch("Workspace scope required")
        self._active(target, scope)
        assert scope.organization_id is not None and scope.workspace_id is not None
        with self.store.begin(scope) as tx:
            organization = tx.memberships.organization(target.principal_id)
            if organization is None or organization.status is not MembershipStatus.ACTIVE:
                raise AuthorizationDenied("Organization membership required")
            tx.memberships.add_workspace(
                WorkspaceMembership(
                    scope.organization_id,
                    scope.workspace_id,
                    target.principal_id,
                    MembershipStatus.ACTIVE,
                    ConcurrencyVersion(1),
                )
            )
            self._audit(tx, "membership.add", actor)
            tx.commit_isolated()

    def revoke_membership(
        self, actor: PrincipalReference, scope: Scope, target: str, expected: ConcurrencyVersion
    ) -> None:
        self._authorize(actor, "membership.revoke", scope)
        with self.store.begin(scope) as tx:
            if scope.workspace_id is None:
                value = tx.memberships.organization(target)
                if value is None:
                    raise AuthorizationDenied("Membership unavailable")
                tx.memberships.save_organization(value.revoke(expected), expected)
            else:
                work = tx.memberships.workspace(scope.workspace_id, target)
                if work is None:
                    raise AuthorizationDenied("Membership unavailable")
                tx.memberships.save_workspace(work.revoke(expected), expected)
            self._continuity(tx, scope)
            self._audit(tx, "membership.revoke", actor)
            tx.commit_isolated()

    def create_role(self, actor: PrincipalReference, scope: Scope, role: Role) -> None:
        if role.scope != scope:
            raise ScopeMismatch("Role scope mismatch")
        self._authorize(actor, "role.create", scope, frozenset(role.permissions))
        with self.store.begin(scope) as tx:
            tx.roles.add_role(role)
            self._audit(tx, "role.create", actor)
            tx.commit_isolated()

    def change_role(
        self,
        actor: PrincipalReference,
        scope: Scope,
        role_id: str,
        permissions: tuple[str, ...],
        expected: ConcurrencyVersion,
    ) -> None:
        self._authorize(actor, "role.change", scope, frozenset(permissions))
        with self.store.begin(scope) as tx:
            value = tx.roles.role(role_id)
            if value is None:
                raise AuthorizationDenied("Role unavailable")
            tx.roles.save_role(value.change(permissions, expected), expected)
            self._continuity(tx, scope)
            self._audit(tx, "role.change", actor)
            tx.commit_isolated()

    def assign(self, actor: PrincipalReference, scope: Scope, assignment: RoleAssignment) -> None:
        if assignment.scope != scope:
            raise ScopeMismatch("Assignment scope mismatch")
        with self.store.begin(scope) as tx:
            role = tx.roles.role(assignment.role_id)
            if role is None or role.scope != scope:
                raise AuthorizationDenied("Role unavailable")
            self._authorize(actor, "role.assign", scope, frozenset(role.permissions))
            self._member(tx, assignment.principal, scope)
            tx.roles.add_assignment(assignment)
            self._audit(tx, "role.assign", actor)
            tx.commit_isolated()

    def revoke_assignment(
        self,
        actor: PrincipalReference,
        scope: Scope,
        assignment_id: str,
        expected: ConcurrencyVersion,
    ) -> None:
        with self.store.begin(scope) as tx:
            value = tx.roles.assignment(assignment_id)
            if value is None:
                raise AuthorizationDenied("Assignment unavailable")
            role = tx.roles.role(value.role_id)
            if role is None:
                raise AuthorizationDenied("Role unavailable")
            self._authorize(actor, "role.revoke", scope, frozenset(role.permissions))
            tx.roles.save_assignment(value.revoke(expected), expected)
            self._continuity(tx, scope)
            self._audit(tx, "role.revoke", actor)
            tx.commit_isolated()
