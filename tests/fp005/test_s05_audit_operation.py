"""S05 orchestration with deterministic in-test roots; NOT PostgreSQL evidence."""

import logging
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
from eaag_application.audit.operation_ports import (
    AuditPersistence,
    AuditRootStartFailure,
    Completion,
    OperationalDiagnostic,
    OperationalDiagnosticCode,
    ReportingStatus,
)
from eaag_application.coordination.audit_operation import AuditedOperation
from eaag_domain.audit import ActorResolution, AuditEvent, EventType, Outcome
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId, PrincipalReference, PrincipalType
from eaag_persistence.operational_diagnostics import (
    LOGGER_NAME,
    MESSAGE_TEMPLATE,
    LoggingOperationalDiagnostics,
)


def event(suffix, outcome):
    return AuditEvent(
        "event-" + suffix,
        (
            EventType.AUTHORIZATION_DENIED if outcome is Outcome.DENIED
            else EventType.ORGANIZATION_CHANGE
        ),
        datetime(2026, 12, 17, tzinfo=UTC),
        Scope("platform") if outcome is Outcome.DENIED else Scope(
            "organization", OrganizationId("org-synthetic"),
        ),
        "organization.update", outcome, "controlled-management", "request-s05",
        "correlation-s05", "internal", ActorResolution.AUTHENTICATED,
        principal=PrincipalReference("actor-synthetic", PrincipalType.HUMAN_USER),
    )


class Root:
    """Test-only deterministic transaction double with explicit completion evidence."""

    def __init__(self, trace, label):
        self.trace, self.label = trace, label
        self.active = True
        self.events = []
        self.commit_result = Completion.COMMITTED
        self.rollback_result = Completion.ROLLED_BACK
        self.append_error = None
        self.commit_error = None
        self.rollback_error = None
        self.business_effect = None
        self.pending_effect = None

    def append(self, item):
        self.trace.append(self.label + ".append")
        if self.append_error:
            raise self.append_error
        assert self.active
        self.events.append(item)

    def ensure(self, item):
        if item not in self.events:
            self.append(item)

    def mark_failed(self):
        self.trace.append(self.label + ".poison")

    def commit(self):
        self.trace.append(self.label + ".commit")
        if self.commit_error:
            raise self.commit_error
        self.active = self.commit_result is Completion.INDETERMINATE
        if self.commit_result is Completion.COMMITTED:
            self.business_effect = self.pending_effect
        return self.commit_result

    def rollback(self):
        self.trace.append(self.label + ".rollback")
        if self.rollback_error:
            raise self.rollback_error
        self.active = self.rollback_result is Completion.INDETERMINATE
        if self.rollback_result is Completion.ROLLED_BACK:
            self.pending_effect = None
            self.events.clear()
        return self.rollback_result

    def terminated(self):
        return not self.active


@pytest.fixture
def operation():
    trace = []
    roots = Mock()
    business, audit = Root(trace, "business"), Root(trace, "audit")
    roots.begin_business.side_effect = lambda: business
    roots.begin_business.return_value = business

    def audit_start():
        assert business.terminated(), "Root overlap!"
        trace.append("audit.begin")
        return audit

    roots.begin_audit_only.side_effect = audit_start
    diagnostics = Mock()
    owner = AuditedOperation(roots, diagnostics)
    return owner, business, audit, roots, diagnostics, trace


def execute(owner, stage):
    return owner.execute(
        (lambda: stage(owner.roots.begin_business.return_value)) if callable(stage) else stage,
        (event("success", Outcome.SUCCEEDED),),
        event("denied", Outcome.DENIED), event("failed", Outcome.FAILED),
    )


def deny(root):
    root.pending_effect = "must-not-publish"
    raise AuthorizationDenied("Scoped resource unavailable")


def fail(root):
    root.pending_effect = "must-not-publish"
    raise DependencyUnavailable("Original failure")


def test_success_same_root_and_commit_before_response(operation):
    owner, business, audit, roots, diagnostics, trace = operation

    def stage(root):
        assert root is business
        trace.append("business.stage")
        root.pending_effect = "synthetic"
        return "value"

    result = execute(owner, stage)
    assert result.succeeded and result.value == "value"
    assert trace == ["business.stage", "business.append", "business.commit"]
    assert business.business_effect == "synthetic"
    roots.begin_audit_only.assert_not_called()
    diagnostics.report.assert_not_called()
    assert not audit.events


@pytest.mark.parametrize("stage", [deny, fail])
def test_denial_failure_audit_after_confirmed_rollback(operation, stage):
    owner, business, audit, roots, diagnostics, trace = operation
    callback = Mock(side_effect=stage)
    result = execute(owner, callback)
    assert not result.succeeded
    assert result.business is Completion.ROLLED_BACK
    assert result.audit is AuditPersistence.COMMITTED
    assert type(result.error) is (AuthorizationDenied if stage is deny else DependencyUnavailable)
    assert trace.index("business.rollback") < trace.index("audit.begin")
    assert not business.events and business.business_effect is None
    assert audit.events[0].outcome is (Outcome.DENIED if stage is deny else Outcome.FAILED)
    callback.assert_called_once_with(business)
    roots.begin_audit_only.assert_called_once_with()
    diagnostics.report.assert_not_called()


def test_same_root_pre_staged_sec01_event_not_duplicated(operation):
    owner, business, _, _, _, trace = operation

    def stage(root):
        root.append(event("success", Outcome.SUCCEEDED))

    result = execute(owner, stage)
    assert result.succeeded
    assert trace.count("business.append") == 1


def test_success_audit_failure_cannot_publish_business(operation):
    owner, business, audit, _, diagnostics, trace = operation
    business.append_error = RuntimeError("sensitive driver failure")
    result = execute(owner, lambda root: setattr(root, "pending_effect", "no"))
    assert not result.succeeded and business.business_effect is None
    assert result.business is Completion.ROLLED_BACK
    assert audit.events[0].outcome is Outcome.FAILED
    assert diagnostics.report.call_args.args[0].code is (
        OperationalDiagnosticCode.MANDATORY_AUDIT_FAILED
    )
    assert "sensitive" not in repr(result)
    assert trace.count("business.rollback") == 1


@pytest.mark.parametrize("stage", [deny, fail])
@pytest.mark.parametrize("diagnostic_error", [None, RuntimeError("private"), ValueError("private")])
def test_audit_and_diagnostic_failure_preserves_original(operation, stage, diagnostic_error):
    owner, business, audit, roots, diagnostics, trace = operation
    audit.append_error = RuntimeError("secret=must-not-escape")
    diagnostics.report.side_effect = diagnostic_error
    result = execute(owner, stage)
    assert not result.succeeded
    assert type(result.error) is (AuthorizationDenied if stage is deny else DependencyUnavailable)
    assert result.audit is AuditPersistence.FAILED
    assert result.diagnostics[0].status is (
        ReportingStatus.FAILED_DELIVERY_UNCONFIRMED if diagnostic_error
        else ReportingStatus.RETURNED_DELIVERY_UNCONFIRMED
    )
    diagnostics.report.assert_called_once()
    roots.begin_audit_only.assert_called_once()
    assert trace.index("audit.rollback") < len(trace)
    assert "must-not-escape" not in repr(result)
    assert business.business_effect is None


@pytest.mark.parametrize("which", ["business-commit", "business-rollback",
                                  "audit-commit", "audit-rollback"])
def test_indeterminate_classification_no_replay(operation, which):
    owner, business, audit, roots, diagnostics, trace = operation
    stage = deny
    if which == "business-commit":
        business.commit_result = Completion.INDETERMINATE
        def stage(root):
            return "synthetic"
        code = OperationalDiagnosticCode.BUSINESS_COMMIT_INDETERMINATE
    elif which == "business-rollback":
        business.rollback_result = Completion.INDETERMINATE
        code = OperationalDiagnosticCode.BUSINESS_ROLLBACK_INDETERMINATE
    elif which == "audit-commit":
        audit.commit_result = Completion.INDETERMINATE
        code = OperationalDiagnosticCode.AUDIT_COMMIT_INDETERMINATE
    else:
        audit.append_error = RuntimeError()
        audit.rollback_result = Completion.INDETERMINATE
        code = OperationalDiagnosticCode.AUDIT_ROLLBACK_INDETERMINATE
    callback = Mock(side_effect=stage)
    result = execute(owner, callback)
    assert not result.succeeded
    assert code in [item.diagnostic.code for item in result.diagnostics]
    callback.assert_called_once()
    if which.startswith("business"):
        roots.begin_audit_only.assert_not_called()
    else:
        assert type(result.error) is AuthorizationDenied


@pytest.mark.parametrize("phase", ["business-rollback", "business-commit", "audit-commit"])
def test_completion_exception_means_uncertainty_not_success(operation, phase):
    owner, business, audit, roots, _, _ = operation
    stage = deny
    if phase == "business-rollback":
        business.rollback_error = TimeoutError("private")
    elif phase == "business-commit":
        business.commit_error = RuntimeError("connection lost")
        def stage(root):
            return None
    else:
        audit.commit_error = TimeoutError("private")
    result = execute(owner, stage)
    assert not result.succeeded and result.diagnostics
    if phase.startswith("business"):
        roots.begin_audit_only.assert_not_called()


def test_confirmed_commit_rejection_is_not_misclassified_indeterminate(operation):
    owner, business, _, _, diagnostics, _ = operation
    business.commit_result = Completion.ROLLED_BACK
    result = execute(owner, lambda root: None)
    assert result.business is Completion.ROLLED_BACK
    assert result.audit is AuditPersistence.COMMITTED  # failed terminal event only
    assert not result.succeeded
    diagnostics.report.assert_not_called()


def test_confirmed_audit_commit_rejection_is_failure_not_uncertainty(operation):
    owner, _, audit, _, diagnostics, _ = operation
    audit.commit_result = Completion.ROLLED_BACK
    result = execute(owner, deny)
    assert result.audit is AuditPersistence.FAILED
    assert diagnostics.report.call_args.args[0].code is (
        OperationalDiagnosticCode.MANDATORY_AUDIT_FAILED
    )


def test_missing_diagnostic_dependency_rejected():
    with pytest.raises(InvalidValue):
        AuditedOperation(Mock(), None)


@pytest.mark.parametrize("code", list(OperationalDiagnosticCode))
def test_closed_diagnostic_payload_immutable(code):
    item = OperationalDiagnostic(code, "correlation-s05")
    with pytest.raises(FrozenInstanceError):
        item.code = OperationalDiagnosticCode.MANDATORY_AUDIT_FAILED
    assert not hasattr(item, "__dict__")


@pytest.mark.parametrize("code,correlation", [
    ("UNAPPROVED", "correlation-s05"), (None, "correlation-s05"),
    (OperationalDiagnosticCode.MANDATORY_AUDIT_FAILED, None),
    (OperationalDiagnosticCode.MANDATORY_AUDIT_FAILED, "secret value\ninjected"),
])
def test_diagnostic_invalid_code_or_correlation_rejected(code, correlation):
    with pytest.raises(InvalidValue):
        OperationalDiagnostic(code, correlation)


def test_logging_actual_record_fixed_structured_fields_and_no_config():
    records = []

    class Capture(logging.Handler):
        def emit(self, record):
            records.append(record)

    logger = logging.getLogger(LOGGER_NAME)
    previous = logger.level, tuple(logger.handlers), logger.propagate
    handler = Capture()
    try:
        logger.addHandler(handler)
        logger.setLevel(logging.ERROR)
        before = tuple(logger.handlers)
        LoggingOperationalDiagnostics().report(OperationalDiagnostic(
            OperationalDiagnosticCode.MANDATORY_AUDIT_FAILED, "correlation-s05",
        ))
        assert tuple(logger.handlers) == before
        assert len(records) == 1
        record = records[0]
        assert record.name == LOGGER_NAME and record.levelno == logging.ERROR
        assert record.msg == MESSAGE_TEMPLATE and not record.args
        assert record.diagnostic_code == "MANDATORY_AUDIT_FAILED"
        assert record.correlation_id == "correlation-s05"
        assert record.exc_info is None and record.stack_info is None
        assert not hasattr(record, "resource_id")
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous[0])
        logger.propagate = previous[2]


def test_logging_filtering_is_not_delivery_confirmation():
    logger = logging.getLogger(LOGGER_NAME)
    previous = logger.level
    try:
        logger.setLevel(logging.CRITICAL)
        # A normal return even with filtering must not be called durable delivery.
        assert LoggingOperationalDiagnostics().report(OperationalDiagnostic(
            OperationalDiagnosticCode.MANDATORY_AUDIT_FAILED, "correlation-s05",
        )) is None
    finally:
        logger.setLevel(previous)


def test_invalid_event_metadata_rejected_before_root_begin(operation):
    owner, _, _, roots, _, _ = operation
    with pytest.raises(InvalidValue):
        execute(owner, None)
    roots.begin_business.assert_not_called()


def test_duplicate_ids_rejected_before_business(operation):
    owner, _, _, roots, _, _ = operation
    succeeded = event("success", Outcome.SUCCEEDED)
    with pytest.raises(InvalidValue):
        owner.execute(
            lambda root: None, (succeeded, succeeded),
            event("denied", Outcome.DENIED), event("failed", Outcome.FAILED),
        )
    roots.begin_business.assert_not_called()


def test_correlation_mismatch_rejected_before_business(operation):
    owner, _, _, roots, _, _ = operation
    with pytest.raises(InvalidValue):
        owner.execute(
            lambda root: None, (event("success", Outcome.SUCCEEDED),),
            replace(event("denied", Outcome.DENIED), correlation_id="different-correlation"),
            event("failed", Outcome.FAILED),
        )
    roots.begin_business.assert_not_called()


def test_audit_startup_cleanup_uncertainty_remains_observable(operation):
    owner, _, _, roots, _, _ = operation
    roots.begin_audit_only.side_effect = AuditRootStartFailure(Completion.INDETERMINATE)
    result = execute(owner, deny)
    assert type(result.error) is AuthorizationDenied
    assert [r.diagnostic.code for r in result.diagnostics] == [
        OperationalDiagnosticCode.MANDATORY_AUDIT_FAILED,
        OperationalDiagnosticCode.AUDIT_ROLLBACK_INDETERMINATE,
    ]
