"""Read-only Slice 06.4 candidate catalog/snapshot inspection. No work on import.

Historical Slice 06.3 inspectors remain strict for their original revision. This
separate verifier permits only the explicitly designed barrier objects and body changes.
"""

import hashlib
import json
from typing import Any

from audit_lease_validation import security_projection
from audit_validation import LOGINS, OWNERS, ROOT, inspect_roles, load_config, revision, snapshot
from sqlalchemy import Connection, text

TARGET = "s064_001"
PREVIOUS = "s063_001"
TABLE = "integrity_blocks"
RELATIONS = {TABLE, TABLE + "_pkey"}
NEW_SIGNATURES = {
    "integrity_lock": "text",
    "integrity_block": "text, text, bigint, text",
    "integrity_history": "text, bigint, integer",
    "dispatch_ready": "text, text, text",
}
OLD_CAPABILITIES = {
    "append_event", "append_head", "counts", "delivery_row", "pending_events", "read_event",
    "recover", "transition",
}
TRANSITION = "audit.transition(text, text, text, text, text, integer)"
RECOVER = "audit.recover(text)"
HISTORICAL_VERIFY_SHA256 = "f77078c202be13d0a5ad18dbbeadf05f09fddfadcb08ad4f3e73d447974ac188"
OWNER = "eaag_s06_audit_delivery"
DISPATCH = "eaag_s06_dispatch"
MIGRATOR = "eaag_s02_migrator"
SQL_PATH = ROOT / "infrastructure/database/migrations/versions/s064_001_audit_integrity.sql"
TABLE_PRIVILEGES = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER", "MAINTAIN")
COLUMN_PRIVILEGES = ("SELECT", "INSERT", "UPDATE", "REFERENCES")


def historical() -> dict[str, Any]:
    data = (ROOT / "docs/slice-06-3-user-ver03.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != HISTORICAL_VERIFY_SHA256:
        raise ValueError("historical-verification-evidence-changed")
    report = json.loads(data)
    if report.get("passed") is not True or report.get("stage") != "verify":
        raise ValueError("historical-verification-unavailable")
    return report["after"]


def _existing_projection(current: dict[str, Any]) -> dict[str, Any]:
    projection = current["projection"]
    result = dict(projection)
    for key in ("relations", "columns"):
        result[key] = [row for row in projection[key] if not (
            row[0] == "audit" and row[1] in RELATIONS
        )]
    result["functions"] = [row for row in projection["functions"] if not (
        row[0] == "audit" and row[1] in NEW_SIGNATURES
    )]
    result["policies"] = [row for row in projection["policies"] if not (
        row[0] == "audit" and row[1] == TABLE
    )]
    return result


def _require_body(c: Connection, name: str, signature: str) -> None:
    source = SQL_PATH.read_text(encoding="utf-8")
    body = source.split(f"FUNCTION audit.{name}(", 1)[1].split("AS $$", 1)[1].split("$$;", 1)[0]
    actual = c.execute(
        text("SELECT prosrc FROM pg_proc WHERE oid=to_regprocedure(:signature)"),
        {"signature": signature},
    ).scalar_one()
    if actual.strip() != body.strip():
        raise ValueError("live-integrity-function-source-mismatch")


# PostgreSQL 17 pg_policies canonical predicates. Compare complete expressions, not
# substrings or a set of tokens. A formatting/representation mismatch stops validation.
SCOPE_PREDICATE = "((organization_id)::text = NULLIF(current_setting('eaag.organization_id'::text, true), ''::text))"
INSERT_PREDICATE = (
    "(" + SCOPE_PREDICATE + " AND (EXISTS ( SELECT 1 FROM audit.events e WHERE "
    "(((e.audit_event_id)::text = (integrity_blocks.audit_event_id)::text) AND "
    "((e.organization_id)::text = (integrity_blocks.organization_id)::text) AND "
    "(e.sequence = integrity_blocks.event_sequence)))))"
)


def require_integrity_policies(policies: list[list[Any]]) -> None:
    def normalized(value: str | None) -> str | None:
        return " ".join(value.split()) if value is not None else None

    expected = {
        ("integrity_block_read", "PERMISSIVE", "{eaag_s06_audit_delivery}", "SELECT",
         normalized(SCOPE_PREDICATE), None),
        ("integrity_block_insert", "PERMISSIVE", "{eaag_s06_audit_delivery}", "INSERT",
         None, normalized(INSERT_PREDICATE)),
        ("integrity_block_migrator_read", "PERMISSIVE", "{eaag_s02_migrator}", "SELECT",
         "true", None),
    }
    actual = {
        (*row[2:6], normalized(row[6]), normalized(row[7])) for row in policies
    }
    if len(policies) != 3 or actual != expected:
        raise ValueError("unexpected-integrity-rls-policy-expression")


def without_migration_membership(projection: dict[str, Any]) -> dict[str, Any]:
    """Remove only the exact SET-only temporary grant for precommit comparison."""
    expected = [OWNER, MIGRATOR, False, False, True]
    if projection["memberships"].count(expected) != 1:
        raise ValueError("unexpected-temporary-migration-membership")
    return {**projection, "memberships": [r for r in projection["memberships"] if r != expected]}


def verify_barrier_security(c: Connection, *, migration_member: bool = False) -> tuple[dict[str, Any], dict[str, Any]]:
    if not migration_member:
        inspect_roles(c, load_config(), complete=True)
    current = security_projection(c)
    prior = historical()["security"]
    existing = _existing_projection(current)
    if migration_member:
        existing = without_migration_membership(existing)
    if existing != prior["projection"]:
        raise ValueError("unexpected-existing-security-projection-change")
    old_defs, new_defs = prior["functionDefinitionSha256"], current["functionDefinitionSha256"]
    added = {f"audit.{name}({args})" for name, args in NEW_SIGNATURES.items()}
    if set(new_defs) != set(old_defs) | added:
        raise ValueError("unexpected-integrity-function-inventory")
    if {key for key in old_defs if old_defs[key] != new_defs[key]} != {TRANSITION, RECOVER}:
        raise ValueError("unexpected-existing-function-definition-change")
    _require_body(c, "transition", TRANSITION)
    _require_body(c, "recover", RECOVER)
    for name, args in NEW_SIGNATURES.items():
        signature = f"audit.{name}({args})"
        _require_body(c, name, signature)
        row = c.execute(
            text("SELECT p.oid,pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig "
                 "FROM pg_proc p WHERE p.oid=to_regprocedure(:signature)"),
            {"signature": signature},
        ).one()
        if tuple(row[1:]) != (OWNER, True, ["search_path=pg_catalog"]):
            raise ValueError("unsafe-integrity-capability-definition")
        acl = c.execute(
            text("SELECT pg_get_userbyid(a.grantee),a.privilege_type,a.is_grantable "
                 "FROM pg_proc p,LATERAL aclexplode(p.proacl) a WHERE p.oid=:oid"),
            {"oid": row[0]},
        ).all()
        if {tuple(item) for item in acl} != {(OWNER, "EXECUTE", False), (DISPATCH, "EXECUTE", False)}:
            # PostgreSQL's explicit owner ACL may represent the owner's grant option.
            if {tuple(item) for item in acl} != {(OWNER, "EXECUTE", True), (DISPATCH, "EXECUTE", False)}:
                raise ValueError("unexpected-integrity-capability-acl")
        for role in LOGINS.values():
            allowed = c.execute(
                text("SELECT has_function_privilege(:role,:oid,'EXECUTE')"),
                {"role": role, "oid": row[0]},
            ).scalar_one()
            if bool(allowed) != (role == DISPATCH):
                raise ValueError("unexpected-integrity-capability-caller")
    relation = c.execute(
        text("SELECT pg_get_userbyid(c.relowner),c.relrowsecurity,c.relforcerowsecurity "
             "FROM pg_class c WHERE c.oid=to_regclass('audit.integrity_blocks')")
    ).one()
    if tuple(relation) != (MIGRATOR, True, True):
        raise ValueError("unexpected-integrity-table-ownership-or-rls")
    acl = c.execute(text("SELECT pg_get_userbyid(a.grantor),pg_get_userbyid(a.grantee),"
                         "a.privilege_type,a.is_grantable FROM pg_class r,"
                         "LATERAL aclexplode(r.relacl) a WHERE r.oid=to_regclass('audit.integrity_blocks')")).all()
    delivery_acl = {tuple(row) for row in acl if row[1] == OWNER}
    if (delivery_acl != {(MIGRATOR, OWNER, "INSERT", False), (MIGRATOR, OWNER, "SELECT", False)}
        or any(row[0] != MIGRATOR or row[1] not in {MIGRATOR, OWNER} for row in acl)):
        raise ValueError("unexpected-integrity-table-acl")
    if any(row[3] is not None for row in current["projection"]["columns"]
           if row[:2] == ["audit", TABLE]):
        raise ValueError("unexpected-integrity-table-column-acl")
    new_relations = {
        row[1] for row in current["projection"]["relations"]
        if row[0] == "audit" and row[1] in RELATIONS
    }
    if new_relations != RELATIONS:
        raise ValueError("unexpected-integrity-relation-set")
    policies = [row for row in current["projection"]["policies"] if row[:2] == ["audit", TABLE]]
    require_integrity_policies(policies)
    for role in (*OWNERS, *LOGINS.values()):
        if c.execute(text("SELECT has_schema_privilege(:r,'audit','CREATE')"), {"r": role}).scalar_one():
            raise ValueError("unexpected-audit-schema-create")
        for privilege in TABLE_PRIVILEGES:
            value = c.execute(
                text("SELECT has_table_privilege(:r,'audit.integrity_blocks',:p)"),
                {"r": role, "p": privilege},
            ).scalar_one()
            if bool(value) != (role == OWNER and privilege in {"SELECT", "INSERT"}):
                raise ValueError("unexpected-integrity-table-privilege")
        for privilege in COLUMN_PRIVILEGES:
            value = c.execute(
                text("SELECT has_any_column_privilege(:r,'audit.integrity_blocks',:p)"),
                {"r": role, "p": privilege},
            ).scalar_one()
            if bool(value) != (role == OWNER and privilege in {"SELECT", "INSERT"}):
                raise ValueError("unexpected-integrity-column-privilege")
    for role in LOGINS.values():
        for table in ("events", "outbox", "claim_ids"):
            for privilege in TABLE_PRIVILEGES:
                if c.execute(
                    text("SELECT has_table_privilege(:r,:t,:p)"),
                    {"r": role, "t": "audit." + table, "p": privilege},
                ).scalar_one():
                    raise ValueError("unexpected-existing-runtime-table-privilege")
            for privilege in COLUMN_PRIVILEGES:
                if c.execute(
                    text("SELECT has_any_column_privilege(:r,:t,:p)"),
                    {"r": role, "t": "audit." + table, "p": privilege},
                ).scalar_one():
                    raise ValueError("unexpected-existing-runtime-column-privilege")
    return current, {
        "capabilities": sorted(OLD_CAPABILITIES | NEW_SIGNATURES.keys()),
        "directRuntimeTableAccess": False,
        "directRuntimeColumnAccess": False,
        "ownerMemberships": False,
        "publicExecute": False,
        "integrityBlockOwnerPrivileges": ["INSERT", "SELECT"],
    }


def seed_projection(c: Connection, *, actual: bool) -> dict[str, Any]:
    """Hash the expected seed or actual latch identities, excluding observation time."""
    sql = (
        "SELECT organization_id,audit_event_id,event_sequence,reason_code FROM audit.integrity_blocks "
        "ORDER BY organization_id LIMIT 100001"
        if actual else
        "SELECT DISTINCT ON (e.organization_id) e.organization_id,e.audit_event_id,e.sequence,"
        "'historical-integrity-quarantine' FROM audit.events e JOIN audit.outbox o USING(audit_event_id) "
        "WHERE o.delivery_state='quarantined' AND o.last_error_reason='integrity-verification-failed' "
        "ORDER BY e.organization_id,e.sequence LIMIT 100001"
    )
    rows = [list(row) for row in c.execute(text(sql))]
    if len(rows) > 100000:
        raise ValueError("integrity-seed-snapshot-bound-exceeded")
    return {"count": len(rows), "sha256": hashlib.sha256(json.dumps(rows, default=str).encode()).hexdigest()}


def inspect_candidate(c: Connection, *, migration_member: bool = False) -> dict[str, Any]:
    if revision(c) != TARGET:
        raise ValueError("unexpected-integrity-database-revision")
    security, privileges = verify_barrier_security(c, migration_member=migration_member)
    sequence = c.execute(text("SELECT last_value,is_called FROM audit.audit_sequence")).one()
    tables = snapshot(c)
    if set(tables) != set(historical()["snapshot"]) | {"audit.integrity_blocks"}:
        raise ValueError("unexpected-integrity-snapshot-table-set")
    return {
        "revision": TARGET,
        "snapshot": tables,
        "sequence": list(sequence),
        "security": security,
        "privileges": privileges,
        "integrityBlockProjection": seed_projection(c, actual=True),
    }
