"""Sanitized failures; transport mapping belongs outside the pure domain."""


class DomainError(Exception):
    """Base for explicitly handled domain/application boundary failures."""


class InvalidValue(DomainError):
    """A value violates its declared type or grammar."""


class InvariantViolation(DomainError):
    """Valid values form an invalid domain state or transition."""


class MissingReference(DomainError):
    """A reference is missing or unavailable to this scope."""


class ScopeMismatch(DomainError):
    """An operation attempts to cross its verified ownership scope."""


class ConcurrencyConflict(DomainError):
    """Expected optimistic version no longer matches."""


class AuthorizationDenied(DomainError):
    """No current explicit permission or enforceable approval exists."""


class DependencyUnavailable(DomainError):
    """A required dependency cannot provide its guarantees; fail closed."""
