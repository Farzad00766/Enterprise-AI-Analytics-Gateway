"""Publish offline-only Slice 07.2.3 validation evidence."""

import argparse
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_lease_evidence import decode_json, publish_json, reserve
from run_slice071_handoff import TAG
from run_slice0721_offline import ROOT, digest, run_foundation, run_offline, run_quality
from run_slice0722_offline import verify_inputs as verify_0722

PRECHANGE = ROOT / "docs/slice-07-2-3-prechange.json"
PRECHANGE_SHA = "949c1f12179eea6b988470aafd1fe393d9f1207d060ebd2ad8080c50f77d24be"
SLICE = "07-2-3"
CHANGED = {
    "scripts/slice072_catalog.py",
    "pyproject.toml",
    "scripts/run_slice0721_offline.py",
    "scripts/run_slice072_handoff.py",
    "scripts/slice051_diagnostics.py",
    "tests/integration/secrets/test_secret_attribution_postgresql.py",
    "tests/integration/audit/test_audit_integrity_postgresql.py",
}


def verify_inputs():
    if digest(PRECHANGE) != PRECHANGE_SHA:
        raise ValueError("unapproved-prechange-evidence")
    baseline = decode_json(PRECHANGE.read_bytes())
    _, sources = verify_0722()
    for path, fingerprint in baseline["worktreeBindings"].items():
        if path not in CHANGED and digest(ROOT / path) != fingerprint:
            raise ValueError("immediate-baseline-drift")
    return baseline, sources


def validate(stage, tag, scratch, companion):
    baseline, sources = verify_inputs()
    if stage == "offline":
        result = run_offline(baseline, scratch, companion)
        if result["postgresqlIds"] != baseline["postgresqlIds"]:
            raise ValueError("postgresql-identifier-drift")
    elif stage == "quality":
        result = run_quality(
            [
                p
                for p, sha in sources.items()
                if p.endswith(".py") and baseline["worktreeBindings"].get(p) != sha
            ]
        )
    else:
        result = run_foundation(scratch, companion)
    if verify_inputs()[1] != sources:
        raise ValueError("validation-source-drift")
    return {**result, "sources": sources, "stage": stage, "tag": tag}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("offline", "quality", "foundation"), required=True)
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    if TAG.fullmatch(args.tag) is None:
        parser.error("Choose a fresh canonical tag")
    output = ROOT / f"docs/slice-{SLICE}-{args.stage}-{args.tag}.json"
    companion = output.with_name(output.stem + "-companion.json")
    with reserve(output, companion), TemporaryDirectory(dir=ROOT / "docs") as folder:
        report = {
            "stage": args.stage,
            "tag": args.tag,
            "passed": False,
            "command": ["python", "-B", "scripts/run_slice0723_offline.py", *sys.argv[1:]],
            "prechangeSha256": PRECHANGE_SHA,
            "postgresqlTestsExecuted": False,
            "migrationExecuted": False,
            "productionExecuted": False,
        }
        try:
            report.update(validate(args.stage, args.tag, Path(folder), companion))
        except Exception as error:
            report.update(passed=False, failureCategory=type(error).__name__)
        if companion.is_file():
            report["companionSha256"] = digest(companion)
        report["exitCode"] = int(not report["passed"])
        publish_json(output, report)
    print(f"{output.relative_to(ROOT).as_posix()} exit={report['exitCode']}")
    return report["exitCode"]


if __name__ == "__main__":
    sys.exit(main())
