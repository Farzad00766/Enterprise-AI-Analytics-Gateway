"""Canonical S05 SQL participants on mocks only; never a PostgreSQL connection."""

import hashlib
import importlib.util
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from eaag_application.audit.operation_ports import Completion
from eaag_application.coordination.initial_administration import InitialAdministration
from eaag_application.organizations.ports import OrganizationScope
from eaag_domain.audit import (
    ActorResolution,
    AuditEvent,
    AuditResource,
    EventType,
    Outcome,
    chain_record,
)
from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
    InvalidValue,
    InvariantViolation,
)
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId, PrincipalReference, PrincipalType, WorkspaceId
from eaag_persistence.diagnostics import capture_test_failures, record_test_failure
from eaag_persistence.fp005_audit import FP005AuditParticipant, reconstruct_management_platform
from eaag_persistence.fp005_audit_roots import (
    CanonicalAuditBinding,
    FP005AuditOnlyRoot,
    FP005BusinessAuditRoot,
    FP005SequentialAuditRoots,
)
from eaag_persistence.fp005_initial_audit import FP005InitialCanonicalAudit
from eaag_persistence.fp005_resources import BorrowedResourceTransaction
from eaag_persistence.fp005_target import FP005TargetVerifier
from eaag_persistence.fp005_unit_of_work import FP005ResourceUnitOfWork
from sqlalchemy import Connection, RootTransaction
from sqlalchemy.engine import URL

NOW = datetime(2026, 12, 17, tzinfo=UTC)
ORG = OrganizationId("org-s05")
ACTOR = PrincipalReference("actor-s05", PrincipalType.HUMAN_USER)
PLATFORM = Scope("platform")


def canonical(scope=PLATFORM, outcome=Outcome.SUCCEEDED):
    return AuditEvent(
        "event-s05",
        EventType.AUTHORIZATION_DENIED if outcome is Outcome.DENIED
        else EventType.ORGANIZATION_CHANGE,
        NOW, scope, "organization.update", outcome, "controlled-management",
        "request-s05", "correlation-s05", "internal", ActorResolution.AUTHENTICATED,
        principal=ACTOR,
    )


@pytest.fixture
def connection():
    c, root = Mock(spec=Connection), Mock(spec=RootTransaction)
    state = {"active": False}
    driver = SimpleNamespace(autocommit=False)
    c.engine = SimpleNamespace(url=URL.create(
        "postgresql+psycopg", username="eaag_s03_identity",
        host="127.0.0.1", port=55485, database="eaag_fp005_controlled",
    ))
    c.closed = c.invalidated = False
    c.connection.driver_connection = driver
    c.in_nested_transaction.return_value = False
    c.in_transaction.side_effect = lambda: state["active"]
    c.get_transaction.side_effect = lambda: root if state["active"] else None
    root.is_active = True

    def begin():
        state["active"] = True
        return root

    def finish():
        state["active"] = False
        root.is_active = False

    c.begin.side_effect = begin
    root.rollback.side_effect = root.commit.side_effect = finish
    c.exec_driver_sql.return_value.scalar_one.return_value = "read committed"
    return c, root, state


class _Result:
    def __init__(self, *, one=None, all_rows=None, scalar=None):
        self._one = one
        self._all = [] if all_rows is None else all_rows
        self._scalar = scalar

    def mappings(self):
        return self

    def all(self):
        return self._all

    def one(self):
        return self._one

    def scalar_one(self):
        return self._scalar


def _connection_router(rows=(), *, accepted_sequence=1, accepted_previous_digest=None):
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
        if "fp005_append_management" in sql:
            return _Result(one=SimpleNamespace(
                accepted_sequence=accepted_sequence,
                accepted_previous_digest=accepted_previous_digest,
            ))
        return _Result(
            one=SimpleNamespace(
                accepted_sequence=accepted_sequence,
                accepted_previous_digest=accepted_previous_digest,
            ),
            scalar=None,
        )
    return execute


def participant(c, scope=PLATFORM, actor=ACTOR):
    borrowed = BorrowedResourceTransaction(c, lambda: None, Mock())
    return FP005AuditParticipant(
        borrowed, scope, actor, "correlation-s05", frozenset(), SimpleNamespace(now=lambda: NOW),
    )


@pytest.mark.parametrize("scope", [Scope("platform"), Scope("organization", ORG)])
def test_borrowed_append_canonical_same_connection_no_transaction_ownership(connection, scope):
    c, _, state = connection
    state["active"] = True
    p = participant(c, scope)
    item = canonical(scope)
    c.execute.side_effect = _connection_router()
    record = p.append(item)
    assert record == chain_record(item, 1, None)
    assert p.staged_events == (item,)
    c.begin.assert_not_called()
    c.commit.assert_not_called()
    c.rollback.assert_not_called()
    c.close.assert_not_called()
    with pytest.raises(InvalidValue):
        p.append(item)


def test_cross_tenant_rejected_and_poisoned_before_sql(connection):
    c, _, state = connection
    state["active"] = True
    p = participant(c, Scope("organization", ORG))
    with pytest.raises(AuthorizationDenied):
        p.append(canonical(Scope("organization", OrganizationId("foreign-org"))))
    assert p._tx._failed
    c.execute.assert_not_called()


def test_wrong_actor_rejected_before_sql(connection):
    c, _, state = connection
    state["active"] = True
    p = participant(c, actor=PrincipalReference("other-actor", PrincipalType.HUMAN_USER))
    with pytest.raises(AuthorizationDenied):
        p.append(canonical())
    c.execute.assert_not_called()


def test_unresolved_actor_cannot_claim_tenant(connection):
    c, _, _ = connection
    with pytest.raises(AuthorizationDenied):
        participant(c, Scope("organization", ORG), None)


def test_platform_history_bad_digest_or_predecessor_rejected(connection):
    c, _, state = connection
    state["active"] = True
    p = participant(c)
    item = canonical()
    parameters = p._parameters(item, None, "0" * 64)
    mapping = {
        "audit_event_id": parameters["id"], "schema_version": "v1alpha1",
        "event_type": parameters["event_type"], "occurred_at": NOW,
        "principal_id": ACTOR.principal_id, "principal_type": ACTOR.principal_type.value,
        "scope_type": "platform", "organization_id": None, "workspace_id": None,
        "action": item.action, "outcome": item.outcome.value, "reason_code": item.reason_code,
        "request_id": item.request_id, "correlation_id": item.correlation_id,
        "classification": "internal", "actor_resolution": "authenticated",
        "resource_id": None, "resource_kind": None, "resource_revision": None,
        "changed_field_names": [], "sequence": 1, "previous_digest": None,
        "integrity_digest": "0" * 64,
    }
    for key in (
        "execution_id", "policy_decision_id", "attempt_id", "destination_id",
        "initiating_principal_id", "initiating_principal_type",
        "executing_principal_id", "executing_principal_type",
    ):
        mapping[key] = None
    with pytest.raises(InvalidValue):
        reconstruct_management_platform([mapping])
    mapping["integrity_digest"] = chain_record(item, 1, None).integrity_digest
    assert reconstruct_management_platform([mapping])[0].event == item
    mapping["previous_digest"] = "1" * 64
    with pytest.raises(DependencyUnavailable):
        reconstruct_management_platform([mapping])


def business(c):
    with patch.object(FP005TargetVerifier, "verify_on"):
        unit = FP005ResourceUnitOfWork(c, OrganizationScope(ORG))
        unit.__enter__()
    p = FP005AuditParticipant.from_unit(
        unit, Scope("organization", ORG), ACTOR, "correlation-s05",
        frozenset(), SimpleNamespace(now=lambda: NOW),
    )
    owner = FP005BusinessAuditRoot(unit, p, frozenset({"event-s05"}))
    return owner, p


def test_s02_owner_same_root_commit_requires_all_mandatory_audit(connection):
    c, root, _ = connection
    owner, p = business(c)
    c.execute.return_value.one.return_value = SimpleNamespace(
        accepted_sequence=1, accepted_previous_digest=None,
    )
    item = canonical(Scope("organization", ORG))
    owner.ensure(item)
    owner.ensure(item)
    assert len(p.staged_events) == 1
    assert owner.commit() is Completion.COMMITTED
    root.commit.assert_called_once()
    assert owner.terminated()
    owner.unit.__exit__(None, None, None)
    root.rollback.assert_not_called()


def test_missing_audit_poisoned_root_rolls_back_no_commit(connection):
    c, root, _ = connection
    owner, _ = business(c)
    assert owner.commit() is Completion.ROLLED_BACK
    root.commit.assert_not_called()
    root.rollback.assert_called_once()


def test_s04_poison_cannot_be_cleared_by_successful_audit(connection):
    c, root, _ = connection
    owner, _ = business(c)
    owner.mark_failed()
    assert owner.commit() is Completion.ROLLED_BACK
    root.commit.assert_not_called()


def test_business_commit_lost_connection_no_retry_no_terminal_audit(connection):
    c, root, _ = connection
    owner, p = business(c)
    item = canonical(Scope("organization", ORG))
    # Test-only pre-staged record; no production escape hatch.
    p.staged, p.staged_events = ("event-s05",), (item,)
    root.commit.side_effect = OSError("private transport")
    assert owner.commit() is Completion.INDETERMINATE
    c.invalidate.assert_called_once()
    root.rollback.assert_not_called()
    assert owner.commit() is Completion.INDETERMINATE
    root.commit.assert_called_once()


def test_audit_only_rejects_success_and_cannot_mutate_business(connection):
    c, root, _ = connection
    binding = CanonicalAuditBinding(Scope("platform"), ACTOR, "correlation-s05", frozenset())
    with patch.object(FP005TargetVerifier, "verify_on"):
        owner = FP005AuditOnlyRoot(c, binding, SimpleNamespace(now=lambda: NOW))
    assert not hasattr(owner, "organizations") and not hasattr(owner, "workspaces")
    with pytest.raises(InvalidValue):
        owner.append(canonical())
    assert owner.rollback() is Completion.ROLLED_BACK
    root.commit.assert_not_called()


def test_audit_only_denial_commits_canonical_record(connection):
    c, root, _ = connection
    binding = CanonicalAuditBinding(Scope("platform"), ACTOR, "correlation-s05", frozenset())
    with patch.object(FP005TargetVerifier, "verify_on"):
        owner = FP005AuditOnlyRoot(c, binding, SimpleNamespace(now=lambda: NOW))
    c.execute.side_effect = _connection_router()
    owner.append(canonical(outcome=Outcome.DENIED))
    assert owner.commit() is Completion.COMMITTED
    root.commit.assert_called_once()


def test_no_audit_root_overlap_or_business_replay(connection):
    c, _, _ = connection
    owner, _ = business(c)
    factory = Mock()
    roots = FP005SequentialAuditRoots(
        lambda: owner, factory,
        CanonicalAuditBinding(Scope("platform"), ACTOR, "correlation-s05", frozenset()),
        SimpleNamespace(now=lambda: NOW),
    )
    roots.begin_business()
    with pytest.raises(InvariantViolation):
        roots.begin_audit_only()
    factory.assert_not_called()
    owner.rollback()
    factory.return_value = c
    with pytest.raises(InvariantViolation):
        roots.begin_audit_only()  # Original connection cannot cross roots.
    with pytest.raises(InvariantViolation):
        roots.begin_business()
    factory.assert_called_once()


def test_new_migration_guard_and_sql_hash_without_execution():
    path = Path("infrastructure/database/migrations/versions/fp005_005_management_audit.py")
    spec = importlib.util.spec_from_file_location("s05_offline_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert hashlib.sha256(path.with_suffix(".sql").read_bytes()).hexdigest() == module.SQL_SHA256
    assert module.down_revision == "fp005_004"
    with patch.object(module, "context") as context, patch.object(module, "op") as op:
        context.config.attributes = {}
        with pytest.raises(AuthorizationDenied):
            module.upgrade()
        op.get_bind.assert_not_called()
    sql = path.with_suffix(".sql").read_text()
    assert "SECURITY INVOKER" in sql and "REVOKE ALL" in sql
    assert "INSERT INTO audit.events" in sql and "INSERT INTO audit.outbox" in sql
    assert ">=4096" in sql and "GRANT " not in sql


def test_test_only_diagnostics_remain_separate():
    # Existing helper deliberately returns silently without a capture context.
    record_test_failure(RuntimeError("secret"), "s05-test")
    with capture_test_failures() as captured:
        record_test_failure(RuntimeError("secret"), "s05-test")
    assert "secret" not in repr(captured)
    for path in (
        "packages/application/src/eaag_application/coordination/audit_operation.py",
        "packages/persistence/src/eaag_persistence/operational_diagnostics.py",
        "packages/persistence/src/eaag_persistence/fp005_audit.py",
    ):
        source = Path(path).read_text()
        assert "record_test_failure" not in source
        assert "capture_test_failures" not in source


def test_h04_bounded_history_has_no_lifetime_ceiling_or_old_api():
    sql = Path(
        "infrastructure/database/migrations/versions/fp005_008_platform_audit_capacity.sql"
    ).read_text("utf-8")
    assert "platform_chain_state" in sql
    assert "fp005_platform_history_page" in sql
    assert "fp005_platform_history_bound" in sql
    assert ">=4096" not in sql and ">4096" not in sql
    assert "bounded platform audit history required" in sql
    assert "REVOKE ALL ON FUNCTION audit.fp004_platform_history()" in sql


@pytest.mark.parametrize("method", ["commit", "rollback"])
def test_audit_only_connection_loss_discards_connection(connection, method):
    c, root, _ = connection
    binding = CanonicalAuditBinding(Scope("platform"), ACTOR, "correlation-s05", frozenset())
    with patch.object(FP005TargetVerifier, "verify_on"):
        owner = FP005AuditOnlyRoot(c, binding, SimpleNamespace(now=lambda: NOW))
    owner._participant.staged = ("event-s05",)
    getattr(root, method).side_effect = OSError("private network detail")
    assert getattr(owner, method)() is Completion.INDETERMINATE
    c.invalidate.assert_called_once()
    assert getattr(owner, method)() is Completion.INDETERMINATE
    getattr(root, method).assert_called_once()


def test_sec01_three_canonical_events_share_business_root(connection):
    c, root, _ = connection
    with patch.object(FP005TargetVerifier, "verify_on"):
        unit = FP005ResourceUnitOfWork(c, OrganizationScope(ORG))
        unit.__enter__()
    clock = SimpleNamespace(now=lambda: NOW)
    platform = FP005AuditParticipant.from_unit(
        unit, Scope("platform"), ACTOR, "correlation-s05", frozenset({ORG.value}), clock,
    )
    organization = FP005AuditParticipant.from_unit(
        unit, Scope("organization", ORG), ACTOR, "correlation-s05",
        frozenset({"workspace-s05", "administrator-s05"}), clock,
    )
    events = (
        replace(canonical(), audit_event_id="created-org", action="organization.create",
                resource=AuditResource(ORG.value, "organization")),
        replace(canonical(Scope("organization", ORG)), audit_event_id="created-workspace",
                event_type=EventType.WORKSPACE_CHANGE, action="workspace.create",
                resource=AuditResource("workspace-s05", "workspace")),
        replace(canonical(Scope("organization", ORG)), audit_event_id="initial-administrator",
                action="organization.initial-administration",
                resource=AuditResource("administrator-s05", "principal")),
    )
    owner = FP005BusinessAuditRoot(
        unit, (platform, organization), frozenset(event.audit_event_id for event in events),
    )
    c.execute.side_effect = _connection_router()
    initial = InitialAdministration(
        PrincipalReference("administrator-s05", PrincipalType.HUMAN_USER),
        Scope("organization", ORG), Scope("workspace", ORG, WorkspaceId("workspace-s05")),
    )
    assert FP005InitialCanonicalAudit(owner, events).stage_initial_audit(ACTOR, initial)
    for event in events:
        owner.ensure(event)
    assert platform.staged == ("created-org",)
    assert len(organization.staged) == 2
    assert owner.commit() is Completion.COMMITTED
    root.commit.assert_called_once()


def test_failed_canonical_fact_cannot_satisfy_success_commit(connection):
    c, root, _ = connection
    owner, p = business(c)
    # Real participant can stage a terminal fact; it must never satisfy the
    # success owner's mandatory-intent gate merely by sharing an event ID.
    p.staged = ("event-s05",)
    p.staged_events = (canonical(Scope("organization", ORG), Outcome.FAILED),)
    assert owner.commit() is Completion.ROLLED_BACK
    root.commit.assert_not_called()


def test_failed_business_factory_cannot_be_retried(connection):
    factory = Mock(side_effect=RuntimeError("controlled startup failure"))
    roots = FP005SequentialAuditRoots(
        factory, Mock(),
        CanonicalAuditBinding(PLATFORM, ACTOR, "correlation-s05", frozenset()),
        SimpleNamespace(now=lambda: NOW),
    )
    with pytest.raises(RuntimeError):
        roots.begin_business()
    with pytest.raises(InvariantViolation):
        roots.begin_business()
    factory.assert_called_once()


def test_sec01_reordered_events_poison_before_any_append(connection):
    c, root, _ = connection
    owner, _ = business(c)
    events = tuple(
        replace(canonical(), action=action, audit_event_id="ordered-" + str(index))
        for index, action in enumerate((
            "workspace.create", "organization.create", "organization.initial-administration",
        ))
    )
    initial = InitialAdministration(
        ACTOR, Scope("organization", ORG),
        Scope("workspace", ORG, WorkspaceId("workspace-s05")),
    )
    with pytest.raises(InvalidValue):
        FP005InitialCanonicalAudit(owner, events).stage_initial_audit(ACTOR, initial)
    assert owner.unit._failed
    assert owner.commit() is Completion.ROLLED_BACK
    root.commit.assert_not_called()


def test_wrong_resource_kind_cannot_be_canonical_evidence(connection):
    c, _, state = connection
    state["active"] = True
    borrowed = BorrowedResourceTransaction(c, lambda: None, Mock())
    p = FP005AuditParticipant(
        borrowed, PLATFORM, ACTOR, "correlation-s05", frozenset({"resource-s05"}),
        SimpleNamespace(now=lambda: NOW),
    )
    with pytest.raises(AuthorizationDenied):
        p.append(replace(canonical(), resource=AuditResource("resource-s05", "principal")))
    c.execute.assert_not_called()


def test_new_wrapper_cannot_reuse_prior_physical_connection(connection):
    c, _, _ = connection
    owner, _ = business(c)
    other = Mock(spec=Connection)
    other.connection.driver_connection = c.connection.driver_connection
    roots = FP005SequentialAuditRoots(
        lambda: owner, lambda: other,
        CanonicalAuditBinding(PLATFORM, ACTOR, "correlation-s05", frozenset()),
        SimpleNamespace(now=lambda: NOW),
    )
    roots.begin_business()
    owner.rollback()
    with pytest.raises(InvariantViolation, match="physical"):
        roots.begin_audit_only()
    other.begin.assert_not_called()
