"""Source preservation contract for the 19 FP004 PostgreSQL preservation tests."""

import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def preservation_inventory(source):
    classes = {
        node.name: node for node in ast.parse(source).body if isinstance(node, ast.ClassDef)
    }
    postgres = classes["PostgreSQLContracts"]
    assert any(isinstance(base, ast.Name) and base.id == "Contract" for base in postgres.bases)

    def tests(name):
        return [
            node.name for node in classes[name].body
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
            and node.name.startswith("test_")
        ]

    inherited, specific = tests("Contract"), tests("PostgreSQLContracts")
    assert len(set(inherited + specific)) == len(inherited + specific)
    return inherited, specific


def test_all_19_fp004_postgresql_contract_tests_are_identified():
    source = (ROOT / "tests/fp004/test_persistence_contract.py").read_text("utf-8")
    inherited, specific = preservation_inventory(source)
    assert len(inherited) == 10
    assert len(specific) == 9
    assert len(inherited) + len(specific) == 19
    assert 'os.environ.get("EAAG_FP004_RUN_POSTGRESQL") == "1"' in source
    assert "EAAG_FP004_FINAL_PROFILE" in source
    assert "acquire_final_store" in source
    assert "acquire_store(self.port" in source
    assert "FP004FinalTargetVerifier" in source
    assert "55487" in source and "55484" in source


def test_inventory_ignores_nested_and_neighbor_class_methods():
    inherited, specific = preservation_inventory(
        "class Contract:\n def test_inherited(self): pass\n"
        " def helper(self):\n  def test_nested(): pass\n"
        "class MemoryContracts(Contract):\n def test_memory(self): pass\n"
        "class PostgreSQLContracts(Contract):\n def test_specific(self): pass\n"
    )
    assert inherited == ["test_inherited"] and specific == ["test_specific"]


def test_unchanged_fp004_source_has_a_direct_publication_binding():
    manifest = json.loads((ROOT / "docs/fp005-publication-candidate.json").read_bytes())
    path = "tests/fp004/test_persistence_contract.py"
    rows = [row for row in manifest["proposedPublication"] if row["path"] == path]
    assert len(rows) == 1
    assert rows[0]["sha256"] == hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def test_historical_fp004_migrations_and_wrappers_are_unchanged():
    expected = {
        "fp004_001_platform_identity_audit.py":
            "61de92209ffcbdd2dc175f473458883bd2980531b6d7147c1d9bb8e770acddf8",
        "fp004_001_platform_identity_audit.sql":
            "8d20920df1163605c6e0c630d17cdc5b967cab6e775324d565c63a790405fbc5",
        "fp004_002_platform_outbox_integrity.py":
            "9e3065174d95477eecc8b4a19a1dbe1366d059183208262a56ee45d6d4e165df",
        "fp004_002_platform_outbox_integrity.sql":
            "dca33412c092f6cafc7bf974dfc8f9748525857b4762e1a0a37b589dc3ffc693",
    }
    versions = ROOT / "infrastructure/database/migrations/versions"
    for name, digest in expected.items():
        assert hashlib.sha256((versions / name).read_bytes()).hexdigest() == digest
        source = (versions / name).read_text("utf-8")
        if name.endswith(".py"):
            assert "eaag_fp004_controlled" in source
            assert "eaag-fp004-controlled-synthetic-only-v1" in source


def test_separate_fp004_final_target_and_adapter_are_explicit():
    from fp004_final_profile import load_profile

    config, private = load_profile("fp004-final-v1", root=ROOT, local_app_data=Path("/tmp"))
    assert config["container"] == "eaag-final-fp004-20261217"
    assert config["volume"] == "eaag-final-fp004-20261217-data"
    assert config["port"] == 55487
    assert config["database"] == "eaag_fp004_final_controlled"
    assert config["marker"] == "eaag-fp004-final-controlled-synthetic-only-v1"
    assert config["provisioner"] == "fp004_final_provisioner"
    assert config["productionAllowed"] is False
    assert private.name.startswith("fp004-final-")
    lab_source = (ROOT / "scripts/fp004_final_lab.py").read_text("utf-8")
    adapter_source = (ROOT / "scripts/fp004_migration_adapter.py").read_text("utf-8")
    for token in (
        "CREATE-FINAL-FP004-LAB-001", "INITIALIZE-FINAL-FP004-LAB-001",
        "MIGRATE-FINAL-FP004-LAB-001", "RUN-FINAL-FP004-PRESERVATION-001",
        "PRESERVE-FINAL-FP004-EVIDENCE-001", "DESTROY-FINAL-FP004-LAB-001",
    ):
        assert token in lab_source
    assert "EXPECTED_FP004_RUN" not in lab_source
    assert "PostgreSQLContracts" in lab_source
    assert "19" in lab_source
    assert "dca33412c092f6cafc7bf974dfc8f9748525857b4762e1a0a37b589dc3ffc693" in (
        adapter_source
    )
    assert "8d20920df1163605c6e0c630d17cdc5b967cab6e775324d565c63a790405fbc5" in (
        adapter_source
    )


def test_plan_requires_separate_target_and_owner_authorization():
    plan = (ROOT / "docs/13-development/fp-005-s06-independent-final-lab-plan.md").read_text(
        "utf-8",
    )
    assert "all 19" in plan
    assert "separate disposable FP004 target" in plan
    assert "Never execute FP004 wrappers against an FP005 target" in plan
    assert "authorization required" in plan.lower()
