"""Reusable Owner-only source/catalog authorization-contract validation stage.

No SQL, Docker, credentials or application invocation on import or --source-only.
Catalog mode reattests only a new current-candidate 008 run; no DML or SET ROLE.
"""
import argparse
import hashlib
import json
from pathlib import Path

from sqlalchemy import text
from eaag_persistence.iam_authorization_envelope import verify_iam_authorization_envelope
from isolated_validation import require

ROOT = Path(__file__).resolve().parents[1]
BODY_SIGNATURES = (
    "audit.iam_p01_touch_integrity_fence(text)",
    "audit.iam_p01_integrity_block_fence()",
    "audit.iam_p01_integrity_status_serializable(text)",
    "audit.iam_p01_append_scoped(text,text,timestamptz,text,text,text,text,text,text,text,text,text)",
)


def authorization_body_review(connection, *, include_bodies=False):
    rows = []
    bodies = []
    for signature in BODY_SIGNATURES:
        row = connection.execute(text(
            "SELECT p.prosrc,r.rolname AS owner,p.prosecdef,p.proconfig "
            "FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
            "WHERE p.oid=to_regprocedure(:signature)"
        ), {"signature": signature}).mappings().one()
        rows.append({
            "signature": signature,
            "bodySha256": hashlib.sha256(row["prosrc"].encode("utf-8")).hexdigest(),
            "owner": row["owner"], "securityDefiner": row["prosecdef"],
            "settings": row["proconfig"],
        })
        if include_bodies:
            bodies.append({"signature": signature, "body": row["prosrc"]})
    digest = hashlib.sha256(json.dumps(
        rows, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
    ).encode("ascii")).hexdigest()
    result = {"authorizationFunctionBodies": rows, "authorizationBodiesSha256": digest}
    if include_bodies:
        result["authorizationInstalledBodies"] = bodies
    return result


def expected_bodies(sql):
    """Closed 008 migration bodies; never interpret SQL or execute definitions."""
    import re
    result = {}
    for match in re.finditer(r"CREATE (?:OR REPLACE )?FUNCTION (audit\.iam_p01_[a-z_]+)\(", sql):
        begin = sql.index("AS $$", match.end()) + len("AS $$")
        end = sql.index("$$;", begin)
        result[match[1]] = hashlib.sha256(sql[begin:end].encode("utf-8")).hexdigest()
    return result


def validate_source():
    from iam_p01_isolated_owner import p01_candidate_identity
    from iam_p01_authorization_successor import verified_authorization_successor
    candidate = p01_candidate_identity()
    sql = verified_authorization_successor()
    required = (
        "ON CONFLICT(organization_id)",
        "DO UPDATE SET generation=f.generation+1",
        "BEFORE INSERT OR UPDATE OR DELETE ON audit.integrity_blocks",
        "NOT audit.workspace_owned(p_org,p_ws)",
        "audit.iam_p01_integrity_status_serializable(p_org)",
        "organization.valid_identifier(text) TO eaag_s02_owner",
        "TO eaag_s02_owner,eaag_s041_identity_cap,eaag_s03_identity",
    )
    require(all(fragment in sql for fragment in required), "008-source-authorization-contract")
    require("ALTER FUNCTION audit.integrity_lock" not in sql
            and "CREATE OR REPLACE FUNCTION audit.integrity_lock" not in sql,
            "008-historical-isolation-contract")
    return candidate, sql


def inherited_catalog_contracts(connection):
    """Reuse fixed V2 rules, not its historical target-binding/diagnose entry point.

    The two raw workspace column expectations are explicitly inverted for 008's
    owning projection. Historical source and diagnostic manifests are not rewritten.
    """
    from iam_p01_h08_permission_inspect import (
        CLOSURE_FUNCTION_EDGES, compare_operation_rules, compare_policy_rules,
    )
    matrix = json.loads((ROOT / "docs/acc01-iam-p01-h08-authorization-operations-v2.json").read_text("utf-8"))
    for rule in matrix["checks"]:
        if rule["id"] in {"H08-OP-014", "H08-OP-015"}:
            require(rule["role"] == "eaag_s06_audit_writer"
                    and rule["object"] == "organization.workspaces"
                    and rule["privilege"] == "SELECT", "008-inherited-workspace-contract")
            rule["expected"] = False
    supplemental = [
        ("function", "eaag_s02_owner", "organization.valid_identifier(text)", "EXECUTE", None),
        ("column", "eaag_s06_audit_reader", "organization.workspaces", "SELECT", "organization_id"),
        ("column", "eaag_s06_audit_reader", "organization.workspaces", "SELECT", "workspace_id"),
        ("table", "eaag_s06_audit_delivery", "audit.integrity_blocks", "SELECT", None),
    ]
    supplemental.extend(("function", role, "organization.valid_timezone(text)", "EXECUTE", None)
                        for role in ("eaag_s02_owner", "eaag_s041_identity_cap", "eaag_s03_identity"))
    supplemental.extend(("function", role, "audit.require_scope(text)", "EXECUTE", None)
                        for role in ("eaag_s06_audit_writer", "eaag_s06_audit_reader", "eaag_s06_audit_delivery"))
    for index, (kind, role, target, privilege, column) in enumerate(supplemental, 1):
        rule = {"id": f"H08-008-OP-{index:03}", "kind": kind, "role": role,
                "object": target, "privilege": privilege, "expected": True,
                "source": "008 owning/implicit participant closure"}
        if column is not None:
            rule["column"] = column
        matrix["checks"].append(rule)
    acl = compare_operation_rules(connection, text, matrix)
    require(all(row["aclExpectationMatched"] for row in acl), "008-inherited-acl-contract")
    policies = compare_policy_rules(connection, text, matrix)
    require(all(row["comparison"] == "MATCHED" for row in policies), "008-inherited-policy-contract")
    edges = []
    for role, signature, owner in CLOSURE_FUNCTION_EDGES:
        row = connection.execute(text(
            "SELECT has_schema_privilege(:role,n.oid,'USAGE') AS namespace,"
            "has_function_privilege(:role,p.oid,'EXECUTE') AS executable,"
            "r.rolname AS owner,p.prosecdef,p.proconfig,"
            "NOT(r.rolcanlogin OR r.rolsuper OR r.rolbypassrls OR r.rolinherit) AS restricted "
            "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
            "JOIN pg_roles r ON r.oid=p.proowner WHERE p.oid=to_regprocedure(:signature)"
        ), {"role": role, "signature": signature}).mappings().one()
        require(row["namespace"] is True and row["executable"] is True
                and row["owner"] == owner and row["prosecdef"] is True
                and row["restricted"] is True and "search_path=pg_catalog" in (row["proconfig"] or []),
                "008-inherited-function-contract")
        edges.append({"caller": role, "signature": signature, "owner": owner,
                      "catalogMatched": True, "behavioralAuthorizationProven": False})
    return {"inheritedAclChecks": acl, "inheritedPolicyChecks": policies,
            "inheritedFunctionEdges": edges}


def catalog(directory):
    from iam_p01_isolated_owner import IsolatedRun
    from isolated_validation_docker import verify_all
    from iam_p01_permission_successor import PRESERVED_RUNS
    from iam_p01_authorization_successor import H08_FAILED_RUN
    candidate, sql = validate_source()
    run = IsolatedRun(directory)
    require(run.value["runId"] not in PRESERVED_RUNS | {H08_FAILED_RUN}
            and run.value["candidateSha256"] == candidate, "008-new-current-run-required")
    verify_all(run.value)
    run.reattest()
    engine = run.owner_engine()
    try:
        with engine.connect() as connection:
            try:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                verify_iam_authorization_envelope(connection)
                inherited = inherited_catalog_contracts(connection)
                from iam_p01_authorization_successor import verify_historical_participants
                historical = verify_historical_participants(connection)
                review = authorization_body_review(connection)
                expected = expected_bodies(sql)
                for row in review["authorizationFunctionBodies"]:
                    name = row["signature"].split("(", 1)[0]
                    require(row["bodySha256"] == expected[name], "008-installed-body-source-drift")
                return {
                    "schemaVersion": "iam-p01-authorization-contracts-v1",
                    "passed": True, "readOnly": True, "candidateSha256": candidate,
                    "runId": run.value["runId"], "revision": "acc01_008",
                    "catalogEnvelopeVerified": True, "installedBodiesMatchPinnedSource": True,
                    "behavioralAcceptanceGranted": False, "productionAllowed": False,
                    "historicalParticipants": historical, **review, **inherited,
                }
            finally:
                connection.rollback()
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner-run", action="store_true", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source-only", action="store_true")
    mode.add_argument("--directory")
    args = parser.parse_args()
    try:
        if args.source_only:
            candidate, _ = validate_source()
            report = {"schemaVersion": "iam-p01-authorization-contracts-v1",
                      "passed": True, "mode": "source-only", "candidateSha256": candidate,
                      "databaseTouched": False, "dockerTouched": False, "productionAllowed": False}
        else:
            report = catalog(args.directory)
        print(json.dumps(report, indent=2))
        return 0
    except Exception as error:
        from eaag_persistence.acc01_diagnostics import safe_sqlstate
        print(json.dumps({"passed": False, "category": type(error).__name__,
                          "sqlstate": safe_sqlstate(error), "rawExceptionExcluded": True}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
