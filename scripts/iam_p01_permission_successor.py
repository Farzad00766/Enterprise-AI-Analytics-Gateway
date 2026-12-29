"""Pinned H08 successor application/readiness port; no effects on import.

The caller supplies an already positively attested isolated connection and owns
its transaction. This is not a general SQL executor or an in-place recovery CLI.
"""
import hashlib
import json
from pathlib import Path

from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "deployments/local/acc01/migrations/acc01_007_iam_p01_permission_boundary.sql"
MANIFEST = "deployments/local/acc01/iam-p01-permission-sources.json"
PRESERVED_RUNS = frozenset({
    "nexus-val-65c925595cbb4ed9a0cc12e384aa9edf",
    "nexus-val-a17a9c8cc13d471aae1b9fcd069e79d1",
    "nexus-val-dd4f7d666d774e22b32e49ea444e3a64",
    "nexus-val-d8b2281e149d4619b3c02175d5a6d150",
    "nexus-val-65c4eb20cff94f86a7beacccc43d0678",
    "nexus-val-40fd9436803d477bb6a26df99d36661d",
    "nexus-val-34cc949f1d354b9c9dbadff676fc2e1a",
    "nexus-val-46b252d83ee541b2ad6a6ca16b03dac8",
    "nexus-val-74e789dd49884f4e964a03cb81fe2ac6",
    "nexus-val-16756fc1113e4ac29e41eb43fcb8fe90",
    "nexus-val-945ffd4aec9e417393d6092456e339f5",
    "nexus-val-49398973d03144cf97312d6dd53da0a3",
})


def verified_successor():
    manifest = json.loads((ROOT / MANIFEST).read_text("utf-8"))
    if (manifest.get("predecessor") != "acc01_006"
            or manifest.get("revision") != "acc01_007"
            or manifest.get("path") != SOURCE):
        raise AuthorizationDenied("Permission successor source manifest mismatch")
    path = ROOT / SOURCE
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != manifest.get("sha256"):
        raise AuthorizationDenied("Permission successor source identity mismatch")
    return path.read_text("utf-8")


def verify_permission_successor(connection):
    from eaag_persistence.acc01_target import verify_iam_permission_envelope
    verify_iam_permission_envelope(connection)


def apply_isolated_successor(connection, ownership):
    """Supported 006->007 on an independently approved isolated fixture, never old failures."""
    from isolated_validation import validate_plan
    validate_plan(ownership)
    if ownership["runId"] in PRESERVED_RUNS:
        raise AuthorizationDenied("Historical failed target is preserved")
    from isolated_validation_docker import verify_all
    verify_all(ownership)
    url = connection.engine.url
    if (url.drivername != "postgresql+psycopg" or url.host != "127.0.0.1"
            or url.port != ownership["port"] or url.database != ownership["database"]
            or url.username != "nexus_validation_owner" or url.query
            or not connection.in_transaction()):
        raise AuthorizationDenied("Explicit isolated upgrade transaction/endpoint required")
    row = connection.exec_driver_sql(
        "SELECT current_database(),session_user,current_user,"
        "(SELECT system_identifier::text FROM pg_control_system()),"
        "shobj_description(oid,'pg_database'),current_setting('server_version_num')::integer "
        "FROM pg_database WHERE datname=current_database()"
    ).one()
    if tuple(row) != (
        ownership["database"], "nexus_validation_owner", "nexus_validation_owner",
        ownership["clusterId"], ownership["marker"], 170007,
    ):
        raise AuthorizationDenied("Isolated permission upgrade target mismatch")
    if connection.exec_driver_sql(
        "SELECT task_id,cluster_id FROM acc01_target.installation"
    ).all() != [(ownership["runId"], ownership["clusterId"])]:
        raise AuthorizationDenied("Isolated permission upgrade installation mismatch")
    if connection.exec_driver_sql(
        "SELECT version_num FROM s02_migrations.alembic_version"
    ).scalars().all() != ["acc01_006"]:
        raise AuthorizationDenied("Exact permission upgrade predecessor required")
    connection.exec_driver_sql(verified_successor())
    changed = connection.execute(text(
        "UPDATE s02_migrations.alembic_version SET version_num='acc01_007' "
        "WHERE version_num='acc01_006'"
    ))
    if changed.rowcount != 1:
        raise AuthorizationDenied("Permission successor ledger mismatch")
    verify_permission_successor(connection)
    # Deliberately no commit, ownership-file rewrite or runtime attestation publication.
