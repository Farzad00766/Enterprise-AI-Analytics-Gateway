"""Generate the bounded S05 inventory/evidence snapshot, never stage or run SQL.

Single-use source-checkpoint generation; refuses unexpected modified paths,
preserves input bytes and all protected/excluded bindings. Not a product tool.
"""

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STARTING = "11ef8d760d581917c37a5ead8d6fc874cf8b461275b2335b8225f55057bac70c"
INVENTORY = "docs/fp005-publication-candidate.json"
SNAPSHOT = "docs/fp005-s05-starting-candidate.json"
CHANGED = {
    "scripts/check_import_boundaries.py",
    "docs/13-development/product-roadmap-decisions.md",
    "docs/13-development/open-issues-and-validation.md",
    "docs/13-development/feature-package-backlog.md",
}
NEW = {
    "docs/13-development/fp-005-s05-audit-decisions.md",
    "docs/13-development/fp-005-s05-canonical-audit.md",
    "docs/fp005-s05-validation-results.json",
    "docs/fp005-s05-foundation-results.json",
    SNAPSHOT,
    "infrastructure/database/migrations/versions/fp005_005_management_audit.py",
    "infrastructure/database/migrations/versions/fp005_005_management_audit.sql",
    "packages/application/src/eaag_application/audit/operation_ports.py",
    "packages/application/src/eaag_application/coordination/audit_operation.py",
    "packages/persistence/src/eaag_persistence/fp005_audit.py",
    "packages/persistence/src/eaag_persistence/fp005_audit_roots.py",
    "packages/persistence/src/eaag_persistence/fp005_initial_audit.py",
    "packages/persistence/src/eaag_persistence/operational_diagnostics.py",
    "tests/fp005/test_s05_audit_operation.py",
    "tests/fp005/test_s05_audit_persistence.py",
    "scripts/fp005_s05_inventory.py",
}


def digest(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()


def main():
    assert git("branch", "--show-current") == "main"
    assert git("rev-parse", "HEAD") == "c6b2561f1adb30ed80b343beecd31d7f393eeef4"
    assert git("rev-parse", "HEAD^{tree}") == "fd90f79eb30da2d617e1cd8d250c1c5d3a26bb76"
    assert git("remote", "get-url", "origin") == (
        "git@github.com:Farzad00766/Enterprise-AI-Analytics-Gateway.git"
    )
    assert not git("diff", "--cached", "--name-only")
    # Preserve exact historical input, including self-exception descriptions.
    input_path = ROOT / (SNAPSHOT if (ROOT / SNAPSHOT).exists() else INVENTORY)
    original = input_path.read_bytes()
    assert hashlib.sha256(original).hexdigest() == STARTING
    before = json.loads(original)
    for entry in before["protectedPreservationBindings"]:
        assert digest(entry["path"]) == (entry.get("workingSha256") or entry.get("sha256"))
    for entry in before["exclusions"]:
        assert digest(entry["path"]) == entry["sha256"]
    for entry in before["proposedPublication"]:
        if entry.get("sha256") and entry["path"] not in CHANGED:
            assert digest(entry["path"]) == entry["sha256"], entry["path"]
    status = subprocess.check_output(
        ["git", "status", "--porcelain=v1", "-uall"], cwd=ROOT,
    ).decode()
    old_paths = {line[3:] for line in before["completeGitStatusPorcelainV1"].splitlines()}
    current_paths = {line[3:] for line in status.splitlines()}
    assert old_paths <= current_paths
    assert current_paths - old_paths <= NEW
    assert all((ROOT / path).is_file() for path in NEW - {SNAPSHOT})
    if not (ROOT / SNAPSHOT).exists():
        (ROOT / SNAPSHOT).write_bytes(original)
    status = subprocess.check_output(
        ["git", "status", "--porcelain=v1", "-uall"], cwd=ROOT,
    ).decode()
    statuses = {line[3:]: line[:2] for line in status.splitlines()}
    result = json.loads(original)
    for entry in result["proposedPublication"]:
        if entry.get("sha256"):
            entry["sha256"] = digest(entry["path"])
    for path in sorted(NEW):
        result["proposedPublication"].append({
            "path": path, "status": statuses[path],
            "scope": "Owner-authorized S05 source/offline validation checkpoint",
            "sha256": digest(path),
        })
    for entry in result["authorizedChangeReconciliation"]:
        if entry["path"] in CHANGED:
            entry["currentWorkingSha256"] = digest(entry["path"])
    result["completeGitStatusPorcelainV1"] = status
    result["s05SourceIncrement"] = {
        "status": "FP005-S05_IN_PROGRESS_OFFLINE_VALIDATION_INCOMPLETE",
        "startingCandidateSha256": STARTING,
        "startingCandidateSnapshot": SNAPSHOT,
        "newPaths": sorted(NEW),
        "changedExistingPaths": sorted(CHANGED),
        "previousDirectHashes": {
            entry["path"]: entry["sha256"]
            for entry in before["proposedPublication"]
            if entry["path"] in CHANGED
        },
        "actualPostgreSQLExecuted": False,
        "formalAcceptanceMatrixChanged": False,
        "evidence": "docs/fp005-s05-validation-results.json",
        "protectedPathsReclassified": [],
    }
    counts = result["counts"]
    counts["proposed"] += len(NEW)
    counts["new"] += len(NEW)
    counts["directBindings"] += len(NEW)
    (ROOT / INVENTORY).write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
    )
    final_hash = digest(INVENTORY)
    (ROOT / "docs/fp005-publication-candidate.sha256").write_text(
        final_hash + "  fp005-publication-candidate.json\n", encoding="ascii",
    )
    # Read-after-write verification; no third self-binding exception.
    for entry in result["proposedPublication"]:
        if entry.get("sha256"):
            assert digest(entry["path"]) == entry["sha256"]
    assert result["selfBindingExceptions"] == before["selfBindingExceptions"]
    assert not git("diff", "--cached", "--name-only")
    print(json.dumps({"sha256": final_hash, "counts": counts}, indent=2))


if __name__ == "__main__":
    main()
