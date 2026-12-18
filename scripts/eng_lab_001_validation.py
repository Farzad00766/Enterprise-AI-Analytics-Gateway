"""Append ENG governance/lab execution evidence and reconcile candidate bytes."""

import hashlib
import importlib.metadata
import json
import os
import re
import subprocess
import sys

from fp005_s05_h01_validation import ROOT, dump, git, sha

START = "09175d8a1d42608681eb674fbbcdb2ad64a96f39093db8b1f398b14db2517483"
SNAPSHOT = "docs/eng-lab-001-starting-candidate.json"
EVIDENCE = "docs/eng-lab-001-validation-results.json"
FOUNDATION = "docs/eng-lab-001-foundation-results.json"
NEW = {
    SNAPSHOT, EVIDENCE, FOUNDATION, "scripts/eng_lab_001_validation.py",
    "scripts/fp005_development_lab.py", "tests/eng_lab/test_fp005_lab_security.py",
    "infrastructure/database/development/fp005-lab.json",
    "docs/13-development/engineering-governance-evolution.md",
    "docs/13-development/postgresql-development-integration-lab.md",
    "docs/13-development/fp-005-s06-h02-authorized-resolution.md",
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
    for entry in before["protectedPreservationBindings"]:
        assert sha(entry["path"]) == (entry.get("workingSha256") or entry.get("sha256"))
    for entry in before["exclusions"]:
        assert sha(entry["path"]) == entry["sha256"]
    for entry in before["proposedPublication"]:
        if entry.get("sha256") and entry["path"] not in CHANGED:
            assert sha(entry["path"]) == entry["sha256"], entry["path"]
    if not (ROOT / SNAPSHOT).exists():
        (ROOT / SNAPSHOT).write_bytes(raw)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               EAAG_FP004_RUN_POSTGRESQL="0", EAAG_ENG_LAB_RUN="owned-fp005-s06")
    paths = [ROOT, ROOT / "scripts", ROOT / "apps/control-plane/src", ROOT / "tests/context",
             ROOT / "tests/policy", ROOT / "tests/unit", *sorted((ROOT / "packages").glob("*/src"))]
    env["PYTHONPATH"] = os.pathsep.join(map(str, paths))
    runs = []

    def run(label, args, expected=0):
        command = [sys.executable, "-B", *args]
        result = subprocess.run(
            command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=180, check=False,
        )
        runs.append({
            "label": label, "command": command, "cwd": str(ROOT),
            "exitCode": result.returncode, "expectedExitCode": expected,
            "stdout": result.stdout, "stderr": result.stderr,
        })
        print(label, result.returncode, result.stdout[-200:])

    run("actual-owned-lab-inspect", ["scripts/fp005_development_lab.py", "inspect"])
    run("actual-unchanged-historical-migration-failure", [
        "scripts/fp005_development_lab.py", "advance",
    ], expected=1)
    test = ["-m", "pytest", "-p", "no:cacheprovider"]
    run("actual-PostgreSQL-baseline-security", [*test, "tests/eng_lab", "-q"])
    run("offline-preservation-full", [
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
    # Explicitly owned lab only; never read retained target metadata/credentials.
    from fp005_development_lab import CONFIG, engine, verify_db, verify_docker
    from sqlalchemy import text

    verify_docker()
    admin = engine()
    try:
        with admin.connect() as c:
            verify_db(c)
            metadata = {
                "serverVersion": c.exec_driver_sql("SHOW server_version").scalar_one(),
                "clusterId": c.execute(text(
                    "SELECT system_identifier::text FROM pg_control_system()"
                )).scalar_one(),
                "revision": c.execute(text(
                    "SELECT version_num FROM s02_migrations.alembic_version"
                )).scalars().all(),
                "roles": [dict(row) for row in c.execute(text(
                    "SELECT rolname,rolcanlogin,rolsuper,rolbypassrls,rolinherit "
                    "FROM pg_roles WHERE rolname LIKE 'eaag_%' ORDER BY rolname"
                )).mappings()],
                "rlsTables": [dict(row) for row in c.execute(text(
                    "SELECT n.nspname AS schema,c.relname,c.relrowsecurity,c.relforcerowsecurity,"
                    "r.rolname AS owner FROM pg_class c "
                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "JOIN pg_roles r ON r.oid=c.relowner WHERE n.nspname IN "
                    "('identity','organization','governance','audit') AND c.relkind='r' "
                    "ORDER BY n.nspname,c.relname"
                )).mappings()],
            }
    finally:
        admin.dispose()
    history = []
    if (ROOT / EVIDENCE).exists():
        prior = json.loads((ROOT / EVIDENCE).read_bytes())
        history = prior.get("previousExecutions", []) + [prior["runs"]]

    def counts(label):
        stdout = next(r["stdout"] for r in runs if r["label"] == label)
        return {
            k: int(m.group(1)) if (m := re.search(r"(\d+) " + word, stdout)) else 0
            for k, word in (("PASS", "passed"), ("FAIL", "failed"), ("SKIP", "skipped"))
        }

    dump(EVIDENCE, {
        "governanceStatus": "ENG-GOV-001_NORMATIVE_POLICY_RECORDED",
        "labStatus": "ENG-LAB-001_CREATED_PARTIAL_BASELINE_BLOCKED_HISTORICAL_MIGRATION",
        "S06Status": "FP005-S06_INCOMPLETE_HISTORICAL_MIGRATION_CREATION_REPAIR_REQUIRED",
        "startingInventorySha256": START, "snapshot": SNAPSHOT,
        "ownerDecisions": "S06-AD-039 through S06-AD-045",
        "python": sys.version,
        "versions": {p: importlib.metadata.version(p) for p in (
            "pytest", "ruff", "SQLAlchemy", "psycopg", "psycopg-binary", "alembic",
        )},
        "runs": runs, "previousExecutions": history,
        "offlineCounts": counts("offline-preservation-full"),
        "liveCounts": counts("actual-PostgreSQL-baseline-security"),
        "offlineCollection": "857, unchanged; 19 existing opt-in historical PostgreSQL skips",
        "liveCollection": "14 new, separate from offline count",
        "liveNegativeControls": "8 original denial cases; historical migration rejection separate",
        "ownedLab": CONFIG, "actualDatabaseMetadata": metadata,
        "actualMigrationResult": {
            "success": "Empty DB through fp005_003, 17 revisions on FP005 lineage",
            "failed": "fp005_004 CREATE candidates ORDER BY workspace_id SQLSTATE 42703",
            "rollbackConfirmed": "Ledger remains fp005_003; fp005_004 objects absent",
            "historicalSourcesChanged": False, "latestBaselineComplete": False,
        },
        "intermediateFailures": [
            "Initial initialization failed psycopg raw %ROWTYPE placeholder parsing",
            "Global no_parameters attempt broke compiled SQL: SQLSTATE42601; removed",
            "Lab-scoped raw-driver percent escaping corrected without historical edits",
            "Historical fp005_004 actual SQLSTATE42703, independently repeated",
            "Initial Ruff E501/I001 formatting corrections; previous live target 12 PASS",
            "Diagnostic helper TypeError; static migration SQL appeared, no credentials",
        ],
        "CAP01Through20": "NOT_EXECUTED_INCOMPLETE_CAPABILITY",
        "approvalManagementRuntimeImplemented": False,
        "destructiveResetExecuted": False, "retainedTargetsAccessed": False,
        "productionActivated": False, "formalS07S08Started": False,
        "requiredDecision": "Narrow immutable fp005_004 new-install creation repair policy",
        "formalAcceptance": {"PASS": 4, "BLOCKED": 51, "FAIL": 0, "NA": 0},
        "release": {"overall": "EAAG-FP-005_IN_PROGRESS", "GateA": "BLOCKED",
                    "Production": "DISABLED", "S07": "NOT_STARTED",
                    "S08": "NOT_STARTED", "FP006": "NOT_STARTED"},
    })
    result = json.loads(raw)
    for entry in result["proposedPublication"]:
        if entry.get("sha256"):
            entry["sha256"] = sha(entry["path"])
    status = git("status", "--porcelain=v1", "-uall")
    statuses = {line[3:]: line[:2] for line in status.splitlines()}
    original = {line[3:] for line in before["completeGitStatusPorcelainV1"].splitlines()}
    assert set(statuses) == original | NEW
    for path in sorted(NEW):
        result["proposedPublication"].append({
            "path": path, "status": statuses[path],
            "scope": "Owner ENG-GOV-001 ENG-LAB-001 H02 execution checkpoint", "sha256": sha(path),
        })
    for entry in result["authorizedChangeReconciliation"]:
        if entry["path"] in CHANGED:
            entry["currentWorkingSha256"] = sha(entry["path"])
    result["completeGitStatusPorcelainV1"] = status
    result["engineeringLabIncrement"] = {
        "priorInventorySha256": START, "snapshot": SNAPSHOT, "newPaths": sorted(NEW),
        "changedExistingPaths": sorted(CHANGED), "reclassifiedProtectedPaths": [],
        "evidence": EVIDENCE, "historicalMigrationRepairRequired": True,
    }
    for key in ("proposed", "new", "directBindings"):
        result["counts"][key] += len(NEW)
    dump(candidate, result)
    (ROOT / "docs/fp005-publication-candidate.sha256").write_text(
        sha(candidate) + "  fp005-publication-candidate.json\n", encoding="ascii",
    )
    print(json.dumps({"counts": result["counts"], "inventorySha256": sha(candidate)}))
    return 0 if all(r["exitCode"] == r["expectedExitCode"] for r in runs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
