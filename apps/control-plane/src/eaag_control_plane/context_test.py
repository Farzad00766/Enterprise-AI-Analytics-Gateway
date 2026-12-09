"""Explicit isolated context composition. No network startup, migrations or policy fallback."""

from eaag_application.context.ports import ContextClock, ContextReferences, ContextStore
from eaag_application.context.service import ContextResolver, DenyDelegation
from eaag_application.identity.session_ports import SessionInputs
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.configuration import TestDatabase, verify_target
from eaag_persistence.context_read import ContextReadStore


def compose_context_postgresql(
    *,
    mode: str,
    database: TestDatabase,
    inputs: SessionInputs,
    clock: ContextClock,
    references: ContextReferences,
    lifetime_seconds: int = 30,
) -> ContextResolver:
    if (
        mode != "isolated-context-postgresql-test"
        or database.parsed().username != "eaag_s051_context"
    ):
        raise AuthorizationDenied("Production context composition disabled")
    engine = database.engine()
    try:
        verify_target(engine, "eaag_s051_context")
        return ContextResolver(
            ContextReadStore(engine, inputs),
            clock,
            references,
            DenyDelegation(),
            lifetime_seconds=lifetime_seconds,
        )
    except BaseException:
        engine.dispose()
        raise


def compose_context_synthetic(
    *, mode: str, store: ContextStore, clock: ContextClock, references: ContextReferences
) -> ContextResolver:
    if mode != "isolated-context-synthetic-test":
        raise AuthorizationDenied("Production context composition disabled")
    return ContextResolver(store, clock, references, DenyDelegation())
