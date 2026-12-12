"""Reviewable v2 catalog delta and compatible row commitments, for owner use only."""

import hashlib
import json
from collections import Counter

from audit_integrity_inspection import (
    COLUMN_PRIVILEGES,
    TABLE_PRIVILEGES,
    inspect_candidate,
    verify_barrier_security,
)
from audit_lease_validation import security_projection
from audit_validation import LOGINS, ROOT, revision, snapshot, verify_privileges
from slice072_constraints import verify_constraints
from slice0726_function_acl import projection as function_acl_projection
from sqlalchemy import text

BEFORE = "s064_001"
AFTER = "s072_001"
WRITER = "eaag_s06_audit_writer"
READER = "eaag_s06_audit_reader"
DELIVERY = "eaag_s06_audit_delivery"
APPENDER = "eaag_s06_audit"
MIGRATOR = "eaag_s02_migrator"
MEMBERS = (WRITER, READER, DELIVERY)
ACTORS = (
    "initiating_principal_id",
    "initiating_principal_type",
    "executing_principal_id",
    "executing_principal_type",
)
FUNCTIONS = {
    "workspace_owned": (READER, WRITER),
    "integrity_status": (WRITER, APPENDER),
    "append_event_v2": (WRITER, APPENDER),
    "protected_append_v2": (WRITER, APPENDER),
}
SQL = ROOT / "infrastructure/database/migrations/versions/s072_001_audit_attribution.sql"


def prior():
    return json.loads((ROOT / "docs/slice-06-4-user-live-ver03.json").read_bytes())["after"]


def remove_acl(value, entry):
    entries = value.removeprefix("{").removesuffix("}").split(",")
    if entries.count(entry) != 1:
        raise ValueError("reviewed-acl-entry-missing-or-duplicate")
    entries.remove(entry)
    return "{" + ",".join(entries) + "}"


def verify_delta(current, expected, *, temporary):
    projection = {key: [row[:] for row in rows] for key, rows in current["projection"].items()}
    for row in projection["schemas"]:
        if row[0] == "organization":
            row[2] = remove_acl(row[2], READER + "=U/eaag_s02_owner")
    additions = [
        row for row in projection["functions"] if row[0] == "audit" and row[1] in FUNCTIONS
    ]
    if sorted(row[1] for row in additions) != sorted(FUNCTIONS):
        raise ValueError("unexpected-v2-function-set")
    projection["functions"] = [row for row in projection["functions"] if row not in additions]
    new_columns = [
        row for row in projection["columns"] if row[:2] == ["audit", "events"] and row[2] in ACTORS
    ]
    if sorted((row[2], row[3]) for row in new_columns) != sorted((col, None) for col in ACTORS):
        raise ValueError("unexpected-attribution-column-acl")
    projection["columns"] = [row for row in projection["columns"] if row not in new_columns]
    for row in projection["columns"]:
        if row[:2] == ["organization", "workspaces"] and row[2] in {
            "organization_id",
            "workspace_id",
        }:
            row[3] = remove_acl(row[3], READER + "=r/eaag_s02_owner")
            if row[3] == "{}":
                row[3] = None
    workspace_policy = [
        row
        for row in projection["policies"]
        if row[:3] == ["organization", "workspaces", "audit_workspace_owner_read"]
    ]
    expected_policy = [
        "organization",
        "workspaces",
        "audit_workspace_owner_read",
        "PERMISSIVE",
        "{" + READER + "}",
        "SELECT",
        "((organization_id)::text = NULLIF(current_setting("
        "'eaag.organization_id'::text, true), ''::text))",
        None,
    ]
    if workspace_policy != [expected_policy]:
        raise ValueError("unexpected-workspace-rls-predicate")
    projection["policies"].remove(expected_policy)
    if temporary:
        for owner in MEMBERS:
            grant = [owner, MIGRATOR, False, False, True]
            if projection["memberships"].count(grant) != 1:
                raise ValueError("unexpected-temporary-membership")
            projection["memberships"].remove(grant)
    if function_acl_projection(projection, remove_lock_writer=True) != function_acl_projection(
        expected["projection"]
    ):
        raise ValueError("unapproved-catalog-delta")
    bodies = current["functionDefinitionSha256"]
    old_bodies = expected["functionDefinitionSha256"]
    new_names = {key.split("(", 1)[0].split(".", 1)[1] for key in bodies.keys() - old_bodies.keys()}
    if new_names != set(FUNCTIONS) or any(bodies.get(k) != v for k, v in old_bodies.items()):
        raise ValueError("unapproved-function-definition-delta")


def verify_functions(connection):
    source = SQL.read_text(encoding="utf-8")
    for name, (owner, grantee) in FUNCTIONS.items():
        row = connection.execute(
            text(
                "SELECT p.oid,pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,p.prosrc,"
                "oidvectortypes(p.proargtypes) FROM pg_proc p "
                "JOIN pg_namespace n ON n.oid=p.pronamespace "
                "WHERE n.nspname='audit' AND p.proname=:name"
            ),
            {"name": name},
        ).one()
        body = source.split(f"FUNCTION audit.{name}(", 1)[1].split("AS $$", 1)[1].split("$$;", 1)[0]
        signature = {"workspace_owned": "text, text", "integrity_status": "text"}.get(name)
        if signature is None:
            types = ["character varying"] * 27
            types[3], types[18], types[-2], types[-1] = (
                "timestamp with time zone",
                "jsonb",
                "character",
                "character",
            )
            signature = ", ".join(types)
        if tuple(row[1:4]) != (owner, True, ["search_path=pg_catalog"]) or (
            row[4].strip() != body.strip() or row[5] != signature
        ):
            raise ValueError("unexpected-v2-function-body-or-identity")
        acl = connection.execute(
            text(
                "SELECT pg_get_userbyid(a.grantee),a.privilege_type,a.is_grantable,"
                "pg_get_userbyid(a.grantor) "
                "FROM pg_proc p,LATERAL aclexplode(p.proacl) a WHERE p.oid=:oid"
            ),
            {"oid": row[0]},
        ).all()
        owner_rows = [tuple(item) for item in acl if item[0] == owner]
        if owner_rows not in (
            [(owner, "EXECUTE", False, owner)],
            [(owner, "EXECUTE", True, owner)],
        ) or {tuple(item) for item in acl if item[0] != owner} != {
            (grantee, "EXECUTE", False, owner)
        }:
            raise ValueError("unexpected-v2-function-grant")
        for login in LOGINS.values():
            effective = connection.execute(
                text("SELECT has_function_privilege(:login,:oid,'EXECUTE')"),
                {"login": login, "oid": row[0]},
            ).scalar_one()
            if effective is not (login == grantee):
                raise ValueError("unexpected-v2-effective-function-grant")
    for caller, capability in (
        (WRITER, "audit.workspace_owned(text,text)"),
        (WRITER, "audit.integrity_lock(text)"),
        (WRITER, "audit.require_scope(text)"),
        (READER, "audit.require_scope(text)"),
        (DELIVERY, "audit.require_scope(text)"),
    ):
        if (
            connection.execute(
                text("SELECT has_function_privilege(:caller,:capability,'EXECUTE')"),
                {"caller": caller, "capability": capability},
            ).scalar_one()
            is not True
        ):
            raise ValueError("nested-capability-execute-unavailable")
    columns = connection.execute(
        text(
            "SELECT attname,format_type(atttypid,atttypmod),attnotnull "
            "FROM pg_attribute WHERE attrelid='audit.events'::regclass AND attname=ANY(:actors)"
        ),
        {"actors": list(ACTORS)},
    ).all()
    expected = {
        (col, "character varying(32)" if col.endswith("_type") else "character varying(128)", False)
        for col in ACTORS
    }
    if set(map(tuple, columns)) != expected:
        raise ValueError("unexpected-v2-column-type-or-nullability")
    constraints = connection.execute(
        text(
            "SELECT conname,contype,convalidated,conislocal,connoinherit,conparentid,coninhcount,"
            "pg_get_expr(conbin,conrelid,false) FROM pg_constraint "
            "WHERE conrelid='audit.events'::regclass "
            "AND conname IN ('audit_actor_identifier_check','audit_actor_model_check')"
        )
    ).all()
    verify_constraints(constraints, source)


def verify_attribution_security(connection, *, temporary=False):
    security = security_projection(connection)
    verify_delta(security, prior()["security"], temporary=temporary)
    verify_functions(connection)
    for login in LOGINS.values():
        for relation in (
            "audit.events",
            "audit.outbox",
            "audit.claim_ids",
            "audit.integrity_blocks",
            "organization.workspaces",
        ):
            for function, privileges in (
                ("has_table_privilege", TABLE_PRIVILEGES),
                ("has_any_column_privilege", COLUMN_PRIVILEGES),
            ):
                granted = connection.execute(
                    text(f"SELECT {function}(:login,:relation,:privileges)"),
                    {"login": login, "relation": relation, "privileges": ",".join(privileges)},
                ).scalar_one()
                if granted is not False:
                    raise ValueError("unexpected-direct-runtime-access")
    return security


def verify_profile_security(connection, expected_revision):
    if expected_revision not in {"s06_001", "s063_001", BEFORE, AFTER} or (
        revision(connection) != expected_revision
    ):
        raise ValueError("unexpected-audit-security-profile")
    if expected_revision == AFTER:
        # The exact accepted catalog/ACL comparison proves the unchanged old grants,
        # owner memberships and PUBLIC boundary before checking the additive capabilities.
        verify_attribution_security(connection)
        return dict.fromkeys(
            (
                "directRuntimeTableAccess",
                "directRuntimeColumnAccess",
                "ownerMemberships",
                "publicExecute",
            ),
            False,
        )
    if expected_revision == BEFORE:
        return verify_barrier_security(connection)[1]
    return verify_privileges(connection)


def inspect_after(connection, *, temporary=False):
    if revision(connection) != AFTER:
        raise ValueError("unexpected-attribution-revision")
    security = verify_attribution_security(connection, temporary=temporary)
    sequence = connection.execute(
        text("SELECT last_value,is_called FROM audit.audit_sequence")
    ).one()
    return {
        "revision": AFTER,
        "security": security,
        "sequence": list(sequence),
        "snapshot": snapshot(connection),
    }


def compatible_rows(connection, state):
    """Same old-column projection at both revisions; retain only bounded row hashes."""
    snapshot_digest = {}
    commitments = {}
    for path in sorted(state["snapshot"]):
        schema, table = path.split(".")
        quote = connection.dialect.identifier_preparer.quote
        payload = "to_jsonb(t)"
        if path == "audit.events" and state["revision"] == AFTER:
            payload += " - CAST(:actor_columns AS text[])"
        rows = (
            connection.execute(
                text(f"SELECT {payload} FROM {quote(schema)}.{quote(table)} t LIMIT 100001"),
                {"actor_columns": list(ACTORS)} if "actor_columns" in payload else {},
            )
            .scalars()
            .all()
        )
        if len(rows) > 100000:
            raise ValueError("historical-row-bound-exceeded")
        digests = sorted(
            hashlib.sha256(json.dumps(row, sort_keys=True, default=str).encode()).hexdigest()
            for row in rows
        )
        commitments[path] = dict(sorted(Counter(digests).items()))
        snapshot_digest[path] = {
            "count": len(rows),
            "sha256": hashlib.sha256("".join(digests).encode()).hexdigest(),
        }
    if (
        state["revision"] == AFTER
        and connection.execute(
            text(
                "SELECT EXISTS(SELECT 1 FROM audit.events WHERE schema_version='v1alpha1' AND "
                "(initiating_principal_id IS NOT NULL OR initiating_principal_type IS NOT NULL OR "
                "executing_principal_id IS NOT NULL OR executing_principal_type IS NOT NULL))"
            )
        ).scalar_one()
        is not False
    ):
        raise ValueError("legacy-audit-actor-column-populated")
    return snapshot_digest, commitments


def capture(connection, expected, *, temporary=False):
    state = (
        inspect_candidate(connection)
        if expected == BEFORE
        else inspect_after(connection, temporary=temporary)
    )
    values, rows = compatible_rows(connection, state)
    v2 = {}
    if expected == AFTER:
        events = (
            connection.execute(
                text(
                    "SELECT to_jsonb(e) FROM audit.events e "
                    "WHERE schema_version='v1alpha2' LIMIT 100001"
                )
            )
            .scalars()
            .all()
        )
        if len(events) > 100000:
            raise ValueError("attribution-row-bound-exceeded")
        v2 = dict(
            sorted(
                Counter(
                    hashlib.sha256(
                        json.dumps(event, sort_keys=True, default=str).encode()
                    ).hexdigest()
                    for event in events
                ).items()
            )
        )
    return {
        "state": state,
        "compatibleSnapshot": values,
        "rowCommitments": rows,
        "v2AuditCommitments": v2,
    }
