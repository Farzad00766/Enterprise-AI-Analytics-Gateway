"""User-operated read-only, allowlisted coordination privilege diagnostics; no mutation."""

import argparse
import json
import sys
from pathlib import Path

from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from provision_slice02 import load_config
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-disposable", action="store_true", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    if (
        output.parent != ROOT / "docs"
        or not output.name.startswith("slice-04-1-remediation-")
        or output.exists()
    ):
        parser.error("Choose a fresh docs/slice-04-1-remediation-*.json output")
    engine = TestDatabase(load_config()["migrator"], MARKER).engine()
    try:
        verify_target(engine, "eaag_s02_migrator")
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            revision = connection.execute(
                text("SELECT version_num FROM s02_migrations.alembic_version")
            ).scalar_one()
            functions = {}
            for name in (
                "identity.disable_coordinated(text,text,bigint)",
                "governance.lock_subject_organizations(text)",
                "governance.assert_subject_continuity(text)",
                "identity.principal_eligibility(text)",
                "organization.valid_identifier(text)",
                "identity.managed_disable_guard()",
                "governance.initial_subject_guard()",
            ):
                row = (
                    connection.execute(
                        text(
                            "SELECT pg_get_userbyid(proowner) AS owner,"
                            "prosecdef AS security_definer,"
                            "coalesce(proconfig=ARRAY['search_path=pg_catalog'],false) "
                            "AS fixed_search_path "
                            "FROM pg_proc WHERE oid=to_regprocedure(:name)"
                        ),
                        {"name": name},
                    )
                    .mappings()
                    .one()
                )
                functions[name] = dict(row)
            checks = {}
            for role, name in (
                ("eaag_s041_coordination", "identity.disable_coordinated(text,text,bigint)"),
                ("eaag_s041_identity_cap", "organization.valid_identifier(text)"),
                ("eaag_s041_identity_cap", "governance.lock_subject_organizations(text)"),
                ("eaag_s041_identity_cap", "governance.assert_subject_continuity(text)"),
                ("eaag_s041_governance_cap", "identity.principal_eligibility(text)"),
                ("eaag_s02_runtime", "identity.disable_coordinated(text,text,bigint)"),
                ("eaag_s04_access", "identity.disable_coordinated(text,text,bigint)"),
            ):
                checks[role + " -> " + name] = connection.execute(
                    text("SELECT has_function_privilege(:role,:name,'EXECUTE')"),
                    {"role": role, "name": name},
                ).scalar_one()
            columns = {}
            for table, column, privilege in (
                ("identity.principals", "principal_id", "SELECT"),
                ("identity.principals", "principal_type", "SELECT"),
                ("identity.principals", "status", "SELECT"),
                ("identity.principals", "version", "SELECT"),
                ("identity.principals", "status", "UPDATE"),
                ("identity.principals", "version", "UPDATE"),
                ("identity.sessions", "principal_id", "SELECT"),
                ("identity.sessions", "revoked", "UPDATE"),
            ):
                columns[table + "." + column + ":" + privilege] = connection.execute(
                    text(
                        "SELECT has_column_privilege('eaag_s041_identity_cap',"
                        ":table,:column,:privilege)"
                    ),
                    {"table": table, "column": column, "privilege": privilege},
                ).scalar_one()
            schemas = {
                schema: connection.execute(
                    text("SELECT has_schema_privilege('eaag_s041_identity_cap',:schema,'USAGE')"),
                    {"schema": schema},
                ).scalar_one()
                for schema in ("identity", "organization", "governance")
            }
            constraint_dependency = connection.execute(
                text(
                    "SELECT EXISTS(SELECT 1 FROM pg_depend d "
                    "JOIN pg_constraint c ON c.oid=d.objid AND d.classid='pg_constraint'::regclass "
                    "WHERE c.conrelid='identity.principals'::regclass AND c.contype='c' "
                    "AND d.refclassid='pg_proc'::regclass "
                    "AND d.refobjid='organization.valid_identifier(text)'::regprocedure)"
                )
            ).scalar_one()
            roles = [
                dict(row)
                for row in connection.execute(
                    text(
                        "SELECT rolname,rolsuper,rolbypassrls,rolcreaterole,"
                        "rolcreatedb,rolcanlogin "
                        "FROM pg_roles WHERE rolname IN ('eaag_s041_coordination',"
                        "'eaag_s041_identity_cap','eaag_s041_governance_cap') ORDER BY rolname"
                    )
                ).mappings()
            ]
            rls = [
                dict(row)
                for row in connection.execute(
                    text(
                        "SELECT n.nspname AS schema,c.relname AS relation,"
                        "c.relrowsecurity AS rls,c.relforcerowsecurity AS forced "
                        "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                        "WHERE n.nspname='identity' AND c.relname IN ('principals','sessions')"
                    )
                ).mappings()
            ]
            expected_owner = (
                functions["identity.disable_coordinated(text,text,bigint)"]["owner"]
                == "eaag_s041_identity_cap"
            )
            missing = not checks["eaag_s041_identity_cap -> organization.valid_identifier(text)"]
            data = {
                "scope": "Read-only catalog facts; no SQL parameters/rows/secrets exported",
                "migrationHead": revision,
                "functions": functions,
                "executePrivileges": checks,
                "identityOwnerColumnPrivileges": columns,
                "identityOwnerSchemaUsage": schemas,
                "principalCheckDependsOnIdentifierFunction": constraint_dependency,
                "roles": roles,
                "identityRls": rls,
                "sourceDefectPresent": bool(expected_owner and missing and constraint_dependency),
                "runtimeFailureAttribution": "Requires safe single-test reproduction; "
                "catalog evidence alone is not a trace",
            }
        output.write_text(json.dumps(data, indent=2) + "\n")
        print("Read-only safe catalog evidence written; no database changes performed")
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print(
            "Diagnostic failed; no raw database details exported. "
            "Check verified test configuration."
        )
        sys.exit(1)
