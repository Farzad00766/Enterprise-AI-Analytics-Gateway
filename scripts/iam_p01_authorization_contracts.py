"""Reusable Owner-only source/catalog authorization-contract validation stage.

No SQL, Docker, credentials or application invocation on import or --source-only.
Catalog mode reattests only a new current-candidate 008 run; no DML or SET ROLE.

H08/010: every catalog predicate records a stable sanitized check identifier and,
on failure, a structured diagnostic inventory (safe expected/observed values and
hashes only) is persisted before the process exits nonzero. No passwords, tokens,
connection strings, SQL parameters, raw exceptions or database records appear.
"""
import argparse
import hashlib
import json
import traceback
from pathlib import Path

from eaag_persistence.iam_authorization_envelope import verify_iam_authorization_envelope
from isolated_validation import require
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
DIAGNOSTIC_SCHEMA = "iam-p01-authorization-catalog-diagnostics-v1"
DIAGNOSTIC_FILE = "authorization-catalog-diagnostics.json"
BODY_SIGNATURES = (
    "audit.iam_p01_touch_integrity_fence(text)",
    "audit.iam_p01_integrity_block_fence()",
    "audit.iam_p01_integrity_status_serializable(text)",
    "audit.iam_p01_append_scoped(text,text,timestamptz,text,text,text,text,text,text,text,text,text)",
)
# H08-010-SRC-005/006 coverage: the restricted root owns SECURITY DEFINER
# participants whose bodies call the two identity session projections. The
# pinned V2 edge inventory omits the root->authenticate leg, so both legs are
# verified here without modifying the hash-pinned historical inspector.
ROOT_SESSION_EDGES = (
    ("eaag_s02_owner", "identity.context_session(text)", "eaag_s051_identity_read"),
    ("eaag_s02_owner", "identity.iam_p01_authenticate(text)", "eaag_s02_owner"),
)
EDGE_QUERY = (
    "SELECT has_schema_privilege(:role,n.oid,'USAGE') AS namespace,"
    "has_function_privilege(:role,p.oid,'EXECUTE') AS executable,"
    "r.rolname AS owner,p.prosecdef,p.proconfig,"
    "NOT(r.rolcanlogin OR r.rolsuper OR r.rolbypassrls OR r.rolinherit) AS restricted "
    "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
    "JOIN pg_roles r ON r.oid=p.proowner WHERE p.oid=to_regprocedure(:signature)"
)


def _safe_error(error):
    """Structural category only; never raw messages, SQL or parameter values."""
    from eaag_persistence.acc01_diagnostics import safe_sqlstate
    return {"exceptionCategory": type(error).__name__,
            "sqlstate": safe_sqlstate(error), "rawExceptionExcluded": True}


def _failure_source(error):
    from iam_p01_preparation import repository_location
    return repository_location([
        (frame.filename, frame.lineno)
        for frame in traceback.extract_tb(error.__traceback__)
    ])


class CatalogDiagnostics:
    """Sanitized per-attempt check inventory persisted inside the run directory."""

    def __init__(self, run_id, candidate, directory):
        self.path = Path(directory) / DIAGNOSTIC_FILE
        self.value = {
            "schemaVersion": DIAGNOSTIC_SCHEMA, "stage": "AuthorizationCatalog",
            "runId": run_id, "candidateSha256": candidate, "revision": "acc01_008",
            "readOnly": True, "productionAllowed": False,
            "engineeringAcceptanceGranted": False, "attempts": [],
        }
        self.attempt = None

    def begin(self):
        self.attempt = {"attemptIndex": 1, "status": "in-progress",
                        "checksPassed": [], "failedCheck": None}

    def _persist(self):
        existing = []
        if self.path.exists():
            require(self.path.is_file() and not self.path.is_symlink(),
                    "catalog-diagnostics-path")
            previous = json.loads(self.path.read_text("utf-8"))
            require(previous.get("schemaVersion") == DIAGNOSTIC_SCHEMA
                    and isinstance(previous.get("attempts"), list)
                    and previous.get("runId") == self.value["runId"],
                    "catalog-diagnostics-schema")
            existing = previous["attempts"]
            self.attempt["attemptIndex"] = existing[-1].get("attemptIndex", 0) + 1
        self.value["attempts"] = existing + [self.attempt]
        self.path.write_text(json.dumps(self.value, indent=2) + "\n", encoding="utf-8")

    def passed(self, check_id, group):
        self.attempt["checksPassed"].append({"id": check_id, "group": group})

    def failed(self, check_id, group, expected, observed, error=None):
        failure = {"id": check_id, "group": group,
                   "expected": expected, "observed": observed}
        if error is not None:
            failure.update(_safe_error(error))
            failure["source"] = _failure_source(error)
        self.attempt["failedCheck"] = failure
        self.attempt["status"] = "failed"
        self._persist()

    def succeed(self):
        self.attempt["status"] = "passed"
        self._persist()


def record(tracker, check_id, group, expected, observed, ok, reason):
    """Fail-closed single check: identical aggregate reason strings are preserved."""
    if ok is True:
        tracker.passed(check_id, group)
        return
    tracker.failed(check_id, group, expected, observed)
    require(False, reason)


def guarded(tracker, check_id, group, expected, action):
    """Run one sub-stage; record completion or sanitized failure and re-raise."""
    try:
        result = action()
    except Exception as error:
        tracker.failed(check_id, group, expected, None, error)
        raise
    tracker.passed(check_id, group)
    return result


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
    from iam_p01_authorization_successor import verified_authorization_successor
    from iam_p01_isolated_owner import p01_candidate_identity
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
        "GRANT EXECUTE ON FUNCTION identity.context_session(text),",
        "identity.iam_p01_authenticate(text) TO eaag_s02_owner",
        "GRANT EXECUTE ON FUNCTION governance.subject_is_managed(text) TO eaag_s02_owner;",
        "has_function_privilege('eaag_s02_owner','governance.subject_is_managed(text)','EXECUTE')",
        "has_function_privilege('eaag_s02_owner','identity.context_session(text)','EXECUTE')",
        "has_function_privilege('eaag_s02_owner','identity.iam_p01_authenticate(text)','EXECUTE')",
        "CREATE OR REPLACE FUNCTION governance.iam_p01_execute(",
        "OR (p_command->'preferences') - ARRAY['locale','timezone'] <> '{}'::jsonb",
        "position('(p_command->''preferences'') - ARRAY' in p.prosrc)>0",
        "position('OR p_command->''preferences'' - ARRAY' in p.prosrc)=0",
    )
    require(all(fragment in sql for fragment in required), "008-source-authorization-contract")
    require("OR p_command->'preferences' - ARRAY['locale','timezone']" not in sql,
            "008-source-preferences-precedence-contract")
    require(
        "GRANT EXECUTE ON FUNCTION governance.subject_is_managed(text) TO PUBLIC" not in sql
        and "GRANT ALL ON FUNCTION governance.subject_is_managed" not in sql
        and "GRANT EXECUTE ON ALL FUNCTIONS" not in sql,
        "008-subject-managed-narrow-grant",
    )
    require("ALTER FUNCTION audit.integrity_lock" not in sql
            and "CREATE OR REPLACE FUNCTION audit.integrity_lock" not in sql,
            "008-historical-isolation-contract")
    return candidate, sql


def inherited_catalog_contracts(connection, tracker):
    """Reuse fixed V2 rules, not its historical target-binding/diagnose entry point.

    The two raw workspace column expectations are explicitly inverted for 008's
    owning projection. Historical source and diagnostic manifests are not rewritten.
    Per-rule ACL/policy/edge failures record stable sanitized diagnostics.
    """
    from iam_p01_h08_permission_inspect import (
        CLOSURE_FUNCTION_EDGES,
        compare_operation_rules,
        compare_policy_rules,
    )
    matrix = json.loads(
        (ROOT / "docs/acc01-iam-p01-h08-authorization-operations-v2.json").read_text("utf-8")
    )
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
        ("function", "eaag_s02_owner", "identity.context_session(text)", "EXECUTE", None),
        ("function", "eaag_s02_owner", "identity.iam_p01_authenticate(text)", "EXECUTE", None),
    ]
    supplemental.extend(
        ("function", role, "organization.valid_timezone(text)", "EXECUTE", None)
        for role in ("eaag_s02_owner", "eaag_s041_identity_cap", "eaag_s03_identity")
    )
    supplemental.extend(
        ("function", role, "audit.require_scope(text)", "EXECUTE", None)
        for role in (
            "eaag_s06_audit_writer", "eaag_s06_audit_reader", "eaag_s06_audit_delivery",
        )
    )
    for index, (kind, role, target, privilege, column) in enumerate(supplemental, 1):
        rule = {"id": f"H08-008-OP-{index:03}", "kind": kind, "role": role,
                "object": target, "privilege": privilege, "expected": True,
                "source": "008 owning/implicit participant closure"}
        if column is not None:
            rule["column"] = column
        matrix["checks"].append(rule)
    acl = guarded(tracker, "H08-010-ACL-000", "acl",
                  {"matrixSchema": "iam-p01-h08-authorization-operations-v2"},
                  lambda: compare_operation_rules(connection, text, matrix))
    for row in acl:
        record(tracker, row["id"], "acl",
               {"role": row["role"], "object": row["object"], "privilege": row["privilege"],
                "column": row.get("column"), "granted": row["expected"]},
               {"granted": row["observedLiveOutcome"]},
               row["aclExpectationMatched"], "008-inherited-acl-contract")
    policies = guarded(tracker, "H08-010-POLICY-000", "policy",
                       {"policiesCompared": 5, "comparison": "MATCHED"},
                       lambda: compare_policy_rules(connection, text, matrix))
    for row in policies:
        record(tracker, row["id"], "policy",
               {"object": row.get("object"), "policy": row.get("policy"),
                "comparison": "MATCHED"},
               {"comparison": row["comparison"]},
               row["comparison"] == "MATCHED", "008-inherited-policy-contract")
    edges = []
    for index, (role, signature, owner) in enumerate(
        tuple(CLOSURE_FUNCTION_EDGES) + ROOT_SESSION_EDGES, 1,
    ):
        check_id = f"H08-010-FEDGE-{index:02}"
        expected = {"caller": role, "signature": signature, "owner": owner,
                    "callerSchemaUsage": True, "callerExecute": True,
                    "securityDefiner": True, "searchPath": "search_path=pg_catalog",
                    "ownerRestricted": True}
        try:
            row = connection.execute(text(EDGE_QUERY),
                                     {"role": role, "signature": signature}).mappings().one()
        except Exception as error:
            tracker.failed(check_id, "function-edges", expected, None, error)
            raise
        observed = {"owner": row["owner"], "callerSchemaUsage": row["namespace"],
                    "callerExecute": row["executable"], "securityDefiner": row["prosecdef"],
                    "searchPath": row["proconfig"], "ownerRestricted": row["restricted"]}
        ok = (row["namespace"] is True and row["executable"] is True
              and row["owner"] == owner and row["prosecdef"] is True
              and row["restricted"] is True
              and "search_path=pg_catalog" in (row["proconfig"] or []))
        record(tracker, check_id, "function-edges", expected, observed,
               ok, "008-inherited-function-contract")
        edges.append({"caller": role, "signature": signature, "owner": owner,
                      "catalogMatched": True, "behavioralAuthorizationProven": False})
    return {"inheritedAclChecks": acl, "inheritedPolicyChecks": policies,
            "inheritedFunctionEdges": edges}


def run_catalog_checks(connection, tracker, sql):
    """Read-only catalog predicates after SET TRANSACTION READ ONLY."""
    guarded(tracker, "H08-010-ENVELOPE-001", "envelope",
            {"iam008AuthorizationEnvelope": True},
            lambda: verify_iam_authorization_envelope(connection))
    inherited = inherited_catalog_contracts(connection, tracker)
    from iam_p01_authorization_successor import verify_historical_participants
    historical = guarded(tracker, "H08-010-HISTORICAL-001", "historical-participants",
                         {"installedBodiesMatchPinnedSources": True},
                         lambda: verify_historical_participants(connection))
    review = guarded(tracker, "H08-010-BODY-REVIEW", "bodies",
                     {"installedBodyCount": len(BODY_SIGNATURES)},
                     lambda: authorization_body_review(connection))
    expected = expected_bodies(sql)
    record(tracker, "H08-010-BODY-000", "bodies",
           {"sourceBodyInventory": sorted(expected)},
           {"installedBodyInventory": sorted(
               row["signature"].split("(", 1)[0] for row in review["authorizationFunctionBodies"])},
           set(expected) == {row["signature"].split("(", 1)[0]
                             for row in review["authorizationFunctionBodies"]},
           "008-installed-body-inventory")
    for row in review["authorizationFunctionBodies"]:
        name = row["signature"].split("(", 1)[0]
        record(tracker, f"H08-010-BODY-{name}", "bodies",
               expected.get(name), row["bodySha256"],
               row["bodySha256"] == expected.get(name),
               "008-installed-body-source-drift")
    return inherited, historical, review


def catalog(directory):
    from iam_p01_authorization_successor import H08_FAILED_RUN
    from iam_p01_isolated_owner import IsolatedRun
    from iam_p01_permission_successor import PRESERVED_RUNS
    from isolated_validation_docker import verify_all
    candidate, sql = validate_source()
    run = IsolatedRun(directory)
    tracker = CatalogDiagnostics(run.value["runId"], candidate, directory)
    tracker.begin()
    try:
        record(tracker, "H08-010-BIND-001", "binding",
               {"runIdNotPreserved": True, "candidateMatchesCurrent": True},
               {"runIdNotPreserved": run.value["runId"] not in PRESERVED_RUNS | {H08_FAILED_RUN},
                "candidateMatchesCurrent": run.value["candidateSha256"] == candidate},
               run.value["runId"] not in PRESERVED_RUNS | {H08_FAILED_RUN}
               and run.value["candidateSha256"] == candidate,
               "008-new-current-run-required")
        guarded(tracker, "H08-010-ATTEST-001", "attestation",
                {"resourcesVerified": True, "revision": "acc01_008"},
                lambda: (verify_all(run.value), run.reattest()))
        engine = run.owner_engine()
        try:
            with engine.connect() as connection:
                try:
                    connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                    inherited, historical, review = run_catalog_checks(connection, tracker, sql)
                    tracker.succeed()
                    return {
                        "schemaVersion": "iam-p01-authorization-contracts-v1",
                        "passed": True, "readOnly": True, "candidateSha256": candidate,
                        "runId": run.value["runId"], "revision": "acc01_008",
                        "catalogEnvelopeVerified": True, "installedBodiesMatchPinnedSource": True,
                        "diagnosticsFile": DIAGNOSTIC_FILE,
                        "behavioralAcceptanceGranted": False, "productionAllowed": False,
                        "historicalParticipants": historical, **review, **inherited,
                    }
                finally:
                    connection.rollback()
        finally:
            engine.dispose()
    except BaseException as error:
        if tracker.attempt.get("failedCheck") is None:
            tracker.failed("H08-010-UNKNOWN", "unexpected", None, None, error)
        raise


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
        summary = {"passed": False, "category": type(error).__name__,
                   "sqlstate": safe_sqlstate(error), "rawExceptionExcluded": True}
        if args.directory:
            diagnostics = Path(args.directory) / DIAGNOSTIC_FILE
            if diagnostics.is_file() and not diagnostics.is_symlink():
                summary["diagnosticsFile"] = str(diagnostics)
                summary["diagnosticsSha256"] = hashlib.sha256(
                    diagnostics.read_bytes()).hexdigest()
        print(json.dumps(summary))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
