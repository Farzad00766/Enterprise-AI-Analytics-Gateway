"""ACC-01-ORG-H01 workspace initial-administrator provisioning tests.

Source/unit/Memory integration only. No PostgreSQL, Docker, runtime, build,
migration, dependency or network execution is performed here. Dedicated
test methods are authored for Owner execution.
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from eaag_application.audit.approval_binding import (
    ManagementApprovalBinding,
    payload_digest,
    workspace_create_initial_admin_payload,
)
from eaag_application.coordination.organization_management import ManagementService, Page
from eaag_application.governance.candidates import assemble_candidates
from eaag_application.organizations.creation import CreateOrganization
from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
    InvalidValue,
)
from eaag_domain.governance import (
    AssignmentInheritanceScope,
    Role,
    RoleAssignment,
    Scope,
)
from eaag_domain.identity import (
    AccountStatus,
    Principal,
)
from eaag_domain.organizations import (
    EffectiveLifecycleStatus,
    MembershipStatus,
    Organization,
    OrganizationMembership,
    OrganizationSettings,
    Workspace,
    WorkspaceHierarchy,
    WorkspaceMembership,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
)
from eaag_domain.values import (
    BusinessTimezone,
    ConcurrencyVersion,
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    WorkspaceId,
)
from eaag_identity_adapters.controlled import compose, operator_channel
from eaag_identity_adapters.security import OpaqueTokens
from eaag_persistence import memory_management as memory_module
from eaag_persistence.acc01_management import PostgreSQLManagementTransaction
from eaag_persistence.acc01_target import DEMO_REVISION
from eaag_persistence.fp005_approval import FP005ManagementExecutionBinding
from eaag_persistence.memory_management import (
    ORG_PERMISSIONS,
    WS_PERMISSIONS,
    MemoryManagementStore,
)
from eaag_policy_engine.reference import ReferenceEvaluator

ROOT = Path(__file__).resolve().parents[2]
MIGRATION_003 = ROOT / "deployments/local/acc01/migrations/acc01_003_organization_hierarchy.sql"
MIGRATION_004 = ROOT / "deployments/local/acc01/migrations/acc01_004_workspace_initial_administration.sql"
MIGRATION_MANIFEST = ROOT / "deployments/local/acc01/migration-sources.json"


class Clock:
    def __init__(self):
        self.value = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)

    def now(self):
        return self.value


class MemoryWorkspaceProvisioning(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.identity, self.identity_store, participant = compose(clock=self.clock)
        self.password = OpaqueTokens().new()
        with operator_channel():
            proof = self.identity.arm("bootstrap")
            self.identity.bootstrap(
                proof, "creator", ResourceName("Creator"), self.password,
            )
            for principal_id, name in (
                ("admin", "Explicit Admin"),
                ("workspace-admin", "Workspace Admin"),
                ("outsider", "Outsider"),
            ):
                self.identity.create_local(
                    Principal(
                        PrincipalReference(principal_id, PrincipalType.HUMAN_USER),
                        ResourceName(name),
                        AccountStatus.ACTIVE,
                        ConcurrencyVersion(1),
                    ),
                    self.password,
                )
        self.creator = PrincipalReference("creator", PrincipalType.HUMAN_USER)
        self.admin = PrincipalReference("admin", PrincipalType.HUMAN_USER)
        self.second = PrincipalReference("workspace-admin", PrincipalType.HUMAN_USER)
        self.outsider = PrincipalReference("outsider", PrincipalType.HUMAN_USER)
        self.creator_session = self.identity.login("creator", self.password).token
        self.admin_session = self.identity.login("admin", self.password).token
        self.second_session = self.identity.login("workspace-admin", self.password).token
        self.store = MemoryManagementStore(
            self.identity, ReferenceEvaluator(), OpaqueTokens(), self.clock,
            participant, lambda tx: tx.initial_platform_assignment(),
        )
        self.service = ManagementService(self.store, self.clock)
        with operator_channel():
            self.store.approve_initial_administrator(self.admin)
        self.org, self.default = self.service.create_organization(
            self.creator_session,
            CreateOrganization(
                ResourceName("H01 Organization"),
                self.admin,
                OrganizationSettings(BusinessTimezone("UTC"), "en"),
            ),
        )
        self.org_scope = Scope("organization", self.org.organization_id)

    def tearDown(self):
        self.identity.close()

    def approve_and_join(self, principal, organization=None):
        organization = organization or self.org
        with operator_channel():
            self.store.approve_initial_administrator(principal)
        self.store.state.organization_members[
            (organization.organization_id, principal.principal_id)
        ] = OrganizationMembership(
            organization.organization_id,
            principal.principal_id,
            MembershipStatus.ACTIVE,
            ConcurrencyVersion(1),
        )

    def resource_snapshot(self):
        state = self.store.state
        return (
            set(state.workspaces),
            set(state.organization_members),
            set(state.workspace_members),
            set(state.roles),
            len(state.assignments),
        )

    def snapshot(self):
        return self.resource_snapshot() + (self.identity_store.audit.committed_count(),)

    def test_root_creation_with_creator_initial_admin_enables_immediate_access(self):
        view = self.service.create_workspace_view(
            self.admin_session, self.org_scope, ResourceName("Provisioned Root"),
            None, self.admin,
        )
        child = view.workspace
        ws_scope = Scope("workspace", self.org.organization_id, child.workspace_id)
        self.assertEqual(view.effective_status, EffectiveLifecycleStatus.ACTIVE)
        self.assertIsNone(view.blocking_reason)
        self.assertIsNone(child.parent_workspace_id)
        self.assertEqual([item.workspace_id for item in view.path], [child.workspace_id])

        read = self.service.workspace_view(self.admin_session, ws_scope)
        self.assertEqual(read.workspace.name.value, "Provisioned Root")
        self.assertFalse(read.path_restricted)
        views, total = self.service.discover_workspace_views(
            self.admin_session, self.org_scope, Page(), root_only=True,
        )
        self.assertEqual(total, 2)
        self.assertIn(child.workspace_id, {item.workspace.workspace_id for item in views})
        actions = self.service.available_actions(self.admin_session, ws_scope)
        self.assertTrue({"workspace.update", "workspace.suspend", "workspace.reactivate"} <= set(actions))
        renamed = self.service.rename(
            self.admin_session, ws_scope, child.version, ResourceName("Renamed Provisioned Root"),
        )
        self.assertEqual(renamed.name.value, "Renamed Provisioned Root")

        self.assertIn(
            (self.org.organization_id, self.admin.principal_id),
            self.store.state.organization_members,
        )
        self.assertIn(
            (child.workspace_id, self.admin.principal_id),
            self.store.state.workspace_members,
        )
        assignment = next(
            item for item in self.store.state.assignments
            if item.principal == self.admin and item.scope == ws_scope
        )
        self.assertIs(assignment.inheritance_scope, AssignmentInheritanceScope.SELF)
        role = self.store.state.roles[(ws_scope, assignment.role_id)]
        self.assertEqual(set(role.permissions), set(WS_PERMISSIONS))
        self.assertNotIn("workspace.create", role.permissions)
        self.assertNotIn("organization.read", role.permissions)
        events = [
            item.record.event.action
            for item in self.identity_store.audit.pending(200)
            if item.record.event.action in {
                "workspace.create", "workspace.initial-administration",
            }
        ]
        self.assertEqual(events.count("workspace.initial-administration"), 1)
        self.assertGreaterEqual(events.count("workspace.create"), 1)

    def test_child_creation_for_another_org_member_provisions_isolated_admin(self):
        self.approve_and_join(self.second)
        view = self.service.create_workspace_view(
            self.admin_session, self.org_scope, ResourceName("Provisioned Child"),
            self.default.workspace_id, self.second,
        )
        child = view.workspace
        child_scope = Scope("workspace", self.org.organization_id, child.workspace_id)
        self.assertEqual(child.parent_workspace_id, self.default.workspace_id)
        self.assertEqual(
            [item.workspace_id for item in view.path],
            [self.default.workspace_id, child.workspace_id],
        )
        self.assertFalse(view.path_restricted)
        # The creator/actor is not unconditionally granted access.
        with self.assertRaises(AuthorizationDenied):
            self.service.workspace_view(self.admin_session, child_scope)
        delegated = self.service.workspace_view(self.second_session, child_scope)
        self.assertEqual(delegated.workspace.name.value, "Provisioned Child")
        self.assertIsNone(delegated.parent_workspace_id)
        self.assertTrue(delegated.path_restricted)
        self.assertEqual([item.workspace_id for item in delegated.path], [child.workspace_id])
        second_actions = self.service.available_actions(self.second_session, child_scope)
        self.assertTrue({"workspace.update", "workspace.suspend", "workspace.reactivate"} <= set(second_actions))
        renamed = self.service.rename(
            self.second_session, child_scope, child.version, ResourceName("Second Managed"),
        )
        self.assertEqual(renamed.name.value, "Second Managed")
        second_assignments = [
            item for item in self.store.state.assignments
            if item.principal == self.second
        ]
        self.assertEqual(len(second_assignments), 1)
        self.assertEqual(second_assignments[0].scope, child_scope)
        self.assertIs(second_assignments[0].inheritance_scope, AssignmentInheritanceScope.SELF)
        # No organization role or workspace.create permission was granted.
        self.assertFalse(any(
            item.scope.kind == "organization" for item in second_assignments
        ))
        with self.assertRaises(AuthorizationDenied):
            self.service.create_workspace(
                self.second_session, self.org_scope, ResourceName("Escalated Root"),
                None, self.admin,
            )

    def test_unapproved_non_member_cross_org_non_human_and_unauthorized_actor_rejected(self):
        self.approve_and_join(self.second)
        self.approve_and_join(self.outsider)
        # Remove the outsider's current-org membership so only an Other-Organization
        # membership remains (cross-Organization principal).
        del self.store.state.organization_members[
            (self.org.organization_id, self.outsider.principal_id)
        ]
        other_org, _ = self.service.create_organization(
            self.creator_session,
            CreateOrganization(
                ResourceName("Other H01 Organization"), self.admin,
                OrganizationSettings(BusinessTimezone("UTC"), "en"),
            ),
        )
        self.store.state.organization_members[
            (other_org.organization_id, self.outsider.principal_id)
        ] = OrganizationMembership(
            other_org.organization_id, self.outsider.principal_id,
            MembershipStatus.ACTIVE, ConcurrencyVersion(1),
        )
        # An active organization member who has not been explicitly approved by
        # the operator cannot become the initial workspace administrator.
        unapproved = PrincipalReference("unapproved", PrincipalType.HUMAN_USER)
        with operator_channel():
            self.identity.create_local(
                Principal(unapproved, ResourceName("Unapproved"), AccountStatus.ACTIVE, ConcurrencyVersion(1)),
                self.password,
            )
        self.store.state.organization_members[
            (self.org.organization_id, unapproved.principal_id)
        ] = OrganizationMembership(
            self.org.organization_id, unapproved.principal_id,
            MembershipStatus.ACTIVE, ConcurrencyVersion(1),
        )
        before = self.resource_snapshot()
        for actor_session, target in (
            (self.admin_session, unapproved),
            (self.admin_session, self.outsider),
            (self.admin_session, PrincipalReference("outsider", PrincipalType.SERVICE_ACCOUNT)),
        ):
            if target.principal_type is not PrincipalType.HUMAN_USER:
                with self.assertRaises(InvalidValue):
                    self.service.create_workspace(
                        actor_session, self.org_scope, ResourceName("Rejected"), None, target,
                    )
            else:
                with self.assertRaises(AuthorizationDenied):
                    self.service.create_workspace(
                        actor_session, self.org_scope, ResourceName("Rejected"), None, target,
                    )
            self.assertEqual(self.resource_snapshot(), before)
        # An actor without workspace.create / active organization membership cannot
        # create or provision even when naming an otherwise eligible admin.
        for actor_session in (self.second_session, self.creator_session):
            with self.assertRaises(AuthorizationDenied):
                self.service.create_workspace(
                    actor_session, self.org_scope, ResourceName("Rejected"), None, self.admin,
                )
            self.assertEqual(self.resource_snapshot(), before)
        # Revoked organization membership for an otherwise operator-approved subject.
        self.store.state.organization_members[
            (self.org.organization_id, self.second.principal_id)
        ] = replace(
            self.store.state.organization_members[(self.org.organization_id, self.second.principal_id)],
            status=MembershipStatus.REVOKED,
        )
        with self.assertRaises(AuthorizationDenied):
            self.service.create_workspace(
                self.admin_session, self.org_scope, ResourceName("Rejected"), None, self.second,
            )
        self.assertEqual(self.resource_snapshot(), before)

    def test_fixed_role_is_the_only_grant_and_self_inheritance_is_isolated(self):
        self.approve_and_join(self.second)
        child = self.service.create_workspace(
            self.admin_session, self.org_scope, ResourceName("Boundary Child"),
            self.default.workspace_id, self.second,
        )
        child_scope = Scope("workspace", self.org.organization_id, child.workspace_id)
        assignment = next(
            item for item in self.store.state.assignments
            if item.principal == self.second and item.scope == child_scope
        )
        role = self.store.state.roles[(child_scope, assignment.role_id)]
        self.assertEqual(role.scope, child_scope)
        self.assertEqual(set(role.permissions), set(WS_PERMISSIONS))
        self.assertIs(assignment.inheritance_scope, AssignmentInheritanceScope.SELF)
        self.assertFalse(set(ORG_PERMISSIONS) & set(role.permissions))
        # Existing explicit inherited semantics remain independently effective while
        # the new initial-admin self role never propagates to descendants.
        inherited_role = Role(
            "inherited-role", ResourceName("Inherited Role"), Scope(
                "workspace", self.org.organization_id, self.default.workspace_id,
            ), WS_PERMISSIONS, ConcurrencyVersion(1),
        )
        inherited_assignment = RoleAssignment(
            "inherited-assignment", self.admin, inherited_role.role_id,
            inherited_role.scope, ConcurrencyVersion(1), "active",
            AssignmentInheritanceScope.DESCENDANTS,
        )
        direct_role = Role(
            "initial-role", ResourceName("Initial Role"), child_scope,
            WS_PERMISSIONS, ConcurrencyVersion(1),
        )
        direct_assignment = RoleAssignment(
            "initial-assignment", self.second, direct_role.role_id, child_scope,
            ConcurrencyVersion(1), "active", AssignmentInheritanceScope.SELF,
        )
        now = self.clock.now()
        inherited = assemble_candidates(
            self.admin, child_scope, (1, 1),
            (inherited_assignment, direct_assignment),
            (inherited_role, direct_role), now,
            ancestor_workspace_ids=(self.default.workspace_id,),
        )
        self.assertEqual(inherited.permissions, frozenset(WS_PERMISSIONS))
        direct = assemble_candidates(
            self.second, child_scope, (1, 1),
            (inherited_assignment, direct_assignment),
            (inherited_role, direct_role), now,
            ancestor_workspace_ids=(self.default.workspace_id,),
        )
        self.assertEqual(direct.permissions, frozenset(WS_PERMISSIONS))
        grandchild_scope = Scope(
            "workspace", self.org.organization_id, WorkspaceId("grandchild-scope"),
        )
        descendant = assemble_candidates(
            self.second, grandchild_scope, (1, 1), (direct_assignment,), (direct_role,), now,
            ancestor_workspace_ids=(child.workspace_id,),
        )
        self.assertEqual(descendant.permissions, frozenset())

    def test_atomic_rollback_when_provisioning_fails(self):
        before = self.snapshot()
        with patch.object(memory_module, "Role", side_effect=RuntimeError("provisioning failure")):
            with self.assertRaises(RuntimeError):
                self.service.create_workspace(
                    self.admin_session, self.org_scope, ResourceName("Failed Provisioning"),
                    None, self.admin,
                )
        self.assertEqual(self.snapshot(), before)
        self.assertNotIn(ResourceName("Failed Provisioning"), {
            workspace.name for workspace in self.store.state.workspaces.values()
        })

    def test_atomic_rollback_when_mandatory_audit_fails(self):
        before = self.snapshot()
        self.identity_store.audit_available = False
        try:
            with self.assertRaises(DependencyUnavailable):
                self.service.create_workspace(
                    self.admin_session, self.org_scope, ResourceName("Failed Audit"),
                    None, self.admin,
                )
        finally:
            self.identity_store.audit_available = True
        self.assertEqual(self.snapshot(), before)
        self.assertNotIn(ResourceName("Failed Audit"), {
            workspace.name for workspace in self.store.state.workspaces.values()
        })


class SqlProvisioningSourceContracts(unittest.TestCase):
    def test_additive_004_preserves_authorized_003_and_guards_atomic_provisioning(self):
        import hashlib
        import json

        self.assertEqual(DEMO_REVISION, "acc01_004")
        # ORG-R09-OWNER-AUTH-001 permits only seven transient array casts.
        original_bytes = MIGRATION_003.read_bytes().replace(b"]::varchar[]", b"]")
        old_hash = hashlib.sha256(original_bytes).hexdigest()
        self.assertEqual(
            old_hash,
            "6bd0c8ca2377351e0b7071c6365527b3527627d8af8bd564c1049df0a5d0366d",
        )
        manifest = json.loads(MIGRATION_MANIFEST.read_text("utf-8"))
        rows = {item["path"]: item["sha256"] for item in manifest["files"]}
        self.assertEqual(len(manifest["files"]), 27)
        self.assertEqual(
            rows["deployments/local/acc01/migrations/acc01_004_workspace_initial_administration.sql"],
            hashlib.sha256(MIGRATION_004.read_bytes()).hexdigest(),
        )
        source = MIGRATION_004.read_text("utf-8")
        for token in (
            "ledger IS DISTINCT FROM 'acc01_003'",
            "organization.acc01_active_organization_member",
            "governance.acc01_execute_workspace_create_initial_admin",
            "workspace.initial-administration",
            "p_administrator_id<>p_subject",
            "INSERT INTO organization.workspace_memberships",
            "INSERT INTO governance.roles",
            "'workspace.read','workspace'",
            "'workspace.update','workspace'",
            "'workspace.suspend','workspace'",
            "'workspace.reactivate','workspace'",
            "inheritance_scope)",
            "'active','self'",
            "audit.fp005_platform_chain_lock",
            "audit.fp005_platform_chain_advance",
            "NOT IN ('read committed','serializable')",
        ):
            self.assertIn(token, source)
        for forbidden in ("BYPASSRLS", "SET ROLE", "GRANT ALL", "DELETE FROM", "TRUNCATE"):
            self.assertNotIn(forbidden, source)
        self.assertNotIn("has_function_privilege", source)
        # The executor must remain single-transaction and closed to the operator.
        function = source.split(
            "CREATE FUNCTION governance.acc01_execute_workspace_create_initial_admin(", 1,
        )[1]
        self.assertLess(
            function.index("fp005_begin_management_execution"),
            function.index("INSERT INTO organization.workspaces"),
        )
        self.assertLess(
            function.index("INSERT INTO organization.workspaces"),
            function.index("INSERT INTO organization.workspace_memberships"),
        )
        self.assertLess(
            function.index("INSERT INTO organization.workspace_memberships"),
            function.index("INSERT INTO governance.roles"),
        )
        self.assertLess(
            function.index("INSERT INTO governance.role_permissions"),
            function.index("INSERT INTO governance.assignments"),
        )
        self.assertLess(
            function.index("INSERT INTO governance.assignments"),
            function.index("'workspace.create',p_request_id"),
        )
        self.assertLess(
            function.index("'workspace.create',p_request_id"),
            function.index("'workspace.initial-administration',p_request_id"),
        )
        self.assertNotIn("COMMIT", function.upper())

    def test_payload_binding_and_closed_audit_allowlists(self):
        parts = workspace_create_initial_admin_payload(
            "workspace.create", "org-a", "policy-a", "ws-a", "parent-a", "Name",
            None, "[]", "admin-a", "role-a", "assignment-a", "req-a", "evt-a", "evt-admin-a",
        )
        self.assertEqual(parts, payload_digest([
            "workspace.execution", "workspace.create", "org-a", "policy-a", "ws-a",
            "parent-a", "Name", "<null>", "[]", "admin-a", "role-a", "assignment-a",
            "req-a", "evt-a", "evt-admin-a",
        ]))
        self.assertNotEqual(
            parts,
            workspace_create_initial_admin_payload(
                "workspace.create", "org-a", "policy-a", "ws-a", "parent-a", "Name",
                None, "[]", "admin-b", "role-a", "assignment-a", "req-a", "evt-a",
                "evt-admin-a",
            ),
        )
        from eaag_persistence import platform_audit

        self.assertIn("workspace.initial-administration", platform_audit.WS_ACTIONS)
        approval = (ROOT / "packages/persistence/src/eaag_persistence/fp005_approval.py").read_text("utf-8")
        self.assertIn("execute_workspace_create_initial_admin", approval)
        self.assertIn("governance.acc01_execute_workspace_create_initial_admin(", approval)
        target = (ROOT / "packages/persistence/src/eaag_persistence/acc01_target.py").read_text("utf-8")
        self.assertIn('DEMO_REVISION = "acc01_004"', target)
        self.assertIn("organization.acc01_active_organization_member(text,text)", target)
        self.assertNotIn("has_function_privilege('eaag_fp005_operator',", approval)

    def test_execution_binding_binds_initial_admin_ids_and_events(self):
        now = datetime(2026, 12, 19, tzinfo=UTC)
        actor = PrincipalReference("admin", PrincipalType.HUMAN_USER)
        operator = PrincipalReference("operator", PrincipalType.HUMAN_USER)
        subject = PrincipalReference("workspace-admin", PrincipalType.HUMAN_USER)
        digest = workspace_create_initial_admin_payload(
            "workspace.create", "org-a", "policy-a", "ws-a", "parent-a", "Name",
            None, "[]", "workspace-admin", "role-a", "assignment-a", "req-a",
            "evt-a", "evt-admin-a",
        )
        binding = ManagementApprovalBinding(
            "approval-a", "intent-a", actor, operator, subject, "workspace.create",
            Scope("organization", OrganizationId("org-a")), "policy-a", "corr-a",
            digest, "b" * 64, now, now + timedelta(seconds=60),
        )

        class Result:
            def scalar_one(self):
                return True

        class Connection:
            def __init__(self):
                self.statement = ""
                self.params = {}

            def execute(self, statement, params):
                self.statement = str(statement)
                self.params = params
                return Result()

        connection = Connection()
        binding_adapter = FP005ManagementExecutionBinding(connection)
        result = binding_adapter.execute_workspace_create_initial_admin(
            binding,
            workspace_id="ws-a",
            parent_workspace_id="parent-a",
            name="Name",
            timezone=None,
            policy_refs="[]",
            administrator_id=subject.principal_id,
            role_id="role-a",
            assignment_id="assignment-a",
            now=now,
            request_id="req-a",
            event_id="evt-a",
            event_digest="c" * 64,
            event_admin_id="evt-admin-a",
            event_admin_digest="d" * 64,
        )
        self.assertIs(result, True)
        self.assertIn("governance.acc01_execute_workspace_create_initial_admin(", connection.statement)
        self.assertEqual(connection.params["subject"], "workspace-admin")
        self.assertEqual(connection.params["administrator_id"], "workspace-admin")
        self.assertEqual(connection.params["role_id"], "role-a")
        self.assertEqual(connection.params["assignment_id"], "assignment-a")
        self.assertEqual(connection.params["event_admin_id"], "evt-admin-a")
        self.assertEqual(connection.params["event_admin_digest"], "d" * 64)
        self.assertEqual(connection.params["org"], "org-a")
        self.assertEqual(connection.params["ws"], None)
        wrong_operation = ManagementApprovalBinding(
            "approval-u", "intent-u", actor, operator, subject, "workspace.update",
            Scope("workspace", OrganizationId("org-a"), WorkspaceId("ws-a")),
            "policy-a", "corr-u", "e" * 64, "f" * 64, now,
            now + timedelta(seconds=60),
        )
        with self.assertRaises(InvalidValue):
            binding_adapter.execute_workspace_create_initial_admin(
                wrong_operation,
                workspace_id="ws-a", parent_workspace_id=None, name="Name",
                timezone=None, policy_refs="[]", administrator_id="workspace-admin",
                role_id="role-a", assignment_id="assignment-a", now=now,
                request_id="req-a", event_id="evt-a", event_digest="c" * 64,
                event_admin_id="evt-admin-a", event_admin_digest="d" * 64,
            )

    def test_sql_planning_validates_and_stages_only_explicit_initial_admin(self):
        now = datetime(2026, 12, 19, tzinfo=UTC)
        actor = PrincipalReference("admin", PrincipalType.HUMAN_USER)
        second = PrincipalReference("workspace-admin", PrincipalType.HUMAN_USER)
        org = Organization.create(
            OrganizationId("org-a"), ResourceName("SQL Org"), actor,
            OrganizationSettings(BusinessTimezone("UTC"), "en"), now,
        )
        parent = Workspace.create(
            WorkspaceId("ws-parent"), org, ResourceName("Parent"), actor,
            WorkspaceSettings(), now,
            WorkspacePolicyCompatibility(
                org.organization_id, WorkspaceId("ws-parent"), org.version,
                WorkspaceSettings(), True,
            ),
        )
        accounts = {
            "workspace-admin": Principal(
                second, ResourceName("Workspace Admin"), AccountStatus.ACTIVE,
                ConcurrencyVersion(1),
            ),
        }

        class Result:
            def __init__(self, value):
                self.value = value

            def scalar_one(self):
                return self.value

        class IdentityTransaction:
            def __init__(self, eligible):
                self.eligible = eligible
                self.calls = []

            def principal(self, key):
                return accounts.get(key)

            def run(self, statement, params=None):
                self.calls.append((statement, params))
                if "acc01_active_organization_member" in statement:
                    return Result(self.eligible)
                raise AssertionError("Unexpected SQL planning query")

        class Tokens:
            def __init__(self):
                self.value = 0

            def identifier(self):
                self.value += 1
                return f"id-{self.value}"

        class PlanningTransaction(PostgreSQLManagementTransaction):
            def __init__(self, idtx):
                owner = SimpleNamespace(
                    identity_service=None,
                    tokens=Tokens(),
                    clock=SimpleNamespace(now=lambda: now),
                )
                super().__init__(owner, "auth")
                self.used = True
                self.finished = False
                self.closed = False
                self.pending = None
                self.now = now
                self.identity = SimpleNamespace(principal=actor)
                self.idtx = idtx
                self.hierarchy = WorkspaceHierarchy((parent,), True, None)

            def organization(self, scope):
                return org

            def workspace(self, scope):
                return parent

            def workspace_hierarchy(self, scope):
                return self.hierarchy

            def workspace_compatibility(self, organization, workspace_id, settings):
                return WorkspacePolicyCompatibility(
                    organization.organization_id, workspace_id,
                    organization.version, settings, True,
                )

        idtx = IdentityTransaction(True)
        tx = PlanningTransaction(idtx)
        created = tx.create_workspace(
            Scope("organization", org.organization_id),
            ResourceName("Provisioned SQL Child"),
            WorkspaceId("ws-parent"),
            second,
        )
        self.assertEqual(created.owner, actor)
        self.assertEqual(created.parent_workspace_id, WorkspaceId("ws-parent"))
        self.assertEqual(tx.pending[0], "workspace.create")
        extra = tx.pending[3]
        self.assertEqual(extra.administrator, second)
        self.assertEqual(extra.role_id, "id-2")
        self.assertEqual(extra.assignment_id, "id-3")
        self.assertEqual(len({created.workspace_id.value, extra.role_id, extra.assignment_id}), 3)
        self.assertEqual(len(idtx.calls), 1)
        self.assertEqual(
            idtx.calls[0][1], {"org": "org-a", "principal": "workspace-admin"},
        )

        legacy_tx = PlanningTransaction(IdentityTransaction(True))
        legacy = legacy_tx.create_workspace(
            Scope("organization", org.organization_id), ResourceName("Legacy SQL Root"),
        )
        self.assertEqual(legacy.owner, actor)
        self.assertIsNone(legacy_tx.pending[3])

        for target, eligible, expected in (
            (second, False, AuthorizationDenied),
            (PrincipalReference("missing", PrincipalType.HUMAN_USER), True, AuthorizationDenied),
            (PrincipalReference("workspace-admin", PrincipalType.SERVICE_ACCOUNT), True, AuthorizationDenied),
        ):
            rejected_tx = PlanningTransaction(IdentityTransaction(eligible))
            with self.assertRaises(expected):
                rejected_tx.create_workspace(
                    Scope("organization", org.organization_id),
                    ResourceName("Rejected SQL Workspace"),
                    WorkspaceId("ws-parent"),
                    target,
                )
            self.assertIsNone(rejected_tx.pending)

    def test_fresh_and_upgrade_sources_pin_004_and_preserve_003(self):
        fresh = (ROOT / "scripts/acc01_migrate.py").read_text("utf-8")
        upgrade = (ROOT / "scripts/acc01_org_upgrade.py").read_text("utf-8")
        target = (ROOT / "packages/persistence/src/eaag_persistence/acc01_target.py").read_text("utf-8")
        self.assertIn("acc01_003_organization_hierarchy.sql", fresh)
        self.assertIn("acc01_004_workspace_initial_administration.sql", fresh)
        self.assertIn("acc01_004_workspace_initial_administration.sql", upgrade)
        self.assertIn('ledger not in (["acc01_002"], ["acc01_003"])', upgrade)
        self.assertIn("pg_advisory_xact_lock(310016)", upgrade)
        self.assertIn("_preservation_counts", upgrade)
        self.assertIn("DEMO_REVISION", upgrade)
        self.assertIn("acc01_execute_workspace_create_initial_admin", target)
        self.assertIn("acc01_active_organization_member", target)
        workflow = (ROOT / "scripts/acc01-org-owner-validation.ps1").read_text("utf-8")
        self.assertIn("acc01_004", workflow)
        self.assertIn("tests/fp005/test_acc01_org_h01.py", workflow)


if __name__ == "__main__":
    unittest.main()
