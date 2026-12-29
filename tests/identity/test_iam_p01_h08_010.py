"""H08/010 source/fake-port regressions. Owner execution only; never connects.

The catalog model is derived from the pinned migration chain itself: EXECUTE
grants, USAGE grants and ALTER-owner statements are parsed from the SQL source,
so the exact H08/010 predicate (root EXECUTE on the identity session
projections) is evaluated by the real validator code against real grants.
Table/column/sequence privileges and policy rows are curated fixtures verified
line-by-line against the pinned sources; deparsed policy expressions follow the
PostgreSQL 17 representation (the pinned parser's cast-stripping, AND-flattening
and IN-to-ANY normalization is exercised directly). Live ACL/RLS/MVCC behavior
needs a real database and remains unvalidated (see the H08/010 handoff).
"""
import ast
import hashlib
import importlib.util
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eaag_domain.errors import AuthorizationDenied

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import iam_p01_authorization_contracts as contracts
from iam_p01_authorization_contracts import (
    BODY_SIGNATURES, DIAGNOSTIC_FILE, ROOT_SESSION_EDGES, CatalogDiagnostics,
    expected_bodies, run_catalog_checks, validate_source,
)
import iam_p01_authorization_successor as successor
from iam_p01_h08_permission_inspect import successor_policy_expression
from isolated_validation import ValidationRejected

SNAPSHOT_009 = ROOT / "docs/source-snapshots/iam-p01-h08-009/scripts/iam_p01_authorization_contracts.py"
SQL_008 = ROOT / "deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql"
SQL_008_009 = ROOT / ("docs/source-snapshots/iam-p01-h08-009/deployments/local/acc01/"
                      "migrations/acc01_008_iam_p01_authorization_closure.sql")
CHAIN_FILES = [
    "infrastructure/database/migrations/versions/s02_001_organization.sql",
    "infrastructure/database/migrations/versions/s03_001_identity.sql",
    "infrastructure/database/migrations/versions/s04_001_membership_rbac.sql",
    "infrastructure/database/migrations/versions/s041_001_coordination.sql",
    "infrastructure/database/migrations/versions/s051_001_context_reads.sql",
    "infrastructure/database/migrations/versions/s06_001_audit.sql",
    "infrastructure/database/migrations/versions/s063_001_audit_lease.sql",
    "infrastructure/database/migrations/versions/s064_001_audit_integrity.sql",
    "infrastructure/database/migrations/versions/s072_001_audit_attribution.sql",
    "infrastructure/database/migrations/versions/fp004_001_platform_identity_audit.sql",
    "infrastructure/database/migrations/versions/fp005_004_management_context.sql",
    "infrastructure/database/migrations/versions/fp005_006_management_capability.sql",
    "infrastructure/database/migrations/versions/fp005_007_management_execution.sql",
    "infrastructure/database/migrations/versions/fp005_008_platform_audit_capacity.sql",
    "deployments/local/acc01/migrations/acc01_001_runtime_reads.sql",
    "deployments/local/acc01/migrations/acc01_002_membership_execute.sql",
    "deployments/local/acc01/migrations/acc01_003_organization_hierarchy.sql",
    "deployments/local/acc01/migrations/acc01_004_workspace_initial_administration.sql",
    "deployments/local/acc01/migrations/acc01_005_principal_discovery.sql",
    "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql",
    "deployments/local/acc01/migrations/acc01_007_iam_p01_permission_boundary.sql",
    # 008 itself is appended per chain by the model.
]
CREATION_CONTEXT_OWNERS = {  # verified SET LOCAL ROLE contexts without ALTER OWNER
    "audit.integrity_lock": "eaag_s06_audit_delivery",
    "audit.workspace_owned": "eaag_s06_audit_reader",
    "audit.integrity_status": "eaag_s06_audit_writer",
}
SCHEMA_OWNERS = {"identity": "eaag_s02_owner", "organization": "eaag_s02_owner",
                 "governance": "eaag_s02_owner"}
# Curated from the pinned sources: every matrix/supplemental table, sequence and
# column expectation was verified line-by-line (see the H08/010 handoff §4).
TABLE_PRIVILEGES = {
    ("eaag_s02_owner", "identity.principals"): {"SELECT", "INSERT", "UPDATE"},
    ("eaag_s02_owner", "governance.iam_p01_platform_authorities"): {"SELECT", "INSERT"},
    ("eaag_s02_owner", "organization.organization_memberships"): {"SELECT", "INSERT", "UPDATE"},
    ("eaag_s02_owner", "organization.workspace_memberships"): {"SELECT", "INSERT", "UPDATE"},
    ("eaag_s02_owner", "identity.iam_operation_receipts"): {"SELECT", "INSERT"},
    ("eaag_s06_audit_writer", "audit.events"): {"SELECT", "INSERT"},
    ("eaag_s06_audit_writer", "audit.outbox"): {"SELECT", "INSERT"},
    ("eaag_s06_audit_writer", "audit.platform_chain_state"): {"SELECT", "UPDATE"},
    ("eaag_s06_audit_delivery", "audit.events"): {"SELECT"},
    ("eaag_s06_audit_delivery", "audit.outbox"): {"SELECT", "UPDATE"},
    ("eaag_s06_audit_delivery", "audit.integrity_blocks"): {"SELECT", "INSERT"},
    ("eaag_s041_governance_cap", "governance.administrative_coverage"): {"SELECT"},
    ("eaag_s041_governance_cap", "governance.assignments"): {"SELECT"},
    ("eaag_s041_governance_cap", "governance.roles"): {"SELECT"},
    ("eaag_s041_governance_cap", "governance.role_permissions"): {"SELECT"},
    ("eaag_s041_governance_cap", "organization.organization_memberships"): {"SELECT"},
    ("eaag_s051_governance_read", "governance.iam_p01_platform_authorities"): {"SELECT"},
    ("eaag_s051_organization_read", "organization.organizations"): {"SELECT"},
    ("eaag_s051_organization_read", "organization.workspaces"): {"SELECT"},
    ("eaag_s03_identity", "identity.principals"): {"SELECT", "INSERT", "UPDATE"},
    ("eaag_s03_identity", "identity.credentials"): {"SELECT", "INSERT", "UPDATE"},
    ("eaag_s03_identity", "identity.sessions"): {"SELECT", "INSERT", "UPDATE"},
}
SEQUENCE_PRIVILEGES = {("eaag_s06_audit_writer", "audit.audit_sequence"): {"USAGE"}}
COLUMN_PRIVILEGES = {
    ("eaag_s041_identity_cap", "identity.principals", "status"): {"UPDATE"},
    ("eaag_s041_identity_cap", "identity.principals", "version"): {"UPDATE"},
    ("eaag_s041_identity_cap", "identity.sessions", "principal_id"): {"SELECT"},
    ("eaag_s041_identity_cap", "identity.sessions", "revoked"): {"UPDATE"},
    ("eaag_s06_audit_reader", "organization.workspaces", "organization_id"): {"SELECT"},
    ("eaag_s06_audit_reader", "organization.workspaces", "workspace_id"): {"SELECT"},
}
# Catalog-representation fixtures. The four expression policies use PostgreSQL
# 17 deparsed forms; the v2 policy uses its pinned source expression (the form
# recognizer accepts both source and deparsed cast forms).
POLICIES = {
    ("audit.events", "fp004_platform_writer_read"): {
        "command": "r", "polpermissive": True, "exact_role": True,
        "using_expression": "((scope_type)::text = 'platform'::text) AND (organization_id IS NULL)",
        "check_expression": None},
    ("audit.events", "fp004_platform_writer_insert"): {
        "command": "a", "polpermissive": True, "exact_role": True,
        "using_expression": None,
        "check_expression": "(((scope_type)::text = 'platform'::text) AND (organization_id IS NULL))"
                            " AND (workspace_id IS NULL)"
                            " AND ((schema_version)::text = 'v1alpha1'::text)"
                            " AND ((event_type)::text = ANY((ARRAY['authentication'::text,"
                            "'resource-read'::text])::text[]))"},
    ("audit.events", "iam_p01_platform_writer_insert_v2"): {
        "command": "a", "polpermissive": True, "exact_role": True,
        "using_expression": None,
        "check_expression": successor_policy_expression()},
    ("audit.platform_chain_state", "platform_chain_state_writer"): {
        "command": "*", "polpermissive": True, "exact_role": True,
        "using_expression": "singleton", "check_expression": "singleton"},
    ("identity.iam_operation_receipts", "iam_receipt_owner"): {
        "command": "*", "polpermissive": True, "exact_role": True,
        "using_expression": "true", "check_expression": "true"},
}
SESSION_SIGNATURES = ("identity.context_session(text)", "identity.iam_p01_authenticate(text)")
MANIFEST = ROOT / "docs/acc01-iam-p01-source-delta.json"


def chain_paths(*, fixed):
    files = [ROOT / relative for relative in CHAIN_FILES]
    files.append(SQL_008 if fixed else SQL_008_009)
    return files


def parse_function_grants(files):
    grants, revoked = {}, {}
    grant_pattern = re.compile(
        r"GRANT EXECUTE ON FUNCTION\s+(.*?)\s+TO\s+([A-Za-z0-9_,\s]+?);", re.S)
    revoke_pattern = re.compile(
        r"REVOKE\s+[A-Z ]*ON FUNCTION\s+(.*?)\s+FROM\s+([A-Za-z0-9_,\s]+?);", re.S)
    spec_pattern = re.compile(r"([a-z_]+\.[a-z0-9_]+)\(([^)]*)\)")
    for path in files:
        source = path.read_text("utf-8")
        for match in grant_pattern.finditer(source):
            roles = {role.strip() for role in match.group(2).split(",") if role.strip()}
            for name, _arguments in spec_pattern.findall(match.group(1)):
                grants.setdefault(name, set()).update(roles)
        for match in revoke_pattern.finditer(source):
            roles = {role.strip() for role in match.group(2).split(",") if role.strip()}
            for name, _arguments in spec_pattern.findall(match.group(1)):
                revoked.setdefault(name, set()).update(roles)
    return {name: roles - revoked.get(name, set()) for name, roles in grants.items()}


def parse_schema_usage(files):
    usage = {}
    pattern = re.compile(r"GRANT USAGE ON SCHEMA\s+([a-z_,\s]+?)\s+TO\s+([A-Za-z0-9_,\s]+?);", re.S)
    for path in files:
        for match in pattern.finditer(path.read_text("utf-8")):
            schemas = {item.strip() for item in match.group(1).split(",") if item.strip()}
            roles = {role.strip() for role in match.group(2).split(",") if role.strip()}
            for schema in schemas:
                usage.setdefault(schema, set()).update(roles)
    return usage


def parse_owners(files):
    owners = dict(CREATION_CONTEXT_OWNERS)
    pattern = re.compile(
        r"ALTER FUNCTION\s+([a-z_]+\.[a-z0-9_]+)\(([^)]*)\)\s+OWNER TO\s+([a-z0-9_]+)\s*;", re.S)
    for path in files:
        for match in pattern.finditer(path.read_text("utf-8")):
            owners[match.group(1)] = match.group(3)
    return owners


def function_body_texts(sql):
    """Raw dollar-quoted bodies for the functions expected_bodies() hashes."""
    result = {}
    for match in re.finditer(r"CREATE (?:OR REPLACE )?FUNCTION (audit\.iam_p01_[a-z_]+)\(", sql):
        begin = sql.index("AS $$", match.end()) + len("AS $$")
        end = sql.index("$$;", begin)
        result[match[1]] = sql[begin:end]
    return result


class CatalogModel:
    """Source-derived grants/usage/owners for one migration chain."""

    def __init__(self, *, fixed):
        self.fixed = fixed
        files = chain_paths(fixed=fixed)
        self.grants = parse_function_grants(files)
        self.usage = parse_schema_usage(files)
        self.owners = parse_owners(files)
        sql = SQL_008.read_text("utf-8")
        self.bodies = expected_bodies(sql)
        # pg_proc.prosrc is the raw body text; the fixture must expose the body
        # itself (the verifier hashes it), not the precomputed digest.
        self.body_texts = function_body_texts(sql)

    def function_owner(self, name):
        return self.owners.get(name)

    def has_function_privilege(self, role, signature, privilege):
        if privilege != "EXECUTE":
            return False
        name = signature.split("(", 1)[0]
        return role in self.grants.get(name, set()) or role == self.function_owner(name)

    def has_schema_privilege(self, role, schema, privilege):
        if privilege != "USAGE":
            return False
        return role in self.usage.get(schema, set()) or role == SCHEMA_OWNERS.get(schema)


class FakeResult:
    def __init__(self, row=None, value=None):
        self.row, self.value = row, value

    def mappings(self):
        return self

    def one(self):
        if self.row is None:
            raise LookupError("NoResultFound fixture")
        return self.row

    def one_or_none(self):
        return self.row

    def scalar_one(self):
        return self.value


class FakeEngine:
    def __init__(self, connection):
        self.connection = connection

    def connect(self):
        engine = self

        class Context:
            def __enter__(self):
                return engine.connection

            def __exit__(self, *_):
                return False
        return Context()

    def dispose(self):
        pass


class CatalogConnection:
    """Dispatches the validators' fixed catalog queries onto the model."""

    def __init__(self, model, *, body_overrides=None, missing_signatures=()):
        self.model = model
        self.body_overrides = body_overrides or {}
        self.missing_signatures = set(missing_signatures)
        self.statements = []
        self.rollback_count = 0

    def exec_driver_sql(self, statement):
        self.statements.append(statement)
        return FakeResult(value=True)

    def execute(self, statement, parameters):
        query = str(statement)
        self.statements.append(query)
        if "FROM pg_policy" in query:
            row = POLICIES.get((parameters["object"], parameters["name"]))
            return FakeResult(row=dict(row) if row else None)
        if "AS namespace" in query:
            if parameters["signature"] in self.missing_signatures:
                raise LookupError("NoResultFound fixture")
            name = parameters["signature"].split("(", 1)[0]
            return FakeResult(row={
                "namespace": self.model.has_schema_privilege(
                    parameters["role"], name.split(".", 1)[0], "USAGE"),
                "executable": self.model.has_function_privilege(
                    parameters["role"], parameters["signature"], "EXECUTE"),
                "owner": self.model.function_owner(name), "prosecdef": True,
                "proconfig": ["search_path=pg_catalog"], "restricted": True})
        if "p.prosrc" in query:
            if parameters["signature"] in self.missing_signatures:
                raise LookupError("NoResultFound fixture")
            name = parameters["signature"].split("(", 1)[0]
            return FakeResult(row={
                "prosrc": self.body_overrides.get(name, self.model.body_texts.get(name)),
                "owner": self.model.function_owner(name),
                "prosecdef": True, "proconfig": ["search_path=pg_catalog"]})
        privilege = parameters["privilege"]
        if "has_schema_privilege" in query:
            return FakeResult(value=self.model.has_schema_privilege(
                parameters["role"], parameters["object"], privilege))
        if "has_table_privilege" in query:
            return FakeResult(value=privilege in TABLE_PRIVILEGES.get(
                (parameters["role"], parameters["object"]), set()))
        if "has_sequence_privilege" in query:
            return FakeResult(value=privilege in SEQUENCE_PRIVILEGES.get(
                (parameters["role"], parameters["object"]), set()))
        if "has_column_privilege" in query:
            return FakeResult(value=privilege in COLUMN_PRIVILEGES.get(
                (parameters["role"], parameters["object"], parameters["column"]), set()))
        if "has_function_privilege" in query:
            return FakeResult(value=self.model.has_function_privilege(
                parameters["role"], parameters["object"], privilege))
        raise AssertionError("unexpected catalog query: " + query[:80])

    def rollback(self):
        self.rollback_count += 1

    def close(self):
        pass


class FakeRun:
    def __init__(self, value, connection):
        self.value = value
        self._engine = FakeEngine(connection)
        self.reattest_calls = 0

    def reattest(self, *_args, **_kwargs):
        self.reattest_calls += 1

    def owner_engine(self):
        return self._engine


def load_009_snapshot_module():
    spec = importlib.util.spec_from_file_location("contracts_h08_009", SNAPSHOT_009)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT = ROOT  # the archived tree carries no docs/ inventory of its own
    return module


class H08_010_DefectTests(unittest.TestCase):
    def test_exact_h08_009_defect_root_session_grants_exist_only_in_fixed_008(self):
        fixed, failed = CatalogModel(fixed=True), CatalogModel(fixed=False)
        for signature in SESSION_SIGNATURES:
            name = signature.split("(", 1)[0]
            with self.subTest(signature=signature):
                self.assertIn("eaag_s02_owner", fixed.grants.get(name, set()))
                self.assertNotIn("eaag_s02_owner", failed.grants.get(name, set()))
        current = SQL_008.read_text("utf-8")
        snapshot = SQL_008_009.read_text("utf-8")
        self.assertIn("identity.iam_p01_authenticate(text) TO eaag_s02_owner", current)
        self.assertIn("GRANT EXECUTE ON FUNCTION identity.context_session(text),", current)
        # The 009 successor never mentions either session projection: the grant
        # set parsed from the whole chain is the authoritative statement.
        self.assertNotIn("identity.context_session", snapshot)
        self.assertNotIn("identity.iam_p01_authenticate", snapshot)

    def test_root_owned_callers_reference_the_session_projections_in_006(self):
        source = (ROOT / "deployments/local/acc01/migrations/"
                  "acc01_006_iam_p01_primitives.sql").read_text("utf-8")
        for caller, callee in (
            ("identity.iam_p01_receipt", "identity.context_session"),
            ("identity.iam_p01_record_receipt", "identity.context_session"),
            ("governance.iam_p01_execute", "identity.iam_p01_authenticate"),
            ("governance.iam_p01_emit_audit", "identity.iam_p01_authenticate"),
            ("identity.iam_p01_directory", "identity.iam_p01_authenticate"),
            ("identity.iam_p01_read", "identity.iam_p01_authenticate"),
        ):
            start = source.index("CREATE FUNCTION " + caller)
            end = source.index("$$;", start)
            with self.subTest(caller=caller):
                self.assertIn(callee + "(", source[start:end])
                self.assertIn("SECURITY DEFINER", source[start:start + 400])
                self.assertIn("ALTER FUNCTION " + caller, source[end:end + 2000])

    def test_amended_008_postconditions_require_grants_and_predecessor_does_not(self):
        current = SQL_008.read_text("utf-8")
        predecessor = current.split("GRANT EXECUTE ON FUNCTION organization.valid_identifier", 1)[0]
        postconditions = current.split("DO $postconditions$", 1)[1]
        for fragment in (
            "has_function_privilege('eaag_s02_owner','identity.context_session(text)','EXECUTE')",
            "has_function_privilege('eaag_s02_owner','identity.iam_p01_authenticate(text)','EXECUTE')",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, postconditions)
                self.assertNotIn(fragment, predecessor)
        self.assertEqual(current.count("GRANT EXECUTE ON FUNCTION identity.context_session"), 1)
        self.assertNotIn("GRANT EXECUTE ON ALL FUNCTIONS", current)
        self.assertNotIn("GRANT ALL ON FUNCTION", current)
        self.assertEqual(len(expected_bodies(current)), 4)

    def test_validate_source_requires_the_new_root_session_contract(self):
        candidate, sql = validate_source()
        self.assertEqual(candidate, hashlib.sha256(MANIFEST.read_bytes()).hexdigest())
        self.assertIn("identity.iam_p01_authenticate(text) TO eaag_s02_owner", sql)
        self.assertEqual({role for role, _signature, _owner in ROOT_SESSION_EDGES},
                         {"eaag_s02_owner"})
        self.assertEqual(
            {signature for _role, signature, owner in ROOT_SESSION_EDGES
             if owner == "eaag_s02_owner"},
            {"identity.iam_p01_authenticate(text)"})

    def test_pinned_parser_equates_pg17_deparsed_and_source_policy_forms(self):
        from iam_p01_h08_permission_inspect import policy_form, policy_tree
        self.assertEqual(
            policy_tree(POLICIES[("audit.events", "fp004_platform_writer_read")]
                        ["using_expression"]),
            policy_tree("scope_type='platform' AND organization_id IS NULL"))
        self.assertEqual(
            policy_tree(POLICIES[("audit.events", "fp004_platform_writer_insert")]
                        ["check_expression"]),
            policy_tree("scope_type='platform' AND organization_id IS NULL"
                        " AND workspace_id IS NULL AND schema_version='v1alpha1'"
                        " AND event_type IN ('authentication','resource-read')"))
        self.assertEqual(policy_tree("(singleton)"), policy_tree("singleton"))
        self.assertEqual(policy_form(POLICIES[("audit.events",
                                               "iam_p01_platform_writer_insert_v2")]
                                     ["check_expression"]),
                         "PINNED_IAM_PLATFORM_INSERT_V2")


class H08_009_ReproductionTests(unittest.TestCase):
    def test_009_validator_reproduces_the_exact_edge_failure_on_009_chain(self):
        module = load_009_snapshot_module()
        connection = CatalogConnection(CatalogModel(fixed=False))
        with self.assertRaises(ValidationRejected) as raised:
            module.inherited_catalog_contracts(connection)
        self.assertEqual(str(raised.exception), "008-inherited-function-contract")
        # The 009 validator had no ACL-level rule for the session grants, so its
        # edge predicate was the first failing require for this defect.
        snapshot = SNAPSHOT_009.read_text("utf-8")
        self.assertNotIn("identity.context_session", snapshot)
        self.assertNotIn("identity.iam_p01_authenticate", snapshot)


class FixedCatalogTests(unittest.TestCase):
    def tracker(self, directory):
        tracker = CatalogDiagnostics("nexus-val-" + "0" * 32, "a" * 64, directory)
        tracker.begin()
        return tracker

    def test_fixed_chain_passes_every_catalog_check_and_records_inventory(self):
        connection = CatalogConnection(CatalogModel(fixed=True))
        with tempfile.TemporaryDirectory() as directory:
            tracker = self.tracker(directory)
            with patch.object(contracts, "verify_iam_authorization_envelope"), \
                    patch.object(successor, "verify_historical_participants", return_value=[]):
                inherited, _historical, review = run_catalog_checks(
                    connection, tracker, SQL_008.read_text("utf-8"))
            tracker.succeed()
            document = json.loads((Path(directory) / DIAGNOSTIC_FILE).read_text("utf-8"))
        attempt = document["attempts"][-1]
        self.assertEqual(attempt["status"], "passed")
        groups = {}
        for row in attempt["checksPassed"]:
            groups[row["group"]] = groups.get(row["group"], 0) + 1
        # Counts include the completed sub-stage markers recorded by guarded():
        # H08-010-ACL-000, H08-010-POLICY-000, H08-010-ENVELOPE-001,
        # H08-010-HISTORICAL-001 and H08-010-BODY-REVIEW.
        self.assertEqual(groups["acl"], 49)
        self.assertEqual(groups["policy"], 6)
        self.assertEqual(groups["function-edges"], 42)
        self.assertEqual(groups["bodies"], 2 + len(BODY_SIGNATURES))
        self.assertEqual(groups["envelope"], 1)
        self.assertEqual(groups["historical-participants"], 1)
        passed_ids = {row["id"] for row in attempt["checksPassed"]}
        for marker in ("H08-010-ACL-000", "H08-010-POLICY-000",
                       "H08-010-ENVELOPE-001", "H08-010-HISTORICAL-001",
                       "H08-010-BODY-REVIEW", "H08-010-BODY-000"):
            self.assertIn(marker, passed_ids)
        self.assertIsNone(attempt["failedCheck"])
        self.assertEqual(len(inherited["inheritedFunctionEdges"]), 42)
        self.assertTrue(all(row["catalogMatched"] for row in inherited["inheritedFunctionEdges"]))
        self.assertTrue(all(not row["behavioralAuthorizationProven"]
                            for row in inherited["inheritedFunctionEdges"]))
        self.assertEqual(len(review["authorizationFunctionBodies"]), len(BODY_SIGNATURES))

    def test_fixed_chain_acl_layer_alone_detects_a_missing_session_grant(self):
        model = CatalogModel(fixed=True)
        model.grants.setdefault("identity.context_session", set()).discard("eaag_s02_owner")
        connection = CatalogConnection(model)
        with tempfile.TemporaryDirectory() as directory:
            tracker = self.tracker(directory)
            with self.assertRaises(ValidationRejected) as raised:
                contracts.inherited_catalog_contracts(connection, tracker)
            self.assertEqual(str(raised.exception), "008-inherited-acl-contract")
            document = json.loads((Path(directory) / DIAGNOSTIC_FILE).read_text("utf-8"))
        failure = document["attempts"][-1]["failedCheck"]
        self.assertEqual(failure["id"], "H08-008-OP-005")
        self.assertEqual(failure["expected"]["granted"], True)
        self.assertEqual(failure["observed"]["granted"], False)

    def test_wrong_owner_records_edge_diagnostics(self):
        model = CatalogModel(fixed=True)
        model.owners["audit.iam_p01_scoped_head"] = "eaag_s02_owner"
        connection = CatalogConnection(model)
        with tempfile.TemporaryDirectory() as directory:
            tracker = self.tracker(directory)
            with self.assertRaises(ValidationRejected):
                contracts.inherited_catalog_contracts(connection, tracker)
            document = json.loads((Path(directory) / DIAGNOSTIC_FILE).read_text("utf-8"))
        failure = document["attempts"][-1]["failedCheck"]
        self.assertEqual(failure["group"], "function-edges")
        self.assertEqual(failure["id"], "H08-010-FEDGE-07")
        self.assertEqual(failure["observed"]["owner"], "eaag_s02_owner")
        self.assertEqual(failure["expected"]["owner"], "eaag_s06_audit_writer")

    def test_body_drift_and_missing_catalog_object_diagnostics(self):
        model = CatalogModel(fixed=True)
        tampered = "BEGIN RETURN 'tampered'; END"
        with tempfile.TemporaryDirectory() as directory:
            tracker = self.tracker(directory)
            connection = CatalogConnection(
                model, body_overrides={"audit.iam_p01_touch_integrity_fence": tampered})
            with patch.object(contracts, "verify_iam_authorization_envelope"), \
                    patch.object(successor, "verify_historical_participants", return_value=[]):
                with self.assertRaises(ValidationRejected):
                    run_catalog_checks(connection, tracker, SQL_008.read_text("utf-8"))
            document = json.loads((Path(directory) / DIAGNOSTIC_FILE).read_text("utf-8"))
        failure = document["attempts"][-1]["failedCheck"]
        self.assertEqual(failure["id"], "H08-010-BODY-audit.iam_p01_touch_integrity_fence")
        self.assertEqual(failure["expected"],
                         model.bodies["audit.iam_p01_touch_integrity_fence"])
        self.assertEqual(failure["observed"], hashlib.sha256(
            tampered.encode("utf-8")).hexdigest())
        with tempfile.TemporaryDirectory() as directory:
            tracker = self.tracker(directory)
            connection = CatalogConnection(model, missing_signatures={BODY_SIGNATURES[0]})
            with patch.object(contracts, "verify_iam_authorization_envelope"), \
                    patch.object(successor, "verify_historical_participants", return_value=[]), \
                    self.assertRaises(LookupError):
                run_catalog_checks(connection, tracker, SQL_008.read_text("utf-8"))
            document = json.loads((Path(directory) / DIAGNOSTIC_FILE).read_text("utf-8"))
        failure = document["attempts"][-1]["failedCheck"]
        self.assertEqual(failure["id"], "H08-010-BODY-REVIEW")
        self.assertEqual(failure["exceptionCategory"], "LookupError")

    def test_envelope_authorization_denied_is_recorded_sanitized(self):
        with tempfile.TemporaryDirectory() as directory:
            tracker = self.tracker(directory)
            connection = CatalogConnection(CatalogModel(fixed=True))
            secret = "postgresql://owner:secret-password@127.0.0.1/db"
            with patch.object(contracts, "verify_iam_authorization_envelope",
                              side_effect=AuthorizationDenied(secret)), \
                    patch.object(successor, "verify_historical_participants", return_value=[]), \
                    self.assertRaises(AuthorizationDenied):
                run_catalog_checks(connection, tracker, SQL_008.read_text("utf-8"))
            raw = (Path(directory) / DIAGNOSTIC_FILE).read_text("utf-8")
        self.assertNotIn("secret-password", raw)
        self.assertNotIn("postgresql://", raw)
        document = json.loads(raw)
        failure = document["attempts"][-1]["failedCheck"]
        self.assertEqual(failure["id"], "H08-010-ENVELOPE-001")
        self.assertEqual(failure["exceptionCategory"], "AuthorizationDenied")
        self.assertIsNone(failure["sqlstate"])
        self.assertIn("source", failure)

    def test_binding_failure_and_attempt_accumulation_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            run_id = "nexus-val-" + "1" * 32
            for expected_index in (1, 2):
                tracker = CatalogDiagnostics(run_id, "a" * 64, directory)
                tracker.begin()
                with self.assertRaises(ValidationRejected) as raised:
                    contracts.record(tracker, "H08-010-BIND-001", "binding",
                                     {"runIdNotPreserved": True, "candidateMatchesCurrent": True},
                                     {"runIdNotPreserved": True, "candidateMatchesCurrent": False},
                                     False, "008-new-current-run-required")
                self.assertEqual(str(raised.exception), "008-new-current-run-required")
                document = json.loads((Path(directory) / DIAGNOSTIC_FILE).read_text("utf-8"))
                self.assertEqual(document["attempts"][-1]["attemptIndex"], expected_index)
                self.assertEqual(document["attempts"][-1]["status"], "failed")
                self.assertEqual(document["attempts"][-1]["failedCheck"]["id"],
                                 "H08-010-BIND-001")
                self.assertEqual(document["attempts"][-1]["failedCheck"]["expected"],
                                 {"runIdNotPreserved": True, "candidateMatchesCurrent": True})
                self.assertEqual(document["attempts"][-1]["failedCheck"]["observed"],
                                 {"runIdNotPreserved": True, "candidateMatchesCurrent": False})
                self.assertEqual(document["attempts"][-1]["checksPassed"], [])
            self.assertEqual(len(document["attempts"]), 2)
            self.assertEqual(document["runId"], run_id)
            self.assertTrue(document["readOnly"])
            self.assertFalse(document["productionAllowed"])

    def test_catalog_integration_success_document_and_read_only_enforcement(self):
        candidate = hashlib.sha256(MANIFEST.read_bytes()).hexdigest()
        run = {"runId": "nexus-val-" + "2" * 32, "candidateSha256": candidate,
               "revision": "acc01_008"}
        connection = CatalogConnection(CatalogModel(fixed=True))
        fake_run = FakeRun(run, connection)
        with tempfile.TemporaryDirectory() as directory:
            with patch("iam_p01_isolated_owner.IsolatedRun", return_value=fake_run), \
                    patch("isolated_validation_docker.verify_all"), \
                    patch("iam_p01_permission_successor.PRESERVED_RUNS", frozenset()), \
                    patch("iam_p01_authorization_successor.H08_FAILED_RUN", "nexus-val-none"), \
                    patch.object(contracts, "verify_iam_authorization_envelope"), \
                    patch.object(successor, "verify_historical_participants", return_value=[]):
                report = contracts.catalog(directory)
            raw = (Path(directory) / DIAGNOSTIC_FILE).read_text("utf-8")
        self.assertTrue(report["passed"])
        self.assertEqual(report["revision"], "acc01_008")
        self.assertEqual(report["runId"], run["runId"])
        self.assertEqual(report["candidateSha256"], candidate)
        self.assertEqual(report["diagnosticsFile"], DIAGNOSTIC_FILE)
        self.assertFalse(report["productionAllowed"])
        self.assertTrue(report["installedBodiesMatchPinnedSource"])
        self.assertIn("SET TRANSACTION READ ONLY", connection.statements)
        self.assertGreaterEqual(connection.rollback_count, 1)
        document = json.loads(raw)
        self.assertEqual(document["attempts"][-1]["status"], "passed")
        self.assertEqual(document["attempts"][-1]["attemptIndex"], 1)


class PipelineHardeningTests(unittest.TestCase):
    def test_powershell_captures_catalog_diagnostics_before_termination(self):
        isolated = (ROOT / "scripts/iam-p01-isolated-owner.ps1").read_text("utf-8")
        self.assertIn("[Console]::Error.WriteLine('AuthorizationCatalog diagnostics: ' + $catalogDiagnostics +",
                      isolated)
        self.assertIn("Get-FileHash -LiteralPath $catalogDiagnostics", isolated)
        self.assertIn("'authorization-catalog-diagnostics.json',", isolated)
        self.assertIn("preserve target and diagnostics evidence", isolated)
        # The stage's stdout stays pure JSON for the orchestrator parser;
        # diagnostics go to stderr, never Write-Host/Write-Output.
        self.assertNotIn("Write-Host ('AuthorizationCatalog diagnostics: '", isolated)
        self.assertNotIn("Write-Output ('AuthorizationCatalog diagnostics: '", isolated)
        orchestrator = (ROOT / "scripts/iam-p01-h08-owner.ps1").read_text("utf-8")
        self.assertIn("diagnosticsSha256", orchestrator)
        self.assertIn("diagnosticsPath", orchestrator)
        self.assertIn("preserve target and diagnostics evidence", orchestrator)
        self.assertIn("ConvertFrom-SingleJsonDocument -Text $authorization.StandardOutput",
                      orchestrator)
        helper = (ROOT / "scripts/iam-p01-output-contract.ps1").read_text("utf-8")
        self.assertIn("$Document.diagnosticsFile -cne 'authorization-catalog-diagnostics.json'",
                      helper)

    def test_audit_review_signature_matches_installed_platform_capability(self):
        owner_source = (ROOT / "scripts/iam_p01_isolated_owner.py").read_text("utf-8")
        tree = ast.parse(owner_source)
        # Adjacent Python literals concatenate into one AST Constant; extract
        # from the semantic string, never from raw source text across a line break.
        semantic_strings = [
            node.value for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        ]
        matches = [
            value for value in semantic_strings
            if "to_regprocedure('audit.fp005_append_management(" in value
            and "FROM pg_catalog.pg_proc" in value
        ]
        self.assertEqual(len(matches), 1)
        extracted = re.search(
            r"to_regprocedure\('(audit\.fp005_append_management\([^)]*\))'\)", matches[0])
        self.assertIsNotNone(extracted)
        review_signature = extracted.group(1)
        self.assertNotIn('"', review_signature)
        fp_source = (ROOT / "infrastructure/database/migrations/versions/"
                     "fp005_008_platform_audit_capacity.sql").read_text("utf-8")
        match = re.search(r"'(audit\.fp005_append_management\([^)]*\))'", fp_source)
        self.assertIsNotNone(match)
        self.assertEqual(review_signature, match.group(1))
        arguments = review_signature[review_signature.index("(") + 1:-1].split(",")
        self.assertEqual(len(arguments), 16)
        self.assertEqual(arguments[:4], ["text", "text", "timestamptz", "text"])

    def test_supplemental_rules_cover_the_fixed_session_grants(self):
        source = (ROOT / "scripts/iam_p01_authorization_contracts.py").read_text("utf-8")
        self.assertIn('("function", "eaag_s02_owner", "identity.context_session(text)", '
                      '"EXECUTE", None)', source)
        self.assertIn('("function", "eaag_s02_owner", '
                      '"identity.iam_p01_authenticate(text)", "EXECUTE", None)', source)
        self.assertIn('("eaag_s02_owner", "identity.iam_p01_authenticate(text)", '
                      '"eaag_s02_owner"),', source)


if __name__ == "__main__":
    unittest.main()
