"""ACC-01-ORG Memory persistence/service integration regressions.

Real Identity/Argon2/Policy/canonical Memory Audit only; no SQL or protected
runtime claim. Authored but not executed by the source-authoring agent.
"""

import unittest
from dataclasses import replace
from datetime import UTC, datetime

from eaag_application.coordination.organization_management import ManagementService, Page
from eaag_application.organizations.creation import CreateOrganization
from eaag_domain.errors import AuthorizationDenied, InvalidValue, MissingReference
from eaag_domain.governance import (
    AssignmentInheritanceScope,
    Role,
    RoleAssignment,
    Scope,
)
from eaag_domain.identity import AccountStatus, Principal
from eaag_domain.organizations import (
    EffectiveLifecycleStatus,
    LifecycleBlockReason,
    MembershipStatus,
    OrganizationSettings,
    OrganizationStatus,
    WorkspaceMembership,
    WorkspaceStatus,
)
from eaag_domain.values import (
    BusinessTimezone,
    ConcurrencyVersion,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    WorkspaceId,
)
from eaag_identity_adapters.controlled import compose, operator_channel
from eaag_identity_adapters.security import OpaqueTokens
from eaag_persistence.memory_management import MemoryManagementStore
from eaag_policy_engine.reference import ReferenceEvaluator


class Clock:
    def __init__(self):
        self.value = datetime.now(UTC)

    def now(self):
        return self.value


class MemoryHierarchyIntegration(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.identity, self.identity_store, participant = compose(clock=self.clock)
        self.password = OpaqueTokens().new()
        with operator_channel():
            proof = self.identity.arm("bootstrap")
            self.identity.bootstrap(
                proof, "creator", ResourceName("Creator"), self.password,
            )
            self.identity.create_local(Principal(
                PrincipalReference("admin", PrincipalType.HUMAN_USER),
                ResourceName("Explicit Admin"), AccountStatus.ACTIVE, ConcurrencyVersion(1),
            ), self.password)
        self.creator = PrincipalReference("creator", PrincipalType.HUMAN_USER)
        self.admin = PrincipalReference("admin", PrincipalType.HUMAN_USER)
        self.creator_session = self.identity.login("creator", self.password).token
        self.admin_session = self.identity.login("admin", self.password).token
        self.store = MemoryManagementStore(
            self.identity, ReferenceEvaluator(), OpaqueTokens(), self.clock, participant,
            lambda tx: tx.initial_platform_assignment(),
        )
        self.service = ManagementService(self.store, self.clock)
        self.command = CreateOrganization(
            ResourceName("Hierarchy Organization"), self.admin,
            OrganizationSettings(BusinessTimezone("UTC"), "en"),
        )

    def tearDown(self):
        self.identity.close()

    def create(self):
        with operator_channel():
            self.store.approve_initial_administrator(self.admin)
        return self.service.create_organization(self.creator_session, self.command)

    def grant_inherited_read(self, org, root, child, mode=AssignmentInheritanceScope.DESCENDANTS):
        root_scope = Scope("workspace", org.organization_id, root.workspace_id)
        child_id = WorkspaceId(child.workspace_id.value)
        role = Role(
            "inherit-role", ResourceName("Inherited workspace role"), root_scope,
            ("workspace.read", "workspace.update", "workspace.suspend", "workspace.reactivate"),
            ConcurrencyVersion(1),
        )
        self.store.state.roles[(root_scope, role.role_id)] = role
        self.store.state.assignments.append(RoleAssignment(
            "inherit-assignment", self.admin, role.role_id, root_scope,
            ConcurrencyVersion(1), "active", mode,
        ))
        self.store.state.workspace_members[(child_id, self.admin.principal_id)] = WorkspaceMembership(
            org.organization_id, child_id, self.admin.principal_id,
            MembershipStatus.ACTIVE, ConcurrencyVersion(1),
        )

    def test_root_and_child_creation_and_no_implicit_membership(self):
        org, default = self.create()
        org_scope = Scope("organization", org.organization_id)
        root = self.service.create_workspace(
            self.admin_session, org_scope, ResourceName("Independent Root"),
        )
        self.assertIsNone(root.parent_workspace_id)
        root_scope = Scope("workspace", org.organization_id, root.workspace_id)
        with self.assertRaises(AuthorizationDenied):
            self.service.read(self.admin_session, root_scope)

        child_view = self.service.create_workspace_view(
            self.admin_session, org_scope, ResourceName("Child of Default"),
            default.workspace_id,
        )
        child = child_view.workspace
        self.assertEqual(child.parent_workspace_id, default.workspace_id)
        self.assertEqual(child_view.effective_status, EffectiveLifecycleStatus.ACTIVE)
        self.assertEqual(child_view.blocking_reason, None)
        self.assertEqual(child_view.parent_workspace_id, default.workspace_id)
        self.assertEqual(
            [entry.workspace_id for entry in child_view.path],
            [default.workspace_id, child.workspace_id],
        )
        self.assertFalse(child_view.path_restricted)
        child_scope = Scope("workspace", org.organization_id, child.workspace_id)
        with self.assertRaises(AuthorizationDenied):
            self.service.workspace_view(self.admin_session, child_scope)
        self.assertEqual(
            self.service.discover(self.admin_session, org_scope, Page(status="active"))[1], 1,
        )

    def test_invalid_or_unreadable_parent_and_foreign_parent_are_concealed(self):
        org, default = self.create()
        other_org, other_default = self.service.create_organization(
            self.creator_session, CreateOrganization(
                ResourceName("Other Organization"), self.admin,
                OrganizationSettings(BusinessTimezone("UTC"), "en"),
            ),
        )
        org_scope = Scope("organization", org.organization_id)
        for parent in (WorkspaceId("missing"), other_default.workspace_id):
            with self.assertRaises((AuthorizationDenied, MissingReference)):
                self.service.create_workspace(
                    self.admin_session, org_scope, ResourceName("Bad Child"), parent,
                )
        # A foreign organization parent is concealed even though the actor is a member there.
        self.assertNotEqual(org.organization_id, other_org.organization_id)
        self.assertIsNotNone(default.workspace_id)

    def test_inherited_scope_enables_child_view_and_revocation_is_dynamic(self):
        org, default = self.create()
        org_scope = Scope("organization", org.organization_id)
        child = self.service.create_workspace(
            self.admin_session, org_scope, ResourceName("Child"), default.workspace_id,
        )
        self.grant_inherited_read(org, default, child)
        child_scope = Scope("workspace", org.organization_id, child.workspace_id)
        view = self.service.workspace_view(self.admin_session, child_scope)
        self.assertEqual(view.effective_status, EffectiveLifecycleStatus.ACTIVE)
        self.assertEqual(view.parent_workspace_id, default.workspace_id)
        self.assertIn("workspace.update", self.service.available_actions(self.admin_session, child_scope))

        # Changing the explicit mode to SELF removes descendant effect without deleting the row.
        self.store.state.assignments = [
            replace(item, inheritance_scope=AssignmentInheritanceScope.SELF)
            if item.assignment_id == "inherit-assignment" else item
            for item in self.store.state.assignments
        ]
        with self.assertRaises(AuthorizationDenied):
            self.service.workspace_view(self.admin_session, child_scope)

        # Revoked direct independent assignment semantics remain unchanged.
        self.store.state.assignments = [
            replace(item, status="revoked") if item.assignment_id == "inherit-assignment" else item
            for item in self.store.state.assignments
        ]
        with self.assertRaises(AuthorizationDenied):
            self.service.workspace_view(self.admin_session, child_scope)

    def test_ancestor_suspension_blocks_child_effectively_and_reactivation_preserves_stored_child(self):
        org, default = self.create()
        org_scope = Scope("organization", org.organization_id)
        child = self.service.create_workspace(
            self.admin_session, org_scope, ResourceName("Child"), default.workspace_id,
        )
        self.grant_inherited_read(org, default, child)
        child_scope = Scope("workspace", org.organization_id, child.workspace_id)
        self.assertEqual(
            self.service.workspace_view(self.admin_session, child_scope).effective_status,
            EffectiveLifecycleStatus.ACTIVE,
        )
        # Suspend the stored child independently; ancestor suspension must not rewrite it.
        suspended_child = self.service.lifecycle(
            self.admin_session, child_scope, child.version, "suspend",
        )
        self.assertEqual(suspended_child.status, WorkspaceStatus.SUSPENDED)
        self.assertNotIn(child_scope, self.service.contexts(self.admin_session))
        default_scope = Scope("workspace", org.organization_id, default.workspace_id)
        suspended_root = self.service.lifecycle(
            self.admin_session, default_scope, default.version, "suspend",
        )
        self.assertEqual(suspended_root.status, WorkspaceStatus.SUSPENDED)
        blocked = self.service.workspace_view(self.admin_session, child_scope)
        self.assertEqual(blocked.effective_status, EffectiveLifecycleStatus.BLOCKED)
        self.assertEqual(blocked.workspace.status, WorkspaceStatus.SUSPENDED)
        self.assertIn(
            blocked.blocking_reason,
            {LifecycleBlockReason.WORKSPACE_SUSPENDED, LifecycleBlockReason.ANCESTOR_SUSPENDED},
        )
        self.service.lifecycle(
            self.admin_session, default_scope, suspended_root.version, "reactivate",
        )
        still_suspended = self.service.workspace_view(self.admin_session, child_scope)
        self.assertEqual(still_suspended.effective_status, EffectiveLifecycleStatus.BLOCKED)
        self.assertEqual(still_suspended.workspace.status, WorkspaceStatus.SUSPENDED)
        self.service.lifecycle(
            self.admin_session, child_scope, suspended_child.version, "reactivate",
        )
        active = self.service.workspace_view(self.admin_session, child_scope)
        self.assertEqual(active.effective_status, EffectiveLifecycleStatus.ACTIVE)
        self.assertIn(child_scope, self.service.contexts(self.admin_session))

    def test_organization_suspension_blocks_hierarchy_contexts_and_allows_recovery_read(self):
        org, default = self.create()
        org_scope = Scope("organization", org.organization_id)
        default_scope = Scope("workspace", org.organization_id, default.workspace_id)
        suspended = self.service.lifecycle(
            self.admin_session, org_scope, org.version, "suspend",
        )
        self.assertEqual(suspended.status, OrganizationStatus.SUSPENDED)
        self.assertNotIn(org_scope, self.service.contexts(self.admin_session))
        self.assertNotIn(default_scope, self.service.contexts(self.admin_session))
        blocked = self.service.workspace_view(self.admin_session, default_scope)
        self.assertEqual(blocked.effective_status, EffectiveLifecycleStatus.BLOCKED)
        self.assertEqual(blocked.blocking_reason, LifecycleBlockReason.ORGANIZATION_SUSPENDED)
        self.assertEqual(blocked.workspace.status, WorkspaceStatus.ACTIVE)
        self.assertIn("organization.reactivate", self.service.available_actions(self.admin_session, org_scope))
        self.service.lifecycle(
            self.admin_session, org_scope, suspended.version, "reactivate",
        )
        self.assertIn(default_scope, self.service.contexts(self.admin_session))

    def test_status_filter_and_hierarchy_parent_filter_are_bounded_before_pagination(self):
        org, default = self.create()
        org_scope = Scope("organization", org.organization_id)
        child = self.service.create_workspace(
            self.admin_session, org_scope, ResourceName("Child"), default.workspace_id,
        )
        self.grant_inherited_read(org, default, child)
        views, total = self.service.discover_workspace_views(
            self.admin_session, org_scope, Page(limit=1), root_only=True,
        )
        self.assertEqual(total, 1)
        self.assertEqual(views[0].workspace.workspace_id, default.workspace_id)
        views, total = self.service.discover_workspace_views(
            self.admin_session, org_scope, Page(), parent_workspace_id=default.workspace_id,
        )
        self.assertEqual(total, 1)
        self.assertEqual(views[0].workspace.workspace_id, child.workspace_id)
        with self.assertRaises(InvalidValue):
            Page(status="deleted")
        self.assertEqual(
            self.service.discover(self.admin_session, org_scope, Page(status="suspended"))[1], 0,
        )
        # Missing/unauthorized/cross-Organization parent filters are concealed;
        # the internal domain exception may be either designated concealment type
        # while the public HTTP response remains an indistinguishable 404.
        with self.assertRaises((AuthorizationDenied, MissingReference)):
            self.service.discover_workspace_views(
                self.admin_session, org_scope, Page(), parent_workspace_id=WorkspaceId("missing"),
            )
