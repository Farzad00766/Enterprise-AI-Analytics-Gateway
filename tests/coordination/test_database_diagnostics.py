"""Safe diagnostic allowlisting preserves public exception sanitization; no database used."""

import importlib.util
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from eaag_domain.errors import AuthorizationDenied, InvariantViolation
from eaag_persistence.diagnostics import capture_test_failures
from eaag_persistence.repositories import database_call
from sqlalchemy.exc import DBAPIError


class DiagnosticsTests(unittest.TestCase):
    def reject(self, primary, state="42501"):
        original = Exception("raw driver secret must never be reported")
        original.sqlstate = state
        original.diag = SimpleNamespace(message_primary=primary)

        def operation():
            raise DBAPIError(
                "SQL secret", {"secret": "parameter secret"}, original, hide_parameters=True
            )

        return operation

    def test_identifier_privilege_diagnostic_and_public_error_are_separate(self):
        with capture_test_failures() as events:
            with self.assertRaises(AuthorizationDenied) as rejected:
                database_call(
                    self.reject("permission denied for function valid_identifier"),
                    capability="identity.disable_coordinated",
                )
        self.assertEqual(str(rejected.exception), "Database operation denied")
        self.assertIsNone(rejected.exception.__cause__)
        self.assertEqual(
            events,
            [
                {
                    "sqlstate": "42501",
                    "category": "insufficient-privilege",
                    "stage": "identifier-check-function-execute",
                    "capability": "identity.disable_coordinated",
                }
            ],
        )
        self.assertNotIn("secret", json.dumps(events))

    def test_unknown_driver_messages_and_unknown_capability_are_not_disclosed(self):
        with capture_test_failures() as events:
            with self.assertRaises(AuthorizationDenied):
                database_call(
                    self.reject("private credentials password secret"), capability="secret"
                )
        self.assertEqual(events[0]["stage"], "unclassified")
        self.assertEqual(events[0]["capability"], "owned-persistence")
        self.assertNotIn("secret", json.dumps(events))

    def test_legacy_guard_is_distinguished_from_missing_privilege(self):
        with capture_test_failures() as events:
            with self.assertRaises(AuthorizationDenied):
                database_call(self.reject("coordinated Identity path required"))
        self.assertEqual(events[0]["category"], "explicit-security-guard")

    def test_nested_capture_is_scoped_and_disabled_by_default(self):
        with self.assertRaises(AuthorizationDenied):
            database_call(self.reject("permission denied for function valid_identifier"))
        with capture_test_failures() as outer:
            with capture_test_failures() as inner:
                with self.assertRaises(AuthorizationDenied):
                    database_call(self.reject("coordinated Identity path required"))
            self.assertEqual(outer, [])
            self.assertEqual(len(inner), 1)

    def test_forward_migration_executes_one_narrow_grant(self):
        root = Path(__file__).resolve().parents[2]
        path = (
            root
            / "infrastructure/database/migrations/versions/s041_003_identifier_check_privilege.py"
        )
        spec = importlib.util.spec_from_file_location("corrective_migration", path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        connection = Mock()
        with patch.object(migration.op, "get_bind", return_value=connection):
            migration.upgrade()
        self.assertEqual(migration.down_revision, "s041_002")
        connection.execute.assert_called_once()
        self.assertEqual(
            str(connection.execute.call_args.args[0]),
            "GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) "
            "TO eaag_s041_identity_cap",
        )
        with self.assertRaises(AuthorizationDenied):
            migration.downgrade()

    def test_race_helper_rejects_unrelated_authorization_and_constraint_errors(self):
        root = Path(__file__).resolve().parents[2]
        path = root / "tests/integration/coordination/test_coordinated_postgresql.py"
        spec = importlib.util.spec_from_file_location("race_helper_regression", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        case = module.CoordinationPostgresTests("test_a_disable_races_assignment_revocation")
        for error in (
            AuthorizationDenied("Database operation denied"),
            InvariantViolation("unrelated constraint"),
        ):

            def failing(error=error):
                raise error

            with self.assertRaises(type(error)):
                case.race(failing, lambda: None)
