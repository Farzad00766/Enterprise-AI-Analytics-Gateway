"""INT-01..16: canonical rows and actual writer methods, connection doubles only."""

import hashlib
import subprocess
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from eaag_domain.audit import (
    ActorResolution,
    AuditEvent,
    AuditResource,
    EventType,
    Outcome,
    chain_record,
)
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import PrincipalReference, PrincipalType
from eaag_persistence.fp004_identity import CanonicalIdentityTransaction, reconstruct_platform
from eaag_persistence.fp005_audit import FP005AuditParticipant, reconstruct_management_platform
from eaag_persistence.fp005_resources import BorrowedResourceTransaction
from sqlalchemy import Connection
from sqlalchemy.exc import SQLAlchemyError

NOW = datetime(2026, 12, 17, tzinfo=UTC)
ACTOR = PrincipalReference("actor-s06", PrincipalType.HUMAN_USER)
FP004_IDENTITY_PATH = "packages/persistence/src/eaag_persistence/fp004_identity.py"
# INT-15 proves the original FP004 source/failure, not the evolving HEAD.
# c6b2561 is the accepted FP004 baseline; c101786 is the accepted S06/H04 baseline.
HISTORICAL_FP004_COMMIT = "c6b2561f1adb30ed80b343beecd31d7f393eeef4"
ACCEPTED_S06_H04_COMMIT = "c101786f5d94965d12e6b38eb7df6d3cc876cd09"
HISTORICAL_FP004_DIGEST = "0900ef9241a39a564fb575f484f494871d787325265f500732b3a409361abce4"
ACCEPTED_S06_H04_DIGEST = "b0441e68e62192b6b639ea6d3e513f9bbc21df510fd8f898a31a352a14ff3df8"


def event(kind, suffix="one"):
    management = kind == "management"
    return AuditEvent(
        "event-" + suffix,
        EventType.ORGANIZATION_CHANGE if management else EventType.AUTHENTICATION,
        NOW, Scope("platform"), "organization.create" if management else "identity.login",
        Outcome.SUCCEEDED, "controlled-management" if management else "controlled-identity",
        "request-s06", "correlation-s06", "internal", ActorResolution.AUTHENTICATED,
        principal=ACTOR, resource=AuditResource("org-s06", "organization") if management else None,
    )


def row(item, sequence, previous):
    record = chain_record(item, sequence, previous)
    result = {
        "audit_event_id": item.audit_event_id, "schema_version": item.schema_version,
        "event_type": item.event_type.value, "occurred_at": item.occurred_at,
        "scope_type": item.scope.kind, "organization_id": None, "workspace_id": None,
        "principal_id": item.principal.principal_id if item.principal else None,
        "principal_type": item.principal.principal_type.value if item.principal else None,
        "action": item.action, "outcome": item.outcome.value, "reason_code": item.reason_code,
        "request_id": item.request_id, "correlation_id": item.correlation_id,
        "classification": item.classification, "actor_resolution": item.actor_resolution.value,
        "resource_id": item.resource.resource_id if item.resource else None,
        "resource_kind": item.resource.kind if item.resource else None,
        "resource_revision": item.resource.revision if item.resource else None,
        "changed_field_names": [], "sequence": sequence, "previous_digest": previous,
        "integrity_digest": record.integrity_digest,
    }
    for key in (
        "execution_id", "policy_decision_id", "attempt_id", "destination_id",
        "initiating_principal_id", "initiating_principal_type",
        "executing_principal_id", "executing_principal_type",
    ):
        result[key] = None
    return result


def history(kinds):
    rows = []
    for index, kind in enumerate(kinds, 1):
        previous = rows[-1]["integrity_digest"] if rows else None
        rows.append(row(event(kind, str(index)), index, previous))
    return rows


class _Result:
    def __init__(self, *, one=None, all_rows=None):
        self._one = one
        self._all = [] if all_rows is None else all_rows

    def mappings(self):
        return self

    def all(self):
        return self._all

    def one(self):
        return self._one


def _platform_router(rows, *, append_error=None):
    sequence = rows[-1]["sequence"] if rows else None
    digest = rows[-1]["integrity_digest"] if rows else None

    def execute(statement, parameters=None):
        sql = str(statement)
        if "fp005_platform_chain_lock" in sql:
            return _Result(one={"head_sequence": sequence, "head_digest": digest})
        if "fp005_platform_history_bound" in sql:
            return _Result(one={
                "upper_sequence": sequence or 0, "upper_digest": digest,
            })
        if "fp005_platform_history_page" in sql:
            after = parameters["after"]
            limit = parameters["limit"]
            upper = parameters["upper"]
            page = [
                dict(item) for item in rows
                if item["sequence"] > after and item["sequence"] <= upper
            ][:limit]
            return _Result(all_rows=page)
        if "fp005_append_management" in sql or "fp004_append_identity" in sql:
            if append_error is not None:
                raise append_error
            return _Result(one=SimpleNamespace(
                accepted_sequence=(sequence or 0) + 1,
                accepted_previous_digest=digest,
            ))
        raise AssertionError("Unexpected SQL in platform router: " + sql)
    return execute


def identity_transaction(rows, *, append_error=None):
    owner = SimpleNamespace(
        engine=Mock(), audit_available=True, audit_contract="fp005-bounded",
    )
    transaction = CanonicalIdentityTransaction(owner)
    connection = Mock(spec=Connection)
    connection.in_transaction.return_value = True
    transaction.connection = connection
    connection.execute.side_effect = _platform_router(rows, append_error=append_error)
    return transaction, connection, owner


@pytest.mark.parametrize("kinds", [
    ["identity"], ["management"], ["identity", "management", "identity"],
    ["management", "identity", "management"],
], ids=["INT-01", "INT-02", "INT-03", "INT-04"])
def test_complete_valid_histories(kinds):
    rows = history(kinds)
    before = [dict(item) for item in rows]
    assert reconstruct_platform is reconstruct_management_platform
    result = reconstruct_platform(rows)
    assert [r.event.audit_event_id for r in result] == [r["audit_event_id"] for r in rows]
    assert rows == before  # No rewrite, filtering or normalization.


def test_INT_05_identity_actual_append_after_management():
    rows = history(["management"])
    transaction, connection, owner = identity_transaction(rows)
    assert transaction.stage_audit(event("identity", "next"))
    assert connection.execute.call_count == 4
    assert connection.execute.call_args.args[1]["previous"] == rows[-1]["integrity_digest"]
    connection.begin.assert_not_called()
    connection.commit.assert_not_called()
    connection.rollback.assert_not_called()
    owner.engine.connect.assert_not_called()


def test_INT_06_management_actual_append_after_identity():
    rows = history(["identity"])
    transaction, connection, owner = identity_transaction(rows)
    borrowed = BorrowedResourceTransaction(connection, lambda: None, Mock())
    participant = FP005AuditParticipant(
        borrowed, Scope("platform"), ACTOR, "correlation-s06", frozenset({"org-s06"}),
        SimpleNamespace(now=lambda: NOW),
    )
    result = participant.append(event("management", "next"))
    assert result.previous_digest == rows[-1]["integrity_digest"] and result.sequence == 2
    assert connection.execute.call_count == 4
    assert connection.execute.call_args.args[1]["previous"] == rows[-1]["integrity_digest"]
    assert transaction.finished is False
    connection.commit.assert_not_called()
    connection.rollback.assert_not_called()
    connection.begin.assert_not_called()
    owner.engine.connect.assert_not_called()


@pytest.mark.parametrize("mutation", [
    {"integrity_digest": "0" * 64}, {"previous_digest": "1" * 64},
    {"resource_kind": "principal"}, {"event_type": "unknown-event"},
    {"principal_type": "unknown-actor"}, {"scope_type": "organization"},
    {"organization_id": "foreign-org"}, {"resource_id": None},
    {"sequence": 0}, {"schema_version": "unknown"},
], ids=["INT-07", "INT-08", "INT-11", "INT-12", "INT-13-actor",
        "INT-13-scope", "INT-13-tenant", "missing-resource", "sequence", "schema"])
def test_invalid_history_rejected(mutation):
    rows = history(["management"])
    rows[0].update(mutation)
    with pytest.raises((DependencyUnavailable, AuthorizationDenied, InvalidValue, ValueError)):
        reconstruct_platform(rows)


@pytest.mark.parametrize("item", [
    replace(event("identity"), resource=AuditResource("org-s06", "organization")),
    replace(event("management"), resource=None),
], ids=["INT-09", "INT-10"])
def test_identity_write_permission_not_expanded(item):
    transaction, connection, _ = identity_transaction([])
    with pytest.raises(AuthorizationDenied):
        transaction.stage_audit(item)
    connection.execute.assert_not_called()


def test_INT_14_missing_middle_breaks_link_but_suffix_detection_not_claimed():
    rows = history(["identity", "management", "identity"])
    with pytest.raises(DependencyUnavailable):
        reconstruct_platform([rows[0], rows[2]])
    assert len(reconstruct_platform(rows[:2])) == 2  # No trusted head anchor.


def test_INT_15_historical_fp004_digest_and_original_failure():
    # Historical replay is bound to the immutable accepted FP004 commit, never
    # to the moving HEAD (S06/H04 later authorized fp004_identity changes).
    source = subprocess.check_output([
        "git", "show", f"{HISTORICAL_FP004_COMMIT}:{FP004_IDENTITY_PATH}",
    ])
    assert hashlib.sha256(source).hexdigest() == HISTORICAL_FP004_DIGEST
    # Preserve verification of the accepted S06/H04 baseline and ensure the
    # current worktree still has that authorized source rather than a revert.
    accepted_source = subprocess.check_output([
        "git", "show", f"{ACCEPTED_S06_H04_COMMIT}:{FP004_IDENTITY_PATH}",
    ])
    assert hashlib.sha256(accepted_source).hexdigest() == ACCEPTED_S06_H04_DIGEST
    worktree_source = (Path(__file__).resolve().parents[2] / FP004_IDENTITY_PATH).read_bytes()
    assert hashlib.sha256(worktree_source).hexdigest() == ACCEPTED_S06_H04_DIGEST
    namespace = {"__name__": "verified_historical_identity"}
    exec(compile(source, "verified-historical-fp004-identity", "exec"), namespace)
    rows = history(["identity"])
    assert namespace["reconstruct_platform"](rows) == reconstruct_platform(rows)
    old = namespace["CanonicalIdentityTransaction"](
        SimpleNamespace(engine=Mock(), audit_available=True),
    )
    returned = Mock()
    returned.mappings.return_value.all.return_value = history(["management"])
    old.connection = Mock(spec=Connection)
    old.connection.in_transaction.return_value = True
    old.connection.execute.return_value = returned
    with pytest.raises(DependencyUnavailable, match="integrity unavailable"):
        old.stage_audit(event("identity", "next"))
    assert old.connection.execute.call_count == 1  # Append never reached.


def test_INT_16_mandatory_mixed_append_failure_is_not_success():
    transaction, connection, _ = identity_transaction(
        history(["management"]), append_error=SQLAlchemyError("synthetic transport"),
    )
    with pytest.raises(DependencyUnavailable):
        transaction.stage_audit(event("identity", "next"))
    assert transaction.finished
    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()


@pytest.mark.parametrize("kind", ["sequence", "event-id", "order"])
def test_duplicate_or_reordered_chain_rejected(kind):
    rows = history(["identity", "management", "identity"])
    if kind == "sequence":
        rows[1]["sequence"] = 1
    elif kind == "event-id":
        duplicate = row(event("identity", "1"), 3, rows[1]["integrity_digest"])
        rows[2] = duplicate
    else:
        rows = list(reversed(rows))
    with pytest.raises(DependencyUnavailable):
        reconstruct_platform(rows)


@pytest.mark.parametrize("writer", ["identity", "management"])
def test_actual_writers_fail_closed_on_invalid_mixed_history(writer):
    rows = history(["identity", "management"])
    rows[1]["integrity_digest"] = "0" * 64
    transaction, connection, _ = identity_transaction(rows)
    if writer == "identity":
        with pytest.raises(DependencyUnavailable):
            transaction.stage_audit(event("identity", "next"))
    else:
        poison = Mock()
        borrowed = BorrowedResourceTransaction(connection, lambda: None, poison)
        participant = FP005AuditParticipant(
            borrowed, Scope("platform"), ACTOR, "correlation-s06", frozenset({"org-s06"}),
            SimpleNamespace(now=lambda: NOW),
        )
        with pytest.raises(DependencyUnavailable):
            participant.append(event("management", "next"))
        poison.assert_called_once()
    assert connection.execute.call_count >= 1
    connection.commit.assert_not_called()


@pytest.mark.parametrize("item", [
    replace(event("management"), resource=None),
    replace(event("management"), event_type=EventType.MEMBERSHIP_CHANGE),
    replace(event("identity"), resource=AuditResource("org-s06", "organization")),
    replace(
        event("management"),
        principal=PrincipalReference("actor-s06", PrincipalType.SERVICE_ACCOUNT),
    ),
])
def test_invalid_semantics_rejected_even_with_matching_digest(item):
    with pytest.raises((DependencyUnavailable, AuthorizationDenied)):
        reconstruct_platform([row(item, 1, None)])


def test_management_writer_correlation_binding_remains_enforced():
    _, connection, _ = identity_transaction([])
    borrowed = BorrowedResourceTransaction(connection, lambda: None, Mock())
    participant = FP005AuditParticipant(
        borrowed, Scope("platform"), ACTOR, "other-correlation", frozenset({"org-s06"}),
        SimpleNamespace(now=lambda: NOW),
    )
    with pytest.raises(AuthorizationDenied):
        participant.append(event("management"))
    connection.execute.assert_not_called()
