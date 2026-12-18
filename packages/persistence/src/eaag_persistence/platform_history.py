"""Bounded keyset platform history acquisition and incremental chain verification.

The SQL boundary function returns the authoritative committed chain-state head.
Every page is bounded to at most 64 immutable canonical platform events in
strict sequence order; memory is bounded to one page plus scalar verification
state. The verifier never accepts a caller-provided digest as an authority
anchor and never returns a partial traversal as complete.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from eaag_domain.errors import DependencyUnavailable, InvalidValue
from sqlalchemy import text

from eaag_persistence.platform_audit import reconstruct_platform_history

PLATFORM_HISTORY_PAGE_SIZE = 64
PLATFORM_HISTORY_MAX_PAGE_SIZE = 64
_BOUND_SQL = text(
    "SELECT upper_sequence,upper_digest FROM audit.fp005_platform_history_bound()"
)
_PAGE_SQL = text(
    "SELECT * FROM audit.fp005_platform_history_page(:after,:limit,:upper)"
)


class PlatformHistoryError(DependencyUnavailable):
    """Fail-closed platform history acquisition or verification failure."""


@dataclass(frozen=True, slots=True)
class PlatformHistoryBoundary:
    upper_sequence: int
    upper_digest: str | None

    def __post_init__(self):
        if type(self.upper_sequence) is not int or self.upper_sequence < 0:
            raise InvalidValue("Invalid platform Audit history boundary")
        if self.upper_sequence == 0:
            if self.upper_digest is not None:
                raise InvalidValue("Empty platform Audit history cannot carry a digest")
        elif (
            not isinstance(self.upper_digest, str)
            or len(self.upper_digest) != 64
            or any(character not in "0123456789abcdef" for character in self.upper_digest)
        ):
            raise InvalidValue("Invalid platform Audit history boundary digest")


@dataclass(frozen=True, slots=True)
class PlatformHistoryCheckpoint:
    last_sequence: int
    last_digest: str | None
    event_count: int
    complete: bool = True


def _execute_call(execute):
    if not callable(execute):
        raise InvalidValue("Platform history executor required")
    return execute


def read_platform_history_boundary(execute) -> PlatformHistoryBoundary:
    runner = _execute_call(execute)
    try:
        row = runner(_BOUND_SQL, {}).mappings().one()
        sequence = int(row["upper_sequence"])
        digest = row["upper_digest"]
    except Exception:
        raise PlatformHistoryError("Platform Audit chain anchor unavailable") from None
    try:
        return PlatformHistoryBoundary(sequence, digest)
    except InvalidValue:
        raise PlatformHistoryError("Platform Audit chain anchor unavailable") from None


def read_platform_history_page(
    execute, after_sequence: int, limit: int, upper_sequence: int,
) -> Sequence[Mapping[str, Any]]:
    runner = _execute_call(execute)
    if (
        type(after_sequence) is not int or after_sequence < 0
        or type(limit) is not int or not 1 <= limit <= PLATFORM_HISTORY_MAX_PAGE_SIZE
        or type(upper_sequence) is not int or upper_sequence < after_sequence
    ):
        raise InvalidValue("Invalid platform Audit history page request")
    try:
        rows = list(runner(
            _PAGE_SQL,
            {"after": after_sequence, "limit": limit, "upper": upper_sequence},
        ).mappings().all())
    except Exception:
        raise PlatformHistoryError("Platform Audit history acquisition unavailable") from None
    page_has_more = None
    for row in rows:
        if not isinstance(row, Mapping):
            raise PlatformHistoryError("Platform Audit history page malformed")
        if "page_upper" in row and row["page_upper"] != upper_sequence:
            raise PlatformHistoryError("Platform Audit history boundary changed")
        if "page_has_more" in row:
            value = row["page_has_more"]
            if type(value) is not bool:
                raise PlatformHistoryError("Platform Audit history page metadata invalid")
            if page_has_more is not None and value != page_has_more:
                raise PlatformHistoryError("Platform Audit history page metadata inconsistent")
            page_has_more = value
    if len(rows) > limit:
        raise PlatformHistoryError("Platform Audit history page bound exceeded")
    return rows


def verify_platform_history(
    fetch_bound: Callable[[], PlatformHistoryBoundary],
    fetch_page: Callable[[int, int, int], Sequence[Mapping[str, Any]]],
    *, page_size: int = PLATFORM_HISTORY_PAGE_SIZE,
) -> PlatformHistoryCheckpoint:
    """Verify genesis-to-authoritative-bound history using bounded pages only."""
    if not callable(fetch_bound) or not callable(fetch_page):
        raise InvalidValue("Platform Audit history verification callbacks required")
    if (
        type(page_size) is not int
        or not 1 <= page_size <= PLATFORM_HISTORY_MAX_PAGE_SIZE
    ):
        raise InvalidValue("Invalid platform Audit history page size")
    try:
        boundary = fetch_bound()
    except PlatformHistoryError:
        raise
    except Exception:
        raise PlatformHistoryError("Platform Audit chain anchor unavailable") from None
    if not isinstance(boundary, PlatformHistoryBoundary):
        raise PlatformHistoryError("Platform Audit chain anchor unavailable")
    boundary.__post_init__()
    if boundary.upper_sequence == 0:
        try:
            empty = fetch_page(0, page_size, 0)
        except PlatformHistoryError:
            raise
        except Exception:
            raise PlatformHistoryError("Platform Audit history acquisition unavailable") from None
        if not isinstance(empty, Sequence) or isinstance(empty, str | bytes):
            raise PlatformHistoryError("Platform Audit history page malformed")
        if len(empty) != 0:
            raise PlatformHistoryError("Platform Audit chain unavailable")
        return PlatformHistoryCheckpoint(0, None, 0)
    last_sequence = 0
    last_digest = None
    event_count = 0
    while last_sequence < boundary.upper_sequence:
        try:
            rows = fetch_page(last_sequence, page_size, boundary.upper_sequence)
        except PlatformHistoryError:
            raise
        except Exception:
            raise PlatformHistoryError("Platform Audit history acquisition unavailable") from None
        if not isinstance(rows, Sequence) or isinstance(rows, str | bytes):
            raise PlatformHistoryError("Platform Audit history page malformed")
        if not rows:
            raise PlatformHistoryError("Platform Audit chain incomplete")
        if len(rows) > page_size:
            raise PlatformHistoryError("Platform Audit history page bound exceeded")
        try:
            page = reconstruct_platform_history(
                rows,
                previous_digest=last_digest,
                after_sequence=last_sequence,
            )
        except DependencyUnavailable:
            raise PlatformHistoryError("Platform Audit integrity unavailable") from None
        except Exception:
            raise PlatformHistoryError("Platform Audit integrity unavailable") from None
        if not page:
            raise PlatformHistoryError("Platform Audit chain incomplete")
        if page[-1].sequence > boundary.upper_sequence:
            raise PlatformHistoryError("Platform Audit chain boundary exceeded")
        last_sequence = page[-1].sequence
        last_digest = page[-1].integrity_digest
        event_count += len(page)
    if (
        last_sequence != boundary.upper_sequence
        or last_digest != boundary.upper_digest
    ):
        raise PlatformHistoryError("Platform Audit chain unavailable")
    return PlatformHistoryCheckpoint(last_sequence, last_digest, event_count)


def verify_platform_history_with_executor(
    execute, *, page_size: int = PLATFORM_HISTORY_PAGE_SIZE,
) -> PlatformHistoryCheckpoint:
    return verify_platform_history(
        lambda: read_platform_history_boundary(execute),
        lambda after, limit, upper: read_platform_history_page(
            execute, after, limit, upper,
        ),
        page_size=page_size,
    )
