"""R03 snapshot semantic regression controls; authored only."""

import ast
from pathlib import Path

from fp005_audit_evidence import snapshot_views

ROOT = Path(__file__).resolve().parents[2]


def test_full_snapshot_never_relabels_historical_prefix():
    baseline = {"eventsCount": 813, "maxSequence": 866}
    full = {"eventsCount": 915, "maxSequence": 980}
    calls = []

    def acquire(**kwargs):
        calls.append(kwargs)
        return dict(baseline if kwargs else full)

    result = snapshot_views(acquire, baseline)
    assert calls == [{}, {"max_sequence": 866}]
    assert result["fullCurrent"] == full
    assert result["historicalPrefix"] == baseline
    assert result["historicalPrefixPreserved"] is True
    assert result["fullCurrent"] is not result["historicalPrefix"]


def test_tampered_prefix_is_not_preserved():
    baseline = {"eventsCount": 813, "maxSequence": 866}
    result = snapshot_views(lambda **kwargs: {"eventsCount": 812}, baseline)
    assert result["historicalPrefixPreserved"] is False


def test_owner_source_records_independent_before_after_and_failure_snapshots():
    source = (ROOT / "scripts/fp005_owner_validation.py").read_text("utf-8")
    assert "child_audit_before = audit_snapshot()" in source
    assert "full_after = audit_snapshot()" in source
    assert '"historicalPrefixAfter": audit_after' in source
    assert '"auditAfter": full_after' in source
    assert 'report["stageExitSnapshots"] = snapshot_views(' in source
    assert 'isolation_level="REPEATABLE READ"' in source
    assert 'connection.exec_driver_sql("SET TRANSACTION READ ONLY")' in source


def test_reconciliation_is_explicit_read_only_and_no_import_effect():
    source = (ROOT / "scripts/fp005_reconcile_audit_evidence.py").read_text("utf-8")
    tree = ast.parse(source)
    assert all(
        not isinstance(node, ast.Expr) or not isinstance(node.value, ast.Call)
        for node in tree.body
    )
    assert 'c.exec_driver_sql("SET TRANSACTION READ ONLY")' in source
    assert "7720300443366457382" in source and '["fp005_008"]' in source
    assert "READ-ONLY-R03-AUDIT-RECONCILE" in source
    for forbidden in ("DELETE FROM", "TRUNCATE ", "UPDATE audit.", "INSERT INTO"):
        assert forbidden not in source
