"""Pure membership/Governance invariants and canonical contract parity."""

import json
import unittest
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

from eaag_application.governance.mapping import (
    assignment_contract,
    membership_contract,
    permission_contract,
    role_contract,
)
from eaag_domain.errors import AuthorizationDenied, ConcurrencyConflict, InvalidValue
from eaag_domain.governance import PERMISSIONS, Role, RoleAssignment, Scope, permission
from eaag_domain.organizations import MembershipStatus, OrganizationMembership, WorkspaceMembership
from eaag_domain.values import ConcurrencyVersion, ResourceName
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from slice_fixtures import ALICE, ORG_A, WS_A


class DomainTests(unittest.TestCase):
    def setUp(self):
        self.scope = Scope("organization", ORG_A)
        self.member = OrganizationMembership(
            ORG_A, ALICE.principal_id, MembershipStatus.ACTIVE, ConcurrencyVersion(1)
        )
        self.role = Role(
            "role-test",
            ResourceName("Synthetic"),
            self.scope,
            ("membership.manage",),
            ConcurrencyVersion(1),
        )

    def test_membership_revocation_version_and_identity(self):
        changed = self.member.revoke(self.member.version)
        self.assertEqual(changed.status, MembershipStatus.REVOKED)
        self.assertEqual(changed.version.value, 2)
        with self.assertRaises(FrozenInstanceError):
            self.member.organization_id = ORG_A
        with self.assertRaises(ConcurrencyConflict):
            self.member.revoke(ConcurrencyVersion(2))

    def test_invalid_membership_values(self):
        for values in (
            {"principal_id": "invalid\n"},
            {"organization_id": None},
            {"version": 0},
            {"status": "suspended"},
        ):
            with self.assertRaises(InvalidValue):
                replace(self.member, **values)

    def test_workspace_membership_and_missing_organization(self):
        value = WorkspaceMembership(
            ORG_A, WS_A, ALICE.principal_id, MembershipStatus.ACTIVE, ConcurrencyVersion(1)
        )
        self.assertEqual(value.revoke(value.version).version.value, 2)
        with self.assertRaises(InvalidValue):
            replace(value, organization_id=None)

    def test_unknown_permission_and_scope_escalation(self):
        for item in ("unknown.permission", "*", "organization.create"):
            with self.assertRaises(AuthorizationDenied):
                permission(item, self.scope)
        with self.assertRaises(InvalidValue):
            Scope("platform", ORG_A)
        with self.assertRaises(InvalidValue):
            Scope("workspace", ORG_A)

    def test_role_permissions_duplicate_and_stale(self):
        with self.assertRaises(InvalidValue):
            replace(self.role, permissions=("membership.manage", "membership.manage"))
        with self.assertRaises(ConcurrencyConflict):
            self.role.change(("role.manage",), ConcurrencyVersion(2))
        self.assertEqual(self.role.change(("role.manage",), self.role.version).version.value, 2)

    def test_assignment_immutable_and_revocation(self):
        value = RoleAssignment(
            "assignment-test", ALICE, self.role.role_id, self.scope, ConcurrencyVersion(1)
        )
        with self.assertRaises(FrozenInstanceError):
            value.scope = Scope("platform")
        self.assertEqual(value.revoke(value.version).status, "revoked")

    def test_platform_domain_representation_no_inheritance(self):
        role = Role(
            "synthetic-platform",
            ResourceName("Synthetic only"),
            Scope("platform"),
            ("organization.create",),
            ConcurrencyVersion(1),
        )
        self.assertEqual(role.scope.kind, "platform")
        with self.assertRaises(AuthorizationDenied):
            permission("workspace.manage", self.scope)

    def test_contract_parity_all_models(self):
        root = Path(__file__).resolve().parents[2]
        schema = json.loads((root / "schemas/platform/foundation.schema.json").read_text())
        registry = Registry().with_resource(schema["$id"], Resource.from_contents(schema))
        assignment = RoleAssignment(
            "assignment-test", ALICE, self.role.role_id, self.scope, ConcurrencyVersion(1)
        )
        workspace = WorkspaceMembership(
            ORG_A, WS_A, ALICE.principal_id, MembershipStatus.ACTIVE, ConcurrencyVersion(1)
        )
        values = [
            ("Role", role_contract(self.role)),
            ("RoleAssignment", assignment_contract(assignment)),
            ("OrganizationMembership", membership_contract(self.member)),
            ("WorkspaceMembership", membership_contract(workspace)),
        ]
        values += [("Permission", permission_contract(p)) for p in PERMISSIONS]
        for name, value in values:
            Draft202012Validator(
                {"$ref": schema["$id"] + "#/$defs/" + name}, registry=registry
            ).validate(value)
