"""Verify Slice 07.2.2 source and evidence; PostgreSQL identifiers are discovery-only."""

import argparse
import ast
import platform
import sys
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_lease_evidence import decode_json, publish_json, reserve
from run_slice071_handoff import TAG
from run_slice0721_offline import ROOT, digest, git, run_foundation, run_offline, run_quality
from run_slice0721_offline import verify_inputs as verify_earlier_inputs

PRECHANGE = ROOT / "docs/slice-07-2-2-prechange.json"
PRECHANGE_SHA = "22a24497089ef78de3978f7e21bb3c490013835980b32c8061afb1deb901b072"


def verify_inputs():
    if digest(PRECHANGE) != PRECHANGE_SHA:
        raise ValueError("unreviewed-0722-prechange-inventory")
    baseline = decode_json(PRECHANGE.read_bytes())
    _, sources = verify_earlier_inputs()
    if git("branch", "--show-current").strip() != "main":
        raise ValueError("published-branch-drift")
    for name in (
        "protectedHistoricalArtifactHashes",
        "appliedMigrationHashes",
        "candidateMigrationHashes",
    ):
        for path, fingerprint in baseline[name].items():
            if digest(ROOT / path) != fingerprint:
                raise ValueError("0722-immutable-binding-drift")
    for path, fingerprint in baseline["worktreeBindings"].items():
        if path.startswith("docs/") and digest(ROOT / path) != fingerprint:
            raise ValueError("immediate-documentation-or-evidence-drift")
    return baseline, sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("offline", "quality", "foundation"), required=True)
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    if TAG.fullmatch(args.tag) is None:
        parser.error("Choose a fresh canonical tag")
    output = ROOT / f"docs/slice-07-2-2-{args.stage}-{args.tag}.json"
    companion = output.with_name(output.stem + "-companion.json")
    with reserve(output, companion), TemporaryDirectory(dir=ROOT / "docs") as folder:
        scratch = Path(folder)
        report = {
            "stage": args.stage,
            "tag": args.tag,
            "passed": False,
            "command": ["python", "-B", "scripts/run_slice0722_offline.py", *sys.argv[1:]],
            "python": platform.python_version(),
            "versions": {
                name: version(name)
                for name in ("ruff", "mypy", "jsonschema", "openapi-spec-validator")
            },
            "prechangeSha256": PRECHANGE_SHA,
            "postgresqlTestsExecuted": False,
            "migrationExecuted": False,
            "productionExecuted": False,
        }
        try:
            baseline, sources = verify_inputs()
            report["sources"] = sources
            files = [
                path
                for path, sha in sources.items()
                if path.endswith(".py") and baseline["worktreeBindings"].get(path) != sha
            ]
            for name in files:
                ast.parse((ROOT / name).read_bytes(), filename=name)
            if args.stage == "offline":
                report.update(run_offline(baseline, scratch, companion))
                if report["postgresqlIds"] != baseline["postgresqlIds"]:
                    raise ValueError("unexpected-postgresql-population-drift")
            elif args.stage == "foundation":
                report.update(run_foundation(scratch, companion))
            else:
                report.update(run_quality(files))
            if verify_inputs()[1] != sources:
                raise ValueError("validation-source-drift")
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
