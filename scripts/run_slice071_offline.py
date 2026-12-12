"""Slice 07.1 offline validation. PostgreSQL suites are discovered only."""

import argparse
import ast
import platform
import re
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_lease_evidence import decode_json, publish_bytes, publish_json, reserve
from run_slice07_offline import BASELINE, ROOT, digest, population, suites, tests_report
from slice071_quality import compare

IMMEDIATE = ROOT / "docs/slice-07-validation-inventory.json"
IMMEDIATE_SHA = "de1d2faef628b02ea54f38e31150d729e9a133826559de5ffd9ba96caf677edd"
EXPECTED_SOURCE_CHANGES = {
    "packages/application/src/eaag_application/policy/ports.py",
    "packages/application/src/eaag_application/policy/service.py",
    "packages/application/src/eaag_application/secrets/ports.py",
    "packages/application/src/eaag_application/secrets/service.py",
    "packages/domain/src/eaag_domain/governance/__init__.py",
    "packages/domain/src/eaag_domain/policy/__init__.py",
    "packages/domain/src/eaag_domain/secrets/__init__.py",
    "packages/policy-engine/src/eaag_policy_engine/information.py",
    "packages/policy-engine/src/eaag_policy_engine/reference.py",
    "pyproject.toml",
    "tests/secrets/test_secret_broker.py",
    "tests/secrets/test_secret_contracts.py",
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, stderr=subprocess.PIPE).decode("utf-8")


def check_history():
    if digest(IMMEDIATE) != IMMEDIATE_SHA:
        raise ValueError("immediate-inventory-fingerprint-mismatch")
    immediate = decode_json(IMMEDIATE.read_bytes())
    if git("diff", "--cached", "--name-only"):
        raise ValueError("git-index-not-clean")
    published = decode_json(BASELINE.read_bytes())
    if (
        git("branch", "--show-current").strip() != published["branch"]
        or git("rev-parse", "HEAD", "HEAD^{tree}").splitlines()
        != [published["commit"], published["tree"]]
        or digest(ROOT / "docs/slice-06-4-closeout-evidence.json") != published["closeoutSha256"]
    ):
        raise ValueError("published-baseline-mismatch")
    for label, files in published["fingerprints"].items():
        for path, prior in files.items():
            if label == "sourceBindings" and path in EXPECTED_SOURCE_CHANGES:
                continue
            if digest(ROOT / path) != prior:
                raise ValueError("published-protected-fingerprint-mismatch")
    for path, item in immediate["publicationCandidates"].items():
        if path not in EXPECTED_SOURCE_CHANGES and digest(ROOT / path) != item["sha256"]:
            raise ValueError("immediate-protected-fingerprint-mismatch")
    return published, immediate


def source_bindings(published, immediate):
    names = set(filter(None, git("diff", "--name-only", "-z").split("\0")))
    names.update(filter(None, git("ls-files", "--others", "--exclude-standard", "-z").split("\0")))
    sources = {
        name: digest(ROOT / name) for name in sorted(names) if name.endswith((".py", ".toml"))
    }
    mappings = {}
    for path in sorted(EXPECTED_SOURCE_CHANGES & sources.keys()):
        previous = immediate["publicationCandidates"].get(path, {}).get("sha256")
        committed = published["fingerprints"]["sourceBindings"].get(path)
        if previous is None and committed is None:
            raise ValueError("missing-source-predecessor")
        mappings[path] = {
            "published": committed,
            "slice07": previous or committed,
            "slice071": sources[path],
        }
    return sources, mappings


def offline(scratch, published, immediate, *, focused):
    result = tests_report(scratch, published, focused=focused)
    historic = immediate["testPopulation"]
    new_pg = population(suites(["integration/secrets"]))
    previous = set(historic["newOfflineIds"])
    current = set(result["newOfflineIds"])
    if not previous <= current or set(new_pg) & (
        current | set(result["historicalOfflineIds"]) | set(result["unexecutedPostgresqlIds"])
    ):
        raise ValueError("slice071-test-parity-mismatch")
    result["slice07OfflineIds"] = sorted(previous)
    result["slice071OfflineIds"] = sorted(current - previous)
    result["slice071UnexecutedPostgresqlIds"] = new_pg
    result["totalDiscovered"] = sum(
        len(result[key])
        for key in (
            "historicalOfflineIds",
            "newOfflineIds",
            "unexecutedPostgresqlIds",
            "slice071UnexecutedPostgresqlIds",
        )
    )
    return result


def foundation(scratch, companion):
    staged = scratch / "foundation.tmp"
    command = [
        "-B",
        "scripts/validate_foundation.py",
        "--require-jsonschema",
        "--require-openapi",
        "--output",
        staged.relative_to(ROOT).as_posix(),
    ]
    result = subprocess.run([sys.executable, *command], cwd=ROOT, capture_output=True, check=False)
    value = decode_json(staged.read_bytes())
    publish_bytes(companion, staged.read_bytes())
    return {
        "foundationCommand": ["python", *command],
        "foundationExitCode": result.returncode,
        "passed": result.returncode == 0 and value["passed"] and not value["warnings"],
    }


def quality(sources):
    result = compare()
    command = ["-B", "scripts/check_import_boundaries.py"]
    run = subprocess.run([sys.executable, *command], cwd=ROOT, capture_output=True, check=False)
    result["architecture"] = decode_json(run.stdout)
    result["architectureCommand"] = ["python", *command]
    result["architectureExitCode"] = run.returncode
    result["passed"] = result["passed"] and run.returncode == 0
    files = [path for path in sources if path.endswith(".py")]
    packages = [path for path in files if path.startswith("packages/")]
    commands = {
        "lint": ["-m", "ruff", "check", *files],
        "format": ["-m", "ruff", "format", "--check", *files],
        "types": ["-m", "mypy", "--follow-imports=silent", *packages],
    }
    result["candidateChecks"] = {}
    for label, args in commands.items():
        check = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, check=False)
        result["candidateChecks"][label] = {
            "command": ["python", *args],
            "exitCode": check.returncode,
        }
        result["passed"] = result["passed"] and check.returncode == 0
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage", choices=("focused", "offline", "quality", "foundation"), required=True
    )
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    if re.fullmatch(r"[a-z][a-z0-9-]{0,40}", args.tag) is None:
        parser.error("Choose a fresh canonical tag")
    output = ROOT / f"docs/slice-07-1-{args.stage}-{args.tag}.json"
    companion = output.with_name(output.stem + "-companion.json")
    with reserve(output, companion), TemporaryDirectory(dir=ROOT / "docs") as temp:
        scratch = Path(temp)
        report = {
            "stage": args.stage,
            "tag": args.tag,
            "command": ["python", "-B", "scripts/run_slice071_offline.py", *sys.argv[1:]],
            "interpreter": Path(sys.executable).relative_to(ROOT).as_posix(),
            "python": platform.python_version(),
            "platform": sys.platform,
            "tools": {
                name: version(name)
                for name in ("ruff", "mypy", "jsonschema", "openapi-spec-validator")
            },
            "postgresqlTestsExecuted": False,
            "productionExecuted": False,
            "immediateInventorySha256": IMMEDIATE_SHA,
        }
        try:
            published, immediate = check_history()
            sources, mappings = source_bindings(published, immediate)
            report["sources"], report["sourceMappings"] = sources, mappings
            for name in sources:
                if name.endswith(".py"):
                    ast.parse((ROOT / name).read_bytes(), filename=name)
            report["syntaxPassed"] = True
            if args.stage in {"focused", "offline"}:
                report.update(
                    offline(scratch, published, immediate, focused=args.stage == "focused")
                )
                benchmark = scratch / "benchmark.tmp"
                if benchmark.is_file():
                    publish_bytes(companion, benchmark.read_bytes())
            elif args.stage == "foundation":
                report.update(foundation(scratch, companion))
            else:
                report.update(quality(sources))
            check_history()
            if source_bindings(published, immediate) != (sources, mappings):
                raise ValueError("candidate-sources-changed-during-validation")
            if companion.is_file():
                report["companionSha256"] = digest(companion)
        except Exception as error:
            report["passed"] = False
            report["failureCategory"] = type(error).__name__
        report["exitCode"] = int(not report["passed"])
        publish_json(output, report)
    print(f"{output.relative_to(ROOT).as_posix()} exit={report['exitCode']}")
    return report["exitCode"]


if __name__ == "__main__":
    raise SystemExit(main())
