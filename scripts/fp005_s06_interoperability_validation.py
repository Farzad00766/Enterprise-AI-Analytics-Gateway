"""Offline resumption evidence and authorized single protected-path reconciliation."""

import hashlib
import importlib.metadata
import json
import os
import re
import subprocess
import sys

from fp005_s05_h01_validation import ROOT, dump, git, sha

START = "499b9865c5ada6e7762c708d489cb9fb031c497d7389a12f26df75f6e690a6c9"
SNAPSHOT = "docs/fp005-s06-resumption-starting-candidate.json"
EVIDENCE = "docs/fp005-s06-interoperability-results.json"
FOUNDATION = "docs/fp005-s06-interoperability-foundation-results.json"
PROTECTED = "packages/persistence/src/eaag_persistence/fp004_identity.py"
BEFORE = "0900ef9241a39a564fb575f484f494871d787325265f500732b3a409361abce4"
CHANGED = {
    "packages/persistence/src/eaag_persistence/fp005_audit.py",
    "docs/13-development/open-issues-and-validation.md",
}
NEW = {
    SNAPSHOT, EVIDENCE, FOUNDATION,
    "docs/13-development/fp-005-s06-audit-decisions.md",
    "docs/13-development/fp-005-s06-resumption-review.md",
    "packages/persistence/src/eaag_persistence/platform_audit.py",
    "tests/fp005/test_s06_audit_interoperability.py",
    "scripts/fp005_s06_interoperability_validation.py",
}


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
    baseline = json.loads(raw)
    if not (ROOT / SNAPSHOT).exists():
        (ROOT / SNAPSHOT).write_bytes(raw)
    original = next(e for e in baseline["protectedPreservationBindings"] if e["path"] == PROTECTED)
    assert (original.get("workingSha256") or original.get("sha256")) == BEFORE
    old_blob = subprocess.check_output(["git", "show", "HEAD:" + PROTECTED], cwd=ROOT)
    assert hashlib.sha256(old_blob).hexdigest() == BEFORE
    for e in baseline["protectedPreservationBindings"]:
        if e["path"] != PROTECTED:
            assert sha(e["path"]) == (e.get("workingSha256") or e.get("sha256"))
    for e in baseline["exclusions"]:
        assert sha(e["path"]) == e["sha256"]
    for e in baseline["proposedPublication"]:
        if e.get("sha256") and e["path"] not in CHANGED:
            assert sha(e["path"]) == e["sha256"], e["path"]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               EAAG_FP004_RUN_POSTGRESQL="0")
    paths = [ROOT, ROOT / "scripts", ROOT / "apps/control-plane/src", ROOT / "tests/context",
             ROOT / "tests/policy", ROOT / "tests/unit", *sorted((ROOT / "packages").glob("*/src"))]
    env["PYTHONPATH"] = os.pathsep.join(map(str, paths))
    runs = []

    def run(label, args):
        command = [sys.executable, "-B", *args]
        result = subprocess.run(
            command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=180, check=False,
        )
        runs.append({
            "label": label, "command": command, "cwd": str(ROOT),
            "exitCode": result.returncode, "stdout": result.stdout, "stderr": result.stderr,
        })
        print(label, "exit", result.returncode, result.stdout[-200:])

    test = ["-m", "pytest", "-p", "no:cacheprovider"]
    run("INT-targeted", [*test, "tests/fp005/test_s06_audit_interoperability.py", "-q"])
    run("S05-H01-plus-interoperability", [
        *test, "tests/fp005/test_s05_audit_operation.py",
        "tests/fp005/test_s05_audit_persistence.py",
        "tests/fp005/test_s05_h01_bootstrap.py",
        "tests/fp005/test_s06_audit_interoperability.py", "-q",
    ])
    run("full-combined", [
        *test, "tests/fp005", "tests/parity/test_organization_workspace_contracts.py",
        "tests/context/test_context_resolution.py", "tests/context/test_context_migration.py",
        "tests/context/test_scope_aware_continuity.py", "tests/policy", "tests/fp004",
        "tests/audit", "tests/architecture", "-q",
    ])
    python_paths = sorted({
        e["path"] for e in baseline["proposedPublication"] if e["path"].endswith(".py")
    } | {p for p in NEW | {PROTECTED} if p.endswith(".py")})
    run("ruff-all-candidate-python", ["-m", "ruff", "check", *python_paths])
    run("architecture", ["scripts/check_import_boundaries.py"])
    run("foundation", [
        "scripts/validate_foundation.py", "--require-jsonschema", "--require-openapi",
        "--output", FOUNDATION,
    ])
    run("pip-check", ["-m", "pip", "check"])
    complete = all(r["exitCode"] == 0 for r in runs)
    stdout = next(r["stdout"] for r in runs if r["label"] == "full-combined")
    counts = {
        key: int(match.group(1)) if (match := re.search(r"(\d+) " + word, stdout)) else 0
        for key, word in [("PASS", "passed"), ("FAIL", "failed"), ("SKIP", "skipped")]
    }
    counts["BLOCKED"] = 0
    reclassification = {
        "path": PROTECTED, "originalClassification": "protected", "originalBinding": original,
        "beforeSha256": BEFORE, "finalSha256": sha(PROTECTED),
        "authorization": "Owner canonical interoperability resolution S06-AD-007",
        "rationale": "One canonical platform history reader; preserve closed Identity writer",
        "finalClassification": "authorized modified direct binding", "evidence": EVIDENCE,
    }
    history = []
    if (ROOT / EVIDENCE).exists():
        prior = json.loads((ROOT / EVIDENCE).read_bytes())
        history = prior.get("previousExecutions", []) + [prior["runs"]]
    dump(EVIDENCE, {
        "status": "FP005-S06_BLOCKED_CAPABILITY_MIGRATION_AUTHORIZATION",
        "interoperabilityStatus": (
            "FP005-S06_IDENTITY_AUDIT_INTEROPERABILITY_OFFLINE_RESOLVED" if complete
            else "FP005-S06_INTEROPERABILITY_VALIDATION_INCOMPLETE"
        ),
        "startingInventorySha256": START, "startingSnapshot": SNAPSHOT,
        "ownerAcceptanceOfS06": False, "decisions": "S06-AD-001 through S06-AD-010",
        "report": "docs/13-development/fp-005-s06-resumption-review.md",
        "python": sys.version,
        "versions": {p: importlib.metadata.version(p) for p in (
            "pytest", "ruff", "SQLAlchemy", "psycopg", "psycopg-binary", "alembic",
        )},
        "environment": {k: env[k] for k in (
            "PYTHONDONTWRITEBYTECODE", "PYTEST_DISABLE_PLUGIN_AUTOLOAD",
            "EAAG_FP004_RUN_POSTGRESQL", "PYTHONPATH",
        )},
        "runs": runs, "previousExecutions": history, "uniqueCombinedCounts": counts,
        "collectionDelta": "822 baseline + 31 interoperability = 853; targeted included",
        "skipReason": "19 existing FP004 opt-in PostgreSQLContracts; live opt-in disabled",
        "intermediateExecutions": [
            {"scope": "extracted original reader reproduction", "exitCode": 1,
             "failure": "NameError datetime setup import missing; corrected before source edit"},
            {"scope": "corrected reproduction", "exitCode": 0,
             "result": "Expected old Identity reader rejection independently reproduced"},
            {"scope": "initial INT tests", "PASS": 24, "exitCode": 0},
            {"scope": "initial expanded regression", "PASS": 827, "SKIP": 19, "exitCode": 0},
            {"scope": "initial Ruff", "exitCode": 1,
             "failure": "I001 blank line and E501 test line; corrected"},
            {"scope": "Windows shell wildcard search", "exitCode": 1,
             "failure": "rg literal glob path rejected; repeated using dedicated grep"},
        ],
        "protectedReclassification": reclassification,
        "migrationGraphChanged": False, "newMigrationSourceCreated": False,
        "capabilityBlocker": {
            "requirement": "S06 capability envelope; current Owner instruction section 15",
            "observation": "management_allowed undefined in SQL; head remains fp005_005",
            "requiredDecision": "Bounded forward capability migration and exact graph updates",
        },
        "formalAcceptance": {"PASS": 4, "BLOCKED": 51, "FAIL": 0, "NA": 0},
        "release": {"overall": "EAAG-FP-005_IN_PROGRESS", "GateA": "BLOCKED",
                    "Production": "DISABLED", "S07": "NOT_STARTED",
                    "S08": "NOT_STARTED", "FP006": "NOT_STARTED"},
        "liveDatabaseExecuted": False, "runtimeActivated": False,
        "diagnosticDeliveryConfirmed": False,
    })
    result = json.loads(raw)
    result["protectedPreservationBindings"] = [
        e for e in result["protectedPreservationBindings"] if e["path"] != PROTECTED
    ]
    for e in result["proposedPublication"]:
        if e.get("sha256"):
            e["sha256"] = sha(e["path"])
    status = git("status", "--porcelain=v1", "-uall")
    statuses = {line[3:]: line[:2] for line in status.splitlines()}
    old_paths = {line[3:] for line in baseline["completeGitStatusPorcelainV1"].splitlines()}
    assert set(statuses) == old_paths | NEW | {PROTECTED}
    for path in sorted(NEW | {PROTECTED}):
        result["proposedPublication"].append({
            "path": path, "status": statuses[path],
            "scope": "Owner authorized S06 interoperability source/offline validation",
            "sha256": sha(path),
        })
    for e in result["authorizedChangeReconciliation"]:
        if e["path"] in CHANGED:
            e["currentWorkingSha256"] = sha(e["path"])
    result["authorizedChangeReconciliation"].append({
        "path": PROTECTED, "workingSha256": BEFORE, "currentWorkingSha256": sha(PROTECTED),
        "authorization": reclassification["authorization"], "previouslyProtected": True,
        "preservationDisposition": reclassification["rationale"],
    })
    result["s06InteroperabilityIncrement"] = {
        "status": "BLOCKED_CAPABILITY_MIGRATION_AUTHORIZATION", "priorInventorySha256": START,
        "snapshot": SNAPSHOT, "newPaths": sorted(NEW), "changedExistingPaths": sorted(CHANGED),
        "protectedReclassification": reclassification, "evidence": EVIDENCE,
    }
    result["completeGitStatusPorcelainV1"] = status
    c = result["counts"]
    for key, delta in (
        ("proposed", len(NEW) + 1), ("modified", 1), ("new", len(NEW)),
        ("directBindings", len(NEW) + 1), ("protectedUnchanged", -1),
        ("authorizedTrackedChanges", 1),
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
    assert git("status", "--porcelain=v1", "-uall") == status
    assert not git("diff", "--cached", "--name-only")
    print(json.dumps({"checksPass": complete, "counts": c, "inventorySha256": sha(candidate)}))
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
