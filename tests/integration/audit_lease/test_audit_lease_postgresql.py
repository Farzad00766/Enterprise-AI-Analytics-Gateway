"""Separate corrected-only PostgreSQL lease acceptance; no DB work or private read at discovery."""

import os
import unittest
from datetime import UTC, datetime, timedelta

from audit_lease_harness import LeaseHarness, poll
from audit_validation import load_config
from eaag_domain.errors import AuthorizationDenied, ConcurrencyConflict, InvariantViolation
from eaag_domain.values import OrganizationId
from eaag_persistence.audit import PostgresAuditStore
from sqlalchemy import text


@unittest.skipUnless(
    os.environ.get("EAAG_SLICE063_RUN_POSTGRESQL") == "1", "Slice06.3 user opt-in required"
)
class AuditLeasePostgresTests(unittest.TestCase):
    def setUp(self):
        if os.environ.get("EAAG_AUDIT_FIXTURES_AUTHORIZED") != "1":
            raise AuthorizationDenied("Explicit retained synthetic fixture consent required")
        target = (
            "s072_001" if os.environ.get("EAAG_SLICE072_RUN_POSTGRESQL") == "1"
            else "s064_001" if os.environ.get("EAAG_SLICE064_BARRIER_RUN_POSTGRESQL") == "1"
            else "s063_001"
        )
        self.h = LeaseHarness(load_config(), target)
        self.addCleanup(self.h.close)
        self.leaseDiagnostics = self.h.records

    def rejection(self, operation, **options):
        value = self.h.schedule(operation, **options)
        self.assertIs(value["accepted"], False)
        self.assertEqual(value["before"], value["after"])
        self.assertEqual(value["after"]["row"]["delivery_state"], "claimed")
        self.assertEqual(value["after"]["row"]["claim_id"], "nonce")
        self.assertEqual(value["after"]["row"]["attempts"], 1)
        self.assertEqual(value["after"]["history"], ["nonce"])
        self.assertEqual(value["after"]["counts"]["undelivered"], 1)
        self.h.mark("expected-rejection")
        self.assertEqual(self.h.store.recover_stale(datetime.now(UTC)), 1)
        recovered = self.h.state()
        self.assertEqual(recovered["row"]["delivery_state"], "pending")
        self.assertIsNone(recovered["row"]["claim_id"])
        self.assertEqual(recovered["history"], ["nonce"])
        self.assertEqual(recovered["counts"]["undelivered"], 1)
        self.assertEqual(recovered["immutableSha256"], value["before"]["immutableSha256"])
        self.assertEqual(recovered["row"]["attempts"], 1)
        self.assertTrue(self.h.store.transition(self.h.event_id, "claim", "new", ttl=300))
        self.assertFalse(self.h.store.transition(self.h.event_id, "ack", "nonce"))
        self.assertTrue(self.h.store.transition(self.h.event_id, "ack", "new"))

    def test_ack_expiring_while_row_locked_rejects_without_capacity_release(self):
        self.rejection("ack")

    def test_retry_expiring_while_row_locked_rejects_without_state_change(self):
        self.rejection("retry")

    def test_claimed_quarantine_expiring_while_row_locked_rejects(self):
        self.rejection("quarantine")

    def test_benign_concurrent_update_does_not_revive_expired_ack(self):
        self.rejection("ack", benign_update=True)

    def test_delayed_claim_uses_post_lock_database_time(self):
        value = self.h.schedule("claim")
        self.assertIs(value["accepted"], True)
        row = value["after"]["row"]
        self.assertGreaterEqual(row["claimed_at"], value["releaseLowerBound"])
        self.assertEqual(row["claim_expires_at"], row["claimed_at"] + timedelta(seconds=1))
        self.assertGreater(row["claimed_at"], value["deadline"])
        self.assertEqual(row["attempts"], 1)
        self.assertEqual(row["claim_id"], "nonce")
        self.assertEqual(value["after"]["history"], ["nonce"])
        self.assertEqual(value["after"]["counts"]["events"], 1)
        self.assertEqual(value["after"]["counts"]["undelivered"], 1)
        self.assertEqual(value["before"]["immutableSha256"], value["after"]["immutableSha256"])
        # No promise about remaining duration after arbitrary scheduling/commit delays.

    def test_expired_ack_and_queued_recovery_preserve_obligation(self):
        value = self.h.schedule("ack", queued_recovery=True)
        self.assertIs(value["accepted"], False)
        self.assertEqual(value["recovered"], 1)
        self.assertEqual(value["after"]["row"]["delivery_state"], "pending")
        self.assertIsNone(value["after"]["row"]["claim_id"])
        self.assertEqual(value["after"]["row"]["attempts"], 1)
        self.assertEqual(value["after"]["history"], value["before"]["history"])
        self.assertEqual(value["after"]["counts"]["undelivered"], 1)
        self.assertEqual(value["after"]["immutableSha256"], value["before"]["immutableSha256"])

    def test_valid_ack_and_terminal_state(self):
        self.h.create()
        self.assertTrue(self.h.store.transition(self.h.event_id, "claim", "nonce", ttl=300))
        self.assertTrue(self.h.store.transition(self.h.event_id, "ack", "nonce"))
        before = self.h.state()
        for operation in ("claim", "ack", "retry", "quarantine"):
            self.assertFalse(
                self.h.store.transition(
                    self.h.event_id, operation, "nonce", reason="transport-permanent-failure"
                )
            )
        self.assertEqual(self.h.state(), before)
        self.assertEqual(before["counts"]["undelivered"], 0)

    def test_valid_retry_retains_attempt_and_nonce_history(self):
        self.h.create()
        self.assertTrue(self.h.store.transition(self.h.event_id, "claim", "nonce", ttl=300))
        self.assertTrue(self.h.store.transition(self.h.event_id, "retry", "nonce"))
        before = self.h.state()
        self.assertEqual(before["row"]["delivery_state"], "pending")
        self.assertEqual(before["row"]["attempts"], 1)
        self.assertEqual(before["history"], ["nonce"])
        self.assertEqual(before["counts"]["undelivered"], 1)
        with self.assertRaises(ConcurrencyConflict):
            self.h.store.transition(self.h.event_id, "claim", "nonce")
        self.assertEqual(self.h.state(), before)

    def test_valid_claimed_quarantine_retains_capacity(self):
        self.h.create()
        self.assertTrue(self.h.store.transition(self.h.event_id, "claim", "nonce", ttl=300))
        self.assertTrue(
            self.h.store.transition(
                self.h.event_id, "quarantine", "nonce", reason="transport-permanent-failure"
            )
        )
        before = self.h.state()
        self.assertEqual(before["row"]["delivery_state"], "quarantined")
        self.assertEqual(before["counts"]["undelivered"], 1)
        self.assertFalse(self.h.store.transition(self.h.event_id, "claim", "new"))
        self.assertEqual(self.h.state(), before)

    def test_pending_quarantine_is_distinct_from_claimed_path(self):
        self.h.create()
        self.assertFalse(
            self.h.store.transition(
                self.h.event_id, "quarantine", "nonce", reason="retry-limit-exceeded"
            )
        )
        self.assertTrue(self.h.store.quarantine(self.h.event_id, "retry-limit-exceeded"))
        self.assertEqual(self.h.state()["counts"]["undelivered"], 1)

    def test_already_expired_and_exact_database_deadline_reject(self):
        self.h.create()
        self.assertTrue(self.h.store.transition(self.h.event_id, "claim", "nonce", ttl=300))
        # Exact deadline set to a sampled DB instant; subsequent decision is >= that instant.
        # Equality itself is structurally checked offline (<=); no fake precision timing promise.
        with self.h.engines["migrator"].begin() as c:
            c.execute(
                text(
                    "UPDATE audit.outbox SET claimed_at=clock_timestamp()-interval '1 second',"
                    "claim_expires_at=clock_timestamp() WHERE audit_event_id=:id"
                ),
                {"id": self.h.event_id},
            )
        before = self.h.state()
        for operation in ("ack", "retry", "quarantine"):
            self.assertFalse(
                self.h.store.transition(
                    self.h.event_id, operation, "nonce", reason="transport-permanent-failure"
                )
            )
        self.assertEqual(self.h.state(), before)

    def test_ttl_bounds_and_maximum_attempts(self):
        self.h.create()
        for ttl in (0, 301):
            with self.assertRaises(InvariantViolation):
                self.h.store.transition(self.h.event_id, "claim", "invalid", ttl=ttl)
        for index, ttl in enumerate((1, 300, 300, 300, 300)):
            nonce = f"nonce-{index}"
            self.assertTrue(self.h.store.transition(self.h.event_id, "claim", nonce, ttl=ttl))
            row = self.h.state()["row"]
            self.assertEqual(row["claim_expires_at"] - row["claimed_at"], timedelta(seconds=ttl))
            if ttl == 1:
                # The minimum TTL is supported even if readback/scheduling consumes its duration.
                with self.h.engines["migrator"].connect() as observer:
                    observer.execute(text("SET TRANSACTION READ ONLY"))
                    poll(
                        lambda deadline=row["claim_expires_at"]: observer.execute(
                            text("SELECT clock_timestamp()")
                        ).scalar_one()
                        > deadline,
                        3,
                    )
                self.assertEqual(self.h.store.recover_stale(datetime.now(UTC)), 1)
            else:
                self.assertTrue(self.h.store.transition(self.h.event_id, "retry", nonce))
        before = self.h.state()
        self.assertEqual(before["row"]["attempts"], 5)
        self.assertFalse(self.h.store.transition(self.h.event_id, "claim", "sixth"))
        self.assertEqual(self.h.state(), before)

    def test_foreign_and_missing_event_lock_path_does_not_disclose(self):
        self.h.create()
        foreign = PostgresAuditStore(
            self.h.engines["audit"],
            OrganizationId("af63-foreign"),
            reader=self.h.engines["audit_read"],
            delivery=self.h.engines["audit_delivery"],
        )
        before = self.h.state()
        self.assertFalse(foreign.transition(self.h.event_id, "claim", "nonce"))
        self.assertFalse(self.h.store.transition(self.h.event_id + "-missing", "claim", "nonce"))
        self.assertIsNone(foreign.delivery_row(self.h.event_id))
        self.assertEqual(self.h.state(), before)

    def test_missing_scope_direct_transition_is_denied(self):
        from sqlalchemy.exc import DBAPIError

        self.h.create()
        before = self.h.state()
        with self.assertRaises(DBAPIError) as denied:
            with self.h.engines["audit_delivery"].begin() as c:
                c.execute(text("SELECT set_config('eaag.organization_id','',true)"))
                c.execute(
                    text("SELECT audit.transition(:org,:id,'nonce','claim')"),
                    {"org": self.h.org.value, "id": self.h.event_id},
                )
        self.assertEqual(denied.exception.orig.sqlstate, "42501")
        self.assertEqual(self.h.state(), before)

    def test_recovery_rechecks_after_valid_ack(self):
        self.recovery_competition("ack", "acked", 0)

    def test_recovery_rechecks_after_valid_retry(self):
        self.recovery_competition("retry", "pending", 1)

    def test_recovery_rechecks_after_claimed_quarantine(self):
        self.recovery_competition("quarantine", "quarantined", 1)

    def test_recovery_does_not_clear_new_claim(self):
        self.recovery_competition("new-claim", "claimed", 1)

    def test_other_recovery_does_not_process_row_twice(self):
        self.recovery_competition("recover", "pending", 1)

    def recovery_competition(self, operation, state, undelivered):
        value = self.h.recovery_competition(operation)
        self.assertEqual(value["recovered"], 0)
        self.assertEqual(value["after"]["row"]["delivery_state"], state)
        self.assertEqual(value["after"]["counts"]["undelivered"], undelivered)
        self.assertEqual(value["after"]["immutableSha256"], value["before"]["immutableSha256"])
        self.assertEqual(
            value["after"]["history"], ["new", "nonce"] if operation == "new-claim" else ["nonce"]
        )
        self.assertEqual(value["after"]["row"]["attempts"], 2 if operation == "new-claim" else 1)
        self.assertEqual(
            value["after"]["row"]["claim_id"], "new" if operation == "new-claim" else None
        )
