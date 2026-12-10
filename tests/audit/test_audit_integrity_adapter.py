"""Offline PostgreSQL adapter wiring tests: mocked engines, no database connections."""

import unittest
from dataclasses import replace
from unittest.mock import MagicMock, patch

from audit_fixtures import ORG_A
from eaag_application.audit.ports import (
    AuditCandidateIdentity,
    InvalidPersistedAuditCandidate,
    PersistedIntegrityFailure,
)
from eaag_application.audit.service import DeliveryWorker, IntegrityVerifier
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.values import OrganizationId
from eaag_persistence.audit import PostgresAuditStore
from test_audit_integrity_isolation import pending_row


class AuditIntegrityAdapterTests(unittest.TestCase):
    def setUp(self):
        self.engine = MagicMock()
        self.store = PostgresAuditStore(
            self.engine, ORG_A, reader=self.engine, delivery=self.engine
        )
        self.invalid = InvalidPersistedAuditCandidate(
            AuditCandidateIdentity(ORG_A, "event-a", 1), PersistedIntegrityFailure.DIGEST_MISMATCH
        )

    def test_quarantine_uses_existing_pending_transition_without_claim(self):
        with patch.object(self.store, "transition", return_value=True) as transition:
            self.assertIs(self.store.quarantine_invalid(self.invalid), True)
        transition.assert_called_once_with(
            "event-a", "quarantine", reason="integrity-verification-failed"
        )
        self.engine.connect.assert_not_called()

    def test_foreign_candidate_is_denied_before_transition(self):
        foreign = replace(
            self.invalid, identity=AuditCandidateIdentity(OrganizationId("other"), "event-a", 1)
        )
        with patch.object(self.store, "transition") as transition:
            with self.assertRaises(AuthorizationDenied):
                self.store.quarantine_invalid(foreign)
        transition.assert_not_called()

    def test_unknown_version_is_denied_before_transition(self):
        unsupported = replace(
            self.invalid, failure=PersistedIntegrityFailure.UNSUPPORTED_REPRESENTATION
        )
        with patch.object(self.store, "transition") as transition:
            with self.assertRaises(DependencyUnavailable):
                self.store.quarantine_invalid(unsupported)
        transition.assert_not_called()

    def test_actual_adapter_keeps_strict_readback_and_independent_candidate_read(self):
        rows = [pending_row(), pending_row("event-b", 2, integrity_digest="0" * 64)]
        with patch.object(self.store, "_pending_rows", return_value=rows) as pending:
            with self.assertRaises(InvalidValue):
                self.store.pending(2)
            candidates = self.store.pending_candidates(2)
        self.assertEqual(len(candidates), 2)
        self.assertEqual(candidates[1].failure, PersistedIntegrityFailure.DIGEST_MISMATCH)
        self.assertEqual(pending.call_count, 2)

    def test_legacy_delivery_cannot_access_actual_adapter(self):
        transport, clock, refs = MagicMock(), MagicMock(), MagicMock()
        worker = DeliveryWorker(self.store, transport, IntegrityVerifier(), clock, refs)
        with self.assertRaises(DependencyUnavailable):
            worker.run()
        transport.send.assert_not_called()
        self.engine.connect.assert_not_called()
