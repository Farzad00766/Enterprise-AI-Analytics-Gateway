"""Audit application service tests: mandatory intent, capacity, identity and durable chaining."""

import unittest
from dataclasses import replace

from audit_fixtures import event, fixture, issue
from eaag_domain.errors import DependencyUnavailable, InvalidValue, InvariantViolation


class AuditServiceTests(unittest.TestCase):
    def test_append_intent_records_immutable_chained_record(self):
        f = fixture()
        first = issue(f)
        second = issue(f)
        self.assertEqual(first.sequence, 1)
        self.assertEqual(second.sequence, 2)
        self.assertEqual(second.previous_digest, first.integrity_digest)
        self.assertEqual(f.store.committed_count(), 2)
        self.assertEqual(f.store.committed(first.event.audit_event_id).sequence, 1)

    def test_non_event_input_rejected(self):
        f = fixture()
        with self.assertRaises(InvalidValue):
            f.service.append_intent({"action": "membership.edit"})

    def test_duplicate_identity_with_same_content_is_idempotent(self):
        f = fixture()
        value = event()
        first = f.service.append_intent(value)
        replay = f.service.append_intent(value)
        self.assertEqual(first, replay)
        self.assertEqual(f.store.committed_count(), 1)

    def test_duplicate_identity_with_conflicting_content_rejected(self):
        f = fixture()
        value = event()
        f.service.append_intent(value)
        with self.assertRaises(InvariantViolation):
            f.service.append_intent(replace(value, reason_code="changed"))

    def test_capacity_exhaustion_fails_closed(self):
        f = fixture(max_pending=2)
        f.service.append_intent(event("a"))
        f.service.append_intent(event("b"))
        with self.assertRaises(DependencyUnavailable):
            f.service.append_intent(event("c"))
        self.assertEqual(f.store.committed_count(), 2)

    def test_mandatory_intent_is_never_dropped(self):
        f = fixture()
        record = issue(f)
        self.assertIsNotNone(f.store.committed(record.event.audit_event_id))
        self.assertEqual(f.store.pending_count(), 1)

    def test_chain_digest_changes_when_content_changes(self):
        f = fixture()
        first = issue(f)
        second = issue(f, reason_code="different")
        self.assertNotEqual(first.integrity_digest, second.integrity_digest)
        self.assertEqual(second.previous_digest, first.integrity_digest)

    def test_integrity_verifier_detects_mutation(self):
        from eaag_application.audit.service import IntegrityVerifier

        f = fixture()
        record = issue(f)
        verifier = IntegrityVerifier()
        self.assertTrue(verifier.verify(record))
        # Simulate stored-content mutation that did not recompute the digest.
        object.__setattr__(record, "event", replace(record.event, reason_code="tampered"))
        self.assertFalse(verifier.verify(record))
        self.assertFalse(verifier.verify("not-a-record"))
