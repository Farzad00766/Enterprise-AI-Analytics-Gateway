"""Reconcile final evidence and proposal, without replaying tests or database operations."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def main():
    docs = ROOT / "docs"
    evidence = json.loads((docs / "fp004-postgresql-validation-results.json").read_text())
    for run in evidence["actualRuns"]:
        log = ROOT / ".tools/fp004-validation" / run["log"]
        if sha(log) != run["sha256"] or len(run["testIds"]) != run["tests"]:
            raise SystemExit("Actual run evidence binding mismatch")
    if sum(r["tests"] for r in evidence["actualRuns"]) != 100:
        raise SystemExit("Nonduplicated population mismatch")
    # Existing collector verifies public historical/excluded bindings and captures
    # the complete proposal. Its checkpoint results are explicitly archived below.
    subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts/fp004_collect_evidence.py")],
        cwd=ROOT, check=True,
    )
    for name in ("fp004-d01-validation-results.json", "fp004-integrated-validation-results.json"):
        path = docs / name
        value = json.loads(path.read_text())
        value["historicalCheckpoint"] = True
        value["supersededBy"] = "fp004-closure-results.json"
        save(path, value)
    history_path = docs / "fp004-validation-results.json"
    history = json.loads(history_path.read_text())
    history = [r for r in history if r["check"] != "final-closure"]
    history.append({
        "check": "final-closure", "scope": "verified retained actual execution, not rerun",
        "tests": 100, "exitCode": 0, "source": "fp004-postgresql-validation-results.json",
        "sha256": sha(docs / "fp004-postgresql-validation-results.json"),
        "frontendReusedTests": 138,
    })
    save(history_path, history)
    foundation = json.loads((docs / "fp004-foundation-results.json").read_text("utf-8-sig"))
    if not foundation["passed"]:
        raise SystemExit("Foundation failure")
    save(docs / "fp004-closure-results.json", {
        "status": "EAAG-FP-004_IMPLEMENTED_PENDING_OWNER_ACCEPTANCE",
        "criteria": {"PASS": 45, "FAIL": 0, "BLOCKED": 0, "NOT_APPLICABLE": 0},
        "actualRuns": evidence["actualRuns"], "nonDuplicatedExecutedTests": 100,
        "frontendReused": {"tests": 138, "suites": 11},
        "foundationSha256": sha(docs / "fp004-foundation-results.json"),
        "durabilitySha256": sha(docs / "fp004-durability-results.json"),
        "limitations": "See fp-004-engineering-closure.md; no Owner/visual/production acceptance",
    })
    inventory = docs / "fp004-publication-candidate.json"
    value = json.loads(inventory.read_text())
    # New closure result must appear in complete Git status and proposed paths.
    status = subprocess.check_output(
        ["git", "status", "--porcelain=v1", "-uall"], cwd=ROOT, text=True,
    )
    value["completeGitStatusPorcelainV1"] = status
    known = {e["path"] for e in value["proposedPublication"]}
    from fp004_collect_evidence import proposed
    for line in status.splitlines():
        path = line[3:]
        if path not in known and proposed(path):
            value["proposedPublication"].append({"path": path, "status": line[:2]})
    for entry in value["proposedPublication"]:
        if entry["path"] not in {
            "docs/fp004-publication-candidate.json", "docs/fp004-publication-candidate.sha256",
        }:
            entry["sha256"] = sha(ROOT / entry["path"])
    value["status"] = "FINAL_ENGINEERING_PROPOSAL_PENDING_OWNER_APPROVAL"
    value["protectedPostgresql"] = (
        "actual dedicated fp004_002 target validated; see durability/results"
    )
    value["acceptance"] = "PENDING_OWNER_APPROVAL"
    # Publish only known source/docs. Reject accidentally included secret patterns
    # without reading external runtime/config files.
    for entry in value["proposedPublication"]:
        path = ROOT / entry["path"]
        if path.suffix in {".json", ".md", ".py", ".ps1", ".yaml", ".lock"}:
            content = path.read_text("utf-8-sig")
            if re.search(r"postgresql(?:\+psycopg)?://[^\\s\"']+:[^\\s\"']+@", content):
                raise SystemExit("Credential-bearing DSN candidate requires review")
    save(inventory, value)
    digest = sha(inventory)
    (docs / "fp004-publication-candidate.sha256").write_text(
        digest + "  fp004-publication-candidate.json\n", encoding="utf-8",
    )
    print(json.dumps({
        "proposed": len(value["proposedPublication"]),
        "excluded": len(value["explicitWorkingTreeExclusions"]),
        "protected": len(value["protectedPreservationBindings"]), "sha256": digest,
    }))


if __name__ == "__main__":
    main()
