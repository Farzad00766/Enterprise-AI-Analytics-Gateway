"""Static/mocked lease contracts only; these tests do not establish PostgreSQL lock behavior."""

import hashlib
import importlib.util
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from eaag_domain.errors import AuthorizationDenied, InvalidValue
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "infrastructure/database/migrations/versions"


def module(path):
    spec = importlib.util.spec_from_file_location("lease_contract_module", ROOT / path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


class AuditLeaseOfflineContracts(unittest.TestCase):
    def sql(self):
        return (BASE / "s063_001_audit_lease.sql").read_text()

    def test_applied_migration_bytes_match_successful_user_execution(self):
        evidence = json.loads((ROOT / "docs/slice-06-2-user-mig01.json").read_text())
        expected = {
            "s06_001_audit.py": "a7dcf0a4fc088e833fb15f8ce66a458e72a36d80d5a0884addab9338aa2c6e7d",
            "s06_001_audit.sql": "7b4e281bc05643294fbc748a10fc3ee0db5021436a6b97088d5cf79e80bd0d3e",
        }
        for name, digest in expected.items():
            path = "infrastructure/database/migrations/versions/" + name
            self.assertEqual(hashlib.sha256((BASE / name).read_bytes()).hexdigest(), digest)
            self.assertEqual(evidence["sources"][path], digest)

    def test_all_historical_migrations_match_fresh_entry_inventory(self):
        before = json.loads((ROOT / "docs/slice-06-3-prechange-inventory.json").read_text())
        for path, row in before["files"].items():
            if path.startswith("infrastructure/database/migrations/"):
                self.assertEqual(
                    hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), row["sha256"]
                )

    def test_incremental_graph_single_head_and_exact_predecessor(self):
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        script = ScriptDirectory.from_config(
            Config(str(ROOT / "infrastructure/database/migrations/alembic.ini"))
        )
        # FP005 infrastructure handoff Stage 04 preserves the FP004 wrappers
        # and forks an exactly guarded FP005 baseline at s072_001.
        self.assertEqual(sorted(script.get_heads()), ["fp004_002", "fp005_008"])
        self.assertEqual(script.get_revision("s072_001").down_revision, "s064_001")
        self.assertEqual(script.get_revision("s064_001").down_revision, "s063_001")
        self.assertEqual(script.get_revision("s063_001").down_revision, "s06_001")
        expected = {
            "s02_001": None, "s03_001": "s02_001", "s04_001": "s03_001",
            "s04_002": "s04_001", "s04_003": "s04_002", "s041_001": "s04_003",
            "s041_002": "s041_001", "s041_003": "s041_002", "s051_001": "s041_003",
            "s06_001": "s051_001", "s063_001": "s06_001", "s064_001": "s063_001",
            "s072_001": "s064_001", "fp004_001": "s072_001", "fp004_002": "fp004_001",
            "fp005_000": "s072_001", "fp005_001": "fp005_000", "fp005_002": "fp005_001",
            "fp005_003": "fp005_002", "fp005_004": "fp005_003", "fp005_005": "fp005_004",
            "fp005_006": "fp005_005", "fp005_007": "fp005_006",
            "fp005_008": "fp005_007",
        }
        revisions = list(script.walk_revisions())
        self.assertEqual(len(revisions), len(expected))
        self.assertEqual({r.revision for r in revisions}, set(expected))
        for revision in revisions:
            self.assertEqual(revision.down_revision, expected[revision.revision])
            self.assertEqual(revision.branch_labels, set())
            self.assertIsNone(revision.dependencies)
        self.assertEqual(script.get_bases(), ["s02_001"])
        self.assertEqual(
            {r.revision for r in revisions if r.is_branch_point}, {"s072_001"},
        )

    def test_default_guard_denies_before_bind(self):
        value = module("infrastructure/database/migrations/versions/s063_001_audit_lease.py")
        with (
            patch.object(value, "context", SimpleNamespace(config=SimpleNamespace(attributes={}))),
            patch.object(value.op, "get_bind") as bind,
        ):
            with self.assertRaises(AuthorizationDenied):
                value.upgrade()
            bind.assert_not_called()

    def test_authorized_guard_requires_exact_predecessor(self):
        value = module("infrastructure/database/migrations/versions/s063_001_audit_lease.py")
        c = MagicMock()
        c.execute.return_value.scalar_one.return_value = "s051_001"
        with (
            patch.object(
                value,
                "context",
                SimpleNamespace(
                    config=SimpleNamespace(attributes={"audit_lease_validation": "slice063-v1"})
                ),
            ),
            patch.object(value.op, "get_bind", return_value=c),
        ):
            with self.assertRaises(AuthorizationDenied):
                value.upgrade()
        self.assertEqual(c.execute.call_count, 1)

    def test_authorized_incremental_replacement_only(self):
        value = module("infrastructure/database/migrations/versions/s063_001_audit_lease.py")
        c = MagicMock()
        c.execute.return_value.scalar_one.return_value = "s06_001"
        with (
            patch.object(
                value,
                "context",
                SimpleNamespace(
                    config=SimpleNamespace(attributes={"audit_lease_validation": "slice063-v1"})
                ),
            ),
            patch.object(value.op, "get_bind", return_value=c),
        ):
            value.upgrade()
        self.assertEqual(c.execute.call_count, 2)
        self.assertIn(
            "CREATE OR REPLACE FUNCTION audit.transition", str(c.execute.call_args.args[0])
        )

    def test_downgrade_never_restores_unsafe_function(self):
        value = module("infrastructure/database/migrations/versions/s063_001_audit_lease.py")
        with self.assertRaises(AuthorizationDenied):
            value.downgrade()

    def test_clock_is_assigned_only_after_scoped_lock(self):
        sql = self.sql()
        body = sql.split("AS $$", 1)[1]
        self.assertNotIn(":=clock_timestamp()", body)
        self.assertEqual(body.count("clock_timestamp()"), 1)
        self.assertLess(
            body.index("PERFORM audit.require_scope(p_org)"), body.index("FOR UPDATE OF o")
        )
        self.assertLess(body.index("e.organization_id=p_org"), body.index("FOR UPDATE OF o"))
        self.assertLess(body.index("FOR UPDATE OF o"), body.index("stamp := clock_timestamp()"))
        self.assertLess(body.index("IF NOT FOUND"), body.index("stamp := clock_timestamp()"))
        self.assertLess(body.index("stamp := clock_timestamp()"), body.index("UPDATE audit.outbox"))

    def test_exclusive_deadline_and_current_nonce_fence_both_paths(self):
        sql = self.sql()
        self.assertIn("locked.claim_expires_at<=stamp", sql)
        self.assertIn("locked.claim_id IS DISTINCT FROM p_claim", sql)
        self.assertIn("locked.claim_expires_at>stamp", sql)
        self.assertIn("locked.claim_id=p_claim", sql)
        self.assertIn("locked.delivery_state='pending' AND p_claim IS NULL", sql)

    def test_claim_bounds_and_atomic_persistent_nonce_preserved(self):
        sql = self.sql()
        for value in (
            "p_ttl NOT BETWEEN 1 AND 300",
            "locked.attempts>=5",
            "attempts=locked.attempts+1",
            "claim_expires_at=stamp+make_interval(secs=>p_ttl)",
            "INSERT INTO audit.claim_ids",
        ):
            self.assertIn(value, sql)
        self.assertNotIn("EXCEPTION WHEN", sql)

    def test_function_security_and_no_permanent_grant_widening(self):
        sql = self.sql()
        self.assertIn("SECURITY DEFINER SET search_path=pg_catalog", sql)
        self.assertIn("SET LOCAL ROLE eaag_s06_audit_delivery", sql)
        self.assertIn("REVOKE CREATE ON SCHEMA audit FROM eaag_s06_audit_delivery", sql)
        for forbidden in (
            "DROP ",
            "DELETE ",
            "TRUNCATE ",
            "ALTER TABLE",
            "CREATE TABLE",
            "CREATE POLICY",
            "BYPASSRLS",
            "GRANT EXECUTE",
            "ALTER SEQUENCE",
        ):
            self.assertNotIn(forbidden, sql)
        self.assertEqual(sql.count("GRANT "), 1)

    def test_sqlalchemy_has_no_accidental_bind_parameters(self):
        self.assertEqual(set(text(self.sql())._bindparams), set())

    def test_workflow_import_never_reads_config(self):
        with (
            patch("audit_validation.load_config") as load,
            patch("sqlalchemy.create_engine") as engine,
        ):
            module("scripts/audit_lease_validation.py")
        load.assert_not_called()
        engine.assert_not_called()

    def test_migration_consent_denied_before_private_read(self):
        value = module("scripts/audit_lease_validation.py")
        with (
            patch(
                "sys.argv",
                ["workflow", "--stage", "migrate", "--tag", "test01", "--reviewed", "cap01"],
            ),
            patch("sys.stderr", new_callable=io.StringIO),
            patch.object(value, "load_config") as load,
        ):
            with self.assertRaises(SystemExit) as denied:
                value.main()
        self.assertEqual(denied.exception.code, 2)
        load.assert_not_called()

    def test_fixture_consent_denied_before_private_read(self):
        value = module("scripts/audit_lease_validation.py")
        with (
            patch(
                "sys.argv",
                ["workflow", "--stage", "reproduce", "--tag", "test01", "--reviewed", "pre01"],
            ),
            patch("sys.stderr", new_callable=io.StringIO),
            patch.object(value, "load_config") as load,
        ):
            with self.assertRaises(SystemExit):
                value.main()
        load.assert_not_called()

    def test_source_mismatch_fails_closed(self):
        value = module("scripts/audit_lease_validation.py")
        with patch.object(
            Path,
            "read_text",
            return_value=json.dumps({"stage": "preflight", "passed": True, "sources": {}}),
        ):
            with self.assertRaises(ValueError):
                value.reviewed("pre01", "reproduce")

    def test_unreproduced_schedule_cannot_authorize_migration_capture(self):
        value = module("scripts/audit_lease_validation.py")
        prior = {
            "stage": "reproduce",
            "passed": True,
            "sources": value.fingerprints(),
            "outcome": "defective-transition-not-reproduced",
        }
        with patch.object(Path, "read_text", return_value=json.dumps(prior)):
            with self.assertRaises(ValueError):
                value.reviewed("rep01", "capture-before")

    def test_security_and_data_comparison_rejects_unexpected_changes(self):
        value = module("scripts/audit_lease_validation.py")
        base = {
            "snapshot": {},
            "sequence": [1, True],
            "privileges": {},
            "security": {
                "boundarySha256": "a",
                "functionDefinitionSha256": {value.TRANSITION: "old"},
            },
        }
        changed = json.loads(json.dumps(base))
        changed["security"]["functionDefinitionSha256"][value.TRANSITION] = "new"
        value.same_state(base, changed, migration=True)
        with self.assertRaises(ValueError):
            value.same_state(base, changed)
        changed["security"]["boundarySha256"] = "widened"
        with self.assertRaises(ValueError):
            value.same_state(base, changed, migration=True)

    def test_fixture_namespace_and_no_cleanup_or_monitoring_grants(self):
        source = (ROOT / "scripts/audit_lease_harness.py").read_text()
        self.assertIn('"af63-" + uuid4().hex', source)
        self.assertIn("pg_blocking_pids", source)
        self.assertIn("clock_timestamp()", source)
        self.assertIn("connections-not-independent", source)
        for forbidden in ("DELETE FROM", "TRUNCATE ", "GRANT ", "pg_monitor", "pg_read_all_stats"):
            self.assertNotIn(forbidden, source)

    def test_corrupt_record_reconstruction_fails_before_worker_quarantine(self):
        from audit_fixtures import event
        from eaag_persistence.audit import PostgresAuditStore

        # Actual domain digest validation, not a mocked rejection.
        with self.assertRaisesRegex(InvalidValue, "audit-integrity-mismatch"):
            PostgresAuditStore._record(
                {
                    **self.reconstruction_fields(event()),
                    "sequence": 1,
                    "previous_digest": None,
                    "integrity_digest": "0" * 64,
                }
            )

    def reconstruction_fields(self, event):
        from eaag_persistence.audit import PostgresAuditStore

        store = MagicMock()
        p = PostgresAuditStore._parameters(store, event, None, "0" * 64)
        mapping = {
            "audit_event_id": "id",
            "schema_version": "schema",
            "event_type": "event_type",
            "occurred_at": "occurred",
            "principal_id": "principal",
            "principal_type": "principal_type",
            "scope_type": "scope",
            "organization_id": "org",
            "workspace_id": "ws",
            "action": "action",
            "resource_id": "resource",
            "resource_kind": "kind",
            "resource_revision": "revision",
            "outcome": "outcome",
            "reason_code": "reason",
            "request_id": "request",
            "correlation_id": "correlation",
            "execution_id": "execution",
            "policy_decision_id": "policy",
            "classification": "classification",
            "attempt_id": "attempt",
            "destination_id": "destination",
            "actor_resolution": "resolution",
        }
        return {
            **{k: p[v] for k, v in mapping.items()},
            "changed_field_names": json.loads(p["fields"]),
        }

    def test_persisted_corruption_diagnostic_worker_cannot_reach_quarantine(self):
        from audit_fixtures import event
        from eaag_application.audit.service import DeliveryWorker, IntegrityVerifier
        from eaag_persistence.audit import PostgresAuditStore

        outbox, transport, clock, references = (MagicMock() for _ in range(4))
        outbox.recover_stale.return_value = 0
        fields = {
            **self.reconstruction_fields(event()),
            "sequence": 1,
            "previous_digest": None,
            "integrity_digest": "0" * 64,
        }
        outbox.pending.side_effect = lambda limit: (PostgresAuditStore._record(fields),)
        worker = DeliveryWorker(outbox, transport, IntegrityVerifier(), clock, references)
        with self.assertRaisesRegex(InvalidValue, "audit-integrity-mismatch"):
            worker.run()
        transport.send.assert_not_called()
        outbox.quarantine.assert_not_called()

    def test_preflight_is_read_only_and_never_invokes_migration(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        (root / "docs").mkdir()
        value = module("scripts/audit_lease_validation.py")
        connection, engine = MagicMock(), MagicMock()
        engine.connect.return_value.__enter__.return_value = connection
        state = {
            "snapshot": {},
            "sequence": [1, True],
            "privileges": {},
            "security": {"boundarySha256": "same", "functionDefinitionSha256": {}},
        }
        with (
            patch("sys.argv", ["workflow", "--stage", "preflight", "--tag", "test01"]),
            patch.object(value, "fingerprints", return_value={"synthetic": "public-hash"}),
            patch.object(value, "load_config", return_value={"migrator": "synthetic-only"}),
            patch.object(value, "TestDatabase") as config,
            patch.object(value, "verify_target"),
            patch.object(value, "inspect", return_value=state),
            patch.object(value, "migrate") as mutate,
            patch.object(value, "ROOT", root),
            patch("builtins.print"),
        ):
            config.return_value.engine.return_value = engine
            self.assertEqual(value.main(), 0)
        mutate.assert_not_called()
        self.assertEqual(connection.execute.call_count, 2)
        self.assertTrue(
            all(
                "SET TRANSACTION READ ONLY" == str(call.args[0])
                for call in connection.execute.call_args_list
            )
        )

    def test_repeat_uses_exact_target_without_admin_or_reprovisioning(self):
        value = module("scripts/audit_lease_validation.py")
        engine = MagicMock()
        with (
            patch.object(value, "revision", return_value="s063_001"),
            patch.object(value, "create_engine") as admin,
            patch.object(value.command, "upgrade") as upgrade,
        ):
            value.migrate({}, engine, repeat=True)
        admin.assert_not_called()
        self.assertEqual(upgrade.call_args.args[1], "s063_001")
        self.assertEqual(
            upgrade.call_args.args[0].attributes["audit_lease_validation"], "slice063-v1"
        )

    def test_failed_migration_still_revokes_temporary_membership(self):
        value = module("scripts/audit_lease_validation.py")
        engine, admin, connection = MagicMock(), MagicMock(), MagicMock()
        admin.begin.return_value.__enter__.return_value = connection
        connection.execute.return_value.one.return_value = (
            value.DATABASE,
            "eaag_s02_admin",
            "eaag_s02_admin",
            value.MARKER,
        )
        with (
            patch.object(value, "TestDatabase") as config,
            patch.object(value, "create_engine", return_value=admin),
            patch.object(value, "revision", return_value="s06_001"),
            patch.object(Path, "read_text", return_value="synthetic-only-not-a-credential"),
            patch.object(value.command, "upgrade", side_effect=ValueError("synthetic-failure")),
        ):
            config.return_value.parsed.return_value.port = 55432
            with self.assertRaises(ValueError):
                value.migrate({"migrator": "synthetic-only"}, engine, repeat=False)
        statements = [str(call.args[0]) for call in connection.execute.call_args_list]
        self.assertIn("GRANT eaag_s06_audit_delivery TO eaag_s02_migrator", statements)
        self.assertEqual(statements[-1], "REVOKE eaag_s06_audit_delivery FROM eaag_s02_migrator")
        admin.dispose.assert_called_once()

    def test_catalog_export_hashes_function_contents_without_disclosing_them(self):
        value = module("scripts/audit_lease_validation.py")
        c = MagicMock()
        c.execute.return_value.all.side_effect = [
            [],
            [],
            [],
            [],
            [],
            [],
            [],
            [("audit.synthetic()", "synthetic-private-body-canary")],
        ]
        result = value.security_projection(c)
        self.assertNotIn("synthetic-private-body-canary", json.dumps(result))
        self.assertEqual(len(result["functionDefinitionSha256"]["audit.synthetic()"]), 64)
        self.assertEqual(len(result["boundarySha256"]), 64)

    def test_harness_rejects_non_boolean_result_without_success_coercion(self):
        from audit_lease_harness import HarnessFailure, LeaseHarness
        from eaag_domain.values import OrganizationId

        harness = LeaseHarness.__new__(LeaseHarness)
        harness.org = OrganizationId("af63-synthetic")
        harness.event_id = "af63-synthetic-event"
        c = MagicMock()
        c.execute.return_value.scalar_one.return_value = 1
        with self.assertRaises(HarnessFailure):
            harness.transition(c, "ack")
