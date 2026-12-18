"""R04 semantic-preservation controls, authored only; no protected execution."""

import ast
import hashlib
import json
from pathlib import Path

import pytest
from eaag_persistence.fp005_audit import reconstruct_management_platform
from eaag_persistence.platform_audit import reconstruct_platform_history
from eaag_persistence.platform_history import (
    PlatformHistoryBoundary,
    PlatformHistoryError,
    verify_platform_history,
)
from fp005_validation_resume import compute_delta

ROOT = Path(__file__).resolve().parents[2]


def test_compatibility_reader_export_retains_callable_identity():
    assert reconstruct_management_platform is reconstruct_platform_history


@pytest.mark.parametrize("value", [[], (), range(0), bytearray()])
def test_empty_sequence_acceptance_is_unchanged(value):
    checkpoint = verify_platform_history(
        lambda: PlatformHistoryBoundary(0, None), lambda *args: value,
    )
    assert checkpoint.complete is True and checkpoint.event_count == 0


@pytest.mark.parametrize("value", ["", b"", {}, None, 0])
def test_empty_page_rejects_text_bytes_and_nonsequences(value):
    with pytest.raises(PlatformHistoryError, match="page malformed"):
        verify_platform_history(
            lambda: PlatformHistoryBoundary(0, None), lambda *args: value,
        )


@pytest.mark.parametrize("value", ["text", b"bytes", None])
def test_nonempty_boundary_page_rejections_are_unchanged(value):
    with pytest.raises(PlatformHistoryError, match="page malformed"):
        verify_platform_history(
            lambda: PlatformHistoryBoundary(1, "a" * 64), lambda *args: value,
        )


def test_check_admin_call_remains_before_empty_database_check():
    source = (ROOT / "scripts/fp004_final_lab.py").read_text("utf-8")
    tree = ast.parse(source)
    initialize = next(
        node for node in tree.body if isinstance(node, ast.FunctionDef)
        and node.name == "initialize"
    )
    checks = [
        node for node in ast.walk(initialize) if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name)
        and node.value.func.id == "check_admin"
    ]
    assert len(checks) == 1
    assert [arg.id for arg in checks[0].value.args] == ["connection", "state"]
    assert checks[0].lineno < source[:source.index(
        '"SELECT to_regclass(\'s02_migrations.alembic_version\') IS NOT NULL"'
    )].count("\n") + 1


def test_resume_allowlist_has_one_fp004_final_lab_member():
    tree = ast.parse((ROOT / "scripts/fp005_validation_resume.py").read_text("utf-8"))
    assignment = next(
        node for node in tree.body if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "ALLOWED_TOOLING_SCRIPTS"
                for target in node.targets)
    )
    members = [ast.literal_eval(node) for node in assignment.value.args[0].elts]
    assert members.count("scripts/fp004_final_lab.py") == 1
    assert len(members) == len(set(members))


def test_exception_union_checks_match_previous_tuple_checks():
    class FirstError(RuntimeError):
        pass

    class SecondError(RuntimeError):
        pass

    class DerivedError(FirstError):
        pass

    for error in (FirstError(), SecondError(), DerivedError(), RuntimeError(), None):
        assert isinstance(error, FirstError | SecondError) == (
            isinstance(error, FirstError) or isinstance(error, SecondError)
        )


def test_protected_fp004_bytes_match_explicit_r05_authorization():
    source = ROOT / "tests/fp004/test_persistence_contract.py"
    ledger = json.loads((ROOT / "docs/fp005-historical-b017-ledger.json").read_bytes())
    assert ledger["beforeFormattingSha256"] == (
        "b7909f457d7efdabc52cb4af0a0fa793c4dfa32d364d4ba854712c3257e0cabd"
    )
    assert hashlib.sha256(source.read_bytes()).hexdigest() == ledger["sourceSha256"]


def test_exact_product_repairs_still_trigger_full_validation_classification():
    for path in (
        "packages/persistence/src/eaag_persistence/fp005_audit.py",
        "packages/persistence/src/eaag_persistence/platform_history.py",
    ):
        prior = {
            "proposedPublication": [{"path": path, "sha256": "a" * 64}],
            "protectedPreservationBindings": [], "exclusions": [],
            "selfBindingExceptions": [],
        }
        current = {
            **prior, "proposedPublication": [{"path": path, "sha256": "b" * 64}],
        }
        delta = compute_delta(prior, current)
        assert delta["allowsToolingResume"] is False
        assert delta["categories"] == ["persistence_security_implementation"]


def test_failed_stage_c_and_skips_remain_historical_not_success():
    evidence = json.loads(
        (ROOT / "docs/fp005-s06-h04-r04-owner-evidence.json").read_bytes(),
    )
    assert evidence["stageC"]["overall"] == "FAILED"
    assert evidence["stageC"]["ruff"]["violations"] == 29
    assert evidence["stageC"]["offlinePreservation"]["skipped"] == 19
    assert evidence["failedStageCIsSuccessfulStage"] is False
