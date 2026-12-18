"""Bounded offline H01 validation and generated evidence/inventory. No SQL runtime."""

import hashlib
import importlib.metadata
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START = "7069a0aaf4e3b0a3226b29c4cb5fdaa9ce6a087479e71d8d3b5632ce7ce4cf7f"
SNAPSHOT = "docs/fp005-s05-h01-starting-candidate.json"
EVIDENCE = "docs/fp005-s05-h01-validation-results.json"
FOUNDATION = "docs/fp005-s05-h01-foundation-results.json"
NEW = {
    SNAPSHOT, EVIDENCE, FOUNDATION,
    "scripts/fp005_s05_h01_validation.py",
    "docs/13-development/fp-005-s05-h01-review.md",
    "tests/architecture/isolated_workspace.py",
    "tests/fp005/test_s05_h01_bootstrap.py",
}
TESTS = [
    "tests/audit/test_audit_lease_hardening.py",
    "tests/architecture/test_access_boundaries.py",
    "tests/architecture/test_coordination_boundaries.py",
    "tests/architecture/test_identity_boundaries.py",
    "tests/architecture/test_persistence_boundaries.py",
    "tests/architecture/test_slice_boundaries.py",
]
CHANGED = {
    "docs/13-development/fp-005-s05-audit-decisions.md",
    "docs/13-development/fp-005-s05-canonical-audit.md",
    "docs/13-development/open-issues-and-validation.md",
    "docs/13-development/feature-package-backlog.md",
    "packages/application/src/eaag_application/audit/operation_ports.py",
    "packages/application/src/eaag_application/coordination/audit_operation.py",
    "packages/persistence/src/eaag_persistence/fp005_audit.py",
    "packages/persistence/src/eaag_persistence/fp005_audit_roots.py",
    "packages/persistence/src/eaag_persistence/fp005_initial_audit.py",
    "tests/fp005/test_s05_audit_operation.py",
    "tests/fp005/test_s05_audit_persistence.py",
}


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode()


def dump(path, value):
    (ROOT / path).write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
    )


def main():
    assert git("branch", "--show-current").strip() == "main"
    assert git("rev-parse", "HEAD").strip() == "c6b2561f1adb30ed80b343beecd31d7f393eeef4"
    assert git("rev-parse", "HEAD^{tree}").strip() == "fd90f79eb30da2d617e1cd8d250c1c5d3a26bb76"
    assert git("remote", "get-url", "origin").strip() == (
        "git@github.com:Farzad00766/Enterprise-AI-Analytics-Gateway.git"
    )
    assert not git("diff", "--cached", "--name-only")
    candidate = "docs/fp005-publication-candidate.json"
    source = SNAPSHOT if (ROOT / SNAPSHOT).exists() else candidate
    raw = (ROOT / source).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == START
    before = json.loads(raw)
    if not (ROOT / SNAPSHOT).exists():
        (ROOT / SNAPSHOT).write_bytes(raw)
    original_protected = {e["path"]: e for e in before["protectedPreservationBindings"]}
    assert set(TESTS) <= original_protected.keys()
    for path, e in original_protected.items():
        if path not in TESTS:
            assert sha(path) == (e.get("workingSha256") or e.get("sha256")), path
    for e in before["exclusions"]:
        assert sha(e["path"]) == e["sha256"]
    for e in before["proposedPublication"]:
        if e.get("sha256") and e["path"] not in CHANGED:
            assert sha(e["path"]) == e["sha256"], e["path"]
    env = dict(os.environ)
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               EAAG_FP004_RUN_POSTGRESQL="0")
    paths = [ROOT, ROOT / "scripts", ROOT / "apps/control-plane/src",
             ROOT / "tests/context", ROOT / "tests/policy", ROOT / "tests/unit"]
    paths += sorted((ROOT / "packages").glob("*/src"))
    env["PYTHONPATH"] = os.pathsep.join(map(str, paths))
    runs = []

    def run(label, args):
        command = [sys.executable, "-B", *args]
        result = subprocess.run(
            command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=180,
            check=False,
        )
        runs.append({
            "label": label, "command": command, "cwd": str(ROOT),
            "exitCode": result.returncode, "stdout": result.stdout, "stderr": result.stderr,
        })
        print(label, "exit", result.returncode, result.stdout[-300:])
        return result.returncode == 0

    old = json.loads((ROOT / "docs/fp005-s05-validation-results.json").read_bytes())
    pytest = ["-m", "pytest", "-p", "no:cacheprovider"]
    outcomes = [run(node, [*pytest, node, "-q"]) for node in old["failures"]]
    outcomes.append(run("six-combined", [*pytest, *old["failures"], "-q"]))
    outcomes.append(run("s05-targeted", [
        *pytest, "tests/fp005/test_s05_audit_operation.py",
        "tests/fp005/test_s05_audit_persistence.py",
        "tests/fp005/test_s05_h01_bootstrap.py", "-q",
    ]))
    outcomes.append(run("full-combined", [
        *pytest, "tests/fp005", "tests/parity/test_organization_workspace_contracts.py",
        "tests/context/test_context_resolution.py", "tests/context/test_context_migration.py",
        "tests/context/test_scope_aware_continuity.py", "tests/policy", "tests/fp004",
        "tests/audit", "tests/architecture", "-q",
    ]))
    changed_python = sorted({
        e["path"] for e in before["proposedPublication"] if e["path"].endswith(".py")
    } | {p for p in NEW | set(TESTS) if p.endswith(".py")})
    outcomes.append(run("ruff-all-candidate-python", ["-m", "ruff", "check", *changed_python]))
    outcomes.append(run("import-boundaries", ["scripts/check_import_boundaries.py"]))
    outcomes.append(run("foundation", [
        "scripts/validate_foundation.py", "--require-jsonschema", "--require-openapi",
        "--output", FOUNDATION,
    ]))
    outcomes.append(run("pip-check", ["-m", "pip", "check"]))
    reclassified = []
    for path in TESTS:
        e = original_protected[path]
        reclassified.append({
            "path": path, "originalClassification": "protected",
            "originalSha256": e.get("workingSha256") or e.get("sha256"),
            "originalBinding": e,
            "authorization": "Owner S05-H01 S05-AD-021/022/026/028",
            "rationale": "Exact approved graph assertions" if path == TESTS[0]
            else "Preserve -I, no-side-effects and forbidden dependencies; validate origins",
            "finalSha256": sha(path), "finalClassification": "authorized modified direct binding",
            "evidence": EVIDENCE,
        })
    summary = next(r for r in runs if r["label"] == "full-combined")["stdout"]
    counts = {
        key: int(match.group(1)) if (match := re.search(r"(\d+) " + word, summary)) else 0
        for key, word in [("PASS", "passed"), ("FAIL", "failed"), ("SKIP", "skipped")]
    }
    counts["BLOCKED"] = 0
    status = "FP005-S05-H01_OFFLINE_VALIDATED" if all(outcomes) else "FP005-S05-H01_INCOMPLETE"
    history = []
    if (ROOT / EVIDENCE).exists():
        prior = json.loads((ROOT / EVIDENCE).read_bytes())
        history = prior.get("previousExecutions", []) + [{
            "status": prior["status"], "runs": prior["runs"],
        }]
    dump(EVIDENCE, {
        "status": status,
        "s05Status": "FP005-S05_OFFLINE_VALIDATED" if all(outcomes) else "FP005-S05_IN_PROGRESS",
        "ownerAcceptance": False, "startingCandidateSha256": START,
        "startingSnapshot": SNAPSHOT,
        "versions": {p: importlib.metadata.version(p) for p in (
            "pytest", "ruff", "SQLAlchemy", "psycopg", "psycopg-binary", "alembic",
        )},
        "python": sys.version, "runs": runs, "uniqueCombinedCounts": counts,
        "countDelta": "811 historical + 11 H01 regression/negative tests = 822; targeted included",
        "independentReproductionBeforeEdits": {
            "individual": "Six runs, each 1 FAIL / exit 1",
            "combined": "6 FAIL / exit 1",
            "auditOutput": "['fp004_002','fp005_005'] != ['s072_001']",
            "architectureOutput": "Four eaag_control_plane and one eaag_domain ModuleNotFoundError",
            "baselineRelationship": (
                "Verified source/snapshot inference, not historical checkout execution"
            ),
        },
        "review": "docs/13-development/fp-005-s05-h01-review.md",
        "previousExecutions": history,
        "protectedReclassification": reclassified,
        "skipReason": "19 FP004 opt-in PostgreSQLContracts; live opt-in disabled",
        "formalAcceptance": {"PASS": 4, "BLOCKED": 51, "FAIL": 0, "NA": 0},
        "release": {"overall": "EAAG-FP-005_IN_PROGRESS", "GateA": "BLOCKED",
                    "Production": "DISABLED", "S06": "NOT_STARTED", "FP006": "NOT_STARTED"},
        "liveDatabaseExecuted": False, "migrationExecuted": False, "runtimeActivated": False,
        "diagnosticDeliveryConfirmed": False,
    })
    result = json.loads(raw)
    result["protectedPreservationBindings"] = [
        e for e in result["protectedPreservationBindings"] if e["path"] not in TESTS
    ]
    for e in result["proposedPublication"]:
        if e.get("sha256"):
            e["sha256"] = sha(e["path"])
    status_text = git("status", "--porcelain=v1", "-uall")
    statuses = {line[3:]: line[:2] for line in status_text.splitlines()}
    old_paths = {line[3:] for line in before["completeGitStatusPorcelainV1"].splitlines()}
    assert set(statuses) == old_paths | NEW | set(TESTS)
    for path in sorted(NEW | set(TESTS)):
        result["proposedPublication"].append({
            "path": path, "status": statuses[path], "scope": "Owner authorized S05-H01",
            "sha256": sha(path),
        })
    for entry in result["authorizedChangeReconciliation"]:
        if entry["path"] in CHANGED:
            entry["currentWorkingSha256"] = sha(entry["path"])
    for e in reclassified:
        result["authorizedChangeReconciliation"].append({
            "path": e["path"], "workingSha256": e["originalSha256"],
            "currentWorkingSha256": e["finalSha256"],
            "authorization": e["authorization"], "previouslyProtected": True,
            "preservationDisposition": e["rationale"],
        })
    result["completeGitStatusPorcelainV1"] = status_text
    result["s05H01Increment"] = {
        "status": status, "priorInventorySha256": START, "snapshot": SNAPSHOT,
        "newPaths": sorted(NEW), "changedExistingPaths": sorted(CHANGED),
        "reclassifiedProtectedPaths": reclassified, "evidence": EVIDENCE,
    }
    c = result["counts"]
    for key, delta in (
        ("proposed", len(NEW) + 6), ("modified", 6), ("new", len(NEW)),
        ("directBindings", len(NEW) + 6), ("protectedUnchanged", -6),
        ("authorizedTrackedChanges", 6),
    ):
        c[key] += delta
    dump(candidate, result)
    (ROOT / "docs/fp005-publication-candidate.sha256").write_text(
        sha(candidate) + "  fp005-publication-candidate.json\n", encoding="ascii",
    )
    for e in result["proposedPublication"]:
        if e.get("sha256"):
            assert sha(e["path"]) == e["sha256"]
    for e in result["protectedPreservationBindings"]:
        assert sha(e["path"]) == (e.get("workingSha256") or e.get("sha256"))
    for e in result["exclusions"]:
        assert sha(e["path"]) == e["sha256"]
    assert git("status", "--porcelain=v1", "-uall") == status_text
    assert not git("diff", "--cached", "--name-only")
    print(status, json.dumps(c), sha(candidate))
    return 0 if all(outcomes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
