"""Offline migration source/guard checks; not PostgreSQL syntax or runtime proof."""

import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "infrastructure/database/migrations/versions"
SQL = BASE / "s064_001_audit_integrity.sql"


def migration():
    spec = importlib.util.spec_from_file_location("integrity_migration", SQL.with_suffix(".py"))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


class AuditIntegrityMigrationTests(unittest.TestCase):
    def test_guard_rejects_unauthorized_upgrade_before_getting_connection(self):
        value = migration()
        with (
            patch.object(value, "context", SimpleNamespace(config=SimpleNamespace(attributes={}))),
            patch.object(value.op, "get_bind") as bind,
        ):
            with self.assertRaises(AuthorizationDenied):
                value.upgrade()
            bind.assert_not_called()

    def test_guard_rejects_wrong_predecessor_without_running_sql(self):
        value = migration()
        connection = MagicMock()
        connection.execute.return_value.scalar_one.return_value = "s06_001"
        with (
            patch.object(value, "context", SimpleNamespace(config=SimpleNamespace(
                attributes={"audit_integrity_validation": "slice064-v1"}
            ))),
            patch.object(value.op, "get_bind", return_value=connection),
        ):
            with self.assertRaises(AuthorizationDenied):
                value.upgrade()
        connection.execute.assert_called_once()

    def test_guard_exact_revision_executes_only_candidate_sql(self):
        value = migration()
        connection = MagicMock()
        connection.execute.return_value.scalar_one.return_value = "s063_001"
        with (
            patch.object(value, "context", SimpleNamespace(config=SimpleNamespace(
                attributes={"audit_integrity_validation": "slice064-v1"}
            ))),
            patch.object(value.op, "get_bind", return_value=connection),
        ):
            value.upgrade()
        self.assertEqual(connection.execute.call_count, 2)
        self.assertEqual(str(connection.execute.call_args.args[0]), SQL.read_text())
        self.assertEqual(value.down_revision, "s063_001")
        with self.assertRaises(AuthorizationDenied):
            value.downgrade()

    def test_candidate_sql_has_no_accidental_bind_parameters(self):
        self.assertEqual(set(text(SQL.read_text())._bindparams), set())

    def test_candidate_preserves_post_lock_clock_for_transition_and_dispatch(self):
        sql = SQL.read_text()
        for function in ("transition", "dispatch_ready"):
            body = sql.split(f"FUNCTION audit.{function}(", 1)[1].split("$$;", 1)[0]
            self.assertLess(body.index("audit.integrity_lock(p_org)"), body.index("FOR UPDATE OF o"))
            self.assertLess(body.index("FOR UPDATE OF o"), body.index("stamp := clock_timestamp()"))
        self.assertIn("locked.claim_expires_at<=stamp", sql)
        self.assertIn("locked.claim_expires_at>stamp", sql)

    def test_candidate_has_no_unblock_or_event_repair_statement(self):
        sql = SQL.read_text().upper()
        self.assertNotIn("UPDATE AUDIT.INTEGRITY_BLOCKS", sql)
        self.assertNotIn("DELETE FROM AUDIT.INTEGRITY_BLOCKS", sql)
        self.assertNotIn("UPDATE AUDIT.EVENTS", sql)
        self.assertNotIn("DELETE FROM AUDIT.EVENTS", sql)
        self.assertIn("ON CONFLICT(ORGANIZATION_ID) DO NOTHING", sql)
