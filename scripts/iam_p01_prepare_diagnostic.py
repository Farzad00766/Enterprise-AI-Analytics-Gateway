"""Owner-only, read-only H06 attribution for the preserved H05 isolated run.

No effects on import. Never retries installation or writes run artifacts.
Raw server logs, SQL, credentials and exception messages never leave this tool.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = "nexus-val-65c925595cbb4ed9a0cc12e384aa9edf"
DATABASE = "nexus_val_65c925595cbb4ed9a0cc12e384aa9edf"
PORT = 32770
POSITION = 32071
MAX_LOG_BYTES = 8 * 1024 * 1024
SQL_DIRECTORIES = (
    "infrastructure/database/migrations/versions",
    "deployments/local/acc01/migrations",
)
SCHEMAS = ("identity", "organization", "governance", "audit",
           "s02_migrations", "acc01_target")
TABLES = ("s02_migrations.alembic_version", "acc01_target.installation",
          "identity.principals", "identity.credentials",
          "governance.iam_p01_platform_authorities", "audit.events")
SIGNATURES = (
    "acc01_target.attestation()",
    "identity.iam_p01_record_receipt(text,jsonb,text)",
    "governance.iam_p01_enroll_platform(text,text,text,text,timestamptz,text)",
    "audit.iam_p01_append_platform(text,text,timestamptz,text,text,text,text,text,"
    "text,text,text,text,text,text,text,text)",
)
_HEADER = re.compile(
    r"^(.*?)\b(DEBUG[1-5]?|INFO|NOTICE|WARNING|ERROR|LOG|FATAL|PANIC|"
    r"DETAIL|HINT|CONTEXT|STATEMENT):[ \t]?(.*)$"
)
_DOCKER_TIMESTAMP = re.compile(
    r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d) "
)


class DiagnosticRejected(Exception):
    """Fixed internal reason codes only."""


def require(value, reason):
    if not value:
        raise DiagnosticRejected(reason)


def error_metadata(error):
    """No exception string, driver query, diagnostic detail/context or parameters."""
    category = type(error).__name__
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", category):
        category = "Exception"
    original = getattr(error, "orig", error)
    state = getattr(original, "sqlstate", None)
    return {
        "exceptionCategory": category,
        "sqlstate": state if isinstance(state, str)
        and re.fullmatch(r"[A-Z0-9]{5}", state) else None,
    }


def safe_path(root, relative):
    root = Path(root).absolute()
    relative = Path(relative)
    require(not relative.is_absolute() and ".." not in relative.parts,
            "SOURCE_PATH_REJECTED")
    path = root / relative
    require(path.is_file(), "SOURCE_FILE_MISSING")
    for node in (path, *path.parents):
        require(not node.is_symlink() and not (
            hasattr(node, "is_junction") and node.is_junction()
        ), "SOURCE_REPARSE_POINT")
    require(path.resolve().is_relative_to(root.resolve()), "SOURCE_PATH_REJECTED")
    return path


def parse_logs(streams):
    """Keep stderr/stdout and backend association distinct; retain SQL in memory only.

    Unlike the earlier inline diagnostic, report unsupported/truncated records.
    Never collapse whitespace inside SQL literals or dollar-quoted function bodies.
    """
    records = []
    stats = {"headerRecords": 0, "jsonRecords": 0, "unrecognizedLines": 0}
    for stream_number, stream in enumerate(streams):
        current = None
        for raw in stream.split("\n"):
            line = _DOCKER_TIMESTAMP.sub("", raw.rstrip("\r"), count=1)
            if current is not None and line.startswith("\t"):
                # SQL string/comment text can itself contain "ERROR:".
                current["lines"].append(line[1:])
                continue
            if line.startswith("{"):
                try:
                    row = json.loads(line)
                except (ValueError, TypeError):
                    row = None
                if isinstance(row, dict) and isinstance(row.get("message"), str):
                    records.append({
                        "stream": stream_number, "pid": row.get("pid"),
                        "kind": row.get("error_severity"),
                        "lines": [row["message"]],
                        "position": row.get("cursor_position"),
                        "sqlstate": row.get("state_code"),
                        "statement": row.get("statement"),
                    })
                    stats["jsonRecords"] += 1
                    current = None
                    continue
            match = _HEADER.match(line)
            if match:
                pid = re.search(r"\[(\d+)\]", match[1])
                current = {
                    "stream": stream_number, "pid": pid[1] if pid else None,
                    "kind": match[2], "lines": [match[3]],
                }
                records.append(current)
                stats["headerRecords"] += 1
            elif current is not None and (line.startswith("\t") or not line):
                current["lines"].append(line[1:] if line.startswith("\t") else "")
            elif line:
                # Do not silently drop non-tab continuations: flag this format.
                stats["unrecognizedLines"] += 1
                current = None
    return records, stats


def failing_statements(records, position=POSITION):
    statements = []
    stats = {"syntaxErrors": 0, "positionMatches": 0,
             "associatedStatements": 0, "missingBackendIdentity": 0}
    for index, record in enumerate(records):
        message = "\n".join(record["lines"])
        if record["kind"] != "ERROR" or not (
            re.search(r"\bsyntax error\b", message, re.I)
            or record.get("sqlstate") == "42601"
        ):
            continue
        stats["syntaxErrors"] += 1
        if not (
            str(record.get("position")) == str(position)
            or re.search(r"\bat character " + str(position) + r"\b", message)
        ):
            continue
        stats["positionMatches"] += 1
        if isinstance(record.get("statement"), str):
            statements.append(record["statement"])
            continue
        if record["pid"] is None:
            stats["missingBackendIdentity"] += 1
            continue
        for following in records[index + 1:]:
            if following["stream"] != record["stream"]:
                break
            if following["pid"] != record["pid"]:
                continue
            if following["kind"] in {"ERROR", "FATAL", "PANIC", "LOG"}:
                break
            if following["kind"] == "STATEMENT":
                statements.append("\n".join(following["lines"]))
                break
    stats["associatedStatements"] = len(statements)
    return statements, stats


def normalized(value):
    return value.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")


def correlate(root, statements, position=POSITION):
    candidates, matches = [], []
    for relative_directory in SQL_DIRECTORIES:
        for entry in sorted((root / relative_directory).glob("*.sql")):
            relative = entry.relative_to(root).as_posix()
            path = safe_path(root, relative)
            source = path.read_text("utf-8")
            if len(source) < position:
                continue
            prefix = source[:position - 1]
            revision = re.match(r"([a-z0-9]+_\d+)_", path.stem)
            candidate = {
                "repositoryFilePath": relative,
                "migrationRevision": revision[1] if revision else None,
                "sourceLine": prefix.count("\n") + 1,
                "sourceColumn": position - 1 - prefix.rfind("\n"),
                "statementType": "whole-file SQL batch",
            }
            candidates.append(candidate)
            for statement in statements:
                if normalized(source) == normalized(statement):
                    matches.append({
                        **candidate, "matchConfidence": "exact",
                        "attributionMethod": "same-backend error/statement; full-file equality; "
                        "universal newlines; terminal newlines only removed; "
                        "one-based Unicode character position",
                    })
                    break
    return candidates, matches


def phase_classification(snapshot):
    """Describe committed state, never infer a precise operation from absence."""
    tables = snapshot["tables"]
    if not any(snapshot["schemas"].values()) and not snapshot["markerPresent"]:
        return "CONSISTENT_WITH_INSTALLER_ROLLBACK_NOT_OPERATION_ATTRIBUTION"
    if snapshot.get("ledger") != ["acc01_006"] or snapshot.get(
        "installationMatches"
    ) != [True]:
        return "INCOMPLETE_OR_UNEXPECTED_INSTALLATION_PRESERVE"
    fixtures = snapshot.get("fixturePresence", {})
    if not fixtures.get("actor") or not fixtures.get("operator"):
        return "INSTALLER_COMMITTED_VERIFICATION_OR_FIXTURE_PHASE"
    if not snapshot.get("actorCredentialPresent"):
        return "INCONSISTENT_FIXTURE_CHECKPOINT_PRESERVE"
    if not tables["governance.iam_p01_platform_authorities"] or not snapshot.get(
        "enrollmentPresent"
    ):
        return "FIXTURES_COMMITTED_ENROLLMENT_PHASE"
    if not snapshot.get("enrollmentAuditEventPresent"):
        return "INCONSISTENT_ENROLLMENT_AUDIT_CHECKPOINT_PRESERVE"
    return "ENROLLMENT_COMMITTED_VERIFY_AUDIT_CHAIN_AND_ARTIFACT_PUBLICATION"


def database_snapshot(run, text):
    engine = run.owner_engine()
    value = run.value
    try:
        with engine.connect() as connection:
            try:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                connection.exec_driver_sql("SET LOCAL statement_timeout = '10s'")
                connection.exec_driver_sql("SET LOCAL lock_timeout = '2s'")
                row = connection.exec_driver_sql("""
                    SELECT current_database(),session_user,current_user,
                     current_setting('server_version_num')::integer,
                     (SELECT system_identifier::text FROM pg_control_system()),
                     shobj_description(oid,'pg_database')
                    FROM pg_database WHERE datname=current_database()
                """).one()
                require(tuple(row[:4]) == (
                    DATABASE, "nexus_validation_owner", "nexus_validation_owner", 170007,
                ) and str(row[4]) == str(value["clusterId"])
                    and row[5] in (None, value["marker"]), "LIVE_TARGET_MISMATCH")
                snapshot = {"liveTargetVerified": True, "markerPresent": row[5] is not None}
                snapshot["schemas"] = {
                    name: connection.execute(text(
                        "SELECT to_regnamespace(:name) IS NOT NULL"
                    ), {"name": name}).scalar_one() for name in SCHEMAS
                }
                snapshot["tables"] = {
                    name: connection.execute(text(
                        "SELECT to_regclass(:name) IS NOT NULL"
                    ), {"name": name}).scalar_one() for name in TABLES
                }
                # to_regprocedure rejects a missing schema on some paths; only
                # resolve signatures after the owning namespace is observed.
                snapshot["functions"] = {
                    name: connection.execute(text(
                        "SELECT to_regprocedure(:name) IS NOT NULL"
                    ), {"name": name}).scalar_one()
                    if snapshot["schemas"][name.split(".", 1)[0]] else False
                    for name in SIGNATURES
                }
                if snapshot["tables"]["s02_migrations.alembic_version"]:
                    revisions = connection.exec_driver_sql(
                        "SELECT version_num FROM s02_migrations.alembic_version LIMIT 3"
                    ).scalars().all()
                    snapshot["ledger"] = [
                        item if isinstance(item, str) and re.fullmatch(
                            r"(?:s[0-9]+|fp00[45]|acc01)_[0-9]{3}", item
                        ) else "UNRECOGNIZED_REVISION" for item in revisions
                    ]
                if snapshot["tables"]["acc01_target.installation"]:
                    snapshot["installationMatches"] = connection.execute(text(
                        "SELECT task_id=:task AND cluster_id=:cluster "
                        "FROM acc01_target.installation LIMIT 2"
                    ), {"task": RUN_ID, "cluster": value["clusterId"]}).scalars().all()
                suffix = RUN_ID.removeprefix("nexus-val-")[:20]
                actor, operator = "val-actor-" + suffix, "val-operator-" + suffix
                if snapshot["tables"]["identity.principals"]:
                    snapshot["fixturePresence"] = {
                        kind: connection.execute(text(
                            "SELECT EXISTS(SELECT 1 FROM identity.principals "
                            "WHERE principal_id=:id)"
                        ), {"id": principal}).scalar_one()
                        for kind, principal in (("actor", actor), ("operator", operator))
                    }
                if snapshot["tables"]["identity.credentials"]:
                    snapshot["actorCredentialPresent"] = connection.execute(text(
                        "SELECT EXISTS(SELECT 1 FROM identity.credentials WHERE principal_id=:id)"
                    ), {"id": actor}).scalar_one()
                if snapshot["tables"]["governance.iam_p01_platform_authorities"]:
                    snapshot["enrollmentPresent"] = connection.execute(text(
                        "SELECT EXISTS(SELECT 1 FROM governance.iam_p01_platform_authorities "
                        "WHERE principal_id=:actor AND operator_id=:operator AND status='active')"
                    ), {"actor": actor, "operator": operator}).scalar_one()
                if snapshot["tables"]["audit.events"]:
                    snapshot["enrollmentAuditEventPresent"] = connection.execute(text(
                        "SELECT EXISTS(SELECT 1 FROM audit.events "
                        "WHERE action='identity.management.enroll' AND outcome='succeeded' "
                        "AND principal_id=:operator AND resource_id=:actor)"
                    ), {"actor": actor, "operator": operator}).scalar_one()
                snapshot["phaseClassification"] = phase_classification(snapshot)
                snapshot["canonicalAuditChainVerified"] = False
                return snapshot
            finally:
                connection.rollback()
    finally:
        engine.dispose()


def diagnose(directory):
    report = {"schemaVersion": "iam-p01-h06-read-only-diagnostic-v1",
              "stages": [], "attributions": [], "writesPerformed": False,
              "prepareRetried": False, "cleanupPerformed": False}

    def stage(name, operation):
        try:
            value = operation()
            report["stages"].append({"stage": name, "status": "passed", "result": value})
            return True, value
        except Exception as error:
            # Only locally authored reason codes may be printed.
            reason = str(error) if type(error) is DiagnosticRejected else "OPERATION_FAILED"
            report["stages"].append({
                "stage": name, "status": "failed", "reason": reason,
                **error_metadata(error),
            })
            return False, None

    def dependencies():
        from iam_p01_isolated_owner import IsolatedRun
        from acc01_migrate import _verified_sources
        from isolated_validation_docker import verify_all
        from sqlalchemy import text
        return IsolatedRun, _verified_sources, verify_all, text

    ok, helpers = stage("imports", dependencies)
    # Do not serialize helper objects into JSON.
    if ok:
        report["stages"][-1]["result"] = "required existing modules imported"
    else:
        report["status"] = "BLOCKED_IMPORTS"
        return report
    IsolatedRun, verified_sources, verify_all, text = helpers

    def ownership():
        path = Path(directory).absolute()
        for node in (path, *path.parents):
            require(not node.is_symlink() and not (
                hasattr(node, "is_junction") and node.is_junction()
            ), "RUN_REPARSE_POINT")
        run = IsolatedRun(path)
        require(run.value["runId"] == RUN_ID and run.value["database"] == DATABASE
                and run.value["port"] == PORT
                and run.value["state"] == "VALIDATION_TARGET_ATTESTED",
                "EXACT_FAILED_RUN_REQUIRED")
        require(re.fullmatch(r"[0-9]{16,24}", str(run.value["clusterId"])) is not None
                and str(run.value["clusterId"]) not in {
                    "7720967072081985574", "7720300443366457382",
                }, "RECORDED_CLUSTER_REJECTED")
        return run

    ok, run = stage("ownership-checkpoint", ownership)
    if not ok:
        report["status"] = "BLOCKED_OWNERSHIP"
        return report
    report["stages"][-1]["result"] = "exact preserved run checkpoint verified"
    resources_ok, observed = stage("docker-resource-verification", lambda: verify_all(run.value))
    if not resources_ok:
        report["status"] = "BLOCKED_RESOURCE_VERIFICATION"
        return report
    report["stages"][-1]["result"] = "exact IDs, labels, image and numeric-loopback topology verified"

    def source_pins():
        manifest = safe_path(ROOT, "docs/acc01-iam-p01-source-delta.json")
        require(hashlib.sha256(manifest.read_bytes()).hexdigest()
                == run.value["candidateSha256"], "H05_CANDIDATE_MANIFEST_CHANGED")
        verified_sources()
        return "recorded H05 candidate manifest and existing migration source pins verified"

    source_ok, _ = stage("installer-source-pins", source_pins)

    def logs():
        result = subprocess.run(
            ["docker", "logs", "--timestamps", "--tail", "20000",
             observed["container"]["id"]],
            capture_output=True, timeout=30, check=False,
        )
        require(result.returncode == 0, "DOCKER_LOG_READ_FAILED")
        require(len(result.stdout) + len(result.stderr) <= MAX_LOG_BYTES,
                "LOG_CAPTURE_EXCEEDS_BOUND")
        return [result.stdout.decode("utf-8"), result.stderr.decode("utf-8")]

    logs_ok, streams = stage("bounded-log-read", logs)
    if logs_ok:
        report["stages"][-1]["result"] = {
            "tailLinesRequested": 20000, "rawLogsExcluded": True,
            "captureByteBound": MAX_LOG_BYTES,
        }
        records, parse_stats = parse_logs(streams)
        report["stages"].append({
            "stage": "log-header-and-multiline-parsing", "status": "passed"
            if records else "failed", "result": parse_stats,
            "reason": "HEADERS_RECOGNIZED" if records else "UNSUPPORTED_OR_MISSING_LOG_HEADERS",
        })
        statements, association_stats = failing_statements(records)
        report["stages"].append({
            "stage": "error-statement-association", "status": "passed"
            if statements else "failed", "result": association_stats,
            "reason": "SAME_BACKEND_STATEMENT_FOUND" if statements
            else "NO_ASSOCIATED_STATEMENT_POSSIBLE_TRUNCATION_OR_FORMAT",
        })
        ok, correlation = stage("repository-statement-correlation",
                                lambda: correlate(ROOT, statements))
        if ok:
            candidates, matches = correlation
            report["stages"][-1]["result"] = {
                "positionCandidates": candidates, "exactMatches": len(matches),
                "sourcePinsVerified": source_ok,
                "reason": "EXACT_MATCH" if matches else
                "NO_EXACT_MATCH_STATEMENT_MISSING_TRUNCATED_TRANSFORMED_OR_SOURCE_DRIFT",
            }
            report["stages"][-1]["status"] = "passed" if matches else "failed"
            if source_ok:
                report["attributions"] = matches
    stage("read-only-live-installation-snapshot", lambda: database_snapshot(run, text))
    report["status"] = (
        "ATTRIBUTED_PENDING_REVIEW" if len(report["attributions"]) == 1
        else "ATTRIBUTION_NOT_ESTABLISHED"
    )
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner-run", action="store_true", required=True)
    parser.add_argument("--directory", required=True)
    args = parser.parse_args(argv)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT / "scripts"))
    for relative in (
        "packages/domain/src", "packages/application/src", "packages/persistence/src",
        "packages/identity-adapters/src", "packages/policy-engine/src", "apps/control-plane/src",
    ):
        sys.path.insert(0, str(ROOT / relative))
    report = diagnose(args.directory)
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "ATTRIBUTED_PENDING_REVIEW" else 2


if __name__ == "__main__":
    raise SystemExit(main())
