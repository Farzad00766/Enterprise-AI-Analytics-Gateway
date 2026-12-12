"""Focused tests only: no target connections, private files or Docker operations."""

import json
import os
import sys
import unittest
from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, Mock, patch

import diagnose_slice0726_target as diagnostic
import run_slice0726_target as owner
import slice072_catalog as catalog
import slice0726_target as targets


class TargetDiagnosticTests(unittest.TestCase):
    def args(self):
        return Namespace(config="not-read", admin_file="not-read")

    def test_candidate04_bindings_are_unchanged(self):
        diagnostic.validate_sources()

    def test_successful_progression_and_read_only_defaults(self):
        evidence = diagnostic.Evidence()
        target = Mock()

        def capture(_, state):
            self.assertIn("default_transaction_read_only=on", os.environ["PGOPTIONS"])
            for boundary in diagnostic.BOUNDARIES[4:10]:
                state.complete(boundary)

        with (
            patch.object(diagnostic, "validate_sources"),
            patch.object(owner, "private_path", side_effect=lambda p: p),
            patch.object(targets, "load_target", return_value=target),
            patch.object(diagnostic, "compare_system_identifier"),
            patch.object(diagnostic, "capture_with_boundaries", side_effect=capture),
            patch.dict(os.environ, {"PGOPTIONS": "original"}),
        ):
            diagnostic.run(self.args(), evidence)
            self.assertEqual(os.environ["PGOPTIONS"], "original")
        self.assertEqual(evidence.report["completedBoundaries"], list(diagnostic.BOUNDARIES[:10]))
        self.assertEqual(evidence.report["exitCode"], 0)
        self.assertTrue(evidence.report["systemIdentifierVerified"])

    def test_first_failed_boundary_and_allowlisted_invariant(self):
        for index in range(10):
            evidence = diagnostic.Evidence()
            for boundary in diagnostic.BOUNDARIES[:index]:
                evidence.complete(boundary)
            error = ValueError("unexpected-attribution-revision")
            try:
                evidence.step(diagnostic.BOUNDARIES[index], Mock(side_effect=error))
            except ValueError as caught:
                evidence.failure(caught)
            self.assertEqual(evidence.report["firstFailedBoundary"], diagnostic.BOUNDARIES[index])
            self.assertEqual(evidence.report["invariantCode"], "unexpected-attribution-revision")

    def test_unknown_exception_and_sqlstate_are_sanitized(self):
        evidence = diagnostic.Evidence()
        error = RuntimeError("PRIVATE_CONNECTION_STRING", {"password": "PRIVATE"})
        error.orig = Mock(sqlstate="PRIVATE_STATE")
        evidence.failure(error)
        self.assertEqual(evidence.report["invariantCode"], "unclassified")
        self.assertEqual(evidence.report["exceptionCategory"], "unclassified")
        self.assertNotIn("PRIVATE", json.dumps(evidence.report))
        error.orig.sqlstate = "42501"
        evidence.failure(error)
        self.assertEqual(evidence.report["sqlstate"], "42501")

    def test_actual_catalog_comparison_is_not_replaced_and_only_hashes_leave(self):
        evidence = diagnostic.Evidence()
        actual = {
            "projection": {
                name: []
                for name in (
                    "roles",
                    "memberships",
                    "schemas",
                    "relations",
                    "columns",
                    "functions",
                    "policies",
                )
            },
            "functionDefinitionSha256": {},
        }
        expected = json.loads(json.dumps(actual))
        actual["projection"]["roles"] = [["PRIVATE_ROLE_DETAIL"]]
        # All delta predicates remain active: supply the expected v2 additions so the
        # original comparator reaches the final projection comparison.
        actual["projection"]["functions"] = [["audit", name] for name in catalog.FUNCTIONS]
        actual["projection"]["columns"] = [
            ["audit", "events", name, None] for name in catalog.ACTORS
        ]
        actual["projection"]["policies"] = [
            [
                "organization",
                "workspaces",
                "audit_workspace_owner_read",
                "PERMISSIVE",
                "{" + catalog.READER + "}",
                "SELECT",
                "((organization_id)::text = NULLIF(current_setting("
                "'eaag.organization_id'::text, true), ''::text))",
                None,
            ]
        ]

        def exercise(_):
            catalog.verify_delta(actual, expected, temporary=False)

        previous = sys.gettrace()
        with patch.object(targets, "read_policy", side_effect=exercise):
            try:
                diagnostic.capture_with_boundaries(Mock(), evidence)
            except ValueError as error:
                evidence.failure(error)
        self.assertIs(sys.gettrace(), previous)
        self.assertEqual(evidence.report["firstFailedBoundary"], "catalog-projection")
        self.assertEqual(evidence.report["invariantCode"], "unapproved-catalog-delta")
        mismatch = evidence.report["catalogSectionMismatches"]
        self.assertEqual([item["section"] for item in mismatch], ["roles"])
        self.assertEqual(
            mismatch[0]["actualSha256"], diagnostic.canonical([["PRIVATE_ROLE_DETAIL"]])
        )
        self.assertNotIn("PRIVATE", json.dumps(evidence.report))

    def test_missing_authorization_prevents_any_work(self):
        with patch.object(diagnostic, "run") as run:
            for consent in ([], ["--authorize-owner"], ["--authorize-read-only"]):
                with self.subTest(consent=consent), self.assertRaises(SystemExit):
                    diagnostic.main(
                        [
                            "--config",
                            "unused",
                            "--admin-file",
                            "unused",
                            "--output",
                            "unused",
                            *consent,
                        ]
                    )
        run.assert_not_called()

    def test_system_identifier_comparison_has_only_read_only_statements(self):
        target = Mock(target_id="a" * 32)
        container = {
            "Config": {
                "Image": "postgres:17.7-bookworm",
                "Labels": {
                    "com.docker.compose.project": "eaag-s0726-policy",
                    "eaag.test-only": "s0726-policy-isolated",
                },
            },
            "Mounts": [
                {
                    "Type": "volume",
                    "Name": "eaag-s0726-policy-data",
                    "Destination": "/var/lib/postgresql/data",
                }
            ],
            "NetworkSettings": {
                "Ports": {"5432/tcp": [{"HostIp": "127.0.0.1", "HostPort": "55436"}]},
            },
        }
        cluster = "123456789012345"
        engine = MagicMock()
        connection = engine.connect.return_value.__enter__.return_value
        connection.execute.return_value.one.return_value = (
            owner.DATABASE,
            owner.ADMIN,
            owner.ADMIN,
            owner.VERSION,
            cluster,
        )
        connection.execute.return_value.scalar_one.return_value = True
        password_path = Mock()
        password_path.read_text.return_value = "unused-synthetic-password"
        for observed in (cluster, "999999999999999"):
            connection.execute.return_value.one.return_value = (
                owner.DATABASE,
                owner.ADMIN,
                owner.ADMIN,
                owner.VERSION,
                observed,
            )
            with (
                patch.object(
                    owner,
                    "docker",
                    side_effect=[
                        "a" * 64,
                        json.dumps([container]),
                        cluster,
                    ],
                ) as docker,
                patch.object(owner, "private_path", return_value=password_path),
                patch("sqlalchemy.create_engine", return_value=engine),
            ):
                if observed == cluster:
                    diagnostic.compare_system_identifier(target, "unused")
                else:
                    with self.assertRaisesRegex(ValueError, "admin-target-mismatch"):
                        diagnostic.compare_system_identifier(target, "unused")
                self.assertIn("BEGIN READ ONLY;", docker.call_args.args[-1])
                self.assertEqual(docker.call_args.args[0], "exec")
        statements = [str(call.args[0]) for call in connection.execute.call_args_list]
        self.assertIn("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY", statements)
        self.assertTrue(all(s.startswith(("SELECT ", "SET ")) for s in statements))

    def test_actual_constraint_failure_is_identified(self):
        evidence = diagnostic.Evidence()
        with patch.object(
            targets, "read_policy", side_effect=lambda _: catalog.verify_constraints([], "")
        ):
            try:
                diagnostic.capture_with_boundaries(Mock(), evidence)
            except ValueError as error:
                evidence.failure(error)
        self.assertEqual(evidence.report["firstFailedBoundary"], "constraints")
        self.assertEqual(
            evidence.report["invariantCode"], "unexpected-reviewed-attribution-constraint-set"
        )

    def test_canonical_configuration_is_rejected_without_opening_it(self):
        with self.assertRaisesRegex(ValueError, "canonical-configuration-is-forbidden"):
            targets.load_target(Path(".slice02-test") / "not-accessed")
        with patch.object(owner, "private_path", side_effect=lambda p: p):
            urls = {
                key: f"postgresql+psycopg://{role}:unused@127.0.0.1:55432/{targets.DATABASE}"
                for key, role in targets.ROLES.items()
            }
            with self.assertRaisesRegex(ValueError, "address-or-role"):
                targets.PolicyTarget("a" * 32, urls)

    def test_failure_is_published_and_existing_evidence_is_preserved(self):
        with TemporaryDirectory() as folder:
            output = Path(folder) / "diagnostic.json"
            args = [
                "--config",
                "unused",
                "--admin-file",
                "unused",
                "--output",
                str(output),
                "--authorize-owner",
                "--authorize-read-only",
            ]
            with patch.object(diagnostic, "run", side_effect=RuntimeError("PRIVATE")) as run:
                self.assertEqual(diagnostic.main(args), 1)
                raw = output.read_bytes()
                self.assertNotIn(b"PRIVATE", raw)
                self.assertEqual(json.loads(raw)["firstFailedBoundary"], "reviewed-evidence")
                self.assertEqual(diagnostic.main(args), 1)
                self.assertEqual(output.read_bytes(), raw)
                self.assertEqual(run.call_count, 1)
            marker = output.with_suffix(".reserved")
            marker.mkdir()
            self.assertEqual(diagnostic.main(args), 1)
            self.assertTrue(marker.is_dir())

    def test_no_provisioning_migration_or_fixture_calls(self):
        with (
            patch.object(owner, "initialize") as initialize,
            patch.object(owner, "migrate") as migrate,
            patch.object(owner, "admin_engine") as admin_engine,
            patch.object(diagnostic, "validate_sources", side_effect=ValueError("STOP")),
        ):
            with self.assertRaises(ValueError):
                diagnostic.run(self.args(), diagnostic.Evidence())
        initialize.assert_not_called()
        migrate.assert_not_called()
        admin_engine.assert_not_called()


if __name__ == "__main__":
    unittest.main()
