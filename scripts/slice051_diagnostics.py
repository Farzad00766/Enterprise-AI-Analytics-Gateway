"""Opt-in isolated test diagnostics: static labels, typed categories, no exception text."""

import unittest
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from pathlib import Path
from types import TracebackType
from typing import Any

from eaag_domain import errors
from eaag_persistence.diagnostics import capture_test_failures
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
STAGES = frozenset(
    {
        "fixture-initialization",
        "fixture-teardown",
        "workspace-setup",
        "workspace-membership-creation",
        "session-authentication",
        "context-resolution",
        "membership-revocation",
        "context-revalidation",
        "membership-state-verification",
        "mutation-authority-verification",
        "audit-fixture-initialization",
        "audit-initial-state",
        "audit-valid-context",
        "audit-mutation",
        "audit-intent-write",
        "audit-failure-injection",
        "audit-commit",
        "audit-persisted-state",
        "audit-fixture-retained",
        "audit-readback",
        "audit-quarantine",
        "audit-final-assertion",
        "policy-evaluation",
        "policy-revocation",
        "policy-revalidation",
    }
)
_active: ContextVar[list[dict[str, object]] | None] = ContextVar("s051_test_stages", default=None)
_SOURCES = {
    "tests/integration/secrets/test_secret_attribution_postgresql.py": {
        "setUp",
        "setUpClass",
        "worker_transaction",
        "append",
        "readback",
        "test_committed_latch_wins_independent_protected_admission_race",
    },
    "scripts/slice0723_race.py": {"observe", "check", "run", "dispatch_transaction"},
    "packages/persistence/src/eaag_persistence/audit.py": {
        "transaction",
        "_append_v2",
        "committed",
    },
    "tests/integration/context/test_context_postgresql.py": {
        "setUp",
        "setUpClass",
        "workspace",
        "resolve",
        "cleanup_fixture",
        "membership_state",
        "resolve_workspace",
        "require_scoped_rejection",
        "prepare_workspace_actor",
        "workspace_race",
        "mutate",
        "test_workspace_requires_explicit_current_membership",
        "test_revoked_organization_blocks_retained_workspace",
        "test_workspace_membership_revocation_invalidates_context",
        "test_foreign_workspace_ownership_and_unknown_workspace_deny",
    },
    "tests/integration/coordination/test_coordinated_postgresql.py": {
        "setUp",
        "setUpClass",
        "reset",
        "setup_coverage",
        "call",
        "bootstrap_service",
    },
    "packages/persistence/src/eaag_persistence/repositories.py": {
        "database_call",
        "_database",
        "add",
    },
    "packages/persistence/src/eaag_persistence/unit_of_work.py": {
        "__enter__",
        "__exit__",
        "commit_persistence_for_test",
        "_close",
    },
    "packages/persistence/src/eaag_persistence/context_read.py": {
        "__enter__",
        "__exit__",
        "authentication",
        "membership",
        "candidates",
        "active",
    },
    "packages/persistence/src/eaag_persistence/context_identity.py": {"authentication"},
    "packages/persistence/src/eaag_persistence/context_organization.py": {"membership_projection"},
    "packages/persistence/src/eaag_persistence/context_governance.py": {"candidate_projection"},
    "packages/application/src/eaag_application/context/service.py": {
        "resolve",
        "_resolve",
        "revalidate",
    },
    "packages/domain/src/eaag_domain/context/__init__.py": {
        "__post_init__",
        "require_current_time",
    },
    "packages/application/src/eaag_application/governance/service.py": {
        "add_workspace",
        "revoke_membership",
        "_authorize",
        "_continuity",
        "_active",
        "_audit",
    },
    "packages/persistence/src/eaag_persistence/membership.py": {
        "_run",
        "add_workspace",
        "save_workspace",
        "save_organization",
    },
}
_FILES = {str((ROOT / path).resolve()).casefold(): path for path in _SOURCES}
_UNITTEST_CASE = str(Path(unittest.case.__file__).resolve()).casefold()
_UNITTEST_SUITE = str(Path(unittest.suite.__file__).resolve()).casefold()
_PRODUCT: dict[type[BaseException], str] = {
    errors.AuthorizationDenied: "eligibility-rejection",
    errors.ConcurrencyConflict: "concurrency-conflict",
    errors.DependencyUnavailable: "dependency-unavailable",
    errors.InvariantViolation: "invariant-violation",
    errors.InvalidValue: "invalid-value",
    errors.MissingReference: "missing-reference",
    errors.ScopeMismatch: "scope-mismatch",
}
_STATES = {
    "53000": "audit-capacity",
    "23505": "unique-conflict",
    "23503": "reference-constraint",
    "23514": "constraint-invariant",
    "42501": "insufficient-privilege",
    "25006": "read-only-violation",
    "40001": "serialization-conflict",
    "40P01": "deadlock",
    "55P03": "lock-unavailable",
    "57014": "query-cancelled",
    "25P02": "aborted-transaction",
    "42883": "undefined-function",
}


def exception_facts(error: BaseException, tb: TracebackType | None = None) -> dict[str, object]:
    """Never inspect messages, SQL, params, locals, driver detail/context or arbitrary repr."""
    category = _PRODUCT.get(type(error), "unclassified-error")
    exception_class = type(error).__name__ if type(error) in _PRODUCT else "UnclassifiedException"
    if isinstance(error, DBAPIError):
        exception_class = "DBAPIError"
    elif isinstance(error, SQLAlchemyError):
        exception_class = "SQLAlchemyError"
    elif type(error) in {AssertionError, TypeError, ValueError, KeyError, RuntimeError}:
        exception_class = type(error).__name__
    states: list[str] = []
    seen: set[int] = set()
    current: BaseException | None = error
    frames: list[dict[str, object]] = []
    for _ in range(8):
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        if isinstance(current, DBAPIError):
            state = getattr(current.orig, "sqlstate", None)
            if type(state) is str and state in _STATES and state not in states:
                states.append(state)
        trace = tb if current is error and tb is not None else current.__traceback__
        while trace is not None and len(frames) < 16:
            code = trace.tb_frame.f_code
            path = _FILES.get(code.co_filename.casefold())
            if path is not None and code.co_name in _SOURCES[path]:
                frame = {"module": path, "function": code.co_name, "line": trace.tb_lineno}
                if frame not in frames:
                    frames.append(frame)
            trace = trace.tb_next
        current = current.__cause__ if current.__cause__ is not None else current.__context__
    capabilities = {
        "packages/persistence/src/eaag_persistence/context_identity.py": "identity.context_session",
        "packages/persistence/src/eaag_persistence/context_organization.py": (
            "organization.context_membership"
        ),
        "packages/persistence/src/eaag_persistence/context_governance.py": (
            "governance.context_roles"
        ),
    }
    return {
        "exceptionClass": exception_class,
        "productCategory": category,
        "category": _STATES[states[0]] if states else category,
        "sqlstates": states,
        "sourceFrames": frames,
        "capabilities": sorted(
            {capabilities[str(f["module"])] for f in frames if str(f["module"]) in capabilities}
        ),
    }


@contextmanager
def stage(name: str) -> Iterator[None]:
    events = _active.get()
    if events is None:
        yield
        return
    label = name if name in STAGES else "unclassified-stage"
    events.append({"stage": label, "outcome": "entered"})
    try:
        yield
    except Exception as error:
        events.append({"stage": label, "outcome": "error", **exception_facts(error)})
        raise
    else:
        events.append({"stage": label, "outcome": "completed"})


def expected_rejection(boundary: str = "scoped-context-unavailable") -> None:
    events = _active.get()
    if events is not None:
        label = (
            boundary
            if boundary in {"scoped-context-unavailable", "audit-rejected"}
            else "unclassified"
        )
        events.append({"boundary": label, "expectedRejectionReached": True})


@contextmanager
def capture_stages() -> Iterator[list[dict[str, object]]]:
    events: list[dict[str, object]] = []
    token = _active.set(events)
    try:
        yield events
    finally:
        _active.reset(token)


def phase(tb: TracebackType | None) -> str:
    phases = {
        "_callSetUp": "setup",
        "_callTestMethod": "test",
        "_callTearDown": "teardown",
        "_callCleanup": "cleanup",
    }
    while tb is not None:
        # Match unittest's actual frame, not an arbitrary identically named application function.
        if tb.tb_frame.f_code.co_filename.casefold() == _UNITTEST_CASE:
            found = phases.get(tb.tb_frame.f_code.co_name)
            if found is not None:
                return found
        if tb.tb_frame.f_code.co_filename.casefold() == _UNITTEST_SUITE:
            found = {
                "_handleClassSetUp": "class-setup",
                "_tearDownPreviousClass": "class-teardown",
            }.get(tb.tb_frame.f_code.co_name)
            if found is not None:
                return found
        tb = tb.tb_next
    return "class-or-unobserved"


class DiagnosticResult(unittest.TextTestResult):
    def __init__(
        self, stream: Any, descriptions: bool, verbosity: int, *, known_ids: set[str]
    ) -> None:
        super().__init__(stream, descriptions, verbosity)
        self.known_ids = known_ids
        self.records: list[dict[str, object]] = []
        self.stack: ExitStack | None = None
        self.stages: list[dict[str, object]] = []
        self.db_events: list[dict[str, str]] = []

    def identifier(self, test: unittest.TestCase) -> str:
        candidate = getattr(test, "test_case", None)
        parent = candidate if isinstance(candidate, unittest.TestCase) else test
        value = parent.id()
        return value if value in self.known_ids else "class-fixture-or-unclassified-test"

    def startTest(self, test: unittest.TestCase) -> None:
        super().startTest(test)
        self.stack = ExitStack()
        self.stages = self.stack.enter_context(capture_stages())
        self.db_events = self.stack.enter_context(capture_test_failures())

    def observe(self, test: unittest.TestCase, err: Any) -> None:
        error = err[1]
        if isinstance(error, BaseException):
            self.records.append(
                {
                    "testIdentifier": self.identifier(test),
                    "phase": phase(err[2]),
                    **exception_facts(error, err[2]),
                }
            )

    def addError(self, test: unittest.TestCase, err: Any) -> None:
        self.observe(test, err)
        super().addError(test, err)

    def addFailure(self, test: unittest.TestCase, err: Any) -> None:
        self.observe(test, err)
        super().addFailure(test, err)

    def addSubTest(self, test: unittest.TestCase, subtest: unittest.TestCase, err: Any) -> None:
        if err is not None:
            self.observe(test, err)
        super().addSubTest(test, subtest, err)

    def stopTest(self, test: unittest.TestCase) -> None:
        self.records.append(
            {
                "testIdentifier": self.identifier(test),
                "stages": self.stages[:128],
                "databaseEvents": self.db_events[:32],
                "expectedRejectionReached": any(
                    e.get("expectedRejectionReached") is True for e in self.stages
                ),
            }
        )
        if self.stack is not None:
            self.stack.close()
            self.stack = None
        super().stopTest(test)
