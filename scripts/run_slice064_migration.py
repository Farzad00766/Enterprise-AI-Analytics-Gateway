"""User-only isolated Slice 06.4 stages. Import and --help never connect.

Each invocation verifies fresh offline evidence and its entire reviewed predecessor
chain before reading private configuration. Run serially on a stable disposable target.
No automatic recovery of ambiguous commits, no production or network transport.
"""

import argparse
import io
import json
import os
import re
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from alembic import command
from alembic.config import Config
from audit_integrity_evidence import require_reviewed_hardening, ids
from audit_integrity_inspection import (
    PREVIOUS, TARGET, historical, inspect_candidate, seed_projection, without_migration_membership,
)
from audit_lease_evidence import decode_json, publish_bytes, publish_json, reserve
from audit_lease_validation import inspect as inspect_previous, run_foundation, security_projection
from audit_validation import ROOT, STATE, load_config, revision, snapshot
from eaag_persistence.configuration import DATABASE, MARKER, TestDatabase, verify_target
from run_slice064_offline import history, sources, prior_partial, run_tests
from run_slice051_tests import OFFLINE, leaves
from run_slice06_tests import AUDIT, AUDIT_DB, POSTGRESQL_DIRS
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import DBAPIError

ORDER = (
    "review", "migrate", "verify-migration", "repeat-before", "verify-before",
    "integrity", "audit", "postgresql", "combined", "capture-after", "repeat-after", "verify-after",
)
PREDECESSORS = dict(zip(ORDER[1:], ORDER[:-1], strict=True))
TEST_STAGES = frozenset(("integrity", "audit", "postgresql", "combined"))
MIGRATION_STAGES = frozenset(("migrate", "repeat-before", "repeat-after"))
ROLES = {"migrator": "eaag_s02_migrator", "audit": "eaag_s06_audit",
         "audit_read": "eaag_s06_read", "audit_delivery": "eaag_s06_dispatch"}
AUDIT_MODULES = frozenset(("test_audit_integrity_postgresql", "test_audit_postgresql", "test_audit_lease_postgresql"))
SQLSTATES = frozenset(("42501", "23514", "23505", "23503", "40P01", "40001", "55P03", "57014", "53000"))


def digest(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evidence_path(tag: str) -> Path:
    if re.fullmatch(r"[a-z][a-z0-9-]{0,40}", tag) is None or tag.endswith(
        ("-tests", "-foundation", "-password-benchmark", "-offline", "-discovery")
    ):
        raise ValueError("invalid-live-evidence-tag")
    return ROOT / f"docs/slice-06-4-user-live-{tag}.json"


def companions(path: Path, stage: str) -> tuple[Path, ...]:
    if stage == "review":
        return tuple(path.with_name(path.stem + suffix + ".json") for suffix in ("-offline", "-discovery", "-foundation", "-password-benchmark"))
    if stage not in TEST_STAGES:
        return ()
    raw = path.with_name(path.stem + "-tests.json")
    return (raw,) + ((path.with_name(path.stem + "-foundation.json"),
                      raw.with_name(raw.stem + "-password-benchmark.json")) if stage == "combined" else ())


def expected_ids(stage: str, offline: set[str], complete: set[str]) -> set[str]:
    pg = complete - offline
    if stage == "integrity":
        return {value for value in pg if value.split(".", 1)[0] == "test_audit_integrity_postgresql"}
    if stage == "audit":
        return {value for value in pg if value.split(".", 1)[0] in AUDIT_MODULES}
    if stage == "postgresql":
        return pg
    if stage == "combined":
        return complete
    raise ValueError("unexpected-test-stage")


def validate_test_report(report: dict[str, Any], stage: str, current: dict[str, str],
                         expected: set[str]) -> None:
    identifiers = report.get("discoveredTestIds", [])
    if (not expected or len(identifiers) != len(expected) or set(identifiers) != expected
        or report.get("sources") != current or report.get("stage") != stage
        or report.get("testsRun") != len(expected) or report.get("testsPassed") != len(expected)
        or report.get("postgresqlTestsExecuted") is not True or report.get("exitCode") != 0
        or any(report.get(k) != [] for k in ("failures", "errors", "skipped"))):
        raise ValueError("live-test-evidence-not-accepted")


def validate_review_companions(files: tuple[Path, ...], offline: set[str], complete: set[str]) -> None:
    off, disc, foundation, benchmark = [decode_json(p.read_bytes()) for p in files]
    if (ids(off["discoveredTestIds"]) != offline or ids(disc["discoveredTestIds"]) != complete
        or off.get("passed") is not True or disc.get("passed") is not True
        or off.get("testsRun") != len(offline) or off.get("testsPassed") != len(offline)
        or any(off.get(k) != [] for k in ("failures", "errors", "skipped"))
        or disc.get("testsRun") != 0
        or any(r.get("postgresqlTestsExecuted") is not False for r in (off, disc))
        or benchmark.get("passwordsOrVerifiersExported") is not False):
        raise ValueError("review-offline-companion-mismatch")
    from audit_lease_recovery import require_clean_foundation
    require_clean_foundation(foundation)


def read_reviewed(tag: str, stage: str, current: dict[str, str], bindings: dict[str, str],
                  offline: set[str], complete: set[str], preflight: dict[str, Any]) -> dict[str, Any]:
    path = evidence_path(tag)
    report = decode_json(path.read_bytes())
    if (report.get("stage") != stage or report.get("tag") != tag or report.get("passed") is not True
        or report.get("sources") != current or report.get("offlineArtifactSha256") != bindings
        or report.get("postgresqlTestsExecuted") is not (stage in TEST_STAGES)
        or report.get("outcome") != "stage-verified" or report.get("exitCode") != 0
        or not isinstance(report.get("after"), dict)):
        raise ValueError("reviewed-live-stage-mismatch")
    files = companions(path, stage)
    actual = {p.relative_to(ROOT).as_posix(): digest(p) for p in files}
    if report.get("companionSha256") != actual:
        raise ValueError("reviewed-live-companion-mismatch")
    if stage == "review":
        validate_review_companions(files, offline, complete)
        if (report.get("predecessor") is not None or report.get("databaseConnected") is not False
            or report.get("snapshotsReused") is not True or report["before"] != preflight["after"]
            or report["after"] != preflight["after"]):
            raise ValueError("review-preflight-state-mismatch")
    elif stage in TEST_STAGES:
        validate_test_report(decode_json(files[0].read_bytes()), stage, current,
                             expected_ids(stage, offline, complete))
        if stage == "combined":
            from audit_lease_recovery import require_clean_foundation
            require_clean_foundation(decode_json(files[1].read_bytes()))
            decode_json(files[2].read_bytes())
    validate_stage_state(stage, report)
    if stage != "review":
        prior = report.get("predecessor")
        if not isinstance(prior, dict) or set(prior) != {"tag", "sha256"}:
            raise ValueError("missing-live-predecessor")
        if digest(evidence_path(prior["tag"])) != prior["sha256"]:
            raise ValueError("live-predecessor-digest-mismatch")
        previous = read_reviewed(prior["tag"], PREDECESSORS[stage], current, bindings, offline, complete, preflight)
        if previous["after"] != report.get("before"):
            raise ValueError("live-predecessor-state-mismatch")
    return report


def local_settings(c: Connection) -> None:
    c.execute(text("SET LOCAL lock_timeout='5s'"))
    c.execute(text("SET LOCAL statement_timeout='60s'"))


def read_state(engine: Any, expected: str) -> dict[str, Any]:
    with engine.connect() as c:
        c.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        local_settings(c)
        version = int(c.execute(text("SHOW server_version_num")).scalar_one())
        if version // 10000 != 17:
            raise ValueError("unreviewed-postgresql-major")
        if expected == PREVIOUS:
            result = inspect_previous(c, PREVIOUS)
            result["expectedIntegritySeed"] = seed_projection(c, actual=False)
        elif expected == TARGET:
            result = inspect_candidate(c)
        else:
            raise ValueError("unexpected-live-revision-profile")
        return result


def old_snapshot(state: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in state.items() if k != "expectedIntegritySeed"}


def migration_preserved(before: dict[str, Any], after: dict[str, Any]) -> None:
    old, new = before["snapshot"], after["snapshot"]
    if (before["revision"] != PREVIOUS or after["revision"] != TARGET
        or set(new) != set(old) | {"audit.integrity_blocks"}
        or any(new[k] != v for k, v in old.items())
        or before["sequence"] != after["sequence"]
        or before["expectedIntegritySeed"] != after["integrityBlockProjection"]
        or new["audit.integrity_blocks"]["count"] != before["expectedIntegritySeed"]["count"]):
        raise ValueError("integrity-migration-preservation-failed")


def validate_stage_state(stage: str, report: dict[str, Any]) -> None:
    before, after = report.get("before"), report.get("after")
    if not isinstance(before, dict) or not isinstance(after, dict):
        raise ValueError("missing-stage-snapshots")
    if stage == "migrate":
        migration_preserved(before, after)
        if (report.get("migrationCommitOutcome") != "committed"
            or report.get("temporaryMembershipCleanupRequired") is not False
            or report.get("isolatedDispatchTrustAccepted") is not True
            or report.get("migrationExecuted") is not True):
            raise ValueError("migration-completion-not-established")
    elif stage in TEST_STAGES:
        if (before.get("revision") != TARGET or after.get("revision") != TARGET
            or before["security"] != after["security"] or before["privileges"] != after["privileges"]):
            raise ValueError("test-stage-security-or-revision-mismatch")
    else:
        expected = PREVIOUS if stage == "review" else TARGET
        if before.get("revision") != expected or before != after:
            raise ValueError("read-only-or-repeat-state-mismatch")
        if stage == "review" and old_snapshot(before) != historical():
            raise ValueError("preflight-state-not-historical-baseline")


def verify_admin(c: Connection) -> None:
    row = c.execute(text("SELECT current_database(),session_user,current_user,"
        "shobj_description(oid,'pg_database') FROM pg_database WHERE datname=current_database()" )).one()
    if tuple(row) != (DATABASE, "eaag_s02_admin", "eaag_s02_admin", MARKER):
        raise ValueError("invalid-offline-admin-identity")


def upgrade(c: Connection) -> None:
    config = Config(str(ROOT / "infrastructure/database/migrations/alembic.ini"))
    config.attributes.update(connection=c, audit_integrity_validation="slice064-v1")
    command.upgrade(config, TARGET)


def apply_migration(data: dict[str, Any], engine: Any, before: dict[str, Any], report: dict[str, Any]) -> dict[str, Any]:
    parsed = TestDatabase(data["migrator"], MARKER).parsed()
    if parsed.port != 55432 or parsed.username != ROLES["migrator"]:
        raise ValueError("unexpected-admin-target")
    admin = create_engine(parsed.set(username="eaag_s02_admin", password=(STATE / "admin-password").read_text().strip()),
                          hide_parameters=True, echo=False, connect_args={"connect_timeout": 5})
    attempted_grant = False
    provisional = None
    try:
        with admin.begin() as c:
            local_settings(c)
            verify_admin(c)
            if c.execute(text("SELECT EXISTS (SELECT 1 FROM pg_auth_members m JOIN pg_roles a ON a.oid=m.roleid "
                              "JOIN pg_roles b ON b.oid=m.member WHERE a.rolname='eaag_s06_audit_delivery' "
                              "AND b.rolname='eaag_s02_migrator')")).scalar_one():
                raise ValueError("preexisting-temporary-membership")
            attempted_grant = True
            report["temporaryMembershipCleanupRequired"] = True
            report["phase"] = "temporary-membership-grant"
            c.execute(text("GRANT eaag_s06_audit_delivery TO eaag_s02_migrator WITH INHERIT FALSE"))
        with engine.begin() as c:
            report["phase"] = "migration-precommit"
            local_settings(c)
            state = security_projection(c)
            if (revision(c) != PREVIOUS or snapshot(c) != before["snapshot"]
                or list(c.execute(text("SELECT last_value,is_called FROM audit.audit_sequence")).one()) != before["sequence"]
                or seed_projection(c, actual=False) != before["expectedIntegritySeed"]
                or without_migration_membership(state["projection"]) != before["security"]["projection"]
                or state["functionDefinitionSha256"] != before["security"]["functionDefinitionSha256"]):
                raise ValueError("state-changed-before-migration")
            # All checks below occur before the outer DDL transaction commits.
            report["migrationCommitOutcome"] = "not-confirmed"
            report["migrationExecuted"] = None
            upgrade(c)
            provisional = inspect_candidate(c, migration_member=True)
            migration_preserved(before, provisional)
        report["migrationCommitOutcome"] = "committed"
        report["migrationExecuted"] = True
    finally:
        try:
            if attempted_grant:
                # Attempt revocation even when the grant transaction's outcome is ambiguous.
                report["phase"] = "temporary-membership-revoke"
                with admin.begin() as c:
                    local_settings(c)
                    verify_admin(c)
                    c.execute(text("REVOKE eaag_s06_audit_delivery FROM eaag_s02_migrator"))
                    if c.execute(text("SELECT EXISTS (SELECT 1 FROM pg_auth_members m JOIN pg_roles a ON a.oid=m.roleid "
                                      "JOIN pg_roles b ON b.oid=m.member WHERE a.rolname='eaag_s06_audit_delivery' "
                                      "AND b.rolname='eaag_s02_migrator')")).scalar_one():
                        raise ValueError("temporary-membership-remains")
                report["temporaryMembershipCleanupRequired"] = False
        finally:
            admin.dispose()
    if provisional is None:
        raise ValueError("migration-not-completed")
    report["phase"] = "migration-postcommit-verification"
    after = read_state(engine, TARGET)
    migration_preserved(before, after)
    if (without_migration_membership(provisional["security"]["projection"]) != after["security"]["projection"]
        or provisional["security"]["functionDefinitionSha256"] != after["security"]["functionDefinitionSha256"]
        or provisional["snapshot"] != after["snapshot"] or provisional["sequence"] != after["sequence"]
        or provisional["privileges"] != after["privileges"]):
        raise ValueError("postcommit-integrity-security-mismatch")
    return after


def repeat_migration(engine: Any, before: dict[str, Any]) -> dict[str, Any]:
    with engine.begin() as c:
        local_settings(c)
        if inspect_candidate(c) != before:
            raise ValueError("state-changed-before-repeat")
        upgrade(c)  # Ledger no-op at exact target; never re-run migration body.
        if inspect_candidate(c) != before:
            raise ValueError("repeat-modified-state")
    return read_state(engine, TARGET)


@contextmanager
def live_environment(scratch: Path):
    keys = [k for k in os.environ if k.startswith("EAAG_SLICE") and k.endswith("_RUN_POSTGRESQL")]
    for key in keys:
        os.environ.pop(key)
    os.environ.pop("EAAG_AUDIT_FIXTURES_AUTHORIZED", None)
    try:
        for prefix in ("02", "03", "04", "041", "051", "0521", "06", "063", "064", "064_BARRIER"):
            os.environ[f"EAAG_SLICE{prefix}_RUN_POSTGRESQL"] = "1"
        os.environ["EAAG_AUDIT_FIXTURES_AUTHORIZED"] = "1"
        counter = STATE / "run-counter"
        number = int(counter.read_text()) + 1
        with TemporaryDirectory(prefix=".slice064-counter-", dir=STATE) as folder:
            tmp = Path(folder) / "counter.tmp"
            tmp.write_text(str(number))
            os.replace(tmp, counter)  # Existing fixture counter; serial user stages only.
        os.environ["EAAG_SLICE02_RUN_ID"] = str(number)
        os.environ["EAAG_PASSWORD_BENCHMARK_OUTPUT"] = (scratch / "benchmark.tmp").relative_to(ROOT).as_posix()
        yield
    finally:
        for key in list(os.environ):
            if key.startswith("EAAG_SLICE") and key.endswith("_RUN_POSTGRESQL"):
                os.environ.pop(key)
        for key in ("EAAG_AUDIT_FIXTURES_AUTHORIZED", "EAAG_SLICE02_RUN_ID", "EAAG_PASSWORD_BENCHMARK_OUTPUT"):
            os.environ.pop(key, None)


def run_live_tests(stage: str, expected: set[str], current: dict[str, str], scratch: Path) -> dict[str, Any]:
    sys.path[:0] = [str(ROOT / p) for p in (
        "packages/domain/src", "packages/application/src", "packages/persistence/src",
        "packages/identity-adapters/src", "packages/policy-engine/src", "apps/control-plane/src",
        "tests/unit", "tests/repository", "tests/context", "tests/policy", "tests/audit",
        "tests/integration/coordination", "tests/integration/context", "tests/integration/audit",
        "tests/integration/audit_lease", "tests/integration/policy",
    )]
    paths = (AUDIT_DB + ["integration/audit_lease"] if stage in {"integrity", "audit"}
             else POSTGRESQL_DIRS + ["integration/audit_lease"])
    if stage == "combined":
        paths = OFFLINE + ["policy"] + AUDIT + paths
    with live_environment(scratch):
        tests = list(leaves(unittest.TestSuite(unittest.TestLoader().discover(str(ROOT / "tests" / p)) for p in paths)))
        if stage == "integrity":
            tests = [t for t in tests if t.id().split(".", 1)[0] == "test_audit_integrity_postgresql"]
        ids = [t.id() for t in tests]
        if not expected or set(ids) != expected or len(ids) != len(expected):
            raise ValueError("unexpected-live-discovery")
        from slice051_diagnostics import DiagnosticResult

        def factory(stream: Any, descriptions: bool, verbosity: int) -> DiagnosticResult:
            return DiagnosticResult(stream, descriptions, verbosity, known_ids=set(ids))

        run = unittest.TextTestRunner(stream=io.StringIO(), resultclass=factory).run(unittest.TestSuite(tests))
        if not isinstance(run, DiagnosticResult):
            raise ValueError("unexpected-live-test-result")
        failed = {run.identifier(t) for t, _ in [*run.failures, *run.errors, *run.skipped]}
        successful = run.wasSuccessful() and not run.skipped and run.testsRun == len(ids)
        return {"stage": stage, "sources": current, "discoveredTestIds": ids,
                "testsRun": run.testsRun, "testsPassed": max(0, run.testsRun - len(failed & set(ids))),
                "failures": [run.identifier(t) for t, _ in run.failures],
                "errors": [run.identifier(t) for t, _ in run.errors],
                "skipped": [run.identifier(t) for t, _ in run.skipped],
                "safeDiagnostics": run.records,
                "leaseDiagnostics": {t.id(): t.leaseDiagnostics for t in tests if hasattr(t, "leaseDiagnostics")},
                "postgresqlTestsExecuted": True, "exitCode": int(not successful)}



# Actual uploaded preflight bytes, not a freshly manufactured historical record.
PREFLIGHT = "docs/slice-06-4-user-preflight-pre01.json"
PREFLIGHT_SHA256 = "ab398c67686487bc44eab60d638eba6f2809d730d76d91a20ecf3e9f5420154c"
BINDING = "docs/slice-06-4-live-source-bindings.json"
TAGS = {"offline": "off03", "discovery": "disc03", "foundation": "found03"}
CHANGED = {"scripts/audit_integrity_inspection.py"}
ADDED = {"scripts/run_slice064_migration.py", "tests/audit/test_audit_integrity_live_harness.py"}


def validate_preflight(pre: dict[str, Any], old: dict[str, str], bindings: dict[str, str]) -> None:
    if (pre.get("stage") != "preflight" or pre.get("tag") != "pre01"
        or pre.get("passed") is not True or pre.get("outcome") != "read-only-preflight-verified"
        or pre.get("exitCode") != 0 or pre.get("reviewedTags") != TAGS
        or any(pre.get(k) is not False for k in ("migrationExecuted", "fixturesCreated", "postgresqlTestsExecuted"))
        or pre.get("sources") != old or pre.get("reviewedEvidenceSha256") != bindings
        or pre.get("before") != pre.get("after")
        or old_snapshot(pre["after"]) != historical()
        or pre["after"].get("expectedIntegritySeed") != {"count": 0, "sha256": "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945"}):
        raise ValueError("preflight-evidence-incompatible")


def source_delta(old: dict[str, str], current: dict[str, str]) -> None:
    if (set(current) - set(old) != ADDED or set(old) - set(current)
        or {p for p in old if old[p] != current[p]} != CHANGED):
        raise ValueError("unapproved-live-source-delta")


def evidence() -> tuple[dict[str, Any], dict[str, str], dict[str, str], set[str], set[str]]:
    history()
    pre_bytes = (ROOT / PREFLIGHT).read_bytes()
    if digest(ROOT / PREFLIGHT) != PREFLIGHT_SHA256:
        raise ValueError("preflight-digest-mismatch")
    pre = decode_json(pre_bytes)
    old = pre["sources"]
    current = sources()
    source_delta(old, current)
    binding = decode_json((ROOT / BINDING).read_bytes())
    if binding.get("sources") != current or binding.get("preflightSha256") != PREFLIGHT_SHA256:
        raise ValueError("live-source-binding-mismatch")
    _, _, prior = prior_partial()
    reviewed = require_reviewed_hardening(ROOT, old, prior, TAGS)
    validate_preflight(pre, old, reviewed)
    # Pin all 13 actual or preflight-bound historical files plus binding. Never mutate them.
    if binding.get("historicalEvidenceSha256") != {**reviewed, PREFLIGHT: PREFLIGHT_SHA256}:
        raise ValueError("live-historical-binding-mismatch")
    off = ids(binding["testIdentifierSets"]["offline"])
    complete = ids(binding["testIdentifierSets"]["all"])
    old_off = ids(decode_json((ROOT / "docs/slice-06-4-user-offline-off03.json").read_bytes())["discoveredTestIds"])
    old_all = ids(decode_json((ROOT / "docs/slice-06-4-user-discovery-disc03.json").read_bytes())["discoveredTestIds"])
    if not old_off <= off or not old_all <= complete or complete - off != old_all - old_off:
        raise ValueError("live-test-population-changed-unexpectedly")
    return pre, current, {**reviewed, PREFLIGHT: PREFLIGHT_SHA256, BINDING: digest(ROOT / BINDING)}, off, complete


def offline_review(files: tuple[Path, ...], offline: set[str], complete: set[str]) -> None:
    with TemporaryDirectory(prefix=".slice064-review-", dir=ROOT / "docs") as tmp:
        scratch = Path(tmp)
        off = run_tests("offline", scratch)
        publish_json(files[0], off)
        if (scratch / "benchmark.tmp").exists():
            publish_bytes(files[3], (scratch / "benchmark.tmp").read_bytes())
        if off.get("passed") is not True:
            raise ValueError("live-review-offline-failed")
        disc = run_tests("discovery", scratch)
        publish_json(files[1], disc)
        run_foundation(files[2])
    validate_review_companions(files, offline, complete)


def validate_consent(stage: str, reviewed: str | None, migration: bool, fixtures: bool,
                     trust: bool, read_only: bool) -> None:
    if (bool(reviewed) != (stage != "review") or migration != (stage in MIGRATION_STAGES)
        or fixtures != (stage in TEST_STAGES) or trust != (stage == "migrate")
        or read_only != (stage in {"verify-migration", "verify-before", "capture-after", "verify-after"})):
        raise ValueError("stage-specific-authorization-required")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=ORDER, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--reviewed")
    parser.add_argument("--authorize-migration", action="store_true")
    parser.add_argument("--authorize-fixtures", action="store_true")
    parser.add_argument("--authorize-read-only", action="store_true")
    parser.add_argument("--accept-isolated-dispatch-boundary", action="store_true")
    args = parser.parse_args()
    try:
        validate_consent(args.stage, args.reviewed, args.authorize_migration, args.authorize_fixtures,
                         args.accept_isolated_dispatch_boundary, args.authorize_read_only)
    except ValueError:
        parser.error("Exact stage-specific consent and reviewed predecessor required")
    output = evidence_path(args.tag)
    files = companions(output, args.stage)
    with reserve(output, *files):
        result: dict[str, Any] = {"stage": args.stage, "tag": args.tag, "passed": False,
            "outcome": "stage-not-completed", "postgresqlTestsExecuted": False,
            "migrationExecuted": False, "fixturesCreated": False,
            "predecessor": None, "companionSha256": {}}
        try:
            result["phase"] = "source-and-preflight-review"
            pre, current, binding, offline, complete = evidence()
            result.update(sources=current, offlineArtifactSha256=binding)
            if args.stage == "review":
                result["phase"] = "fresh-offline-review"
                offline_review(files, offline, complete)
                result.update(before=pre["after"], after=pre["after"],
                              databaseConnected=False, snapshotsReused=True)
            else:
                prior = read_reviewed(args.reviewed, PREDECESSORS[args.stage], current, binding, offline, complete, pre)
                result["predecessor"] = {"tag": args.reviewed, "sha256": digest(evidence_path(args.reviewed))}
                result["phase"] = "target-identity-verification"
                data = load_config()
                for key, role in ROLES.items():
                    config = TestDatabase(data[key], MARKER)
                    if config.parsed().port != 55432 or config.parsed().username != role:
                        raise ValueError("unexpected-live-database-target")
                    check = config.engine()
                    try:
                        verify_target(check, role)
                    finally:
                        check.dispose()
                engine = TestDatabase(data["migrator"], MARKER).engine()
                try:
                    expected = PREVIOUS if args.stage == "migrate" else TARGET
                    result["phase"] = "read-only-before-capture"
                    before = read_state(engine, expected)
                    result["before"] = before
                    if prior["after"] != before:
                        raise ValueError("live-state-does-not-match-reviewed-predecessor")
                    if expected == PREVIOUS and old_snapshot(before) != historical():
                        raise ValueError("live-state-does-not-match-slice063-closeout")
                    if args.stage == "migrate":
                        result["isolatedDispatchTrustAccepted"] = True
                        after = apply_migration(data, engine, before, result)
                    elif args.stage in MIGRATION_STAGES:
                        after = repeat_migration(engine, before)
                    elif args.stage in TEST_STAGES:
                        result["phase"] = "authorized-regression"
                        result["postgresqlTestsExecuted"] = None
                        result["fixturesCreated"] = None
                        with TemporaryDirectory(prefix=".slice064-live-", dir=ROOT / "docs") as tmp:
                            scratch = Path(tmp)
                            raw = run_live_tests(args.stage, expected_ids(args.stage, offline, complete), current, scratch)
                            result["postgresqlTestsExecuted"] = raw["postgresqlTestsExecuted"]
                            result["fixturesAuthorized"] = True  # actual fixture counts not asserted here
                            publish_json(files[0], raw)
                            if args.stage == "combined" and (scratch / "benchmark.tmp").exists():
                                publish_bytes(files[2], (scratch / "benchmark.tmp").read_bytes())
                            validate_test_report(raw, args.stage, current, expected_ids(args.stage, offline, complete))
                            if args.stage == "combined":
                                run_foundation(files[1])
                        after = read_state(engine, TARGET)
                    else:
                        after = read_state(engine, expected)
                    result["after"] = after
                finally:
                    engine.dispose()
            validate_stage_state(args.stage, result)
            result["phase"] = "final-evidence-review"
            if evidence() != (pre, current, binding, offline, complete):
                raise ValueError("source-or-offline-evidence-changed")
            if result["predecessor"]:
                if digest(evidence_path(args.reviewed)) != result["predecessor"]["sha256"]:
                    raise ValueError("reviewed-predecessor-changed")
                read_reviewed(args.reviewed, PREDECESSORS[args.stage], current, binding, offline, complete, pre)
            result["companionSha256"] = {p.relative_to(ROOT).as_posix(): digest(p) for p in files}
            result.update(passed=True, outcome="stage-verified", phase="completed")
        except Exception as exc:
            result["failureCategory"] = type(exc).__name__
            if isinstance(exc, DBAPIError):
                state = getattr(exc.orig, "sqlstate", None)
                result["sqlstate"] = state if state in SQLSTATES else "unclassified"
            result["companionSha256"] = {p.relative_to(ROOT).as_posix(): digest(p) for p in files if p.is_file()}
            result["reason"] = "stop-preserve-evidence-and-private-state"
        result["exitCode"] = int(result["passed"] is not True)
        publish_json(output, result)
    print(json.dumps({k: result[k] for k in ("stage", "tag", "passed", "outcome", "postgresqlTestsExecuted", "exitCode")}))
    return result["exitCode"]


if __name__ == "__main__":
    raise SystemExit(main())
