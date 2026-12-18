"""Historical fp005_007 platform 4096 exhaustion characterization only.

This module runs exclusively on the isolated capacity target while its ledger is
still fp005_007. It is not evidence for fp005_008 desired behavior and must not
run against the retained lab or after fp005_008 has been applied.
"""

import os
import time
from datetime import UTC, datetime
from pathlib import Path

import fp005_capacity_support as support
import pytest
from eaag_application.audit.operation_ports import Completion
from eaag_domain.governance import Scope
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

CONFIRM = os.environ.get("EAAG_FINAL_FP005_CAPACITY_RUN")
PROFILE = os.environ.get("EAAG_ENG_LAB_PROFILE")
pytestmark = pytest.mark.skipif(
    CONFIRM != "CAP19-CAPACITY-MIGRATION-001" or PROFILE != "capacity-fp005-v1",
    reason="Explicit isolated historical capacity characterization required",
)

ROOT = Path(__file__).resolve().parents[2]


def test_H1_historical_fp005_007_platform_4096_exhaustion_characterization():
    from fp005_development_lab import CONFIG

    assert CONFIG["database"] == "eaag_fp005_capacity_controlled"
    cap = support.capability_module()
    engines = support.profile_engines(cap)
    admin, identity = engines["admin"], engines["identity"]
    management, operator = engines["management"], engines["operator"]
    try:
        with admin.connect() as c:
            cap.verify_db(c)
            assert c.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all() == ["fp005_007"]
            assert c.execute(text(
                "SELECT to_regclass('audit.platform_chain_state') IS NULL"
            )).scalar_one() is True
            c.rollback()
        assert support.platform_counts(admin, cap.verify_db)[0] == 0
        lab_identity = support.prepare_lab_identity(cap, admin)
        lower = time.monotonic()
        previous = support.platform_head(admin, cap.verify_db)[1]
        for _ in range(4095):
            event = support.identity_event("historical")
            support.append_identity(identity, event, previous)
            previous = support.compute_digest(event)
        assert support.platform_counts(admin, cap.verify_db)[0] == 4095
        event_4096 = support.identity_event("historical")
        sequence_4096, accepted_previous = support.append_identity(
            identity, event_4096, previous,
        )
        assert accepted_previous == previous
        previous = support.compute_digest(event_4096)
        head_4096 = support.platform_head(admin, cap.verify_db)
        assert head_4096[0] == sequence_4096
        assert head_4096[1] == previous
        assert support.platform_counts(admin, cap.verify_db)[0] == 4096

        rejected = support.identity_event("historical")
        with pytest.raises(DBAPIError) as caught:
            support.append_identity(identity, rejected, previous)
        assert getattr(caught.value.orig, "sqlstate", None) == "53000"
        assert support.platform_counts(admin, cap.verify_db)[0] == 4096
        with admin.connect() as c:
            cap.verify_db(c)
            assert c.execute(text(
                "SELECT count(*) FROM audit.events WHERE audit_event_id=:id"
            ), {"id": rejected.audit_event_id}).scalar_one() == 0
            assert c.execute(text(
                "SELECT count(*) FROM audit.outbox WHERE audit_event_id=:id"
            ), {"id": rejected.audit_event_id}).scalar_one() == 0
            assert c.execute(text(
                "SELECT (SELECT count(*) FROM audit.events),"
                "(SELECT count(*) FROM audit.outbox),"
                "(SELECT coalesce(max(sequence),0) FROM audit.events)"
            )).one() == (4096, 4096, head_4096[0])
            c.rollback()

        case = support.make_case(cap, lab_identity, management, operator)
        try:
            org_id = support.unique("exhaust-org")
            workspace = support.unique("exhaust-ws")
            request = support.unique("exhaust-req")
            events = (
                support.unique("exhaust-e1"), support.unique("exhaust-e2"),
                support.unique("exhaust-e3"),
            )
            now = datetime.now(UTC)
            payload = cap.organization_payload(
                "organization.create", None, None, cap.POLICY, org_id, workspace,
                "Capacity Org", "UTC", "en", None, None, support.unique("r1"),
                support.unique("r2"), support.unique("a1"), support.unique("a2"),
                request, events[0], events[1], events[2],
            )
            binding = case.make_binding(
                operation="organization.create", scope=Scope("platform"),
                payload=payload,
            )
            case.issue(binding)
            correlation = binding.correlation_ref
            digests = (
                case.audit_event(
                    events[0], "organization.create", now, org_id,
                    "organization", "v1", request, correlation,
                ),
                case.audit_event(
                    events[1], "workspace.create", now, workspace,
                    "workspace", "v1", request, correlation,
                ),
                case.audit_event(
                    events[2], "organization.initial-administration", now,
                    cap.ACTOR_ID, "principal", None, request, correlation,
                ),
            )
            outcome = case.executor().run(lambda adapter: adapter.execute_organization_create(
                binding, org_id=org_id, workspace_id=workspace, name="Capacity Org",
                timezone="UTC", locale="en", retention=None, locality=None,
                role_org=support.unique("ro"), role_ws=support.unique("rw"),
                assignment_org=support.unique("ao"), assignment_ws=support.unique("aw"),
                now=now, request_id=request,
                event_create=events[0], event_workspace=events[1], event_admin=events[2],
                digest_create=digests[0], digest_workspace=digests[1],
                digest_admin=digests[2],
            ))
            assert not outcome.succeeded
            assert outcome.completion is Completion.ROLLED_BACK
            with admin.connect() as c:
                cap.verify_db(c)
                assert c.execute(text(
                    "SELECT count(*) FROM audit.events WHERE audit_event_id=ANY(:ids)"
                ), {"ids": list(events)}).scalar_one() == 0
                assert c.execute(text(
                    "SELECT count(*) FROM audit.outbox WHERE audit_event_id=ANY(:ids)"
                ), {"ids": list(events)}).scalar_one() == 0
                assert c.execute(text(
                    "SELECT count(*) FROM governance.fp005_management_approvals "
                    "WHERE approval_id=:id AND consumed=false"
                ), {"id": binding.approval_id}).scalar_one() == 1
                assert c.execute(text(
                    "SELECT count(*) FROM governance.fp005_management_intents "
                    "WHERE intent_id=:id AND consumed=false"
                ), {"id": binding.intent_id}).scalar_one() == 1
                assert c.execute(text(
                    "SELECT count(*) FROM organization.organizations "
                    "WHERE organization_id=:id"
                ), {"id": org_id}).scalar_one() == 0
                assert c.execute(text(
                    "SELECT (SELECT count(*) FROM audit.events),"
                    "(SELECT count(*) FROM audit.outbox),"
                    "(SELECT coalesce(max(sequence),0) FROM audit.events)"
                )).one() == (4096, 4096, head_4096[0])
                c.rollback()
        finally:
            case.cleanup()
        assert support.platform_counts(admin, cap.verify_db)[0] == 4096
        assert support.platform_head(admin, cap.verify_db) == head_4096
        assert time.monotonic() - lower < 720
    finally:
        support.dispose_engines(engines)
