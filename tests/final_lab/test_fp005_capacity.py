"""Owner-only organization backlog boundary tests on the isolated capacity target.

This module runs only with the explicit capacity token/profile. Organization
setup uses the authoritative append capability, never direct event insertion.
The authoritative SQL contract accepts up to 1024 undelivered rows and rejects
the next append (when existing non-acked count >=1024) with SQLSTATE 53000.
"""

import os
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from eaag_domain.audit import (
    ActorResolution,
    AuditEvent,
    EventType,
    Outcome,
    compute_digest,
)
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId, PrincipalReference, PrincipalType
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

CONFIRM = os.environ.get("EAAG_FINAL_FP005_CAPACITY_RUN")
PROFILE = os.environ.get("EAAG_ENG_LAB_PROFILE")
pytestmark = pytest.mark.skipif(
    CONFIRM != "CAP19-CAPACITY-MIGRATION-001" or PROFILE != "capacity-fp005-v1",
    reason="Explicit isolated capacity FP005 authorization required",
)

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in os.sys.path:
    os.sys.path.insert(0, str(ROOT / "scripts"))


def _lab():
    from fp005_development_lab import CONFIG, engine, verify_db

    return CONFIG, engine, verify_db


def _unique(prefix):
    return f"fp005cap-{prefix}-{uuid4().hex[:10]}"


def _event(org, event_id, action="identity.login", event_type=EventType.AUTHENTICATION):
    suffix = uuid4().hex[:10]
    principal = PrincipalReference(
        f"fp005cap-capacity-{suffix}", PrincipalType.HUMAN_USER,
    )
    event = AuditEvent(
        event_id, event_type, datetime.now(UTC),
        Scope("organization", OrganizationId(org)), action, Outcome.SUCCEEDED,
        "controlled-audit", f"fp005cap-req-{suffix}", f"fp005cap-corr-{suffix}",
        "internal", ActorResolution.AUTHENTICATED, principal=principal,
    )
    return event, compute_digest(event)


def _append_org_event(admin, verify_db, org, event_id,
                      action="identity.login", event_type=EventType.AUTHENTICATION):
    event, digest = _event(org, event_id, action=action, event_type=event_type)
    with admin.begin() as c:
        verify_db(c)
        c.execute(text("SELECT set_config('eaag.organization_id',:org,true)"),
                  {"org": org})
        previous = c.execute(text(
            "SELECT integrity_digest FROM audit.events WHERE organization_id=:org "
            "ORDER BY sequence DESC LIMIT 1"
        ), {"org": org}).scalar_one_or_none()
        row = c.execute(text(
            "SELECT * FROM audit.append_event("
            ":id,'v1alpha1',:event_type,:occurred,:principal,:principal_type,"
            "'organization',:org,NULL,:action,NULL,NULL,NULL,:outcome,:reason,"
            ":request,:correlation,NULL,NULL,'internal','[]'::jsonb,NULL,NULL,"
            ":resolution,:previous,:digest)"
        ), {
            "id": event.audit_event_id, "event_type": event.event_type.value,
            "occurred": event.occurred_at, "principal": event.principal.principal_id,
            "principal_type": event.principal.principal_type.value, "org": org,
            "action": event.action, "outcome": event.outcome.value,
            "reason": event.reason_code, "request": event.request_id,
            "correlation": event.correlation_id,
            "resolution": event.actor_resolution.value,
            "previous": previous, "digest": digest,
        }).one()
        return tuple(row), event, digest


def _org_counts(admin, verify_db, org):
    with admin.connect() as c:
        verify_db(c)
        value = tuple(c.execute(text(
            "SELECT (SELECT count(*) FROM audit.events WHERE organization_id=:org),"
            "(SELECT count(*) FROM audit.outbox o JOIN audit.events e USING(audit_event_id) "
            " WHERE e.organization_id=:org AND o.delivery_state<>'acked')"
        ), {"org": org}).one())
        c.rollback()
        return value


def _transition(admin, verify_db, org, event_id, claim, operation,
                reason=None, ttl=30):
    with admin.begin() as c:
        verify_db(c)
        c.execute(text("SELECT set_config('eaag.organization_id',:org,true)"),
                  {"org": org})
        return c.execute(text(
            "SELECT audit.transition(:org,:id,:claim,:operation,:reason,:ttl)"
        ), {
            "org": org, "id": event_id, "claim": claim, "operation": operation,
            "reason": reason, "ttl": ttl,
        }).scalar_one()


def _recover(admin, verify_db, org):
    with admin.begin() as c:
        verify_db(c)
        c.execute(text("SELECT set_config('eaag.organization_id',:org,true)"),
                  {"org": org})
        return int(c.execute(text("SELECT audit.recover(:org)"), {"org": org}).scalar_one())


def test_CAP_19_organization_outbox_backpressure_and_recovery():
    config, engine, verify_db = _lab()
    assert config["database"] == "eaag_fp005_capacity_controlled"
    admin = engine()
    try:
        org = _unique("capacity-org")
        ids = []
        lower = time.monotonic()
        for _ in range(1023):
            event_id = f"fp005cap-cap-{uuid4().hex[:16]}"
            _append_org_event(admin, verify_db, org, event_id)
            ids.append(event_id)
        assert _org_counts(admin, verify_db, org) == (1023, 1023)

        # Maximum accepted undelivered count is 1024.
        boundary_id = f"fp005cap-cap-{uuid4().hex[:16]}"
        _append_org_event(admin, verify_db, org, boundary_id)
        ids.append(boundary_id)
        assert _org_counts(admin, verify_db, org) == (1024, 1024)

        # The next append (would exceed 1024) is rejected atomically with 53000.
        rejected_id = f"fp005cap-cap-{uuid4().hex[:16]}"
        with pytest.raises(DBAPIError) as caught:
            _append_org_event(admin, verify_db, org, rejected_id)
        assert getattr(caught.value.orig, "sqlstate", None) == "53000"
        assert _org_counts(admin, verify_db, org) == (1024, 1024)
        with admin.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT count(*) FROM audit.events WHERE audit_event_id=:id"
            ), {"id": rejected_id}).scalar_one() == 0
            assert c.execute(text(
                "SELECT count(*) FROM audit.outbox WHERE audit_event_id=:id"
            ), {"id": rejected_id}).scalar_one() == 0
            c.rollback()

        # Idempotent replay returns the same sequence even at full capacity;
        # conflicting replay rejects with 23505 and changes nothing.
        replay, event, _digest = _append_org_event(admin, verify_db, org, ids[0])
        assert replay[0] > 0 and event.audit_event_id == ids[0]
        conflict = AuditEvent(
            ids[0], EventType.AUTHENTICATION, datetime.now(UTC),
            Scope("organization", OrganizationId(org)), "identity.login",
            Outcome.DENIED, "controlled-audit", "fp005cap-req-conflict",
            "fp005cap-corr-conflict", "internal", ActorResolution.AUTHENTICATED,
            principal=PrincipalReference("fp005cap-conflict", PrincipalType.HUMAN_USER),
        )
        with admin.connect() as c:
            verify_db(c)
            c.execute(text("SELECT set_config('eaag.organization_id',:org,true)"),
                      {"org": org})
            with pytest.raises(DBAPIError) as duplicate:
                c.execute(text(
                    "SELECT * FROM audit.append_event("
                    ":id,'v1alpha1','authentication',:occurred,:principal,"
                    "'human-user','organization',:org,NULL,'identity.login','succeeded',"
                    "'controlled-audit',:request,:correlation,"
                    "NULL,NULL,'internal','[]'::jsonb,NULL,NULL,'authenticated',:previous,:digest)"
                ), {
                    "id": ids[0], "occurred": conflict.occurred_at,
                    "principal": conflict.principal.principal_id, "org": org,
                    "request": conflict.request_id, "correlation": conflict.correlation_id,
                    "previous": replay[1], "digest": compute_digest(conflict),
                })
            assert getattr(duplicate.value.orig, "sqlstate", None) == "23505"
            c.rollback()

        # Expired claim recovery restores pending but does not release capacity.
        claim = _unique("claim")
        assert _transition(admin, verify_db, org, ids[-1], claim, "claim", ttl=1)
        time.sleep(1.2)
        assert _recover(admin, verify_db, org) >= 1
        assert _org_counts(admin, verify_db, org) == (1024, 1024)
        with admin.connect() as c:
            verify_db(c)
            state = c.execute(text(
                "SELECT delivery_state FROM audit.outbox WHERE audit_event_id=:id"
            ), {"id": ids[-1]}).scalar_one()
            assert state == "pending"
            c.rollback()

        # Quarantined obligation still consumes backlog and blocks at boundary.
        assert _transition(admin, verify_db, org, ids[-2], None, "quarantine",
                           reason="retry-limit-exceeded")
        assert _org_counts(admin, verify_db, org)[1] == 1024
        with pytest.raises(DBAPIError) as blocked:
            _append_org_event(admin, verify_db, org, f"fp005cap-cap-{uuid4().hex[:16]}")
        assert getattr(blocked.value.orig, "sqlstate", None) == "53000"

        # Authorized acknowledge releases exactly one backlog slot.
        ack_claim = _unique("ackclaim")
        assert _transition(admin, verify_db, org, ids[0], ack_claim, "claim")
        assert _transition(admin, verify_db, org, ids[0], ack_claim, "ack")
        assert _org_counts(admin, verify_db, org)[1] == 1023
        _append_org_event(admin, verify_db, org, f"fp005cap-cap-{uuid4().hex[:16]}")
        assert _org_counts(admin, verify_db, org)[1] == 1024
        assert time.monotonic() - lower < 300
    finally:
        admin.dispose()
