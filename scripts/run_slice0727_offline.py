"""Slice 07.2.7 offline validation; PostgreSQL discovery only."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_lease_evidence import publish_json, reserve
from run_slice071_handoff import TAG
from run_slice0721_offline import run_foundation, run_offline, run_quality
from run_slice0723_offline import ROOT, digest, verify_inputs
from run_slice0727_recovery import candidate01_population, historical
from slice0726_candidate04 import historical_tests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("offline", "quality", "foundation"), required=True)
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    if not TAG.fullmatch(args.tag):
        parser.error("canonical fresh tag required")
    output = ROOT / f"docs/slice-07-2-7-{args.stage}-{args.tag}.json"
    companion = output.with_name(output.stem + "-companion.json")
    with reserve(output, companion), TemporaryDirectory(dir=ROOT / "docs") as folder:
        report = {
            "stage": args.stage,
            "tag": args.tag,
            "passed": False,
            "postgresqlTestsExecuted": False,
            "migrationExecuted": False,
            "productionExecuted": False,
        }
        try:
            baseline, sources = verify_inputs()
            report["sources"] = sources
            historical()
            scratch = Path(folder)
            if args.stage == "offline":
                population = candidate01_population()
                with historical_tests(scratch):
                    report.update(run_offline(population, scratch, companion))
                if report["postgresqlIds"] != population["postgresqlIds"]:
                    raise ValueError("postgresql-population-drift")
                report["historicalAttestationFixture"] = "immutable-candidate04-archive"
            elif args.stage == "quality":
                report.update(
                    run_quality(
                        [
                            name
                            for name, sha in sources.items()
                            if name.endswith(".py")
                            and baseline["worktreeBindings"].get(name) != sha
                        ]
                    )
                )
            else:
                report.update(run_foundation(scratch, companion))
            if verify_inputs()[1] != sources:
                raise ValueError("offline-source-drift")
        except Exception as error:
            report.update(passed=False, failureCategory=type(error).__name__)
        if companion.is_file():
            report["companionSha256"] = digest(companion)
        report["exitCode"] = int(not report["passed"])
        publish_json(output, report)
    print(f"{output.relative_to(ROOT)} exit={report['exitCode']}")
    return report["exitCode"]


if __name__ == "__main__":
    import sys

    sys.exit(main())
