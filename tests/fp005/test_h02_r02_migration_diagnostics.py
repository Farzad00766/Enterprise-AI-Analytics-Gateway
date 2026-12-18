"""H02-R02 source/diagnostic tests prepared for Owner; no execution on import."""

import ast
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fp005_migration_diagnostics import migration_diagnostic, position, sanitize
from fp005_owner_validation import (
    StagePrerequisiteFailure,
    check_expected_ledger,
    stage_c_prerequisite,
)

ROOT = Path(__file__).resolve().parents[2]
REPAIR = ROOT / "docs/migration-repairs/fp005_005"
SQL = ROOT / "infrastructure/database/migrations/versions/fp005_005_management_audit.sql"
WRAPPER = SQL.with_suffix(".py")


def test_R02_exact_case_parentheses_only_no_audit_predicate_change():
    record = json.loads((REPAIR / "repair-record.json").read_bytes())
    old, new = (REPAIR / "original.sql").read_bytes(), SQL.read_bytes()
    expected = old.replace(
        b"  CASE WHEN p_resolution='unresolved' THEN 'authentication' "
        b"ELSE 'authorization-denied' END\n",
        b"  (CASE WHEN p_resolution='unresolved' THEN 'authentication' "
        b"ELSE 'authorization-denied' END)\n", 1,
    ).replace(
        b"  CASE WHEN p_action='identity.http.denial' THEN 'authentication'\n",
        b"  (CASE WHEN p_action='identity.http.denial' THEN 'authentication'\n", 1,
    ).replace(
        b"       ELSE 'workspace-change' END THEN\n",
        b"       ELSE 'workspace-change' END) THEN\n", 1,
    )
    assert new != old and new == expected
    assert hashlib.sha256(old).hexdigest() == record["sqlBeforeSha256"]
    assert hashlib.sha256(new).hexdigest() == record["sqlAfterSha256"]


def test_R02_wrapper_hash_only_and_topology_preserved():
    record = json.loads((REPAIR / "repair-record.json").read_bytes())
    old = (REPAIR / "original-wrapper.py.txt").read_bytes()
    new = WRAPPER.read_bytes()
    assert new == old.replace(
        record["sqlBeforeSha256"].encode(), record["sqlAfterSha256"].encode(), 1,
    )
    assignments = {
        n.targets[0].id: ast.literal_eval(n.value)
        for n in ast.parse(new).body if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name)
    }
    assert assignments["SQL_SHA256"] == hashlib.sha256(SQL.read_bytes()).hexdigest()
    assert assignments["revision"] == "fp005_005"
    assert assignments["down_revision"] == "fp005_004"
    assert assignments["branch_labels"] is None and assignments["depends_on"] is None


def error_fixture(statement):
    error = RuntimeError("raw-secret-must-not-be-included")
    error.statement = statement
    error.params = {"password": "short-secret"}
    error.orig = SimpleNamespace(sqlstate="42601", diag=SimpleNamespace(
        message_primary="syntax error at end of input",
        message_detail="password=short-secret token='private-token'",
        message_hint="postgresql://login:short-secret@production.invalid/db",
        context="PL/pgSQL function audit.fp005_append_management line 23",
        statement_position="1856", internal_position="7",
        internal_query="SELECT 'private-token'",
    ))
    return error


def test_R02_sanitized_exact_migration_diagnostic_and_positions():
    result = migration_diagnostic(error_fixture(SQL.read_text("utf-8")), ("short-secret",))
    encoded = json.dumps(result)
    assert "short-secret" not in encoded and "private-token" not in encoded
    assert "production.invalid" not in encoded
    assert "raw-secret-must-not-be-included" not in encoded
    assert result["failedRevision"] == "fp005_005"
    assert result["sqlstate"] == "42601"
    assert result["primary"] == "syntax error at end of input"
    assert result["statementPosition"] == 1856 and result["internalPosition"] == 7
    assert result["statementLocation"]["basis"].startswith("statement_position")
    assert "NOT outer" in result["internalLocation"]["basis"]
    assert result["sqlParameterValuesIncluded"] is False


def test_R02_raw_driver_percent_escape_maps_to_original_server_source():
    source = SQL.read_text("utf-8")
    result = migration_diagnostic(error_fixture(source.replace("%", "%%")))
    assert result["sourceSqlSha256"] == hashlib.sha256(source.encode()).hexdigest()
    assert result["migrationSource"].endswith("fp005_005_management_audit.sql")


def test_R02_arbitrary_sql_and_parameters_not_exported():
    result = migration_diagnostic(error_fixture("ALTER ROLE secret PASSWORD 'private-value'"))
    assert result["statementLocation"] is None
    assert "private-value" not in json.dumps(result)
    assert result["detail"] is None and result["context"] is None
    assert result["primary"].startswith("[withheld")


@pytest.mark.parametrize("value", [None, "", "-1", "abc", "10000001"])
def test_R02_invalid_positions_are_not_source_offsets(value):
    assert position(value) is None


@pytest.mark.parametrize("prior,reason", [
    ({}, "STAGE_A_NOT_PASSED"),
    ({"status": "OWNER_EXECUTION_FAILED_STOP"}, "STAGE_A_NOT_PASSED"),
    ({"status": "OWNER_STAGE_A_PASSED", "candidateSha256": "old"}, "STAGE_A_CANDIDATE_MISMATCH"),
])
def test_R02_stage_C_has_explicit_prerequisite_status(prior, reason):
    with pytest.raises(StagePrerequisiteFailure, match=reason):
        stage_c_prerequisite(prior, "new")


def test_R02_stage_C_requires_same_candidate():
    assert stage_c_prerequisite(
        {"status": "OWNER_STAGE_A_PASSED", "candidateSha256": "same"}, "same",
    ) is None


def test_R02_diagnostic_redacts_literals_and_opaque_values():
    result = sanitize("hint 'short-token' secret=short-secret " + "x" * 48)
    assert "short-token" not in result and "short-secret" not in result and "x" * 48 not in result


def test_R02_partial_advancement_requires_explicit_review_not_silent_acceptance():
    with pytest.raises(StagePrerequisiteFailure, match="UNEXPECTED_LEDGER"):
        check_expected_ledger(["fp005_004"])
    assert check_expected_ledger(["fp005_004"], "fp005_004") is None
    with pytest.raises(StagePrerequisiteFailure, match="UNEXPECTED_LEDGER"):
        check_expected_ledger(["unknown"], "unknown")
