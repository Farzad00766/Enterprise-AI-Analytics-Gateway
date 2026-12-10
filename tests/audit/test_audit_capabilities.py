"""Offline capability/guard/provisioning contracts; never opens a database connection."""

import importlib.util
import json
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, mock_open, patch

from audit_fixtures import ORG_A, event
from eaag_domain.audit import compute_digest
from eaag_domain.errors import AuthorizationDenied
from eaag_domain.values import OrganizationId
from eaag_persistence.audit import PostgresAuditStore
from eaag_persistence.configuration import MARKER, TestDatabase
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[2]


def script(name):
    spec = importlib.util.spec_from_file_location("audit_candidate_module", ROOT / name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AuditCapabilityContracts(unittest.TestCase):
    def test_caught_database_failure_cannot_acknowledge_aborted_commit(self):
        from eaag_domain.errors import DependencyUnavailable
        from psycopg.pq import TransactionStatus

        value = self.store()
        connection = MagicMock()
        value.engine.begin.return_value.__enter__.return_value = connection
        connection.connection.driver_connection.info.transaction_status = TransactionStatus.INERROR
        with patch("eaag_persistence.audit.verify_target"):
            with self.assertRaises(DependencyUnavailable):
                with value.transaction():
                    pass

    def store(self):
        return PostgresAuditStore(MagicMock(), ORG_A, reader=MagicMock(), delivery=MagicMock())

    def test_worker_profile_has_bounded_ttl_and_attempts(self):
        from audit_fixtures import fixture
        from eaag_application.audit.service import DeliveryWorker, IntegrityVerifier
        from eaag_domain.errors import InvalidValue

        f = fixture()
        for bounds in (
            {"claim_ttl_seconds": 0},
            {"claim_ttl_seconds": 301},
            {"claim_ttl_seconds": True},
            {"max_attempts": 6},
        ):
            with self.assertRaises(InvalidValue):
                DeliveryWorker(
                    f.store, f.transport, IntegrityVerifier(), f.clock, f.references, **bounds
                )

    def test_failed_quarantine_does_not_report_persisted_transition(self):
        from audit_fixtures import fixture, issue

        f = fixture()
        issue(f)
        f.worker.max_attempts = 0
        with patch.object(f.store, "quarantine", return_value=False):
            report = f.worker.run()
        self.assertEqual(report.quarantined, 0)
        self.assertEqual(f.store.pending_count(), 1)

    def test_explicit_scope_required_before_any_connection(self):
        engine = MagicMock()
        with self.assertRaises(AuthorizationDenied):
            PostgresAuditStore(engine, None, reader=engine, delivery=engine)
        engine.connect.assert_not_called()

    def test_foreign_event_rejects_before_sql(self):
        value = self.store()
        other = PostgresAuditStore(
            MagicMock(), OrganizationId("other"), reader=MagicMock(), delivery=MagicMock()
        )
        c = MagicMock()
        with self.assertRaises(AuthorizationDenied):
            other.append_intent_on(c, event())
        c.execute.assert_not_called()
        self.assertEqual(value.organization_id, ORG_A)

    def test_inactive_participant_rejects_before_sql(self):
        c = MagicMock()
        c.in_transaction.return_value = False
        with self.assertRaises(AuthorizationDenied):
            self.store().append_intent_on(c, event())
        c.execute.assert_not_called()

    def test_verification_precedes_pool_checkout(self):
        value = self.store()
        order = []

        @contextmanager
        def begin():
            order.append("checkout")
            yield MagicMock()

        value.engine.begin = begin
        with patch(
            "eaag_persistence.audit.verify_target", side_effect=lambda *a: order.append("verify")
        ):
            with value.transaction():
                order.append("body")
        self.assertEqual(order, ["verify", "checkout", "body"])

    def test_transaction_scope_is_local_and_bound(self):
        value = self.store()
        c = MagicMock()
        value.engine.begin.return_value.__enter__.return_value = c
        with patch("eaag_persistence.audit.verify_target"):
            with value.transaction():
                pass
        call = c.execute.call_args_list[-1]
        self.assertIn("set_config('eaag.organization_id',:org,true)", str(call.args[0]))
        self.assertEqual(call.args[1], {"org": ORG_A.value})

    def test_parameters_are_closed_and_metadata_json_encoded(self):
        value = event()
        params = self.store()._parameters(value, None, compute_digest(value))
        self.assertEqual(json.loads(params["fields"]), ["status"])
        self.assertEqual(params["digest"], compute_digest(value))
        self.assertNotIn("password", params)
        self.assertNotIn("delivery_state", params)

    def test_readback_preserves_canonical_event_and_digest(self):
        store = self.store()
        value = event()
        p = store._parameters(value, None, compute_digest(value))
        row = dict(
            audit_event_id=p["id"],
            schema_version=p["schema"],
            event_type=p["event_type"],
            occurred_at=p["occurred"].isoformat(),
            principal_id=p["principal"],
            principal_type=p["principal_type"],
            scope_type=p["scope"],
            organization_id=p["org"],
            workspace_id=p["ws"],
            action=p["action"],
            resource_id=p["resource"],
            resource_kind=p["kind"],
            resource_revision=p["revision"],
            outcome=p["outcome"],
            reason_code=p["reason"],
            request_id=p["request"],
            correlation_id=p["correlation"],
            execution_id=p["execution"],
            policy_decision_id=p["policy"],
            classification=p["classification"],
            changed_field_names=json.loads(p["fields"]),
            attempt_id=p["attempt"],
            destination_id=p["destination"],
            actor_resolution=p["resolution"],
            sequence=17,
            previous_digest=None,
            integrity_digest=p["digest"],
        )
        record = store._record(row)
        self.assertEqual(record.event, value)
        self.assertEqual(record.integrity_digest, compute_digest(value))

    def test_audit_role_configuration_still_rejects_remote_or_owner(self):
        for role in ("eaag_s06_audit", "eaag_s06_read", "eaag_s06_dispatch"):
            self.assertEqual(
                TestDatabase(
                    f"postgresql+psycopg://{role}@127.0.0.1:55432/eaag_slice02_test", MARKER
                )
                .parsed()
                .username,
                role,
            )
        for target in (
            "postgresql+psycopg://eaag_s06_audit@foreign/eaag_slice02_test",
            "postgresql+psycopg://eaag_s06_audit_writer@127.0.0.1/eaag_slice02_test",
        ):
            with self.assertRaises(AuthorizationDenied):
                TestDatabase(target, MARKER).parsed()


class AuditProvisioningContracts(unittest.TestCase):
    def test_role_inspection_rejects_superuser_before_privilege_changes(self):
        module = script("scripts/audit_validation.py")
        c = MagicMock()
        c.execute.return_value.all.return_value = [
            ("eaag_s06_audit", True, False, True, False, False, False)
        ]
        with self.assertRaises(ValueError):
            module.inspect_roles(c, {"audit": "opaque"}, complete=False)
        self.assertEqual(c.execute.call_count, 1)

    def test_snapshot_exports_only_counts_and_hashes(self):
        module = script("scripts/audit_validation.py")
        c = MagicMock()
        c.execute.side_effect = [
            SimpleNamespace(all=lambda: [("identity", "principals")]),
            [({"synthetic-private-field": "not-for-evidence"},)],
        ]
        result = module.snapshot(c)
        self.assertNotIn("not-for-evidence", json.dumps(result))
        self.assertEqual(result["identity.principals"]["count"], 1)
        self.assertEqual(len(result["identity.principals"]["sha256"]), 64)

    def test_migration_guard_allows_only_explicit_candidate_workflow(self):
        module = script("infrastructure/database/migrations/versions/s06_001_audit.py")
        c = MagicMock()
        with (
            patch.object(
                module,
                "context",
                SimpleNamespace(
                    config=SimpleNamespace(attributes={"audit_candidate_validation": "slice062-v1"})
                ),
            ),
            patch.object(module.op, "get_bind", return_value=c),
        ):
            module.upgrade()
        c.execute.assert_called_once()
        self.assertEqual(module.down_revision, "s051_001")
        self.assertFalse(module.AUDIT_CANDIDATE_REVIEW_COMPLETE)

    def test_sql_script_has_no_accidental_sqlalchemy_bind_parameters(self):
        sql = (ROOT / "infrastructure/database/migrations/versions/s06_001_audit.sql").read_text()
        self.assertEqual(set(text(sql)._bindparams), set())

    def test_provision_requires_explicit_migration_and_fixture_authorization(self):
        import io

        module = script("scripts/audit_validation.py")
        with (
            patch(
                "sys.argv",
                ["validation", "--stage", "provision", "--tag", "test01", "--reviewed", "pre01"],
            ),
            patch("sys.stderr", new_callable=io.StringIO),
            patch.object(module, "load_config") as load,
        ):
            with self.assertRaises(SystemExit) as denied:
                module.main()
        self.assertEqual(denied.exception.code, 2)
        load.assert_not_called()

    def test_private_configuration_backup_and_repeat_do_not_overwrite(self):
        module = script("scripts/audit_validation.py")
        directory = Path(tempfile.gettempdir()) / "opencode"
        directory.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            state = Path(tmp)
            (state / "connections.json").write_text(
                json.dumps({"existing": "synthetic-private-old"})
            )
            with patch.object(module, "STATE", state):
                updated = {"existing": "synthetic-private-old", "audit": "synthetic-private-new"}
                module.save_private(updated, "first")
                self.assertEqual(json.loads((state / "connections.json").read_text()), updated)
                self.assertEqual(
                    json.loads((state / "connections-audit-first.backup").read_text()),
                    {"existing": "synthetic-private-old"},
                )
                with self.assertRaises(FileExistsError):
                    module.save_private({"replacement": "not-authorized"}, "first")
                self.assertEqual(json.loads((state / "connections.json").read_text()), updated)

    def test_read_only_stage_never_calls_provision(self):
        module = script("scripts/audit_validation.py")
        c = MagicMock()
        engine = MagicMock()
        engine.connect.return_value.__enter__.return_value = c
        file = mock_open()
        with (
            patch("sys.argv", ["validation", "--stage", "preflight", "--tag", "pre01"]),
            patch.object(module, "fingerprints", return_value={}),
            patch.object(module, "load_config", return_value={"migrator": "opaque"}),
            patch.object(module, "TestDatabase") as config,
            patch.object(module, "verify_target"),
            patch.object(module, "revision", return_value="s051_001"),
            patch.object(module, "inspect_roles"),
            patch.object(module, "snapshot", return_value={}),
            patch.object(module, "security_snapshot", return_value="safe"),
            patch.object(module, "provision") as mutate,
            patch.object(Path, "open", file),
            patch.object(Path, "exists", return_value=False),
            patch("builtins.print"),
        ):
            config.return_value.engine.return_value = engine
            self.assertEqual(module.main(), 0)
        mutate.assert_not_called()
        self.assertTrue(all("READ ONLY" in str(call.args[0]) for call in c.execute.call_args_list))
        self.assertEqual(file.call_args.args[0], "x")

    def test_capability_owners_have_fixed_paths_and_no_public_execution(self):
        sql = (ROOT / "infrastructure/database/migrations/versions/s06_001_audit.sql").read_text()
        for name in (
            "append_event",
            "append_head",
            "read_event",
            "counts",
            "delivery_row",
            "pending_events",
            "transition",
            "recover",
        ):
            body = sql.split(f"CREATE FUNCTION audit.{name}(", 1)[1].split("END $$;", 1)[0]
            self.assertIn("SECURITY DEFINER SET search_path=pg_catalog", body)
            self.assertIn(f"REVOKE ALL ON FUNCTION audit.{name}(", sql)
        self.assertNotIn("GRANT ALL", sql)
        self.assertIn("REVOKE CREATE ON SCHEMA audit", sql)

    def test_fixture_source_retains_rows_and_requires_explicit_consent(self):
        source = (ROOT / "tests/integration/audit/test_audit_postgresql.py").read_text()
        self.assertIn("EAAG_AUDIT_FIXTURES_AUTHORIZED", source)
        self.assertIn("uuid4().hex", source)
        cleanup = source.split("def reset(self):", 1)[1].split("def mutate", 1)[0]
        self.assertNotIn(".execute(", cleanup)
        self.assertIn("Exact cleanup table list: []", cleanup)
