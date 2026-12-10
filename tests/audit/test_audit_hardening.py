"""Slice06.1 offline regressions. SQL text checks are NOT database enforcement evidence."""

import importlib.util
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from audit_fixtures import AT, event, fixture, issue
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvariantViolation

ROOT = Path(__file__).resolve().parents[2]
SQL_PATH = ROOT / "infrastructure/database/migrations/versions/s06_001_audit.sql"


class AuditHardeningTests(unittest.TestCase):
    def test_identical_replay_at_capacity_is_idempotent(self):
        f = fixture(max_pending=1)
        value = event()
        accepted = f.service.append_intent(value)
        self.assertEqual(f.service.append_intent(value), accepted)
        self.assertEqual(f.store.committed_count(), 1)
        self.assertEqual(len(f.store.pending(10)), 1)

    def test_conflicting_replay_at_capacity_stays_conflict(self):
        from dataclasses import replace

        f = fixture(max_pending=1)
        accepted = issue(f)
        with self.assertRaises(InvariantViolation):
            f.service.append_intent(replace(accepted.event, reason_code="changed"))
        self.assertEqual(f.store.committed(accepted.event.audit_event_id), accepted)

    def test_claimed_event_still_consumes_capacity(self):
        from datetime import timedelta

        f = fixture(max_pending=1)
        accepted = issue(f)
        self.assertTrue(
            f.store.claim(accepted.event.audit_event_id, "claim-1", AT, AT + timedelta(seconds=30))
        )
        with self.assertRaises(DependencyUnavailable):
            issue(f)
        self.assertEqual(f.store.committed_count(), 1)

    def test_quarantined_event_still_consumes_capacity(self):
        f = fixture(max_pending=1)
        accepted = issue(f)
        self.assertTrue(f.store.quarantine(accepted.event.audit_event_id, "transport-unavailable"))
        with self.assertRaises(DependencyUnavailable):
            issue(f)
        self.assertEqual(f.store.committed_count(), 1)

    def test_acked_event_cannot_be_quarantined_or_reactivated(self):
        f = fixture(max_pending=1)
        accepted = issue(f)
        self.assertEqual(f.worker.run().delivered, 1)
        self.assertFalse(f.store.quarantine(accepted.event.audit_event_id, "retry-limit-exceeded"))
        self.assertEqual(f.store.recover_stale(AT), 0)
        self.assertEqual(f.worker.run().delivered, 0)
        issue(f)
        self.assertEqual(f.store.committed_count(), 2)

    def test_synthetic_capacity_race_has_one_accepted_intent(self):
        f = fixture(max_pending=1)
        barrier = Barrier(2, timeout=5)

        def append(index):
            barrier.wait()
            try:
                f.service.append_intent(event(f"race-{index}"))
                return "accepted"
            except DependencyUnavailable:
                return "capacity-denied"

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(append, index) for index in range(2)]
            outcomes = [future.result(timeout=10) for future in futures]
        self.assertCountEqual(outcomes, ["accepted", "capacity-denied"])
        self.assertEqual(f.store.committed_count(), 1)
        self.assertEqual(len(f.store.pending(10)), 1)


class AuditCandidateStaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = SQL_PATH.read_text(encoding="utf-8")

    def test_unreviewed_migration_rejects_before_acquiring_database(self):
        spec = importlib.util.spec_from_file_location(
            "audit_candidate", SQL_PATH.with_suffix(".py")
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.down_revision, "s051_001")
        with patch.object(module.op, "get_bind") as acquire:
            with self.assertRaisesRegex(AuthorizationDenied, "Audit migration blocked"):
                module.upgrade()
        acquire.assert_not_called()

    def test_outbox_scope_is_derived_from_fk_linked_event(self):
        policy = self.sql.split("CREATE POLICY audit_delivery_update", 1)[1].split(";", 1)[0]
        self.assertIn("e.audit_event_id=outbox.audit_event_id", policy)
        self.assertEqual(policy.count("e.organization_id=nullif"), 2)
        self.assertNotIn("USING(organization_id IS NOT NULL)", policy)
        self.assertIn("REFERENCES audit.events(audit_event_id) ON DELETE RESTRICT", self.sql)

    def test_writer_has_insert_and_select_under_scoped_rls(self):
        self.assertIn("GRANT INSERT,SELECT ON audit.events TO eaag_s06_audit_writer", self.sql)
        self.assertIn("GRANT INSERT,SELECT ON audit.outbox TO eaag_s06_audit_writer", self.sql)
        self.assertIn("CREATE POLICY audit_writer_insert", self.sql)
        self.assertIn("CREATE POLICY audit_writer_outbox_insert", self.sql)
        self.assertNotIn("GRANT ALL", self.sql)

    def test_no_unscoped_outbox_policy_remains(self):
        policies = self.sql.split("ALTER TABLE audit.outbox ENABLE ROW LEVEL SECURITY;", 1)[1]
        self.assertNotIn("USING(true)", policies)
        self.assertIn("CREATE POLICY audit_reader_outbox", policies)

    def test_null_scope_and_unverified_workspace_fail_closed(self):
        self.assertIn("OR p_organization_id IS NULL", self.sql)
        self.assertIn("workspace audit ownership validation unavailable", self.sql)
        self.assertIn("organization audit forbids workspace", self.sql)

    def test_capacity_and_chain_check_follow_transaction_lock(self):
        lock = self.sql.index("PERFORM pg_advisory_xact_lock")
        duplicate = self.sql.index("IF FOUND THEN", lock)
        capacity = self.sql.index("o.delivery_state<>'acked'", duplicate)
        head = self.sql.index("IF p_previous_digest IS DISTINCT FROM head_digest", capacity)
        insert = self.sql.index("INSERT INTO audit.events", head)
        self.assertLess(lock, duplicate)
        self.assertLess(duplicate, capacity)
        self.assertLess(capacity, head)
        self.assertLess(head, insert)

    def test_claim_shape_is_fenced_and_time_bounded(self):
        self.assertIn("claim_id varchar(128)", self.sql)
        self.assertIn("AND claim_expires_at>claimed_at", self.sql)
        source = (ROOT / "packages/persistence/src/eaag_persistence/audit.py").read_text()
        self.assertIn('return self.transition(audit_event_id, "ack", attempt_id)', source)
        corrected = (
            ROOT / "infrastructure/database/migrations/versions/s063_001_audit_lease.sql"
        ).read_text()
        self.assertIn("locked.claim_id IS DISTINCT FROM p_claim", corrected)
        self.assertIn("locked.claim_expires_at<=stamp", corrected)
        self.assertLess(
            corrected.index("FOR UPDATE OF o"), corrected.index("stamp := clock_timestamp()")
        )


class AuditPreflightBoundaryTests(unittest.TestCase):
    def load_script(self):
        spec = importlib.util.spec_from_file_location(
            "audit_preflight", ROOT / "scripts/preflight_slice061.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_invalid_tag_cannot_access_configuration_or_database(self):
        import io

        module = self.load_script()
        with (
            patch("sys.argv", ["preflight", "--tag", "../foreign"]),
            patch("sys.stderr", new_callable=io.StringIO),
            patch.object(module, "preflight") as acquire,
        ):
            with self.assertRaises(SystemExit) as denied:
                module.main()
        self.assertEqual(denied.exception.code, 2)
        acquire.assert_not_called()

    def test_failed_preflight_does_not_export_exception_text(self):
        import json
        from unittest.mock import mock_open

        module = self.load_script()
        file = mock_open()
        with (
            patch("sys.argv", ["preflight", "--tag", "negative01"]),
            patch.object(Path, "open", file),
            patch.object(module, "preflight", side_effect=RuntimeError("synthetic-private-value")),
            patch("builtins.print"),
        ):
            self.assertEqual(module.main(), 1)
        emitted = "".join(call.args[0] for call in file.return_value.write.call_args_list)
        self.assertNotIn("synthetic-private-value", emitted)
        result = json.loads(emitted)
        self.assertFalse(result["passed"])
        self.assertFalse(result["databaseMutationAuthorized"])
        self.assertEqual(file.call_args.args[0], "x")
