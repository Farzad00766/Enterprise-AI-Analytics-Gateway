"""Historical lint verifier controls; authored only, never runs Ruff or PostgreSQL."""

import ast
import json
from pathlib import Path

import pytest
from fp005_historical_lint import LEDGER, ROOT, TARGET, verify_findings


def fixtures():
    manifest = json.loads((ROOT / "docs/fp005-publication-candidate.json").read_bytes())
    ledger = json.loads((ROOT / LEDGER).read_bytes())
    tree = ast.parse((ROOT / TARGET).read_text("utf-8"))
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
               and node.name == "PostgreSQLContracts")
    findings = []
    for entry in ledger["exceptions"]:
        method = next(node for node in cls.body if isinstance(node, ast.FunctionDef)
                      and node.name == entry["method"])
        identity = ast.dump(ast.parse(entry["assertionSource"]).body[0],
                            include_attributes=False)
        node = next(node for node in ast.walk(method) if isinstance(node, ast.With)
                    and ast.dump(node, include_attributes=False) == identity)
        findings.append({
            "filename": str(ROOT / TARGET), "code": "B017",
            "location": {"row": node.lineno, "column": 1},
        })
    return manifest, ledger, findings


def test_exact_five_historical_ast_findings_are_distinct_from_raw_clean():
    manifest, ledger, findings = fixtures()
    result = verify_findings(findings, manifest=manifest, ledger=ledger)
    assert result["acceptedHistoricalExceptions"] == 5
    assert result["rawViolationCount"] == 5 and result["rawRuffClean"] is False


@pytest.mark.parametrize("change", ["missing", "extra", "rule", "line", "path", "hash", "ast"])
def test_unmatched_stale_expanded_or_changed_exceptions_fail_closed(change):
    manifest, ledger, findings = fixtures()
    if change == "missing":
        findings.pop()
    elif change == "extra":
        findings.append(dict(findings[0]))
    elif change == "rule":
        findings[0]["code"] = "E501"
    elif change == "line":
        findings[0]["location"]["row"] = 1
    elif change == "path":
        findings[0]["filename"] = str(Path(ROOT) / "other.py")
    elif change == "hash":
        ledger["sourceSha256"] = "0" * 64
    else:
        ledger["exceptions"][0]["assertionSource"] = "with self.assertRaises(ValueError):\n pass"
    with pytest.raises(RuntimeError):
        verify_findings(findings, manifest=manifest, ledger=ledger)
