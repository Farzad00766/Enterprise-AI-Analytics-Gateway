"""Outbox and recovery tests: bounded delivery, retry, quarantine, claim races, stale recovery."""

import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from audit_fixtures import AT, fixture, issue
from eaag_application.testing.audit import later


class OutboxTests(unittest.TestCase):
    def test_successful_delivery_acknowledges(self):
        f = fixture(succeed=True)
        issue(f)
        report = f.worker.run()
        self.assertEqual(
            (report.delivered, report.quarantined, report.remaining_pending), (1, 0, 0)
        )
        self.assertEqual(f.transport.sent[0].audit_event_id, "audit-event-1")
        self.assertEqual(f.store.pending_count(), 0)

    def test_retryable_transport_failure_leaves_claim_to_expire(self):
        f = fixture(succeed=False)
        issue(f)
        report = f.worker.run()
        self.assertEqual((report.delivered, report.quarantined), (0, 0))
        # Failed claim remains claimed until expiry; not quarantined on first failure.
        self.assertEqual(f.store.pending_count(), 0)

    def test_transport_raise_is_a_retryable_failure(self):
        f = fixture(succeed=True)
        f.transport.raise_error = True
        issue(f)
        report = f.worker.run()
        self.assertEqual((report.delivered, report.quarantined), (0, 0))

    def test_stale_claim_recovers_to_pending_then_delivers(self):
        f = fixture(succeed=False)
        issue(f)
        f.worker.run()
        f.clock.at = later(AT, 60)  # claim expired
        report = f.worker.run()
        self.assertEqual(report.recovered, 1)
        f.transport.succeed = True
        f.clock.at = later(AT, 120)  # the second claim now expires too
        final = f.worker.run()
        self.assertEqual(final.delivered, 1)
        self.assertEqual(f.store.pending_count(), 0)

    def test_retry_limit_quarantines(self):
        f = fixture(succeed=False, max_pending=1024)
        f.worker.max_attempts = 3
        issue(f)
        # Advance attempts to the limit through repeated claim-expiry cycles.
        f.worker.run()  # attempt 1 fails
        f.clock.at = later(AT, 60)
        f.worker.run()  # recover, attempt 2 fails
        f.clock.at = later(AT, 120)
        f.worker.run()  # recover, attempt 3 fails
        f.clock.at = later(AT, 180)
        report = f.worker.run()  # recover; attempts>=3 -> quarantine
        self.assertEqual(report.quarantined, 1)
        self.assertEqual(f.store.pending_count(), 0)

    def test_integrity_failure_quarantines(self):
        f = fixture(succeed=True)
        record = issue(f)
        # Simulate stored-content tampering without digest recomputation.
        from dataclasses import replace

        object.__setattr__(record, "event", replace(record.event, reason_code="tampered"))
        f.store._committed[record.event.audit_event_id] = record
        report = f.worker.run()
        self.assertEqual(report.quarantined, 1)

    def test_duplicate_delivery_after_ambiguous_acknowledgment(self):
        from unittest.mock import patch

        f = fixture(succeed=True)
        issue(f)
        # Simulate transport success but acknowledgment failure.
        with patch.object(f.store, "acknowledge", return_value=False):
            report = f.worker.run()
        self.assertEqual(report.delivered, 0)
        # Recovered claim is redelivered; destination sees a duplicate, not a new event id.
        f.clock.at = later(AT, 60)
        final = f.worker.run()
        self.assertEqual(final.delivered, 1)
        self.assertEqual(
            [e.audit_event_id for e in f.transport.sent], ["audit-event-1", "audit-event-1"]
        )

    def test_concurrent_claim_at_most_one_worker_owns(self):
        f = fixture(succeed=True)
        issue(f)
        barrier = Barrier(2, timeout=5)
        results = []

        def run():
            barrier.wait()
            results.append(f.worker.run())

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(run) for _ in range(2)]
            [v.result(timeout=10) for v in futures]
        self.assertEqual(sum(r.delivered for r in results), 1)
        self.assertEqual(len(f.transport.sent), 1)

    def test_acknowledge_wrong_attempt_rejected(self):
        f = fixture(succeed=False)
        issue(f)
        f.worker.run()
        self.assertFalse(f.store.acknowledge("audit-event-1", "wrong-attempt"))

    def test_recover_stale_ignores_fresh_claims(self):
        f = fixture(succeed=False)
        issue(f)
        f.worker.run()
        self.assertEqual(f.store.recover_stale(AT), 0)


class DeliveryBoundsTests(unittest.TestCase):
    def test_invalid_bounds_rejected(self):
        from eaag_application.audit.service import DeliveryWorker
        from eaag_domain.errors import InvalidValue

        f = fixture()
        for kwargs in ({"batch_limit": 0}, {"batch_limit": 257}, {"max_attempts": 0}):
            with self.assertRaises(InvalidValue):
                DeliveryWorker(f.store, f.transport, _verifier(), f.clock, f.references, **kwargs)

    def test_batch_limit_respected(self):
        f = fixture(succeed=True)
        for i in range(5):
            issue(f, event_id=f"audit-event-{i}")
        f.worker.batch_limit = 3
        report = f.worker.run()
        self.assertEqual(report.delivered, 3)
        self.assertEqual(f.store.pending_count(), 2)


def _verifier():
    from eaag_application.audit.service import IntegrityVerifier

    return IntegrityVerifier()
