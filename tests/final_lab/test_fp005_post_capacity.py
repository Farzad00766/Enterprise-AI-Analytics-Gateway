"""Post-fp005_008 capacity acceptance on the isolated capacity target.

Verifies preservation across the historical 4096 boundary, bounded pagination,
incremental chain verification, authoritative chain state, actual Identity and
Management operations beyond 4096 events, and fail-closed integrity handling.
"""

import os
import time
from pathlib import Path

import fp005_capacity_support as support
import pytest
from eaag_domain.audit import compute_digest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

CONFIRM = os.environ.get("EAAG_FINAL_FP005_CAPACITY_RUN")
PROFILE = os.environ.get("EAAG_ENG_LAB_PROFILE")
pytestmark = pytest.mark.skipif(
    CONFIRM != "CAP19-CAPACITY-MIGRATION-001" or PROFILE != "capacity-fp005-v1",
    reason="Explicit isolated post-migration capacity validation required",
)

ROOT = Path(__file__).resolve().parents[2]


def test_H2_H3_post_fp005_008_capacity_and_bounded_verification():
    from fp005_development_lab import CONFIG

    assert CONFIG["database"] == "eaag_fp005_capacity_controlled"
    cap = support.capability_module()
    engines = support.profile_engines(cap)
    admin, identity = engines["admin"], engines["identity"]
    management, operator = engines["management"], engines["operator"]
    try:
        lower = time.monotonic()
        with admin.connect() as c:
            cap.verify_db(c)
            assert c.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all() == ["fp005_008"]
            assert c.execute(text(
                "SELECT s.head_sequence IS NOT DISTINCT FROM e.sequence "
                "AND s.head_digest IS NOT DISTINCT FROM e.integrity_digest "
                "FROM audit.platform_chain_state s LEFT JOIN LATERAL ("
                "SELECT e1.sequence,e1.integrity_digest FROM audit.events e1 "
                "WHERE e1.scope_type='platform' AND e1.organization_id IS NULL "
                "ORDER BY e1.sequence DESC LIMIT 1) e ON true WHERE s.singleton"
            )).scalar_one() is True
            assert c.execute(text(
                "SELECT has_function_privilege('eaag_s03_identity',"
                "'audit.fp004_platform_history()','EXECUTE')"
            )).scalar_one() is False
            c.rollback()
        assert support.platform_counts(admin, cap.verify_db) == (4096, 0)
        head_before = support.platform_head(admin, cap.verify_db)
        with identity.connect() as c:
            with pytest.raises(DBAPIError) as old_api:
                c.execute(text("SELECT * FROM audit.fp004_platform_history()"))
            assert getattr(old_api.value.orig, "sqlstate", None) == "42501"
            c.rollback()
            bound = c.execute(text(
                "SELECT upper_sequence,upper_digest FROM audit.fp005_platform_history_bound()"
            )).mappings().one()
            assert int(bound["upper_sequence"]) == head_before[0]
            assert bound["upper_digest"] == head_before[1]
            first = c.execute(text(
                "SELECT * FROM audit.fp005_platform_history_page(0,64,:upper)"
            ), {"upper": head_before[0]}).mappings().all()
            assert len(first) == 64
            assert first[0]["page_upper"] == head_before[0]
            assert first[0]["page_has_more"] is True
            assert all(
                first[index]["sequence"] < first[index + 1]["sequence"]
                for index in range(len(first) - 1)
            )
            with pytest.raises(DBAPIError) as page_bound:
                c.execute(text(
                    "SELECT * FROM audit.fp005_platform_history_page(0,65,:upper)"
                ), {"upper": head_before[0]})
            assert getattr(page_bound.value.orig, "sqlstate", None) == "23514"
            c.rollback()
            with pytest.raises(DBAPIError) as cursor_bound:
                c.execute(text(
                    "SELECT * FROM audit.fp005_platform_history_page(:after,1,:upper)"
                ), {"after": head_before[0] + 1, "upper": head_before[0]})
            assert getattr(cursor_bound.value.orig, "sqlstate", None) == "23514"
            c.rollback()
            empty_tail = c.execute(text(
                "SELECT * FROM audit.fp005_platform_history_page("
                ":upper,64,:upper)"
            ), {"upper": head_before[0]}).mappings().all()
            assert empty_tail == []
            c.rollback()
        with identity.connect().execution_options(
            isolation_level="SERIALIZABLE",
        ) as c:
            with pytest.raises(DBAPIError) as isolation:
                c.execute(text("SELECT * FROM audit.fp005_platform_history_bound()"))
            assert getattr(isolation.value.orig, "sqlstate", None) == "42501"
            c.rollback()
        with management.connect() as c:
            with pytest.raises(DBAPIError) as management_read:
                c.execute(text("SELECT * FROM audit.fp005_platform_history_bound()"))
            assert getattr(management_read.value.orig, "sqlstate", None) == "42501"
            c.rollback()

        checkpoint = support.verify_bounded_history(identity)
        assert checkpoint.complete is True
        assert checkpoint.event_count == 4096
        assert checkpoint.last_sequence == head_before[0]
        assert checkpoint.last_digest == head_before[1]

        with admin.connect() as c:
            cap.verify_db(c)
            target = c.execute(text(
                "SELECT sequence,audit_event_id FROM audit.events "
                "WHERE scope_type='platform' AND organization_id IS NULL "
                "ORDER BY sequence DESC LIMIT 1"
            )).one()
            c.rollback()
            transaction = c.begin()
            try:
                c.execute(text(
                    "DELETE FROM audit.outbox WHERE audit_event_id=:id"
                ), {"id": target[1]})
                c.execute(text("SET LOCAL SESSION AUTHORIZATION eaag_s03_identity"))
                with pytest.raises(DBAPIError) as outbox_fault:
                    c.execute(text(
                        "SELECT * FROM audit.fp005_platform_history_page("
                        ":after,64,:upper)"
                    ), {
                        "after": int(target[0]) - 1, "upper": int(target[0]),
                    }).all()
                assert getattr(outbox_fault.value.orig, "sqlstate", None) == "23514"
            finally:
                transaction.rollback()

        lab_identity = support.prepare_lab_identity(cap, admin)
        case = support.make_case(cap, lab_identity, management, operator)
        try:
            created = case.create_org("Post Capacity Organization")
            assert created["org"]
            counts_after_create = support.platform_counts(admin, cap.verify_db)[0]
            assert counts_after_create == 4099
            head_after_create = support.platform_head(admin, cap.verify_db)
            checkpoint = support.verify_bounded_history(identity)
            assert checkpoint.event_count == 4099
            assert checkpoint.last_sequence == head_after_create[0]
            assert checkpoint.last_digest == head_after_create[1]
            with admin.connect() as c:
                cap.verify_db(c)
                assert c.execute(text(
                    "SELECT consumed FROM governance.fp005_management_approvals "
                    "WHERE approval_id=:id"
                ), {"id": created["binding"].approval_id}).scalar_one() is True
                assert c.execute(text(
                    "SELECT count(*) FROM audit.outbox WHERE audit_event_id=ANY(:ids) "
                    "AND delivery_state='pending' AND attempts=0"
                ), {"ids": list(created["events"])}).scalar_one() == 3
                c.rollback()
        finally:
            case.cleanup()

        previous = support.platform_head(admin, cap.verify_db)[1]
        for _ in range(130):
            event = support.identity_event("post4096")
            support.append_identity(identity, event, previous)
            previous = compute_digest(event)
        head_final = support.platform_head(admin, cap.verify_db)
        assert support.platform_counts(admin, cap.verify_db) == (4229, 0)
        checkpoint = support.verify_bounded_history(identity)
        assert checkpoint.event_count == 4229
        assert checkpoint.last_sequence == head_final[0]
        assert checkpoint.last_digest == head_final[1]
        with identity.connect() as c:
            bound = c.execute(text(
                "SELECT upper_sequence,upper_digest FROM audit.fp005_platform_history_bound()"
            )).mappings().one()
            assert int(bound["upper_sequence"]) == head_final[0]
            assert bound["upper_digest"] == head_final[1]
            pages = 0
            after = 0
            while after < head_final[0]:
                rows = c.execute(text(
                    "SELECT * FROM audit.fp005_platform_history_page("
                    ":after,64,:upper)"
                ), {"after": after, "upper": head_final[0]}).mappings().all()
                assert len(rows) <= 64
                if not rows:
                    break
                pages += 1
                after = rows[-1]["sequence"]
            assert pages >= 66
            c.rollback()
        assert time.monotonic() - lower < 720
    finally:
        support.dispose_engines(engines)
