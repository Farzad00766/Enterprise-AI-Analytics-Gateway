"""Read-only Owner preflight over the accepted bounded platform Audit contract.

No engine construction, credential acquisition, pruning, budget override or SQL
execution on import. The caller must positively verify the isolated target first.
"""

import hashlib
import re

from eaag_domain.errors import DependencyUnavailable, InvalidValue
from eaag_persistence.platform_history import verify_platform_history_with_executor


def audit_capacity_preflight(
    execute, *, target_verified: bool, planned_events: int, approved_body_sha256: str,
):
    if target_verified is not True or not callable(execute):
        raise InvalidValue("Positive target verification and owning executor required")
    if type(planned_events) is not int or planned_events < 1:
        raise InvalidValue("Explicit Owner workload estimate required")
    if type(approved_body_sha256) is not str or re.fullmatch(r"[a-f0-9]{64}", approved_body_sha256) is None:
        raise InvalidValue("Reviewed installed-function source pin required")
    # Option D/fp005_008 removed the permanent 4096-event lifetime ceiling.
    # Verify the actual installed canonical writer and authoritative chain;
    # never assume that the presence of a migration file proves installation.
    row = execute(
        "SELECT p.prosrc AS body,r.rolname AS owner,p.prosecdef,p.proconfig "
        "FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_roles r ON r.oid=p.proowner "
        "WHERE p.oid=to_regprocedure("
        "'audit.fp005_append_management(text,text,timestamptz,text,text,text,text,text,"
        "text,text,text,text,text,text,text,text)')", {},
    ).mappings().one()
    body = row["body"]
    if (
        not isinstance(body, str) or row["owner"] != "eaag_s02_owner" or row["prosecdef"] is not False
        or row["proconfig"] != ["search_path=pg_catalog"]
        or hashlib.sha256(body.replace("\r\n", "\n").strip().encode("utf-8")).hexdigest() != approved_body_sha256
        or "fp005_platform_chain_lock" not in body
        or "fp005_platform_chain_advance" not in body or "4096" in body
    ):
        raise DependencyUnavailable("Installed platform Audit capacity contract unavailable")
    checkpoint = verify_platform_history_with_executor(execute)
    if checkpoint.complete is not True:
        raise DependencyUnavailable("Incomplete platform Audit history")
    return {
        "schemaVersion": "iam-p01-capacity-preflight-v1",
        "platformEventCount": checkpoint.event_count,
        "headSequence": checkpoint.last_sequence,
        "headDigest": checkpoint.last_digest,
        "plannedEvents": planned_events,
        "installedFunctionBodySha256": approved_body_sha256,
        "permanentLifetimeCeiling": None,
        "integrityVerified": True,
        # This is deliberately not a claim of free disk, outbox throughput,
        # pending-delivery headroom or Production readiness.
        "outboxAndStorageCapacityAssessed": False,
        "protectedWorkloadAdmitted": False,
    }


def admit_iam_workload(
    execute, *, target_verified: bool, planned_events: int,
    approved_function_body_sha256: str, approved_max_database_bytes: int,
):
    """Admit a bounded IAM workload only after integrity, queue and storage checks.

    Storage uses the Owner-approved database-size bound. It does not pretend to
    know host filesystem free space; the bound is an explicit conservative cap.
    """
    if type(approved_max_database_bytes) is not int or approved_max_database_bytes < 1:
        raise InvalidValue("Approved maximum database size required")
    preflight = audit_capacity_preflight(
        execute, target_verified=target_verified, planned_events=planned_events,
        approved_body_sha256=approved_function_body_sha256,
    )
    pending = execute(
        "SELECT count(*) FROM audit.outbox o JOIN audit.events e USING(audit_event_id) "
        "WHERE e.scope_type='platform' AND o.delivery_state<>'acked'", {},
    ).scalar_one()
    database_bytes = execute("SELECT pg_database_size(current_database())", {}).scalar_one()
    if type(pending) is not int or pending < 0 or pending + planned_events > 1024:
        raise DependencyUnavailable("IAM Audit queue capacity unavailable")
    if type(database_bytes) is not int or database_bytes < 0 or database_bytes > approved_max_database_bytes:
        raise DependencyUnavailable("IAM Audit database storage bound exceeded")
    preflight.update({
        "outboxAndStorageCapacityAssessed": True,
        "pendingOutboxEvents": pending,
        "databaseBytes": database_bytes,
        "approvedMaxDatabaseBytes": approved_max_database_bytes,
        "protectedWorkloadAdmitted": True,
    })
    return preflight
