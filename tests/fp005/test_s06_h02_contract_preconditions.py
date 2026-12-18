"""H02 source feasibility controls, NOT coordinated SQL/security execution tests."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_h02_fp005_provisions_only_identity_login_not_coordination_login():
    source = (ROOT / "scripts/fp005_postgresql.py").read_text()
    assert '"eaag_s041_coordination"' in source
    assert "CREATE ROLE {role} NOLOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS" in source
    assert "ALTER ROLE {ROLE} LOGIN PASSWORD" in source
    assert "ALTER ROLE eaag_s041_coordination LOGIN" not in source
    tree = ast.parse(source)
    role = next(
        ast.literal_eval(n.value) for n in tree.body
        if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "ROLE" for t in n.targets)
    )
    assert role == "eaag_s03_identity"


def test_h02_existing_operator_contract_has_no_database_verifiable_approval_record():
    path = ROOT / "packages/application/src/eaag_application/identity/ports.py"
    tree = ast.parse(path.read_text())
    port = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                and n.name == "OperatorAuthorization")
    methods = [n for n in port.body if isinstance(n, ast.FunctionDef)]
    assert [n.name for n in methods] == ["permit"]
    assert ast.unparse(methods[0].returns) == "bool"
    assert [a.arg for a in methods[0].args.args] == ["self", "action", "target"]


def test_h02_existing_controlled_operator_channel_is_process_local_not_sql_proof():
    path = ROOT / "packages/identity-adapters/src/eaag_identity_adapters/controlled.py"
    source = path.read_text()
    assert "OPERATOR.get() is True" in source
    assert "token = OPERATOR.set(True)" in source
    assert "OPERATOR.reset(token)" in source


def test_h02_contract_does_not_claim_capability_sql_or_approval_implementation():
    contract = (
        ROOT / "docs/13-development/fp-005-s06-h02-coordinated-management-execution.md"
    ).read_text(encoding="utf-8")
    assert "H02_CONTRACT_BLOCKED_ADDITIONAL_OWNER_DECISION_REQUIRED" in contract
    assert "CAP-01–20" in contract and "UNEXECUTED" in contract
    assert "No migration created" in contract
