"""Read-only canonical snapshot projection; importing performs no operational work."""

import hashlib
import json

EVENT_COLUMNS = (
    "sequence,audit_event_id,schema_version,event_type,occurred_at,"
    "principal_id,principal_type,scope_type,organization_id,workspace_id,"
    "action,outcome,reason_code,request_id,correlation_id,classification,"
    "actor_resolution,resource_id,resource_kind,resource_revision,"
    "previous_digest,integrity_digest"
)


def snapshot(execute, text, *, max_sequence=None):
    """Caller owns verified, read-only consistent transaction; no payload is returned."""
    event_filter = "" if max_sequence is None else " WHERE sequence <= :max"
    outbox_filter = "" if max_sequence is None else " WHERE e.sequence <= :max"
    params = {} if max_sequence is None else {"max": max_sequence}
    events = [list(map(str, row)) for row in execute(
        text("SELECT " + EVENT_COLUMNS + " FROM audit.events" + event_filter +
             " ORDER BY sequence"), params,
    ).all()]
    outbox = [list(map(str, row)) for row in execute(
        text("SELECT e.sequence,o.audit_event_id,o.delivery_state,o.attempts "
             "FROM audit.outbox o JOIN audit.events e "
             "ON e.audit_event_id=o.audit_event_id" + outbox_filter +
             " ORDER BY e.sequence,o.audit_event_id"), params,
    ).all()]

    def digest(rows):
        return hashlib.sha256(
            json.dumps(rows, separators=(",", ":")).encode("utf-8"),
        ).hexdigest()

    return {
        "eventsCount": len(events),
        "maxSequence": max((int(row[0]) for row in events), default=0),
        "eventsSha256": digest(events), "outboxCount": len(outbox),
        "outboxSha256": digest(outbox),
    }


def snapshot_views(acquire, baseline):
    """Acquire full and historical-prefix views separately; never relabel a prefix."""
    full = acquire()
    prefix = acquire(max_sequence=baseline["maxSequence"])
    return {
        "fullCurrent": full, "historicalPrefix": prefix,
        "historicalPrefixUpperSequence": baseline["maxSequence"],
        "historicalPrefixPreserved": prefix == baseline,
    }
