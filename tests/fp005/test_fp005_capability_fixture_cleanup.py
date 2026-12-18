"""Focused source tests for fixture cleanup ordering, recovery and idempotency."""

import json
from pathlib import Path

import pytest
from fp005_capability_fixture import (
    SET_CONSTRAINTS_SQL,
    FixtureConstraintContractError,
    FixtureOwnershipError,
    delete_fixture_rows,
    expected_constraint_catalog,
    manifest_payload,
    recover_fixture_manifest,
    validate_fixture_manifest,
    verify_constraint_contract,
    verify_fixture_rows_absent,
)

ROOT = Path(__file__).resolve().parents[2]
LAB = {
    "cluster_id": "7720300443366457382",
    "database": "eaag_fp005_controlled",
    "marker": "eaag-fp005-controlled-synthetic-only-v1",
}


class _FakeResult:
    def __init__(self, rows=None, scalar=0):
        self.rows = rows or []
        self.scalar = scalar

    def mappings(self):
        return self

    def all(self):
        return self.rows

    def scalar_one(self):
        return self.scalar


class _FakeConnection:
    def __init__(self, fail_on=None, catalog=None, remaining_ids=()):
        self.calls = []
        self.fail_on = fail_on
        self.catalog = expected_constraint_catalog() if catalog is None else catalog
        self.remaining_ids = set(remaining_ids)

    def exec_driver_sql(self, statement):
        self.calls.append(("driver", statement))
        if self.fail_on == statement:
            raise RuntimeError("scripted failure")

    def execute(self, statement, params=None):
        sql = str(statement)
        if "FROM pg_constraint" in sql:
            self.calls.append(("preflight", sql))
            if self.fail_on == sql:
                raise RuntimeError("scripted catalog failure")
            return _FakeResult(rows=self.catalog)
        value = params["id"] if params else None
        self.calls.append(("execute", sql, value))
        if self.fail_on == sql:
            raise RuntimeError("scripted failure")
        if sql.startswith("SELECT count(*)"):
            return _FakeResult(scalar=1 if value in self.remaining_ids else 0)
        return _FakeResult()


class _FakeContext:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self.value

    def __exit__(self, *args):
        return False


class _FakeEngine:
    def __init__(self, begin_connection, connect_connection):
        self.begin_connection = begin_connection
        self.connect_connection = connect_connection

    def begin(self):
        return _FakeContext(self.begin_connection)

    def connect(self):
        return _FakeContext(self.connect_connection)


def test_constraint_preflight_uses_schema_qualified_names_and_exact_deferrability():
    assert SET_CONSTRAINTS_SQL == (
        "SET CONSTRAINTS governance.fp005_approval_intent_fk, "
        "governance.fp005_intent_approval_fk DEFERRED"
    )
    connection = _FakeConnection()
    catalog = verify_constraint_contract(connection)
    assert catalog == expected_constraint_catalog()
    assert connection.calls[0][0] == "preflight"
    names = {
        (row["table_schema"], row["constraint_name"]): (
            row["table_name"], row["referenced_schema"], row["referenced_table"],
            row["table_columns"], row["referenced_columns"], row["constraint_type"],
            row["deferrable"], row["initially_deferred"],
        )
        for row in catalog
    }
    assert names[("governance", "fp005_approval_intent_fk")] == (
        "fp005_management_approvals", "governance", "fp005_management_intents",
        ["intent_id"], ["intent_id"], "f", True, True,
    )
    assert names[("governance", "fp005_intent_approval_fk")] == (
        "fp005_management_intents", "governance", "fp005_management_approvals",
        ["approval_id"], ["approval_id"], "f", True, True,
    )


@pytest.mark.parametrize("mutation", [
    {"remove": "fp005_approval_intent_fk"},
    {"index": 0, "field": "table_schema", "value": "public"},
    {"index": 0, "field": "table_name", "value": "wrong_approvals"},
    {"index": 0, "field": "referenced_schema", "value": "public"},
    {"index": 0, "field": "referenced_table", "value": "wrong_intents"},
    {"index": 0, "field": "table_columns", "value": ["approval_id"]},
    {"index": 0, "field": "referenced_columns", "value": ["approval_id"]},
    {"index": 0, "field": "constraint_type", "value": "c"},
    {"index": 0, "field": "deferrable", "value": False},
    {"index": 0, "field": "initially_deferred", "value": False},
])
def test_constraint_preflight_rejects_catalog_mismatch_before_any_mutation(mutation):
    catalog = expected_constraint_catalog()
    if "remove" in mutation:
        catalog = [
            row for row in catalog if row["constraint_name"] != mutation["remove"]
        ]
    else:
        catalog[mutation["index"]][mutation["field"]] = mutation["value"]
    connection = _FakeConnection(catalog=catalog)
    with pytest.raises(FixtureConstraintContractError, match="step=constraint_catalog"):
        delete_fixture_rows(connection, approvals=["fp005cap-approval-mismatch"])
    assert [call[0] for call in connection.calls] == ["preflight"]


def test_cleanup_orders_dependent_intents_before_referenced_approvals():
    connection = _FakeConnection()
    delete_fixture_rows(
        connection,
        approvals=["fp005cap-approval-1"],
        intents=["fp005cap-intent-1"],
        orgs=["fp005cap-org-1"],
        principals=["fp005cap-subject-1"],
    )
    assert connection.calls[0][0] == "preflight"
    driver_calls = [call[1] for call in connection.calls if call[0] == "driver"]
    assert driver_calls == [SET_CONSTRAINTS_SQL]
    statements = [call[1] for call in connection.calls if call[0] == "execute"]
    intent_delete_by_approval = statements.index(
        "DELETE FROM governance.fp005_management_intents WHERE approval_id=:id"
    )
    intent_delete_by_intent = statements.index(
        "DELETE FROM governance.fp005_management_intents WHERE intent_id=:id"
    )
    approval_delete = statements.index(
        "DELETE FROM governance.fp005_management_approvals WHERE approval_id=:id"
    )
    approval_by_intent = statements.index(
        "DELETE FROM governance.fp005_management_approvals WHERE intent_id=:id"
    )
    assert max(intent_delete_by_approval, intent_delete_by_intent) < min(
        approval_delete, approval_by_intent
    )
    org_start = statements.index(
        "DELETE FROM governance.assignments WHERE organization_id=:id"
    )
    workspace_delete = statements.index(
        "DELETE FROM organization.workspaces WHERE organization_id=:id"
    )
    org_delete = statements.index(
        "DELETE FROM organization.organizations WHERE organization_id=:id"
    )
    assert org_start < workspace_delete < org_delete
    assert statements[-3:] == [
        "DELETE FROM identity.sessions WHERE principal_id=:id",
        "DELETE FROM identity.credentials WHERE principal_id=:id",
        "DELETE FROM identity.principals WHERE principal_id=:id",
    ]
    assert not any("audit.events" in call[1] for call in connection.calls)


def test_cleanup_handles_partial_initialization_without_requiring_all_sides():
    connection = _FakeConnection()
    delete_fixture_rows(connection, intents=["fp005cap-intent-partial"])
    statements = [call[1] for call in connection.calls if call[0] == "execute"]
    assert statements[0] == (
        "DELETE FROM governance.fp005_management_intents WHERE intent_id=:id"
    )
    assert statements[1] == (
        "DELETE FROM governance.fp005_management_approvals WHERE intent_id=:id"
    )
    partial_org = _FakeConnection()
    delete_fixture_rows(partial_org, orgs=["fp005cap-org-partial"])
    assert [call[2] for call in partial_org.calls if call[0] == "execute"] == [
        "fp005cap-org-partial",
    ] * 8


def test_cleanup_failure_propagates_for_manifest_retention_and_retry():
    connection = _FakeConnection(fail_on=(
        "DELETE FROM governance.fp005_management_approvals WHERE approval_id=:id"
    ))
    with pytest.raises(RuntimeError, match="scripted failure"):
        delete_fixture_rows(
            connection, approvals=["fp005cap-approval-fail"],
            intents=["fp005cap-intent-fail"],
        )
    assert any(
        call[1] == "DELETE FROM governance.fp005_management_intents WHERE intent_id=:id"
        for call in connection.calls
    )
    retry = _FakeConnection()
    delete_fixture_rows(
        retry, approvals=["fp005cap-approval-fail"],
        intents=["fp005cap-intent-fail"],
    )
    assert [call[2] for call in retry.calls if call[0] == "execute"] == [
        "fp005cap-approval-fail", "fp005cap-intent-fail",
        "fp005cap-approval-fail", "fp005cap-intent-fail",
    ]


def test_cleanup_is_idempotent_on_repeated_execution():
    first, second = _FakeConnection(), _FakeConnection()
    arguments = {
        "approvals": ["fp005cap-approval-repeat"],
        "intents": ["fp005cap-intent-repeat"],
        "orgs": ["fp005cap-org-repeat"],
        "principals": ["fp005cap-subject-repeat"],
    }
    delete_fixture_rows(first, **arguments)
    delete_fixture_rows(second, **arguments)
    delete_fixture_rows(second, **arguments)
    assert first.calls == second.calls[:len(first.calls)]


def test_manifest_validation_accepts_only_exact_owned_lab_identifiers():
    payload = manifest_payload(
        cluster_id=LAB["cluster_id"], database=LAB["database"], marker=LAB["marker"],
        approvals=["fp005cap-approval-1"], intents=["fp005cap-intent-1"],
        orgs=["fp005cap-org-1"], principals=["fp005cap-subject-1"],
    )
    validated = validate_fixture_manifest(payload, **LAB)
    assert validated == {
        "approvals": {"fp005cap-approval-1"},
        "intents": {"fp005cap-intent-1"},
        "orgs": {"fp005cap-org-1"},
        "principals": {"fp005cap-subject-1"},
    }
    for override in (
        {"owner": "other-fixture"},
        {"source": "other-test"},
        {"clusterId": "0"},
        {"database": "other-database"},
        {"marker": "other-marker"},
        {"approvals": ["%"]},
        {"principals": ["fp005cap-platform"]},
        {"approvals": ["fp005cap-operator"]},
        {"intents": "not-a-list"},
    ):
        with pytest.raises(FixtureOwnershipError):
            validate_fixture_manifest(payload | override, **LAB)


def test_recovery_of_existing_valid_manifest_is_verified_and_idempotent(tmp_path):
    path = tmp_path / "capability-fixture-owned.json"
    path.write_text(json.dumps(manifest_payload(
        cluster_id=LAB["cluster_id"], database=LAB["database"], marker=LAB["marker"],
        approvals=["fp005cap-approval-rec"], intents=["fp005cap-intent-rec"],
        orgs=["fp005cap-org-rec"], principals=["fp005cap-subject-rec"],
    )), encoding="utf-8")
    cleanup, verify = _FakeConnection(), _FakeConnection()
    engine = _FakeEngine(cleanup, verify)
    summary = recover_fixture_manifest(
        engine, path, cluster_id=LAB["cluster_id"], database=LAB["database"],
        marker=LAB["marker"],
    )
    assert summary["rowsAbsentAfter"] is True and summary["manifestRemoved"] is True
    assert not path.exists()
    assert any(call[0] == "preflight" for call in cleanup.calls)
    assert any(call[0] == "driver" and call[1] == SET_CONSTRAINTS_SQL
               for call in cleanup.calls)
    assert any(call[0] == "execute" and call[1].startswith("SELECT count(*)")
               for call in cleanup.calls)
    assert verify.calls == []
    assert recover_fixture_manifest(
        engine, path, cluster_id=LAB["cluster_id"], database=LAB["database"],
        marker=LAB["marker"],
    ) is None
    assert len(cleanup.calls) > 0


def test_recovery_failure_preserves_manifest_and_verification_failure_does_too(tmp_path):
    payload = manifest_payload(
        cluster_id=LAB["cluster_id"], database=LAB["database"], marker=LAB["marker"],
        approvals=["fp005cap-approval-fail-recovery"],
        intents=["fp005cap-intent-fail-recovery"],
    )
    path = tmp_path / "capability-fixture-owned.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    failing_cleanup = _FakeConnection(fail_on=(
        "DELETE FROM governance.fp005_management_approvals WHERE approval_id=:id"
    ))
    with pytest.raises(RuntimeError, match="scripted failure"):
        recover_fixture_manifest(
            _FakeEngine(failing_cleanup, _FakeConnection()), path,
            cluster_id=LAB["cluster_id"], database=LAB["database"], marker=LAB["marker"],
        )
    assert path.exists() and json.loads(path.read_text("utf-8")) == payload
    residual_cleanup = _FakeConnection(
        remaining_ids={"fp005cap-approval-fail-recovery"},
    )
    with pytest.raises(FixtureOwnershipError, match="registered approval row remains"):
        recover_fixture_manifest(
            _FakeEngine(residual_cleanup, _FakeConnection()), path,
            cluster_id=LAB["cluster_id"], database=LAB["database"], marker=LAB["marker"],
        )
    assert path.exists()
    success = recover_fixture_manifest(
        _FakeEngine(_FakeConnection(), _FakeConnection()), path,
        cluster_id=LAB["cluster_id"], database=LAB["database"], marker=LAB["marker"],
    )
    assert success["manifestRemoved"] is True and not path.exists()


def test_verify_rows_absent_checks_exact_ids_and_reports_residual():
    connection = _FakeConnection()
    assert verify_fixture_rows_absent(
        connection, approvals=["fp005cap-approval-1"],
        intents=["fp005cap-intent-1"], orgs=["fp005cap-org-1"],
        principals=["fp005cap-subject-1"],
    ) is True
    residual = _FakeConnection(remaining_ids={"fp005cap-intent-2"})
    with pytest.raises(FixtureOwnershipError):
        verify_fixture_rows_absent(residual, intents=["fp005cap-intent-2"])


def test_final_fixture_owner_evidence_is_preserved():
    record = json.loads(
        (ROOT / "docs/fp005-s06-final-fixture-owner-evidence.json").read_text("utf-8")
    )
    assert record["candidateSha256"] == (
        "43550137122702a17a95fd95fd56a2b03f22f047f72b4fff14fe6ae216fcd211"
    )
    assert record["clusterId"] == "7720300443366457382"
    assert record["ledgerBefore"] == ["fp005_007"]
    assert record["ledgerAfter"] == ["fp005_007"]
    assert record["capRepeatability"]["run1"]["passed"] == 20
    assert record["capRepeatability"]["run1"]["teardownErrors"] == 15
    assert record["fixtureManifestBefore"] is False
    assert record["fixtureManifestAfter"] is True
    assert record["reportedError"]["type"] == "UndefinedObject"


def test_owner_live_validation_evidence_is_preserved():
    record = json.loads(
        (ROOT / "docs/fp005-s06-ad048-live-owner-evidence.json").read_text("utf-8")
    )
    assert record["candidateSha256"] == (
        "9af559e44254b2e8f81b3ae8cb7c159cb8d294001f08cc65fce3317f5c28d0ee"
    )
    assert record["databaseLedger"] == ["fp005_007"]
    assert record["sourceHeads"] == ["fp004_002", "fp005_007"]
    assert record["focusedSourceAndContractTests"] == {"passed": 116}
    assert record["postgresqlCapabilityTests"] == {
        "passed": 18, "failed": 2, "teardownErrors": 14,
    }
    assert record["stageA"] == "OWNER_EXECUTION_FAILED_STOP"
    assert record["stageC"] == "SKIPPED_PREREQUISITE"
