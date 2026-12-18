"""Verified target-profile-aware adapter for the historical FP004 branch.

Applies the original authoritative fp004_001/fp004_002 SQL bytes without
modifying historical wrappers or SQL. Equivalent target, predecessor, marker,
role and source-hash controls are enforced for the independent final target.
"""

import hashlib
from pathlib import Path

import fp005_migration_adapter as common
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
VERSIONS = ROOT / "infrastructure/database/migrations/versions"
AUTHORIZATION_TOKEN = "APPLY-VERIFIED-FP004-MIGRATIONS-001"
RETAINED_CLUSTER = common.RETAINED_CLUSTER
BASE_LEDGER = "s072_001"
TARGET_LEDGER = "fp004_002"
REQUIRED_ROLES = tuple(
    role for role in common.REQUIRED_ROLES if not role.startswith("eaag_fp005_")
)
BRANCH = (
    {
        "revision": "fp004_001", "down_revision": "s072_001",
        "wrapper": "fp004_001_platform_identity_audit.py",
        "wrapper_sha256": "61de92209ffcbdd2dc175f473458883bd2980531b6d7147c1d9bb8e770acddf8",
        "sql": "fp004_001_platform_identity_audit.sql",
        "sql_sha256": "8d20920df1163605c6e0c630d17cdc5b967cab6e775324d565c63a790405fbc5",
    },
    {
        "revision": "fp004_002", "down_revision": "fp004_001",
        "wrapper": "fp004_002_platform_outbox_integrity.py",
        "wrapper_sha256": "9e3065174d95477eecc8b4a19a1dbe1366d059183208262a56ee45d6d4e165df",
        "sql": "fp004_002_platform_outbox_integrity.sql",
        "sql_sha256": "dca33412c092f6cafc7bf974dfc8f9748525857b4762e1a0a37b589dc3ffc693",
    },
)


class FP004AdapterError(RuntimeError):
    pass


def verify_historical_sources(root=ROOT):
    versions = Path(root) / "infrastructure/database/migrations/versions"
    verified = []
    for spec in BRANCH:
        for kind, field, hash_field in (
            ("wrapper", "wrapper", "wrapper_sha256"),
            ("sql", "sql", "sql_sha256"),
        ):
            path = versions / spec[field]
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != (
                spec[hash_field]
            ):
                raise FP004AdapterError("FP004_HISTORICAL_SOURCE_HASH_MISMATCH")
            verified.append({
                "revision": spec["revision"], "kind": kind,
                "path": f"infrastructure/database/migrations/versions/{spec[field]}",
                "sha256": spec[hash_field],
            })
    return verified


def _verify_fp004_postconditions(connection):
    row = connection.execute(text(
        "SELECT "
        "to_regprocedure('audit.fp004_platform_history()') IS NOT NULL,"
        "to_regprocedure('audit.fp004_append_identity("
        "text,text,timestamptz,text,text,text,text,text,text,text,text,text,text)') IS NOT NULL,"
        "has_function_privilege('eaag_s03_identity',"
        "'audit.fp004_platform_history()','EXECUTE'),"
        "has_function_privilege('eaag_s03_identity',"
        "'audit.fp004_append_identity("
        "text,text,timestamptz,text,text,text,text,text,text,text,text,text,text)','EXECUTE'),"
        "position('4096' IN pg_get_functiondef("
        "'audit.fp004_append_identity("
        "text,text,timestamptz,text,text,text,text,text,text,text,text,text,text)'"
        "::regprocedure))>0,"
        "position('4096' IN pg_get_functiondef("
        "'audit.fp004_platform_history()'::regprocedure))>0"
    )).one()
    if tuple(row) != (True, True, True, True, True, True):
        raise FP004AdapterError("FP004_ADAPTER_POSTCONDITION_FAILED")


def apply_fp004_branch(
    connection, *, profile_name, config, attestation, expected_cluster_id,
    retained_cluster_id=RETAINED_CLUSTER, authorization_token,
    target_revision=TARGET_LEDGER, root=ROOT,
):
    if authorization_token != AUTHORIZATION_TOKEN:
        raise FP004AdapterError("FP004_ADAPTER_AUTHORIZATION_REQUIRED")
    if target_revision != TARGET_LEDGER:
        raise FP004AdapterError("FP004_ADAPTER_TARGET_REVISION_INVALID")
    if config.get("productionAllowed") is not False:
        raise FP004AdapterError("FP004_ADAPTER_PRODUCTION_FORBIDDEN")
    if expected_cluster_id == retained_cluster_id:
        raise FP004AdapterError("FP004_ADAPTER_RETAINED_CLUSTER_FORBIDDEN")
    try:
        profile = common.target_from_config(profile_name, config)
        verified_sources = verify_historical_sources(root)
        versions = Path(root) / "infrastructure/database/migrations/versions"
        cluster = common._verify_connection(
            connection, profile, attestation, expected_cluster_id,
        )
    except common.AdapterError as error:
        raise FP004AdapterError(str(error)) from None
    placeholders = ",".join(f":role{index}" for index in range(len(REQUIRED_ROLES)))
    parameters = {
        f"role{index}": role for index, role in enumerate(REQUIRED_ROLES)
    }
    base_roles = connection.execute(text(
        "SELECT to_regclass('s02_migrations.alembic_version') IS NOT NULL,"
        "to_regclass('audit.events') IS NOT NULL,"
        "to_regclass('audit.outbox') IS NOT NULL,"
        f"(SELECT count(*) FROM pg_roles WHERE rolname IN ({placeholders}))"
    ), parameters).one()
    if tuple(base_roles) != (True, True, True, len(REQUIRED_ROLES)):
        raise FP004AdapterError("FP004_ADAPTER_BASE_PRECONDITION_FAILED")
    ledger = list(connection.execute(text(
        "SELECT version_num FROM s02_migrations.alembic_version"
    )).scalars().all())
    if ledger != [BASE_LEDGER]:
        raise FP004AdapterError("FP004_ADAPTER_LEDGER_PREDECESSOR_MISMATCH")
    applied = []
    current = BASE_LEDGER
    for spec in BRANCH:
        if spec["down_revision"] != current:
            raise FP004AdapterError("FP004_ADAPTER_REVISION_ORDER_INVALID")
        sql_path = versions / spec["sql"]
        raw = sql_path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != spec["sql_sha256"]:
            raise FP004AdapterError("FP004_ADAPTER_SQL_HASH_MISMATCH")
        connection.exec_driver_sql(raw.decode("utf-8"))
        updated = connection.execute(text(
            "UPDATE s02_migrations.alembic_version SET version_num=:next "
            "WHERE version_num=:current"
        ), {"next": spec["revision"], "current": current})
        if updated.rowcount != 1:
            raise FP004AdapterError("FP004_ADAPTER_LEDGER_UPDATE_FAILED")
        current = spec["revision"]
        applied.append(current)
    if current != TARGET_LEDGER:
        raise FP004AdapterError("FP004_ADAPTER_TARGET_NOT_REACHED")
    _verify_fp004_postconditions(connection)
    return {
        "status": "VERIFIED_FP004_TARGET_ADAPTER_APPLIED",
        "profile": profile_name, "clusterId": cluster,
        "database": profile.database, "marker": profile.marker,
        "fromLedger": BASE_LEDGER, "toLedger": TARGET_LEDGER,
        "appliedRevisions": applied,
        "verifiedSourceHashes": verified_sources,
        "productionAllowed": False,
    }
