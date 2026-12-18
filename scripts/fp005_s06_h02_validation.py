"""H02 feasibility/source evidence and preservation; no SQL or credential operations."""

import hashlib
import importlib.metadata
import json
import os
import re
import subprocess
import sys

from fp005_s05_h01_validation import ROOT, dump, git, sha

START = "4d29e51f8c47131aa5687b6ee0d4f30acbd28dde31e7b49e31eafd42ad814914"
SNAPSHOT = "docs/fp005-s06-h02-starting-candidate.json"
CONTRACT = "docs/fp005-s06-h02-contract-results.json"
EVIDENCE = "docs/fp005-s06-h02-validation-results.json"
FOUNDATION = "docs/fp005-s06-h02-foundation-results.json"
NEW = {
    SNAPSHOT, CONTRACT, EVIDENCE, FOUNDATION,
    "docs/13-development/fp-005-s06-h02-coordinated-management-execution.md",
    "tests/fp005/test_s06_h02_contract_preconditions.py", "scripts/fp005_s06_h02_validation.py",
}
CHANGED = {
    "docs/13-development/fp-005-s06-audit-decisions.md",
    "docs/13-development/open-issues-and-validation.md",
}


def main():
    candidate = "docs/fp005-publication-candidate.json"
    source = SNAPSHOT if (ROOT / SNAPSHOT).exists() else candidate
    raw = (ROOT / source).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == START
    before = json.loads(raw)
    for args, expected in (
        (("branch", "--show-current"), "main"),
        (("rev-parse", "HEAD"), before["baselineHead"]),
        (("rev-parse", "HEAD^{tree}"), before["baselineTree"]),
        (("remote", "get-url", "origin"), before["origin"]),
    ):
        assert git(*args).strip() == expected
    assert not git("diff", "--cached", "--name-only")
    for e in before["protectedPreservationBindings"]:
        assert sha(e["path"]) == (e.get("workingSha256") or e.get("sha256"))
    for e in before["exclusions"]:
        assert sha(e["path"]) == e["sha256"]
    for e in before["proposedPublication"]:
        if e.get("sha256") and e["path"] not in CHANGED:
            assert sha(e["path"]) == e["sha256"], e["path"]
    if not (ROOT / SNAPSHOT).exists():
        (ROOT / SNAPSHOT).write_bytes(raw)
    prior = json.loads((ROOT / "docs/fp005-s06-capability-preflight-results.json").read_bytes())
    primitives = prior["existingPrivatePrimitives"]
    assert len(primitives) == 19
    sources = {}
    callers = {
        "fp005_002": "fp005_resources.py", "fp005_003": "fp005_initial_administration.py",
        "fp005_004": "fp005_management_context.py", "fp005_005": "fp005_audit.py",
    }
    for p in primitives:
        path = p["source"]
        text = (ROOT / path).read_text()
        assert "CREATE FUNCTION " + p["function"] + "(" in text
        assert p["mode"] == "INVOKER" and p["owner"] == "eaag_s02_owner"
        assert "REVOKE ALL ON FUNCTION " + p["function"] in text
        key = next(k for k in callers if k in path)
        caller = "packages/persistence/src/eaag_persistence/" + callers[key]
        caller_text = (ROOT / caller).read_text()
        assert p["function"] in caller_text or (
            p["function"].endswith("fp005_context_lock")
            and 'f"SELECT {schema}.fp005_context_lock()"' in caller_text
        )
        sources[path] = sha(path)
        sources[caller] = sha(caller)
    cap_matrix = [
        {"id": f"CAP-{i:02}", "status": "NOT_EXECUTED_BLOCKED",
         "evidenceType": "No capability implementation; no simulated/live PASS claimed",
         "blocker": "Dedicated profile and independently verified approval-binding authority"}
        for i in range(1, 21)
    ]
    dump(CONTRACT, {
        "status": "H02_CONTRACT_BLOCKED_ADDITIONAL_OWNER_DECISION_REQUIRED",
        "decisions": "S06-AD-026 through S06-AD-038",
        "document": "docs/13-development/fp-005-s06-h02-coordinated-management-execution.md",
        "sourceInventory": sources, "privatePrimitives": primitives,
        "principalSource": "scripts/fp005_postgresql.py:360-382",
        "approvalPort": "packages/application/src/eaag_application/identity/ports.py:82-83",
        "operatorAdapter": (
            "packages/identity-adapters/src/eaag_identity_adapters/controlled.py:228-268"
        ),
        "feasibility": "No approved dedicated login profile or independent SQL approval proof",
        "requiredDecision": (
            "Source-only bounded management profile and authoritative approval-binding mechanism"
        ),
        "CAPMatrix": cap_matrix, "executionNegativeControls": "NOT_EXECUTED",
        "databaseDockerCredentialsMigrationActivationUsed": False,
    })
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               EAAG_FP004_RUN_POSTGRESQL="0")
    paths = [ROOT, ROOT / "scripts", ROOT / "apps/control-plane/src", ROOT / "tests/context",
             ROOT / "tests/policy", ROOT / "tests/unit", *sorted((ROOT / "packages").glob("*/src"))]
    env["PYTHONPATH"] = os.pathsep.join(map(str, paths))
    runs = []

    def run(label, args):
        result = subprocess.run(
            [sys.executable, "-B", *args], cwd=ROOT, env=env, capture_output=True,
            text=True, timeout=180, check=False,
        )
        runs.append({
            "label": label, "command": [sys.executable, "-B", *args], "cwd": str(ROOT),
            "exitCode": result.returncode, "stdout": result.stdout, "stderr": result.stderr,
        })
        print(label, result.returncode, result.stdout[-200:])

    test = ["-m", "pytest", "-p", "no:cacheprovider"]
    run("H02-source-preconditions-NOT-capability-execution", [
        *test, "tests/fp005/test_s06_h02_contract_preconditions.py", "-q",
    ])
    run("full-preservation-regression", [
        *test, "tests/fp005", "tests/parity/test_organization_workspace_contracts.py",
        "tests/context/test_context_resolution.py", "tests/context/test_context_migration.py",
        "tests/context/test_scope_aware_continuity.py", "tests/policy", "tests/fp004",
        "tests/audit", "tests/architecture", "-q",
    ])
    python_paths = sorted({
        e["path"] for e in before["proposedPublication"] if e["path"].endswith(".py")
    } | {p for p in NEW if p.endswith(".py")})
    run("ruff-all-candidate-python", ["-m", "ruff", "check", *python_paths])
    run("architecture", ["scripts/check_import_boundaries.py"])
    run("foundation", [
        "scripts/validate_foundation.py", "--require-jsonschema", "--require-openapi",
        "--output", FOUNDATION,
    ])
    run("pip-check", ["-m", "pip", "check"])
    stdout = next(r["stdout"] for r in runs if r["label"] == "full-preservation-regression")
    counts = {
        k: int(m.group(1)) if (m := re.search(r"(\d+) " + word, stdout)) else 0
        for k, word in (("PASS", "passed"), ("FAIL", "failed"), ("SKIP", "skipped"))
    }
    history = []
    if (ROOT / EVIDENCE).exists():
        old = json.loads((ROOT / EVIDENCE).read_bytes())
        history = old.get("previousExecutions", []) + [old["runs"]]
    dump(EVIDENCE, {
        "status": "FP005-S06-H02_BLOCKED_ADDITIONAL_OWNER_DECISION_REQUIRED",
        "S06Status": "FP005-S06_INCOMPLETE_COORDINATED_EXECUTION_AUTHORITY_REQUIRED",
        "startingInventorySha256": START, "snapshot": SNAPSHOT,
        "python": sys.version,
        "versions": {p: importlib.metadata.version(p) for p in (
            "pytest", "ruff", "SQLAlchemy", "psycopg", "psycopg-binary", "alembic",
        )},
        "runs": runs, "previousExecutions": history, "uniquePreservationCounts": counts,
        "collectionDelta": "853 baseline + 4 source contract tests = 857; target included",
        "skipReason": "19 existing FP004 live PostgreSQL opt-in tests; disabled",
        "contractEvidence": CONTRACT, "capabilityExecutionTestsPassed": False,
        "migrationImplemented": False, "runtimeImplemented": False,
        "formalAcceptance": {"PASS": 4, "BLOCKED": 51, "FAIL": 0, "NA": 0},
        "release": {"overall": "EAAG-FP-005_IN_PROGRESS", "GateA": "BLOCKED",
                    "Production": "DISABLED", "S07": "NOT_STARTED",
                    "S08": "NOT_STARTED", "FP006": "NOT_STARTED"},
        "databaseDockerCredentialsMigrationActivationUsed": False,
    })
    result = json.loads(raw)
    for e in result["proposedPublication"]:
        if e.get("sha256"):
            e["sha256"] = sha(e["path"])
    status = git("status", "--porcelain=v1", "-uall")
    statuses = {line[3:]: line[:2] for line in status.splitlines()}
    old_paths = {line[3:] for line in before["completeGitStatusPorcelainV1"].splitlines()}
    assert set(statuses) == old_paths | NEW
    for path in sorted(NEW):
        result["proposedPublication"].append({
            "path": path, "status": statuses[path], "scope": "Owner S06-H02 contract feasibility",
            "sha256": sha(path),
        })
    for e in result["authorizedChangeReconciliation"]:
        if e["path"] in CHANGED:
            e["currentWorkingSha256"] = sha(e["path"])
    result["completeGitStatusPorcelainV1"] = status
    result["s06H02Increment"] = {
        "status": "BLOCKED_ADDITIONAL_OWNER_DECISION_REQUIRED",
        "priorInventorySha256": START, "snapshot": SNAPSHOT, "newPaths": sorted(NEW),
        "changedExistingPaths": sorted(CHANGED), "reclassifiedProtectedPaths": [],
        "evidence": EVIDENCE,
    }
    for key in ("proposed", "new", "directBindings"):
        result["counts"][key] += len(NEW)
    dump(candidate, result)
    (ROOT / "docs/fp005-publication-candidate.sha256").write_text(
        sha(candidate) + "  fp005-publication-candidate.json\n", encoding="ascii",
    )
    print(json.dumps({"counts": result["counts"], "inventorySha256": sha(candidate)}))
    return 0 if all(r["exitCode"] == 0 for r in runs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
