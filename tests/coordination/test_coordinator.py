"""Pure orchestration failure semantics; never evidence of PostgreSQL atomicity."""

import unittest
from contextlib import contextmanager
from unittest.mock import Mock

from eaag_application.coordination.service import ActualInitialGrant, BorrowedStore, Coordinator
from eaag_application.governance.ports import MutationDecision
from eaag_application.identity.eligibility import PrincipalEligibility
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvariantViolation
from eaag_domain.governance import Scope
from eaag_domain.identity import AccountStatus
from eaag_domain.values import ConcurrencyVersion
from slice_fixtures import ALICE, BOB, ORG_A


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.tx = Mock()
        self.tx.principal_eligibility.side_effect = lambda p: PrincipalEligibility(
            p, AccountStatus.ACTIVE, ConcurrencyVersion(1)
        )
        self.closed = False

        @contextmanager
        def begin(scope):
            try:
                yield self.tx
            finally:
                self.closed = True

        self.store = Mock(begin=begin)
        self.operator = Mock()
        self.operator.permit.return_value = True
        self.audit = Mock()
        self.audit.stage.return_value = True
        self.authority = Mock()
        self.authority.decide.return_value = MutationDecision(True)
        self.service = Coordinator(
            self.store, self.authority, self.audit, self.audit, self.operator, Mock()
        )

    def test_missing_authority_and_unsupported_obligations_deny(self):
        for value in (None, MutationDecision(), MutationDecision(True, obligations=("unknown",))):
            self.authority.decide.return_value = value
            with self.assertRaises(AuthorizationDenied):
                self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        self.tx.disable.assert_not_called()

    def test_valid_participation_finishes_once(self):
        self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        self.tx.disable.assert_called_once_with(BOB, ConcurrencyVersion(1))
        self.tx.finish.assert_called_once()
        self.assertTrue(self.closed)

    def test_missing_false_malformed_audit_prevents_commit(self):
        for value in (False, None, 1, "true"):
            with self.subTest(value=value):
                self.audit.stage.return_value = value
                with self.assertRaises(DependencyUnavailable):
                    self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
                self.tx.finish.assert_not_called()

    def test_audit_exception_propagates_and_cleans_up(self):
        self.audit.stage.side_effect = RuntimeError("test outage")
        with self.assertRaises(RuntimeError):
            self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        self.tx.finish.assert_not_called()
        self.assertTrue(self.closed)

    def test_operator_and_missing_identity_deny(self):
        self.operator.permit.return_value = None
        with self.assertRaises(AuthorizationDenied):
            self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        self.operator.permit.return_value = True
        self.tx.principal_eligibility.side_effect = None
        self.tx.principal_eligibility.return_value = None
        with self.assertRaises(AuthorizationDenied):
            self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        self.tx.disable.assert_not_called()

    def test_participant_failure_prevents_commit(self):
        self.tx.disable.side_effect = InvariantViolation("coverage")
        with self.assertRaises(InvariantViolation):
            self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        self.tx.finish.assert_not_called()

    def test_commit_failure_propagates_and_cleans_up(self):
        self.tx.finish.side_effect = DependencyUnavailable("commit unavailable")
        with self.assertRaises(DependencyUnavailable):
            self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        self.assertTrue(self.closed)

    def test_borrowed_scope_and_resource_ownership(self):
        bound = BorrowedStore(self.tx, Scope("organization", ORG_A))
        with self.assertRaises(AuthorizationDenied):
            bound.begin(Scope("platform"))
        with self.assertRaises(InvariantViolation):
            bound.close()

    def test_invalid_operation_scope_denies(self):
        with self.assertRaises(AuthorizationDenied):
            self.service.access(Scope("platform"), lambda service: None)

    def test_actual_grant_rejects_missing_participant_and_operator(self):
        grant = ActualInitialGrant(self.operator)
        with self.assertRaises(DependencyUnavailable):
            grant.stage(object(), "initial")
        self.operator.permit.return_value = False
        with self.assertRaises(AuthorizationDenied):
            grant.stage(object(), "initial")

    def test_eligibility_does_not_disclose_credentials(self):
        value = PrincipalEligibility(ALICE, AccountStatus.DISABLED, ConcurrencyVersion(2))
        self.assertFalse(value.active)
        self.assertEqual(set(value.__dataclass_fields__), {"principal", "status", "version"})
