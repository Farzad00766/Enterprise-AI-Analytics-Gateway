"""Organization discovery policy ordering; no SQL, services or infrastructure."""

import unittest
from unittest.mock import MagicMock

from eaag_application.coordination.organization_management import ManagementService, Page
from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.identity import SecretText
from eaag_domain.policy import Effect, Evaluation
from eaag_domain.values import OrganizationId


class PrincipalDiscoveryPolicy(unittest.TestCase):
    def setUp(self):
        self.store = MagicMock()
        self.tx = self.store.begin.return_value.__enter__.return_value
        self.service = ManagementService(self.store, MagicMock())
        self.token = SecretText("synthetic-session-only")
        self.scope = Scope("organization", OrganizationId("org-a"))

    def test_denial_precedes_principal_read(self):
        self.tx.decide.return_value = Evaluation(Effect.DENY, "no-scoped-permit")
        with self.assertRaises(AuthorizationDenied):
            self.service.discover_principals(self.token, self.scope, Page())
        self.tx.principal_candidates.assert_not_called()

    def test_other_org_never_reuses_previous_org_authorization(self):
        self.tx.decide.return_value = Evaluation(Effect.ALLOW, "isolated-scoped-permit")
        self.tx.principal_candidates.return_value = ((), 0)
        self.service.discover_principals(self.token, self.scope, Page())
        self.tx.principal_candidates.reset_mock()
        self.tx.decide.return_value = Evaluation(Effect.DENY, "no-scoped-permit")
        other = Scope("organization", OrganizationId("org-b"))
        with self.assertRaises(AuthorizationDenied):
            self.service.discover_principals(self.token, other, Page())
        self.tx.principal_candidates.assert_not_called()

    def test_explicit_create_permission_is_requested_for_exact_org(self):
        self.tx.decide.return_value = Evaluation(Effect.ALLOW, "isolated-scoped-permit")
        self.tx.principal_candidates.return_value = ((), 0)
        self.assertEqual(self.service.discover_principals(self.token, self.scope, Page()), ((), 0))
        self.tx.decide.assert_called_once_with("workspace.create", self.scope, recovery=False)
        self.tx.principal_candidates.assert_called_once_with(self.scope, Page())

    def test_invalid_queries_fail_before_acquisition(self):
        for scope, page in (
            (Scope("platform"), Page()),
            (self.scope, Page(limit=26)),
            (self.scope, Page(status="active")),
            (self.scope, Page(search="\x7f")),
        ):
            with self.subTest(scope=scope, page=page), self.assertRaises(InvalidValue):
                self.service.discover_principals(self.token, scope, page)
        self.store.begin.assert_not_called()
