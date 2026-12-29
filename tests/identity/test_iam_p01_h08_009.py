"""H08/009 source/fake-port regressions. Owner execution only; never connects.

The policy fixture models ONLY the two regexp_replace/string-equality clauses,
not PostgreSQL SQL, ACL, RLS or MVCC execution. Other catalog predicates are
explicit fake-port inputs. Live PostgreSQL validation remains a separate gate.
"""
import ast
import re
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from sqlalchemy import URL
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.iam_authorization_envelope import verify_iam_authorization_envelope
from eaag_persistence.iam_isolated_target import IsolatedTargetVerifier

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import acc01_migrate as installer
import iam_p01_authorization_successor as successor
from iam_p01_preparation import PreparationTrace
from isolated_validation import plan

SNAPSHOT = ROOT / (
    "docs/source-snapshots/iam-p01-h08-008/packages/persistence/src/"
    "eaag_persistence/iam_authorization_envelope.py"
)
PG17_SCOPE = (
    "((organization_id)::text = NULLIF(current_setting("
    "'eaag.organization_id'::text, true), ''::text))"
)
LEGACY_REFERENCE = "organization_id=nullifcurrent_setting'eaag.organization_id',true,''"
PG17_REFERENCE = "organization_id=NULLIFcurrent_setting'eaag.organization_id',true,''"
FAILED_008_RUN = "nexus-val-65c4eb20cff94f86a7beacccc43d0678"
SCALAR_DEFAULT = object()


def query_from_source(source):
    tree = ast.parse(source)
    queries = [
        node.args[0].value for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and node.func.attr == "exec_driver_sql" and node.args
        and isinstance(node.args[0], ast.Constant)
    ]
    if len(queries) != 1:
        raise AssertionError("Expected the one fixed envelope query")
    return queries[0]


def policy_references_match(query, expressions):
    """Translate just the fixed POSIX whitespace class for ASCII fixtures."""
    patterns = re.findall(
        r"regexp_replace\(pg_get_expr\(polqual,polrelid\),\s*'([^']+)','',\s*'g'\)",
        query,
    )
    references = re.findall(r"\$scope\$(.*?)\$scope\$", query, re.S)
    if len(patterns) != 2 or len(references) != 2 or len(expressions) != 2:
        raise AssertionError("Expected exactly two fixed scope comparisons")
    return all(
        expression is not None
        and re.sub(pattern.replace("[[:space:]()]", r"[\s()]"), "", expression) == expected
        for expression, pattern, expected in zip(expressions, patterns, references)
    )


class Result:
    def __init__(self, value=None, *, rows=()):
        self.value, self.rows, self.rowcount = value, rows, 1

    def scalar_one(self):
        return self.value

    def one(self):
        if self.value is not None or not self.rows:
            return self.value
        return self.rows[0]

    def all(self):
        return list(self.rows)

    def scalars(self):
        return self


class CatalogConnection:
    """Records source dispatch; no SQL interpreter, engine or socket."""
    def __init__(self, ownership, *, revision=None, role="nexus_validation_owner",
                 present=True, metadata=True, expressions=(PG17_SCOPE, PG17_SCOPE)):
        self.ownership, self.revision, self.role = ownership, revision, role
        self.present, self.metadata, self.expressions = present, metadata, expressions
        self.initialized = revision == "acc01_008"
        self.scalar_override = SCALAR_DEFAULT
        self.applied, self.queries, self.observations = [], [], []
        self.commit_count = self.rollback_count = 0
        self.committed_revision = revision
        self.connection = SimpleNamespace(driver_connection=MagicMock())
        self.engine = SimpleNamespace(url=URL.create(
            "postgresql+psycopg", username=role, host="127.0.0.1",
            port=ownership["port"], database=ownership["database"],
        ))
        self.migrations = {
            path.read_text("utf-8"): path.name.split("_", 2)[0] + "_" + path.name.split("_", 2)[1]
            for path in (ROOT / "deployments/local/acc01/migrations").glob("acc01_00[1-8]_*.sql")
        }

    def exec_driver_sql(self, query):
        self.queries.append(query)
        if query in self.migrations:
            revision = self.migrations[query]
            self.applied.append(revision)
            if revision == "acc01_008":
                self.initialized = True
            return Result()
        if "$scope$" in query:
            self.observations.append((id(self), self.revision, self.initialized, self.commit_count))
            ready = (
                self.present and self.initialized and self.metadata
                and policy_references_match(query, self.expressions)
            )
            return Result(ready if self.scalar_override is SCALAR_DEFAULT else self.scalar_override)
        if "SELECT to_regnamespace('identity') IS NULL" in query:
            return Result(True)
        if "pg_control_system()" in query and query.startswith("SELECT current_database()"):
            return Result((
                self.ownership["database"], self.role, self.role,
                self.ownership["clusterId"], self.ownership["marker"], 170007,
            ))
        if query.startswith("SELECT current_database(),session_user,current_user,"):
            return Result((self.ownership["database"], self.role, self.role, 170007,
                           self.ownership["marker"]))
        if query.startswith("SELECT task_id,cluster_id"):
            return Result(rows=[(self.ownership["runId"], self.ownership["clusterId"])])
        if query.startswith("SELECT version_num"):
            return Result(rows=[self.revision])
        if query.startswith("SELECT (SELECT version_num"):
            return Result((True,) * 11)
        return Result(True)

    def execute(self, statement, params=None):
        query = str(statement)
        if query.startswith("SELECT count(*) FROM pg_roles"):
            return Result(0)
        if query.startswith("UPDATE s02_migrations.alembic_version"):
            if params and ("revision" in params or "next" in params):
                self.revision = params.get("revision", params.get("next"))
            elif "SET version_num='acc01_008'" in query:
                self.revision = "acc01_008"
        return Result()

    def in_transaction(self):
        return True

    def begin(self):
        connection = self
        before = (self.revision, self.initialized, list(self.applied))

        class Transaction:
            def commit(self):
                connection.commit_count += 1
                connection.committed_revision = connection.revision

            def rollback(self):
                connection.rollback_count += 1
                connection.revision, connection.initialized, connection.applied = before
        return Transaction()

    def close(self):
        pass


def ownership():
    value = plan("a" * 64, "postgres@sha256:" + "b" * 64)
    value.update(port=32779, clusterId="12345678901234567")
    return value


class EnvelopeRepresentationTests(unittest.TestCase):
    def test_exact_originating_false_negative_and_two_literal_only_fix(self):
        old = SNAPSHOT.read_text("utf-8")
        current = (ROOT / "packages/persistence/src/eaag_persistence/iam_authorization_envelope.py").read_text("utf-8")
        self.assertEqual(old.count(LEGACY_REFERENCE), 2)
        self.assertEqual(current, old.replace(LEGACY_REFERENCE, PG17_REFERENCE))
        self.assertFalse(policy_references_match(query_from_source(old), (PG17_SCOPE, PG17_SCOPE)))
        self.assertTrue(policy_references_match(query_from_source(current), (PG17_SCOPE, PG17_SCOPE)))
        self.assertNotIn(".lower(", current)
        self.assertNotIn("lower(", query_from_source(current))

    def test_real_verifier_accepts_canonical_pg17_fixture_not_constant_mock_true(self):
        connection = CatalogConnection(ownership(), revision="acc01_008")
        verify_iam_authorization_envelope(connection)
        self.assertEqual(len(connection.observations), 1)

    def test_missing_or_changed_policy_never_becomes_ready(self):
        changed = (
            None, "true", PG17_SCOPE + " OR true",
            PG17_SCOPE.replace("organization_id", "workspace_id", 1),
            PG17_SCOPE.replace("'eaag.organization_id'", "'EAAG.ORGANIZATION_ID'"),
            PG17_SCOPE.replace("'eaag.organization_id'", "'eaag.workspace_id'"),
            PG17_SCOPE.replace(", true)", ", false)"),
            PG17_SCOPE.replace("''::text", "'foreign-org'::text"),
        )
        for expression in changed:
            for slot in (0, 1):
                clauses = [PG17_SCOPE, PG17_SCOPE]
                clauses[slot] = expression
                connection = CatalogConnection(ownership(), revision="acc01_008", expressions=clauses)
                with self.subTest(expression=expression, slot=slot), self.assertRaises(AuthorizationDenied):
                    verify_iam_authorization_envelope(connection)

    def test_missing_invalid_or_non_boolean_envelope_is_fail_closed(self):
        for present, metadata in ((False, True), (True, False)):
            with self.assertRaises(AuthorizationDenied):
                verify_iam_authorization_envelope(CatalogConnection(
                    ownership(), revision="acc01_008", present=present, metadata=metadata,
                ))
        for value in (False, None, 1, "true"):
            connection = CatalogConnection(ownership(), revision="acc01_008")
            connection.scalar_override = value
            with self.subTest(value=value), self.assertRaises(AuthorizationDenied):
                verify_iam_authorization_envelope(connection)

    def test_catalog_or_authorization_failure_is_not_swallowed_or_retried(self):
        for error in (AuthorizationDenied("Synthetic denied catalog"), RuntimeError("Synthetic unavailable catalog")):
            connection = Mock()
            connection.exec_driver_sql.side_effect = error
            with self.assertRaises(type(error)) as raised:
                verify_iam_authorization_envelope(connection)
            self.assertIs(raised.exception, error)
            self.assertEqual(connection.exec_driver_sql.call_count, 1)


class InstallerOrderTests(unittest.TestCase):
    def install_fresh(self, connection):
        stages = []

        def predecessor(observed):
            self.assertIs(observed, connection)
            self.assertEqual(observed.revision, "acc01_007")
            self.assertFalse(observed.initialized)

        with ExitStack() as stack:
            stack.enter_context(patch.object(installer, "_upgrade_base"))
            stack.enter_context(patch("iam_p01_permission_successor.verify_permission_successor"))
            stack.enter_context(patch.object(successor, "verify_authorization_predecessor", side_effect=predecessor))
            result = installer._install_schema(
                connection, database=connection.ownership["database"],
                marker=connection.ownership["marker"], task_id=connection.ownership["runId"],
                cluster_id=connection.ownership["clusterId"],
                credentials={role: "synthetic-placeholder-not-a-credential" for role in
                             ("eaag_s03_identity", "eaag_fp005_management", "eaag_fp005_operator")},
                verified=([], []), diagnostic=stages.append,
            )
        return result, stages

    def test_fresh_001_through_008_verified_before_installation_marker_and_commit(self):
        connection = CatalogConnection(ownership())
        result, stages = self.install_fresh(connection)
        self.assertEqual(connection.applied, [f"acc01_{index:03}" for index in range(1, 9)])
        self.assertEqual(connection.observations, [(id(connection), "acc01_008", True, 0)])
        self.assertEqual(result["revision"], "acc01_008")
        self.assertFalse(result["productionAllowed"])
        self.assertEqual(connection.commit_count, 0)
        self.assertLess(stages.index("migration-acc01-008"), stages.index("installer-attestation-installation"))
        envelope_index = next(i for i, sql in enumerate(connection.queries) if "$scope$" in sql)
        marker_index = next(i for i, sql in enumerate(connection.queries) if "CREATE SCHEMA acc01_target" in sql)
        self.assertLess(envelope_index, marker_index)

    def test_order_and_schema_transaction_rollback_on_missing_or_invalid_envelope(self):
        for present, metadata in ((False, True), (True, False)):
            connection = CatalogConnection(ownership(), present=present, metadata=metadata)
            engine = SimpleNamespace(connect=lambda: connection)
            with tempfile.TemporaryDirectory() as directory:
                trace = PreparationTrace(directory, connection.ownership)
                with self.assertRaises(AuthorizationDenied):
                    with trace.transaction(engine, "schema"):
                        self.install_fresh(connection)
                self.assertEqual(trace.value["transactions"]["schema"], "rolled-back")
            self.assertIsNone(connection.revision)
            self.assertFalse(connection.initialized)
            self.assertEqual(connection.applied, [])
            self.assertEqual(connection.commit_count, 0)
            self.assertEqual(connection.rollback_count, 1)

    def test_caller_commits_only_after_verified_envelope(self):
        connection = CatalogConnection(ownership())
        with tempfile.TemporaryDirectory() as directory:
            trace = PreparationTrace(directory, connection.ownership)
            with trace.transaction(SimpleNamespace(connect=lambda: connection), "schema"):
                self.install_fresh(connection)
                self.assertEqual(connection.commit_count, 0)
            self.assertEqual(trace.value["transactions"]["schema"], "committed")
        self.assertEqual(connection.committed_revision, "acc01_008")

    def test_007_upgrade_uses_same_connection_and_uncommitted_catalog(self):
        connection = CatalogConnection(ownership(), revision="acc01_007")
        with patch("isolated_validation_docker.verify_all"), \
                patch.object(successor, "verify_authorization_predecessor"):
            successor.apply_authorization_successor(connection, connection.ownership)
        self.assertEqual(connection.applied, ["acc01_008"])
        self.assertEqual(connection.observations, [(id(connection), "acc01_008", True, 0)])
        self.assertEqual(connection.commit_count, 0)
        self.assertEqual(connection.rollback_count, 0)

    def test_007_upgrade_rolls_back_ledger_and_ddl_on_invalid_envelope(self):
        connection = CatalogConnection(ownership(), revision="acc01_007", metadata=False)
        with tempfile.TemporaryDirectory() as directory:
            trace = PreparationTrace(directory, connection.ownership, upgrade=True)
            with patch("isolated_validation_docker.verify_all"), \
                    patch.object(successor, "verify_authorization_predecessor"), \
                    self.assertRaises(AuthorizationDenied):
                with trace.transaction(SimpleNamespace(connect=lambda: connection), "schema"):
                    successor.apply_authorization_successor(connection, connection.ownership)
            self.assertEqual(trace.value["transactions"]["schema"], "rolled-back")
        self.assertEqual(connection.revision, "acc01_007")
        self.assertFalse(connection.initialized)
        self.assertEqual(connection.commit_count, 0)

    def test_obsolete_failed_run_rejected_before_resource_or_sql_calls(self):
        value = ownership()
        value["runId"] = FAILED_008_RUN
        with patch("isolated_validation.validate_plan"), \
                patch("isolated_validation_docker.verify_all") as docker:
            with self.assertRaises(AuthorizationDenied):
                successor.apply_authorization_successor(Mock(), value)
        docker.assert_not_called()

    def test_demo_bootstrap_entrypoint_keeps_attestation_and_owning_connection(self):
        import inspect
        self.assertEqual(inspect.signature(installer._install_schema).parameters["target_revision"].default,
                         "acc01_008")
        connection = Mock()
        with self.assertRaises(AuthorizationDenied):
            installer.install(connection, {"productionAllowed": True}, {})
        connection.exec_driver_sql.assert_not_called()
        attestation = {"taskId": "acc01-" + "c" * 32, "clusterId": "12345678901234567"}
        connection.exec_driver_sql.return_value.one.return_value = (
            installer.DEMO_DATABASE, "acc01_provisioner", "acc01_provisioner", 170007,
            installer.DEMO_PORT, "127.0.0.1", attestation["clusterId"],
        )
        # Validated-attestation and source ports are fakes, not bypasses in product code.
        with patch.object(installer, "require_attestation", return_value=attestation), \
                patch.object(installer, "_verified_sources", return_value=([], [])), \
                patch.object(installer, "_install_schema", return_value={"revision": "acc01_008"}) as install:
            result = installer.install(connection, attestation, {})
        self.assertEqual(result["revision"], "acc01_008")
        self.assertIs(install.call_args.args[0], connection)


class RuntimeBoundaryTests(unittest.TestCase):
    def verifier(self, value):
        return IsolatedTargetVerifier({
            "schemaVersion": "iam-p01-isolated-attestation-v1",
            "profile": "nexus-isolated-validation-v1", "taskId": value["runId"],
            "database": value["database"], "port": value["port"], "marker": value["marker"],
            "clusterId": value["clusterId"], "revision": "acc01_008",
            "ownerRole": "nexus_validation_owner", "ownerSecret": "bootstrap",
            "runtimeRoles": ["eaag_s03_identity", "eaag_fp005_management", "eaag_fp005_operator"],
            "productionAllowed": False,
        })

    def test_authorized_management_still_requires_valid_envelope(self):
        value = ownership()
        verifier = self.verifier(value)
        for metadata in (True, False):
            connection = CatalogConnection(value, revision="acc01_008", role="eaag_fp005_management",
                                           metadata=metadata)
            if metadata:
                verifier.verify_iam_on(connection)
                self.assertEqual(len(connection.observations), 1)
            else:
                with self.assertRaises(AuthorizationDenied):
                    verifier.verify_iam_on(connection)

    def test_unrelated_role_and_foreign_endpoint_rejected_before_envelope(self):
        value = ownership()
        verifier = self.verifier(value)
        connection = CatalogConnection(value, revision="acc01_008", role="eaag_fp005_operator")
        with self.assertRaises(AuthorizationDenied):
            verifier.verify_iam_on(connection)
        self.assertFalse(connection.observations)
        for username, database in (("eaag_fp005_operator", value["database"]),
                                   ("eaag_fp005_management", "nexus_val_" + "f" * 32)):
            with self.assertRaises(AuthorizationDenied):
                verifier.require_iam_endpoint(URL.create(
                    "postgresql+psycopg", username=username, host="127.0.0.1",
                    port=value["port"], database=database,
                ))


if __name__ == "__main__":
    unittest.main()
