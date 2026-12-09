"""Deterministic owning-port tests, not PostgreSQL isolation/concurrency evidence."""

import unittest
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace

from eaag_application.governance.ports import MutationDecision
from eaag_application.governance.service import AccessService
from eaag_application.testing.access import SyntheticAccessAuthority
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvariantViolation
from eaag_domain.governance import Role, RoleAssignment, Scope
from eaag_domain.organizations import MembershipStatus, OrganizationMembership, WorkspaceMembership
from eaag_domain.values import ConcurrencyVersion, OrganizationId, ResourceName
from eaag_persistence.coordination import AccessParticipant
from slice_fixtures import ALICE, AT, BOB, ORG_A, WS_A

ORG = Scope("organization", ORG_A)
WORK = Scope("workspace", ORG_A, WS_A)


class Roles:
    def __init__(self, state, scope, *, leak=False):
        self.state, self.scope, self.leak = state, scope, leak

    def role(self, ref):
        value = self.state.roles.get(ref)
        return value if value and value.scope == self.scope else None

    def assignments(self, principal_id=None):
        return tuple(
            a
            for a in self.state.assignments.values()
            if (self.leak or a.scope == self.scope)
            and (principal_id is None or a.principal.principal_id == principal_id)
        )

    def assignment(self, ref):
        return next((a for a in self.assignments() if a.assignment_id == ref), None)

    def save_role(self, value, expected):
        self.state.roles[value.role_id].version.require(expected)
        self.state.roles[value.role_id] = value

    def save_assignment(self, value, expected):
        self.state.assignments[value.assignment_id].version.require(expected)
        self.state.assignments[value.assignment_id] = value


class Members:
    def __init__(self, state):
        self.state = state

    def organization(self, ref):
        return self.state.org_members.get(ref)

    def workspace(self, ws, ref):
        return self.state.ws_members.get((ws, ref))

    def save_organization(self, value, expected):
        self.state.org_members[value.principal_id].version.require(expected)
        self.state.org_members[value.principal_id] = value

    def save_workspace(self, value, expected):
        key = (value.workspace_id, value.principal_id)
        self.state.ws_members[key].version.require(expected)
        self.state.ws_members[key] = value


class Transaction:
    def __init__(self, store, scope):
        self.store, self.scope = store, scope
        self.state = deepcopy(store.state)
        self.memberships = Members(self.state)
        self.roles = Roles(self.state, scope)
        self.requested = False

    def __enter__(self):
        self.store.current = self
        return self

    def __exit__(self, kind, error, traceback):
        if kind is None and self.requested:
            self.store.state = self.state
        self.store.current = None

    def required_coverage(self):
        return self.state.required

    @property
    def organization_coverage_roles(self):
        if self.store.unavailable:
            raise DependencyUnavailable("Coverage information unavailable")
        return Roles(self.state, Scope("organization", self.scope.organization_id), leak=True)

    def commit_isolated(self):
        self.requested = True

    def evidence(self, action, actor):
        self.state.audit.append(action)


class Store:
    current = None
    unavailable = False

    def __init__(self):
        role = Role(
            "admin", ResourceName("Synthetic"), ORG, ("membership.manage",), ConcurrencyVersion(1)
        )
        assignment = RoleAssignment(
            "admin-assignment", ALICE, role.role_id, ORG, ConcurrencyVersion(1)
        )
        self.state = SimpleNamespace(
            required=frozenset({"membership.manage"}),
            roles={role.role_id: role},
            assignments={assignment.assignment_id: assignment},
            active={ALICE: True, BOB: True},
            org_members={
                p.principal_id: OrganizationMembership(
                    ORG_A, p.principal_id, MembershipStatus.ACTIVE, ConcurrencyVersion(1)
                )
                for p in (ALICE, BOB)
            },
            ws_members={
                (WS_A, p.principal_id): WorkspaceMembership(
                    ORG_A, WS_A, p.principal_id, MembershipStatus.ACTIVE, ConcurrencyVersion(1)
                )
                for p in (ALICE, BOB)
            },
            audit=[],
        )

    def begin(self, scope):
        return Transaction(self, scope)

    def principal_active(self, principal):
        state = self.current.state if self.current else self.state
        return state.active.get(principal, False)

    def scope_active(self, scope):
        return scope.organization_id == ORG_A


class ScopeAwareContinuityTests(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.authority = SyntheticAccessAuthority(audit_available=True)
        self.service = AccessService(
            self.store, self.store, self.authority, self.authority, SimpleNamespace(now=lambda: AT)
        )

    def allow(self, action, scope=WORK, permissions=frozenset()):
        self.authority.decisions[(ALICE, action, scope, permissions)] = MutationDecision(
            True, permissions
        )

    def revoke(self, scope=WORK, target=BOB):
        self.service.revoke_membership(ALICE, scope, target.principal_id, ConcurrencyVersion(1))

    def continuity_denied(self):
        return self.assertRaisesRegex(
            InvariantViolation, "^Last effective administrative coverage cannot be removed$"
        )

    def assert_workspace_unchanged(self):
        value = self.store.state.ws_members[(WS_A, BOB.principal_id)]
        self.assertEqual((value.status, value.version.value), (MembershipStatus.ACTIVE, 1))
        self.assertEqual(self.store.state.audit, [])

    def test_workspace_mutation_evaluates_existing_organization_coverage(self):
        self.allow("membership.revoke")
        self.revoke()
        state = self.store.state
        self.assertEqual(
            state.ws_members[(WS_A, BOB.principal_id)].status, MembershipStatus.REVOKED
        )
        self.assertEqual(state.ws_members[(WS_A, BOB.principal_id)].version.value, 2)
        self.assertEqual(state.org_members[BOB.principal_id].status, MembershipStatus.ACTIVE)
        self.assertEqual(state.org_members[BOB.principal_id].version.value, 1)
        self.assertEqual(state.audit, ["membership.revoke"])

    def test_organization_last_administrator_still_denies_and_rolls_back(self):
        self.allow("membership.revoke", ORG)
        with self.assertRaisesRegex(
            InvariantViolation, "^Last effective administrative coverage cannot be removed$"
        ):
            self.revoke(ORG, ALICE)
        self.assertEqual(
            self.store.state.org_members[ALICE.principal_id].status, MembershipStatus.ACTIVE
        )
        self.assertEqual(self.store.state.audit, [])

    def test_missing_coverage_assignment_denies_workspace_mutation(self):
        self.store.state.assignments.clear()
        self.allow("membership.revoke")
        with self.continuity_denied():
            self.revoke()
        self.assert_workspace_unchanged()

    def test_foreign_assignment_cannot_satisfy_organization_coverage(self):
        old = self.store.state.assignments["admin-assignment"]
        self.store.state.assignments[old.assignment_id] = replace(
            old, scope=Scope("organization", OrganizationId("foreign"))
        )
        self.allow("membership.revoke")
        with self.continuity_denied():
            self.revoke()
        self.assert_workspace_unchanged()

    def test_workspace_assignment_cannot_satisfy_organization_coverage(self):
        old = self.store.state.assignments["admin-assignment"]
        self.store.state.assignments[old.assignment_id] = replace(old, scope=WORK)
        self.allow("membership.revoke")
        with self.continuity_denied():
            self.revoke()
        self.assert_workspace_unchanged()

    def test_inactive_candidate_cannot_satisfy_coverage(self):
        self.store.state.assignments["admin-assignment"] = replace(
            self.store.state.assignments["admin-assignment"], principal=BOB
        )
        self.store.state.active[BOB] = False
        self.allow("membership.revoke")
        with self.continuity_denied():
            self.revoke()
        self.assert_workspace_unchanged()

    def test_revoked_organization_membership_cannot_satisfy_coverage(self):
        old = self.store.state.org_members[ALICE.principal_id]
        self.store.state.org_members[ALICE.principal_id] = old.revoke(old.version)
        self.allow("membership.revoke")
        with self.continuity_denied():
            self.revoke()
        self.assert_workspace_unchanged()

    def test_revoked_assignment_cannot_satisfy_coverage(self):
        old = self.store.state.assignments["admin-assignment"]
        self.store.state.assignments[old.assignment_id] = old.revoke(old.version)
        self.allow("membership.revoke")
        with self.continuity_denied():
            self.revoke()
        self.assert_workspace_unchanged()

    def test_unknown_required_permission_cannot_satisfy_coverage(self):
        self.store.state.required = frozenset({"unknown.permission"})
        self.allow("membership.revoke")
        with self.continuity_denied():
            self.revoke()
        self.assert_workspace_unchanged()

    def test_coverage_never_substitutes_for_exact_mutation_authority(self):
        self.allow("membership.revoke", ORG)
        with self.assertRaises(AuthorizationDenied):
            self.revoke()
        self.assert_workspace_unchanged()

    def test_unavailable_coverage_view_does_not_commit(self):
        self.store.unavailable = True
        self.allow("membership.revoke")
        with self.assertRaises(DependencyUnavailable):
            self.revoke()
        self.assert_workspace_unchanged()

    def test_audit_failure_rolls_back_valid_workspace_revocation(self):
        self.allow("membership.revoke")
        self.authority.audit_available = False
        with self.assertRaises(DependencyUnavailable):
            self.revoke()
        self.assert_workspace_unchanged()

    def test_required_role_permission_removal_still_rolls_back(self):
        self.allow("role.change", ORG, frozenset({"role.manage"}))
        with self.continuity_denied():
            self.service.change_role(ALICE, ORG, "admin", ("role.manage",), ConcurrencyVersion(1))
        self.assertEqual(self.store.state.roles["admin"].permissions, ("membership.manage",))
        self.assertEqual(self.store.state.roles["admin"].version.value, 1)

    def test_required_assignment_revocation_still_rolls_back(self):
        self.allow("role.revoke", ORG, frozenset({"membership.manage"}))
        with self.continuity_denied():
            self.service.revoke_assignment(ALICE, ORG, "admin-assignment", ConcurrencyVersion(1))
        self.assertEqual(self.store.state.assignments["admin-assignment"].status, "active")

    def test_organization_coverage_does_not_grant_workspace_membership_or_candidates(self):
        self.allow("rbac.resolve")
        self.assertEqual(self.service.resolve(ALICE, ALICE, WORK).permissions, frozenset())
        del self.store.state.ws_members[(WS_A, ALICE.principal_id)]
        with self.assertRaises(AuthorizationDenied):
            self.service.resolve(ALICE, ALICE, WORK)

    def test_workspace_coverage_enrollment_remains_unsupported(self):
        required = frozenset({"workspace.manage"})
        self.allow("administration.enroll", WORK, required)
        with self.assertRaises(AuthorizationDenied):
            self.service.enroll_continuity(ALICE, WORK, required)

    def test_adapter_organization_read_view_borrows_same_physical_connection(self):
        connection = object()
        owner = SimpleNamespace(scope=WORK, active=lambda: connection)
        participant = AccessParticipant(owner)
        self.assertIs(participant.organization_coverage_roles.connection, connection)
        self.assertEqual(participant.organization_coverage_roles.scope, ORG)
        self.assertIs(participant.roles.connection, connection)
        self.assertEqual(participant.roles.scope, WORK)
