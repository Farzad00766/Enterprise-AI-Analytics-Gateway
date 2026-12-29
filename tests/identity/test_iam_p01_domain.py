"""P01 pure transition regressions. Authored, not execution evidence."""

import unittest

from eaag_domain.errors import ConcurrencyConflict, InvalidValue, InvariantViolation
from eaag_domain.identity import AccountStatus, IdentityPreferences, Principal
from eaag_domain.organizations import MembershipStatus, OrganizationMembership
from eaag_domain.values import BusinessTimezone, ConcurrencyVersion, OrganizationId, PrincipalReference, PrincipalType, ResourceName


def principal(status=AccountStatus.ACTIVE):
    return Principal(
        PrincipalReference("person-a", PrincipalType.HUMAN_USER),
        ResourceName("Before"), status, ConcurrencyVersion(3),
    )


class P01PrincipalTests(unittest.TestCase):
    def test_regional_preferences_are_versioned_and_do_not_change_authority(self):
        before = principal()
        prefs = IdentityPreferences("fa", BusinessTimezone("Asia/Tehran"))
        after = before.edit_profile(before.display_name, prefs, before.version)
        self.assertEqual(after.preferences, prefs)
        self.assertEqual(after.reference, before.reference)
        self.assertEqual(after.status, before.status)
        self.assertEqual(after.version, ConcurrencyVersion(4))
        with self.assertRaises(InvalidValue):
            IdentityPreferences("unapproved-locale")
    def test_rename_only_changes_profile_and_version(self):
        before = principal()
        after = before.rename(ResourceName("After"), ConcurrencyVersion(3))
        self.assertEqual(after.reference, before.reference)
        self.assertEqual(after.status, before.status)
        self.assertEqual(after.version, ConcurrencyVersion(4))
        self.assertEqual(before.display_name, ResourceName("Before"))

    def test_rename_rejects_stale_untyped_and_unchanged(self):
        with self.assertRaises(ConcurrencyConflict):
            principal().rename(ResourceName("After"), ConcurrencyVersion(2))
        with self.assertRaises(InvalidValue):
            principal().rename("After", ConcurrencyVersion(3))
        with self.assertRaises(InvariantViolation):
            principal().rename(ResourceName("Before"), ConcurrencyVersion(3))

    def test_reactivation_changes_no_identity_or_grants(self):
        before = principal(AccountStatus.DISABLED)
        after = before.reactivate(ConcurrencyVersion(3))
        self.assertEqual(after.status, AccountStatus.ACTIVE)
        self.assertEqual(after.reference, before.reference)
        self.assertEqual(after.display_name, before.display_name)
        self.assertEqual(after.version, ConcurrencyVersion(4))
        self.assertFalse(hasattr(after, "memberships"))
        self.assertFalse(hasattr(after, "roles"))

    def test_reactivation_rejects_active_and_stale(self):
        with self.assertRaises(InvariantViolation):
            principal().reactivate(ConcurrencyVersion(3))
        with self.assertRaises(ConcurrencyConflict):
            principal(AccountStatus.DISABLED).reactivate(ConcurrencyVersion(2))

    def test_membership_suspend_restore_and_independent_revocation(self):
        member = OrganizationMembership(OrganizationId("org-a"), "person-a",
                                        MembershipStatus.ACTIVE, ConcurrencyVersion(1))
        suspended = member.suspend(ConcurrencyVersion(1))
        self.assertEqual(suspended.status, MembershipStatus.SUSPENDED)
        restored = suspended.reactivate(ConcurrencyVersion(2))
        self.assertEqual(restored.status, MembershipStatus.ACTIVE)
        revoked = restored.revoke(ConcurrencyVersion(3))
        with self.assertRaises(InvariantViolation):
            revoked.reactivate(ConcurrencyVersion(4))
