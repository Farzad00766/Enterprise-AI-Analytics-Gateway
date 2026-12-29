"""Owner-only, strictly read-only permission/policy inspection of the failed H07 run.

No enrollment, SET ROLE, EXPLAIN ANALYZE, DML, policy-expression execution or
protected function calls. Catalog expressions/log text never leave this tool.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = "nexus-val-dd4f7d666d774e22b32e49ea444e3a64"
CANDIDATE = "08058073b98d2afc3c5e1570ad8dd471a74b6b1755e481d8e1168a0a8ca69fd6"
MIGRATION_SHA = "62eb5dc2be0b02fa2c17438c54625f7004de94814e56d451774934afb38407f1"
ROOT_ROLE = "eaag_s02_owner"
WRITER = "eaag_s06_audit_writer"
H08_RUN = "nexus-val-d8b2281e149d4619b3c02175d5a6d150"
H08_CANDIDATE = "558bb24f61e5c0bcad1a8e4c1ba4f95bde3fb4569c85fcf98e59abcdb53fca6d"
H08_DIRECTORY = (
    r"C:\OwnerProtected\IAM-P01-H08-Isolated-2fa76b2a4d1c4a3fbe5c7a8ce6d22e41"
    "\\" + H08_RUN
)
SCHEMA_ROLES = {
    ROOT_ROLE: ("identity", "governance", "organization", "audit"),
    WRITER: ("audit", "governance", "organization", "identity"),
    "eaag_fp005_operator": ("governance",),
    "eaag_fp005_management": ("identity", "governance", "organization", "audit"),
    "eaag_s03_identity": ("identity", "governance", "organization", "audit"),
    "eaag_s051_organization_read": ("organization", "governance", "identity"),
    "eaag_s041_identity_cap": ("identity", "governance"),
    "eaag_s041_governance_cap": ("identity", "governance", "organization"),
}
ENROLL = "governance.iam_p01_enroll_platform(text,text,text,text,timestamptz,text)"
APPEND = ("audit.iam_p01_append_platform(text,text,timestamptz,text,text,text,text,text,"
          "text,text,text,text,text,text,text,text)")
LOCK = "audit.fp005_platform_chain_lock()"
ADVANCE = "audit.fp005_platform_chain_advance(bigint,text,text)"
SCOPED_APPEND = "audit.iam_p01_append_scoped(text,text,timestamptz,text,text,text,text,text,text,text,text,text)"
EDGES = (
    ("eaag_fp005_operator", ENROLL, ROOT_ROLE),
    (ROOT_ROLE, LOCK, WRITER),
    (ROOT_ROLE, APPEND, WRITER),
    (WRITER, LOCK, WRITER),
    (WRITER, ADVANCE, WRITER),
    (ROOT_ROLE, SCOPED_APPEND, WRITER),
    (ROOT_ROLE, "audit.iam_p01_scoped_head(text)", WRITER),
    (ROOT_ROLE, "audit.iam_p01_activity(text,text,text)", WRITER),
    (WRITER, "audit.integrity_status(text)", WRITER),
    (WRITER, "audit.integrity_lock(text)", "eaag_s06_audit_delivery"),
    (ROOT_ROLE, "organization.iam_p01_organization_active(text)", "eaag_s051_organization_read"),
    (ROOT_ROLE, "organization.iam_p01_subject_organizations(text,text,text)", "eaag_s051_organization_read"),
    (ROOT_ROLE, "organization.iam_p01_workspace_effective(text,text)", "eaag_s051_organization_read"),
    ("eaag_fp005_management", "governance.iam_p01_execute(text,jsonb,jsonb,jsonb,text)", ROOT_ROLE),
    ("eaag_fp005_operator", "governance.iam_p01_admit_subject(text,text,text,text,text,timestamptz,text)", ROOT_ROLE),
    ("eaag_fp005_management", "identity.iam_p01_directory(text,text,jsonb)", ROOT_ROLE),
    ("eaag_fp005_management", "identity.iam_p01_read(text,text,text,text,text)", ROOT_ROLE),
    ("eaag_fp005_management", "organization.iam_p01_eligible_scopes(text,text,text,text,integer,integer)",
     "eaag_s051_organization_read"),
    ("eaag_s03_identity", "audit.fp005_platform_history_bound()", WRITER),
    ("eaag_s03_identity", "audit.fp005_platform_history_page(bigint,integer,bigint)", WRITER),
    (ROOT_ROLE, "identity.iam_p01_record_receipt(text,jsonb,text)", ROOT_ROLE),
    (ROOT_ROLE, "identity.iam_p01_lifecycle(text,text,text,bigint)", "eaag_s041_identity_cap"),
    (ROOT_ROLE, "governance.iam_p01_assert_coverage(text)", "eaag_s041_governance_cap"),
)
TABLE_RIGHTS = (
    (ROOT_ROLE, "identity.principals", ("SELECT", "UPDATE")),
    (ROOT_ROLE, "governance.iam_p01_platform_authorities", ("SELECT", "INSERT")),
    (WRITER, "audit.events", ("SELECT", "INSERT")),
    (WRITER, "audit.outbox", ("SELECT", "INSERT")),
    (WRITER, "audit.platform_chain_state", ("SELECT", "UPDATE")),
)


class InspectionRejected(Exception):
    """Fixed local rejection codes only."""


def require(value, reason):
    if not value:
        raise InspectionRejected(reason)


def policy_tree(expression):
    """Small closed grammar, not a SQL evaluator. Preserve grouping and literals.

    PostgreSQL deparses varchar columns as (column)::text and sometimes coerces
    the complete array. Strip only explicitly supported textual coercions after
    parsing their operand, never by global string/parenthesis replacement.
    """
    if not isinstance(expression, str) or len(expression) > 16384:
        raise ValueError("unsupported")
    token = re.compile(r"\s*(::|[A-Za-z_][A-Za-z_0-9]*|'(?:''|[^'])*'|[()[\],.=])")
    tokens, offset = [], 0
    while offset < len(expression.rstrip()):
        match = token.match(expression, offset)
        if not match:
            raise ValueError("unsupported")
        tokens.append(match[1])
        offset = match.end()
    position = 0

    def peek(value):
        return position < len(tokens) and tokens[position].lower() == value

    def take(value=None):
        nonlocal position
        if position >= len(tokens) or (value is not None and not peek(value)):
            raise ValueError("unsupported")
        result = tokens[position]
        position += 1
        return result

    def atom():
        if peek("("):
            take("(")
            node = disjunction()
            take(")")
        elif peek("array"):
            take()
            take("[")
            values = [disjunction()]
            while peek(","):
                take()
                values.append(disjunction())
            take("]")
            node = ("array", tuple(values))
        else:
            value = take()
            if value.startswith("'"):
                node = ("literal", value[1:-1].replace("''", "'"))
            else:
                name = value.lower()
                if peek("("):
                    take()
                    arguments = [disjunction()]
                    while peek(","):
                        take()
                        arguments.append(disjunction())
                    take(")")
                    node = ("call", name, tuple(arguments))
                else:
                    node = ("name", name)
        while peek("::"):
            take()
            kind = take().lower()
            if kind == "character":
                take("varying")
            elif kind not in ("text", "varchar", "jsonb", "name"):
                raise ValueError("unsupported cast")
            if kind == "name" and (node[0] != "literal" or len(node[1].encode("utf-8")) >= 64):
                raise ValueError("unsupported name cast")
            if kind == "jsonb":
                if node[0] != "literal":
                    raise ValueError("unsupported jsonb cast")
                node = ("jsonb-literal", node[1])
            if peek("["):
                take("[")
                take("]")
                if node[0] != "array":
                    raise ValueError("unsupported array cast")
        return node

    def comparison():
        node = atom()
        if peek("="):
            take()
            node = ("equal", node, atom())
        elif peek("is"):
            take()
            negate = peek("not")
            if negate:
                take()
            take("null")
            node = ("is-not-null" if negate else "is-null", node)
        elif peek("in"):
            take()
            take("(")
            values = [disjunction()]
            while peek(","):
                take()
                values.append(disjunction())
            take(")")
            node = ("equal", node, ("call", "any", (("array", tuple(values)),)))
        return node

    def conjunction():
        values = [comparison()]
        while peek("and"):
            take()
            values.append(comparison())
        # Flatten only AND nodes; no OR/NOT/operator is accepted by this grammar.
        flattened = []
        for value in values:
            flattened.extend(value[1] if value[0] == "and" else (value,))
        return ("and", tuple(flattened)) if len(flattened) > 1 else flattened[0]

    def disjunction():
        values = [conjunction()]
        while peek("or"):
            take()
            values.append(conjunction())
        flattened = []
        for value in values:
            flattened.extend(value[1] if value[0] == "or" else (value,))
        return ("or", tuple(flattened)) if len(flattened) > 1 else flattened[0]

    result = disjunction()
    if position != len(tokens):
        raise ValueError("unsupported trailing tokens")
    return result


POLICY_REFERENCES = {
    "PINNED_IDENTITY_ONLY_PLATFORM":
        "scope_type='platform' AND organization_id IS NULL AND workspace_id IS NULL "
        "AND schema_version='v1alpha1' AND event_type=ANY(ARRAY['authentication','resource-read'])",
    "PINNED_ORGANIZATION_SCOPE_EQUALITY":
        "organization_id=NULLIF(current_setting('eaag.organization_id',true),'')",
    "PINNED_PLATFORM_SELECT":
        "scope_type='platform' AND organization_id IS NULL",
}


def successor_policy_expression():
    # Pinned repository source, never caller-provided SQL; used for AST comparison.
    from iam_p01_permission_successor import verified_successor
    sql = verified_successor()
    return sql.split("WITH CHECK (", 1)[1].split("\n );", 1)[0]


def policy_form(expression):
    try:
        tree = policy_tree(expression)
        for name, reference in POLICY_REFERENCES.items():
            if tree == policy_tree(reference):
                return name
        if tree == policy_tree(successor_policy_expression()):
            return "PINNED_IAM_PLATFORM_INSERT_V2"
    except (ValueError, RecursionError, OSError):
        pass
    return "UNKNOWN"


def policy_evidence(expression):
    """No literal values, arbitrary identifiers or expression bodies in output."""
    raw = expression if isinstance(expression, str) else ""
    try:
        tree = policy_tree(expression)
        parsed = True
        def shape(node):
            if node[0] in ("name", "literal", "jsonb-literal"):
                return node[0]
            return [shape(item) if isinstance(item, tuple) and item
                    and isinstance(item[0], str) else
                    [shape(child) for child in item] if isinstance(item, tuple) else "identifier"
                    for item in node]
        structure = shape(tree)
    except (ValueError, RecursionError):
        parsed, structure = False, None
    return {"expressionSha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
            "characters": len(raw), "closedGrammarParsed": parsed,
            "redactedStructure": structure, "form": policy_form(expression),
            "method": "closed AST equality; grouped textual coercions; exact literals",
            "literalValuesExcluded": True}


def row_policy_decision(policies, event_type):
    """Symbolic fixed platform row: org/ws NULL, v1alpha1; no SQL execution."""
    applicable = [row for row in policies
                  if row["appliesToWriter"] and row["command"] in ("a", "*")]
    if not applicable:
        return {"decision": "DENIED", "reason": "NO_APPLICABLE_INSERT_POLICY"}
    if any(not row["permissive"] or row["form"] == "UNKNOWN" for row in applicable):
        return {"decision": "UNKNOWN", "reason": "UNRECOGNIZED_OR_RESTRICTIVE_POLICY"}
    if any(row["form"] == "PINNED_IAM_PLATFORM_INSERT_V2" for row in applicable):
        return {"decision": "UNKNOWN", "reason": "SUCCESSOR_REQUIRES_FULL_ROW_AND_SESSION_ROLE",
                "validationPort": "SQLRegression/validate_h08"}
    results = [
        row["form"] == "PINNED_IDENTITY_ONLY_PLATFORM"
        and event_type in ("authentication", "resource-read")
        for row in applicable
    ]
    return {"decision": "ALLOWED" if any(results) else "DENIED",
            "reason": "PINNED_PERMISSIVE_INSERT_POLICY_OR",
            "evaluatedFor": {"scope": "platform", "schemaVersion": "v1alpha1",
                             "organizationId": None, "workspaceId": None, "eventType": event_type}}


def diagnose(directory):
    report = {"schemaVersion": "iam-p01-h08-permission-inspect-v1", "stages": [],
              "readOnly": True, "protectedFunctionsInvoked": False,
              "policySqlExecuted": False, "productionAllowed": False}

    def stage(name, operation):
        try:
            result = operation()
            report["stages"].append({"stage": name, "status": "passed"})
            return True, result
        except Exception as error:
            original = getattr(error, "orig", error)
            sqlstate = getattr(original, "sqlstate", None)
            report["stages"].append({
                "stage": name, "status": "failed", "category": type(error).__name__,
                "reason": str(error) if type(error) is InspectionRejected else "OPERATION_FAILED",
                "sqlstate": sqlstate if isinstance(sqlstate, str)
                and re.fullmatch(r"[A-Z0-9]{5}", sqlstate) else None,
            })
            return False, None

    def load():
        from iam_p01_isolated_owner import IsolatedRun
        from isolated_validation_docker import verify_all
        from sqlalchemy import text
        manifests = (ROOT / "docs/acc01-iam-p01-source-delta.json",
                     ROOT / "docs/acc01-iam-p01-h07-source-delta.json")
        require(any(path.is_file() and not path.is_symlink() and
                    hashlib.sha256(path.read_bytes()).hexdigest() == CANDIDATE
                    for path in manifests), "H07_SOURCE_MANIFEST_CHANGED")
        require(hashlib.sha256((ROOT / "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql")
                               .read_bytes()).hexdigest() == MIGRATION_SHA, "H07_MIGRATION_SOURCE_CHANGED")
        run = IsolatedRun(directory)
        require(run.value["runId"] == RUN_ID and run.value["candidateSha256"] == CANDIDATE,
                "EXACT_PRESERVED_H07_RUN_REQUIRED")
        return run, verify_all, text

    ok, helpers = stage("source-and-exact-run", load)
    if not ok:
        report["status"] = "BLOCKED_BEFORE_DOCKER_OR_SQL"
        return report
    run, verify_all, text = helpers
    ok, observed = stage("original-resource-ownership-and-topology", lambda: verify_all(run.value))
    if not ok:
        report["status"] = "BLOCKED_RESOURCE_PROOF"
        return report

    def catalog():
        engine = run.owner_engine()
        try:
            with engine.connect() as connection:
                try:
                    connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                    connection.exec_driver_sql("SET LOCAL statement_timeout = '10s'")
                    connection.exec_driver_sql("SET LOCAL lock_timeout = '2s'")
                    row = connection.exec_driver_sql(
                        "SELECT current_database(),session_user,current_user,"
                        "(SELECT system_identifier::text FROM pg_control_system()),"
                        "shobj_description(oid,'pg_database'),current_setting('server_version_num')::integer "
                        "FROM pg_database WHERE datname=current_database()"
                    ).one()
                    require(tuple(row) == (
                        run.value["database"], "nexus_validation_owner", "nexus_validation_owner",
                        run.value["clusterId"], run.value["marker"], 170007,
                    ), "LIVE_TARGET_IDENTITY_MISMATCH")
                    require(connection.exec_driver_sql(
                        "SELECT task_id,cluster_id FROM acc01_target.installation"
                    ).all() == [(RUN_ID, run.value["clusterId"])], "LIVE_INSTALLATION_MISMATCH")
                    require(connection.exec_driver_sql(
                        "SELECT version_num FROM s02_migrations.alembic_version"
                    ).scalars().all() == ["acc01_006"], "LIVE_REVISION_MISMATCH")
                    report["liveTargetVerified"] = True
                    schemas, roles, edges, tables = [], [], [], []
                    for role, namespaces in SCHEMA_ROLES.items():
                        flags = connection.execute(text(
                            "SELECT oid,rolcanlogin,rolsuper,rolbypassrls,rolinherit,"
                            "EXISTS(SELECT 1 FROM pg_auth_members WHERE member=r.oid) AS memberships "
                            "FROM pg_roles r WHERE rolname=:role"
                        ), {"role": role}).mappings().one()
                        roles.append({"role": role, **{key: flags[key] for key in
                            ("rolcanlogin", "rolsuper", "rolbypassrls", "rolinherit", "memberships")}})
                        for namespace in namespaces:
                            schemas.append({"role": role, "schema": namespace, "usage":
                                connection.execute(text(
                                    "SELECT has_schema_privilege(:role,:namespace,'USAGE')"
                                ), {"role": role, "namespace": namespace}).scalar_one()})
                    for caller, signature, expected_owner in EDGES:
                        metadata = connection.execute(text(
                            "SELECT p.oid,r.rolname AS owner,p.prosecdef,"
                            "p.proconfig @> ARRAY['search_path=pg_catalog'] AS fixed_search_path "
                            "FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
                            "WHERE p.oid=to_regprocedure(:signature)"
                        ), {"signature": signature}).mappings().one()
                        allowed = connection.execute(text(
                            "SELECT has_function_privilege(:role,CAST(:oid AS oid),'EXECUTE')"
                        ), {"role": caller, "oid": metadata["oid"]}).scalar_one()
                        edges.append({"caller": caller, "function": signature,
                                      "expectedOwner": expected_owner, "actualOwner": metadata["owner"],
                                      "securityDefiner": metadata["prosecdef"],
                                      "fixedSearchPath": metadata["fixed_search_path"], "execute": allowed})
                    for role, table, privileges in TABLE_RIGHTS:
                        metadata = connection.execute(text(
                            "SELECT c.oid,r.rolname AS owner,c.relrowsecurity AS rls,"
                            "c.relforcerowsecurity AS force_rls "
                            "FROM pg_class c JOIN pg_roles r ON r.oid=c.relowner "
                            "WHERE c.oid=to_regclass(:table)"
                        ), {"table": table}).mappings().one()
                        rights = {privilege: connection.execute(text(
                            "SELECT has_table_privilege(:role,CAST(:oid AS oid),:privilege)"
                        ), {"role": role, "oid": metadata["oid"], "privilege": privilege}).scalar_one()
                                  for privilege in privileges}
                        tables.append({"role": role, "table": table, "owner": metadata["owner"],
                                       "rls": metadata["rls"], "forceRls": metadata["force_rls"],
                                       "privileges": rights})
                    report.update(schemaUsage=schemas, roleFlags=roles, functionEdges=edges, tableEdges=tables)
                    report["sequenceUsage"] = connection.exec_driver_sql(
                        "SELECT has_sequence_privilege('eaag_s06_audit_writer','audit.audit_sequence','USAGE')"
                    ).scalar_one()
                    policy_rows = connection.exec_driver_sql(
                        "SELECT p.polname,p.polcmd::text AS command,p.polpermissive,"
                        "(0=ANY(p.polroles) OR (SELECT oid FROM pg_roles WHERE rolname='eaag_s06_audit_writer')"
                        "=ANY(p.polroles)) AS applies,"
                        "pg_get_expr(coalesce(p.polwithcheck,p.polqual),p.polrelid) AS private_expression "
                        "FROM pg_policy p WHERE p.polrelid='audit.events'::regclass ORDER BY p.polname"
                    ).mappings().all()
                    policies = [{"name": row["polname"], "command": row["command"],
                                 "permissive": row["polpermissive"], "appliesToWriter": row["applies"],
                                 "form": policy_form(row["private_expression"]),
                                 "recognitionEvidence": policy_evidence(row["private_expression"])}
                                for row in policy_rows]
                    report["auditEventPolicies"] = policies
                    report["platformEventDecisions"] = {
                        event_type: row_policy_decision(policies, event_type) for event_type in
                        ("role-assignment", "principal-change", "authorization-denied",
                         "authentication", "resource-read")
                    }
                    # Enrollment INSERT has no user trigger in the pinned source;
                    # reveal only count/mismatch, never trigger bodies.
                    report["auditUserInsertTriggerCount"] = connection.exec_driver_sql(
                        "SELECT count(*) FROM pg_trigger WHERE NOT tgisinternal "
                        "AND tgrelid IN ('audit.events'::regclass,'audit.outbox'::regclass) "
                        "AND (tgtype::integer & 4)<>0"
                    ).scalar_one()
                finally:
                    connection.rollback()
        finally:
            engine.dispose()

    ok, _ = stage("live-identity-and-transitive-catalog", catalog)
    if not ok:
        report["status"] = "BLOCKED_CATALOG_PROOF"
        return report

    def logs():
        result = subprocess.run(
            ["docker", "logs", "--tail", "3000", observed["container"]["id"]],
            capture_output=True, timeout=30, check=False,
        )
        require(result.returncode == 0, "DOCKER_LOG_READ_FAILED")
        require(len(result.stdout) + len(result.stderr) <= 8 * 1024 * 1024, "LOG_CAPTURE_BOUND")
        streams = (result.stdout, result.stderr)
        report["serverErrorSummary"] = {
            "auditEventsRlsErrors": sum(len(re.findall(
                rb'new row violates row-level security policy for table "?events"?', stream, re.I
            )) for stream in streams),
            "auditSchemaUsageErrors": sum(len(re.findall(
                rb'permission denied for schema "?audit"?', stream, re.I
            )) for stream in streams),
            "appendPlatformContextPresent": any(
                b"iam_p01_append_platform" in stream for stream in streams),
            "rawLogsExcluded": True, "errorContextAssociation": "not inferred from aggregate counts",
        }

    stage("bounded-sanitized-existing-server-logs", logs)
    root_usage = next(row["usage"] for row in report["schemaUsage"]
                      if row["role"] == ROOT_ROLE and row["schema"] == "audit")
    report["h07AuditNamespaceCorrectionObserved"] = root_usage
    mismatches = []
    for row in report["schemaUsage"]:
        if not row["usage"]:
            mismatches.append({"kind": "SCHEMA_USAGE", "role": row["role"], "object": row["schema"]})
    for row in report["functionEdges"]:
        if not row["execute"] or row["actualOwner"] != row["expectedOwner"] or not row["securityDefiner"]:
            mismatches.append({"kind": "FUNCTION_EDGE", **row})
    for row in report["tableEdges"]:
        for privilege, allowed in row["privileges"].items():
            if not allowed:
                mismatches.append({"kind": "TABLE_PRIVILEGE", "role": row["role"],
                                   "object": row["table"], "privilege": privilege})
    report["permissionMismatches"] = mismatches
    writer_flags = next(row for row in report["roleFlags"] if row["role"] == WRITER)
    audit_table = next(row for row in report["tableEdges"] if row["table"] == "audit.events")
    established = (
        root_usage and not [m for m in mismatches if m.get("function") !=
                           "audit.iam_p01_activity(text,text,text)"] and report["sequenceUsage"]
        and not writer_flags["rolsuper"] and not writer_flags["rolbypassrls"]
        and not writer_flags["rolinherit"] and not writer_flags["memberships"]
        and audit_table["rls"] and audit_table["owner"] != WRITER
        and report["platformEventDecisions"]["role-assignment"]["decision"] == "DENIED"
        and report["auditUserInsertTriggerCount"] == 0
    )
    report["deniedObjectAttribution"] = {
        "status": "CATALOG_PROVEN_ROW_POLICY_MISMATCH" if established else "NOT_CONCLUSIVE",
        "object": "audit.events" if established else None,
        "operation": "INSERT" if established else None,
        "effectiveRole": WRITER if established else None,
        "sessionRole": "eaag_fp005_operator",
        "enrollmentRootRole": ROOT_ROLE,
        "boundary": "applicable INSERT WITH CHECK policies reject platform role-assignment"
        if established else "review explicit mismatches or UNKNOWN policy forms",
        "historicalLogAttribution": "aggregate log counts are corroboration, not a matched backend stack",
    }
    report["status"] = "READ_ONLY_EVIDENCE_COMPLETE" if established else "ATTRIBUTION_NOT_CONCLUSIVE"
    return report


def closure_binding(directory, ownership, diagnostic):
    """Pure target binding; never adopts the diagnostic tree as deployed source."""
    require(str(Path(directory).absolute()).casefold() == H08_DIRECTORY.casefold(),
            "EXACT_PRESERVED_H08_DIRECTORY_REQUIRED")
    require(ownership.get("runId") == H08_RUN
            and ownership.get("candidateSha256") == H08_CANDIDATE,
            "EXACT_PRESERVED_H08_CANDIDATE_REQUIRED")
    require(ownership.get("image") ==
            "postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd",
            "H08_IMAGE_BINDING")
    require(diagnostic.get("runId") == H08_RUN
            and diagnostic.get("candidateSha256") == H08_CANDIDATE
            and diagnostic.get("operation") == "enrollment-authority-and-audit"
            and diagnostic.get("sqlstate") == "42501"
            and diagnostic.get("transactions") == {
                "schema": "committed", "fixtures": "committed", "enrollment": "rolled-back",
            }, "H08_PREPARATION_EVIDENCE_BINDING")


def diagnose_closure(directory, source_manifest, source_sha256):
    """Catalog inventory only. Unknown policy semantics never imply Allow."""
    report = {
        "schemaVersion": "iam-p01-h08-authorization-closure-v1",
        "status": "BLOCKED_BEFORE_DOCKER_OR_SQL",
        "deployedCandidateSha256": H08_CANDIDATE,
        "runId": H08_RUN, "readOnly": True, "productionAllowed": False,
        "protectedFunctionsInvoked": False, "policySqlExecuted": False,
        "historicalFailingStatementAttributed": False,
        "staticClosureComplete": False,
    }
    engine = None
    try:
        manifest_path = Path(source_manifest).absolute()
        require(manifest_path == ROOT / "docs/acc01-iam-p01-h08-diagnostic-sources.json",
                "DIAGNOSTIC_MANIFEST_PATH")
        require(re.fullmatch(r"[a-f0-9]{64}", source_sha256 or "") is not None
                and hashlib.sha256(manifest_path.read_bytes()).hexdigest() == source_sha256,
                "DIAGNOSTIC_MANIFEST_PIN")
        manifest = json.loads(manifest_path.read_text("utf-8"))
        require(manifest.get("schemaVersion") == "iam-p01-h08-diagnostic-sources-v1",
                "DIAGNOSTIC_MANIFEST_SCHEMA")
        required_sources = {
            "scripts/iam_p01_h08_permission_inspect.py",
            "scripts/isolated_validation.py", "scripts/isolated_validation_docker.py",
            "docs/acc01-iam-p01-h08-authorization-matrix.json",
        }
        require({row["path"] for row in manifest["files"]} == required_sources
                and len(manifest["files"]) == len(required_sources),
                "DIAGNOSTIC_SOURCE_SET")
        for row in manifest["files"]:
            path = ROOT / row["path"]
            require(not path.is_symlink() and path.is_file()
                    and hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"],
                    "DIAGNOSTIC_SOURCE_CHANGED")
        report["diagnosticSourceManifestSha256"] = source_sha256
        # Reject reparse points before opening evidence or credentials.
        supplied = Path(directory).absolute()
        for node in (supplied, *supplied.parents):
            require(not node.is_symlink() and not (
                hasattr(node, "is_junction") and node.is_junction()
            ), "H08_EVIDENCE_REPARSE_POINT")
        def evidence(name):
            path = supplied / name
            require(path.is_file() and not path.is_symlink(), "H08_EVIDENCE_FILE")
            return json.loads(path.read_text("utf-8"))
        ownership = evidence("ownership.json")
        preparation = evidence("preparation-diagnostics.json")
        closure_binding(directory, ownership, preparation)
        from isolated_validation import validate_plan
        from isolated_validation_docker import verify_all
        validate_plan(ownership)
        observed = verify_all(ownership)
        report["originalResourcesVerified"] = True
        from sqlalchemy import URL, create_engine, text
        from sqlalchemy.pool import NullPool
        credential_dir = supplied / "credentials"
        require(credential_dir.is_dir() and not credential_dir.is_symlink()
                and not (hasattr(credential_dir, "is_junction") and credential_dir.is_junction()),
                "H08_CREDENTIAL_DIRECTORY")
        secret_path = credential_dir / "bootstrap"
        require(secret_path.is_file() and not secret_path.is_symlink(), "H08_OWNER_SECRET_FILE")
        password = secret_path.read_text("utf-8").strip()
        require(24 <= len(password) <= 256 and not any(c in password for c in "\x00\r\n"),
                "H08_OWNER_SECRET_FORMAT")
        engine = create_engine(URL.create(
            "postgresql+psycopg", username="nexus_validation_owner", password=password,
            host="127.0.0.1", port=ownership["port"], database=ownership["database"],
        ), poolclass=NullPool, hide_parameters=True, connect_args={"connect_timeout": 3})
        report["status"] = "BLOCKED_CATALOG_PROOF"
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
                    ownership["database"], "nexus_validation_owner", "nexus_validation_owner",
                    ownership["clusterId"], ownership["marker"], 170007,
                ), "H08_LIVE_TARGET_IDENTITY")
                require(connection.exec_driver_sql(
                    "SELECT task_id,cluster_id FROM acc01_target.installation"
                ).all() == [(H08_RUN, ownership["clusterId"])], "H08_LIVE_INSTALLATION")
                require(connection.exec_driver_sql(
                    "SELECT version_num FROM s02_migrations.alembic_version"
                ).scalars().all() == ["acc01_007"], "H08_LIVE_REVISION")
                report["liveTargetVerified"] = True
                namespaces = ("identity", "organization", "governance", "audit", "acc01_target")
                roles = connection.exec_driver_sql(
                    "SELECT rolname,rolcanlogin,rolsuper,rolbypassrls,rolinherit,"
                    "ARRAY(SELECT parent.rolname FROM pg_auth_members m JOIN pg_roles parent "
                    "ON parent.oid=m.roleid WHERE m.member=r.oid ORDER BY parent.rolname) AS memberships "
                    "FROM pg_roles r WHERE starts_with(rolname,'eaag_') ORDER BY rolname"
                ).mappings().all()
                report["roles"] = [dict(row) for row in roles]
                functions = connection.execute(text(
                    "SELECT p.oid,n.nspname||'.'||p.proname||'('||"
                    "pg_get_function_identity_arguments(p.oid)||')' AS signature,"
                    "p.proname,n.nspname,r.rolname AS owner,p.prosecdef,p.proconfig,p.prosrc,"
                    "p.proacl::text AS acl FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
                    "JOIN pg_roles r ON r.oid=p.proowner WHERE n.nspname IN "
                    "('identity','organization','governance','audit','acc01_target') ORDER BY n.nspname,p.proname,p.oid"
                )).mappings().all()
                report["functions"] = [{
                    **{key: row[key] for key in ("signature", "owner", "prosecdef", "proconfig", "acl")},
                    "bodySha256": hashlib.sha256(row["prosrc"].encode("utf-8")).hexdigest(),
                } for row in functions]
                edges = []
                for caller, signature, owner in EDGES:
                    row = connection.execute(text(
                        "SELECT r.rolname AS owner,p.prosecdef,p.proconfig,"
                        "has_function_privilege(:role,p.oid,'EXECUTE') AS execute,"
                        "has_schema_privilege(:role,p.pronamespace,'USAGE') AS usage "
                        "FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
                        "WHERE p.oid=to_regprocedure(:signature)"
                    ), {"role": caller, "signature": signature}).mappings().one_or_none()
                    edges.append({
                        "caller": caller, "object": signature, "expectedOwner": owner,
                        "observed": dict(row) if row else None,
                        "classification": "UNRESOLVED" if row and row["execute"] and row["usage"]
                        and row["owner"] == owner and row["prosecdef"] else "MISSING_PERMISSION",
                        "note": "ACL presence alone is not behavioral authorization",
                    })
                report["functionEdges"] = edges
                relations = connection.exec_driver_sql(
                    "SELECT c.oid,n.nspname||'.'||c.relname AS object,c.relkind,"
                    "r.rolname AS owner,c.relrowsecurity,c.relforcerowsecurity,c.relacl::text AS acl "
                    "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "JOIN pg_roles r ON r.oid=c.relowner "
                    "WHERE n.nspname IN ('identity','organization','governance','audit','acc01_target') "
                    "AND c.relkind IN ('r','p','S') ORDER BY n.nspname,c.relname"
                ).mappings().all()
                report["relations"] = [{k: row[k] for k in row if k != "oid"} for row in relations]
                report["columnAcls"] = [dict(row) for row in connection.exec_driver_sql(
                    "SELECT n.nspname||'.'||c.relname AS object,a.attname,a.attacl::text AS acl "
                    "FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid "
                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE n.nspname IN ('identity','organization','governance','audit') "
                    "AND a.attnum>0 AND NOT a.attisdropped ORDER BY n.nspname,c.relname,a.attnum"
                ).mappings().all()]
                report["effectiveRelationPrivileges"] = [dict(row) for row in connection.exec_driver_sql(
                    "SELECT r.rolname,n.nspname||'.'||c.relname AS object,"
                    "has_table_privilege(r.oid,c.oid,'SELECT') AS select_allowed,"
                    "has_table_privilege(r.oid,c.oid,'INSERT') AS insert_allowed,"
                    "has_table_privilege(r.oid,c.oid,'UPDATE') AS update_allowed,"
                    "has_table_privilege(r.oid,c.oid,'DELETE') AS delete_allowed "
                    "FROM pg_roles r CROSS JOIN pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE starts_with(r.rolname,'eaag_') AND c.relkind IN ('r','p') "
                    "AND n.nspname IN ('identity','organization','governance','audit') "
                    "ORDER BY r.rolname,n.nspname,c.relname"
                ).mappings().all()]
                report["effectiveSequencePrivileges"] = [dict(row) for row in connection.exec_driver_sql(
                    "SELECT r.rolname,n.nspname||'.'||c.relname AS object,"
                    "has_sequence_privilege(r.oid,c.oid,'USAGE') AS usage_allowed,"
                    "has_sequence_privilege(r.oid,c.oid,'SELECT') AS select_allowed,"
                    "has_sequence_privilege(r.oid,c.oid,'UPDATE') AS update_allowed "
                    "FROM pg_roles r CROSS JOIN pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE starts_with(r.rolname,'eaag_') AND c.relkind='S' "
                    "AND n.nspname IN ('identity','organization','governance','audit') "
                    "ORDER BY r.rolname,n.nspname,c.relname"
                ).mappings().all()]
                report["triggerInventory"] = [dict(row) for row in connection.exec_driver_sql(
                    "SELECT n.nspname||'.'||c.relname AS object,t.tgname,t.tgenabled,"
                    "t.tgisinternal,t.tgfoid::regprocedure::text AS function "
                    "FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid "
                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE n.nspname IN ('identity','organization','governance','audit') "
                    "ORDER BY n.nspname,c.relname,t.tgname"
                ).mappings().all()]
                policies = connection.exec_driver_sql(
                    "SELECT n.nspname||'.'||c.relname AS object,p.polname,p.polcmd::text AS command,"
                    "p.polpermissive,p.polroles::text AS roleOids,"
                    "pg_get_expr(p.polqual,p.polrelid) AS using_expression,"
                    "pg_get_expr(p.polwithcheck,p.polrelid) AS check_expression "
                    "FROM pg_policy p JOIN pg_class c ON c.oid=p.polrelid "
                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE n.nspname IN ('identity','organization','governance','audit') "
                    "ORDER BY n.nspname,c.relname,p.polname"
                ).mappings().all()
                report["policies"] = [{
                    **{k: row[k] for k in ("object", "polname", "command", "polpermissive", "roleoids")},
                    "using": policy_evidence(row["using_expression"]),
                    "withCheck": policy_evidence(row["check_expression"]),
                    "classification": "UNRESOLVED",
                } for row in policies]
                report["schemaUsage"] = [{
                    "role": role["rolname"], "schema": namespace,
                    "usage": connection.execute(text(
                        "SELECT has_schema_privilege(:role,:namespace,'USAGE')"
                    ), {"role": role["rolname"], "namespace": namespace}).scalar_one(),
                } for role in roles for namespace in namespaces]
            finally:
                connection.rollback()
        report["status"] = "READ_ONLY_CATALOG_INVENTORY_COMPLETE_STATIC_CLOSURE_PENDING"
        report["exactFailureAttribution"] = "UNRESOLVED_NO_MATCHED_BACKEND_STATEMENT"
        result = subprocess.run(
            ["docker", "logs", "--tail", "3000", observed["container"]["id"]],
            capture_output=True, timeout=30, check=False,
        )
        report["existingLogReadSucceeded"] = result.returncode == 0
        if result.returncode == 0 and len(result.stdout) + len(result.stderr) <= 8 * 1024 * 1024:
            report["sanitizedLogCounts"] = {
                "permissionDenied": sum(len(re.findall(rb"permission denied", stream, re.I))
                                        for stream in (result.stdout, result.stderr)),
                "rowPolicyViolations": sum(len(re.findall(
                    rb"violates row-level security policy", stream, re.I
                )) for stream in (result.stdout, result.stderr)),
            }
        report["rawLogsExcluded"] = True
        report["logContextAttribution"] = "NOT_INFERRED"
    except Exception as error:
        report["blocker"] = {
            "category": type(error).__name__,
            "reason": str(error) if isinstance(error, InspectionRejected) else "OPERATION_FAILED",
        }
    finally:
        if engine is not None:
            engine.dispose()
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner-run", action="store_true", required=True)
    parser.add_argument("--directory", required=True)
    parser.add_argument("--authorization-closure", action="store_true")
    parser.add_argument("--diagnostic-source-manifest")
    parser.add_argument("--diagnostic-source-sha256")
    args = parser.parse_args(argv)
    sys.dont_write_bytecode = True
    for relative in (
        "scripts", "packages/domain/src", "packages/application/src", "packages/persistence/src",
        "packages/identity-adapters/src", "packages/policy-engine/src", "apps/control-plane/src",
    ):
        sys.path.insert(0, str(ROOT / relative))
    report = diagnose_closure(
        args.directory, args.diagnostic_source_manifest, args.diagnostic_source_sha256,
    ) if args.authorization_closure else diagnose(args.directory)
    print(json.dumps(report, indent=2))
    return 0 if report["status"] in {
        "READ_ONLY_EVIDENCE_COMPLETE",
        "READ_ONLY_CATALOG_INVENTORY_COMPLETE_STATIC_CLOSURE_PENDING",
    } else 2


if __name__ == "__main__":
    raise SystemExit(main())
