"""User-only restricted-role acceptance. No DB work on import/discovery; fixtures are retained."""

import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier
from uuid import uuid4

from eaag_domain.audit import (
    ActorResolution,
    AuditEvent,
    AuditResource,
    EventType,
    Outcome,
    compute_digest,
)
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvariantViolation,
)
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId, PrincipalReference, PrincipalType
from eaag_persistence.audit import PostgresAuditStore
from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from eaag_persistence.diagnostics import capture_test_failures
from eaag_persistence.repositories import database_call
from slice051_diagnostics import expected_rejection, stage
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

ROOT = Path(__file__).resolve().parents[3]
AT = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
ALICE = PrincipalReference("alice", PrincipalType.HUMAN_USER)
ORG = Scope("organization", OrganizationId("audit-org"))
APPEND = text(
    "SELECT * FROM audit.append_event(:id,:schema,:event_type,:occurred,:principal,"
    ":principal_type,:scope,:org,:ws,:action,:resource,:kind,:revision,:outcome,:reason,:request,"
    ":correlation,:execution,:policy,:classification,CAST(:fields AS jsonb),:attempt,:destination,"
    ":resolution,:previous,:digest)"
)


def sample_event(event_id="audit-db-1", scope=ORG):
    return AuditEvent(
        event_id,
        EventType.MEMBERSHIP_CHANGE,
        AT,
        scope,
        "membership.edit",
        Outcome.SUCCEEDED,
        "approved",
        "request-1",
        "correlation-1",
        "internal",
        ActorResolution.AUTHENTICATED,
        ALICE,
        AuditResource("resource-1", "synthetic"),
    )


@unittest.skipUnless(
    os.environ.get("EAAG_SLICE06_RUN_POSTGRESQL") == "1", "User PostgreSQL opt-in required"
)
class AuditPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("EAAG_AUDIT_FIXTURES_AUTHORIZED") != "1":
            raise AuthorizationDenied("Explicit audit fixture insertion authorization required")
        data = json.loads((ROOT / ".slice02-test/connections.json").read_text())
        cls.engine = TestDatabase(data["audit"], MARKER, pool_size=4).engine()
        cls.reader = TestDatabase(data["audit_read"], MARKER, pool_size=4).engine()
        cls.delivery = TestDatabase(data["audit_delivery"], MARKER, pool_size=4).engine()
        cls.migrator = TestDatabase(data["migrator"], MARKER).engine()
        for engine, role in (
            (cls.engine, "eaag_s06_audit"),
            (cls.reader, "eaag_s06_read"),
            (cls.delivery, "eaag_s06_dispatch"),
            (cls.migrator, "eaag_s02_migrator"),
        ):
            cls.addClassCleanup(engine.dispose)
            verify_target(engine, role)
        cls.audit_revision = (
            "s072_001"
            if os.environ.get("EAAG_SLICE072_RUN_POSTGRESQL") == "1"
            else "s064_001"
            if os.environ.get("EAAG_SLICE064_BARRIER_RUN_POSTGRESQL") == "1"
            else "s063_001"
            if os.environ.get("EAAG_SLICE063_RUN_POSTGRESQL") == "1"
            else "s06_001"
        )
        with cls.migrator.connect() as c:
            if (
                c.execute(
                    text("SELECT version_num FROM s02_migrations.alembic_version")
                ).scalar_one()
                != cls.audit_revision
            ):
                raise AuthorizationDenied("Audit fixture revision mismatch")

    def setUp(self):
        with stage("audit-fixture-initialization"):
            self.org = OrganizationId("af-" + uuid4().hex)
            self.store = self.make_store(self.org)
            self.event = sample_event(self.eid("event"), Scope("organization", self.org))
            self.addCleanup(self.reset)
        with stage("audit-initial-state"):
            self.assertEqual(self.store.counts(), {"events": 0, "undelivered": 0, "pending": 0})

    def make_store(self, org):
        return PostgresAuditStore(self.engine, org, reader=self.reader, delivery=self.delivery)

    def eid(self, suffix):
        return self.org.value + "-" + suffix

    def reset(self):
        # Exact cleanup table list: []. Keep all fixture evidence, never DELETE/TRUNCATE.
        with stage("audit-fixture-retained"):
            self.assertTrue(self.org.value.startswith("af-"))

    def mutate(self, c, event=None):
        value = event or self.event
        with stage("audit-mutation"):
            c.execute(
                text(
                    "INSERT INTO s06_test.mutations(operation_id,organization_id,value) "
                    "VALUES(:id,:org,1)"
                ),
                {"id": value.audit_event_id, "org": self.org.value},
            )

    def mutation_exists(self, event_id):
        with self.store.transaction() as c:
            return bool(
                c.execute(
                    text(
                        "SELECT EXISTS(SELECT 1 FROM s06_test.mutations "
                        "WHERE operation_id=:id AND organization_id=:org)"
                    ),
                    {"id": event_id, "org": self.org.value},
                ).scalar_one()
            )

    def assert_absent(self, event_id):
        with stage("audit-persisted-state"):
            self.assertFalse(self.mutation_exists(event_id))
            self.assertIsNone(self.store.committed(event_id))
            self.assertIsNone(self.store.delivery_row(event_id))
            self.assertEqual(self.store.counts(), {"events": 0, "undelivered": 0, "pending": 0})

    def direct(self, c, changes=None):
        values = self.store._parameters(self.event, None, compute_digest(self.event))
        values.update(changes or {})
        return database_call(lambda: c.execute(APPEND, values).one(), capability="audit.append")

    def test_successful_intent_commit_and_read_back(self):
        with self.store.transaction() as c:
            self.mutate(c)
            with stage("audit-intent-write"):
                record = self.store.append_intent_on(c, self.event)
            with stage("audit-commit"):
                self.assertTrue(c.in_transaction())
        with stage("audit-persisted-state"):
            read = self.store.committed(self.event.audit_event_id)
            self.assertIsNotNone(read)
            self.assertEqual(read.event, self.event)
            self.assertEqual(read.integrity_digest, record.integrity_digest)
            self.assertEqual(read.sequence, record.sequence)
            self.assertGreater(record.sequence, 0)
            self.assertTrue(self.mutation_exists(self.event.audit_event_id))
            outbox = self.store.delivery_row(self.event.audit_event_id)
            self.assertEqual(outbox["audit_event_id"], self.event.audit_event_id)
            self.assertEqual(outbox["delivery_state"], "pending")
            self.assertIsNone(read.previous_digest)
            self.assertEqual(self.store.counts(), {"events": 1, "undelivered": 1, "pending": 1})

    def test_intent_rolls_back_with_synthetic_mutation(self):
        with self.store.transaction() as c:
            self.mutate(c)
            self.store.append_intent_on(c, self.event)
            c.rollback()
        self.assert_absent(self.event.audit_event_id)

    def test_conflicting_duplicate_identity_rejected(self):
        record = self.store.append_intent(self.event)
        with capture_test_failures() as events:
            with self.assertRaises(ConcurrencyConflict):
                self.store.append_intent(replace(self.event, reason_code="conflicting"))
            expected_rejection("audit-rejected")
        self.assertTrue(any(e["sqlstate"] == "23505" for e in events))
        self.assertEqual(self.store.committed(self.event.audit_event_id), record)
        self.assertEqual(self.store.counts(), {"events": 1, "undelivered": 1, "pending": 1})

    def test_cross_tenant_scope_append_rejected(self):
        with capture_test_failures() as events:
            with self.assertRaises(AuthorizationDenied):
                with self.store.transaction() as c:
                    c.execute(text("SELECT set_config('eaag.organization_id','foreign-org',true)"))
                    self.direct(c)
            expected_rejection("audit-rejected")
        self.assertTrue(any(e["sqlstate"] == "42501" for e in events))
        self.assert_absent(self.event.audit_event_id)

    def test_runtime_cannot_directly_mutate_immutable_events(self):
        record = self.store.append_intent(self.event)
        for sql in (
            "UPDATE audit.events SET reason_code='tampered'",
            "DELETE FROM audit.events",
            "INSERT INTO audit.events(audit_event_id) VALUES('forbidden')",
            "UPDATE audit.outbox SET attempts=0",
            "TRUNCATE audit.events",
            "SET ROLE eaag_s06_audit_writer",
            "CREATE TABLE audit.forbidden(x int)",
        ):
            with self.subTest(operation=sql.split()[0]):
                with self.assertRaises(DBAPIError) as rejected:
                    with self.engine.begin() as c:
                        c.execute(text(sql))
                self.assertEqual(rejected.exception.orig.sqlstate, "42501")
                expected_rejection("audit-rejected")
        self.assertEqual(self.store.committed(self.event.audit_event_id), record)

    def test_delivery_state_transitions(self):
        record = self.store.append_intent(self.event)
        entries = self.store.pending(10)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].record, record)
        now = datetime.now(UTC)
        self.assertTrue(
            self.store.claim(
                self.event.audit_event_id, "attempt-1", now, now + timedelta(seconds=30)
            )
        )
        self.assertTrue(self.store.acknowledge(self.event.audit_event_id, "attempt-1"))
        self.assertEqual(self.store.pending_count(), 0)
        self.assertEqual(self.store.counts()["undelivered"], 0)
        self.assertEqual(self.store.committed(self.event.audit_event_id), record)
        self.assertEqual(
            self.store.delivery_row(self.event.audit_event_id)["delivery_state"], "acked"
        )

    def expire_fixture_claim(self, event_id):
        # Privileged test-only mutation of this exact unique fixture row, explicit consent above.
        with self.migrator.begin() as c:
            c.execute(
                text(
                    "UPDATE audit.outbox SET claimed_at=clock_timestamp()-interval '2 minutes',"
                    "claim_expires_at=clock_timestamp()-interval '1 minute' "
                    "WHERE audit_event_id=:id "
                    "AND audit_event_id LIKE :prefix AND delivery_state='claimed'"
                ),
                {"id": event_id, "prefix": self.org.value + "-%"},
            )

    def test_stale_claim_recovers(self):
        self.store.append_intent(self.event)
        now = datetime.now(UTC)
        self.assertTrue(
            self.store.claim(
                self.event.audit_event_id, "attempt-1", now, now + timedelta(seconds=30)
            )
        )
        self.expire_fixture_claim(self.event.audit_event_id)
        reconstructed = self.make_store(self.org)
        self.assertEqual(reconstructed.recover_stale(now), 1)
        self.assertEqual(reconstructed.pending_count(), 1)
        self.assertEqual(reconstructed.pending(1)[0].record.event, self.event)

    def test_direct_malformed_payloads_fail_before_acceptance(self):
        cases = [
            {"event_type": "arbitrary"},
            {"outcome": "maybe"},
            {"schema": None},
            {"principal": None},
            {"principal_type": "root"},
            {"resolution": "unknown"},
            {"resolution": "unresolved"},
            {"fields": "{}"},
            {"fields": "[{}]"},
            {"fields": '["Bad"]'},
            {"fields": '["a","a"]'},
            {"fields": json.dumps(["a"] * 257)},
            {"digest": "z" * 64},
            {"previous": "bad"},
            {"id": "Bad"},
            {"action": None},
            {"request": "a" * 129},
            {"kind": None},
            {"resource": None},
            {"occurred": None},
            {"scope": "organization", "ws": "foreign-ws"},
        ]
        for changes in cases:
            with self.subTest(fields=sorted(changes)):
                with self.assertRaises(InvariantViolation):
                    with self.store.transaction() as c:
                        self.direct(c, changes)
                expected_rejection("audit-rejected")
                self.assert_absent(self.event.audit_event_id)

    def test_direct_missing_scope_and_workspace_fail_closed(self):
        for binding, changes in (
            ("", {}),
            (None, {}),
            (self.org.value, {"org": None}),
            (self.org.value, {"scope": "platform", "org": None}),
            (self.org.value, {"scope": "workspace", "ws": "foreign-ws"}),
            (self.org.value, {"scope": "unknown"}),
        ):
            with self.subTest(scope=changes.get("scope", "missing")):
                with self.assertRaises(AuthorizationDenied):
                    with self.store.transaction() as c:
                        c.execute(
                            text("SELECT set_config('eaag.organization_id',:org,true)"),
                            {"org": binding or ""},
                        )
                        self.direct(c, changes)
                expected_rejection("audit-rejected")
                self.assert_absent(self.event.audit_event_id)

    def test_equivalent_retry_does_not_consume_capacity_or_advance_chain(self):
        first = self.store.append_intent(self.event)
        self.assertEqual(self.store.append_intent(self.event), first)
        self.assertEqual(self.store.counts(), {"events": 1, "undelivered": 1, "pending": 1})
        second = self.store.append_intent(replace(self.event, audit_event_id=self.eid("second")))
        self.assertEqual(second.previous_digest, first.integrity_digest)
        self.assertGreater(second.sequence, first.sequence)

    def test_foreign_read_and_delivery_do_not_disclose_or_mutate(self):
        first = self.store.append_intent(self.event)
        foreign = self.make_store(OrganizationId("af-" + uuid4().hex))
        self.assertIsNone(foreign.committed(self.event.audit_event_id))
        self.assertIsNone(foreign.delivery_row(self.event.audit_event_id))
        self.assertEqual(foreign.pending(10), ())
        self.assertFalse(foreign.transition(self.event.audit_event_id, "claim", "foreign-attempt"))
        self.assertEqual(self.store.committed(self.event.audit_event_id), first)
        self.assertEqual(self.store.delivery_row(self.event.audit_event_id)["attempts"], 0)

    def test_stale_ack_cannot_acknowledge_newer_claim(self):
        self.store.append_intent(self.event)
        self.assertTrue(self.store.transition(self.event.audit_event_id, "claim", "old"))
        self.expire_fixture_claim(self.event.audit_event_id)
        self.assertFalse(self.store.acknowledge(self.event.audit_event_id, "old"))
        self.store.recover_stale(datetime.now(UTC))
        self.assertTrue(self.store.transition(self.event.audit_event_id, "claim", "new"))
        self.assertFalse(self.store.acknowledge(self.event.audit_event_id, "old"))
        self.assertTrue(self.store.acknowledge(self.event.audit_event_id, "new"))
        self.assertEqual(self.store.delivery_row(self.event.audit_event_id)["attempts"], 2)

    def test_retry_limit_and_quarantine_preserve_obligation(self):
        self.store.append_intent(self.event)
        for index in range(5):
            token = f"try-{index}"
            self.assertTrue(self.store.transition(self.event.audit_event_id, "claim", token))
            self.assertTrue(self.store.transition(self.event.audit_event_id, "retry", token))
        self.assertFalse(self.store.transition(self.event.audit_event_id, "claim", "sixth"))
        self.assertTrue(self.store.quarantine(self.event.audit_event_id, "retry-limit-exceeded"))
        self.assertFalse(self.store.transition(self.event.audit_event_id, "claim", "seventh"))
        self.assertEqual(
            self.store.delivery_row(self.event.audit_event_id)["delivery_state"], "quarantined"
        )
        self.assertEqual(self.store.counts()["undelivered"], 1)
        self.assertEqual(self.store.committed(self.event.audit_event_id).event, self.event)

    def test_reused_claim_nonce_and_invalid_transition_reject(self):
        self.store.append_intent(self.event)
        self.assertTrue(self.store.transition(self.event.audit_event_id, "claim", "nonce"))
        self.assertTrue(self.store.transition(self.event.audit_event_id, "retry", "nonce"))
        with self.assertRaises(ConcurrencyConflict):
            self.store.transition(self.event.audit_event_id, "claim", "nonce")
        expected_rejection("audit-rejected")
        with self.assertRaises(InvariantViolation):
            self.store.transition(self.event.audit_event_id, "arbitrary-reset")
        self.assertEqual(self.store.delivery_row(self.event.audit_event_id)["attempts"], 1)

    def test_business_failure_before_intent_rolls_back(self):
        with self.assertRaises(InvariantViolation):
            with self.store.transaction() as c:
                self.mutate(c)
                raise InvariantViolation("Synthetic pre-intent failure")
        expected_rejection("audit-rejected")
        self.assert_absent(self.event.audit_event_id)

    def test_business_failure_after_intent_rolls_back(self):
        with self.assertRaises(InvariantViolation):
            with self.store.transaction() as c:
                self.mutate(c)
                self.store.append_intent_on(c, self.event)
                raise InvariantViolation("Synthetic post-intent failure")
        expected_rejection("audit-rejected")
        self.assert_absent(self.event.audit_event_id)
        accepted = self.store.append_intent(self.event)
        self.assertIsNone(accepted.previous_digest)

    def test_validation_failure_rolls_back_mutation(self):
        with self.assertRaises(InvariantViolation):
            with self.store.transaction() as c:
                self.mutate(c)
                self.direct(c, {"fields": '{"password":"synthetic-only"}'})
        expected_rejection("audit-rejected")
        self.assert_absent(self.event.audit_event_id)

    def test_storage_constraint_failure_rolls_back_mutation_and_event(self):
        with self.assertRaises(InvariantViolation):
            with self.store.transaction() as c:
                self.mutate(c)
                self.store.append_intent_on(c, self.event)
                database_call(
                    lambda: c.execute(
                        text("INSERT INTO s06_test.mutations VALUES(:id,:org,0)"),
                        {"id": self.eid("invalid"), "org": self.org.value},
                    )
                )
        expected_rejection("audit-rejected")
        self.assert_absent(self.event.audit_event_id)

    def race(self, functions):
        barrier = Barrier(len(functions), timeout=10)

        def run(fn):
            barrier.wait()
            return fn()

        with ThreadPoolExecutor(max_workers=len(functions)) as pool:
            futures = [pool.submit(run, fn) for fn in functions]
            return [f.result(timeout=60) for f in futures]

    def test_concurrent_append_forms_single_chain(self):
        a = self.event
        b = replace(a, audit_event_id=self.eid("second"))
        gate = Barrier(2, timeout=10)

        def append(value):
            with self.store.transaction() as connection:
                gate.wait()
                return self.store.append_intent_on(connection, value)

        records = self.race(
            [
                lambda: append(a),
                lambda: append(b),
            ]
        )
        records.sort(key=lambda r: r.sequence)
        self.assertIsNone(records[0].previous_digest)
        self.assertEqual(records[1].previous_digest, records[0].integrity_digest)
        self.assertEqual(self.store.counts()["events"], 2)

    def test_concurrent_equivalent_duplicate_has_one_row(self):
        gate = Barrier(2, timeout=10)

        def append():
            with self.store.transaction() as connection:
                gate.wait()
                return self.store.append_intent_on(connection, self.event)

        records = self.race(
            [
                append,
                append,
            ]
        )
        self.assertEqual(records[0], records[1])
        self.assertEqual(self.store.counts(), {"events": 1, "undelivered": 1, "pending": 1})

    def test_concurrent_claim_has_one_owner(self):
        self.store.append_intent(self.event)
        outcomes = self.race(
            [
                lambda: self.store.transition(self.event.audit_event_id, "claim", "a"),
                lambda: self.make_store(self.org).transition(
                    self.event.audit_event_id, "claim", "b"
                ),
            ]
        )
        self.assertCountEqual(outcomes, [True, False])
        self.assertEqual(self.store.delivery_row(self.event.audit_event_id)["attempts"], 1)

    def test_capacity_boundary_race_and_failed_mutation_preserve_state(self):
        with self.store.transaction() as c:
            for index in range(1023):
                self.store.append_intent_on(
                    c, replace(self.event, audit_event_id=self.eid(f"fill-{index}"))
                )

        gate = Barrier(2, timeout=10)

        def append(index):
            value = replace(self.event, audit_event_id=self.eid(f"race-{index}"))
            with capture_test_failures() as failures:
                try:
                    with self.store.transaction() as c:
                        gate.wait()
                        self.mutate(c, value)
                        self.store.append_intent_on(c, value)
                    return ("accepted", value)
                except DependencyUnavailable:
                    self.assertEqual([f["sqlstate"] for f in failures], ["53000"])
                    expected_rejection("audit-rejected")
                    return ("capacity-denied", value)

        outcomes = self.race([lambda: append(1), lambda: append(2)])
        self.assertCountEqual([status for status, _ in outcomes], ["accepted", "capacity-denied"])
        for status, value in outcomes:
            accepted = status == "accepted"
            self.assertEqual(self.mutation_exists(value.audit_event_id), accepted)
            self.assertEqual(self.store.committed(value.audit_event_id) is not None, accepted)
            self.assertEqual(self.store.delivery_row(value.audit_event_id) is not None, accepted)
        self.assertEqual(self.store.counts()["undelivered"], 1024)
        first = replace(self.event, audit_event_id=self.eid("fill-0"))
        self.store.append_intent(first)  # Identical retry is allowed at full capacity.
        self.assertEqual(self.store.counts()["events"], 1024)

    def test_direct_stale_head_rejects_without_chain_change(self):
        self.store.append_intent(replace(self.event, audit_event_id=self.eid("first")))
        with self.assertRaises(ConcurrencyConflict):
            with self.store.transaction() as c:
                self.direct(c)
        expected_rejection("audit-rejected")
        self.assertIsNone(self.store.committed(self.event.audit_event_id))
        self.assertEqual(self.store.counts()["events"], 1)

    def test_reconstruction_and_lost_ack_redelivery_keep_identity(self):
        record = self.store.append_intent(self.event)
        other = self.make_store(self.org)
        self.assertEqual(other.pending(1)[0].record, record)
        self.assertTrue(other.transition(self.event.audit_event_id, "claim", "lost-ack"))
        # Synthetic transport acceptance, but no DB acknowledgment was persisted.
        sent = [other.pending_count()]
        self.assertEqual(sent, [0])
        self.expire_fixture_claim(self.event.audit_event_id)
        self.assertEqual(self.make_store(self.org).recover_stale(datetime.now(UTC)), 1)
        self.assertEqual(self.make_store(self.org).pending(1)[0].record, record)
        self.assertTrue(other.transition(self.event.audit_event_id, "claim", "redelivery"))
        self.assertTrue(other.acknowledge(self.event.audit_event_id, "redelivery"))
        self.assertEqual(
            self.make_store(self.org).delivery_row(self.event.audit_event_id)["delivery_state"],
            "acked",
        )

    def test_exact_capability_roles_and_grants(self):
        from slice072_catalog import verify_profile_security

        with self.migrator.connect() as c:
            c.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            result = verify_profile_security(c, self.audit_revision)
        if self.audit_revision in {"s064_001", "s072_001"}:
            self.assertFalse(result["directRuntimeColumnAccess"])
        self.assertFalse(result["directRuntimeTableAccess"])
        self.assertFalse(result["ownerMemberships"])
        self.assertFalse(result["publicExecute"])

    def test_audit_outbox_storage_failure_rolls_back_full_triplet(self):
        from psycopg import sql

        # A narrowly targeted fixture-only CHECK injects a real outbox storage failure.
        name = "af_fault_" + uuid4().hex
        with self.migrator.begin() as c:
            c.connection.driver_connection.execute(
                sql.SQL(
                    "ALTER TABLE audit.outbox ADD CONSTRAINT {} CHECK(audit_event_id <> {})"
                ).format(sql.Identifier(name), sql.Literal(self.event.audit_event_id))
            )
        try:
            with capture_test_failures() as failures:
                with self.assertRaises(InvariantViolation):
                    with self.store.transaction() as c:
                        self.mutate(c)
                        self.store.append_intent_on(c, self.event)
                expected_rejection("audit-rejected")
            self.assertEqual([f["sqlstate"] for f in failures], ["23514"])
            self.assert_absent(self.event.audit_event_id)
        finally:
            with self.migrator.begin() as c:
                c.connection.driver_connection.execute(
                    sql.SQL("ALTER TABLE audit.outbox DROP CONSTRAINT {}").format(
                        sql.Identifier(name)
                    )
                )

    def test_missing_scope_rejects_direct_read_and_delivery(self):
        self.store.append_intent(self.event)
        for engine, statement in (
            (self.reader, "SELECT * FROM audit.read_event(:org,:id)"),
            (self.delivery, "SELECT audit.transition(:org,:id,'claim','claim')"),
        ):
            with self.assertRaises(DBAPIError) as denied:
                with engine.begin() as c:
                    c.execute(text("SELECT set_config('eaag.organization_id','',true)"))
                    c.execute(
                        text(statement), {"org": self.org.value, "id": self.event.audit_event_id}
                    )
            self.assertEqual(denied.exception.orig.sqlstate, "42501")
            expected_rejection("audit-rejected")
        self.assertEqual(self.store.delivery_row(self.event.audit_event_id)["attempts"], 0)

    def test_reader_and_delivery_cannot_append_or_update_content(self):
        for engine in (self.reader, self.delivery):
            with self.assertRaises(DBAPIError) as denied:
                with engine.begin() as c:
                    c.execute(text("SELECT audit.append_head(:org)"), {"org": self.org.value})
            self.assertEqual(denied.exception.orig.sqlstate, "42501")
            expected_rejection("audit-rejected")
        self.assert_absent(self.event.audit_event_id)
