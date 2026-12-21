"""Real PostgreSQL scoped RBAC tests, synthetic facts explicitly not identity authority."""

import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from eaag_application.governance.ports import MutationDecision
from eaag_application.governance.service import AccessService
from eaag_application.organizations.ports import OrganizationScope
from eaag_application.testing.access import SyntheticAccessAuthority
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvariantViolation,
    ScopeMismatch,
)
from eaag_domain.governance import Role, RoleAssignment, Scope
from eaag_domain.organizations import MembershipStatus
from eaag_domain.values import ConcurrencyVersion, OrganizationId, ResourceName, WorkspaceId
from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from eaag_persistence.governance import AccessStore
from slice_fixtures import ALICE, AT, BOB
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

ROOT = Path(__file__).resolve().parents[3]


class Facts:
    def __init__(self):
        self.disabled = set()
        self.suspended = set()
        self.unknown = set()

    def principal_active(self, principal):
        return principal in {ALICE, BOB} and principal not in self.disabled

    def scope_active(self, scope):
        return scope.organization_id not in self.suspended and scope not in self.unknown

    def now(self):
        return AT


@unittest.skipUnless(
    os.environ.get("EAAG_SLICE04_RUN_POSTGRESQL") == "1", "Explicit PostgreSQL opt-in required"
)
class AccessPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads((ROOT / ".slice02-test/connections.json").read_text())
        cls.engine = TestDatabase(data["access"], MARKER, pool_size=2).engine()
        cls.migrator = TestDatabase(data["migrator"], MARKER).engine()
        cls.identity = TestDatabase(data["identity"], MARKER).engine()
        cls.tenant = TestDatabase(data["runtime"], MARKER).engine()
        for engine, role in (
            (cls.engine, "eaag_s04_access"),
            (cls.migrator, "eaag_s02_migrator"),
            (cls.identity, "eaag_s03_identity"),
            (cls.tenant, "eaag_s02_runtime"),
        ):
            verify_target(engine, role)
            cls.addClassCleanup(engine.dispose)

    def setUp(self):
        from slice0726_fixture import require_legacy_fixture

        run = require_legacy_fixture(self.migrator, self._testMethodName)
        suffix = self._testMethodName.replace("_", "-")
        self.org = OrganizationId("access-" + run + "-" + suffix)
        self.other = OrganizationId("foreign-" + run + "-" + suffix)
        self.ws = WorkspaceId("ws-" + run + "-" + suffix)
        with self.migrator.begin() as connection:
            connection.execute(
                text(
                    "TRUNCATE governance.assignments,governance.role_permissions,governance.roles,"
                    "governance.administrative_coverage,organization.workspace_memberships,"
                    "organization.organization_memberships,s04_test.audit_intents"
                )
            )
        # Existing fixtures for owned records, no direct foreign context writes.
        data = json.loads((ROOT / ".slice02-test/connections.json").read_text())
        from eaag_application.organizations.ports import PlatformScope
        from eaag_persistence.unit_of_work import PostgresUnitOfWork
        from slice_fixtures import organization

        platform = TestDatabase(data["platform"], MARKER).engine()
        self.addCleanup(platform.dispose)
        for org in (self.org, self.other):
            with PostgresUnitOfWork(
                platform, OrganizationScope(org), platform_scope=PlatformScope()
            ) as unit:
                unit.organizations.add(organization(org))
                unit.commit_persistence_for_test()
        from eaag_domain.organizations import (
            Workspace,
            WorkspacePolicyCompatibility,
            WorkspaceSettings,
        )

        owner = organization(self.org)
        settings = WorkspaceSettings()
        workspace = Workspace.create(
            self.ws,
            owner,
            ResourceName("Same name"),
            ALICE,
            settings,
            AT,
            WorkspacePolicyCompatibility(self.org, self.ws, owner.version, settings, True),
        )
        with PostgresUnitOfWork(self.tenant, OrganizationScope(self.org)) as unit:
            unit.workspaces.add(workspace)
            unit.commit_persistence_for_test()
        self.scope = Scope("organization", self.org)
        self.workscope = Scope("workspace", self.org, self.ws)
        self.store = AccessStore(self.engine)
        self.facts = Facts()
        self.auth = SyntheticAccessAuthority(audit_available=True)
        self.service = AccessService(self.store, self.facts, self.auth, self.auth, self.facts)

    def permit(self, action, scope=None, permissions=frozenset()):
        self.auth.decisions[(ALICE, action, scope or self.scope, permissions)] = MutationDecision(
            True, permissions
        )

    def add(self, target=ALICE, scope=None):
        self.permit("membership.add", scope)
        self.service.add_organization(ALICE, scope or self.scope, target)

    def role(self, permissions=("membership.manage",), scope=None, name="role-test"):
        scope = scope or self.scope
        value = Role(name, ResourceName("Same name"), scope, permissions, ConcurrencyVersion(1))
        self.permit("role.create", scope, frozenset(permissions))
        self.service.create_role(ALICE, scope, value)
        return value

    def assign(self, target, role, identifier="assignment-a"):
        value = RoleAssignment(identifier, target, role.role_id, role.scope, ConcurrencyVersion(1))
        self.permit("role.assign", role.scope, frozenset(role.permissions))
        self.service.assign(ALICE, role.scope, value)
        return value

    def resolve(self, target=ALICE, scope=None):
        self.permit("rbac.resolve", scope)
        return self.service.resolve(ALICE, target, scope or self.scope)

    def coverage(self):
        self.add(ALICE)
        self.add(BOB)
        role = self.role()
        a = self.assign(ALICE, role)
        b = self.assign(BOB, role, "assignment-b")
        required = frozenset({"membership.manage"})
        self.permit("administration.enroll", permissions=required)
        self.service.enroll_continuity(ALICE, self.scope, required)
        return role, a, b

    def test_membership_roundtrip_duplicate_and_stale(self):
        self.add()
        with self.store.begin(self.scope) as tx:
            self.assertEqual(tx.memberships.organization(ALICE.principal_id).version.value, 1)
        with self.assertRaises(ConcurrencyConflict):
            self.add()
        self.permit("membership.revoke")
        with self.assertRaises(ConcurrencyConflict):
            self.service.revoke_membership(
                ALICE, self.scope, ALICE.principal_id, ConcurrencyVersion(2)
            )

    def test_workspace_requires_organization_and_revocation_effective(self):
        self.permit("membership.add", self.workscope)
        with self.assertRaises(AuthorizationDenied):
            self.service.add_workspace(ALICE, self.workscope, BOB)
        self.add(BOB)
        self.service.add_workspace(ALICE, self.workscope, BOB)
        role = self.role(("workspace.manage",), self.workscope)
        self.assign(BOB, role)
        self.assertIn("workspace.manage", self.resolve(BOB, self.workscope).permissions)
        self.permit("membership.revoke")
        self.service.revoke_membership(ALICE, self.scope, BOB.principal_id, ConcurrencyVersion(1))
        with self.assertRaises(AuthorizationDenied):
            self.resolve(BOB, self.workscope)
        with self.store.begin(self.scope) as tx:
            self.assertEqual(
                tx.memberships.workspace(self.ws, BOB.principal_id).status, MembershipStatus.ACTIVE
            )

    def test_default_denial_no_committed_mutation(self):
        with self.assertRaises(AuthorizationDenied):
            self.service.add_organization(ALICE, self.scope, BOB)
        with self.store.begin(self.scope) as tx:
            self.assertIsNone(tx.memberships.organization(BOB.principal_id))

    def test_audit_failure_false_malformed_rolls_back(self):
        self.permit("membership.add")
        for response in (False, None, 1):
            with (
                patch.object(self.auth, "stage", return_value=response),
                self.assertRaises(DependencyUnavailable),
            ):
                self.service.add_organization(ALICE, self.scope, BOB)
            with self.store.begin(self.scope) as tx:
                self.assertIsNone(tx.memberships.organization(BOB.principal_id))

    def test_disabled_unknown_and_suspended_facts_deny(self):
        self.permit("membership.add")
        self.facts.disabled.add(BOB)
        with self.assertRaises(AuthorizationDenied):
            self.service.add_organization(ALICE, self.scope, BOB)
        self.facts.disabled.clear()
        self.facts.suspended.add(self.org)
        with self.assertRaises(AuthorizationDenied):
            self.add()

    def test_escalation_unknown_permission_and_unsupported_obligations(self):
        with self.assertRaises(AuthorizationDenied):
            self.role(("organization.create",))
        self.permit("membership.add")
        self.auth.decisions[(ALICE, "membership.add", self.scope, frozenset())] = MutationDecision(
            True, frozenset(), ("unsupported",)
        )
        with self.assertRaises(AuthorizationDenied):
            self.service.add_organization(ALICE, self.scope, BOB)
        role = Role(
            "role-denied",
            ResourceName("Synthetic"),
            self.scope,
            ("role.manage",),
            ConcurrencyVersion(1),
        )
        with self.assertRaises(AuthorizationDenied):
            self.service.create_role(ALICE, self.scope, role)

    def test_holding_role_does_not_imply_delegation(self):
        self.add()
        role = self.role()
        self.assign(ALICE, role)
        self.assertIn("membership.manage", self.resolve().permissions)
        self.auth.decisions.clear()
        with self.assertRaises(AuthorizationDenied):
            self.service.assign(
                ALICE,
                self.scope,
                RoleAssignment(
                    "self-escalate", ALICE, role.role_id, self.scope, ConcurrencyVersion(1)
                ),
            )

    def test_role_change_revocation_freshness_and_no_inheritance(self):
        self.add()
        role = self.role(("membership.manage", "role.manage"))
        assignment = self.assign(ALICE, role)
        self.assertEqual(len(self.resolve().permissions), 2)
        self.permit("role.change", permissions=frozenset({"role.manage"}))
        self.service.change_role(
            ALICE, self.scope, role.role_id, ("role.manage",), ConcurrencyVersion(1)
        )
        self.assertEqual(self.resolve().permissions, frozenset({"role.manage"}))
        self.permit("role.revoke", permissions=frozenset({"role.manage"}))
        self.service.revoke_assignment(
            ALICE, self.scope, assignment.assignment_id, ConcurrencyVersion(1)
        )
        self.assertFalse(self.resolve().permissions)

    def test_last_admin_concurrent_assignment_revocations(self):
        role, a, b = self.coverage()
        self.permit("role.revoke", permissions=frozenset(role.permissions))

        def revoke(value):
            try:
                self.service.revoke_assignment(
                    ALICE, self.scope, value.assignment_id, value.version
                )
                return True
            except InvariantViolation:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(revoke, (a, b))), 1)
        with self.store.begin(self.scope) as tx:
            self.assertEqual(sum(a.status == "active" for a in tx.roles.assignments()), 1)

    def test_last_admin_membership_and_role_change_denied(self):
        role, a, b = self.coverage()
        self.permit("membership.revoke")
        self.service.revoke_membership(ALICE, self.scope, BOB.principal_id, ConcurrencyVersion(1))
        with self.assertRaises(InvariantViolation):
            self.service.revoke_membership(
                ALICE, self.scope, ALICE.principal_id, ConcurrencyVersion(1)
            )
        self.permit("role.change", permissions=frozenset({"role.manage"}))
        with self.assertRaises(InvariantViolation):
            self.service.change_role(
                ALICE, self.scope, role.role_id, ("role.manage",), ConcurrencyVersion(1)
            )

    def test_duplicate_membership_concurrent(self):
        self.permit("membership.add")

        def add(_):
            try:
                self.service.add_organization(ALICE, self.scope, BOB)
                return True
            except ConcurrencyConflict:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(add, range(2))), 1)

    def test_foreign_roles_and_memberships_rejected(self):
        self.add()
        role = self.role()
        foreign = Scope("organization", self.other)
        self.add(BOB, foreign)
        with self.store.begin(foreign) as tx:
            self.assertIsNone(tx.roles.role(role.role_id))
            self.assertIsNone(tx.memberships.organization(ALICE.principal_id))
        with self.assertRaises(ScopeMismatch):
            self.service.create_role(ALICE, foreign, role)
        with self.assertRaises(ScopeMismatch):
            self.service.assign(
                ALICE,
                foreign,
                RoleAssignment("foreign", BOB, role.role_id, self.scope, ConcurrencyVersion(1)),
            )

    def test_direct_rls_filters_and_cross_write(self):
        self.add()
        self.add(BOB, Scope("organization", self.other))
        with self.engine.begin() as connection:
            self.assertEqual(
                connection.execute(
                    text("SELECT * FROM organization.organization_memberships")
                ).all(),
                [],
            )
            connection.execute(
                text("SELECT set_config('eaag.organization_id',:org,true)"), {"org": self.org.value}
            )
            self.assertEqual(
                len(
                    connection.execute(
                        text("SELECT * FROM organization.organization_memberships")
                    ).all()
                ),
                1,
            )
        with self.assertRaises(DBAPIError), self.engine.begin() as connection:
            connection.execute(
                text("SELECT set_config('eaag.organization_id',:org,true)"), {"org": self.org.value}
            )
            connection.execute(
                text(
                    "INSERT INTO organization.organization_memberships "
                    "VALUES (:org,'user-x','active',1)"
                ),
                {"org": self.other.value},
            )

    def test_actual_role_and_secret_privileges(self):
        with self.engine.connect() as connection:
            self.assertEqual(
                tuple(
                    connection.execute(
                        text(
                            "SELECT rolsuper,rolbypassrls,rolcreaterole FROM pg_roles "
                            "WHERE rolname=current_user"
                        )
                    ).one()
                ),
                (False, False, False),
            )
        for engine, sql in (
            (self.engine, "SELECT * FROM identity.credentials"),
            (self.identity, "SELECT * FROM governance.roles"),
            (self.tenant, "SELECT * FROM governance.assignments"),
            (self.engine, "SET ROLE eaag_s02_owner"),
            (self.engine, "ALTER TABLE governance.roles DISABLE ROW LEVEL SECURITY"),
        ):
            with self.assertRaises(DBAPIError), engine.begin() as connection:
                connection.execute(text(sql))

    def test_pool_context_clears_and_production_denies(self):
        from eaag_control_plane.access_test import compose_access_test

        for scope in (self.scope, Scope("organization", self.other)):
            with self.store.begin(scope):
                pass
        with self.engine.connect() as connection:
            self.assertEqual(connection.execute(text("SELECT * FROM governance.roles")).all(), [])
        with self.assertRaises(AuthorizationDenied):
            compose_access_test(
                mode="production",
                database=TestDatabase("bad"),
                facts=self.facts,
                authority=self.auth,
                clock=self.facts,
            )

    def test_concurrent_membership_revocations_and_assignment_duplicates(self):
        self.add()
        self.permit("membership.revoke")

        def revoke(_):
            try:
                self.service.revoke_membership(
                    ALICE, self.scope, ALICE.principal_id, ConcurrencyVersion(1)
                )
                return True
            except (ConcurrencyConflict, InvariantViolation):
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(revoke, range(2))), 1)
        self.add(BOB)
        role = self.role()
        self.permit("role.assign", permissions=frozenset(role.permissions))

        def assign(index):
            try:
                self.service.assign(
                    ALICE,
                    self.scope,
                    RoleAssignment(
                        "duplicate-" + str(index),
                        BOB,
                        role.role_id,
                        self.scope,
                        ConcurrencyVersion(1),
                    ),
                )
                return True
            except ConcurrencyConflict:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(assign, range(2))), 1)

    def test_concurrent_role_updates_one_expected_version(self):
        role = self.role()
        self.permit("role.change", permissions=frozenset({"role.manage"}))

        def change(_):
            try:
                self.service.change_role(
                    ALICE, self.scope, role.role_id, ("role.manage",), ConcurrencyVersion(1)
                )
                return True
            except ConcurrencyConflict:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(change, range(2))), 1)

    def test_lookup_failure_and_disabled_administrator_fail_closed(self):
        role, a, b = self.coverage()
        self.facts.disabled.add(BOB)
        self.permit("role.revoke", permissions=frozenset(role.permissions))
        with self.assertRaises(InvariantViolation):
            self.service.revoke_assignment(ALICE, self.scope, a.assignment_id, a.version)
        with patch.object(
            self.facts,
            "principal_active",
            side_effect=DependencyUnavailable("Synthetic lookup outage"),
        ):
            with self.assertRaises(DependencyUnavailable):
                self.resolve()
        with self.assertRaises(DependencyUnavailable):
            self.service.disable_principal(ALICE)

    def test_constraint_failure_caught_cannot_commit_partial_state(self):
        self.add()
        with self.store.begin(self.scope) as tx:
            value = tx.memberships.organization(ALICE.principal_id)
            tx.memberships.save_organization(value.revoke(value.version), value.version)
            with self.assertRaises(ConcurrencyConflict):
                tx.memberships.add_organization(value)
            with self.assertRaises(InvariantViolation):
                tx.evidence("invalid.commit", ALICE)
        with self.store.begin(self.scope) as tx:
            self.assertEqual(
                tx.memberships.organization(ALICE.principal_id).status, MembershipStatus.ACTIVE
            )

    def test_direct_assignment_workspace_mismatch_rejected(self):
        self.add()
        self.permit("membership.add", self.workscope)
        self.service.add_workspace(ALICE, self.workscope, ALICE)
        role = self.role(("workspace.manage",), self.workscope)
        with self.assertRaises(DBAPIError) as failure, self.engine.begin() as connection:
            connection.execute(
                text("SELECT set_config('eaag.organization_id',:org,true)"), {"org": self.org.value}
            )
            connection.execute(
                text(
                    "INSERT INTO governance.assignments(organization_id,assignment_id,principal_id,"
                    "principal_type,role_id,scope_type,workspace_id,version,status,inheritance_scope) "
                    "VALUES (:org,'invalid-workspace',:pid,'human-user',:role,'workspace',:ws,1,'active','self')"
                ),
                {
                    "org": self.org.value,
                    "pid": ALICE.principal_id,
                    "role": role.role_id,
                    "ws": "foreign-workspace",
                },
            )
        self.assertEqual(failure.exception.orig.sqlstate, "23514")

    def test_direct_membership_reactivation_rejected(self):
        self.add()
        self.permit("membership.revoke")
        self.service.revoke_membership(ALICE, self.scope, ALICE.principal_id, ConcurrencyVersion(1))
        with self.assertRaises(DBAPIError) as failure, self.engine.begin() as connection:
            connection.execute(
                text("SELECT set_config('eaag.organization_id',:org,true)"), {"org": self.org.value}
            )
            connection.execute(
                text(
                    "UPDATE organization.organization_memberships SET status='active',version=3 "
                    "WHERE organization_id=:org AND principal_id=:pid"
                ),
                {"org": self.org.value, "pid": ALICE.principal_id},
            )
        self.assertEqual(failure.exception.orig.sqlstate, "23514")
