"""Owner-run H06 diagnostic regressions; no Docker or database required."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import iam_p01_prepare_diagnostic as diagnostic


class PrepareDiagnosticTests(unittest.TestCase):
    def test_default_headers_timestamps_multiline_and_same_backend(self):
        source = "-- comment\nSELECT 'ERROR: this is SQL data';\n\nSELECT 2;\n"
        stream = (
            "2026-12-24T01:00:00.123456789Z 2026-12-24 01:00:00 UTC [17] "
            "ERROR: syntax error at end of input at character 32071\n"
            "2026-12-24T01:00:00Z 2026-12-24 01:00:00 UTC [18] "
            "STATEMENT: unrelated\n"
            "2026-12-24T01:00:00Z 2026-12-24 01:00:00 UTC [17] "
            "STATEMENT: -- comment\n"
            "\tSELECT 'ERROR: this is SQL data';\n\t\n\tSELECT 2;\n"
        )
        records, stats = diagnostic.parse_logs([stream])
        statements, association = diagnostic.failing_statements(records)
        self.assertEqual(stats["headerRecords"], 3)
        self.assertEqual(association["positionMatches"], 1)
        self.assertEqual(diagnostic.normalized(statements[0]),
                         diagnostic.normalized(source))

    def test_streams_and_later_errors_cannot_be_cross_associated(self):
        error = "[1] ERROR: syntax error at end of input at character 32071\n"
        statement = "[1] STATEMENT: SELECT 1;\n"
        records, _ = diagnostic.parse_logs([error, statement])
        self.assertEqual(diagnostic.failing_statements(records)[0], [])
        records, _ = diagnostic.parse_logs([
            error + "[1] ERROR: later error\n" + statement
        ])
        self.assertEqual(diagnostic.failing_statements(records)[0], [])

    def test_missing_pid_and_unknown_continuations_are_explicit(self):
        records, stats = diagnostic.parse_logs([
            "ERROR: syntax error at end of input at character 32071\n"
            "unexpected continuation\nSTATEMENT: SELECT 1;\n"
        ])
        statements, association = diagnostic.failing_statements(records)
        self.assertEqual(statements, [])
        self.assertEqual(stats["unrecognizedLines"], 1)
        self.assertEqual(association["missingBackendIdentity"], 1)

    def test_json_log_embedded_statement_does_not_require_text_header(self):
        records, stats = diagnostic.parse_logs([json.dumps({
            "pid": 42, "error_severity": "ERROR", "state_code": "42601",
            "message": "syntax error", "cursor_position": 32071,
            "statement": "SELECT 1;",
        })])
        self.assertEqual(stats["jsonRecords"], 1)
        self.assertEqual(diagnostic.failing_statements(records)[0], ["SELECT 1;"])

    def test_real_four_candidates_and_unicode_character_position(self):
        path = ROOT / (
            "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql"
        )
        source = path.read_text("utf-8")
        candidates, matches = diagnostic.correlate(ROOT, [source])
        self.assertEqual(len(candidates), 4)
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["migrationRevision"], "acc01_006")
        # H06 is a rebound successor; 514:24 belonged to the preserved H05 hash.
        prefix = source[:diagnostic.POSITION - 1]
        self.assertEqual(matches[0]["sourceLine"], prefix.count("\n") + 1)
        self.assertEqual(matches[0]["sourceColumn"],
                         diagnostic.POSITION - 1 - prefix.rfind("\n"))
        self.assertEqual(matches[0]["matchConfidence"], "exact")
        # CRLF transport is normalized; literal whitespace is not.
        self.assertEqual(diagnostic.normalized("SELECT 'a  b';\r\n"),
                         "SELECT 'a  b';")
        self.assertNotEqual(diagnostic.normalized("SELECT 'a b';"),
                            diagnostic.normalized("SELECT 'a  b';"))

    def test_truncated_or_percent_transformed_statement_is_not_exact(self):
        path = ROOT / (
            "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql"
        )
        source = path.read_text("utf-8")
        for statement in (source[:32071], source.replace("%", "%%")):
            with self.subTest(length=len(statement)):
                self.assertEqual(diagnostic.correlate(ROOT, [statement])[1], [])

    def test_exception_metadata_excludes_message_query_and_parameters(self):
        class DriverError(Exception):
            sqlstate = "42601"
        failure = RuntimeError("postgresql://do-not-disclose")
        failure.orig = DriverError("sensitive statement and credential verifier")
        failure.params = {"password": "do-not-disclose"}
        output = json.dumps(diagnostic.error_metadata(failure))
        self.assertIn("42601", output)
        self.assertNotIn("do-not-disclose", output)
        self.assertNotIn("sensitive", output)
        failure.orig.sqlstate = "password-not-sqlstate"
        self.assertIsNone(diagnostic.error_metadata(failure)["sqlstate"])

    def test_import_failure_is_not_an_unexplained_empty_array(self):
        with patch.dict(sys.modules, {"iam_p01_isolated_owner": None}):
            report = diagnostic.diagnose("not-read")
        self.assertEqual(report["status"], "BLOCKED_IMPORTS")
        self.assertEqual(report["stages"][0]["stage"], "imports")
        self.assertEqual(report["stages"][0]["status"], "failed")
        self.assertFalse(report["writesPerformed"])

    def test_partial_preparation_phase_classifications(self):
        tables = {name: False for name in diagnostic.TABLES}
        snapshot = {
            "schemas": {name: False for name in diagnostic.SCHEMAS},
            "tables": tables, "markerPresent": False,
        }
        self.assertEqual(diagnostic.phase_classification(snapshot),
                         "CONSISTENT_WITH_INSTALLER_ROLLBACK_NOT_OPERATION_ATTRIBUTION")
        snapshot["schemas"]["identity"] = True
        self.assertEqual(diagnostic.phase_classification(snapshot),
                         "INCOMPLETE_OR_UNEXPECTED_INSTALLATION_PRESERVE")
        snapshot.update(ledger=["acc01_006"], installationMatches=[True])
        self.assertEqual(diagnostic.phase_classification(snapshot),
                         "INSTALLER_COMMITTED_VERIFICATION_OR_FIXTURE_PHASE")
        snapshot["fixturePresence"] = {"actor": True, "operator": True}
        self.assertEqual(diagnostic.phase_classification(snapshot),
                         "INCONSISTENT_FIXTURE_CHECKPOINT_PRESERVE")
        snapshot["actorCredentialPresent"] = True
        self.assertEqual(diagnostic.phase_classification(snapshot),
                         "FIXTURES_COMMITTED_ENROLLMENT_PHASE")
        tables["governance.iam_p01_platform_authorities"] = True
        snapshot["enrollmentPresent"] = True
        self.assertEqual(diagnostic.phase_classification(snapshot),
                         "INCONSISTENT_ENROLLMENT_AUDIT_CHECKPOINT_PRESERVE")
        snapshot["enrollmentAuditEventPresent"] = True
        self.assertEqual(diagnostic.phase_classification(snapshot),
                         "ENROLLMENT_COMMITTED_VERIFY_AUDIT_CHAIN_AND_ARTIFACT_PUBLICATION")


if __name__ == "__main__":
    unittest.main()
