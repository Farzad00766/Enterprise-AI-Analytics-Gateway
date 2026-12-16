"""Generate secret-free FP-004 candidate inventory and retained build/log evidence.

Read-only Git, no services, network, private configuration or protected execution.
Only known FP-004 publication paths and public historical evidence are hashed.
"""

import gzip
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEAD = "099b56a421fb09cc192366299a02b187d0eac159"
TREE = "4219a140278078bc6d36c95256f84f5056296598"
INVENTORY = "docs/fp004-publication-candidate.json"
DETACHED = "docs/fp004-publication-candidate.sha256"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    (ROOT / path).write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def proposed(path):
    exact = {
        ".gitignore", "AGENTS.md", "README.md", "apps/control-plane/README.md",
        "apps/control-plane/src/eaag_control_plane/__main__.py",
        "apps/control-plane/src/eaag_control_plane/http.py",
        "apps/control-plane/src/eaag_control_plane/identity_runtime.py",
        "apps/control-plane/src/eaag_control_plane/identity_profiles.py",
        "apps/web-console/README.md", "apps/web-console/index.html",
        "apps/web-console/dev/health-boundary.ts",
        "apps/web-console/dev/identity-boundary.test.ts",
        "apps/web-console/vite.config.ts", "apps/web-console/src/App.tsx",
        "apps/web-console/src/index.css", "apps/web-console/src/app/AppShell.tsx",
        "apps/web-console/src/app/Sidebar.tsx",
        "apps/web-console/src/app/PresentationControls.tsx",
        "apps/web-console/src/app/brand.test.tsx",
        "apps/web-console/src/app/locales/en.ts", "apps/web-console/src/app/locales/fa.ts",
        "apps/web-console/src/features/design-system/ComponentPreview.tsx",
        "apps/web-console/src/features/design-system/ComponentStudio.tsx",
        "apps/web-console/src/features/design-system/studio-i18n.ts",
        "packages/shared-ui/README.md", "packages/shared-ui/src/index.ts",
        "packages/shared-ui/src/brand.ts", "packages/shared-ui/src/components/brand.tsx",
        "packages/contracts/openapi/controlled-identity.yaml",
        "packages/identity-adapters/src/eaag_identity_adapters/controlled.py",
        "packages/application/src/eaag_application/identity/ports.py",
        "packages/application/src/eaag_application/identity/service.py",
        "packages/persistence/src/eaag_persistence/fp004_target.py",
        "packages/persistence/src/eaag_persistence/fp004_identity.py",
        "packages/persistence/src/eaag_persistence/fp004_configuration.py",
        "packages/persistence/src/eaag_persistence/identity.py",
        "scripts/fp004_postgresql.py", "scripts/validate_fp004_persistent.py",
        "scripts/run_fp004_controlled_process.py",
        "scripts/finalize_fp004_resume.py",
        "scripts/close_fp004_evidence.py",
        "tooling/requirements-fp004-postgresql.lock",
        "infrastructure/database/migrations/versions/fp004_001_platform_identity_audit.py",
        "infrastructure/database/migrations/versions/fp004_001_platform_identity_audit.sql",
        "infrastructure/database/migrations/versions/fp004_002_platform_outbox_integrity.py",
        "infrastructure/database/migrations/versions/fp004_002_platform_outbox_integrity.sql",
        "packages/policy-engine/src/eaag_policy_engine/reference.py",
        "packages/policy-engine/src/eaag_policy_engine/identity_self.py",
        "scripts/check_import_boundaries.py", "scripts/fp004-runtime.ps1",
        "scripts/run_fp004_browser_fixture.py", "scripts/validate_fp004.ps1",
        "scripts/fp004_collect_evidence.py", "tooling/requirements-fp004-identity.lock",
        "scripts/fp004-postgresql-owner-validation.ps1",
        "docs/01-product/first-release-product-definition.md",
        "docs/03-architecture/architecture-overview.md",
        "docs/07-api/authentication-api.md", "docs/09-frontend/design-system.md",
        "docs/09-frontend/frontend-architecture.md",
        "docs/13-development/feature-package-backlog.md",
        "docs/13-development/open-issues-and-validation.md",
        "docs/13-development/product-delivery-roadmap.md",
        "docs/13-development/product-roadmap-decisions.md",
        "docs/13-development/technical-spike-register.md",
    }
    return path in exact or path.startswith((
        "apps/web-console/src/features/identity/",
        "apps/web-console/screenshots/fp004/", "tests/fp004/",
        "docs/13-development/fp-004-", "docs/fp004-",
    ))


def main():
    if (
        git("branch", "--show-current").decode().strip() != "main"
        or git("rev-parse", "HEAD").decode().strip() != HEAD
        or git("rev-parse", "HEAD^{tree}").decode().strip() != TREE
    ):
        raise SystemExit("Baseline mismatch; evidence generation stopped")

    logs = ROOT / ".tools/fp004-validation"
    results = json.loads((ROOT / "docs/fp004-validation-results.json").read_text("utf-8-sig"))
    for entry in results:
        log = logs / (entry["check"] + ".txt")
        # Refresh only after observing actual successful retained output.
        if entry["check"] == "identity-backend":
            text = log.read_text("utf-8-sig")
            if "Ran 28 tests" not in text or "\nOK" not in text:
                raise SystemExit("Retained 28-test evidence missing")
            entry.update(tests=28, scope="prior controlled Memory/security run",
                         logSha256=digest(log.read_bytes()),
                         evidence="retained; not rerun by collector")
        if entry["check"].startswith("npm-"):
            entry["evidence"] = "retained unchanged-frontend evidence; not rerun for D01"
    save("docs/fp004-validation-results.json", results)
    checks = [
        ("d01-backend",
         ".venv-fp002/Scripts/python.exe -B -m unittest discover "
         "-s tests/fp004 -p test_*.py -v", "Ran 38 tests"),
        ("d01-quality-retry",
         ".venv-validation/Scripts/python.exe -B -m ruff check "
         "apps/control-plane/src/eaag_control_plane/identity_profiles.py "
         "apps/control-plane/src/eaag_control_plane/identity_runtime.py "
         "tests/fp004 scripts/fp004_collect_evidence.py",
         "All checks passed!"),
        ("d01-architecture",
         ".venv-validation/Scripts/python.exe -B scripts/check_import_boundaries.py",
         '"violations": []'),
    ]
    executed = []
    for name, command, expected in checks:
        log = logs / f"{name}.txt"
        if expected not in log.read_text("utf-8-sig"):
            raise SystemExit(f"Successful evidence missing: {name}")
        executed.append({
            "check": name, "command": command, "exitCode": 0,
            "scope": "offline / controlled Memory only",
            "logSha256": digest(log.read_bytes()),
        })
    foundation = json.loads((ROOT / "docs/fp004-foundation-results.json").read_text("utf-8-sig"))
    if not foundation["passed"]:
        raise SystemExit("Foundation did not pass")
    executed.append({
        "check": "d01-foundation", "exitCode": 0,
        "command": ".venv-validation/Scripts/python.exe -B scripts/validate_foundation.py "
                   "--require-jsonschema --require-openapi "
                   "--output docs/fp004-foundation-results.json",
        "scope": "documentation and draft contracts only",
        "logSha256": digest((logs / "d01-foundation.txt").read_bytes()),
    })
    save("docs/fp004-d01-validation-results.json", {
        "status": "EAAG-FP-004_BLOCKED",
        "scope": "historical D01 checkpoint; see integrated results for subsequent remediation",
        "executed": executed, "backendTests": 38,
        "retainedMemoryBackendTests": 28, "retainedFrontendTests": 138,
        "retainedFrontendSuites": 11, "frontendRerunForD01": False,
        "initialQualityFailure": {
            "exitCode": 1, "errors": 8, "kind": "E501",
            "logSha256": digest((logs / "d01-quality.txt").read_bytes()),
            "disposition": "line length corrected; targeted retry passed",
        },
        "foundationReportPassed": foundation["passed"],
        "foundationSha256": digest((ROOT / "docs/fp004-foundation-results.json").read_bytes()),
        "notExecuted": [
            "PostgreSQL connection/composition/parity", "persistent contracts",
            "protected fixture/migration/Docker", "restart/durability",
            "protected Owner preflight", "browser/visual checks",
        ],
        "implementationGaps": [
            "canonical platform Audit capability/same-connection transaction",
            "dedicated target verifier", "persistent authoritative current read",
            "throttle and initial-platform-subject lifecycle parity",
            "working PostgreSQL composition and protected execution harness",
        ],
    })
    integrated = logs / "integrated-memory-02.txt"
    if integrated.exists():
        if "Ran 50 tests" not in integrated.read_text("utf-8-sig"):
            raise SystemExit("Integrated 50-test evidence missing")
        observed = [
            ("integrated-memory-02", 50, "Memory/service/ASGI/profile; verifier doubles",
             ".venv-fp002/Scripts/python.exe -B -m unittest discover "
             "-s tests/fp004 -p test_*.py -v", "\nOK"),
            ("integrated-runtime-unit", 13, "FP002 runtime unit",
             ".venv-fp002/Scripts/python.exe -B -m unittest discover "
             "-s tests/unit -p test_application_runtime.py -v", "\nOK"),
            ("integrated-runtime-http", 6, "FP002 real loopback HTTP",
             ".venv-fp002/Scripts/python.exe -B -m unittest discover "
             "-s tests/integration/runtime -p test_runtime_http.py -v", "\nOK"),
            ("integrated-quality-02", None, "touched Python Ruff",
             "ruff check touched Identity/Policy/target/host/tests/evidence sources",
             "All checks passed!"),
            ("integrated-architecture", None, "107 modules",
             ".venv-validation/Scripts/python.exe -B scripts/check_import_boundaries.py",
             '"violations": []'),
        ]
        actual = []
        for name, count, scope, command, expected in observed:
            log = logs / f"{name}.txt"
            if expected not in log.read_text("utf-8-sig"):
                raise SystemExit(f"Integrated success missing: {name}")
            actual.append({
                "check": name, "tests": count, "scope": scope, "command": command,
                "exitCode": 0, "logSha256": digest(log.read_bytes()),
            })
        save("docs/fp004-integrated-validation-results.json", {
            "status": "EAAG-FP-004_BLOCKED", "actual": actual,
            "nonDuplicatedTestCount": 69,
            "historicalFrontendReused": {"tests": 138, "suites": 11, "rerun": False},
            "failedThenRecovered": {
                "check": "integrated-quality-01", "exitCode": 1, "errors": 1,
                "reason": "E501; formatting corrected",
                "logSha256": digest((logs / "integrated-quality-01.txt").read_bytes()),
            },
            "foundation": {
                "passed": foundation["passed"],
                "reportSha256": digest(
                    (ROOT / "docs/fp004-foundation-results.json").read_bytes()
                ),
            },
            "blockers": ["Docker Engine unavailable", "B01/B02 not implemented",
                         "persistent composition/harness incomplete"],
        })
        save("docs/fp004-protected-validation-results.json", {
            "status": "BLOCKED_AT_DOCKER_METADATA_PREFLIGHT",
            "executed": {
                "commands": [
                    "docker ps -a --format '{{.ID}} {{.Names}} {{.Image}} {{.Status}}'",
                    "docker volume ls --format '{{.Name}}'",
                    "docker image ls --format '{{.Repository}}:{{.Tag}} {{.ID}}'",
                ],
                "exitCode": 1,
                "error": "Docker Desktop Linux Engine named pipe unavailable",
            },
            "targetCreated": False, "databaseConnections": 0,
            "migrationsExecuted": False, "postgresqlTestsExecuted": 0,
            "applicationRestartExecuted": False, "containerRestartExecuted": False,
            "historicalTargetsAccessed": False, "volumesDeleted": False,
            "note": "No container/volume ownership could be verified; no further protected effects",
        })
        entry = {
            "check": "integrated-backend", "exitCode": 0, "tests": 50,
            "scope": "Memory/security/ASGI plus verifier doubles; no PostgreSQL",
            "logSha256": digest(integrated.read_bytes()),
        }
        results = [r for r in results if r["check"] != "integrated-backend"] + [entry]
        save("docs/fp004-validation-results.json", results)

    artifacts = []
    for path in sorted((ROOT / "apps/web-console/dist/assets").glob("*.js")):
        raw = path.read_bytes()
        artifacts.append({
            "path": path.relative_to(ROOT).as_posix(), "bytes": len(raw),
            "gzipBytes": len(gzip.compress(raw, compresslevel=9, mtime=0)),
            "sha256": digest(raw),
        })
    save("docs/fp004-bundle-evidence.json", {
        "scope": "retained product build; no frontend rebuild for D01",
        "method": "decimal kB=bytes/1000; gzip level 9, mtime 0, each JS independently",
        "artifacts": artifacts, "totalBytes": sum(a["bytes"] for a in artifacts),
        "totalGzipBytes": sum(a["gzipBytes"] for a in artifacts),
        "note": "sum of artifacts is not initial route transfer or browser performance",
        "motionAttribution": (
            "measure/drag-measure/layout-fetched named chunks; shared src is mixed; "
            "no precise exclusive Motion byte attribution"
        ),
        "priorReportedMainKB": 628, "fp003ReportedMainKB": 494.28,
    })

    tracked = git("ls-files", "-z").decode().split("\0")
    protected_paths = []
    for path in filter(None, tracked):
        historical = (
            path.startswith("infrastructure/database/migrations/")
            or path.startswith("resources/images/")
            or (path.startswith("docs/") and any(x in path for x in (
                "fp-001", "fp-002", "fp-003", "slice-", "validation-results",
                "initialization-report",
            )))
            or (path.startswith("packages/shared-ui/") and any(
                x in path.lower() for x in ("license", "notice", "upstream", "vendor")
            ))
        )
        if historical:
            protected_paths.append(path)
    # Batch object reads avoid one Windows Git subprocess per historical file.
    batch = subprocess.check_output(
        ["git", "cat-file", "--batch"], cwd=ROOT,
        input="".join(f"HEAD:{path}\n" for path in protected_paths).encode(),
    )
    changed = set(git(
        "-c", "core.safecrlf=false", "diff", "--name-only", "-z", "HEAD"
    ).decode().split("\0"))
    protected = []
    offset = 0
    for path in protected_paths:
        end = batch.index(b"\n", offset)
        header = batch[offset:end].split()
        size = int(header[2])
        baseline = batch[end + 1:end + 1 + size]
        offset = end + 2 + size
        protected.append({
            "path": path, "baselineSha256": digest(baseline),
            "baselineGitBlob": header[0].decode(),
            "workingSha256": digest((ROOT / path).read_bytes()),
            "gitCanonicalUnchanged": path not in changed,
        })
    if any(not entry["gitCanonicalUnchanged"] for entry in protected):
        raise SystemExit("Protected tracked preservation mismatch: " + ", ".join(
            e["path"] for e in protected if not e["gitCanonicalUnchanged"]
        ))
    initial = logs / "integrated-initial-inventory.json"
    if initial.exists():
        before = json.loads(initial.read_text("utf-8"))
        for entry in (
            before["protectedPreservationBindings"] + before["explicitWorkingTreeExclusions"]
            + [e for e in before["proposedPublication"] if e["path"].startswith((
                "apps/web-console/", "packages/shared-ui/",
            ))]
        ):
            expected = entry.get("workingSha256") or entry.get("sha256")
            if expected and digest((ROOT / entry["path"]).read_bytes()) != expected:
                raise SystemExit("Initial preserved bytes changed: " + entry["path"])

    # Ensure output paths appear in the complete status, without self-referential hashing.
    for path in (INVENTORY, DETACHED):
        if not (ROOT / path).exists():
            (ROOT / path).write_text("", encoding="utf-8")
    status = git("status", "--porcelain=v1", "-uall", "-z").decode()
    changes, excluded = [], []
    for item in filter(None, status.split("\0")):
        code, path = item[:2], item[3:]
        record = {"status": code, "path": path}
        if path not in {INVENTORY, DETACHED}:
            record["sha256"] = digest((ROOT / path).read_bytes()) if proposed(path) else None
        if proposed(path):
            changes.append(record)
        else:
            # Known excluded artifacts only; never inspect unknown private files.
            known = path == "docs/slice-07-2-final-publication-review.json" or (
                path.startswith("apps/web-console/screenshots/") and "/fp004/" not in path
            )
            if known and (ROOT / path).is_file():
                record["sha256"] = digest((ROOT / path).read_bytes())
            record["reason"] = "local artifact outside explicit FP004 publication allowlist"
            excluded.append(record)
    save(INVENTORY, {
        "status": "PROVISIONAL_BLOCKED_NOT_PUBLICATION_AUTHORITY",
        "branch": "main", "baselineHead": HEAD, "baselineTree": TREE,
        "completeGitStatusPorcelainV1": git("status", "--porcelain=v1", "-uall").decode(),
        "proposedPublication": changes, "explicitWorkingTreeExclusions": excluded,
        "protectedPreservationBindings": protected,
        "exclusionPolicy": [".tools", "virtual environments", "node_modules", "dist",
                            "studio-dist", "private config", "credentials", "database data",
                            "temporary logs", "unrelated screenshots",
                            "historical review artifact"],
        "selfBinding": (
            "inventory and detached file cannot hash themselves; "
            "detached SHA256 binds this exact JSON"
        ),
        "excludedBindingLimitation": (
            "current capture only; not proof against an unavailable "
            "earlier untracked-file snapshot"
        ),
        "protectedPostgresql": "not executed; material source implementation blockers remain",
    })
    (ROOT / DETACHED).write_text(
        f"{digest((ROOT / INVENTORY).read_bytes())}  fp004-publication-candidate.json\n",
        encoding="utf-8",
    )
    print(json.dumps({"proposed": len(changes), "excluded": len(excluded),
                      "protected": len(protected),
                      "inventorySha256": digest((ROOT / INVENTORY).read_bytes())}))


if __name__ == "__main__":
    main()
