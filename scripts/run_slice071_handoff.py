"""Owner-operated no-migration handoff. Import and --help perform no database work."""

import argparse
import io
import os
import re
import sys
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_lease_evidence import decode_json, publish_bytes, publish_json, reserve
from run_slice07_offline import AUDIT, OFFLINE, POSTGRESQL_DIRS, SafeResult, population, suites
from run_slice071_offline import ROOT, check_history, digest, source_bindings

STAGES = (
    "review",
    "preflight",
    "verify-before",
    "focused",
    "audit-policy",
    "postgresql",
    "combined",
    "capture",
    "verify-after",
    "preservation",
    "closeout",
)
TEST_STAGES = {"focused", "audit-policy", "postgresql", "combined"}
READ_STAGES = {"preflight", "verify-before", "capture", "verify-after", "preservation"}
REVISION = "s064_001"
TAG = re.compile(r"[a-z][a-z0-9-]{0,40}")
PRESERVATION_EXCEPTION = "s04_test.audit_intents"
LEGACY_REBUILD_STAGES = {"postgresql", "combined"}
LEGACY_EMPTY_TABLES = {
    "governance.initial_platform_assignments",
    "governance.assignments",
    "governance.role_permissions",
    "governance.roles",
    "governance.administrative_coverage",
    "organization.workspace_memberships",
    "organization.organization_memberships",
    "identity.sessions",
    "identity.credentials",
    "identity.external_bindings",
    "identity.capabilities",
    "identity.throttles",
    "identity.principals",
    "s03_test.authentication_evidence",
    "s03_test.initial_grant_evidence",
    "s041_test.audit_intents",
}

sys.path[:0] = [
    str(ROOT / path)
    for path in (
        "packages/domain/src",
        "packages/application/src",
        "packages/persistence/src",
        "packages/identity-adapters/src",
        "packages/policy-engine/src",
        "apps/control-plane/src",
        "tests/unit",
        "tests/repository",
        "tests/context",
        "tests/policy",
        "tests/audit",
        "tests/integration/coordination",
        "tests/integration/context",
        "tests/integration/audit",
        "tests/integration/audit_lease",
        "tests/integration/policy",
    )
]


def review(args, sources):
    results = {}
    hashes = {}
    for stage, tag in (
        ("offline", args.offline_tag),
        ("quality", args.quality_tag),
        ("foundation", args.foundation_tag),
    ):
        if tag is None or TAG.fullmatch(tag) is None:
            raise ValueError("explicit-reviewed-offline-tags-required")
        path = ROOT / f"docs/slice-07-1-{stage}-{tag}.json"
        report = decode_json(path.read_bytes())
        if (
            report["stage"] != stage
            or not report["passed"]
            or report["exitCode"] != 0
            or report["sources"] != sources
            or report["postgresqlTestsExecuted"]
        ):
            raise ValueError("offline-source-or-result-mismatch")
        hashes[stage] = digest(path)
        results[stage] = report
    tests = results["offline"]
    return {
        "reviewedHashes": hashes,
        "reviewedOfflineIds": tests["executedSuiteIds"],
        "reviewedPostgresqlIds": sorted(
            tests["unexecutedPostgresqlIds"] + tests["slice071UnexecutedPostgresqlIds"]
        ),
        "reviewedFocusedIds": tests["slice071UnexecutedPostgresqlIds"],
    }


def read_state():
    from audit_integrity_inspection import inspect_candidate
    from audit_validation import load_config
    from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
    from sqlalchemy import text

    target = TestDatabase(load_config()["migrator"], MARKER)
    if target.parsed().port != 55432 or target.parsed().username != "eaag_s02_migrator":
        raise ValueError("unexpected-database-identity")
    engine = target.engine()
    try:
        verify_target(engine, "eaag_s02_migrator")
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            connection.execute(text("SET LOCAL lock_timeout='5s'"))
            connection.execute(text("SET LOCAL statement_timeout='30s'"))
            if int(connection.execute(text("SHOW server_version_num")).scalar_one()) // 10000 != 17:
                raise ValueError("unreviewed-postgresql-major")
            state = inspect_candidate(connection)
            commitments = {}
            for name in sorted(state["snapshot"]):
                schema, table = name.split(".")
                quote = connection.dialect.identifier_preparer.quote
                # Table names come only from the accepted catalog inspection above.
                query = text(
                    "SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') "
                    f"FROM {quote(schema)}.{quote(table)} t LIMIT 100001"
                )
                rows = connection.execute(query).scalars().all()
                if len(rows) != state["snapshot"][name]["count"] or len(rows) > 100000:
                    raise ValueError("row-commitment-count-mismatch")
                commitments[name] = dict(sorted(Counter(rows).items()))
        return state, commitments
    finally:
        engine.dispose()


def check_subset(before, after, *, allow_reviewed_fixture_rebuild):
    if set(before) != set(after):
        raise ValueError("historical-table-set-changed")
    compared = {}
    for name in before:
        missing = Counter(before[name]) - Counter(after[name])
        if missing and not (
            allow_reviewed_fixture_rebuild
            and name == PRESERVATION_EXCEPTION
            and sum(before[name].values()) == sum(after[name].values()) == 5
        ):
            raise ValueError("historical-record-digest-mismatch")
        compared[name] = {
            "before": sum(before[name].values()),
            "after": sum(after[name].values()),
            "preserved": not missing,
            "reviewedFixtureRowsRebuilt": sum(missing.values()),
        }
    return compared


def evidence(tag, stage, sources):
    if tag is None or TAG.fullmatch(tag) is None:
        raise ValueError("explicit-predecessor-required")
    path = ROOT / f"docs/slice-07-1-live-{tag}.json"
    value = decode_json(path.read_bytes())
    if not value["passed"] or value["stage"] != stage or value["sources"] != sources:
        raise ValueError("predecessor-source-or-stage-mismatch")
    if "predecessor" in value:
        parent = value["predecessor"]
        upstream = evidence(parent["tag"], STAGES[STAGES.index(stage) - 1], sources)[0]
        if parent["sha256"] != digest(upstream):
            raise ValueError("predecessor-chain-fingerprint-mismatch")
    elif stage != "review":
        raise ValueError("predecessor-chain-incomplete")
    return path, value


def selected_tests(stage, predecessor, scratch):
    from run_slice064_migration import live_environment

    directories = {
        "focused": ["integration/secrets"],
        "audit-policy": [
            "policy",
            "integration/audit",
            "integration/audit_lease",
            "integration/policy",
        ],
        "postgresql": POSTGRESQL_DIRS + ["integration/audit_lease", "integration/secrets"],
        "combined": OFFLINE
        + ["policy"]
        + AUDIT
        + ["secrets"]
        + POSTGRESQL_DIRS
        + ["integration/audit_lease", "integration/secrets"],
    }
    with live_environment(scratch):
        os.environ["EAAG_SLICE071_RUN_POSTGRESQL"] = "1"
        tests = suites(directories[stage])
        ids = population(tests)
        all_ids = set(predecessor["reviewedPostgresqlIds"] + predecessor["reviewedOfflineIds"])
        expected = {
            "focused": set(predecessor["reviewedFocusedIds"]),
            "postgresql": set(predecessor["reviewedPostgresqlIds"]),
            "combined": all_ids,
            "audit-policy": {
                test_id
                for test_id in all_ids
                if test_id.startswith(
                    (
                        "test_audit_postgresql.",
                        "test_audit_integrity_postgresql.",
                        "test_audit_lease_postgresql.",
                        "test_policy_",
                    )
                )
            },
        }
        if set(ids) != expected[stage]:
            raise ValueError("unreviewed-live-test-population")
        with (
            open(os.devnull, "w", encoding="utf-8") as sink,
            redirect_stdout(sink),
            redirect_stderr(sink),
        ):
            run = unittest.TextTestRunner(stream=io.StringIO(), resultclass=SafeResult).run(
                unittest.TestSuite(tests)
            )
        return {
            "testsRun": run.testsRun,
            "testIds": ids,
            "failures": len(run.failures),
            "errors": len(run.errors),
            "skips": len(run.skipped),
            "passed": run.wasSuccessful() and not run.skipped and run.testsRun == len(ids),
        }


def live_stage(args, sources, result, scratch):
    stage = args.stage
    pos = STAGES.index(stage)
    old_path, previous = evidence(args.previous, STAGES[pos - 1], sources)
    result["predecessor"] = {"tag": args.previous, "sha256": digest(old_path)}
    for key in (
        "reviewedHashes",
        "reviewedOfflineIds",
        "reviewedPostgresqlIds",
        "reviewedFocusedIds",
        "preflightTag",
        "captureTag",
    ):
        if key in previous:
            result[key] = previous[key]
    if stage in READ_STAGES:
        result["postgresqlAccessed"] = True
        state, rows = read_state()
        if state["revision"] != REVISION:
            raise ValueError("unexpected-migration-revision")
        result["state"] = state
        if stage == "preflight":
            accepted = decode_json((ROOT / "docs/slice-06-4-user-live-ver03.json").read_bytes())[
                "after"
            ]
            if state != accepted:
                raise ValueError("preflight-differs-from-accepted-ver03")
            result["preflightTag"] = args.tag
            result["rowCommitments"] = rows
        else:
            baseline = evidence(result["preflightTag"], "preflight", sources)[1]
            if any(state[key] != baseline["state"][key] for key in ("security", "privileges")):
                raise ValueError("privilege-projection-changed")
            if stage == "verify-before" and (
                state != baseline["state"] or rows != baseline["rowCommitments"]
            ):
                raise ValueError("independent-pre-fixture-verification-mismatch")
            if stage == "capture":
                result["captureTag"] = args.tag
                result["rowCommitments"] = rows
            if stage in {"verify-after", "preservation"}:
                capture = evidence(result["captureTag"], "capture", sources)[1]
                if state != capture["state"] or rows != capture["rowCommitments"]:
                    raise ValueError("independent-final-verification-mismatch")
            if stage == "preservation":
                result["historicalSubset"] = check_subset(
                    baseline["rowCommitments"], rows, allow_reviewed_fixture_rebuild=True
                )
    elif stage in TEST_STAGES:
        result["postgresqlAccessed"] = True
        before, rows = read_state()
        baseline = evidence(result["preflightTag"], "preflight", sources)[1]
        if any(before[key] != baseline["state"][key] for key in ("security", "privileges")):
            raise ValueError("privilege-projection-changed")
        check_subset(
            baseline["rowCommitments"], rows, allow_reviewed_fixture_rebuild=stage == "combined"
        )
        if stage in LEGACY_REBUILD_STAGES and (
            any(before["snapshot"][name]["count"] for name in LEGACY_EMPTY_TABLES)
            or before["snapshot"][PRESERVATION_EXCEPTION]["count"] != 5
            or before["snapshot"]["identity.installation"]
            != baseline["state"]["snapshot"]["identity.installation"]
        ):
            raise ValueError("legacy-rebuild-target-is-not-reviewed-fixture-state")
        result["postgresqlTestsExecuted"] = True
        result["suite"] = selected_tests(stage, previous, scratch)
        if not result["suite"]["passed"]:
            raise RuntimeError("live-tests-did-not-pass")
    else:
        result["disposition"] = "Audit capability evidence only; positive secret effect blocked"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=STAGES, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--previous")
    parser.add_argument("--offline-tag")
    parser.add_argument("--quality-tag")
    parser.add_argument("--foundation-tag")
    parser.add_argument("--authorize-review", action="store_true")
    parser.add_argument("--authorize-read-only", action="store_true")
    parser.add_argument("--authorize-fixtures", action="store_true")
    parser.add_argument("--authorize-legacy-fixture-rebuild", action="store_true")
    args = parser.parse_args()
    approval = (args.authorize_review, args.authorize_read_only, args.authorize_fixtures)
    if (
        TAG.fullmatch(args.tag) is None
        or approval
        != (
            args.stage in {"review", "closeout"},
            args.stage in READ_STAGES | TEST_STAGES,
            args.stage in TEST_STAGES,
        )
        or (args.stage != "review") != (args.previous is not None)
        or args.authorize_legacy_fixture_rebuild != (args.stage in LEGACY_REBUILD_STAGES)
    ):
        parser.error(
            "Exact stage authorization and a fresh tag with applicable predecessor required"
        )
    output = ROOT / f"docs/slice-07-1-live-{args.tag}.json"
    companion = output.with_name(output.stem + "-companion.json")
    interlock = ROOT / "docs/.slice071-live-owner"
    # One owner-operated stage per checkout. A suspended process must be investigated.
    interlock.mkdir()
    try:
        with reserve(output, companion), TemporaryDirectory(dir=ROOT / "docs") as folder:
            scratch = Path(folder)
            result = {
                "stage": args.stage,
                "tag": args.tag,
                "passed": False,
                "command": ["python", "-B", "scripts/run_slice071_handoff.py", *sys.argv[1:]],
                "migrationExecuted": False,
                "postgresqlAccessed": False,
                "postgresqlTestsExecuted": False,
                "productionExecuted": False,
            }
            try:
                published, immediate = check_history()
                sources, _ = source_bindings(published, immediate)
                result["sources"] = sources
                if args.stage == "review":
                    result.update(review(args, sources))
                else:
                    live_stage(args, sources, result, scratch)
                check_history()
                if sources != source_bindings(published, immediate)[0]:
                    raise ValueError("live-source-drift")
                result["passed"] = True
            except Exception as error:
                result["failureCategory"] = type(error).__name__
            benchmark = scratch / "benchmark.tmp"
            if benchmark.is_file():
                publish_bytes(companion, benchmark.read_bytes())
                result["companionSha256"] = digest(companion)
            result["exitCode"] = int(not result["passed"])
            publish_json(output, result)
            print(f"{output.relative_to(ROOT).as_posix()} exit={result['exitCode']}")
            return result["exitCode"]
    finally:
        interlock.rmdir()


if __name__ == "__main__":
    sys.exit(main())
