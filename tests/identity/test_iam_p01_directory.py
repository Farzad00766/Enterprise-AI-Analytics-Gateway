"""Directory orchestration with explicit spy ports, not a runtime identity store."""

import unittest

from eaag_application.identity.directory import (
    DirectoryPage, DirectoryQuery, IdentityDirectory, IdentitySummary,
)
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.identity import AccountStatus, SecretText
from eaag_domain.organizations import MembershipStatus
from eaag_domain.policy import Effect, Evaluation
from eaag_domain.values import ConcurrencyVersion, OrganizationId, PrincipalReference, PrincipalType, ResourceName


class SpyStore:
    def __init__(self, allowed_scope, page=None):
        self.allowed_scope = allowed_scope
        self.page = page
        self.calls = []
        self.decision = Evaluation(Effect.ALLOW, "isolated-scoped-permit")

    def begin(self, authentication):
        self.calls.append("begin")
        return self

    def __enter__(self):
        return self

    def __exit__(self, *error):
        return None

    def authorize(self, scope):
        self.calls.append("authorize")
        if scope != self.allowed_scope:
            return Evaluation(Effect.DENY, "missing-permission")
        return self.decision

    def visible_page(self, scope, query):
        self.calls.append("query")
        return self.page or DirectoryPage(scope, (), 0, query.offset, query.limit)


class DirectoryTests(unittest.TestCase):
    def setUp(self):
        self.scope = Scope("organization", OrganizationId("org-a"))
        self.store = SpyStore(self.scope)
        self.service = IdentityDirectory(self.store)

    def discover(self, scope=None, query=None):
        return self.service.discover(
            SecretText("test-only"), scope or self.scope, query or DirectoryQuery()
        )

    def test_authorizes_before_any_projection(self):
        self.assertEqual(self.discover().total, 0)
        self.assertEqual(self.store.calls, ["begin", "authorize", "query"])

    def test_foreign_organization_cannot_query_or_count(self):
        with self.assertRaises(AuthorizationDenied):
            self.discover(Scope("organization", OrganizationId("org-b")))
        self.assertNotIn("query", self.store.calls)

    def test_tenant_authority_does_not_grant_platform_directory(self):
        with self.assertRaises(AuthorizationDenied):
            self.discover(Scope("platform"))
        self.assertNotIn("query", self.store.calls)

    def test_every_non_allow_result_denies_before_query(self):
        for effect in (Effect.DENY, Effect.NOT_APPLICABLE, Effect.INDETERMINATE):
            self.store.calls.clear()
            self.store.decision = Evaluation(effect, "missing-permission")
            with self.assertRaises(AuthorizationDenied):
                self.discover()
            self.assertNotIn("query", self.store.calls)

    def test_invalid_decision_denies_before_query(self):
        self.store.decision = True
        with self.assertRaises(AuthorizationDenied):
            self.discover()
        self.assertNotIn("query", self.store.calls)

    def test_adapter_cannot_rebind_requested_scope(self):
        self.store.page = DirectoryPage(Scope("platform"), (), 0, 0, 25)
        with self.assertRaises(DependencyUnavailable):
            self.discover()

    def test_bounded_query_rejects_bool_offsets_controls_and_unknown_sort(self):
        for kwargs in (
            {"offset": True}, {"limit": 26}, {"offset": 10001},
            {"search": "x\n"}, {"search": "x" * 129}, {"sort": "email"},
            {"identity_status": "active"}, {"membership_status": "active"},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(InvalidValue):
                DirectoryQuery(**kwargs)

    def test_platform_query_cannot_claim_membership_filter(self):
        with self.assertRaises(InvalidValue):
            self.discover(Scope("platform"), DirectoryQuery(membership_status=MembershipStatus.ACTIVE))
        self.assertEqual(self.store.calls, [])

    def test_identity_and_membership_state_remain_independent(self):
        item = IdentitySummary(
            PrincipalReference("person-a", PrincipalType.HUMAN_USER),
            ResourceName("Person"), AccountStatus.DISABLED, ConcurrencyVersion(4),
            MembershipStatus.ACTIVE, ConcurrencyVersion(2),
        )
        self.store.page = DirectoryPage(self.scope, (item,), 1, 0, 25)
        self.assertEqual(self.discover().items[0].identity_status, AccountStatus.DISABLED)
        self.assertEqual(item.membership_status, MembershipStatus.ACTIVE)

    def test_projection_rejects_missing_membership_and_unfiltered_total(self):
        with self.assertRaises(InvalidValue):
            DirectoryPage(self.scope, (), 20, 0, 25)
        item = IdentitySummary(
            PrincipalReference("person-a", PrincipalType.HUMAN_USER),
            ResourceName("Person"), AccountStatus.ACTIVE, ConcurrencyVersion(1),
        )
        with self.assertRaises(InvalidValue):
            DirectoryPage(self.scope, (item,), 1, 0, 25)
