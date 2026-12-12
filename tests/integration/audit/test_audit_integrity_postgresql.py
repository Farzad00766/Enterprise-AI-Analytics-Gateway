"""Prepared user-only Slice 06.4 isolation fixtures; no connection on import/discovery.

The intentionally bad digest is supplied to the existing restricted append capability
in a fresh synthetic partition. Barrier tests additionally use exact fresh-fixture
predecessor/lease fault injection through the offline migrator; no DDL or historical edits.
Do not enable these tests until the separate Slice 06.4 live handoff is reviewed.
"""

import hashlib
import json
import os
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from eaag_application.audit.isolation import IntegrityIsolationService
from eaag_application.audit.ports import InvalidPersistedAuditCandidate, PersistedIntegrityFailure
from eaag_application.audit.service import DeliveryWorker, IntegrityVerifier
from eaag_application.testing.audit import (
    FixedAuditClock,
    SyntheticAuditReferences,
    SyntheticTransport,
)
from eaag_domain.audit import compute_digest
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId
from eaag_persistence.audit import PostgresAuditStore
from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from slice051_diagnostics import stage
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from test_audit_postgresql import APPEND, sample_event

ROOT = Path(__file__).resolve().parents[3]


@unittest.skipUnless(
    os.environ.get("EAAG_SLICE064_RUN_POSTGRESQL") == "1",
    "User Slice 06.4 PostgreSQL opt-in required",
)
class AuditIntegrityPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("EAAG_AUDIT_FIXTURES_AUTHORIZED") != "1":
            raise AuthorizationDenied("Explicit integrity fixture consent required")
        data = json.loads((ROOT / ".slice02-test/connections.json").read_text())
        if data.get("marker") != MARKER:
            raise AuthorizationDenied("Invalid isolated fixture marker")
        for attribute, key, role in (
            ("writer", "audit", "eaag_s06_audit"),
            ("reader", "audit_read", "eaag_s06_read"),
            ("dispatch", "audit_delivery", "eaag_s06_dispatch"),
            ("migrator", "migrator", "eaag_s02_migrator"),
        ):
            config = TestDatabase(data[key], MARKER, pool_size=4)
            if config.parsed().port != 55432:
                raise AuthorizationDenied("Unexpected disposable fixture port")
            engine = config.engine()
            cls.addClassCleanup(engine.dispose)
            verify_target(engine, role)
            setattr(cls, attribute, engine)
        # Inspect the existing disposable target through the established read-only boundary.
        from audit_lease_validation import inspect

        with cls.migrator.connect() as c:
            c.execute(text("SET TRANSACTION READ ONLY"))
            if os.environ.get("EAAG_SLICE072_RUN_POSTGRESQL") == "1":
                from slice072_catalog import inspect_after

                inspect_after(c)
            elif os.environ.get("EAAG_SLICE064_BARRIER_RUN_POSTGRESQL") == "1":
                from audit_integrity_inspection import inspect_candidate

                inspect_candidate(c)
            else:
                state = inspect(c, "s063_001")
                historical = json.loads(
                    (ROOT / "docs/slice-06-3-user-ver03.json").read_text()
                )["after"]
                if (
                    state["security"] != historical["security"]
                    or state["privileges"] != historical["privileges"]
                ):
                    raise AuthorizationDenied("Unexpected audit security boundary")

    def setUp(self):
        self.org = OrganizationId("af64-" + uuid4().hex)
        self.store = self.make_store(self.org)
        self.assertEqual(self.store.counts(), {"events": 0, "undelivered": 0, "pending": 0})

    def make_store(self, org):
        return PostgresAuditStore(self.writer, org, reader=self.reader, delivery=self.dispatch)

    def new_event(self, suffix):
        return sample_event(self.org.value + "-" + suffix, Scope("organization", self.org))

    def corrupt(self, suffix="bad"):
        event = self.new_event(suffix)
        invalid_digest = "0" * 64
        self.assertNotEqual(compute_digest(event), invalid_digest)
        # Test-only direct call to the existing closed capability, using only fresh identity.
        # SQL checks the digest's shape and chain head; it does not recompute the Python digest.
        with self.store.transaction() as c:
            head = c.execute(
                text("SELECT audit.append_head(:org)"), {"org": self.org.value}
            ).scalar_one()
            c.execute(APPEND, self.store._parameters(event, head, invalid_digest)).one()
        return event.audit_event_id

    def raw_fingerprint(self, event_id):
        with self.store.transaction(self.reader, "eaag_s06_read") as c:
            row = c.execute(
                text("SELECT * FROM audit.read_event(:org,:id)"),
                {"org": self.org.value, "id": event_id},
            ).mappings().one()
        encoded = json.dumps(dict(row), sort_keys=True, default=str).encode()
        return hashlib.sha256(encoded).hexdigest()

    def history(self, event_id):
        with self.migrator.connect() as c:
            c.execute(text("SET TRANSACTION READ ONLY"))
            return tuple(
                c.execute(
                    text("SELECT claim_id FROM audit.claim_ids "
                         "WHERE audit_event_id=:id ORDER BY claim_id"),
                    {"id": event_id},
                ).scalars()
            )

    def invalid_candidate(self):
        (result,) = self.store.pending_candidates(1)
        self.assertIsInstance(result, InvalidPersistedAuditCandidate)
        self.assertEqual(result.failure, PersistedIntegrityFailure.DIGEST_MISMATCH)
        return result

    def test_persisted_invalid_middle_record_is_quarantined_without_delivery(self):
        with stage("audit-intent-write"):
            first = self.store.append_intent(self.new_event("first"))
            bad = self.corrupt()
            last = self.store.append_intent(self.new_event("last"))
        self.assertEqual(last.previous_digest, "0" * 64)
        ids = (first.event.audit_event_id, bad, last.event.audit_event_id)
        before = {e: self.raw_fingerprint(e) for e in ids}
        history = self.history(bad)
        with stage("audit-readback"), self.assertRaisesRegex(
            InvalidValue, "audit-integrity-mismatch"
        ):
            self.store.pending(3)
        self.assertEqual(self.store.counts(), {"events": 3, "undelivered": 3, "pending": 3})
        transport = SyntheticTransport()
        worker = DeliveryWorker(
            self.store, transport, IntegrityVerifier(),
            FixedAuditClock(datetime.now(UTC)), SyntheticAuditReferences(),
        )
        with self.assertRaises(DependencyUnavailable):
            worker.run()
        self.assertEqual(transport.sent, [])
        with stage("audit-quarantine"):
            report = IntegrityIsolationService(self.store, batch_limit=3).run()
        self.assertEqual(
            (report.examined, report.quarantined, report.individually_valid_withheld), (3, 1, 2)
        )
        persisted = self.make_store(self.org)
        row = persisted.delivery_row(bad)
        self.assertEqual(row["delivery_state"], "quarantined")
        self.assertEqual(row["last_error_reason"], "integrity-verification-failed")
        self.assertEqual(persisted.counts(), {"events": 3, "undelivered": 3, "pending": 2})
        self.assertEqual(before, {e: self.raw_fingerprint(e) for e in before})
        self.assertEqual(self.history(bad), history)
        self.assertEqual(
            [x.identity.audit_event_id for x in persisted.pending_candidates(3)],
            [first.event.audit_event_id, last.event.audit_event_id],
        )
        with stage("audit-final-assertion"), self.assertRaisesRegex(
            DependencyUnavailable, "Audit readback reconstruction"
        ):
            persisted.committed(bad)

    def test_concurrent_isolation_only_one_transition_succeeds(self):
        bad = self.corrupt()
        candidate = self.invalid_candidate()
        before = self.raw_fingerprint(bad)
        barrier = Barrier(2, timeout=5)

        def run():
            other = self.make_store(self.org)
            barrier.wait()
            return other.quarantine_invalid(candidate)

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(run) for _ in range(2)]
            results = [f.result(timeout=15) for f in futures]
        self.assertEqual(sorted(results), [False, True])
        self.assertEqual(self.store.delivery_row(bad)["delivery_state"], "quarantined")
        self.assertEqual(self.raw_fingerprint(bad), before)
        self.assertEqual(self.history(bad), ())
        self.assertEqual(self.store.counts()["undelivered"], 1)

    def test_claim_vs_pending_quarantine_is_conditional(self):
        bad = self.corrupt()
        candidate = self.invalid_candidate()
        barrier = Barrier(2, timeout=5)
        before = self.raw_fingerprint(bad)

        def claim():
            other = self.make_store(self.org)
            now = datetime.now(UTC)
            barrier.wait()
            return other.claim(bad, "claim-a", now, now + timedelta(seconds=30))

        def isolate():
            other = self.make_store(self.org)
            barrier.wait()
            return other.quarantine_invalid(candidate)

        with ThreadPoolExecutor(max_workers=2) as pool:
            a, b = pool.submit(claim), pool.submit(isolate)
            claimed, quarantined = a.result(timeout=15), b.result(timeout=15)
        self.assertIs(claimed, not quarantined)
        row = self.store.delivery_row(bad)
        self.assertEqual(row["delivery_state"], "claimed" if claimed else "quarantined")
        self.assertEqual(self.history(bad), ("claim-a",) if claimed else ())
        self.assertEqual(self.raw_fingerprint(bad), before)
        self.assertEqual(self.store.counts()["undelivered"], 1)

    def test_stale_pending_candidate_does_not_override_claim(self):
        bad = self.corrupt()
        candidate = self.invalid_candidate()
        now = datetime.now(UTC)
        self.assertTrue(self.store.claim(bad, "claim-a", now, now + timedelta(seconds=30)))
        with patch.object(self.store, "pending_candidates", return_value=(candidate,)):
            with self.assertRaisesRegex(DependencyUnavailable, "not established"):
                IntegrityIsolationService(self.store).run()
        self.assertEqual(self.store.delivery_row(bad)["delivery_state"], "claimed")
        self.assertEqual(self.history(bad), ("claim-a",))
        self.assertEqual(self.store.counts()["undelivered"], 1)

    def test_foreign_and_unscoped_isolation_are_rejected(self):
        bad = self.corrupt()
        candidate = self.invalid_candidate()
        other = self.make_store(OrganizationId("af64-" + uuid4().hex))
        with self.assertRaises(AuthorizationDenied):
            other.quarantine_invalid(candidate)
        self.assertFalse(other.quarantine(bad, "integrity-verification-failed"))
        with self.assertRaises(DBAPIError) as rejected:
            with self.dispatch.begin() as c:
                c.execute(text("SELECT audit.transition(:org,:id,NULL,'quarantine',"
                               "'integrity-verification-failed',30)"),
                          {"org": self.org.value, "id": bad})
        self.assertEqual(rejected.exception.orig.sqlstate, "42501")
        self.assertEqual(self.store.delivery_row(bad)["delivery_state"], "pending")
        self.assertEqual(other.counts(), {"events": 0, "undelivered": 0, "pending": 0})

    def test_expired_claim_rejects_claimed_quarantine_then_recovery_allows_isolation(self):
        bad = self.corrupt()
        now = datetime.now(UTC)
        self.assertTrue(self.store.claim(bad, "claim-a", now, now + timedelta(seconds=1)))
        deadline = self.store.delivery_row(bad)["claim_expires_at"]
        start = time.monotonic()
        with self.reader.connect() as c:
            c.execute(text("SET TRANSACTION READ ONLY"))
            while c.execute(text("SELECT clock_timestamp()")).scalar_one() <= deadline:
                if time.monotonic() - start > 5:
                    self.fail("Bounded database-clock expiry not reached")
                time.sleep(0.02)
        self.assertFalse(
            self.store.transition(bad, "quarantine", "claim-a", "integrity-verification-failed")
        )
        self.assertEqual(self.store.delivery_row(bad)["delivery_state"], "claimed")
        self.assertEqual(self.store.recover_stale(datetime.now(UTC)), 1)
        self.assertEqual(IntegrityIsolationService(self.store).run().quarantined, 1)
        self.assertEqual(self.store.delivery_row(bad)["delivery_state"], "quarantined")
        self.assertEqual(self.history(bad), ("claim-a",))
        self.assertEqual(self.store.counts()["undelivered"], 1)

    def barrier_store(self):
        from eaag_persistence.audit_integrity import PostgresIntegrityDeliveryStore

        return PostgresIntegrityDeliveryStore(self.make_store(self.org))

    def blocked_row(self):
        with self.migrator.connect() as c:
            c.execute(text("SET TRANSACTION READ ONLY"))
            row = c.execute(
                text("SELECT * FROM audit.integrity_blocks WHERE organization_id=:org"),
                {"org": self.org.value},
            ).mappings().one_or_none()
            return dict(row) if row is not None else None

    def scoped_worker(self, store, transport):
        from eaag_application.audit.scoped_delivery import ScopedIntegrityDeliveryWorker

        return ScopedIntegrityDeliveryWorker(
            store, transport, FixedAuditClock(datetime.now(UTC)), SyntheticAuditReferences()
        )

    def require_barrier_profile(self):
        if os.environ.get("EAAG_SLICE064_BARRIER_RUN_POSTGRESQL") != "1":
            raise AuthorizationDenied("Explicit barrier regression profile required")

    def test_barrier_rejected_pending_quarantine_has_no_latch(self):
        self.require_barrier_profile()
        bad = self.corrupt()
        before = self.store.delivery_row(bad)
        content = self.raw_fingerprint(bad)
        self.assertFalse(self.store.transition(
            bad, "quarantine", "foreign-nonce", "integrity-verification-failed"
        ))
        self.assertIsNone(self.blocked_row())
        self.assertEqual(self.store.delivery_row(bad), before)
        self.assertEqual(self.raw_fingerprint(bad), content)
        self.assertEqual(self.history(bad), ())
        self.assertEqual(self.store.counts()["undelivered"], 1)

    def test_barrier_expired_and_wrong_nonce_quarantine_have_no_latch(self):
        self.require_barrier_profile()
        bad = self.corrupt()
        self.assertTrue(self.store.transition(bad, "claim", "current-nonce", ttl=300))
        before = self.store.delivery_row(bad)
        content = self.raw_fingerprint(bad)
        self.assertFalse(self.store.transition(
            bad, "quarantine", "wrong-nonce", "integrity-verification-failed"
        ))
        self.assertIsNone(self.blocked_row())
        self.assertEqual(self.store.delivery_row(bad), before)
        with self.migrator.begin() as c:
            c.execute(text(
                "UPDATE audit.outbox SET claimed_at=clock_timestamp()-interval '2 seconds',"
                "claim_expires_at=clock_timestamp()-interval '1 second' WHERE audit_event_id=:id"
            ), {"id": bad})
        expired = self.store.delivery_row(bad)
        self.assertFalse(self.store.transition(
            bad, "quarantine", "current-nonce", "integrity-verification-failed"
        ))
        self.assertIsNone(self.blocked_row())
        self.assertEqual(self.store.delivery_row(bad), expired)
        self.assertEqual(self.raw_fingerprint(bad), content)
        self.assertEqual(self.history(bad), ("current-nonce",))
        self.assertEqual(self.store.counts()["undelivered"], 1)
        self.assertEqual(self.store.recover_stale(datetime.now(UTC)), 1)
        self.assertTrue(self.store.quarantine(bad, "integrity-verification-failed"))
        self.assertEqual(self.blocked_row()["audit_event_id"], bad)
        self.assertEqual(self.store.counts()["undelivered"], 1)

    def test_barrier_terminal_rejection_cannot_latch_healthy_scope(self):
        self.require_barrier_profile()
        event_id = self.store.append_intent(self.new_event("healthy")).event.audit_event_id
        self.assertTrue(self.store.transition(event_id, "claim", "nonce"))
        self.assertTrue(self.store.transition(event_id, "ack", "nonce"))
        before = self.store.delivery_row(event_id)
        self.assertFalse(self.store.quarantine(event_id, "integrity-verification-failed"))
        self.assertIsNone(self.blocked_row())
        self.assertEqual(self.store.delivery_row(event_id), before)
        self.assertEqual(self.history(event_id), ("nonce",))
        self.assertEqual(self.store.counts()["undelivered"], 0)

    def test_barrier_blocks_corrupt_scope_and_independent_healthy_scope_delivers(self):
        self.require_barrier_profile()
        from eaag_application.audit.scoped_delivery import ScopedRunOutcome

        first = self.store.append_intent(self.new_event("first"))
        bad = self.corrupt()
        last = self.store.append_intent(self.new_event("last"))
        before = self.raw_fingerprint(bad)
        transport = SyntheticTransport()
        result = self.scoped_worker(self.barrier_store(), transport).run()
        self.assertIs(result.outcome, ScopedRunOutcome.BLOCKED)
        self.assertEqual((result.delivered, result.quarantined), (0, 1))
        self.assertEqual(transport.sent, [])
        latch = self.blocked_row()
        self.assertEqual(latch["audit_event_id"], bad)
        self.assertEqual(latch["reason_code"], "record-integrity-failed")
        self.assertEqual(self.raw_fingerprint(bad), before)
        self.assertEqual(self.history(bad), ())
        self.assertEqual(self.store.counts()["undelivered"], 3)
        self.assertEqual(self.store.delivery_row(bad)["delivery_state"], "quarantined")
        for record in (first, last):
            self.assertFalse(self.store.transition(record.event.audit_event_id, "claim", "new"))
            self.assertEqual(self.store.delivery_row(record.event.audit_event_id)["delivery_state"], "pending")
        # New adapter/worker (new transactions) cannot clear the durable block.
        self.assertIs(self.scoped_worker(self.barrier_store(), transport).run().outcome, ScopedRunOutcome.BLOCKED)
        self.assertEqual(self.blocked_row(), latch)
        other_org = OrganizationId("af64-" + uuid4().hex)
        other = self.make_store(other_org)
        from eaag_persistence.audit_integrity import PostgresIntegrityDeliveryStore

        values = [sample_event(other_org.value + "-" + suffix, Scope("organization", other_org))
                  for suffix in ("one", "two")]
        for value in values:
            other.append_intent(value)
        independent = SyntheticTransport()
        other_result = self.scoped_worker(PostgresIntegrityDeliveryStore(other), independent).run()
        self.assertEqual(other_result.delivered, 2)
        self.assertEqual(independent.sent, values)
        self.assertEqual(other.counts()["undelivered"], 0)
        self.assertEqual(transport.sent, [])

    def test_barrier_detects_acked_corruption_without_rewriting_terminal_history(self):
        self.require_barrier_profile()
        from eaag_application.audit.scoped_delivery import ScopedRunOutcome

        bad = self.corrupt()
        # Historical low-level primitive, not a delivery authorization. Construct a
        # previously ACKed invalid record to exercise full-history detection.
        self.assertTrue(self.store.transition(bad, "claim", "historical"))
        self.assertTrue(self.store.transition(bad, "ack", "historical"))
        later = self.store.append_intent(self.new_event("later"))
        before = self.raw_fingerprint(bad)
        terminal = self.store.delivery_row(bad)
        transport = SyntheticTransport()
        result = self.scoped_worker(self.barrier_store(), transport).run()
        self.assertIs(result.outcome, ScopedRunOutcome.BLOCKED)
        self.assertEqual(result.quarantined, 0)
        self.assertEqual(transport.sent, [])
        self.assertEqual(self.store.delivery_row(bad), terminal)
        self.assertEqual(self.raw_fingerprint(bad), before)
        self.assertEqual(self.history(bad), ("historical",))
        self.assertEqual(self.blocked_row()["audit_event_id"], bad)
        self.assertFalse(self.store.transition(later.event.audit_event_id, "claim", "later-claim"))
        self.assertEqual(self.store.counts()["undelivered"], 1)

    def test_barrier_detects_link_failure_with_individually_valid_digest(self):
        self.require_barrier_profile()
        from eaag_application.audit.scoped_delivery import ScopedRunOutcome

        first = self.store.append_intent(self.new_event("first"))
        second = self.store.append_intent(self.new_event("second"))
        event_id = second.event.audit_event_id
        # Controlled fault injection, fresh fixture only, no schema/grant change.
        with self.migrator.begin() as c:
            changed = c.execute(
                text("UPDATE audit.events SET previous_digest=:bad WHERE organization_id=:org "
                     "AND audit_event_id=:id AND previous_digest=:expected"),
                {"bad": "f" * 64, "org": self.org.value, "id": event_id,
                 "expected": first.integrity_digest},
            )
            self.assertEqual(changed.rowcount, 1)
        self.assertEqual(self.store.committed(event_id).integrity_digest, second.integrity_digest)
        corrupted = self.raw_fingerprint(event_id)
        transport = SyntheticTransport()
        result = self.scoped_worker(self.barrier_store(), transport).run()
        self.assertIs(result.outcome, ScopedRunOutcome.BLOCKED)
        self.assertEqual(result.quarantined, 1)
        self.assertEqual(transport.sent, [])
        self.assertEqual(self.blocked_row()["reason_code"], "chain-link-invalid")
        self.assertEqual(self.raw_fingerprint(event_id), corrupted)
        self.assertEqual(self.store.counts()["undelivered"], 2)

    def test_barrier_rechecks_history_after_claim_before_transport(self):
        self.require_barrier_profile()
        from eaag_application.audit.scoped_delivery import ScopedRunOutcome

        first = self.store.append_intent(self.new_event("first"))
        gated = self.barrier_store()
        authorize = gated.authorize_claimed
        bad_ids = []

        def insert_before_authorization(claim):
            bad_ids.append(self.corrupt("late"))
            return authorize(claim)

        transport = SyntheticTransport()
        with patch.object(gated, "authorize_claimed", side_effect=insert_before_authorization):
            report = self.scoped_worker(gated, transport).run()
        self.assertIs(report.outcome, ScopedRunOutcome.BLOCKED)
        self.assertEqual(report.quarantined, 1)
        self.assertEqual(transport.sent, [])
        self.assertEqual(self.blocked_row()["audit_event_id"], bad_ids[0])
        self.assertEqual(self.store.delivery_row(first.event.audit_event_id)["delivery_state"], "claimed")
        self.assertEqual(self.store.counts()["undelivered"], 2)

    def test_barrier_retains_block_when_conditional_quarantine_loses(self):
        self.require_barrier_profile()
        from eaag_application.audit.ports import ScopedDeliveryStatus

        bad = self.corrupt()
        gated = self.barrier_store()
        original = gated.store.quarantine

        def concurrent_quarantine(event_id, reason):
            self.assertTrue(self.make_store(self.org).quarantine(event_id, reason))
            return original(event_id, reason)

        with patch.object(gated.store, "quarantine", side_effect=concurrent_quarantine):
            with self.assertRaisesRegex(DependencyUnavailable, "quarantine not established"):
                gated.claim_verified_next("nonce", 30)
        self.assertEqual(self.blocked_row()["audit_event_id"], bad)
        self.assertEqual(self.store.delivery_row(bad)["delivery_state"], "quarantined")
        self.assertIs(self.barrier_store().claim_verified_next("later", 30).status, ScopedDeliveryStatus.BLOCKED)
        self.assertEqual(self.store.counts()["undelivered"], 1)

    def test_barrier_claim_and_dispatch_gate_observe_current_nonce_and_expiry(self):
        self.require_barrier_profile()
        from eaag_application.audit.ports import ScopedDeliveryStatus

        first = self.store.append_intent(self.new_event("first"))
        gated = self.barrier_store()
        prepared = gated.claim_verified_next("nonce", 300)
        self.assertIs(prepared.status, ScopedDeliveryStatus.CLAIMED)
        self.assertIs(gated.authorize_claimed(prepared.claim).status, ScopedDeliveryStatus.AUTHORIZED)
        with self.migrator.begin() as c:
            changed = c.execute(text(
                "UPDATE audit.outbox SET claimed_at=clock_timestamp()-interval '2 seconds',"
                "claim_expires_at=clock_timestamp()-interval '1 second' WHERE audit_event_id=:id"
            ), {"id": first.event.audit_event_id})
            self.assertEqual(changed.rowcount, 1)
        self.assertIs(gated.authorize_claimed(prepared.claim).status, ScopedDeliveryStatus.STALE)
        self.assertEqual(self.store.recover_stale(datetime.now(UTC)), 1)
        fresh = gated.claim_verified_next("new-nonce", 300)
        self.assertIs(fresh.status, ScopedDeliveryStatus.CLAIMED)
        self.assertIs(gated.authorize_claimed(prepared.claim).status, ScopedDeliveryStatus.STALE)
        self.assertIs(gated.authorize_claimed(fresh.claim).status, ScopedDeliveryStatus.AUTHORIZED)
        self.assertEqual(self.history(first.event.audit_event_id), ("new-nonce", "nonce"))

    def test_barrier_earliest_non_integrity_quarantine_withholds_later_record(self):
        self.require_barrier_profile()
        from eaag_application.audit.scoped_delivery import ScopedRunOutcome

        first = self.store.append_intent(self.new_event("first"))
        second = self.store.append_intent(self.new_event("second"))
        self.assertTrue(self.store.quarantine(first.event.audit_event_id, "retry-limit-exceeded"))
        transport = SyntheticTransport()
        result = self.scoped_worker(self.barrier_store(), transport).run()
        self.assertIs(result.outcome, ScopedRunOutcome.WAITING)
        self.assertEqual(transport.sent, [])
        self.assertIsNone(self.blocked_row())
        self.assertEqual(self.store.delivery_row(second.event.audit_event_id)["delivery_state"], "pending")
        self.assertEqual(self.store.counts()["undelivered"], 2)

    def test_barrier_scope_and_first_failure_metadata_are_fenced(self):
        self.require_barrier_profile()
        first = self.store.append_intent(self.new_event("first"))
        bad = self.corrupt()
        identity = self.store.pending_candidates(2)[1].identity
        from eaag_application.audit.ports import ScopedDeliveryStatus

        self.assertIs(self.barrier_store().claim_verified_next("nonce", 30).status, ScopedDeliveryStatus.BLOCKED)
        original = self.blocked_row()
        with self.store.transaction(self.dispatch, "eaag_s06_dispatch") as c:
            value = c.execute(text("SELECT audit.integrity_block(:org,:id,:seq,:reason)"),
                {"org": self.org.value, "id": first.event.audit_event_id, "seq": first.sequence,
                 "reason": "chain-link-invalid"}).scalar_one()
            self.assertEqual(value, original["reason_code"])
        self.assertEqual(self.blocked_row(), original)
        other = self.make_store(OrganizationId("af64-" + uuid4().hex))
        with self.assertRaises(DBAPIError) as foreign:
            with other.transaction(self.dispatch, "eaag_s06_dispatch") as c:
                c.execute(text("SELECT audit.integrity_block(:org,:id,:seq,:reason)"),
                    {"org": other.organization_id.value, "id": bad, "seq": identity.sequence,
                     "reason": "record-integrity-failed"})
        self.assertEqual(foreign.exception.orig.sqlstate, "42501")
        with self.assertRaises(DBAPIError) as missing:
            with self.dispatch.begin() as c:
                c.execute(text("SELECT audit.integrity_lock(:org)"), {"org": self.org.value})
        self.assertEqual(missing.exception.orig.sqlstate, "42501")
        with self.assertRaises(DBAPIError) as direct:
            with self.store.transaction(self.dispatch, "eaag_s06_dispatch") as c:
                c.execute(text("SELECT * FROM audit.integrity_blocks"))
        self.assertEqual(direct.exception.orig.sqlstate, "42501")
        self.assertEqual(self.blocked_row(), original)

    def test_barrier_commits_before_waiting_claim_can_proceed(self):
        self.require_barrier_profile()
        from threading import Event

        from audit_lease_harness import poll

        first = self.store.append_intent(self.new_event("first"))
        bad = self.corrupt()
        identity = self.store.pending_candidates(2)[1].identity
        ready = Event()
        pids = {}

        def competing_claim():
            with self.store.transaction(self.dispatch, "eaag_s06_dispatch") as c:
                pids["claim"] = c.execute(text("SELECT pg_backend_pid()")).scalar_one()
                ready.set()
                return c.execute(
                    text("SELECT audit.transition(:org,:id,'nonce','claim',NULL,30)"),
                    {"org": self.org.value, "id": first.event.audit_event_id},
                ).scalar_one()

        with ThreadPoolExecutor(max_workers=1) as pool:
            with self.store.transaction(self.dispatch, "eaag_s06_dispatch") as blocker:
                pid = blocker.execute(text("SELECT pg_backend_pid()")).scalar_one()
                blocker.execute(
                    text("SELECT audit.integrity_block(:org,:id,:seq,'record-integrity-failed')"),
                    {"org": self.org.value, "id": bad, "seq": identity.sequence},
                )
                future = pool.submit(competing_claim)
                self.assertTrue(ready.wait(3))
                self.assertNotEqual(pid, pids["claim"])
                with self.migrator.connect() as observer:
                    observer.execute(text("SET TRANSACTION READ ONLY"))
                    poll(lambda: pid in observer.execute(
                        text("SELECT pg_blocking_pids(:pid)"), {"pid": pids["claim"]}
                    ).scalar_one(), 3)
            self.assertIs(future.result(timeout=10), False)
        self.assertEqual(self.blocked_row()["audit_event_id"], bad)
        self.assertEqual(self.store.delivery_row(first.event.audit_event_id)["delivery_state"], "pending")
        self.assertEqual(self.history(first.event.audit_event_id), ())
        self.assertEqual(self.store.counts()["undelivered"], 2)

    def test_dispatch_ready_rejects_lease_expiring_during_real_row_lock_wait(self):
        self.require_barrier_profile()
        from threading import Event

        from audit_lease_harness import poll
        from eaag_application.audit.ports import ScopedDeliveryStatus

        event_id = self.store.append_intent(self.new_event("first")).event.audit_event_id
        prepared = self.barrier_store().claim_verified_next("nonce", 3)
        self.assertIs(prepared.status, ScopedDeliveryStatus.CLAIMED)
        before = self.store.delivery_row(event_id)
        deadline = before["claim_expires_at"]
        ready = Event()
        pids = {}

        def check_dispatch():
            with self.store.transaction(self.dispatch, "eaag_s06_dispatch") as c:
                pids["check"] = c.execute(text("SELECT pg_backend_pid()")).scalar_one()
                ready.set()
                return c.execute(text("SELECT audit.dispatch_ready(:org,:id,'nonce')"),
                                 {"org": self.org.value, "id": event_id}).scalar_one()

        with ThreadPoolExecutor(max_workers=1) as pool:
            with self.migrator.begin() as blocker:
                pid = blocker.execute(text("SELECT pg_backend_pid()")).scalar_one()
                blocker.execute(text("SELECT 1 FROM audit.outbox WHERE audit_event_id=:id FOR UPDATE"),
                                {"id": event_id}).one()
                future = pool.submit(check_dispatch)
                self.assertTrue(ready.wait(3))
                with self.migrator.connect() as observer:
                    observer.execute(text("SET TRANSACTION READ ONLY"))

                    def waiting():
                        now, blockers = observer.execute(
                            text("SELECT clock_timestamp(),pg_blocking_pids(:pid)"),
                            {"pid": pids["check"]},
                        ).one()
                        return now if pid in blockers else None

                    waited_at = poll(waiting, 1)
                    self.assertLess(waited_at, deadline)
                    poll(lambda: observer.execute(text("SELECT clock_timestamp()")).scalar_one() > deadline, 4)
                    self.assertIsNotNone(waiting())
            self.assertIs(future.result(timeout=10), False)
        self.assertEqual(self.store.delivery_row(event_id), before)
        self.assertEqual(self.history(event_id), ("nonce",))
        self.assertEqual(self.store.counts()["undelivered"], 1)
