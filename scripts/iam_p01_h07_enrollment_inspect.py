"""Owner-only READ-ONLY permission inventory on the preserved H06 failed run.

Never invokes enrollment, changes a role, retries Prepare or alters the database.
Only fixed object names, role flags, privilege booleans and counts are emitted.
"""
import argparse
import json
import re
import subprocess

from sqlalchemy import text

from eaag_persistence.acc01_diagnostics import safe_sqlstate
from iam_p01_isolated_owner import IsolatedRun
from isolated_validation import require
from isolated_validation_docker import verify_all

RUN_ID = "nexus-val-a17a9c8cc13d471aae1b9fcd069e79d1"
CANDIDATE = "fd3040cc4884524212366938b535367d32820af327013f68380eec9787b549d6"
ROLES = ("eaag_s02_owner", "eaag_s06_audit_writer", "eaag_fp005_operator",
         "eaag_fp005_management", "eaag_s03_identity")
FUNCTIONS = (
    "governance.iam_p01_enroll_platform(text,text,text,text,timestamptz,text)",
    "audit.fp005_platform_chain_lock()",
    "audit.iam_p01_append_platform(text,text,timestamptz,text,text,text,text,text,text,text,text,text,text,text,text,text)",
    "audit.fp005_platform_chain_advance(bigint,text,text)",
)


def inspect(directory):
    run = IsolatedRun(directory)
    require(run.value["runId"] == RUN_ID and run.value["candidateSha256"] == CANDIDATE,
            "exact-preserved-h06-run-required")
    observed = verify_all(run.value)
    report = {"schemaVersion": "iam-p01-h07-enrollment-inspect-v1",
              "resourceIdentityVerified": True, "readOnly": True,
              "protectedFunctionsInvoked": False, "productionAllowed": False}
    engine = run.owner_engine()
    try:
        with engine.connect() as connection:
            try:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                connection.exec_driver_sql("SET LOCAL statement_timeout = '10s'")
                connection.exec_driver_sql("SET LOCAL lock_timeout = '2s'")
                identity = connection.exec_driver_sql(
                    "SELECT current_database(),session_user,current_user,"
                    "(SELECT system_identifier::text FROM pg_control_system()),"
                    "shobj_description(oid,'pg_database'),current_setting('server_version_num')::integer "
                    "FROM pg_database WHERE datname=current_database()"
                ).one()
                require(tuple(identity) == (
                    run.value["database"], "nexus_validation_owner", "nexus_validation_owner",
                    run.value["clusterId"], run.value["marker"], 170007,
                ), "live-h06-identity-mismatch")
                require(connection.exec_driver_sql(
                    "SELECT task_id,cluster_id FROM acc01_target.installation"
                ).all() == [(RUN_ID, run.value["clusterId"])], "live-installation-mismatch")
                require(connection.exec_driver_sql(
                    "SELECT version_num FROM s02_migrations.alembic_version"
                ).scalars().all() == ["acc01_006"], "live-h06-revision-mismatch")
                report["liveTargetVerified"] = True
                report["roles"] = []
                report["schemaUsage"] = []
                for role in ROLES:
                    flags = connection.execute(text(
                        "SELECT rolcanlogin,rolsuper,rolbypassrls,rolinherit,"
                        "EXISTS(SELECT 1 FROM pg_auth_members WHERE member=r.oid) AS memberships "
                        "FROM pg_roles r WHERE rolname=:role"
                    ), {"role": role}).mappings().one()
                    report["roles"].append({"role": role, **dict(flags)})
                    for schema in ("identity", "governance", "audit"):
                        row = connection.execute(text(
                            "SELECT r.rolname AS owner,"
                            "has_schema_privilege(:role,n.oid,'USAGE') AS usage "
                            "FROM pg_namespace n JOIN pg_roles r ON r.oid=n.nspowner "
                            "WHERE n.nspname=:schema"
                        ), {"role": role, "schema": schema}).mappings().one()
                        report["schemaUsage"].append({"role": role, "schema": schema, **dict(row)})
                report["functions"] = []
                for signature in FUNCTIONS:
                    metadata = connection.execute(text(
                        "SELECT p.oid,r.rolname AS owner,p.prosecdef,"
                        "p.proconfig @> ARRAY['search_path=pg_catalog'] AS fixed_search_path "
                        "FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
                        "WHERE p.oid=to_regprocedure(:signature)"
                    ), {"signature": signature}).mappings().one()
                    row = {"signature": signature, "owner": metadata["owner"],
                           "securityDefiner": metadata["prosecdef"],
                           "fixedSearchPath": metadata["fixed_search_path"], "execute": {}}
                    for role in ROLES:
                        row["execute"][role] = connection.execute(text(
                            "SELECT has_function_privilege(:role,CAST(:oid AS oid),'EXECUTE')"
                        ), {"role": role, "oid": metadata["oid"]}).scalar_one()
                    report["functions"].append(row)
                report["writerTables"] = []
                for table in ("audit.events", "audit.outbox", "audit.platform_chain_state"):
                    row = connection.execute(text(
                        "SELECT c.relrowsecurity AS rls,c.relforcerowsecurity AS force_rls,"
                        "r.rolname AS owner,"
                        "has_table_privilege('eaag_s06_audit_writer',c.oid,'SELECT') AS can_select,"
                        "has_table_privilege('eaag_s06_audit_writer',c.oid,'INSERT') AS can_insert,"
                        "has_table_privilege('eaag_s06_audit_writer',c.oid,'UPDATE') AS can_update "
                        "FROM pg_class c JOIN pg_roles r ON r.oid=c.relowner "
                        "WHERE c.oid=to_regclass(:table)"
                    ), {"table": table}).mappings().one()
                    report["writerTables"].append({"table": table, **dict(row)})
                report["sequenceUsage"] = connection.exec_driver_sql(
                    "SELECT has_sequence_privilege('eaag_s06_audit_writer',"
                    "'audit.audit_sequence','USAGE')"
                ).scalar_one()
                report["platformPolicies"] = [dict(row) for row in connection.exec_driver_sql(
                    "SELECT polname AS name,polcmd::text AS command,polpermissive AS permissive "
                    "FROM pg_policy WHERE polrelid IN ('audit.events'::regclass,'audit.outbox'::regclass) "
                    "AND polname IN ('fp004_platform_writer_read','fp004_platform_writer_insert',"
                    "'fp004_platform_outbox_read','fp004_platform_outbox_insert') ORDER BY polname"
                ).mappings().all()]
                suffix = RUN_ID.removeprefix("nexus-val-")[:20]
                report["rolledBackEnrollmentCounts"] = dict(connection.execute(text(
                    "SELECT (SELECT count(*) FROM governance.iam_p01_platform_authorities "
                    "WHERE principal_id=:actor) AS authorities,"
                    "(SELECT count(*) FROM audit.events WHERE action='identity.management.enroll' "
                    "AND resource_id=:actor) AS events,"
                    "(SELECT count(*) FROM audit.outbox o JOIN audit.events e USING(audit_event_id) "
                    "WHERE e.action='identity.management.enroll' AND e.resource_id=:actor) AS outbox"
                ), {"actor": "val-actor-" + suffix}).mappings().one())
            finally:
                connection.rollback()
    finally:
        engine.dispose()
    # Read existing server logs in memory; never print a log line or SQL token.
    logs = subprocess.run(
        ["docker", "logs", "--tail", "2000", observed["container"]["id"]],
        capture_output=True, timeout=30, check=False,
    )
    report["logReadSucceeded"] = logs.returncode == 0
    require(len(logs.stdout) + len(logs.stderr) <= 8 * 1024 * 1024, "log-size-bound")
    report["auditSchemaPermissionErrors"] = sum(
        len(re.findall(rb"permission denied for schema audit\b", stream, re.I))
        for stream in (logs.stdout, logs.stderr)
    )
    report["rawLogsExcluded"] = True
    report["rootAuditNamespaceDenied"] = any(
        row["role"] == "eaag_s02_owner" and row["schema"] == "audit" and not row["usage"]
        for row in report["schemaUsage"]
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner-run", action="store_true", required=True)
    parser.add_argument("--directory", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.directory), indent=2))
    except Exception as error:
        print(json.dumps({"status": "inspect-failed", "category": type(error).__name__,
                          "sqlstate": safe_sqlstate(error), "rawExceptionExcluded": True}))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
