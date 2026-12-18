"""Shared helpers for isolated capacity-target PostgreSQL tests.

All helpers operate only on the explicitly selected capacity-fp005-v1 profile.
No retained or final target helper is called, and no direct event insert is used
to fabricate authorized platform history.
"""

import importlib
from datetime import UTC, datetime
from uuid import uuid4

import fp005_bootstrap
from sqlalchemy import text

fp005_bootstrap.bootstrap()
_audit = importlib.import_module("eaag_domain.audit")
_governance = importlib.import_module("eaag_domain.governance")
_values = importlib.import_module("eaag_domain.values")
ActorResolution = _audit.ActorResolution
AuditEvent = _audit.AuditEvent
EventType = _audit.EventType
Outcome = _audit.Outcome
compute_digest = _audit.compute_digest
Scope = _governance.Scope
PrincipalReference = _values.PrincipalReference
PrincipalType = _values.PrincipalType

ROOT = str(fp005_bootstrap.ROOT)


class TrackingLedger:
    def __init__(self):
        self.ids = []

    def add(self, **ids):
        self.ids.append(ids)

    def remove(self, **ids):
        return None

    def cleanup_all(self, _engine):
        return None


def capability_module():
    return fp005_bootstrap.load_module_from_path(
        "capacity_capability_module",
        "tests/eng_lab/test_fp005_lab_capability.py",
    )


def profile_engines(cap):
    return {
        "identity": cap.profile_engine("eaag_s03_identity", "identity"),
        "management": cap.profile_engine("eaag_fp005_management", "management"),
        "operator": cap.profile_engine("eaag_fp005_operator", "operator"),
        "admin": cap.engine(),
    }


def dispose_engines(engines):
    for value in engines.values():
        value.dispose()


def prepare_lab_identity(cap, admin):
    with admin.begin() as c:
        cap.verify_db(c)
        cluster_id = c.execute(text(
            "SELECT system_identifier::text FROM pg_control_system()"
        )).scalar_one()
        cap._ensure_principal(c, cap.ACTOR_ID, cap.ACTOR_SESSION)
        cap._ensure_principal(c, cap.OPERATOR_ID)
        installation = c.execute(text(
            "SELECT initialized,principal_id FROM identity.installation"
        )).one()
        if installation[0]:
            if installation[1] != cap.ACTOR_ID:
                raise RuntimeError("Capacity lab installation belongs to another principal")
        else:
            c.execute(text(
                "UPDATE identity.installation SET initialized=true,"
                "principal_id=:actor WHERE singleton"
            ), {"actor": cap.ACTOR_ID})
        assignment = c.execute(text(
            "SELECT principal_id FROM governance.initial_platform_assignments "
            "WHERE singleton"
        )).one_or_none()
        if assignment is None:
            c.execute(text(
                "INSERT INTO governance.initial_platform_assignments VALUES "
                "(true,'candidate-initial-assignment',:actor,'human-user',"
                "'candidate-initial-platform','platform','active',1)"
            ), {"actor": cap.ACTOR_ID})
        elif assignment[0] != cap.ACTOR_ID:
            raise RuntimeError("Unexpected capacity lab platform assignment owner")
    return {
        "actor": cap.ACTOR_ID, "operator": cap.OPERATOR_ID,
        "session": cap.ACTOR_SESSION, "clusterId": cluster_id,
        "ledger": TrackingLedger(),
    }


def make_case(cap, lab_identity, management, operator):
    return cap.CapabilityCase(lab_identity, management, operator)


def platform_counts(admin, verify_db):
    with admin.connect() as c:
        verify_db(c)
        value = tuple(c.execute(text(
            "SELECT (SELECT count(*) FROM audit.events e "
            " WHERE e.scope_type='platform' AND e.organization_id IS NULL),"
            "(SELECT count(*) FROM audit.outbox o JOIN audit.events e "
            " USING(audit_event_id) WHERE e.scope_type='platform' "
            " AND e.organization_id IS NULL AND o.delivery_state<>'pending')"
        )).one())
        c.rollback()
    return int(value[0]), int(value[1])


def platform_head(admin, verify_db):
    with admin.connect() as c:
        verify_db(c)
        row = c.execute(text(
            "SELECT sequence,integrity_digest FROM audit.events "
            "WHERE scope_type='platform' AND organization_id IS NULL "
            "ORDER BY sequence DESC LIMIT 1"
        )).one_or_none()
        c.rollback()
    return (int(row[0]), row[1]) if row is not None else (0, None)


def unique(prefix):
    return f"fp005cap-{prefix}-{uuid4().hex[:12]}"


def identity_event(prefix="capacity"):
    suffix = uuid4().hex[:12]
    principal = PrincipalReference(
        f"fp005cap-actor-{suffix}", PrincipalType.HUMAN_USER,
    )
    event = AuditEvent(
        f"fp005cap-{prefix}-{suffix}", EventType.RESOURCE_READ,
        datetime.now(UTC), Scope("platform"), "identity.read-self",
        Outcome.SUCCEEDED, "controlled-identity",
        f"fp005cap-req-{suffix}", f"fp005cap-corr-{suffix}",
        "internal", ActorResolution.AUTHENTICATED, principal=principal,
    )
    return event


def append_identity(identity_engine, event, previous):
    with identity_engine.begin() as c:
        result = c.execute(text(
            "SELECT * FROM audit.fp004_append_identity("
            ":id,:type,:occurred,:principal,:principal_type,:action,:outcome,"
            ":reason,:request,:correlation,:resolution,:previous,:digest)"
        ), {
            "id": event.audit_event_id, "type": event.event_type.value,
            "occurred": event.occurred_at,
            "principal": event.principal.principal_id,
            "principal_type": event.principal.principal_type.value,
            "action": event.action, "outcome": event.outcome.value,
            "reason": event.reason_code, "request": event.request_id,
            "correlation": event.correlation_id, "resolution": "authenticated",
            "previous": previous, "digest": compute_digest(event),
        }).one()
        return int(result.accepted_sequence), result.accepted_previous_digest


def verify_bounded_history(identity_engine):
    from eaag_persistence.platform_history import verify_platform_history_with_executor

    with identity_engine.connect() as c:
        def execute(statement, parameters):
            return c.execute(statement, parameters)
        checkpoint = verify_platform_history_with_executor(execute)
        c.rollback()
        return checkpoint


def bounded_page(identity_engine, after, limit, upper):
    with identity_engine.connect() as c:
        rows = c.execute(text(
            "SELECT * FROM audit.fp005_platform_history_page(:after,:limit,:upper)"
        ), {"after": after, "limit": limit, "upper": upper}).mappings().all()
        c.rollback()
        return rows


def history_audit_snapshot(admin, verify_db, *, max_sequence=None):
    import hashlib
    import json

    event_filter = " WHERE sequence <= :max" if max_sequence is not None else ""
    outbox_filter = " WHERE e.sequence <= :max" if max_sequence is not None else ""
    params = {} if max_sequence is None else {"max": max_sequence}
    with admin.connect() as c:
        verify_db(c)
        events = [list(map(str, row)) for row in c.execute(text(
            "SELECT sequence,audit_event_id,schema_version,event_type,occurred_at,"
            "principal_id,principal_type,scope_type,organization_id,workspace_id,"
            "action,outcome,reason_code,request_id,correlation_id,classification,"
            "actor_resolution,resource_id,resource_kind,resource_revision,"
            "previous_digest,integrity_digest FROM audit.events"
            f"{event_filter} ORDER BY sequence"
        ), params).all()]
        outbox = [list(map(str, row)) for row in c.execute(text(
            "SELECT e.sequence,o.audit_event_id,o.delivery_state,o.attempts "
            "FROM audit.outbox o JOIN audit.events e "
            "ON e.audit_event_id=o.audit_event_id"
            f"{outbox_filter} ORDER BY e.sequence,o.audit_event_id"
        ), params).all()]
        c.rollback()
    return {
        "eventsCount": len(events),
        "maxSequence": max((int(row[0]) for row in events), default=0),
        "eventsSha256": hashlib.sha256(
            json.dumps(events, separators=(",", ":")).encode("utf-8")
        ).hexdigest(),
        "outboxCount": len(outbox),
        "outboxSha256": hashlib.sha256(
            json.dumps(outbox, separators=(",", ":")).encode("utf-8")
        ).hexdigest(),
    }
