"""Publish offline-only Slice 07.2.5 recovery acceptance validation evidence."""

import argparse
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_lease_evidence import decode_json, publish_json, reserve
from run_slice071_handoff import TAG
from run_slice0721_offline import ROOT, digest, run_foundation, run_offline, run_quality
from run_slice0723_offline import verify_inputs

SLICE = "07-2-5"
CANDIDATE01_OFFLINE = ROOT / "docs/slice-07-2-5-offline-candidate01.json"
CANDIDATE01_SHA = "54c7f16d83547a41a8a0332f63d5bfc06859d20ef67f8888e871fc672f6963b2"


def approved_population():
    data = CANDIDATE01_OFFLINE.read_bytes()
    if sha256(data).hexdigest() != CANDIDATE01_SHA:
        raise ValueError("candidate01-population-evidence-drift")
    report = decode_json(data)
    return {key: report[key] for key in ("offlineIds", "postgresqlIds")}


def validate(stage, tag, scratch, companion):
    baseline, sources = verify_inputs()
    if stage == "offline":
        population = approved_population()
        result = run_offline(population, scratch, companion)
        if result["postgresqlIds"] != population["postgresqlIds"]:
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
            "command": ["python", "-B", "scripts/run_slice0725_offline.py", *sys.argv[1:]],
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
