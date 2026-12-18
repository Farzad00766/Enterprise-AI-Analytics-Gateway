"""H04 source-level contracts for scalable platform Audit capacity (no DB runs)."""

import ast
import hashlib
from datetime import UTC, datetime
from pathlib import Path

import pytest
from eaag_domain.audit import (
    ActorResolution,
    AuditEvent,
    EventType,
    Outcome,
    chain_record,
)
from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
    InvalidValue,
)
from eaag_domain.governance import Scope
from eaag_domain.values import PrincipalReference, PrincipalType
from eaag_persistence.fp004_identity import CanonicalIdentityStore
from eaag_persistence.fp005_identity import FP005CanonicalIdentityStore
from eaag_persistence.fp005_target import REVISION, FP005TargetVerifier
from eaag_persistence.platform_audit import reconstruct_platform_history
from eaag_persistence.platform_history import (
    PlatformHistoryBoundary,
    PlatformHistoryError,
    verify_platform_history,
)

ROOT = Path(__file__).resolve().parents[2]
VERSIONS = ROOT / "infrastructure/database/migrations/versions"
SQL_008 = VERSIONS / "fp005_008_platform_audit_capacity.sql"
WRAPPER_008 = VERSIONS / "fp005_008_platform_audit_capacity.py"
ACTOR = PrincipalReference("actor-h04", PrincipalType.HUMAN_USER)
NOW = datetime(2026, 12, 17, tzinfo=UTC)


def _event(index):
    return AuditEvent(
        f"h04-event-{index}", EventType.AUTHENTICATION, NOW, Scope("platform"),
        "identity.login", Outcome.SUCCEEDED, "controlled-identity",
        f"h04-req-{index}", f"h04-corr-{index}", "internal",
        ActorResolution.AUTHENTICATED, principal=ACTOR,
    )


def _row(event, sequence, previous):
    record = chain_record(event, sequence, previous)
    value = {
        "audit_event_id": event.audit_event_id, "schema_version": event.schema_version,
        "event_type": event.event_type.value, "occurred_at": event.occurred_at,
        "scope_type": "platform", "organization_id": None, "workspace_id": None,
        "principal_id": event.principal.principal_id,
        "principal_type": event.principal.principal_type.value,
        "action": event.action, "outcome": event.outcome.value,
        "reason_code": event.reason_code, "request_id": event.request_id,
        "correlation_id": event.correlation_id, "classification": event.classification,
        "actor_resolution": event.actor_resolution.value,
        "resource_id": None, "resource_kind": None, "resource_revision": None,
        "changed_field_names": [], "sequence": sequence, "previous_digest": previous,
        "integrity_digest": record.integrity_digest,
    }
    for key in (
        "execution_id", "policy_decision_id", "attempt_id", "destination_id",
        "initiating_principal_id", "initiating_principal_type",
        "executing_principal_id", "executing_principal_type",
    ):
        value[key] = None
    return value


def _history(sequences):
    rows, previous = [], None
    for index, sequence in enumerate(sequences):
        event = _event(index)
        row = _row(event, sequence, previous)
        rows.append(row)
        previous = row["integrity_digest"]
    return rows


def _fetch(rows):
    def page(after, limit, upper):
        return [
            dict(row) for row in rows
            if after < row["sequence"] <= upper
        ][:limit]
    return page


def _verify(rows, page_size=2, *, boundary_digest=None, sequences=None):
    sequences = sequences or [row["sequence"] for row in rows]
    upper = max(sequences) if sequences else 0
    digest = boundary_digest
    if digest is None and rows:
        digest = rows[-1]["integrity_digest"]
    return verify_platform_history(
        lambda: PlatformHistoryBoundary(upper, digest),
        _fetch(rows),
        page_size=page_size,
    )


def test_incremental_verification_empty_first_and_multiple_pages():
    empty = _verify([], sequences=[])
    assert empty.complete is True and empty.event_count == 0 and empty.last_digest is None
    first = _history([1])
    assert _verify(first, page_size=1).last_digest == first[0]["integrity_digest"]
    sequences = [1, 4, 7, 9, 12, 15, 20, 25]
    rows = _history(sequences)
    checkpoint = _verify(rows, page_size=2)
    assert checkpoint.event_count == 8
    assert checkpoint.last_sequence == 25
    assert checkpoint.last_digest == rows[-1]["integrity_digest"]
    exact = _verify(rows[:4], page_size=4)
    assert exact.event_count == 4


@pytest.mark.parametrize("tamper", [
    "digest", "previous", "sequence", "duplicate", "empty_page", "boundary_digest",
])
def test_incremental_verification_negative_controls(tamper):
    sequences = [1, 4, 7, 9, 12]
    rows = _history(sequences)
    boundary_digest = rows[-1]["integrity_digest"]
    if tamper == "digest":
        rows[2]["integrity_digest"] = "0" * 64
    elif tamper == "previous":
        rows[2]["previous_digest"] = "0" * 64
    elif tamper == "sequence":
        rows[2]["sequence"] = 4
    elif tamper == "duplicate":
        rows[2]["audit_event_id"] = rows[0]["audit_event_id"]
    elif tamper == "boundary_digest":
        boundary_digest = "f" * 64
    if tamper == "empty_page":
        with pytest.raises(PlatformHistoryError):
            verify_platform_history(
                lambda: PlatformHistoryBoundary(12, rows[-1]["integrity_digest"]),
                lambda after, limit, upper: [] if after else rows[:2],
            )
        return
    with pytest.raises(PlatformHistoryError):
        _verify(rows, boundary_digest=boundary_digest)


def test_boundary_out_of_range_and_invalid_arguments_fail_closed():
    rows = _history([1, 3, 5])
    beyond = [dict(row) for row in rows]
    beyond[-1]["sequence"] = 6
    with pytest.raises(PlatformHistoryError):
        verify_platform_history(
            lambda: PlatformHistoryBoundary(5, rows[-1]["integrity_digest"]),
            lambda after, limit, upper: beyond if after == 0 else [],
        )
    with pytest.raises(InvalidValue):
        verify_platform_history(
            lambda: PlatformHistoryBoundary(5, "0" * 64), _fetch(rows),
            page_size=65,
        )
    with pytest.raises(InvalidValue):
        PlatformHistoryBoundary(-1, None)
    with pytest.raises(InvalidValue):
        PlatformHistoryBoundary(2, None)
    with pytest.raises(InvalidValue):
        PlatformHistoryBoundary(0, "0" * 64)


def test_page_continuation_preserves_genesis_and_sequence_link():
    rows = _history([2, 8, 13, 21])
    first = reconstruct_platform_history(rows[:2])
    second = reconstruct_platform_history(
        rows[2:], previous_digest=first[-1].integrity_digest,
        after_sequence=first[-1].sequence,
    )
    assert second[-1].sequence == 21
    with pytest.raises((InvalidValue, DependencyUnavailable)):
        reconstruct_platform_history(
            rows[:2], previous_digest="a" * 64, after_sequence=0,
        )
    with pytest.raises((InvalidValue, DependencyUnavailable)):
        reconstruct_platform_history(rows[1:2], previous_digest=None, after_sequence=2)


def test_fp005_008_migration_wrapper_and_sql_invariants():
    sql = SQL_008.read_text("utf-8")
    wrapper = WRAPPER_008.read_text("utf-8")
    tree = ast.parse(wrapper)
    values = {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in tree.body if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
    }
    assert values["revision"] == "fp005_008"
    assert values["down_revision"] == "fp005_007"
    assert values["branch_labels"] is None and values["depends_on"] is None
    assert values["SQL_SHA256"] == hashlib.sha256(SQL_008.read_bytes()).hexdigest()
    assert "fp005_target_profile" in wrapper
    assert "retained-fp005-v1" in wrapper and "final-fp005-v1" in wrapper
    assert "system_identifier" in wrapper and "7720300443366457382" in wrapper
    assert "Forward recovery only" in wrapper
    assert "audit.platform_chain_state" in sql
    assert "FORCE ROW LEVEL SECURITY" in sql
    assert "fp005_platform_chain_lock" in sql
    assert "FOR UPDATE" in sql
    assert "fp005_platform_chain_advance" in sql
    assert "fp005_platform_history_bound" in sql
    assert "fp005_platform_history_page" in sql
    assert "p_limit NOT BETWEEN 1 AND 64" in sql
    assert "count(*) FROM audit.events WHERE scope_type='platform')>=4096" not in sql
    assert ">4096" not in sql and ">=4096" not in sql
    assert "bounded platform audit history required" in sql
    assert "REVOKE ALL ON FUNCTION audit.fp004_platform_history()" in sql
    assert "DELETE FROM audit.events" not in sql and "TRUNCATE" not in sql
    assert "UPDATE audit.events" not in sql
    assert "fp005_009" not in sql


def test_identity_profiles_are_explicit_and_reject_contract_mismatch():
    assert REVISION == "fp005_008"
    with pytest.raises(AuthorizationDenied):
        CanonicalIdentityStore(
            object(), port=55487, target="fp005",
            verifier=FP005TargetVerifier(55486), audit_contract="fp004-legacy",
        )
    assert FP005CanonicalIdentityStore.__name__ == "FP005CanonicalIdentityStore"
    with pytest.raises(InvalidValue):
        FP005TargetVerifier(55484)
    assert FP005TargetVerifier(55485).database == "eaag_fp005_controlled"
    assert FP005TargetVerifier(55488).database == "eaag_fp005_capacity_controlled"
    assert "fp005-bounded" in (
        ROOT / "packages/persistence/src/eaag_persistence/fp004_identity.py"
    ).read_text("utf-8")


def test_verified_adapters_pin_historical_bytes_and_reject_unauthorized_calls():
    import fp004_migration_adapter as fp004_adapter
    import fp005_migration_adapter as fp005_adapter

    assert len(fp005_adapter.verify_historical_sources(ROOT)) == 9
    assert len(fp004_adapter.verify_historical_sources(ROOT)) == 4
    with pytest.raises(fp005_adapter.AdapterError, match="AUTHORIZATION"):
        fp005_adapter.apply_chain(
            None, profile_name="final-fp005-v1", config={}, attestation={},
            expected_cluster_id="1", authorization_token="bad",
        )
    with pytest.raises(fp005_adapter.AdapterError, match="RETAINED_CLUSTER_FORBIDDEN"):
        fp005_adapter.apply_chain(
            None, profile_name="final-fp005-v1",
            config={"productionAllowed": False},
            attestation={}, expected_cluster_id=fp005_adapter.RETAINED_CLUSTER,
            authorization_token=fp005_adapter.AUTHORIZATION_TOKEN,
        )
    with pytest.raises(fp004_adapter.FP004AdapterError, match="AUTHORIZATION"):
        fp004_adapter.apply_fp004_branch(
            None, profile_name="fp004-final-v1", config={}, attestation={},
            expected_cluster_id="1", authorization_token="bad",
        )


def test_decisions_and_h04_documentation_exist():
    decisions = (ROOT / "docs/13-development/fp-005-s06-audit-decisions.md").read_text(
        "utf-8",
    )
    for number in range(58, 66):
        assert f"S06-AD-{number:03d}" in decisions
    for number in range(1, 58):
        assert f"S06-AD-{number:03d}" in decisions
    for relative in (
        "docs/13-development/fp-005-s06-platform-audit-capacity-architecture.md",
        "docs/13-development/fp-005-s06-independent-final-lab-plan.md",
        "docs/13-development/fp-005-s06-cap-validation-matrix.md",
        "docs/13-development/fp-005-s06-aud-cap-matrix.md",
        "docs/13-development/fp-005-s06-migration-adapter-equivalence.md",
    ):
        assert (ROOT / relative).is_file()
