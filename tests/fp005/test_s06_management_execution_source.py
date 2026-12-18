"""AD-046..052 forward migration and runtime source contracts (not live proof)."""

import ast
import hashlib
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from eaag_application.audit import approval_binding as binding_module
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable
from eaag_persistence.fp005_target import (
    DATABASE,
    MANAGEMENT_ROLE,
    MARKER,
    SERVER_VERSION,
    FP005TargetVerifier,
)

ROOT = Path(__file__).resolve().parents[2]
VERSIONS = ROOT / "infrastructure/database/migrations/versions"
SQL_006 = VERSIONS / "fp005_006_management_capability.sql"
SQL_007 = VERSIONS / "fp005_007_management_execution.sql"
WRAPPER = VERSIONS / "fp005_007_management_execution.py"


class GrantValidationError(ValueError):
    """Raised for malformed or unauthorized SQL grant forms."""


def sql_007():
    return SQL_007.read_text("utf-8")


def _top_level_statements(sql):
    """Split SQL outside comments, strings and dollar-quoted function bodies."""
    out, buf = [], []
    index, length = 0, len(sql)
    while index < length:
        if sql.startswith("--", index):
            end = sql.find("\n", index)
            index = length if end < 0 else end
            buf.append(" ")
            continue
        if sql.startswith("/*", index):
            depth, index = 1, index + 2
            while index < length and depth:
                if sql.startswith("/*", index):
                    depth, index = depth + 1, index + 2
                elif sql.startswith("*/", index):
                    depth, index = depth - 1, index + 2
                else:
                    index += 1
            if depth:
                raise GrantValidationError("unterminated SQL comment")
            buf.append(" ")
            continue
        char = sql[index]
        if char == "'":
            index += 1
            while index < length:
                if sql[index:index + 2] == "''":
                    index += 2
                elif sql[index] == "'":
                    index += 1
                    break
                else:
                    index += 1
            buf.append(" ' ' ")
            continue
        if char == "$":
            tag = re.match(r"\$[A-Za-z_0-9]*\$", sql[index:])
            if tag is not None:
                marker = tag.group(0)
                end = sql.find(marker, index + len(marker))
                if end < 0:
                    raise GrantValidationError("unterminated dollar-quoted SQL")
                index = end + len(marker)
                buf.append(" ")
                continue
        if char == ";":
            statement = "".join(buf).strip()
            if statement:
                out.append(statement)
            buf, index = [], index + 1
            continue
        buf.append(char)
        index += 1
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def _split_top_level(text):
    parts, depth, start = [], 0, 0
    for index, char in enumerate(text):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth < 0:
                raise GrantValidationError("unbalanced grant expression")
        elif char == "," and depth == 0:
            parts.append(text[start:index].strip())
            start = index + 1
    if depth:
        raise GrantValidationError("unbalanced grant expression")
    parts.append(text[start:].strip())
    if any(not part for part in parts):
        raise GrantValidationError("empty grant operand")
    return parts


def _parse_grant_statement(statement):
    normalized = re.sub(r"\s+", " ", statement).strip()
    if not re.match(r"GRANT\b", normalized, re.IGNORECASE):
        return set()
    if re.search(r"\bWITH\s+(?:GRANT|ADMIN)\s+OPTION\b", normalized, re.IGNORECASE):
        raise GrantValidationError("grant-option escalation is forbidden")
    match = re.fullmatch(
        r"GRANT\s+(.+?)\s+ON\s+(.+?)\s+TO\s+(.+?)", normalized, re.IGNORECASE,
    )
    if match is None:
        raise GrantValidationError("role membership or malformed grant is forbidden")
    privilege_text, object_text, grantee_text = match.groups()
    if re.search(r"\bWITH\b", grantee_text, re.IGNORECASE):
        raise GrantValidationError("unsupported grant modifier")
    privileges = []
    for token in _split_top_level(privilege_text):
        privilege = token.upper()
        if (
            privilege in {"ALL", "ALL PRIVILEGES"} or privilege.startswith("ALL ")
            or "(" in privilege or ")" in privilege
            or re.fullmatch(r"[A-Z_]+", privilege) is None
        ):
            raise GrantValidationError("broad or malformed privilege is forbidden")
        privileges.append(privilege)
    if re.search(
        r"\bALL\s+(?:TABLES|FUNCTIONS|SEQUENCES|ROUTINES|PROCEDURES)\b",
        object_text, re.IGNORECASE,
    ):
        raise GrantValidationError("broad object-set grant is forbidden")
    head, _, remainder = object_text.strip().partition(" ")
    kind_keyword = head.upper()
    if kind_keyword == "ALL":
        raise GrantValidationError("broad object grant is forbidden")
    if kind_keyword in {"DATABASE", "ROLE", "TYPE", "DOMAIN", "PROCEDURE", "ROUTINE",
                        "AGGREGATE", "LANGUAGE", "TABLESPACE", "FOREIGN", "LARGE"}:
        raise GrantValidationError("unauthorized grant object kind")
    if kind_keyword in {"SCHEMA", "SEQUENCE", "FUNCTION", "TABLE"}:
        kind, object_body = kind_keyword.lower(), remainder.strip()
    else:
        kind, object_body = "table", object_text.strip()
    if not object_body:
        raise GrantValidationError("missing grant object")
    objects = []
    for item in _split_top_level(object_body):
        if kind == "function":
            value = re.sub(r"\s+", "", item).lower()
            if re.fullmatch(
                r"[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*\([a-z0-9_,\[\]]*\)", value,
            ) is None:
                raise GrantValidationError("invalid function grant object")
        else:
            value = item.strip().lower()
            if re.fullmatch(r"[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*)?", value) is None:
                raise GrantValidationError("invalid schema/table/sequence grant object")
        objects.append(value)
    grantees = []
    for item in _split_top_level(grantee_text):
        grantee = item.strip().lower()
        if re.fullmatch(r"[a-z_][a-z0-9_]*", grantee) is None:
            raise GrantValidationError("invalid grantee")
        if grantee in {"public", "group", "current_user", "session_user"}:
            raise GrantValidationError("broad or indirect grantee is forbidden")
        grantees.append(grantee)
    return {
        (grantee, privilege, kind, obj)
        for grantee in grantees for privilege in privileges for obj in objects
    }


def parse_grants(sql):
    entries = set()
    for statement in _top_level_statements(sql):
        if re.match(r"ALTER\s+DEFAULT\s+PRIVILEGES\b", statement, re.IGNORECASE):
            raise GrantValidationError("default privilege grants are forbidden")
        entries.update(_parse_grant_statement(statement))
    return entries


def _function_object(name, types):
    return f"{name.lower()}({','.join(types)})"


def authorized_runtime_grants():
    """Explicit least-privilege allowlist derived from AD-046..049 contracts."""
    entries = set()
    approval_owner = "eaag_fp005_approval_owner"
    execution_owner = "eaag_fp005_execution_owner"
    management = "eaag_fp005_management"
    operator = "eaag_fp005_operator"
    identity = "eaag_s03_identity"
    governance_read = "eaag_s051_governance_read"

    def add(grantee, privilege, kind, obj):
        entries.add((grantee, privilege, kind, obj))

    for schema in ("identity", "governance", "organization"):
        add(approval_owner, "USAGE", "schema", schema)
    for function in (
        _function_object("identity.context_session", ("text",)),
        _function_object("identity.principal_eligibility", ("text",)),
        _function_object("organization.valid_identifier", ("text",)),
        _function_object("governance.context_roles", ("text", "text", "text")),
        _function_object("governance.fp005_context_roles_any_state", (
            "text", "text", "text",
        )),
        _function_object("governance.fp005_management_actor_allowed", (
            "text", "text", "text", "text", "text",
        )),
    ):
        add(approval_owner, "EXECUTE", "function", function)
    for table in ("governance.platform_roles", "governance.initial_platform_assignments"):
        add(approval_owner, "SELECT", "table", table)

    add(governance_read, "USAGE", "schema", "identity")
    add(governance_read, "EXECUTE", "function",
        _function_object("identity.context_session", ("text",)))
    for table in ("organization.organization_memberships",
                  "organization.workspace_memberships"):
        add(governance_read, "SELECT", "table", table)

    add(management, "USAGE", "schema", "s02_migrations")
    add(management, "SELECT", "table", "s02_migrations.alembic_version")
    management_functions = (
        _function_object("governance.fp005_execute_organization_create",
                         ("text",) * 21 + ("timestamptz",) + ("text",) * 7),
        _function_object("governance.fp005_execute_organization_update",
                         ("text",) * 10 + ("bigint", "timestamptz") + ("text",) * 8),
        _function_object("governance.fp005_execute_workspace_create",
                         ("text",) * 14 + ("timestamptz",) + ("text",) * 3),
        _function_object("governance.fp005_execute_workspace_update",
                         ("text",) * 10 + ("bigint", "timestamptz") + ("text",) * 6),
    )
    for function in management_functions:
        add(management, "EXECUTE", "function", function)
    add(operator, "EXECUTE", "function", _function_object(
        "governance.fp005_issue_management_approval_bound",
        ("text",) * 13 + ("timestamptz", "timestamptz"),
    ))

    add(execution_owner, "EXECUTE", "function",
        _function_object("governance.fp005_begin_management_execution", ("text",) * 11))
    for schema in ("identity", "organization", "governance", "audit", "s02_migrations"):
        add(execution_owner, "USAGE", "schema", schema)
    for function in (
        _function_object("organization.valid_identifier", ("text",)),
        _function_object("organization.valid_timezone", ("text",)),
        _function_object("organization.valid_policy_refs", ("jsonb",)),
        _function_object(
            "audit.fp005_append_management",
            ("text", "text", "timestamptz") + ("text",) * 13,
        ),
    ):
        add(execution_owner, "EXECUTE", "function", function)
    for table in ("organization.organizations", "organization.workspaces"):
        for privilege in ("SELECT", "INSERT", "UPDATE"):
            add(execution_owner, privilege, "table", table)
    for table in (
        "organization.organization_memberships", "organization.workspace_memberships",
        "governance.roles", "governance.role_permissions", "governance.assignments",
        "audit.events", "audit.outbox",
    ):
        for privilege in ("SELECT", "INSERT"):
            add(execution_owner, privilege, "table", table)
    add(execution_owner, "SELECT", "table", "governance.permissions")
    add(execution_owner, "USAGE", "sequence", "audit.audit_sequence")
    add(execution_owner, "SELECT", "sequence", "audit.audit_sequence")
    add(identity, "EXECUTE", "function",
        _function_object("organization.fp005_management_allowed", ()))
    return entries


AUTHORIZED_GRANTS = authorized_runtime_grants()


def validate_grants(sql, allowed=None):
    entries = parse_grants(sql)
    unauthorized = entries - (AUTHORIZED_GRANTS if allowed is None else allowed)
    if unauthorized:
        raise GrantValidationError(
            "unauthorized grant(s): " + repr(sorted(unauthorized))
        )
    return entries


def test_AD052_forward_migration_preserves_006_bytes_and_hash():
    assert hashlib.sha256(SQL_006.read_bytes()).hexdigest() == (
        "f335a35063d33919edf53792f6375183e9add91fc7ae1908de07b00c089af7b7"
    )
    assert hashlib.sha256(SQL_007.read_bytes()).hexdigest() == (
        "2f24940bd58489e226b9fcdb6bef793820908ef87d4753951be64538c83c0e41"
    )
    tree = ast.parse(WRAPPER.read_text("utf-8"))
    values = {
        n.targets[0].id: ast.literal_eval(n.value)
        for n in tree.body if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name)
    }
    assert values["revision"] == "fp005_007"
    assert values["down_revision"] == "fp005_006"
    assert values["SQL_SHA256"] == hashlib.sha256(SQL_007.read_bytes()).hexdigest()


def test_AD046_047_dedicated_execution_owner_and_definer_entrypoints():
    sql = sql_007()
    assert "eaag_fp005_execution_owner" in sql
    assert "ALTER FUNCTION governance.fp005_execute_organization_create" in sql
    assert "ALTER FUNCTION governance.fp005_begin_management_execution" in sql
    assert "OWNER TO eaag_fp005_execution_owner" in sql
    assert "OWNER TO eaag_fp005_approval_owner" in sql
    for name in (
        "fp005_execute_organization_create", "fp005_execute_organization_update",
        "fp005_execute_workspace_create", "fp005_execute_workspace_update",
        "fp005_begin_management_execution", "fp005_issue_management_approval_bound",
    ):
        assert name in sql
    # No dynamic SQL execution or role switching in the new migration.
    upper = sql.upper()
    assert "EXECUTE IMMEDIATE" not in upper
    assert "SET ROLE" not in upper
    assert "SET LOCAL ROLE" not in upper


def test_AD048_grants_are_declared_exactly_and_match_least_privilege_allowlist():
    sql = sql_007()
    entries = parse_grants(sql)
    assert validate_grants(sql) == entries
    assert entries == AUTHORIZED_GRANTS
    runtime_roles = {"eaag_fp005_management", "eaag_fp005_operator"}
    assert {
        entry for entry in entries
        if entry[0] in runtime_roles and entry[2] in {"table", "sequence"}
    } == {
        ("eaag_fp005_management", "SELECT", "table", "s02_migrations.alembic_version"),
    }
    assert {
        entry for entry in entries
        if entry[0] in runtime_roles and entry[2] == "function"
    } == {
        entry for entry in AUTHORIZED_GRANTS
        if entry[0] in runtime_roles and entry[2] == "function"
    }
    assert {
        entry for entry in entries
        if entry[0] in runtime_roles and entry[2] == "schema"
    } == {("eaag_fp005_management", "USAGE", "schema", "s02_migrations")}
    # Only the NOLOGIN execution owner receives direct bounded table DML.
    assert "GRANT SELECT,INSERT,UPDATE ON organization.organizations,organization.workspaces" in sql
    assert "TO eaag_fp005_execution_owner;" in sql


ORG_CREATE_TYPES = ("text",) * 21 + ("timestamptz",) + ("text",) * 7
ISSUE_TYPES = ("text",) * 13 + ("timestamptz", "timestamptz")


@pytest.mark.parametrize("statement", [
    "GRANT USAGE ON SCHEMA s02_migrations TO eaag_fp005_management;",
    "GRANT SELECT ON s02_migrations.alembic_version TO eaag_fp005_management;",
    "GRANT EXECUTE ON FUNCTION "
    + _function_object("governance.fp005_execute_organization_create", ORG_CREATE_TYPES)
    + " TO eaag_fp005_management;",
    "GRANT EXECUTE ON FUNCTION "
    + _function_object("governance.fp005_issue_management_approval_bound", ISSUE_TYPES)
    + " TO eaag_fp005_operator;",
])
def test_AD048_negative_controls_accept_authorized_grants(statement):
    assert validate_grants(statement)


@pytest.mark.parametrize("statement", [
    "GRANT CREATE ON SCHEMA s02_migrations TO eaag_fp005_management;",
    "GRANT USAGE ON SCHEMA identity TO eaag_fp005_management;",
    "GRANT USAGE ON SCHEMA s02_migrations TO eaag_fp005_operator;",
    "GRANT SELECT ON governance.fp005_management_approvals TO eaag_fp005_management;",
    "GRANT INSERT ON audit.events TO eaag_fp005_operator;",
    "GRANT EXECUTE ON FUNCTION "
    + _function_object("governance.fp005_begin_management_execution", ("text",) * 11)
    + " TO eaag_fp005_management;",
    "GRANT EXECUTE ON FUNCTION "
    + _function_object("governance.fp005_execute_organization_create", ORG_CREATE_TYPES)
    + " TO eaag_fp005_operator;",
    "GRANT EXECUTE ON FUNCTION "
    + _function_object("governance.fp005_issue_management_approval_bound", ISSUE_TYPES)
    + " TO eaag_fp005_management;",
])
def test_AD048_negative_controls_reject_unauthorized_objects_and_functions(statement):
    with pytest.raises(GrantValidationError):
        validate_grants(statement)


@pytest.mark.parametrize("statement", [
    "GRANT ALL ON SCHEMA s02_migrations TO eaag_fp005_management;",
    "GRANT ALL PRIVILEGES ON s02_migrations.alembic_version TO eaag_fp005_management;",
    "GRANT SELECT ON ALL TABLES IN SCHEMA s02_migrations TO eaag_fp005_management;",
    "GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA governance TO eaag_fp005_management;",
    "GRANT USAGE ON SCHEMA s02_migrations TO eaag_fp005_management WITH GRANT OPTION;",
    "GRANT SELECT ON s02_migrations.alembic_version TO eaag_fp005_management "
    "WITH GRANT OPTION;",
    "GRANT eaag_fp005_execution_owner TO eaag_fp005_management;",
    "GRANT eaag_fp005_management TO eaag_fp005_operator WITH ADMIN OPTION;",
    "GRANT SELECT ON s02_migrations.alembic_version TO PUBLIC;",
    "GRANT USAGE ON SCHEMA s02_migrations TO eaag_fp005_management,PUBLIC;",
    "GRANT SELECT(version_num) ON s02_migrations.alembic_version TO eaag_fp005_management;",
    "ALTER DEFAULT PRIVILEGES IN SCHEMA audit GRANT SELECT ON TABLES "
    "TO eaag_fp005_management;",
])
def test_AD048_negative_controls_reject_broad_membership_escalation_and_public(statement):
    with pytest.raises(GrantValidationError):
        validate_grants(statement)


def test_AD048_parser_ignores_grants_inside_function_bodies_and_comments():
    sql = (
        "CREATE FUNCTION example() RETURNS void LANGUAGE plpgsql AS $$ "
        "BEGIN RAISE EXCEPTION 'grant identities'; GRANT ALL ON audit.events TO PUBLIC; END $$;\n"
        "-- GRANT SELECT ON audit.events TO eaag_fp005_management;\n"
        "GRANT USAGE ON SCHEMA s02_migrations TO eaag_fp005_management;"
    )
    assert parse_grants(sql) == {
        ("eaag_fp005_management", "USAGE", "schema", "s02_migrations"),
    }


def test_AD049_atomic_consumption_business_and_audit_in_same_functions():
    sql = sql_007()
    for name in (
        "fp005_execute_organization_create", "fp005_execute_organization_update",
        "fp005_execute_workspace_create", "fp005_execute_workspace_update",
    ):
        body = sql.split(f"CREATE FUNCTION governance.{name}(", 1)[1]
        body = body.split("$$;", 1)[0]
        assert "fp005_begin_management_execution" in body
        assert "fp005_append_execution_audit" in body
    begin = sql.split("CREATE FUNCTION governance.fp005_begin_management_execution(", 1)[1]
    begin = begin.split("$$;", 1)[0]
    assert "UPDATE governance.fp005_management_approvals" in begin
    assert "UPDATE governance.fp005_management_intents" in begin
    assert "consumed=true" in begin
    assert "FOR UPDATE" in begin


def test_AD050_standalone_issue_and_consume_are_revoked_and_audit_not_granted():
    sql = sql_007()
    assert "REVOKE EXECUTE ON FUNCTION governance.fp005_issue_management_approval(" in sql
    assert "FROM eaag_fp005_operator;" in sql
    assert "REVOKE EXECUTE ON FUNCTION governance.fp005_consume_management_approval(" in sql
    assert "FROM eaag_fp005_management;" in sql
    # Canonical Audit stays private to identity and the atomic executor.
    assert "audit.fp005_append_management" in sql
    assert "TO eaag_fp005_execution_owner;" in sql
    assert "TO eaag_fp005_management;\n" not in sql.split(
        "GRANT EXECUTE ON FUNCTION audit.fp005_append_management(", 1
    )[1].split(";", 1)[0] + ";\n"


def test_AD046_actor_authority_and_durable_intent_validation_present():
    sql = sql_007()
    for required in (
        "identity.context_session(p_session)",
        "identity.principal_eligibility",
        "governance.context_roles",
        "initial_platform_assignments",
        "payload_digest",
        "actor_session_digest",
        "actor_id IS DISTINCT FROM p_actor",
        "a.operation IS DISTINCT FROM p_operation",
        "a.organization_id IS DISTINCT FROM p_org",
        "a.policy_ref IS DISTINCT FROM p_policy",
        "a.consumed OR i.consumed",
        "a.expires_at<=stamp",
    ):
        assert required in sql


def test_CAP00_payload_helpers_are_pure_and_mirror_sql_shape():
    parts = ["organization.execution", "x", None, "2026"]
    expected = hashlib.sha256("\x1f".join(
        ["organization.execution", "x", "<null>", "2026"]
    ).encode()).hexdigest()
    assert binding_module.payload_digest(parts) == expected
    assert binding_module.organization_payload(
        "organization.create", None, None, "p", "org", "ws", "Name", "UTC", "en",
        None, None, "r1", "r2", "a1", "a2", "req", "e1", "e2", "e3",
    ) == binding_module.payload_digest([
        "organization.execution", "organization.create", None, None, "p", "org", "ws",
        "Name", "UTC", "en", None, None, "r1", "r2", "a1", "a2", "req", "e1", "e2", "e3",
    ])


def test_AD051_test_matrix_is_explicit_not_unqualified_coverage_claim():
    matrix = ROOT / "docs/13-development/fp-005-s06-cap-validation-matrix.md"
    text = matrix.read_text("utf-8")
    assert "Not executed by agent" in text
    for number in range(1, 21):
        assert f"CAP-{number:02d}" in text


class _Result:
    def __init__(self, rows):
        self.rows = rows

    def one(self):
        return self.rows[0]


class _DiagnosticConnection:
    def __init__(self, identity, ledger_error):
        self.identity = identity
        self.ledger_error = ledger_error

    def exec_driver_sql(self, statement):
        if "FROM pg_database" in statement:
            return _Result([self.identity])
        raise self.ledger_error


def test_AD050_management_verifier_reports_sanitized_step_and_sqlstate():
    error = RuntimeError("raw-secret postgresql://user:secret@host/db")
    error.orig = SimpleNamespace(sqlstate="42501")
    connection = _DiagnosticConnection(
        (DATABASE, MANAGEMENT_ROLE, MANAGEMENT_ROLE, SERVER_VERSION, MARKER), error,
    )
    with pytest.raises(DependencyUnavailable) as caught:
        FP005TargetVerifier(55485).verify_management_profile(connection)
    assert caught.value.diagnostic == {
        "step": "migration_ledger", "sqlstate": "42501",
    }
    assert "[step=migration_ledger sqlstate=42501]" in str(caught.value)
    assert "secret" not in str(caught.value)
    wrong = _DiagnosticConnection(("wrong",), None)
    with pytest.raises(AuthorizationDenied) as denied:
        FP005TargetVerifier(55485).verify_management_profile(wrong)
    assert denied.value.diagnostic == {"step": "session_identity", "sqlstate": None}


def test_AD048_owner_evidence_preserved_without_new_execution_claims():
    record = json.loads(
        (ROOT / "docs/fp005-s06-ad048-owner-evidence.json").read_text("utf-8")
    )
    assert record["candidateSha256"] == (
        "a00e2b55f92413b2e0d9953d8cd055a2a5d4faaf6faae05b1c397dcbd9c0787a"
    )
    assert record["migration"] == "PASS"
    assert record["startingLedger"] == ["fp005_006"]
    assert record["resultLedger"] == ["fp005_007"]
    assert record["focusedSourceTests"]["passed"] == 89
    assert record["focusedSourceTests"]["failed"] == 1
    assert record["capPostgresqlTests"] == "NOT_RUN"
    assert record["stageC"] == "NOT_RUN"
    assert record["productionAllowed"] is False


def test_owner_handoff_records_owner_evidence_without_inflating_counts():
    record = json.loads(
        (ROOT / "docs/fp005-s06-capability-owner-evidence.json").read_text("utf-8")
    )
    assert record["candidateSha256"] == (
        "432eb32d32c6a1ff6e0d1aaa50125e8eb2ca6f66b640f4604c3f6fbd01505a38"
    )
    assert record["stageA"] == "OWNER_EXECUTION_FAILED_STOP"
    assert record["migration"] == "PASS"
    assert record["sourceAndWrapperTests"] == {"passed": 67}
    assert record["postgresqlIntegration"] == {
        "passed": 22, "failed": 7, "failuresAreDistinctFromPasses": True,
    }
    assert record["stageC"] == "NOT_EXECUTED"
    assert record["productionAllowed"] is False
