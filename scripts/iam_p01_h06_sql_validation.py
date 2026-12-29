"""Owner-only H06 parser/capability regressions on a NEW attested isolated target.

No provisioning, migration or business writes. Every SQL transaction is read-only.
The preserved H05 failure target is explicitly refused.
"""
import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import URL, text
from sqlalchemy.exc import DBAPIError

from acc01_migrate import ROOT, _engine, read_secret
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from iam_p01_isolated_owner import IsolatedRun, p01_candidate_identity
from isolated_validation import require
from isolated_validation_docker import verify_all


def receipt_guard(source):
    start = source.index("IF actor IS NULL OR selected IS DISTINCT FROM")
    terminator = "OR NOT governance.iam_p01_has_permission(p_digest,org,ws,p_permission) THEN"
    end = source.index(terminator, start) + len(terminator)
    return source[start:end]


def parser_block(guard):
    return (
        "DO $h06_parser$ DECLARE actor text; selected jsonb; org text; ws text; "
        "p_receipt jsonb; p_permission text; p_digest text; BEGIN "
        + guard + " NULL; END IF; END $h06_parser$;"
    )


def legacy_guard(guard):
    return guard.replace("(CASE", "CASE").replace(
        "'workspaceId',ws) END)", "'workspaceId',ws) END"
    ).replace("p_receipt->>'action' END)", "p_receipt->>'action' END")


def validate(directory):
    run = IsolatedRun(directory)
    require(run.value["runId"] != "nexus-val-65c925595cbb4ed9a0cc12e384aa9edf",
            "h05-target-preserved")
    require(run.value["runId"] != "nexus-val-a17a9c8cc13d471aae1b9fcd069e79d1",
            "h06-target-preserved")
    require(run.value["runId"] != "nexus-val-dd4f7d666d774e22b32e49ea444e3a64",
            "h07-target-preserved")
    require(run.value["candidateSha256"] == p01_candidate_identity(), "h06-candidate-required")
    require(run.value.get("revision") == "acc01_008"
            and run.value.get("prepareCheckpoint") in {
                "artifacts-published", "upgraded-to-008",
            }, "h08-prepared-target-required")
    verify_all(run.value)
    run.reattest()
    source = (ROOT / "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql").read_text("utf-8")
    guard = receipt_guard(source)
    require(guard != legacy_guard(guard), "parser-regression-missing-correction")
    checks = []
    engine = run.owner_engine()
    try:
        for name, sql, expected in (
            ("legacy-case-if-rejected", parser_block(legacy_guard(guard)), "42601"),
            ("successor-case-if-accepted", parser_block(guard), None),
        ):
            with engine.connect() as connection:
                try:
                    connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                    try:
                        connection.exec_driver_sql(sql)
                    except DBAPIError as error:
                        require(expected is not None and safe_sqlstate(error) == expected,
                                "parser-regression-unexpected-sqlstate")
                    else:
                        require(expected is None, "legacy-parser-defect-not-reproduced")
                finally:
                    connection.rollback()
            checks.append(name)
        with engine.connect() as connection:
            try:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                for signature, owner in (
                    ("audit.iam_p01_append_platform(text,text,timestamptz,text,text,text,text,text,text,text,text,text,text,text,text,text)",
                     "eaag_s06_audit_writer"),
                    ("audit.iam_p01_append_scoped(text,text,timestamptz,text,text,text,text,text,text,text,text,text)",
                     "eaag_s06_audit_writer"),
                    ("organization.iam_p01_workspace_effective(text,text)", "eaag_s051_organization_read"),
                    ("organization.iam_p01_eligible_scopes(text,text,text,text,integer,integer)",
                     "eaag_s051_organization_read"),
                ):
                    row = connection.execute(text(
                        "SELECT r.rolname,p.prosecdef,r.rolcanlogin,r.rolsuper,r.rolbypassrls,"
                        "r.rolinherit FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
                        "WHERE p.oid=to_regprocedure(:signature)"
                    ), {"signature": signature}).one()
                    require(tuple(row) == (owner, True, False, False, False, False),
                            "h06-capability-owner-envelope")
                require(connection.exec_driver_sql(
                    "SELECT bool_and(relrowsecurity AND relforcerowsecurity) FROM pg_class "
                    "WHERE oid IN ('organization.organizations'::regclass,"
                    "'organization.workspaces'::regclass,'organization.organization_memberships'::regclass,"
                    "'organization.workspace_memberships'::regclass)"
                ).scalar_one() is True, "h06-force-rls")
                require(connection.exec_driver_sql(
                    "SELECT count(*)=2 AND bool_and(c.relrowsecurity AND c.relowner<>r.oid) "
                    "FROM pg_class c CROSS JOIN pg_roles r "
                    "WHERE c.oid IN ('audit.events'::regclass,'audit.outbox'::regclass) "
                    "AND r.rolname='eaag_s06_audit_writer'"
                ).scalar_one() is True, "audit-nonowner-rls-envelope")
                checks.append("owning-capability-and-force-rls-envelope")
            finally:
                connection.rollback()
    finally:
        engine.dispose()
    for role in ("eaag_s03_identity", "eaag_fp005_management", "eaag_fp005_operator"):
        engine = _engine(URL.create(
            "postgresql+psycopg", username=role,
            password=read_secret(run.credentials / role), host="127.0.0.1",
            port=run.value["port"], database=run.value["database"],
        ))
        try:
            for signature, statement in (
                ("organization.iam_p01_organization_active(text)",
                 "SELECT organization.iam_p01_organization_active('h06-foreign-org')"),
                ("audit.iam_p01_scoped_head(text)",
                 "SELECT audit.iam_p01_scoped_head('h06-foreign-org')"),
                ("organization.iam_p01_subject_organizations(text,text,text)",
                 "SELECT organization.iam_p01_subject_organizations(NULL,'h06-foreign-user','identity.suspend')"),
            ):
                with engine.connect() as connection:
                    try:
                        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                        require(connection.execute(text(
                            "SELECT has_function_privilege(current_user,:signature,'EXECUTE')"
                        ), {"signature": signature}).scalar_one() is False,
                                "h06-private-helper-execute-grant")
                        try:
                            connection.exec_driver_sql(statement)
                        except DBAPIError as error:
                            require(safe_sqlstate(error) == "42501", "h06-private-helper-denial")
                        else:
                            require(False, "h06-private-helper-exposed")
                    finally:
                        connection.rollback()
            checks.append(role + "-private-foreign-helper-denied")
        finally:
            engine.dispose()
    from iam_p01_h08_sql_validation import validate_h08
    h08 = validate_h08(run)
    return {"schemaVersion": "iam-p01-h08-sql-regression-v1", "passed": True,
            "runId": run.value["runId"], "candidateSha256": run.value["candidateSha256"],
            "revision": run.value["revision"],
            "checks": checks, "h08": h08, "readOnly": True, "productionAllowed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner-run", action="store_true", required=True)
    parser.add_argument("--directory", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(validate(args.directory), indent=2))
    except Exception as error:
        print(json.dumps({"passed": False, "category": type(error).__name__,
                          "sqlstate": safe_sqlstate(error), "rawExceptionExcluded": True}))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
