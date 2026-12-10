"""Mocked gate orchestration; actual transaction durability requires PostgreSQL tests."""

import unittest
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

from audit_fixtures import ORG_A
from eaag_application.audit.ports import ScopedDeliveryStatus
from eaag_domain.errors import DependencyUnavailable
from eaag_persistence.audit_integrity import PostgresIntegrityDeliveryStore
from test_audit_integrity_barrier import history_row, linked_rows


class AuditIntegrityGateAdapterTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.store = MagicMock()
        self.store.organization_id = ORG_A
        self.connection = MagicMock()
        self.gated = PostgresIntegrityDeliveryStore(self.store)

        @contextmanager
        def transaction(engine, role):
            self.events.append("begin")
            self.assertIs(engine, self.store.delivery)
            self.assertEqual(role, "eaag_s06_dispatch")
            try:
                yield self.connection
            except Exception:
                self.events.append("rollback")
                raise
            else:
                self.events.append("commit")

        self.store.transaction.side_effect = transaction
        self.lock = self.enterContext(patch.object(self.gated, "_lock", return_value=False))
        self.page = self.enterContext(patch.object(self.gated, "_page"))
        self.transition = self.enterContext(patch.object(self.gated, "_transition_on", return_value=True))
        self.latch = self.enterContext(patch.object(self.gated, "_latch"))

    def test_scan_and_claim_use_same_connection_before_commit(self):
        self.page.return_value = linked_rows(2)
        decision = self.gated.claim_verified_next("nonce", 30)
        self.assertIs(decision.status, ScopedDeliveryStatus.CLAIMED)
        self.assertEqual(decision.claim.record.sequence, 1)
        self.lock.assert_called_once_with(self.connection)
        self.page.assert_called_once_with(self.connection, 0, 64)
        self.transition.assert_called_once_with(self.connection, "event-0", "nonce", "claim", None, 30)
        self.assertEqual(self.events, ["begin", "commit"])

    def test_existing_latch_denies_before_any_history_read_or_claim(self):
        self.lock.return_value = True
        self.assertIs(self.gated.claim_verified_next("nonce", 30).status, ScopedDeliveryStatus.BLOCKED)
        self.page.assert_not_called()
        self.transition.assert_not_called()

    def test_latch_commits_before_conditional_quarantine(self):
        self.page.return_value = [history_row(integrity_digest="0" * 64)]

        def quarantine(*_):
            self.assertEqual(self.events, ["begin", "commit"])
            self.latch.assert_called_once()
            return True

        self.store.quarantine.side_effect = quarantine
        result = self.gated.claim_verified_next("nonce", 30)
        self.assertIs(result.status, ScopedDeliveryStatus.BLOCKED)
        self.assertTrue(result.quarantined)
        self.transition.assert_not_called()

    def test_failed_quarantine_cannot_report_success_or_undo_committed_latch(self):
        self.page.return_value = [history_row(integrity_digest="0" * 64)]
        self.store.quarantine.return_value = False
        with self.assertRaisesRegex(DependencyUnavailable, "quarantine not established"):
            self.gated.claim_verified_next("nonce", 30)
        self.assertEqual(self.events, ["begin", "commit"])
        self.latch.assert_called_once()
        self.transition.assert_not_called()

    def test_claimed_or_acked_invalid_record_blocks_without_claim_fabrication(self):
        for state in ("claimed", "acked"):
            self.page.return_value = [history_row(state=state, integrity_digest="0" * 64)]
            decision = self.gated.claim_verified_next("nonce", 30)
            self.assertIs(decision.status, ScopedDeliveryStatus.BLOCKED)
            self.assertFalse(decision.quarantined)
        self.store.quarantine.assert_not_called()
        self.transition.assert_not_called()

    def test_current_history_and_database_nonce_gate_required_for_authorization(self):
        self.page.return_value = linked_rows(1)
        claim = self.gated.claim_verified_next("nonce", 30).claim
        self.page.return_value[0]["delivery_state"] = "claimed"
        self.connection.execute.return_value.scalar_one.return_value = False
        self.assertIs(self.gated.authorize_claimed(claim).status, ScopedDeliveryStatus.STALE)
        self.connection.execute.return_value.scalar_one.return_value = True
        self.assertIs(self.gated.authorize_claimed(claim).status, ScopedDeliveryStatus.AUTHORIZED)
        self.assertEqual(self.events, ["begin", "commit"] * 3)
        self.assertIn("audit.dispatch_ready", str(self.connection.execute.call_args.args[0]))
