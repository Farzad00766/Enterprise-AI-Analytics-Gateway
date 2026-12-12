"""Publish offline-only Slice 07.2.6 audit-policy recovery validation evidence."""

import argparse
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_lease_evidence import decode_json, publish_json, reserve
from run_slice071_handoff import TAG
from run_slice0721_offline import ROOT, digest, run_foundation, run_offline, run_quality
from run_slice0723_offline import verify_inputs
from run_slice0726_recovery import approved_population
from slice0726_candidate04 import historical_tests

SLICE = "07-2-6"


def validate(stage, tag, scratch, companion):
    baseline, sources = verify_inputs()
    if stage == "offline":
        population = approved_population()
        with historical_tests(scratch):
            result = run_offline(population, scratch, companion)
        result["historicalAttestationFixture"] = "immutable-candidate04-archive"
        candidate04 = decode_json(
            (ROOT / "docs/slice-07-2-6-offline-candidate04.json").read_bytes()
        )
        if not set(candidate04["offlineIds"]).issubset(result["offlineIds"]):
            raise ValueError("candidate04-test-identifier-loss")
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
            "command": ["python", "-B", "scripts/run_slice0726_offline.py", *sys.argv[1:]],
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
