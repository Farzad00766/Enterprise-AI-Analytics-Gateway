"""Source contract tests for organization backlog and isolated capacity coverage."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSIONS = ROOT / "infrastructure/database/migrations/versions"
CAPACITY_TEST = ROOT / "tests/final_lab/test_fp005_capacity.py"
HISTORICAL_TEST = ROOT / "tests/final_lab/test_fp005_historical_capacity.py"
POST_TEST = ROOT / "tests/final_lab/test_fp005_post_capacity.py"
SUPPORT = ROOT / "scripts/fp005_capacity_support.py"


def has_count_aggregate(body):
    """COUNT(...) token, not ROW_COUNT; comments and SQL string literals are inert."""
    code = re.sub(r"--[^\n]*|/\*.*?\*/|'(?:''|[^'])*'", " ", body, flags=re.DOTALL)
    return re.search(r"\bcount\s*\(", code, flags=re.IGNORECASE) is not None


def test_authoritative_capacity_boundaries_are_distinct():
    org_sql = (VERSIONS / "s06_001_audit.sql").read_text("utf-8")
    platform_sql = (VERSIONS / "fp004_001_platform_identity_audit.sql").read_text("utf-8")
    management_sql = (VERSIONS / "fp005_006_management_capability.sql").read_text("utf-8")
    assert "o.delivery_state<>'acked') >= 1024" in org_sql
    assert "audit capacity exhausted" in org_sql and "53000" in org_sql
    assert "count(*) FROM audit.events WHERE scope_type='platform')>=4096" in platform_sql
    assert "count(*) FROM audit.events WHERE scope_type='platform')>=4096" in management_sql
    assert "audit.recover" in org_sql
    assert "o.delivery_state='claimed' AND o.claim_expires_at<=clock_timestamp()" in org_sql
    recovery = org_sql.split("CREATE FUNCTION audit.recover", 1)[1].split("END $$", 1)[0]
    assert not has_count_aggregate(recovery)
    assert "GET DIAGNOSTICS affected=ROW_COUNT" in recovery
    assert "SET delivery_state='pending'" in recovery
    assert "delivery_state='claimed'" in recovery
    assert "delivery_state='acked'" not in recovery
    current = (VERSIONS / "fp005_008_platform_audit_capacity.sql").read_text("utf-8")
    assert ">=4096" not in current and ">4096" not in current


def test_count_inspection_positive_and_negative_controls():
    assert not has_count_aggregate("GET DIAGNOSTICS affected=ROW_COUNT;")
    assert not has_count_aggregate("-- COUNT(*)\nSELECT 'count(*)';")
    for sql in ("SELECT COUNT(*)", "SELECT count (id)", "SELECT Count\n(*)"):
        assert has_count_aggregate(sql)


def test_capacity_tests_are_isolated_explicit_and_use_authoritative_append():
    capacity_source = CAPACITY_TEST.read_text("utf-8")
    historical_source = HISTORICAL_TEST.read_text("utf-8")
    post_source = POST_TEST.read_text("utf-8")
    support_source = SUPPORT.read_text("utf-8")
    for source in (capacity_source, historical_source, post_source):
        assert "EAAG_FINAL_FP005_CAPACITY_RUN" in source
        assert "CAP19-CAPACITY-MIGRATION-001" in source
        assert 'PROFILE != "capacity-fp005-v1"' in source
        assert "INSERT INTO audit.events" not in source
        assert "INSERT INTO audit.outbox" not in source
        assert "TRUNCATE" not in source
        assert "raises(Exception)" not in source
    assert "INSERT INTO audit.events" not in support_source
    assert "INSERT INTO audit.outbox" not in support_source
    assert "DELETE FROM audit.events" not in support_source
    assert "audit.append_event" in capacity_source
    assert "audit.fp004_append_identity" in support_source
    assert "audit.fp005_append_management" not in support_source
    assert "test_CAP_19_organization_outbox_backpressure_and_recovery" in capacity_source
    assert "1024" in capacity_source and "1023" in capacity_source
    assert "test_H1_historical_fp005_007_platform_4096_exhaustion_characterization" in (
        historical_source
    )
    assert '["fp005_007"]' in historical_source or '"fp005_007"' in historical_source
    assert "53000" in historical_source
    assert "Completion.ROLLED_BACK" in historical_source
    assert "test_H2_H3_post_fp005_008_capacity_and_bounded_verification" in post_source
    assert "4099" in post_source and "4229" in post_source
    assert "verify_bounded_history" in post_source
    assert "fp005_platform_history_page" in post_source
    assert "23514" in post_source and "42501" in post_source
