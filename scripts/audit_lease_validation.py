"""Slice06.3 staged user workflow. No connection, config read or mutation on import."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from alembic import command
from alembic.config import Config
from audit_lease_evidence import decode_json, publish_bytes, publish_json, reserve
from audit_lease_recovery import (
    RECOVERY_OUTCOME,
    RECOVERY_STAGE,
    historical_execution,
    new_execution,
    recovery_outputs,
    require_clean_foundation,
)
from audit_validation import (
    ROOT,
    SOURCES,
    STATE,
    load_config,
    revision,
    snapshot,
    verify_privileges,
)
from eaag_persistence.configuration import DATABASE, MARKER, TestDatabase, verify_target
from sqlalchemy import Connection, create_engine, text

PREVIOUS = "s06_001"
TARGET = "s063_001"
OWNER = "eaag_s06_audit_delivery"
PREDECESSORS = {
    "reproduce": {"preflight"},
    "capture-before": {"reproduce"},
    "migrate": {"capture-before"},
    "verify": {"migrate", "repeat"},
    "repeat": {"verify", "capture-after"},
    "lease": {"verify"},
    "audit": {"lease"},
    "postgresql": {"audit"},
    "combined": {"postgresql"},
    "capture-after": {"combined", RECOVERY_STAGE},
}
TEST_SUITES = {
    "lease": "lease",
    "audit": "integration",
    "postgresql": "postgresql",
    "combined": "all",
}
TRANSITION = "audit.transition(text, text, text, text, text, integer)"


def fingerprints() -> dict[str, str]:
    paths = set(SOURCES) | {
        "scripts/audit_lease_harness.py",
        "scripts/audit_lease_validation.py",
        "scripts/run_slice063_tests.py",
        "scripts/run_audit_lease_validation.ps1",
        "tests/integration/audit_lease/test_audit_lease_postgresql.py",
        "docs/13-development/slice-06-3-postgresql-handoff-v1.md",
    }
    paths.update(
        p.relative_to(ROOT).as_posix()
        for p in (ROOT / "infrastructure/database/migrations/versions").glob("*")
        if p.suffix in {".sql", ".py"}
    )
    for directory in ("apps", "packages", "scripts", "tests"):
        paths.update(p.relative_to(ROOT).as_posix() for p in (ROOT / directory).rglob("*.py"))
    paths.update({"pyproject.toml", "schemas/platform/foundation.schema.json"})
    return {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in sorted(paths)}


def evidence_path(tag: str) -> Path:
    if re.fullmatch(r"[a-z][a-z0-9-]{0,47}", tag) is None or tag.endswith(
        ("-tests", "-password-benchmark", "-foundation", "-discovery", "-offline")
    ):
        raise ValueError("invalid-evidence-tag")
    return ROOT / f"docs/slice-06-3-user-{tag}.json"


def reviewed(tag: str, stage: str) -> dict[str, Any]:
    path = evidence_path(tag)
    prior = decode_json(path.read_bytes())
    sources = fingerprints()
    if (
        prior.get("stage") not in PREDECESSORS[stage]
        or prior.get("passed") is not True
        or prior.get("sources") != sources
    ):
        raise ValueError("preceding-evidence-or-source-mismatch")
    if stage == "capture-before" and prior.get("outcome") != "defective-transition-accepted":
        raise ValueError("reproduction-not-established")
    if stage == "capture-after" and prior["stage"] == RECOVERY_STAGE:
        history, offline, pg = historical_execution(ROOT, "pg01", sources)
        if (
            prior.get("tag") != tag
            or prior.get("outcome") != RECOVERY_OUTCOME
            or prior.get("postgresqlTestsExecuted") is not False
            or prior.get("historicalExecution") != history
            or prior.get("newValidation") != new_execution(ROOT, path, offline, pg)
        ):
            raise ValueError("incomplete-or-inconsistent-recovery-evidence")
    elif stage == "capture-after":
        foundation = path.with_name(path.stem + "-foundation.json")
        require_clean_foundation(decode_json(foundation.read_bytes()))
    return prior


def run_foundation(output: Path) -> None:
    # Foundation keeps its existing validator and output lifecycle, in private scratch.
    with TemporaryDirectory(prefix=".slice063-foundation-", dir=output.parent) as scratch:
        staged = Path(scratch) / "foundation.tmp"
        code = subprocess.run(
            [
                sys.executable,
                "-B",
                "scripts/validate_foundation.py",
                "--require-jsonschema",
                "--require-openapi",
                "--output",
                str(staged.relative_to(ROOT)),
            ],
            cwd=ROOT,
            check=False,
        ).returncode
        data = staged.read_bytes()
        validation = decode_json(data)
        if type(validation.get("passed")) is not bool or not isinstance(
            validation.get("errors"), list
        ):
            raise ValueError("foundation-process-did-not-complete-report")
        publish_bytes(output, data)
        if code:
            raise ValueError("foundation-failed")
        require_clean_foundation(validation)


def recover_combined(
    output: Path, tag: str, reviewed_tag: str, sources: dict[str, str], result: dict[str, Any]
) -> None:
    history, offline, pg = historical_execution(ROOT, reviewed_tag, sources)
    discovery, offline_output, foundation = recovery_outputs(output)
    for path, options in ((discovery, ["all", "--discover-only"]), (offline_output, ["offline"])):
        code = subprocess.run(
            [
                sys.executable,
                "-B",
                "scripts/run_slice063_tests.py",
                "--suite",
                *options,
                "--output",
                str(path.relative_to(ROOT)),
            ],
            cwd=ROOT,
            check=False,
        ).returncode
        if code:
            raise ValueError("recovery-offline-check-failed")
    run_foundation(foundation)
    current = new_execution(ROOT, output, offline, pg)
    if fingerprints() != sources:
        raise ValueError("recovery-source-changed-during-validation")
    result.update(
        tag=tag,
        historicalExecution=history,
        newValidation=current,
        passed=True,
        outcome=RECOVERY_OUTCOME,
    )


def security_projection(c: Connection) -> dict[str, Any]:
    """Public catalog attributes only. Never pg_authid, passwords or function bodies in output."""
    schemas = (
        "'organization','identity','governance','audit',"
        "'s03_test','s04_test','s041_test','s06_test'"
    )
    queries = {
        "roles": "SELECT rolname,rolsuper,rolinherit,rolcreaterole,rolcreatedb,rolcanlogin,"
        "rolbypassrls FROM pg_roles WHERE rolname LIKE 'eaag_%' ORDER BY 1",
        "memberships": "SELECT a.rolname,b.rolname,m.admin_option,m.inherit_option,m.set_option "
        "FROM pg_auth_members m JOIN pg_roles a ON a.oid=m.roleid "
        "JOIN pg_roles b ON b.oid=m.member "
        "WHERE a.rolname LIKE 'eaag_%' OR b.rolname LIKE 'eaag_%' ORDER BY 1,2",
        "schemas": f"SELECT nspname,pg_get_userbyid(nspowner),nspacl::text FROM pg_namespace "
        f"WHERE nspname IN ({schemas}) ORDER BY 1",
        "relations": "SELECT n.nspname,c.relname,c.relkind,pg_get_userbyid(c.relowner),"
        "c.relacl::text,c.relrowsecurity,c.relforcerowsecurity FROM pg_class c "
        f"JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname IN ({schemas}) ORDER BY 1,2",
        "columns": "SELECT n.nspname,c.relname,a.attname,a.attacl::text FROM pg_attribute a "
        "JOIN pg_class c ON c.oid=a.attrelid JOIN pg_namespace n ON n.oid=c.relnamespace "
        f"WHERE n.nspname IN ({schemas}) AND a.attnum>0 AND NOT a.attisdropped ORDER BY 1,2,3",
        "functions": "SELECT n.nspname,p.proname,pg_get_function_identity_arguments(p.oid),"
        "pg_get_function_result(p.oid),pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,"
        "p.proacl::text FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
        f"WHERE n.nspname IN ({schemas}) ORDER BY 1,2,3",
        "policies": "SELECT schemaname,tablename,policyname,permissive,roles::text,cmd,qual,"
        f"with_check FROM pg_policies WHERE schemaname IN ({schemas}) ORDER BY 1,2,3",
    }
    projection: dict[str, Any] = {
        key: [list(row) for row in c.execute(text(query)).all()] for key, query in queries.items()
    }
    definitions = c.execute(
        text(
            "SELECT n.nspname||'.'||p.proname||'('||oidvectortypes(p.proargtypes)||')',"
            "pg_get_functiondef(p.oid) FROM pg_proc p "
            f"JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname IN ({schemas}) "
            "AND p.prokind='f' ORDER BY 1"
        )
    ).all()
    hashes = {name: hashlib.sha256(body.encode()).hexdigest() for name, body in definitions}
    encoded = json.dumps(projection, sort_keys=True, default=str).encode()
    return {
        "boundarySha256": hashlib.sha256(encoded).hexdigest(),
        "projection": projection,
        "functionDefinitionSha256": hashes,
    }


def inspect(c: Connection, expected: str) -> dict[str, Any]:
    if revision(c) != expected:
        raise ValueError("unexpected-database-revision")
    privileges = verify_privileges(c)
    for role in ("eaag_s06_audit", "eaag_s06_read", "eaag_s06_dispatch"):
        for table in ("events", "outbox", "claim_ids"):
            for privilege in ("SELECT", "INSERT", "UPDATE", "REFERENCES"):
                if c.execute(
                    text("SELECT has_any_column_privilege(:role,:table,:privilege)"),
                    {"role": role, "table": "audit." + table, "privilege": privilege},
                ).scalar_one():
                    raise ValueError("unexpected-runtime-column-privilege")
    migration = "s06_001_audit.sql" if expected == PREVIOUS else "s063_001_audit_lease.sql"
    sql = (ROOT / "infrastructure/database/migrations/versions" / migration).read_text()
    body = sql.split("FUNCTION audit.transition(", 1)[1].split("AS $$", 1)[1].split("$$;", 1)[0]
    actual = c.execute(
        text("SELECT prosrc FROM pg_proc WHERE oid=to_regprocedure(:signature)"),
        {"signature": TRANSITION},
    ).scalar_one()
    if actual.strip() != body.strip():
        raise ValueError("live-transition-source-mismatch")
    sequence = c.execute(text("SELECT last_value,is_called FROM audit.audit_sequence")).one()
    return {
        "revision": expected,
        "snapshot": snapshot(c),
        "sequence": list(sequence),
        "security": security_projection(c),
        "privileges": privileges,
    }


def same_state(before: dict[str, Any], after: dict[str, Any], *, migration: bool = False) -> None:
    for key in ("snapshot", "sequence", "privileges"):
        if before[key] != after[key]:
            raise ValueError("data-sequence-or-capability-mismatch")
    if before["security"]["boundarySha256"] != after["security"]["boundarySha256"]:
        raise ValueError("security-boundary-mismatch")
    a = before["security"]["functionDefinitionSha256"]
    b = after["security"]["functionDefinitionSha256"]
    changed = {key for key in a.keys() | b.keys() if a.get(key) != b.get(key)}
    if changed != ({TRANSITION} if migration else set()):
        raise ValueError("unexpected-function-definition-difference")


def migrate(data: dict[str, Any], engine: Any, *, repeat: bool) -> None:
    def apply() -> None:
        with engine.begin() as c:
            if revision(c) != (TARGET if repeat else PREVIOUS):
                raise ValueError("migration-predecessor-mismatch")
            config = Config(str(ROOT / "infrastructure/database/migrations/alembic.ini"))
            config.attributes.update(connection=c, audit_lease_validation="slice063-v1")
            command.upgrade(config, TARGET)  # Exact target; never generic head or old provisioner.

    if repeat:
        apply()  # Alembic ledger no-op; no temporary memberships required.
        return
    parsed = TestDatabase(data["migrator"], MARKER).parsed()
    if parsed.port != 55432:
        raise ValueError("unexpected-admin-target")
    admin = create_engine(
        parsed.set(
            username="eaag_s02_admin", password=(STATE / "admin-password").read_text().strip()
        ),
        hide_parameters=True,
        echo=False,
    )
    granted = False
    try:
        with admin.begin() as c:
            identity = c.execute(
                text(
                    "SELECT current_database(),session_user,current_user,"
                    "shobj_description(oid,'pg_database') FROM pg_database "
                    "WHERE datname=current_database()"
                )
            ).one()
            if tuple(identity) != (DATABASE, "eaag_s02_admin", "eaag_s02_admin", MARKER):
                raise ValueError("invalid-offline-authority")
            c.execute(text("GRANT eaag_s06_audit_delivery TO eaag_s02_migrator"))
        granted = True
        apply()
    finally:
        try:
            if granted:
                with admin.begin() as c:
                    c.execute(text("REVOKE eaag_s06_audit_delivery FROM eaag_s02_migrator"))
        finally:
            admin.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage", choices=("preflight", *PREDECESSORS, RECOVERY_STAGE), required=True
    )
    parser.add_argument("--tag", required=True)
    parser.add_argument("--reviewed")
    parser.add_argument("--authorize-fixtures", action="store_true")
    parser.add_argument("--authorize-migration", action="store_true")
    parser.add_argument("--authorize-evidence-recovery", action="store_true")
    args = parser.parse_args()
    output = evidence_path(args.tag)
    if args.stage != "preflight" and not args.reviewed:
        parser.error("Reviewed predecessor required")
    if args.stage in {"reproduce", *TEST_SUITES} and not args.authorize_fixtures:
        parser.error("Explicit retained synthetic fixture consent required")
    if args.stage in {"migrate", "repeat"} and not args.authorize_migration:
        parser.error("Explicit exact-target migration consent required")
    if args.stage == RECOVERY_STAGE and (
        not args.authorize_evidence_recovery
        or args.authorize_fixtures
        or args.authorize_migration
        or args.reviewed != "pg01"
    ):
        parser.error("Recovery requires review of pg01 and explicit evidence-only authorization")
    if args.stage != RECOVERY_STAGE and args.authorize_evidence_recovery:
        parser.error("Evidence recovery authorization only applies to recover-combined")
    raw = output.with_name(output.stem + "-tests.json")
    foundation = output.with_name(output.stem + "-foundation.json")
    companions: tuple[Path, ...] = ()
    if args.stage in TEST_SUITES:
        companions = (raw, raw.with_name(raw.stem + "-password-benchmark.json"))
        if args.stage == "combined":
            companions += (foundation,)
    elif args.stage == RECOVERY_STAGE:
        discovery, offline, foundation = recovery_outputs(output)
        companions = (
            discovery,
            offline,
            foundation,
            offline.with_name(offline.stem + "-password-benchmark.json"),
        )
    with reserve(output, *companions):
        result: dict[str, Any] = {
            "stage": args.stage,
            "passed": False,
            "postgresqlTestsExecuted": False,
            "outcome": "harness-failed" if args.stage == "reproduce" else "stage-not-completed",
        }
        try:
            result["sources"] = fingerprints()
            prior = (
                reviewed(args.reviewed, args.stage)
                if args.reviewed and args.stage != RECOVERY_STAGE
                else None
            )
            if args.stage == RECOVERY_STAGE:
                recover_combined(output, args.tag, args.reviewed, result["sources"], result)
            elif args.stage in TEST_SUITES:
                # Runner writes a distinct raw result; this stage report retains chain authority.
                result["postgresqlTestsExecuted"] = None
                code = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(ROOT / "scripts/run_slice063_tests.py"),
                        "--suite",
                        TEST_SUITES[args.stage],
                        "--postgresql",
                        "--authorize-fixtures",
                        "--reviewed",
                        args.reviewed,
                        "--output",
                        str(raw.relative_to(ROOT)),
                    ],
                    cwd=ROOT,
                    check=False,
                ).returncode
                result["testProcessExitCode"] = code
                execution = decode_json(raw.read_bytes()) if raw.is_file() else {}
                if execution:
                    result.update(
                        rawResults=raw.relative_to(ROOT).as_posix(),
                        postgresqlTestsExecuted=execution.get("postgresqlTestsExecuted"),
                    )
                if code:
                    raise ValueError("regression-failed")
                if (
                    execution.get("sources") != result["sources"]
                    or execution.get("postgresqlTestsExecuted") is not True
                    or execution.get("exitCode") != 0
                    or execution.get("testsRun", 0) <= 0
                    or execution.get("testsRun") != execution.get("testsPassed")
                    or execution.get("errors")
                    or execution.get("failures")
                    or execution.get("skipped")
                ):
                    raise ValueError("execution-evidence-not-accepted")
                if args.stage == "combined":
                    run_foundation(foundation)
                result.update(passed=True, outcome="regression-passed")
            else:
                data = load_config()
                engine = TestDatabase(data["migrator"], MARKER).engine()
                try:
                    verify_target(engine, "eaag_s02_migrator")
                    expected = (
                        PREVIOUS
                        if args.stage in {"preflight", "reproduce", "capture-before", "migrate"}
                        else TARGET
                    )
                    with engine.connect() as c:
                        c.execute(text("SET TRANSACTION READ ONLY"))
                        before = inspect(c, expected)
                    result["before"] = before
                    if prior and args.stage != "capture-after":
                        same_state(prior["after"], before)
                    if args.stage == "reproduce":
                        from audit_lease_harness import LeaseHarness

                        harness = LeaseHarness(data, PREVIOUS)
                        try:
                            result["safeSchedule"] = harness.records
                            schedule = harness.schedule("ack")
                            result["schedule"] = schedule
                            # Unsafe acceptance is diagnostic evidence, not corrected-suite success.
                            if schedule["accepted"] is True:
                                row = schedule["after"]["row"]
                                if (
                                    row["delivery_state"] != "acked"
                                    or schedule["after"]["counts"]["undelivered"] != 0
                                    or schedule["before"]["history"] != schedule["after"]["history"]
                                    or schedule["before"]["immutableSha256"]
                                    != schedule["after"]["immutableSha256"]
                                ):
                                    raise ValueError("reproduction-persisted-state-mismatch")
                                result["outcome"] = "defective-transition-accepted"
                            else:
                                result["outcome"] = "defective-transition-not-reproduced"
                        finally:
                            harness.close()
                    if args.stage in {"migrate", "repeat"}:
                        migrate(data, engine, repeat=args.stage == "repeat")
                    with engine.connect() as c:
                        c.execute(text("SET TRANSACTION READ ONLY"))
                        after = inspect(c, TARGET if args.stage == "migrate" else expected)
                    result["after"] = after
                    if args.stage != "reproduce":
                        same_state(before, after, migration=args.stage == "migrate")
                        result.update(passed=True, outcome="stage-verified")
                    else:
                        if before["security"] != after["security"]:
                            raise ValueError("reproduction-security-changed")
                        result["passed"] = result["outcome"] == "defective-transition-accepted"
                finally:
                    engine.dispose()
        except Exception as error:
            from sqlalchemy.exc import DBAPIError

            if isinstance(error, DBAPIError):
                sqlstate = getattr(error.orig, "sqlstate", None)
                result["sqlstate"] = (
                    sqlstate
                    if sqlstate in {"55P03", "57014", "42501", "23514", "23505", "40P01", "40001"}
                    else "unclassified"
                )
                result["outcome"] = "unexpected-database-error"
            result.update(passed=False, reason="stage-failed-stop-preserve-evidence")
        publish_json(output, result)
    print(
        json.dumps({"stage": args.stage, "passed": result["passed"], "outcome": result["outcome"]})
    )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
