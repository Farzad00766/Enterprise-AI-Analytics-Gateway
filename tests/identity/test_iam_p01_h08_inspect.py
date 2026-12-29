"""Owner-run pure H08 policy interpretation tests; no SQL or Docker."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from iam_p01_h08_permission_inspect import (
    H08_CANDIDATE, H08_DIRECTORY, H08_RUN, InspectionRejected,
    closure_binding, diagnose_closure, policy_evidence, policy_form, row_policy_decision,
    policy_clause_evidence, sanitize_historical_errors,
    compare_operation_rules, source_function_definitions,
)
from unittest.mock import patch, Mock


class PolicyInterpretationTests(unittest.TestCase):
    def test_matrix_acl_pass_is_not_full_authorization_and_unknown_stays_unknown(self):
        connection = Mock()
        connection.execute.return_value.scalar_one.side_effect = [True, False, None, False]
        rules = [{
            "id": "test-" + str(index), "kind": "table", "role": "eaag_fp005_management",
            "object": "audit.events", "privilege": "SELECT", "expected": expected,
        } for index, expected in enumerate((True, False, True, True))]
        results = compare_operation_rules(connection, lambda query: query, {
            "schemaVersion": "iam-p01-h08-authorization-operations-v2", "checks": rules,
        })
        self.assertEqual([row["classification"] for row in results], [
            "UNRESOLVED", "INTENTIONALLY_DENIED", "UNRESOLVED", "MISSING_PERMISSION",
        ])
        self.assertTrue(all(not row["behavioralAuthorizationProven"] for row in results))

    def test_guard_source_map_preserves_enrollment_and_nested_integrity_guard(self):
        definitions = source_function_definitions()
        self.assertIn("governance.iam_p01_enroll_platform", definitions)
        enrollment = definitions["governance.iam_p01_enroll_platform"]
        self.assertEqual({row["guardId"] for row in enrollment["guards"]}, {
            "IAM006-ENROLL-BOUNDARY", "IAM006-ENROLL-ELIGIBILITY",
        })
        self.assertIn("read committed", definitions["audit.integrity_lock"]["body"])
        self.assertIn("serializable", definitions["audit.iam_p01_append_scoped"]["body"])

    def test_log_error_retains_structure_and_excludes_statement_values(self):
        prefix = "2026-12-24 13:00:00.123 UTC [123] "
        stream = (
            prefix + 'ERROR:  42501: permission denied for table platform_chain_state\n'
            + prefix + 'CONTEXT:  PL/pgSQL function audit.fp005_platform_chain_lock() line 4 at SQL statement\n'
            + prefix + 'CONTEXT:  PL/pgSQL function governance.iam_p01_enroll_platform(text,text,text,text,timestamptz,text) line 32 at SQL statement\n'
            + prefix + "STATEMENT: SELECT governance.iam_p01_enroll_platform('password-SECRET','PII',NULL)\n"
        ).encode()
        report = sanitize_historical_errors((stream,))
        record = report["records"][0]
        self.assertEqual(record["sqlstate"], "42501")
        self.assertEqual(record["backendPid"], 123)
        self.assertEqual(record["deniedObject"]["sourceCandidates"], ["audit.platform_chain_state"])
        self.assertEqual(record["enrollmentCorrelation"], "MATCHED_ENROLLMENT_STATEMENT_AND_CONTEXT")
        self.assertFalse(record["specificPreparationAttemptCorrelated"])
        self.assertNotIn("SECRET", repr(report))
        self.assertNotIn("PII", repr(report))

    def test_other_backend_timestamp_and_unprefixed_context_never_attribute(self):
        stream = (
            "2026-12-24 13:00:00.123 UTC [123] ERROR: permission denied for schema audit\n"
            "2026-12-24 13:00:00.123 UTC [124] CONTEXT: PL/pgSQL function governance.iam_p01_enroll_platform() line 1 at SQL statement\n"
            "2026-12-24 13:00:00.124 UTC [123] STATEMENT: SELECT governance.iam_p01_enroll_platform('secret')\n"
            "\tPL/pgSQL function audit.fp005_platform_chain_lock() line 4 at SQL statement\n"
        ).encode()
        report = sanitize_historical_errors((stream,))
        self.assertEqual(report["records"][0]["enrollmentCorrelation"], "UNRESOLVED")
        self.assertIsNone(report["records"][0]["sqlstate"])
        self.assertEqual(len(report["uncorrelatedContinuationFrames"]), 1)
        self.assertFalse(report["zeroRowPolicyMatchesExcludeRls"])
        self.assertNotIn("secret", repr(report))

    def test_unknown_object_and_payload_context_are_not_exported(self):
        stream = (
            '2026-12-24 13:00:00 UTC [9] ERROR: permission denied for table "customer_SECRET"\n'
            '2026-12-24 13:00:00 UTC [9] CONTEXT: SQL statement "PL/pgSQL function audit.iam_p01_activity() line 1 at RAISE"\n'
        ).encode()
        report = sanitize_historical_errors((stream,))
        self.assertNotIn("SECRET", repr(report))
        self.assertEqual(report["records"][0]["contexts"], [])
        self.assertTrue(report["records"][0]["deniedObject"]["identifierExcluded"])

    def test_guard_message_is_allowlisted_not_arbitrary_server_text(self):
        report = sanitize_historical_errors((
            b"2026-12-24 13:00:00 UTC [9] ERROR: IAM enrollment boundary denied\n",
        ))
        self.assertEqual(report["records"][0]["guardId"], "IAM006-ENROLL-BOUNDARY")
        self.assertEqual(report["records"][0]["errorCategory"], "EXPLICIT_AUTHORIZATION_GUARD")

    def test_absent_command_inapplicable_policy_clauses_are_not_unknown(self):
        self.assertEqual(policy_clause_evidence("a", "using", None)["status"], "NOT_APPLICABLE")
        self.assertEqual(policy_clause_evidence("r", "withCheck", None)["status"], "NOT_APPLICABLE")
        self.assertEqual(policy_clause_evidence("d", "withCheck", None)["status"], "NOT_APPLICABLE")
        self.assertEqual(policy_clause_evidence("*", "withCheck", None, "singleton")["status"],
                         "INHERITS_USING")
        self.assertEqual(policy_clause_evidence("r", "using", None)["status"], "IMPLICIT_TRUE")
        self.assertFalse(policy_clause_evidence("r", "using", "x::integer=1")["closedGrammarParsed"])

    def test_exact_h08_binding_never_adopts_diagnostic_candidate(self):
        ownership = {
            "runId": H08_RUN, "candidateSha256": H08_CANDIDATE,
            "image": "postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd",
        }
        diagnostic = {
            "runId": H08_RUN, "candidateSha256": H08_CANDIDATE,
            "operation": "enrollment-authority-and-audit", "sqlstate": "42501",
            "transactions": {
                "schema": "committed", "fixtures": "committed", "enrollment": "rolled-back",
            },
        }
        closure_binding(H08_DIRECTORY, ownership, diagnostic)
        for field, wrong in (("runId", "nexus-val-" + "0" * 32),
                             ("candidateSha256", "0" * 64), ("image", "postgres:latest")):
            with self.subTest(field=field), self.assertRaises(InspectionRejected):
                closure_binding(H08_DIRECTORY, {**ownership, field: wrong}, diagnostic)
        with self.assertRaises(InspectionRejected):
            closure_binding(H08_DIRECTORY, ownership, {
                **diagnostic, "candidateSha256": "0" * 64,
            })

    def test_diagnostic_source_failure_stops_before_external_effects(self):
        with patch("subprocess.run") as external:
            report = diagnose_closure(H08_DIRECTORY, "unapproved-manifest.json", "0" * 64)
        external.assert_not_called()
        self.assertEqual(report["status"], "BLOCKED_BEFORE_DOCKER_OR_SQL")
        self.assertFalse(report["historicalFailingStatementAttributed"])
        self.assertFalse(report["staticClosureComplete"])

    def test_diagnostic_catalog_collection_has_no_protected_function_replay(self):
        source = (Path(__file__).resolve().parents[2] /
                  "scripts/iam_p01_h08_permission_inspect.py").read_text("utf-8")
        closure = source.split("def diagnose_closure(", 1)[1].split("def main(", 1)[0]
        for prohibited in ("SET ROLE", "SET SESSION AUTHORIZATION", "EXPLAIN ANALYZE",
                           "SELECT governance.iam_p01_enroll_platform",
                           "INSERT INTO", "UPDATE audit.", "DELETE FROM"):
            self.assertNotIn(prohibited, closure)
        self.assertIn('connection.rollback()', closure)
        self.assertIn('engine.dispose()', closure)
        self.assertIn('"classification": "UNRESOLVED"', closure)

    def test_postgresql_grouped_column_and_array_coercions(self):
        expression = (
            "(((scope_type)::text = 'platform'::text) AND (organization_id IS NULL) "
            "AND (workspace_id IS NULL) AND ((schema_version)::text = 'v1alpha1'::text) "
            "AND ((event_type)::text = ANY ((ARRAY['authentication'::character varying, "
            "'resource-read'::character varying])::text[])))"
        )
        self.assertEqual(policy_form(expression), "PINNED_IDENTITY_ONLY_PLATFORM")
        evidence = policy_evidence(expression)
        self.assertTrue(evidence["closedGrammarParsed"])
        self.assertTrue(evidence["literalValuesExcluded"])

    def test_no_whitespace_or_case_normalization_inside_literals(self):
        for value in ("Platform", "plat form", "platform'' OR true"):
            self.assertEqual(policy_form(f"scope_type='{value}'"), "UNKNOWN")
        for value in ("true OR false", "x::integer=1", "x::text COLLATE other='a'",
                      "scope_type='platform'; SELECT secret", "NOT true"):
            self.assertEqual(policy_form(value), "UNKNOWN")

    def test_pinned_identity_policy_does_not_authorize_enrollment(self):
        expression = (
            "((scope_type = 'platform'::text) AND (organization_id IS NULL) "
            "AND (workspace_id IS NULL) AND (schema_version = 'v1alpha1'::text) "
            "AND (event_type = ANY (ARRAY['authentication'::text, 'resource-read'::text])))"
        )
        form = policy_form(expression)
        self.assertEqual(form, "PINNED_IDENTITY_ONLY_PLATFORM")
        policies = [{"appliesToWriter": True, "command": "a",
                     "permissive": True, "form": form}]
        self.assertEqual(row_policy_decision(policies, "authentication")["decision"], "ALLOWED")
        for kind in ("role-assignment", "principal-change", "authorization-denied"):
            self.assertEqual(row_policy_decision(policies, kind)["decision"], "DENIED")

    def test_null_organization_does_not_satisfy_scoped_equality(self):
        form = policy_form(
            "(organization_id = NULLIF(current_setting('eaag.organization_id'::text, true), ''::text))"
        )
        self.assertEqual(form, "PINNED_ORGANIZATION_SCOPE_EQUALITY")
        self.assertEqual(row_policy_decision([{
            "appliesToWriter": True, "command": "a", "permissive": True, "form": form,
        }], "role-assignment")["decision"], "DENIED")

    def test_unrecognized_or_restrictive_policy_never_claims_definitive_denial(self):
        for expression in ("true", "a OR b", "private_function()", None):
            self.assertEqual(policy_form(expression), "UNKNOWN")
        for form, permissive in (("UNKNOWN", True), ("PINNED_IDENTITY_ONLY_PLATFORM", False)):
            self.assertEqual(row_policy_decision([{
                "appliesToWriter": True, "command": "a",
                "permissive": permissive, "form": form,
            }], "role-assignment")["decision"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
