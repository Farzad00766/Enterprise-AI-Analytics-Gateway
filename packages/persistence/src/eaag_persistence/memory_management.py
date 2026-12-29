"""Controlled process-local Organization/Governance participant; no SQL or file state.

Identity and mandatory canonical Audit use the owning Identity transaction.
All business publication follows its successful synchronous commit under locks.
No application/HTTP consumer accesses ControlledStore representation.
"""

from copy import deepcopy
from dataclasses import dataclass, field, replace
from threading import RLock

from eaag_application.context.service import ContextResolver
from eaag_application.coordination.initial_administration import InitialAdministrationCoordinator
from eaag_application.governance.candidates import assemble_candidates
from eaag_application.organizations.creation import CreationService
from eaag_application.organizations.ports import (
    Decision,
    OrganizationScope,
    PlatformScope,
    PrincipalFact,
)
from eaag_application.policy.ports import ManagementFacts
from eaag_domain.audit import ActorResolution, AuditEvent, AuditResource, EventType, Outcome
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    MissingReference,
    ScopeMismatch,
)
from eaag_domain.governance import (
    AssignmentInheritanceScope,
    Role,
    RoleAssignment,
    Scope,
)
from eaag_domain.organizations import (
    MAX_WORKSPACE_DEPTH,
    AdministratorFact,
    MembershipStatus,
    OrganizationMembership,
    OrganizationStatus,
    Workspace,
    WorkspaceHierarchy,
    WorkspaceMembership,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
    WorkspaceStatus,
    effective_workspace_lifecycle_from_status,
    invalid_hierarchy,
    require_new_workspace_parent,
    resolve_workspace_hierarchy,
)
from eaag_domain.values import (
    ConcurrencyVersion,
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    WorkspaceId,
)
from eaag_persistence.iam_memory import MemoryIdentityManagementParticipant

ORG_PERMISSIONS = (
    "organization.list", "organization.read", "organization.update", "organization.suspend",
    "organization.reactivate", "workspace.create", "workspace.list",
)
WS_PERMISSIONS = ("workspace.read", "workspace.update", "workspace.suspend", "workspace.reactivate")
INITIAL_WORKSPACE_ADMIN_ROLE = ResourceName("Initial workspace administrator")


@dataclass
class ManagementState:
    organizations: dict = field(default_factory=dict)
    workspaces: dict = field(default_factory=dict)
    organization_members: dict = field(default_factory=dict)
    workspace_members: dict = field(default_factory=dict)
    roles: dict = field(default_factory=dict)
    assignments: list = field(default_factory=list)
    admissions: dict = field(default_factory=dict)


class MemoryManagementStore:
    def __init__(self, identity_service, evaluator, tokens, clock, operator, grant_reader,
                 *, platform_permission_reader=None):
        self.identity_service, self.evaluator = identity_service, evaluator
        self.tokens, self.clock, self.operator = tokens, clock, operator
        self.grant_reader = grant_reader
        # Optional trusted Governance projection, never request/config/UI authority.
        # The default preserves the accepted bootstrap role exactly.
        self.platform_permission_reader = platform_permission_reader
        self.state, self.lock = ManagementState(), RLock()
        self.approved_administrators = set()

    def approve_initial_administrator(self, principal):
        if self.operator.permit(
            "organization.initial-administration", principal.principal_id,
        ) is not True:
            raise AuthorizationDenied("Explicit operator approval required")
        # Owning Identity repository validates the subject; not a hardcoded name.
        with self.identity_service.store.begin() as tx:
            account = tx.principal(principal.principal_id)
            if account is None or account.reference != principal:
                raise AuthorizationDenied("Initial administrator unavailable")
            account.require_active(human=True)
        with self.lock:
            self.approved_administrators.add(principal)

    def begin(self, authentication):
        return MemoryManagementTransaction(self, authentication)

    def enroll_iam_management(self, operator_authentication, subject, scope):
        """Explicit local operator channel only; no HTTP/config/username bootstrap.

        A distinct live human operator enrolls a fixed management-only profile.
        No membership, data-content permission or arbitrary role definition is added.
        """
        from eaag_application.governance.iam_authority import iam_management_permissions
        from eaag_application.identity.management import IdentityManagement
        from eaag_domain.identity import AccountStatus

        if not isinstance(subject, PrincipalReference) or not isinstance(scope, Scope):
            raise AuthorizationDenied("Explicit management enrollment required")
        if self.operator.permit("identity.management.enroll", subject.principal_id) is not True:
            raise AuthorizationDenied("Explicit operator channel required")
        with IdentityManagement(self, self.identity_service).transaction(
            operator_authentication, "identity.management.enroll", scope,
        ) as tx:
            if tx.identity.principal == subject:
                raise AuthorizationDenied("Distinct live operator and subject required")
            principal = tx.idtx.principal(subject.principal_id)
            if principal is None or principal.reference != subject or principal.status is not AccountStatus.ACTIVE:
                raise AuthorizationDenied("Eligible management subject required")
            principal.require_active(human=True)
            if scope.kind != "platform":
                facts = tx._facts_for(subject, scope)
                if not (facts.memberships_active and facts.organization_active and facts.workspace_active):
                    raise AuthorizationDenied("Independent active scope membership required")
            permissions = iam_management_permissions(scope)
            role_id, assignment_id = self.tokens.identifier(), self.tokens.identifier()
            role = Role(role_id, ResourceName("P01 explicit management authority"),
                        scope, permissions, ConcurrencyVersion(1))
            tx.state.roles[(scope, role_id)] = role
            tx.state.assignments.append(RoleAssignment(
                assignment_id, subject, role_id, scope, ConcurrencyVersion(1),
            ))
            tx.iam_audit("identity.management.enroll", scope, subject.principal_id)
            tx.commit()
            return {"assignmentId": assignment_id, "scope": scope.kind, "outcome": "committed"}

    def admit_iam_subject(self, operator_authentication, actor, organization_id, subject):
        """Operator-bound single-use subject admission for one Organization.
        It grants no directory privilege, membership or role and is audited.
        """
        from eaag_domain.identity import AccountStatus
        from eaag_domain.organizations import OrganizationStatus
        if (
            not isinstance(actor, PrincipalReference) or not isinstance(subject, PrincipalReference)
            or actor == subject or not isinstance(organization_id, OrganizationId)
            or self.operator.permit("identity.subject.admit", subject.principal_id) is not True
        ):
            raise AuthorizationDenied("Explicit operator subject admission required")
        with self.begin(operator_authentication) as tx:
            operator = tx.identity.principal
            if operator == actor or operator == subject:
                raise AuthorizationDenied("Distinct operator, actor and subject required")
            tx.require_active_principal(operator)
            tx.require_active_principal(actor)
            tx.require_active_principal(subject)
            org = tx.organization(Scope("organization", organization_id))
            if org is None or org.status is not OrganizationStatus.ACTIVE:
                raise AuthorizationDenied("Active organization required for admission")
            key = (actor.principal_id, organization_id.value, subject.principal_id)
            if key in tx.state.admissions:
                raise ConcurrencyConflict("IAM subject admission already exists")
            tx.state.admissions[key] = True
            tx.iam_audit("identity.subject.admit", Scope("organization", organization_id), subject.principal_id)
            tx.commit()
            return {"scope": {"type": "organization", "organizationId": organization_id.value},
                    "subjectId": subject.principal_id, "outcome": "committed"}


class MemoryManagementTransaction(MemoryIdentityManagementParticipant):
    def __init__(self, owner, authentication):
        self.owner, self.authentication = owner, authentication
        self.finished = False

    def __enter__(self):
        self.idtx = self.owner.identity_service.store.begin()
        self.idtx.__enter__()
        try:
            self.identity = self.owner.identity_service.authenticate_on(
                self.idtx, self.authentication,
            )
            self.now = self.owner.clock.now()
            self.owner.lock.acquire()
            try:
                self.state = deepcopy(self.owner.state)
            except BaseException:
                self.owner.lock.release()
                raise
        except BaseException:
            self.idtx.__exit__(None, None, None)
            raise
        self.event = None
        self.additional_events = []
        return self

    def __exit__(self, *error):
        self.owner.lock.release()
        self.idtx.__exit__(*error)

    def _active(self):
        if self.finished:
            raise DependencyUnavailable("Management transaction finished")

    def organization(self, scope):
        self._active()
        return self.state.organizations.get(scope.organization_id)

    def require_timezone_support(self, identifiers):
        self._active()  # Python ZoneInfo validation is performed by reference_data.

    def principal_candidates(self, scope, page):
        self._active()
        # Organization owns memberships; Identity is accessed through its public
        # transaction principal port, never ControlledStore representation.
        from eaag_domain.identity import AccountStatus

        lower = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
        search = page.search.translate(lower)
        candidates = []
        for (org, principal_id), membership in self.state.organization_members.items():
            if (
                org != scope.organization_id
                or membership.organization_id != org
                or membership.principal_id != principal_id
                or membership.status is not MembershipStatus.ACTIVE
            ):
                continue
            principal = self.idtx.principal(principal_id)
            if (
                principal is None or principal.status is not AccountStatus.ACTIVE
                or principal.reference.principal_id != principal_id
                or principal.reference.principal_type is not PrincipalType.HUMAN_USER
            ):
                continue
            name = principal.display_name.value
            if search not in principal_id.translate(lower) and search not in name.translate(lower):
                continue
            candidates.append({"principalId": principal_id, "displayName": name})
        candidates.sort(key=lambda item: item["principalId"])
        return tuple(candidates[page.offset:page.offset + page.limit]), len(candidates)

    def organization_status(self, organization_id):
        self._active()
        value = self.state.organizations.get(organization_id)
        return value.status if value is not None else None

    def workspace(self, scope):
        self._active()
        value = self.state.workspaces.get(scope.workspace_id)
        if value is not None and value.organization_id == scope.organization_id:
            return value
        return None

    def workspace_hierarchy(self, scope):
        self._active()
        if scope.kind != "workspace":
            return WorkspaceHierarchy()
        workspace = self.workspace(scope)
        if workspace is None:
            return invalid_hierarchy()
        return resolve_workspace_hierarchy(workspace, self.state.workspaces)

    def workspace_scope(self, workspace_id):
        self._active()
        value = self.state.workspaces.get(workspace_id)
        if value is None:
            raise MissingReference("Scoped resource unavailable")
        return Scope("workspace", value.organization_id, value.workspace_id)

    def facts(self, scope):
        return self._facts_for(self.identity.principal, scope)

    def _effective_active(self, organization, workspace, hierarchy=None):
        if organization is None or workspace is None:
            return False
        if hierarchy is None:
            hierarchy = resolve_workspace_hierarchy(workspace, self.state.workspaces)
        return effective_workspace_lifecycle_from_status(
            organization.status, workspace, hierarchy,
        ).active

    def _facts_for(self, principal, scope):
        self._active()
        now = self.now
        roles, assignments, versions = [], [], ()
        ancestor_ids = ()
        member = False
        org_active = ws_active = False
        if scope.kind == "platform":
            # An explicit owning Governance projection, never a username assertion.
            grant = self.owner.grant_reader(self.idtx)
            if grant is not None and grant.principal == principal and grant.status == "active":
                roles = [Role(
                    grant.role_id, ResourceName("Initial platform role"), scope,
                    tuple(self.owner.platform_permission_reader(self.idtx, principal))
                    if self.owner.platform_permission_reader is not None
                    else ("organization.create",), ConcurrencyVersion(1),
                )]
                assignments = [grant]
            # Explicitly enrolled Governance roles coexist with the immutable
            # historical bootstrap grant. Enrollment is never inferred from it.
            assignments += [a for a in self.state.assignments if a.scope == scope and a.principal == principal]
            roles += [r for (s, _), r in self.state.roles.items() if s == scope]
            member = org_active = ws_active = True
        else:
            org = self.organization(scope)
            org_active = org is not None and org.status is OrganizationStatus.ACTIVE
            membership = self.state.organization_members.get(
                (scope.organization_id, principal.principal_id),
            )
            member = membership is not None and membership.status is MembershipStatus.ACTIVE
            if member:
                versions = (membership.version.value,)
            ws_active = True
            if scope.kind == "workspace":
                ws = self.workspace(scope)
                hierarchy = self.workspace_hierarchy(scope)
                ws_active = self._effective_active(org, ws, hierarchy)
                if hierarchy.valid:
                    ancestor_ids = tuple(item.workspace_id for item in hierarchy.ancestors)
                membership = self.state.workspace_members.get(
                    (scope.workspace_id, principal.principal_id),
                )
                member = member and membership is not None and (
                    membership.organization_id == scope.organization_id
                    and membership.status is MembershipStatus.ACTIVE
                )
                if member:
                    versions += (membership.version.value,)
            assignments = [
                assignment for assignment in self.state.assignments
                if assignment.principal == principal
                and assignment.scope.organization_id == scope.organization_id
            ]
            roles = [
                role for (role_scope, _), role in self.state.roles.items()
                if role_scope.organization_id == scope.organization_id
            ]
        candidates = assemble_candidates(
            principal, scope, versions, tuple(assignments), tuple(roles), now,
            ancestor_workspace_ids=ancestor_ids if scope.kind == "workspace" else (),
        )
        return ManagementFacts(
            self.identity, scope, candidates, org_active, ws_active, member,
        )

    def decide(self, action, scope, *, recovery=False):
        from eaag_domain.policy import Effect, Evaluation

        facts = self.facts(scope)
        try:
            ContextResolver.require_management_projection(
                facts, self.now, action, recovery=recovery,
            )
        except AuthorizationDenied:
            return Evaluation(Effect.DENY, "no-scoped-permit")
        return self.owner.evaluator.evaluate_management(
            facts, action, self.now, recovery,
        )

    def visible_organizations(self):
        return tuple(v for v in self.state.organizations.values() if
                     self.decide("organization.read", Scope("organization", v.organization_id),
                                 recovery=True).effect.value == "allow")

    def visible_workspaces(self, scope):
        return tuple(v for v in self.state.workspaces.values() if
                     v.organization_id == scope.organization_id and
                     self.decide("workspace.read", Scope("workspace", v.organization_id,
                                 v.workspace_id), recovery=True).effect.value == "allow")

    def contexts(self):
        values = []
        if self.decide("organization.create", Scope("platform")).effect.value == "allow":
            values.append(Scope("platform"))
        for org in self.visible_organizations():
            scope = Scope("organization", org.organization_id)
            if org.status is OrganizationStatus.ACTIVE:
                values.append(scope)
            for ws in self.visible_workspaces(scope):
                if org.status is OrganizationStatus.ACTIVE and self._effective_active(org, ws):
                    values.append(Scope("workspace", org.organization_id, ws.workspace_id))
        return tuple(values)

    def organization_settings_compatible(self, organization, settings):
        decision = self.owner.evaluator.evaluate_organization_settings(organization, settings)
        return decision.effect.value == "allow" and not decision.obligations

    def workspace_compatibility(self, organization, workspace_id, settings):
        return self.owner.evaluator.evaluate_workspace_settings(
            organization, workspace_id, settings,
        )

    def create_workspace(
        self, scope, name, parent_workspace_id=None, initial_administrator=None,
    ):
        org = self.organization(scope)
        if org is None:
            raise MissingReference("Scoped resource unavailable")
        if initial_administrator is not None:
            if (
                not isinstance(initial_administrator, PrincipalReference)
                or initial_administrator.principal_type is not PrincipalType.HUMAN_USER
            ):
                raise AuthorizationDenied("Initial workspace administrator unavailable")
            account = self.idtx.principal(initial_administrator.principal_id)
            if account is None or account.reference != initial_administrator:
                raise AuthorizationDenied("Initial workspace administrator unavailable")
            account.require_active(human=True)
            membership = self.state.organization_members.get(
                (org.organization_id, initial_administrator.principal_id),
            )
            if (
                membership is None
                or membership.organization_id != org.organization_id
                or membership.principal_id != initial_administrator.principal_id
                or membership.status is not MembershipStatus.ACTIVE
            ):
                raise AuthorizationDenied("Initial workspace administrator unavailable")
            if initial_administrator not in self.owner.approved_administrators:
                raise AuthorizationDenied(
                    "Initial workspace administrator requires explicit operator approval",
                )
        settings, workspace_id = WorkspaceSettings(), WorkspaceId(self.owner.tokens.identifier())
        role_id = assignment_id = None
        if initial_administrator is not None:
            role_id = self.owner.tokens.identifier()
            assignment_id = self.owner.tokens.identifier()
            if (
                workspace_id in self.state.workspaces
                or len({workspace_id.value, role_id, assignment_id}) != 3
                or any(role.role_id == role_id for role in self.state.roles.values())
                or any(item.assignment_id == assignment_id for item in self.state.assignments)
            ):
                raise DependencyUnavailable("Generated initial workspace identifiers unavailable")
        if parent_workspace_id is not None:
            if not isinstance(parent_workspace_id, WorkspaceId):
                raise MissingReference("Scoped resource unavailable")
            catalog = {}
            cursor = parent_workspace_id
            while cursor is not None:
                if cursor in catalog or len(catalog) >= MAX_WORKSPACE_DEPTH:
                    raise MissingReference("Scoped resource unavailable")
                parent = self.state.workspaces.get(cursor)
                if parent is None or parent.organization_id != org.organization_id:
                    raise MissingReference("Scoped resource unavailable")
                catalog[cursor] = parent
                cursor = parent.parent_workspace_id
            require_new_workspace_parent(org, workspace_id, parent_workspace_id, catalog)
        workspace = Workspace.create(
            workspace_id, org, name, self.identity.principal, settings, self.now,
            WorkspacePolicyCompatibility(
                org.organization_id, workspace_id, org.version, settings, True,
            ),
            parent_workspace_id=parent_workspace_id,
        )
        self.state.workspaces[workspace_id] = replace(workspace, pending_events=())
        if initial_administrator is not None:
            ws_scope = Scope("workspace", org.organization_id, workspace_id)
            self.state.workspace_members[(workspace_id, initial_administrator.principal_id)] = (
                WorkspaceMembership(
                    org.organization_id,
                    workspace_id,
                    initial_administrator.principal_id,
                    MembershipStatus.ACTIVE,
                    ConcurrencyVersion(1),
                )
            )
            self.state.roles[(ws_scope, role_id)] = Role(
                role_id,
                INITIAL_WORKSPACE_ADMIN_ROLE,
                ws_scope,
                WS_PERMISSIONS,
                ConcurrencyVersion(1),
            )
            self.state.assignments.append(RoleAssignment(
                assignment_id,
                initial_administrator,
                role_id,
                ws_scope,
                ConcurrencyVersion(1),
                "active",
                AssignmentInheritanceScope.SELF,
            ))
            self.additional_events.append(AuditEvent(
                self.owner.tokens.identifier(),
                EventType.WORKSPACE_CHANGE,
                self.owner.clock.now(),
                Scope("organization", org.organization_id),
                "workspace.initial-administration",
                Outcome.SUCCEEDED,
                "controlled-management",
                self.request_id,
                self.request_id,
                "internal",
                ActorResolution.AUTHENTICATED,
                principal=self.identity.principal,
                resource=AuditResource(initial_administrator.principal_id, "principal"),
            ))
        # Without an explicit initial administrator no membership or role is granted.
        return workspace

    def save_organization(self, value, expected):
        self._active()
        current = self.state.organizations.get(value.organization_id)
        if current is None:
            raise MissingReference("Scoped resource unavailable")
        current.version.require(expected)
        if (
            value.version != expected.next() or value.owner != current.owner
            or value.created_at != current.created_at
        ):
            raise ConcurrencyConflict("Immutable metadata or revision mismatch")
        self.state.organizations[value.organization_id] = replace(value, pending_events=())

    def save_workspace(self, value, expected):
        self._active()
        current = self.state.workspaces.get(value.workspace_id)
        if current is None:
            raise MissingReference("Scoped resource unavailable")
        current.version.require(expected)
        if (
            value.organization_id != current.organization_id
            or value.parent_workspace_id != current.parent_workspace_id
            or value.owner != current.owner
            or value.created_at != current.created_at or value.version != expected.next()
        ):
            raise ScopeMismatch("Immutable workspace ownership, hierarchy or revision mismatch")
        self.state.workspaces[value.workspace_id] = replace(value, pending_events=())

    def audit(self, action, scope, resource_id):
        self._active()
        if self.event is not None:
            raise DependencyUnavailable("Only one bounded composite Audit event per mutation")
        # Workspace mutation uses canonical owning organization scope; resource
        # remains the actual workspace, never an arbitrary organization selector.
        audit_scope = Scope("platform") if scope.kind == "platform" else Scope(
            "organization", scope.organization_id,
        )
        self.event = AuditEvent(
            self.owner.tokens.identifier(),
            EventType.ORGANIZATION_CHANGE if action.startswith("organization.")
            else EventType.WORKSPACE_CHANGE,
            self.owner.clock.now(), audit_scope, action, Outcome.SUCCEEDED,
            "controlled-management", self.request_id, self.request_id, "internal",
            ActorResolution.AUTHENTICATED, principal=self.identity.principal,
            resource=AuditResource(resource_id, scope.kind),
        )
        return True

    @property
    def request_id(self):
        # Internal canonical correlation, never caller authority.
        if not hasattr(self, "_request_id"):
            self._request_id = self.owner.tokens.identifier()
        return self._request_id

    def commit(self):
        self._active()
        if self.event is None or self.idtx.stage_audit(self.event) is not True:
            raise DependencyUnavailable("Mandatory canonical Audit unavailable")
        for event in self.additional_events:
            if self.idtx.stage_audit(event) is not True:
                raise DependencyUnavailable("Mandatory canonical Audit unavailable")
        self.idtx.commit_isolated()
        self.owner.state = self.state
        self.finished = True

    def deny(self, action):
        """Platform security denial without a fabricated tenant or changed business state."""
        self._active()
        self.state = deepcopy(self.owner.state)
        self.additional_events = []
        from eaag_domain.audit.iam import IAM_ACTIONS, validate_iam_event
        iam = action in IAM_ACTIONS
        self.event = AuditEvent(
            self.owner.tokens.identifier(), EventType.AUTHORIZATION_DENIED,
            self.now, Scope("platform"), action, Outcome.DENIED,
            "iam-p01" if iam else "management-policy-denied", self.request_id, self.request_id, "internal",
            ActorResolution.AUTHENTICATED, principal=self.identity.principal,
        )
        if iam:
            validate_iam_event(self.event)
        self.commit()

    def require_active_principal(self, principal):
        value = self.idtx.principal(principal.principal_id)
        if value is None or value.reference != principal:
            raise AuthorizationDenied("Principal unavailable")
        value.require_active(human=True)

    def require_create_authority(self, actor):
        if actor != self.identity.principal or self.decide(
            "organization.create", Scope("platform"),
        ).effect.value != "allow":
            raise AuthorizationDenied("Explicit platform create authority required")

    def stage_initial_administration(self, actor, administration):
        if administration.principal not in self.owner.approved_administrators:
            raise AuthorizationDenied("Subject not explicitly operator-approved")
        org, ws = administration.organization_scope, administration.workspace_scope
        principal = administration.principal
        self.state.organization_members[(org.organization_id, principal.principal_id)] = OrganizationMembership(
            org.organization_id, principal.principal_id,
            MembershipStatus.ACTIVE, ConcurrencyVersion(1),
        )
        self.state.workspace_members[(ws.workspace_id, principal.principal_id)] = WorkspaceMembership(
            org.organization_id, ws.workspace_id, principal.principal_id,
            MembershipStatus.ACTIVE, ConcurrencyVersion(1),
        )
        for scope, permissions in ((org, ORG_PERMISSIONS), (ws, WS_PERMISSIONS)):
            role = Role(
                self.owner.tokens.identifier(), ResourceName("Explicit initial management"),
                scope, permissions, ConcurrencyVersion(1),
            )
            self.state.roles[(scope, role.role_id)] = role
            self.state.assignments.append(RoleAssignment(
                self.owner.tokens.identifier(), principal, role.role_id, scope,
                ConcurrencyVersion(1),
            ))

    def require_initial_policy(self, administration):
        org = self._facts_for(
            administration.principal, administration.organization_scope,
        ).candidates
        ws = self._facts_for(
            administration.principal, administration.workspace_scope,
        ).candidates
        result = self.owner.evaluator.evaluate_initial_administration(
            self.facts(Scope("platform")), org, ws, self.now,
        )
        if result.effect.value != "allow" or result.obligations:
            raise AuthorizationDenied("Staged initial management Policy denied")

    def stage_initial_audit(self, actor, administration):
        # Separate canonical facts, not a collapsed composite event that drops
        # Workspace creation or explicit membership/grant effects.
        self.initial_administration = administration
        for action, scope, resource_id in (
            ("workspace.create", administration.organization_scope,
             administration.workspace_scope.workspace_id.value),
            ("organization.initial-administration", administration.organization_scope,
             administration.principal.principal_id),
        ):
            self.additional_events.append(AuditEvent(
                self.owner.tokens.identifier(),
                EventType.WORKSPACE_CHANGE if action == "workspace.create"
                else EventType.ORGANIZATION_CHANGE,
                self.now, scope, action, Outcome.SUCCEEDED, "controlled-management",
                self.request_id, self.request_id, "internal",
                ActorResolution.AUTHENTICATED, principal=actor,
                resource=AuditResource(
                    resource_id, "workspace" if action == "workspace.create" else "principal",
                ),
            ))
        return True

    def create_with_default(self, command):
        """Borrow accepted CreationService; participant commit cannot commit storage."""
        tx, owner = self, self.owner
        org_id = OrganizationId(owner.tokens.identifier())
        ws_id = WorkspaceId(owner.tokens.identifier())

        class Principals:
            def find(self, principal):
                account = tx.idtx.principal(principal.principal_id)
                if account is None:
                    return None
                account.require_active(human=True)
                return PrincipalFact(account.reference, True)

        class Memberships:
            def initial_administrator(self, target):
                if target != org_id or command.owner not in owner.approved_administrators:
                    return None
                return AdministratorFact(target, command.owner, True)

        class Policy:
            def decide(self, actor, action, scope):
                if actor != tx.identity.principal or not isinstance(scope, PlatformScope):
                    return Decision()
                decision = tx.decide(action, Scope("platform"))
                return Decision(decision.effect.value, ())

            def organization_settings_compatible(self, organization):
                return organization.organization_id == org_id

            def workspace_compatibility(self, organization, workspace_id, settings):
                return WorkspacePolicyCompatibility(
                    org_id, ws_id, organization.version, settings,
                    organization.organization_id == org_id and workspace_id == ws_id
                    and settings == WorkspaceSettings(),
                )

        class Organizations:
            def add(self, organization):
                if organization.organization_id != org_id or org_id in tx.state.organizations:
                    raise ConcurrencyConflict("Organization identity collision")
                tx.state.organizations[org_id] = replace(organization, pending_events=())

        class Workspaces:
            def add(self, workspace):
                if (
                    workspace.organization_id != org_id or workspace.workspace_id != ws_id
                    or ws_id in tx.state.workspaces
                ):
                    raise ScopeMismatch("Workspace owner/identity mismatch")
                tx.state.workspaces[ws_id] = replace(workspace, pending_events=())

        class Unit:
            organizations, workspaces = Organizations(), Workspaces()
            intents = ()

            def __enter__(self):
                return self

            def __exit__(self, *error):
                return None

            def register_initial_administrator(self, fact):
                if fact.principal != command.owner or fact.organization_id != org_id:
                    raise AuthorizationDenied("Initial administrator mismatch")

            def register_audit_intent(self, intent):
                if intent.organization_id != org_id:
                    raise ScopeMismatch("Audit scope mismatch")
                self.intents += (intent,)

            def commit(self):
                if {i.action for i in self.intents} != {"organization.create", "workspace.create"}:
                    raise DependencyUnavailable("Required creation participation missing")

        class Units:
            def begin(self, scope):
                if scope != OrganizationScope(org_id):
                    raise ScopeMismatch("Cross-scope transaction reuse denied")
                return Unit()

        class Identifiers:
            def organization_id(self):
                return org_id

            def workspace_id(self):
                return ws_id

        service = CreationService(
            Principals(), Memberships(), Policy(), Units(), owner.clock, Identifiers(),
        )
        organization, workspace = service.create_organization_with_default(
            self.identity.principal, PlatformScope(), command,
        )

        class ApprovedOperator:
            def permit(self, action, target):
                return action == "organization.initial-administration" and (
                    command.owner in owner.approved_administrators
                    and command.owner.principal_id == target
                )

        InitialAdministrationCoordinator(ApprovedOperator()).stage(
            self, self.identity.principal, organization, workspace, command.owner,
        )
        return organization, workspace
