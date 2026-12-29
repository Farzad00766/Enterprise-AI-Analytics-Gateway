"""Typed P01 mutation and safe fingerprint contracts; no runtime operations."""

import unittest
from dataclasses import replace

from eaag_application.identity.management import IdentityCommand, authority_action, parse_scope
from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import ConcurrencyVersion, OrganizationId, ResourceName


class P01CommandContracts(unittest.TestCase):
    def test_creation_has_no_revision_or_implicit_membership(self):
        command = IdentityCommand("op-a", "identity.create", Scope("platform"),
                                  "person-a", None, ResourceName("Person"))
        self.assertFalse(hasattr(command, "password"))
        self.assertFalse(hasattr(command, "memberships"))
        self.assertEqual(len(command.fingerprint()), 64)
        with self.assertRaises(InvalidValue):
            replace(command, expected=ConcurrencyVersion(1))

    def test_profile_update_requires_revision_and_typed_name(self):
        with self.assertRaises(InvalidValue):
            IdentityCommand("op-a", "identity.update", Scope("platform"),
                            "person-a", None, ResourceName("Person"))

    def test_tenant_scope_cannot_authorize_platform_lifecycle(self):
        with self.assertRaises(AuthorizationDenied):
            authority_action("identity.suspend", Scope("organization", OrganizationId("org-a")))

    def test_scope_and_extra_fields_are_not_authority(self):
        for value in ({"type": "platform", "organizationId": "org-a"},
                      {"type": []}, {"type": "organization"}, {"type": "platform", "role": "admin"}):
            with self.assertRaises(InvalidValue):
                parse_scope(value)
