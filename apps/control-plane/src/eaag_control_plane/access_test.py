"""Explicit isolated coordinator composition. Never a production Policy Engine."""

from eaag_application.governance.ports import Clock, Eligibility
from eaag_application.governance.service import AccessService
from eaag_application.testing.access import SyntheticAccessAuthority
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.configuration import TestDatabase, verify_target
from eaag_persistence.governance import AccessStore


def compose_access_test(
    *,
    mode: str,
    database: TestDatabase,
    facts: Eligibility,
    authority: SyntheticAccessAuthority,
    clock: Clock,
) -> AccessService:
    if mode != "isolated-membership-rbac-test" or database.parsed().username != "eaag_s04_access":
        raise AuthorizationDenied("Production membership/RBAC composition disabled")
    engine = database.engine()
    try:
        verify_target(engine, "eaag_s04_access")
        return AccessService(AccessStore(engine), facts, authority, authority, clock)
    except BaseException:
        engine.dispose()
        raise
