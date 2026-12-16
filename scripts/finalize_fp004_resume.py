"""Publish sanitized actual resume evidence; never read external credential material."""

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / ".tools/fp004-validation"


def save(name, value):
    (ROOT / "docs" / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def main():
    actual = []
    for file, count in (
        ("resume-final-tests-03.txt", 81), ("resume-runtime-unit.txt", 13),
        ("resume-runtime-http.txt", 6),
    ):
        raw = (LOGS / file).read_bytes()
        text = raw.decode("utf-8-sig")
        if f"Ran {count} tests" not in text or "\nOK" not in text:
            raise SystemExit("Successful actual test log missing")
        ids = re.findall(r"^(test_\S+ \([^)]+\)) \.\.\.", text, re.M)
        if len(ids) != count:
            raise SystemExit("Exact test ID population mismatch")
        actual.append({
            "log": file, "tests": count, "exitCode": 0, "testIds": ids,
            "sha256": hashlib.sha256(raw).hexdigest(),
        })
    stages = [
        json.loads(p.read_text("utf-8")) for p in sorted(LOGS.glob("protected-*.json"))
    ]
    durability = json.loads(sorted(LOGS.glob("http-durability-*.json"))[-1].read_text("utf-8"))
    if not durability["passed"]:
        raise SystemExit("Actual durability failed")
    save("fp004-postgresql-validation-results.json", {
        "scope": "actual dedicated target; testIds distinguish SQL/Memory/probes",
        "actualRuns": actual, "nonDuplicatedTests": 100,
        "frontend": {"tests": 138, "suites": 11, "reused": True},
        "stageHistory": stages,
    })
    save("fp004-durability-results.json", durability)
    save("fp004-security-parity-results.json", {
        "scope": "shared Memory/PostgreSQL contract scenarios plus real HTTP",
        "passed": True, "actualRun": actual[0],
        "httpChecks": durability["checks"],
        "limitations": [
            "controlled only; no production readiness",
            "libpq 16.4 bundled dependency advisory limitation documented",
            "no new browser/visual review",
        ],
    })
    save("fp004-protected-validation-results.json", {
        "actualStageHistory": stages, "actualDurability": durability,
        "historicalTargetsAccessed": False, "volumeDestroyed": False,
        "finalTargetRevision": "fp004_002",
    })
    save("fp004-resume-validation-results.json", {
        "actualTests": actual, "durabilityPassed": True,
        "scope": "actual implementation and protected execution; acceptance reconciliation pending",
        "notClaimed": ["Owner acceptance", "visual approval", "production", "Gate A closure"],
    })
    print("Sanitized actual execution evidence published; no credentials read.")


if __name__ == "__main__":
    main()
