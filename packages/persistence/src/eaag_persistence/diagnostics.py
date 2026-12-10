"""Opt-in test-only safe error facts; never raw messages, parameters or driver contexts."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_events: ContextVar[list[dict[str, str]] | None] = ContextVar("safe_db_test_events", default=None)
_KNOWN = {
    "permission denied for function valid_identifier": (
        "insufficient-privilege",
        "identifier-check-function-execute",
    ),
    "coordinated Identity path required": ("explicit-security-guard", "legacy-managed-subject"),
    "serializable coordination required": ("explicit-security-guard", "transaction-isolation"),
    "administrative coverage required": ("business-invariant", "administrator-continuity"),
    "platform administrator replacement is unavailable": (
        "business-invariant",
        "initial-platform-subject",
    ),
    "principal conflict": ("concurrency-conflict", "principal-expected-version"),
}


@contextmanager
def capture_test_failures() -> Iterator[list[dict[str, str]]]:
    events: list[dict[str, str]] = []
    token = _events.set(events)
    try:
        yield events
    finally:
        _events.reset(token)


def record_test_failure(error: BaseException, capability: str) -> None:
    events = _events.get()
    if events is None:
        return
    original = getattr(error, "orig", None)
    state = getattr(original, "sqlstate", None)
    state = (
        state
        if state in {"42501", "23514", "23505", "23503", "40001", "40P01", "55P03", "53000"}
        else "other"
    )
    diagnostic = getattr(original, "diag", None)
    # Exact comparisons only: unrestricted driver text is never added to an event.
    raw_primary = getattr(diagnostic, "message_primary", None)
    primary = raw_primary if isinstance(raw_primary, str) else ""
    category, stage = _KNOWN.get(primary, ("database-failure", "unclassified"))
    if stage == "unclassified":
        category = {
            "42501": "insufficient-privilege",
            "40001": "serialization-conflict",
            "40P01": "deadlock",
            "55P03": "lock-unavailable",
            "23514": "constraint-invariant",
            "53000": "audit-capacity",
        }.get(state, category)
    events.append(
        {
            "sqlstate": state,
            "category": category,
            "stage": stage,
            "capability": capability
            if capability == "identity.disable_coordinated"
            else "owned-persistence",
        }
    )
