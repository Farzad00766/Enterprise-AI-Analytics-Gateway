"""Runtime executor source tests for unknown commit, cleanup and no retry."""

from types import SimpleNamespace

import pytest
from eaag_application.audit.operation_ports import Completion
from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
    InvariantViolation,
)
from eaag_persistence.fp005_management_runtime import FP005ManagementExecutor


class FakeRoot:
    def __init__(self, connection, *, commit_error=None, rollback_error=None):
        self.connection = connection
        self.commit_error = commit_error
        self.rollback_error = rollback_error

    def commit(self):
        if self.commit_error:
            raise self.commit_error
        self.connection.active = False

    def rollback(self):
        if self.rollback_error:
            raise self.rollback_error
        self.connection.active = False


class FakeConnection:
    def __init__(self, *, isolation="serializable", **kwargs):
        self.closed = False
        self.invalidated = False
        self.active = False
        self.nested = False
        self.isolation = isolation
        self.root_kwargs = kwargs
        self.close_calls = 0
        self.invalidate_calls = 0
        self.operations = 0

    def in_transaction(self):
        return self.active

    def in_nested_transaction(self):
        return self.nested

    def exec_driver_sql(self, sql):
        assert sql == "SHOW transaction_isolation"
        return SimpleNamespace(scalar_one=lambda: self.isolation)

    def begin(self):
        if self.active:
            raise AssertionError("nested begin")
        self.active = True
        return FakeRoot(self, **self.root_kwargs)

    def invalidate(self):
        self.invalidated = True
        self.invalidate_calls += 1

    def close(self):
        self.closed = True
        self.close_calls += 1


def executor(connection, verifier=None):
    return FP005ManagementExecutor(
        lambda: connection,
        verifier=verifier or SimpleNamespace(verify_management_profile=lambda c: None),
    )


def test_CAP_17_unknown_commit_no_retry_and_invalidate():
    connection = FakeConnection(commit_error=RuntimeError("connection lost during commit"))
    calls = []

    def operation(_adapter):
        calls.append(1)
        return True

    outcome = executor(connection).run(operation)
    assert outcome.completion is Completion.INDETERMINATE
    assert isinstance(outcome.error, DependencyUnavailable)
    assert outcome.diagnostic == "sqlstate=unclassified"
    assert calls == [1]  # never retried
    assert connection.invalidated and connection.close_calls == 1


def test_CAP_18_rollback_failure_invalidates_and_closes_no_retry():
    connection = FakeConnection(rollback_error=RuntimeError("rollback failed"))

    def operation(_adapter):
        raise RuntimeError("operation failed")

    outcome = executor(connection).run(operation)
    assert outcome.completion is Completion.INDETERMINATE
    assert connection.invalidated and connection.close_calls == 1


def test_CAP_18_operation_failure_rolls_back_and_closes_cleanly():
    connection = FakeConnection()
    calls = []

    def operation(_adapter):
        calls.append(1)
        raise RuntimeError("failed")

    outcome = executor(connection).run(operation)
    assert outcome.completion is Completion.ROLLED_BACK
    assert not connection.active
    assert not connection.invalidated
    assert connection.close_calls == 1
    assert calls == [1]


def test_CAP_09_non_serializable_profile_rejected_before_begin():
    connection = FakeConnection(isolation="read committed")
    with pytest.raises(AuthorizationDenied):
        executor(connection).run(lambda _adapter: True)
    assert not connection.invalidated
    assert connection.close_calls == 1


def test_CAP_18_unclean_connection_rejected_and_closed():
    connection = FakeConnection()
    connection.active = True
    calls = []

    def operation(_adapter):
        calls.append(1)
        return True

    with pytest.raises(
        InvariantViolation,
        match="Clean dedicated management connection required",
    ):
        executor(connection).run(operation)
    assert calls == []
    assert connection.close_calls == 1
    assert connection.invalidate_calls == 0
    assert not connection.invalidated


def test_CAP_17_indeterminate_commit_never_returns_business_success():
    connection = FakeConnection()
    connection.root_kwargs = {"commit_error": RuntimeError("ambiguous")}
    outcome = executor(connection).run(lambda _adapter: {"org": "x"})
    assert not outcome.succeeded
    assert outcome.value is None
    assert outcome.completion is Completion.INDETERMINATE
