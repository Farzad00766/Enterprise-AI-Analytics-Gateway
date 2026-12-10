"""User-operated isolated audit validation stages. No work occurs on import; no Docker calls."""

import argparse
import hashlib
import json
import os
import re
import secrets
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from eaag_persistence.configuration import DATABASE, MARKER, TestDatabase, verify_target
from psycopg import sql
from sqlalchemy import Connection, create_engine, text

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".slice02-test"
OWNERS = ("eaag_s06_audit_writer", "eaag_s06_audit_reader", "eaag_s06_audit_delivery")
LOGINS = {
    "audit": "eaag_s06_audit",
    "audit_read": "eaag_s06_read",
    "audit_delivery": "eaag_s06_dispatch",
}
SOURCES = (
    "infrastructure/database/migrations/versions/s06_001_audit.py",
    "infrastructure/database/migrations/versions/s06_001_audit.sql",
    "scripts/audit_validation.py",
    "packages/persistence/src/eaag_persistence/audit.py",
    "packages/persistence/src/eaag_persistence/configuration.py",
    "packages/application/src/eaag_application/audit/service.py",
    "tests/integration/audit/test_audit_postgresql.py",
    "scripts/run_slice06_tests.py",
    "scripts/run_audit_validation.ps1",
)


def fingerprints() -> dict[str, str]:
    return {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in SOURCES}


def load_config() -> dict[str, Any]:
    value: dict[str, Any] = json.loads((STATE / "connections.json").read_text())
    if value.get("marker") != MARKER:
        raise ValueError("Invalid local marker")
    return value


def revision(connection: Connection) -> str:
    return str(
        connection.execute(
            text("SELECT version_num FROM s02_migrations.alembic_version")
        ).scalar_one()
    )


def snapshot(connection: Connection) -> dict[str, Any]:
    """Complete bounded row hashes, never row contents; includes audit on repeat runs."""
    tables = connection.execute(
        text(
            "SELECT schemaname,tablename FROM pg_tables WHERE schemaname IN "
            "('organization','identity','governance','s03_test','s04_test','s041_test',"
            "'audit','s06_test') "
            "ORDER BY schemaname,tablename"
        )
    ).all()
    result: dict[str, Any] = {}
    for schema, table in tables:
        # Identifiers come from pg_catalog, are quoted by the dialect, never user parameters.
        q = connection.dialect.identifier_preparer.quote
        rows = connection.execute(
            text(f"SELECT to_jsonb(t) FROM {q(schema)}.{q(table)} t LIMIT 100001")
        )
        hashes = [
            hashlib.sha256(json.dumps(row[0], sort_keys=True, default=str).encode()).hexdigest()
            for row in rows
        ]
        if len(hashes) > 100000:
            raise ValueError("Snapshot capacity exceeded")
        result[f"{schema}.{table}"] = {
            "count": len(hashes),
            "sha256": hashlib.sha256("".join(sorted(hashes)).encode()).hexdigest(),
        }
    return result


def security_snapshot(connection: Connection) -> str:
    rows = connection.execute(
        text(
            "SELECT n.nspname,c.relname,c.relacl::text,c.relrowsecurity,c.relforcerowsecurity,"
            "pg_get_userbyid(c.relowner) FROM pg_class c "
            "JOIN pg_namespace n ON n.oid=c.relnamespace "
            "WHERE n.nspname IN ('identity','organization','governance') ORDER BY 1,2"
        )
    ).all()
    roles = connection.execute(
        text(
            "SELECT rolname,rolsuper,rolinherit,rolcreaterole,rolcreatedb,rolcanlogin,rolbypassrls "
            "FROM pg_roles WHERE rolname LIKE 'eaag_%' AND rolname NOT LIKE 'eaag_s06_%' ORDER BY 1"
        )
    ).all()
    policies = connection.execute(
        text(
            "SELECT schemaname,tablename,policyname,roles::text,cmd,qual,with_check "
            "FROM pg_policies "
            "WHERE schemaname IN ('identity','organization','governance') ORDER BY 1,2,3"
        )
    ).all()
    functions = connection.execute(
        text(
            "SELECT n.nspname,p.proname,p.proacl::text,p.proconfig,pg_get_userbyid(p.proowner) "
            "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
            "WHERE n.nspname IN ('identity','organization','governance') ORDER BY 1,2,p.oid"
        )
    ).all()
    members = connection.execute(
        text(
            "SELECT a.rolname,b.rolname,m.admin_option FROM pg_auth_members m "
            "JOIN pg_roles a ON a.oid=m.roleid JOIN pg_roles b ON b.oid=m.member "
            "WHERE a.rolname NOT LIKE 'eaag_s06_%' AND b.rolname NOT LIKE 'eaag_s06_%' ORDER BY 1,2"
        )
    ).all()
    return hashlib.sha256(
        repr([list(rows), list(roles), list(policies), list(functions), list(members)]).encode()
    ).hexdigest()


def inspect_roles(
    connection: Connection,
    data: dict[str, Any],
    *,
    complete: bool,
    pending_keys: frozenset[str] = frozenset(),
) -> None:
    rows = connection.execute(
        text(
            "SELECT rolname,rolcanlogin,rolinherit,rolsuper,rolbypassrls,rolcreatedb,rolcreaterole "
            "FROM pg_roles WHERE rolname LIKE 'eaag_s06_%'"
        )
    ).all()
    present = {row[0] for row in rows}
    if present - set(OWNERS) - set(LOGINS.values()):
        raise ValueError("Unknown audit role")
    if complete and present != set(OWNERS) | set(LOGINS.values()):
        raise ValueError("Incomplete audit roles")
    for role, login, *unsafe in rows:
        if bool(login) != (role in LOGINS.values()) or any(unsafe):
            raise ValueError("Unsafe audit role")
    members = connection.execute(
        text(
            "SELECT 1 FROM pg_auth_members m JOIN pg_roles a ON a.oid=m.roleid "
            "JOIN pg_roles b ON b.oid=m.member WHERE a.rolname LIKE 'eaag_s06_%' "
            "OR b.rolname LIKE 'eaag_s06_%'"
        )
    ).all()
    if members:
        raise ValueError("Unexpected audit membership")
    for key, role in LOGINS.items():
        if (role in present) != (key in data) and not (
            role not in present and key in pending_keys and key in data
        ):
            raise ValueError("Role/config mismatch; preserve credentials and investigate")
        if key in data:
            url = TestDatabase(data[key], MARKER).parsed()
            if url.username != role or url.port != 55432:
                raise ValueError("Unexpected audit target")


def verify_privileges(connection: Connection) -> dict[str, Any]:
    """Reject direct table/DDL access and owner memberships; check exact capability callers."""
    inspect_roles(connection, load_config(), complete=True)
    expected = {
        "append_event": {LOGINS["audit"]},
        "append_head": {LOGINS["audit"]},
        "read_event": {LOGINS["audit_read"]},
        "delivery_row": {LOGINS["audit_read"]},
        "counts": set(LOGINS.values()),
        "pending_events": {LOGINS["audit_delivery"]},
        "transition": {LOGINS["audit_delivery"]},
        "recover": {LOGINS["audit_delivery"]},
    }
    functions = connection.execute(
        text(
            "SELECT p.oid,p.proname,pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig "
            "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='audit'"
        )
    ).all()
    if {r[1] for r in functions} != set(expected) | {"require_scope"}:
        raise ValueError("Unexpected audit function set")
    tables = connection.execute(
        text(
            "SELECT c.relname,c.relrowsecurity,pg_get_userbyid(c.relowner) FROM pg_class c "
            "JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='audit' AND c.relkind='r'"
        )
    ).all()
    if {r[0] for r in tables} != {"events", "outbox", "claim_ids"} or any(
        not r[1] or r[2] != "eaag_s02_migrator" for r in tables
    ):
        raise ValueError("Unexpected audit table ownership or RLS")
    for oid, name, owner, definer, config in functions:
        if name == "require_scope":
            if owner != "eaag_s02_migrator" or definer or config != ["search_path=pg_catalog"]:
                raise ValueError("Unsafe scope helper")
            acl = connection.execute(
                text(
                    "SELECT a.grantee,a.privilege_type FROM pg_proc p, "
                    "LATERAL aclexplode(p.proacl) a WHERE p.oid=:oid"
                ),
                {"oid": oid},
            ).all()
            if any(grantee == 0 or privilege != "EXECUTE" for grantee, privilege in acl):
                raise ValueError("Unsafe scope helper grant")
            continue
        target_owner = (
            OWNERS[0]
            if name in {"append_event", "append_head"}
            else OWNERS[2]
            if name in {"pending_events", "transition", "recover"}
            else OWNERS[1]
        )
        if owner != target_owner or not definer or config != ["search_path=pg_catalog"]:
            raise ValueError("Unsafe capability owner/search path")
        callers = connection.execute(
            text(
                "SELECT pg_get_userbyid(a.grantee),a.privilege_type,a.is_grantable "
                "FROM pg_proc p,LATERAL aclexplode(p.proacl) a WHERE p.oid=:oid"
            ),
            {"oid": oid},
        ).all()
        if any(
            caller not in expected[name] | {owner}
            or privilege != "EXECUTE"
            or (grantable and caller != owner)
            for caller, privilege, grantable in callers
        ):
            raise ValueError("Unexpected audit function caller")
        public = connection.execute(
            text(
                "SELECT EXISTS(SELECT 1 FROM pg_proc p, LATERAL aclexplode(p.proacl) a "
                "WHERE p.oid=:oid AND a.grantee=0 AND a.privilege_type='EXECUTE')"
            ),
            {"oid": oid},
        ).scalar_one()
        if public:
            raise ValueError("Public audit execution")
        for role in LOGINS.values():
            granted = connection.execute(
                text("SELECT has_function_privilege(:role,:oid,'EXECUTE')"),
                {"role": role, "oid": oid},
            ).scalar_one()
            if bool(granted) != (role in expected[name]):
                raise ValueError("Unexpected capability grant")
    for role in (*OWNERS, *LOGINS.values()):
        if connection.execute(
            text("SELECT has_schema_privilege(:r,'audit','CREATE')"), {"r": role}
        ).scalar_one():
            raise ValueError("Unexpected audit DDL")
    for role in LOGINS.values():
        for table in ("events", "outbox", "claim_ids"):
            for privilege in (
                "SELECT",
                "INSERT",
                "UPDATE",
                "DELETE",
                "TRUNCATE",
                "REFERENCES",
                "TRIGGER",
            ):
                if connection.execute(
                    text("SELECT has_table_privilege(:r,:t,:p)"),
                    {"r": role, "t": f"audit.{table}", "p": privilege},
                ).scalar_one():
                    raise ValueError("Direct audit runtime table privilege")
    return {
        "capabilities": sorted(expected),
        "directRuntimeTableAccess": False,
        "ownerMemberships": False,
        "publicExecute": False,
    }


def save_private(data: dict[str, Any], tag: str) -> None:
    original = STATE / "connections.json"
    backup = STATE / f"connections-audit-{tag}.backup"
    with backup.open("xb") as file:
        file.write(original.read_bytes())
    temporary = STATE / "connections-audit-staged.json"
    with temporary.open("x", encoding="utf-8") as file:
        file.write(json.dumps(data, indent=2))
    os.chmod(temporary, 0o600)
    os.chmod(backup, 0o600)
    os.replace(temporary, original)


def provision(data: dict[str, Any], tag: str) -> None:
    parsed = TestDatabase(data["migrator"], MARKER).parsed()
    if parsed.port != 55432:
        raise ValueError("Unexpected isolated port")
    admin = create_engine(
        parsed.set(
            username="eaag_s02_admin", password=(STATE / "admin-password").read_text().strip()
        ),
        hide_parameters=True,
        echo=False,
    )
    pending_path = STATE / "audit-pending.json"
    pending = json.loads(pending_path.read_text()) if pending_path.exists() else {}
    merged = dict(data)
    for key, value in pending.items():
        if key not in LOGINS or (key in data and data[key] != value):
            raise ValueError("Pending credentials conflict; no rotation authorized")
        merged[key] = value
    verified_admin = False
    transfer_granted = False
    try:
        with admin.connect() as c:
            identity = c.execute(
                text(
                    "SELECT current_database(),session_user,current_user,"
                    "shobj_description(oid,'pg_database') FROM pg_database "
                    "WHERE datname=current_database()"
                )
            ).one()
            if tuple(identity) != (DATABASE, "eaag_s02_admin", "eaag_s02_admin", MARKER):
                raise ValueError("Invalid provisioning identity")
            verified_admin = True
            inspect_roles(
                c, merged, complete=False, pending_keys=frozenset(set(pending) - set(data))
            )
        for key, role in LOGINS.items():
            if key not in merged:
                merged[key] = parsed.set(
                    username=role, password=secrets.token_hex(24)
                ).render_as_string(hide_password=False)
        if not pending_path.exists():
            with pending_path.open("x", encoding="utf-8") as file:
                file.write(json.dumps({key: merged[key] for key in LOGINS}))
            os.chmod(pending_path, 0o600)
        with admin.begin() as c:
            existing = set(
                c.execute(
                    text("SELECT rolname FROM pg_roles WHERE rolname LIKE 'eaag_s06_%'")
                ).scalars()
            )
            driver = c.connection.driver_connection
            if driver is None:
                raise ValueError("Provisioning connection unavailable")
            for role in (*OWNERS, *LOGINS.values()):
                if role not in existing:
                    mode = "LOGIN" if role in LOGINS.values() else "NOLOGIN"
                    query = sql.SQL(
                        "CREATE ROLE {} " + mode + " NOINHERIT NOSUPERUSER NOBYPASSRLS "
                        "NOCREATEDB NOCREATEROLE"
                    ).format(sql.Identifier(role))
                    if mode == "LOGIN":
                        key = next(k for k, v in LOGINS.items() if v == role)
                        password = TestDatabase(merged[key], MARKER).parsed().password
                        query += sql.SQL(" PASSWORD {}").format(sql.Literal(password))
                    driver.execute(query)
                driver.execute(
                    sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                        sql.Identifier(DATABASE), sql.Identifier(role)
                    )
                )
            for role in OWNERS:
                driver.execute(
                    sql.SQL("GRANT {} TO eaag_s02_migrator").format(sql.Identifier(role))
                )
        transfer_granted = True
        # The pending file preserves newly created credentials if migration/config update fails.
        engine = TestDatabase(merged["migrator"], MARKER).engine()
        try:
            with engine.begin() as c:
                config = Config(str(ROOT / "infrastructure/database/migrations/alembic.ini"))
                config.attributes.update(connection=c, audit_candidate_validation="slice062-v1")
                command.upgrade(config, "s06_001")
                # Fixture table has no deletion/DDL capability for audit runtime; all rows retained.
                c.execute(text("CREATE SCHEMA IF NOT EXISTS s06_test"))
                c.execute(
                    text(
                        "CREATE TABLE IF NOT EXISTS s06_test.mutations "
                        "(operation_id varchar(128) PRIMARY KEY,"
                        "organization_id varchar(128) NOT NULL,"
                        "value integer NOT NULL CHECK(value>0))"
                    )
                )
                c.execute(text("REVOKE ALL ON SCHEMA s06_test FROM PUBLIC"))
                c.execute(text("GRANT USAGE ON SCHEMA s06_test TO eaag_s06_audit"))
                c.execute(text("GRANT INSERT,SELECT ON s06_test.mutations TO eaag_s06_audit"))
                c.execute(text("ALTER TABLE s06_test.mutations ENABLE ROW LEVEL SECURITY"))
                exists = c.execute(
                    text(
                        "SELECT EXISTS(SELECT 1 FROM pg_policies WHERE "
                        "schemaname='s06_test' AND tablename='mutations' "
                        "AND policyname='fixture_scope')"
                    )
                ).scalar_one()
                if not exists:
                    c.execute(
                        text(
                            "CREATE POLICY fixture_scope ON s06_test.mutations "
                            "TO eaag_s06_audit USING(organization_id="
                            "nullif(current_setting('eaag.organization_id',true),'')) "
                            "WITH CHECK(organization_id="
                            "nullif(current_setting('eaag.organization_id',true),''))"
                        )
                    )
        finally:
            engine.dispose()
    finally:
        # Revoke temporary transfer membership even when migration fails; do not broaden on repeat.
        if verified_admin and transfer_granted:
            with admin.begin() as c:
                driver = c.connection.driver_connection
                if driver is None:
                    raise ValueError("Provisioning connection unavailable")
                for role in OWNERS:
                    if c.execute(
                        text("SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=:r)"), {"r": role}
                    ).scalar_one():
                        driver.execute(
                            sql.SQL("REVOKE {} FROM eaag_s02_migrator").format(sql.Identifier(role))
                        )
        admin.dispose()
    if any(data.get(k) != merged[k] for k in LOGINS):
        save_private(merged, tag)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage", choices=("preflight", "provision", "verify", "repeat", "capture"), required=True
    )
    parser.add_argument("--tag", required=True)
    parser.add_argument("--reviewed")
    parser.add_argument("--authorize-migration", action="store_true")
    parser.add_argument("--authorize-fixtures", action="store_true")
    args = parser.parse_args()
    for tag in (args.tag, args.reviewed):
        if tag is not None and re.fullmatch("[a-z][a-z0-9-]{0,47}", tag) is None:
            parser.error("Invalid evidence tag")
    if args.stage != "preflight" and args.reviewed is None:
        parser.error("Reviewed preceding evidence required")
    if args.stage in {"provision", "repeat"} and not (
        args.authorize_migration and args.authorize_fixtures
    ):
        parser.error("Explicit migration and synthetic fixture setup authorization required")
    output = ROOT / f"docs/slice-06-2-user-{args.tag}.json"
    with output.open("x", encoding="utf-8") as report:
        result: dict[str, Any] = {
            "stage": args.stage,
            "passed": False,
            "postgresqlTestsExecuted": False,
        }
        try:
            source = fingerprints()
            if args.reviewed:
                prior = json.loads(
                    (ROOT / f"docs/slice-06-2-user-{args.reviewed}.json").read_text()
                )
                allowed = {
                    "provision": {"preflight"},
                    "verify": {"provision", "repeat"},
                    "repeat": {"verify", "capture"},
                }
                if args.stage == "capture":
                    valid = (
                        prior.get("exitCode") == 0
                        and prior.get("testsRun", 0) > 0
                        and not prior.get("failures")
                        and not prior.get("errors")
                        and not prior.get("skipped")
                        and prior.get("sources") == source
                        and "--postgresql" in prior.get("command", "")
                    )
                else:
                    valid = (
                        prior.get("passed")
                        and prior.get("stage") in allowed[args.stage]
                        and prior.get("sources") == source
                    )
                if not valid:
                    raise ValueError("Preceding evidence not valid for this stage/source")
            data = load_config()
            engine = TestDatabase(data["migrator"], MARKER).engine()
            try:
                verify_target(engine, "eaag_s02_migrator")
                with engine.connect() as c:
                    c.execute(text("SET TRANSACTION READ ONLY"))
                    before_revision = revision(c)
                    if before_revision not in (
                        {"s051_001"}
                        if args.stage == "preflight"
                        else {"s051_001", "s06_001"}
                        if args.stage == "provision"
                        else {"s06_001"}
                    ):
                        raise ValueError("Unexpected migration revision")
                    # Pending private recovery state never permits credential rotation.
                    inspect_data = dict(data)
                    pending_keys: frozenset[str] = frozenset()
                    if (STATE / "audit-pending.json").exists():
                        pending = json.loads((STATE / "audit-pending.json").read_text())
                        if any(
                            k not in LOGINS or (k in data and data[k] != v)
                            for k, v in pending.items()
                        ):
                            raise ValueError("Conflicting pending credentials")
                        pending_keys = frozenset(set(pending) - set(data))
                        inspect_data.update(pending)
                    inspect_roles(
                        c,
                        inspect_data,
                        complete=args.stage in {"verify", "repeat", "capture"},
                        pending_keys=pending_keys,
                    )
                    before = snapshot(c)
                    if args.stage == "preflight" and any(
                        k.startswith(("audit.", "s06_test.")) for k in before
                    ):
                        raise ValueError("Unledgered audit/fixture objects present; stop")
                    if (
                        args.reviewed
                        and args.stage != "capture"
                        and any(before.get(k) != v for k, v in prior["afterSnapshot"].items())
                    ):
                        raise ValueError("Data changed since reviewed evidence; stop")
                    security = security_snapshot(c)
                if args.stage in {"provision", "repeat"}:
                    provision(data, args.tag)
                with engine.connect() as c:
                    c.execute(text("SET TRANSACTION READ ONLY"))
                    after = snapshot(c)
                    if (
                        any(after.get(k) != v for k, v in before.items())
                        or security_snapshot(c) != security
                    ):
                        raise ValueError("Existing data/security boundary changed")
                    after_revision = revision(c)
                    privileges = verify_privileges(c) if after_revision == "s06_001" else {}
                result.update(
                    passed=True,
                    sources=source,
                    fromRevision=before_revision,
                    toRevision=after_revision,
                    existingDataPreserved=True,
                    existingSecurityPreserved=True,
                    beforeSnapshot=before,
                    afterSnapshot=after,
                    privileges=privileges,
                )
            finally:
                engine.dispose()
        except Exception:
            result.update(reason="validation-stage-failed-stop-inspect-locally")
        report.write(json.dumps(result, indent=2) + "\n")
    print(
        "Audit validation stage evidence saved; inspect before separately authorizing another stage"
    )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
