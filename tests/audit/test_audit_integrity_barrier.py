"""Pure behavioral chain/worker tests. No driver, database, or external transport."""

import copy
import unittest
from dataclasses import replace
from unittest.mock import MagicMock

from audit_fixtures import AT, ORG_A, event
from eaag_application.audit.ports import (
    ScopedDeliveryDecision,
    ScopedDeliveryStatus,
    VerifiedDeliveryClaim,
)
from eaag_application.audit.scoped_delivery import ScopedIntegrityDeliveryWorker, ScopedRunOutcome
from eaag_application.testing.audit import FixedAuditClock, SyntheticAuditReferences, SyntheticTransport
from eaag_domain.audit import DeliveryState, chain_record
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.values import OrganizationId
from eaag_persistence.audit_history import IntegrityBlockReason, assess_history
from test_audit_integrity_isolation import pending_row


def history_row(event_id="event-a", sequence=1, *, state="pending", reason=None, **changes):
    row = pending_row(event_id, sequence, **changes)
    row.pop("claimed_at")
    row.pop("claim_expires_at")
    row.update(delivery_state=state, last_error_reason=reason)
    return row


def linked_rows(count):
    result = []
    previous = None
    for number in range(count):
        row = history_row("event-" + str(number), 1 + number * 3, previous_digest=previous)
        previous = row["event_payload"]["integrity_digest"]
        result.append(row)
    return result


def assess(rows, bound=4096):
    def fetch(after, limit):
        return [r for r in rows if r["event_payload"]["sequence"] > after][:limit]

    return assess_history(fetch, ORG_A, bound=bound)


class AuditHistoryAssessmentTests(unittest.TestCase):
    def test_empty_history_is_not_a_claim(self):
        result = assess([])
        self.assertIsNone(result.earliest)
        self.assertIsNone(result.fault)
        self.assertFalse(result.bound_exceeded)

    def test_valid_history_global_sequence_gaps_and_all_states(self):
        rows = linked_rows(3)
        rows[0]["delivery_state"] = "acked"
        result = assess(rows)
        self.assertIsNone(result.fault)
        self.assertEqual(result.earliest.record.sequence, 4)
        self.assertIs(result.earliest.state, DeliveryState.PENDING)

    def test_valid_multi_page_history_includes_last_page(self):
        rows = linked_rows(130)
        for row in rows[:-1]:
            row["delivery_state"] = "acked"
        result = assess(rows)
        self.assertEqual(result.earliest.record.sequence, 388)
        self.assertIsNone(result.fault)

    def test_invalid_middle_blocks_even_earlier_healthy_candidate(self):
        rows = linked_rows(3)
        rows[1]["event_payload"]["integrity_digest"] = "0" * 64
        result = assess(rows)
        self.assertIsNone(result.earliest)
        self.assertEqual(result.fault.reason, IntegrityBlockReason.RECORD)
        self.assertEqual(result.fault.identity.audit_event_id, "event-1")
        self.assertTrue(result.fault.can_quarantine_pending)

    def test_acknowledged_corruption_is_detected_without_terminal_mutation(self):
        rows = linked_rows(2)
        rows[0]["delivery_state"] = "acked"
        rows[0]["event_payload"]["integrity_digest"] = "0" * 64
        fault = assess(rows).fault
        self.assertEqual(fault.reason, IntegrityBlockReason.RECORD)
        self.assertFalse(fault.can_quarantine_pending)

    def test_claimed_corruption_is_not_quarantinable_without_nonce(self):
        row = history_row(state="claimed", integrity_digest="0" * 64)
        self.assertFalse(assess([row]).fault.can_quarantine_pending)

    def test_valid_digest_broken_link_blocks_chain(self):
        rows = linked_rows(2)
        rows[1]["event_payload"]["previous_digest"] = "a" * 64
        result = assess(rows)
        self.assertEqual(result.fault.reason, IntegrityBlockReason.LINK)
        self.assertTrue(result.fault.can_quarantine_pending)

    def test_non_null_first_predecessor_is_not_an_accepted_checkpoint(self):
        self.assertEqual(
            assess([history_row(previous_digest="f" * 64)]).fault.reason,
            IntegrityBlockReason.LINK,
        )

    def test_historical_integrity_quarantine_blocks_even_if_record_reconstructs(self):
        row = history_row(state="quarantined", reason="integrity-verification-failed")
        fault = assess([row]).fault
        self.assertEqual(fault.reason, IntegrityBlockReason.HISTORICAL)
        self.assertFalse(fault.can_quarantine_pending)

    def test_other_quarantine_is_earliest_unresolved_not_chain_corruption(self):
        rows = linked_rows(2)
        rows[0].update(delivery_state="quarantined", last_error_reason="retry-limit-exceeded")
        result = assess(rows)
        self.assertIsNone(result.fault)
        self.assertIs(result.earliest.state, DeliveryState.QUARANTINED)

    def test_unknown_representation_blocks_without_corruption_quarantine(self):
        fault = assess([history_row(schema_version="v-next")]).fault
        self.assertEqual(fault.reason, IntegrityBlockReason.UNSUPPORTED)
        self.assertFalse(fault.can_quarantine_pending)

    def test_missing_outbox_is_detected_instead_of_skipped(self):
        row = history_row()
        row.update(delivery_state=None, attempts=None)
        fault = assess([row]).fault
        self.assertEqual(fault.reason, IntegrityBlockReason.OUTBOX)
        self.assertFalse(fault.can_quarantine_pending)

    def test_exact_bound_is_eligible_but_sentinel_blocks_excess_history(self):
        rows = linked_rows(3)
        self.assertIsNotNone(assess(rows, 3).earliest)
        result = assess(rows, 2)
        self.assertTrue(result.bound_exceeded)
        self.assertIsNone(result.earliest)
        self.assertIsNone(result.fault)

    def test_later_page_corruption_still_withholds_earliest(self):
        rows = linked_rows(65)
        rows[-1]["event_payload"]["integrity_digest"] = "0" * 64
        result = assess(rows)
        self.assertIsNone(result.earliest)
        self.assertEqual(result.fault.identity.sequence, 193)

    def test_foreign_identity_cannot_create_fault_for_local_scope(self):
        with self.assertRaises(AuthorizationDenied):
            assess([history_row(organization_id="foreign")])

    def test_malformed_projection_is_dependency_failure_not_record_corruption(self):
        row = history_row()
        row["unexpected"] = "not-exposed"
        with self.assertRaises(DependencyUnavailable):
            assess([row])

    def test_duplicate_identity_or_nonmonotonic_page_is_rejected(self):
        a, b = linked_rows(2)
        b["event_payload"]["audit_event_id"] = a["event_payload"]["audit_event_id"]
        with self.assertRaises(DependencyUnavailable):
            assess([a, b])
        with self.assertRaises(DependencyUnavailable):
            assess_history(lambda _after, _limit: [a, copy.deepcopy(a)], ORG_A)

    def test_fetch_error_propagates_as_infrastructure_failure(self):
        def unavailable(_after, _limit):
            raise DependencyUnavailable("synthetic dependency unavailable")

        with self.assertRaises(DependencyUnavailable):
            assess_history(unavailable, ORG_A)


class ScopedIntegrityDeliveryWorkerTests(unittest.TestCase):
    def setUp(self):
        self.store = MagicMock()
        self.store.organization_id = ORG_A
        self.store.recover_stale.return_value = 0
        self.store.acknowledge.return_value = True
        self.transport = SyntheticTransport()
        self.claim = VerifiedDeliveryClaim(chain_record(event("event-a"), 1, None), "delivery-attempt-1")
        self.worker = ScopedIntegrityDeliveryWorker(
            self.store, self.transport, FixedAuditClock(AT), SyntheticAuditReferences(), batch_limit=2
        )

    def prepare(self):
        self.store.claim_verified_next.side_effect = [
            ScopedDeliveryDecision(ScopedDeliveryStatus.CLAIMED, self.claim),
            ScopedDeliveryDecision(ScopedDeliveryStatus.EMPTY),
        ]
        self.store.authorize_claimed.return_value = ScopedDeliveryDecision(
            ScopedDeliveryStatus.AUTHORIZED, self.claim
        )

    def test_authorized_current_claim_delivers_then_acknowledges(self):
        self.prepare()
        result = self.worker.run()
        self.assertEqual(result.delivered, 1)
        self.assertIs(result.outcome, ScopedRunOutcome.EMPTY)
        self.assertEqual(self.transport.sent, [self.claim.record.event])
        self.store.authorize_claimed.assert_called_once_with(self.claim)
        self.store.acknowledge.assert_called_once_with("event-a", "delivery-attempt-1")

    def test_durable_block_denies_send_and_reports_actual_quarantine(self):
        self.store.claim_verified_next.return_value = ScopedDeliveryDecision(
            ScopedDeliveryStatus.BLOCKED, quarantined=True
        )
        result = self.worker.run()
        self.assertEqual((result.delivered, result.quarantined), (0, 1))
        self.assertIs(result.outcome, ScopedRunOutcome.BLOCKED)
        self.assertEqual(self.transport.sent, [])
        self.store.authorize_claimed.assert_not_called()
        self.store.acknowledge.assert_not_called()

    def test_block_after_claim_but_before_final_authorization_never_sends(self):
        self.prepare()
        self.store.authorize_claimed.return_value = ScopedDeliveryDecision(ScopedDeliveryStatus.BLOCKED)
        self.assertIs(self.worker.run().outcome, ScopedRunOutcome.BLOCKED)
        self.assertEqual(self.transport.sent, [])
        self.store.acknowledge.assert_not_called()

    def test_stale_nonce_or_lease_after_claim_never_sends(self):
        self.prepare()
        self.store.authorize_claimed.return_value = ScopedDeliveryDecision(ScopedDeliveryStatus.STALE)
        self.assertIs(self.worker.run().outcome, ScopedRunOutcome.STALE)
        self.assertEqual(self.transport.sent, [])

    def test_bound_and_ordering_denials_are_not_corruption_success(self):
        for status in (ScopedDeliveryStatus.HISTORY_LIMIT, ScopedDeliveryStatus.WAITING):
            self.store.claim_verified_next.return_value = ScopedDeliveryDecision(status)
            result = self.worker.run()
            self.assertEqual(result.outcome.value, status.value)
            self.assertEqual(result.quarantined, 0)
        self.assertEqual(self.transport.sent, [])

    def test_replaced_claim_cannot_be_authorized_by_different_record_or_nonce(self):
        self.prepare()
        self.store.authorize_claimed.return_value = ScopedDeliveryDecision(
            ScopedDeliveryStatus.AUTHORIZED, replace(self.claim, attempt_id="other-nonce")
        )
        with self.assertRaises(DependencyUnavailable):
            self.worker.run()
        self.assertEqual(self.transport.sent, [])

    def test_scope_change_denied_before_effect(self):
        self.store.organization_id = OrganizationId("foreign")
        with self.assertRaises(AuthorizationDenied):
            self.worker.run()
        self.store.recover_stale.assert_not_called()
        self.assertEqual(self.transport.sent, [])

    def test_failed_transport_stops_without_ack_or_later_claim(self):
        self.prepare()
        self.transport.succeed = False
        self.assertIs(self.worker.run().outcome, ScopedRunOutcome.TRANSPORT_FAILED)
        self.store.acknowledge.assert_not_called()
        self.store.claim_verified_next.assert_called_once()

    def test_failed_ack_stops_without_claiming_later_record(self):
        self.prepare()
        self.store.acknowledge.return_value = False
        result = self.worker.run()
        self.assertEqual(result.delivered, 0)
        self.assertIs(result.outcome, ScopedRunOutcome.ACK_UNCONFIRMED)
        self.store.claim_verified_next.assert_called_once()

    def test_invalid_decision_envelope_is_rejected(self):
        with self.assertRaises(InvalidValue):
            ScopedDeliveryDecision(ScopedDeliveryStatus.CLAIMED)
        with self.assertRaises(InvalidValue):
            ScopedDeliveryDecision(ScopedDeliveryStatus.EMPTY, self.claim)
