"""Narrow lab-only test fixture ownership, recovery and dependency-aware cleanup.

No prefix-based deletion is used as ownership proof. Recovery operates only on
exact identifiers from a verified fixture manifest whose owner token, source,
lab database, marker and cluster identity all match the current owned lab.
"""

import json
import re
from pathlib import Path

from sqlalchemy import text

FIXTURE_OWNER = "fp005-capability-tests-v1"
FIXTURE_SOURCE = "tests/eng_lab/test_fp005_lab_capability.py"
MANIFEST_FILENAME = "capability-fixture-owned.json"
_FIXED_PRINCIPALS = frozenset({"fp005cap-platform", "fp005cap-operator"})
_ID = re.compile(r"^fp005cap-[a-z0-9-]{1,110}$")

CONSTRAINT_PREFLIGHT_SQL = """
SELECT n.nspname AS table_schema,
       con.conname AS constraint_name,
       t.relname AS table_name,
       rn.nspname AS referenced_schema,
       rt.relname AS referenced_table,
       ARRAY(
         SELECT a.attname::text
         FROM unnest(con.conkey) WITH ORDINALITY AS k(attnum,ord)
         JOIN pg_attribute a ON a.attrelid=con.conrelid AND a.attnum=k.attnum
         ORDER BY k.ord
       ) AS table_columns,
       ARRAY(
         SELECT a.attname::text
         FROM unnest(con.confkey) WITH ORDINALITY AS k(attnum,ord)
         JOIN pg_attribute a ON a.attrelid=con.confrelid AND a.attnum=k.attnum
         ORDER BY k.ord
       ) AS referenced_columns,
       con.contype::text AS constraint_type,
       con.condeferrable AS deferrable,
       con.condeferred AS initially_deferred
FROM pg_constraint con
JOIN pg_class t ON t.oid=con.conrelid
JOIN pg_namespace n ON n.oid=t.relnamespace
JOIN pg_class rt ON rt.oid=con.confrelid
JOIN pg_namespace rn ON rn.oid=rt.relnamespace
WHERE con.conname IN ('fp005_approval_intent_fk','fp005_intent_approval_fk')
ORDER BY n.nspname, con.conname
"""

EXPECTED_CONSTRAINT_CONTRACT = {
    ("governance", "fp005_approval_intent_fk"): {
        "table_schema": "governance",
        "constraint_name": "fp005_approval_intent_fk",
        "table_name": "fp005_management_approvals",
        "referenced_schema": "governance",
        "referenced_table": "fp005_management_intents",
        "table_columns": ["intent_id"],
        "referenced_columns": ["intent_id"],
        "constraint_type": "f",
        "deferrable": True,
        "initially_deferred": True,
    },
    ("governance", "fp005_intent_approval_fk"): {
        "table_schema": "governance",
        "constraint_name": "fp005_intent_approval_fk",
        "table_name": "fp005_management_intents",
        "referenced_schema": "governance",
        "referenced_table": "fp005_management_approvals",
        "table_columns": ["approval_id"],
        "referenced_columns": ["approval_id"],
        "constraint_type": "f",
        "deferrable": True,
        "initially_deferred": True,
    },
}

SET_CONSTRAINTS_SQL = (
    "SET CONSTRAINTS governance.fp005_approval_intent_fk, "
    "governance.fp005_intent_approval_fk DEFERRED"
)


class FixtureOwnershipError(RuntimeError):
    """Fixture manifest cannot safely prove ownership of exact rows."""


class FixtureConstraintContractError(RuntimeError):
    """Catalog constraint preflight differs from the expected schema contract."""


def expected_constraint_catalog():
    return [dict(EXPECTED_CONSTRAINT_CONTRACT[key]) for key in sorted(
        EXPECTED_CONSTRAINT_CONTRACT
    )]


def _exact_identifiers(values, label):
    if not isinstance(values, list):
        raise FixtureOwnershipError(f"{label} must be an explicit list")
    result = set()
    for value in values:
        if not isinstance(value, str) or _ID.fullmatch(value) is None:
            raise FixtureOwnershipError(f"invalid exact fixture identifier in {label}")
        result.add(value)
    return result


def validate_fixture_manifest(data, *, cluster_id, database, marker):
    """Verify lab and exact fixture ownership before recovery; fail closed."""
    if not isinstance(data, dict):
        raise FixtureOwnershipError("fixture manifest must be an object")
    if (
        data.get("owner") != FIXTURE_OWNER
        or data.get("source") != FIXTURE_SOURCE
        or data.get("clusterId") != cluster_id
        or data.get("database") != database
        or data.get("marker") != marker
    ):
        raise FixtureOwnershipError("fixture manifest does not match owned lab identity")
    approvals = _exact_identifiers(data.get("approvals", []), "approvals")
    intents = _exact_identifiers(data.get("intents", []), "intents")
    orgs = _exact_identifiers(data.get("orgs", []), "orgs")
    principals = _exact_identifiers(data.get("principals", []), "principals")
    if (approvals | intents | orgs | principals) & _FIXED_PRINCIPALS:
        raise FixtureOwnershipError("fixed platform fixture principals cannot be recovered")
    return {
        "approvals": approvals,
        "intents": intents,
        "orgs": orgs,
        "principals": principals,
    }


def manifest_payload(*, cluster_id, database, marker,
                     approvals=(), intents=(), orgs=(), principals=()):
    return {
        "owner": FIXTURE_OWNER,
        "source": FIXTURE_SOURCE,
        "clusterId": cluster_id,
        "database": database,
        "marker": marker,
        "approvals": sorted(set(approvals)),
        "intents": sorted(set(intents)),
        "orgs": sorted(set(orgs)),
        "principals": sorted(set(principals)),
    }


def _normalize_constraint_row(row):
    return {
        "table_schema": row["table_schema"],
        "constraint_name": row["constraint_name"],
        "table_name": row["table_name"],
        "referenced_schema": row["referenced_schema"],
        "referenced_table": row["referenced_table"],
        "table_columns": list(row["table_columns"]),
        "referenced_columns": list(row["referenced_columns"]),
        "constraint_type": row["constraint_type"],
        "deferrable": bool(row["deferrable"]),
        "initially_deferred": bool(row["initially_deferred"]),
    }


def verify_constraint_contract(connection):
    """Read-only catalog preflight; fail closed before any fixture mutation."""
    rows = connection.execute(text(CONSTRAINT_PREFLIGHT_SQL)).mappings().all()
    actual = {}
    for raw in rows:
        row = _normalize_constraint_row(raw)
        key = (row["table_schema"], row["constraint_name"])
        if key in actual:
            raise FixtureConstraintContractError(
                "constraint preflight mismatch [step=constraint_catalog duplicate]"
            )
        actual[key] = row
    if actual != EXPECTED_CONSTRAINT_CONTRACT:
        expected_keys = sorted(EXPECTED_CONSTRAINT_CONTRACT)
        actual_keys = sorted(actual)
        raise FixtureConstraintContractError(
            "constraint preflight mismatch [step=constraint_catalog expected="
            f"{expected_keys!r} actual={actual_keys!r}]"
        )
    return [actual[key] for key in sorted(actual)]


def delete_fixture_rows(connection, *, approvals=(), intents=(), orgs=(), principals=()):
    """Delete only exact test-owned rows in FK-safe order inside caller transaction.

    Catalog preflight runs before any mutation. Circular approval/intent FKs are
    existing schema-qualified DEFERRABLE constraints; they are explicitly deferred
    for this transaction, never disabled. Dependent intents are removed before
    approvals. Canonical audit events are never deleted.
    """
    approvals = sorted(set(approvals))
    intents = sorted(set(intents))
    orgs = sorted(set(orgs))
    principals = sorted(set(principals))
    verify_constraint_contract(connection)
    connection.exec_driver_sql(SET_CONSTRAINTS_SQL)
    for approval in approvals:
        connection.execute(
            text("DELETE FROM governance.fp005_management_intents "
                 "WHERE approval_id=:id"), {"id": approval},
        )
    for intent in intents:
        connection.execute(
            text("DELETE FROM governance.fp005_management_intents "
                 "WHERE intent_id=:id"), {"id": intent},
        )
    for approval in approvals:
        connection.execute(
            text("DELETE FROM governance.fp005_management_approvals "
                 "WHERE approval_id=:id"), {"id": approval},
        )
    for intent in intents:
        connection.execute(
            text("DELETE FROM governance.fp005_management_approvals "
                 "WHERE intent_id=:id"), {"id": intent},
        )
    for org in orgs:
        for sql in (
            "DELETE FROM governance.assignments WHERE organization_id=:id",
            "DELETE FROM governance.role_permissions WHERE organization_id=:id",
            "DELETE FROM governance.roles WHERE organization_id=:id",
            "DELETE FROM governance.administrative_coverage WHERE organization_id=:id",
            "DELETE FROM organization.workspace_memberships WHERE organization_id=:id",
            "DELETE FROM organization.organization_memberships WHERE organization_id=:id",
            "DELETE FROM organization.workspaces WHERE organization_id=:id",
            "DELETE FROM organization.organizations WHERE organization_id=:id",
        ):
            connection.execute(text(sql), {"id": org})
    for principal in principals:
        connection.execute(
            text("DELETE FROM identity.sessions WHERE principal_id=:id"), {"id": principal},
        )
        connection.execute(
            text("DELETE FROM identity.credentials WHERE principal_id=:id"),
            {"id": principal},
        )
        connection.execute(
            text("DELETE FROM identity.principals WHERE principal_id=:id"),
            {"id": principal},
        )


def verify_fixture_rows_absent(connection, *, approvals=(), intents=(), orgs=(),
                               principals=()):
    """Read-only verification of exact registered fixture IDs after cleanup."""
    def count(sql, value):
        return connection.execute(text(sql), {"id": value}).scalar_one()

    for approval in approvals:
        if count("SELECT count(*) FROM governance.fp005_management_approvals "
                 "WHERE approval_id=:id", approval):
            raise FixtureOwnershipError("registered approval row remains")
        if count("SELECT count(*) FROM governance.fp005_management_intents "
                 "WHERE approval_id=:id", approval):
            raise FixtureOwnershipError("registered intent row remains")
    for intent in intents:
        if count("SELECT count(*) FROM governance.fp005_management_intents "
                 "WHERE intent_id=:id", intent):
            raise FixtureOwnershipError("registered intent row remains")
        if count("SELECT count(*) FROM governance.fp005_management_approvals "
                 "WHERE intent_id=:id", intent):
            raise FixtureOwnershipError("registered approval row remains")
    for org in orgs:
        for sql in (
            "SELECT count(*) FROM governance.assignments WHERE organization_id=:id",
            "SELECT count(*) FROM governance.role_permissions WHERE organization_id=:id",
            "SELECT count(*) FROM governance.roles WHERE organization_id=:id",
            "SELECT count(*) FROM governance.administrative_coverage "
            "WHERE organization_id=:id",
            "SELECT count(*) FROM organization.workspace_memberships "
            "WHERE organization_id=:id",
            "SELECT count(*) FROM organization.organization_memberships "
            "WHERE organization_id=:id",
            "SELECT count(*) FROM organization.workspaces WHERE organization_id=:id",
            "SELECT count(*) FROM organization.organizations WHERE organization_id=:id",
        ):
            if count(sql, org):
                raise FixtureOwnershipError("registered organization graph row remains")
    for principal in principals:
        for sql in (
            "SELECT count(*) FROM identity.sessions WHERE principal_id=:id",
            "SELECT count(*) FROM identity.credentials WHERE principal_id=:id",
            "SELECT count(*) FROM identity.principals WHERE principal_id=:id",
        ):
            if count(sql, principal):
                raise FixtureOwnershipError("registered principal row remains")
    return True


def recover_fixture_manifest(engine, path, *, cluster_id, database, marker):
    """Recover one verified existing manifest transactionally; return None if absent."""
    path = Path(path)
    if not path.exists():
        return None
    data = json.loads(path.read_text("utf-8"))
    exact = validate_fixture_manifest(
        data, cluster_id=cluster_id, database=database, marker=marker,
    )
    counts = {key: len(value) for key, value in exact.items()}
    with engine.begin() as connection:
        delete_fixture_rows(
            connection, approvals=exact["approvals"], intents=exact["intents"],
            orgs=exact["orgs"], principals=exact["principals"],
        )
        verify_fixture_rows_absent(
            connection, approvals=exact["approvals"], intents=exact["intents"],
            orgs=exact["orgs"], principals=exact["principals"],
        )
    path.unlink()
    return {
        "manifestPresent": True,
        "manifestValidated": True,
        "registeredCounts": counts,
        "rowsAbsentAfter": True,
        "manifestRemoved": True,
    }
