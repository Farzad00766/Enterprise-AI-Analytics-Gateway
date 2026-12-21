"""Owner-only R09 PostgreSQL regression, integrated before/after guarded Upgrade.

No connection on import. Both modes use READ ONLY transactions on the attested
existing target. Only sanitized digests/counts/booleans are written; never rows,
SQL errors, credentials, session digests or connection strings. No migration or
ledger write is performed here. The normal upgrade runner remains authoritative.
"""

import argparse
import hashlib
import json
from pathlib import Path

from sqlalchemy import URL, text
from sqlalchemy.exc import DBAPIError

from acc01_migrate import (
    _engine, _verified_sources, read_secret, require_attestation,
)
from acc01_org_upgrade import _preconditions, _postconditions
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from eaag_persistence.acc01_target import DEMO_DATABASE, DEMO_MARKER, DEMO_PORT

CONFIRM = "VERIFY-ACC01-ORG-R09-TASK-OWNED-DEMO"
SCHEMA = "acc01-org-r09-pg-regression-v1"
TABLES = (
    ("organization.organizations", ()),
    ("organization.workspaces", ("parent_workspace_id",)),
    ("organization.organization_memberships", ()),
    ("organization.workspace_memberships", ()),
    ("governance.roles", ()),
    ("governance.assignments", ("inheritance_scope",)),
    ("governance.role_permissions", ()),
    ("governance.permissions", ()),
    ("audit.events", ()),
    ("audit.outbox", ()),
    ("audit.platform_chain_state", ()),
)
AUDIT_SIGNATURE = (
    "audit.fp005_append_management(text,text,timestamptz,"
    "text,text,text,text,text,text,text,text,text,text,text,text,text)"
)
ARRAY_QUERY = """
WITH RECURSIVE nodes(workspace_id,parent_workspace_id) AS (
 VALUES ('leaf'::varchar(128),'middle'::varchar(128)),
        ('middle'::varchar(128),'root'::varchar(128)),
        ('root'::varchar(128),NULL::varchar(128))
), chain(workspace_id,parent_workspace_id,depth,path) AS (
 SELECT w.workspace_id,w.parent_workspace_id,1,ARRAY[w.workspace_id]{cast}
 FROM nodes w WHERE w.workspace_id='leaf'
 UNION ALL
 SELECT p.workspace_id,p.parent_workspace_id,c.depth+1,c.path||p.workspace_id
 FROM chain c JOIN nodes p ON p.workspace_id=c.parent_workspace_id
 WHERE c.depth<8 AND NOT (p.workspace_id=ANY(c.path))
)
SELECT workspace_id,depth,path FROM chain ORDER BY depth
"""


def require(value):
    if not value:
        raise AuthorizationDenied("R09 PostgreSQL regression invariant failed")


def array_regression(connection):
    """Actually ask PostgreSQL to reject the original and execute the correction."""
    savepoint = connection.begin_nested()
    observed = None
    try:
        connection.exec_driver_sql(ARRAY_QUERY.format(cast="")).all()
    except DBAPIError as error:
        observed = safe_sqlstate(error)
    finally:
        savepoint.rollback()
    require(observed == "42804")
    rows = connection.exec_driver_sql(
        ARRAY_QUERY.format(cast="::varchar[]")
    ).all()
    require([tuple(row) for row in rows] == [
        ("leaf", 1, ["leaf"]),
        ("middle", 2, ["leaf", "middle"]),
        ("root", 3, ["leaf", "middle", "root"]),
    ])
    return {"originalSqlstate": observed, "correctedRecursiveSteps": len(rows)}


def digest_rows(connection, query, parameters=None):
    """Hash canonical rows locally; never return source rows to evidence."""
    digest = hashlib.sha256()
    count = 0
    for row in connection.execute(text(query), parameters or {}):
        payload = json.dumps(row[0], sort_keys=True, separators=(",", ":"), default=str)
        digest.update(payload.encode("utf-8"))
        digest.update(b"\n")
        count += 1
    return {"count": count, "sha256": digest.hexdigest()}


def snapshot(connection):
    tables = {}
    for table, additive_columns in TABLES:
        # Identifiers are closed source constants, never caller input.
        projection = "to_jsonb(t)"
        for column in additive_columns:
            projection += " - '" + column + "'"
        tables[table] = digest_rows(
            connection,
            "SELECT " + projection + " AS value FROM " + table
            + " t ORDER BY (" + projection + ")::text",
        )
    security = digest_rows(connection, """
      SELECT value FROM (
       SELECT jsonb_build_object('kind','role','name',rolname,'super',rolsuper,
        'inherit',rolinherit,'createRole',rolcreaterole,'createDb',rolcreatedb,
        'login',rolcanlogin,'replication',rolreplication,'bypass',rolbypassrls,
        'config',rolconfig) AS value FROM pg_roles WHERE rolname LIKE 'eaag_%'
       UNION ALL
       SELECT jsonb_build_object('kind','membership','role',r.rolname,
        'member',m.rolname,'admin',a.admin_option)
       FROM pg_auth_members a JOIN pg_roles r ON r.oid=a.roleid
       JOIN pg_roles m ON m.oid=a.member
       WHERE r.rolname LIKE 'eaag_%' OR m.rolname LIKE 'eaag_%'
       UNION ALL
       SELECT jsonb_build_object('kind','table','schema',n.nspname,'name',c.relname,
        'owner',c.relowner,'rls',c.relrowsecurity,'force',c.relforcerowsecurity,
        'acl',c.relacl::text)
       FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
       WHERE n.nspname IN ('organization','governance','audit') AND c.relkind='r'
       UNION ALL
       SELECT jsonb_build_object('kind','policy','row',to_jsonb(p))
       FROM pg_policies p WHERE schemaname IN ('organization','governance','audit')
       UNION ALL
       SELECT jsonb_build_object('kind','column','schema',n.nspname,'table',c.relname,
        'column',a.attname,'acl',a.attacl::text)
       FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
       JOIN pg_namespace n ON n.oid=c.relnamespace
       WHERE n.nspname IN ('organization','governance','audit') AND c.relkind='r'
        AND a.attnum>0 AND NOT a.attisdropped
        AND a.attname NOT IN ('parent_workspace_id','inheritance_scope')
      ) state ORDER BY value::text
    """)
    audit = connection.execute(text("""
      SELECT p.proowner,p.prosecdef,p.proconfig,p.proacl::text,
       pg_get_function_identity_arguments(p.oid),
       has_function_privilege('eaag_fp005_execution_owner',p.oid,'EXECUTE'),
       has_function_privilege('eaag_fp005_management',p.oid,'EXECUTE'),
       has_function_privilege('eaag_fp005_operator',p.oid,'EXECUTE'),
       has_function_privilege('eaag_s03_identity',p.oid,'EXECUTE')
      FROM pg_proc p WHERE p.oid=to_regprocedure(:signature)
    """), {"signature": AUDIT_SIGNATURE}).one()
    require(tuple(audit[-4:]) == (True, False, False, False))
    return {
        "tables": tables,
        "security": security,
        "auditBoundarySha256": hashlib.sha256(
            json.dumps(list(audit), default=str).encode("utf-8")
        ).hexdigest(),
    }


def verify_identity(connection, attestation):
    identity = connection.exec_driver_sql("""
      SELECT current_database(),session_user,current_user,
       current_setting('server_version_num')::integer,
       current_setting('port')::integer,current_setting('listen_addresses'),
       shobj_description(oid,'pg_database'),
       (SELECT system_identifier::text FROM pg_control_system()),
       (SELECT task_id FROM acc01_target.installation),
       current_setting('transaction_read_only')
      FROM pg_database WHERE datname=current_database()
    """).one()
    require(tuple(identity) == (
        DEMO_DATABASE, "acc01_provisioner", "acc01_provisioner", 170007,
        DEMO_PORT, "127.0.0.1", DEMO_MARKER, attestation["clusterId"],
        attestation["taskId"], "on",
    ))


def run(connection, attestation, mode, baseline=None):
    verify_identity(connection, attestation)
    if mode == "before":
        revision, _ = _preconditions(connection, attestation)
        require(revision == "acc01_002")
    else:
        require(
            isinstance(baseline, dict)
            and baseline.get("schemaVersion") == SCHEMA
            and baseline.get("mode") == "before"
            and baseline.get("status") == "passed"
            and baseline.get("taskId") == attestation["taskId"]
            and baseline.get("clusterId") == attestation["clusterId"]
        )
        counts = tuple(
            baseline["snapshot"]["tables"][table]["count"]
            for table, _ in TABLES[:6]
        )
        _postconditions(connection, counts)
        require(connection.exec_driver_sql("""
          SELECT NOT EXISTS(SELECT 1 FROM organization.workspaces
                            WHERE parent_workspace_id IS NOT NULL)
           AND NOT EXISTS(SELECT 1 FROM governance.assignments
                          WHERE inheritance_scope IS DISTINCT FROM 'self')
        """).scalar_one() is True)
    arrays = array_regression(connection)
    state = snapshot(connection)
    if mode == "before":
        require(tuple(state["tables"][table]["count"] for table, _ in TABLES[:6])
                == (2, 2, 2, 2, 4, 4))
    if mode == "after":
        require(state == baseline["snapshot"])
    return {
        "schemaVersion": SCHEMA, "mode": mode, "status": "passed",
        "taskId": attestation["taskId"], "clusterId": attestation["clusterId"],
        "revision": "acc01_002" if mode == "before" else "acc01_004",
        "readOnly": True, "productionAllowed": False,
        "arrayRegression": arrays, "snapshot": state,
        "preserved": mode == "after",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm", required=True, choices=[CONFIRM])
    parser.add_argument("--mode", required=True, choices=["before", "after"])
    parser.add_argument("--attestation", required=True)
    parser.add_argument("--secrets", required=True)
    parser.add_argument("--baseline")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    engine = None
    try:
        attestation = require_attestation(json.loads(Path(args.attestation).read_text("utf-8")))
        _verified_sources()
        output = Path(args.output)
        require(not output.exists() and not output.is_symlink() and output.parent.is_dir())
        require((args.mode == "after") == bool(args.baseline))
        baseline = None
        if args.baseline:
            path = Path(args.baseline)
            require(path.is_file() and not path.is_symlink() and path.stat().st_size < 65536)
            baseline = json.loads(path.read_text("utf-8"))
        secret_dir = Path(args.secrets)
        require(secret_dir.is_dir() and not secret_dir.is_symlink())
        secret = secret_dir / "provisioner_password"
        require(secret.is_file() and not secret.is_symlink())
        engine = _engine(URL.create(
            "postgresql+psycopg", username="acc01_provisioner",
            password=read_secret(secret), host="127.0.0.1",
            port=DEMO_PORT, database=DEMO_DATABASE,
        ))
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                connection.exec_driver_sql("SET LOCAL statement_timeout='10000ms'")
                connection.exec_driver_sql("SET LOCAL lock_timeout='1500ms'")
                record = run(connection, attestation, args.mode, baseline)
            finally:
                transaction.rollback()
        with output.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, indent=2)
            stream.write("\n")
    except Exception:
        raise SystemExit("ACC-01-ORG R09 PostgreSQL regression failed closed") from None
    finally:
        if engine is not None:
            try:
                engine.dispose()
            except Exception:
                pass


if __name__ == "__main__":
    main()
