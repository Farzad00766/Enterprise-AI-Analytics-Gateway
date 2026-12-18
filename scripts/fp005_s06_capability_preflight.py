"""Static capability/guard preflight and preservation evidence; never runs SQL."""

import ast
import hashlib
import importlib.metadata
import json
import os
import re
import subprocess
import sys

from fp005_s05_h01_validation import ROOT, dump, git, sha

START = "5aaef345d6c2e9887a8d5db19621f35bd275579f57f298023dde160b1db5cb32"
SNAPSHOT = "docs/fp005-s06-capability-starting-candidate.json"
EVIDENCE = "docs/fp005-s06-capability-preflight-results.json"
FOUNDATION = "docs/fp005-s06-capability-preflight-foundation-results.json"
CHANGED = {
    "docs/13-development/fp-005-s06-audit-decisions.md",
    "docs/13-development/open-issues-and-validation.md",
}
NEW = {
    SNAPSHOT, EVIDENCE, FOUNDATION, "scripts/fp005_s06_capability_preflight.py",
    "docs/13-development/fp-005-s06-interoperability-owner-acceptance.md",
    "docs/13-development/fp-005-s06-capability-preflight.md",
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
    raw = (ROOT / SNAPSHOT).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == START
    before = json.loads(raw)
    for entry in before["protectedPreservationBindings"]:
        assert sha(entry["path"]) == (entry.get("workingSha256") or entry.get("sha256"))
    for entry in before["exclusions"]:
        assert sha(entry["path"]) == entry["sha256"]
    for entry in before["proposedPublication"]:
        if entry.get("sha256") and entry["path"] not in CHANGED:
            assert sha(entry["path"]) == entry["sha256"], entry["path"]
    directory = ROOT / "infrastructure/database/migrations/versions"
    sql_files = sorted(directory.glob("*.sql"))
    missing_definition = not any(re.search(
        r"CREATE\s+(?:OR\s+REPLACE\s+)?FUNCTION\s+organization\.fp005_management_allowed\s*\(",
        p.read_text(), re.IGNORECASE,
    ) for p in sql_files)
    assert missing_definition
    guard_path = "infrastructure/database/migrations/versions/s041_001_coordination.sql"
    guard = (ROOT / guard_path).read_text()
    body = guard.split("CREATE FUNCTION governance.coordinated_writer_guard()", 1)[1]
    body = body.split("END $$;", 1)[0]
    condition = re.search(
        r"IF \(managed OR actual_principal\) AND session_user NOT IN \(([^)]+)\)", body,
    )
    assert condition
    allowed_logins = re.findall(r"'([^']+)'", condition.group(1))
    assert "current_setting('transaction_isolation')<>'serializable'" in body
    assert "identity.principal_eligibility(NEW.principal_id)" in body
    target_path = "packages/persistence/src/eaag_persistence/fp005_target.py"
    target = ast.parse((ROOT / target_path).read_text())
    settings = {
        n.targets[0].id: ast.literal_eval(n.value)
        for n in target.body if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name) and n.targets[0].id in {"ROLE", "REVISION"}
    }
    assert settings == {"ROLE": "eaag_s03_identity", "REVISION": "fp005_001"}
    context = (ROOT / "packages/persistence/src/eaag_persistence/fp005_management_context.py")
    assert 'isolation != "read committed"' in context.read_text()
    # This models ONLY the two exact verified trigger predicates, not SQL execution.
    cases = []
    for login, isolation in (
        (settings["ROLE"], "read committed"),
        ("eaag_s041_coordination", "read committed"),
        ("eaag_s041_coordination", "serializable"),
    ):
        denied_writer = login not in allowed_logins  # Real subject, managed=False.
        denied_isolation = login == "eaag_s041_coordination" and isolation != "serializable"
        cases.append({
            "sessionUser": login, "actualPrincipal": True, "managed": False,
            "isolation": isolation, "coordinatedWriterPredicateRejects": denied_writer,
            "isolationPredicateRejects": denied_isolation,
        })
    assert cases[0]["coordinatedWriterPredicateRejects"] is True
    assert cases[1]["isolationPredicateRejects"] is True
    assert cases[2]["coordinatedWriterPredicateRejects"] is False
    lifecycle = guard.split("CREATE FUNCTION organization.managed_lifecycle_guard()", 1)[1]
    assert "managed lifecycle semantics unresolved" in lifecycle
    replacements = [
        p.name for p in sql_files if p.name != "s041_001_coordination.sql"
        and re.search(
            r"CREATE\s+(?:OR\s+REPLACE\s+)?FUNCTION\s+"
            r"(?:governance\.coordinated_writer_guard|organization\.managed_lifecycle_guard)",
            p.read_text(), re.IGNORECASE,
        )
    ]
    assert not replacements
    primitives = []
    for path in sorted(directory.glob("fp005_*.sql")):
        text = path.read_text()
        for match in re.finditer(
            r"CREATE FUNCTION ([\w.]+)\((.*?)\)\s*RETURNS.*?LANGUAGE\s+\w+\s+"
            r"(?:STABLE\s+|VOLATILE\s+)?SECURITY (INVOKER|DEFINER)",
            text, re.DOTALL,
        ):
            name, arguments, mode = match.groups()
            owner = re.search(
                r"ALTER FUNCTION " + re.escape(name) + r"\(.*?\)\s+OWNER TO (\w+)",
                text, re.DOTALL,
            )
            primitives.append({
                "function": name, "argumentDeclarations": " ".join(arguments.split()),
                "mode": mode, "owner": owner.group(1) if owner else "not matched",
                "source": path.relative_to(ROOT).as_posix(),
                "classification": "existing private primitive, NOT operational authorization",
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

    run("preservation-full-regression-NOT-capability-completion", [
        "-m", "pytest", "-p", "no:cacheprovider", "tests/fp005",
        "tests/parity/test_organization_workspace_contracts.py",
        "tests/context/test_context_resolution.py", "tests/context/test_context_migration.py",
        "tests/context/test_scope_aware_continuity.py", "tests/policy", "tests/fp004",
        "tests/audit", "tests/architecture", "-q",
    ])
    run("ruff-preflight", ["-m", "ruff", "check", "scripts/fp005_s06_capability_preflight.py"])
    run("architecture", ["scripts/check_import_boundaries.py"])
    run("foundation", [
        "scripts/validate_foundation.py", "--require-jsonschema", "--require-openapi",
        "--output", FOUNDATION,
    ])
    run("pip-check", ["-m", "pip", "check"])
    history = []
    if (ROOT / EVIDENCE).exists():
        prior = json.loads((ROOT / EVIDENCE).read_bytes())
        history = prior.get("previousExecutions", []) + [prior["runs"]]
    dump(EVIDENCE, {
        "status": "FP005-S06_BLOCKED_COORDINATED_WRITER_CONTRACT",
        "startingInventorySha256": START, "snapshot": SNAPSHOT,
        "interopAcceptance": "S06-INTEROP-OWNER-ACCEPT-001",
        "decisions": "S06-AD-011 through S06-AD-025",
        "python": sys.version,
        "versions": {p: importlib.metadata.version(p) for p in (
            "pytest", "ruff", "SQLAlchemy", "psycopg", "psycopg-binary", "alembic",
        )},
        "missingCapabilityDefinitionConfirmed": missing_definition,
        "existingVerifier": settings, "existingPrivatePrimitives": primitives,
        "guardSource": guard_path, "guardSourceSha256": sha(guard_path),
        "allowedSessionUsersParsedFromSource": allowed_logins,
        "predicateModelCases": cases, "laterGuardReplacements": replacements,
        "evidenceCategory": "static source plus exact predicate model, NOT PostgreSQL execution",
        "CAP01Through20Executed": False, "newCapabilitySourceImplemented": False,
        "newRevisionImplemented": False, "sourceGraphChanged": False,
        "runtimeCompositionImplemented": False, "runs": runs, "previousExecutions": history,
        "report": "docs/13-development/fp-005-s06-capability-preflight.md",
        "requiredDecision": "Bounded real-subject SEC01/managed-lifecycle guard security contract",
        "formalAcceptance": {"PASS": 4, "BLOCKED": 51, "FAIL": 0, "NA": 0},
        "release": {"overall": "EAAG-FP-005_IN_PROGRESS", "GateA": "BLOCKED",
                    "Production": "DISABLED", "S07": "NOT_STARTED",
                    "S08": "NOT_STARTED", "FP006": "NOT_STARTED"},
        "databaseDockerCredentialsMigrationActivationUsed": False,
    })
    result = json.loads(raw)
    for entry in result["proposedPublication"]:
        if entry.get("sha256"):
            entry["sha256"] = sha(entry["path"])
    status = git("status", "--porcelain=v1", "-uall")
    statuses = {line[3:]: line[:2] for line in status.splitlines()}
    old_paths = {line[3:] for line in before["completeGitStatusPorcelainV1"].splitlines()}
    assert set(statuses) == old_paths | NEW
    for path in sorted(NEW):
        result["proposedPublication"].append({
            "path": path, "status": statuses[path], "scope": "Owner S06 capability preflight",
            "sha256": sha(path),
        })
    for entry in result["authorizedChangeReconciliation"]:
        if entry["path"] in CHANGED:
            entry["currentWorkingSha256"] = sha(entry["path"])
    result["completeGitStatusPorcelainV1"] = status
    result["s06CapabilityPreflightIncrement"] = {
        "status": "BLOCKED_COORDINATED_WRITER_CONTRACT", "priorInventorySha256": START,
        "snapshot": SNAPSHOT, "newPaths": sorted(NEW), "changedExistingPaths": sorted(CHANGED),
        "reclassifiedProtectedPaths": [], "evidence": EVIDENCE,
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
