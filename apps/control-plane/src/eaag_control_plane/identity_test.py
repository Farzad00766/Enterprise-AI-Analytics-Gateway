"""No production authentication, HTTP surface, implicit migration or permissive defaults."""

from eaag_application.coordination.service import ActualInitialGrant
from eaag_application.identity.ports import Clock
from eaag_application.identity.service import LocalIdentityService, PasswordPolicy
from eaag_domain.errors import AuthorizationDenied
from eaag_identity_adapters.security import (
    Argon2Passwords,
    OpaqueTokens,
    SyntheticAdministratorGrant,
    SyntheticSecurity,
)
from eaag_persistence.bootstrap import AtomicBootstrapStore
from eaag_persistence.configuration import TestDatabase, verify_target
from eaag_persistence.identity import IdentityPostgresStore


def compose_identity_test(
    *,
    mode: str,
    database: TestDatabase,
    clock: Clock,
    security: SyntheticSecurity,
    grants: SyntheticAdministratorGrant,
    policy: PasswordPolicy,
) -> LocalIdentityService:
    if mode != "isolated-identity-test" or database.parsed().username != "eaag_s03_identity":
        raise AuthorizationDenied("Production identity composition is disabled")
    engine = database.engine()
    try:
        verify_target(engine, "eaag_s03_identity")
        return LocalIdentityService(
            IdentityPostgresStore(engine),
            Argon2Passwords(),
            OpaqueTokens(),
            clock,
            security,
            security,
            grants,
            policy,
        )
    except BaseException:
        engine.dispose()
        raise


def compose_atomic_bootstrap_test(
    *,
    mode: str,
    database: TestDatabase,
    clock: Clock,
    security: SyntheticSecurity,
    policy: PasswordPolicy,
) -> LocalIdentityService:
    if (
        mode != "isolated-atomic-bootstrap-test"
        or database.parsed().username != "eaag_s03_identity"
    ):
        raise AuthorizationDenied("Production bootstrap composition disabled")
    engine = database.engine()
    try:
        verify_target(engine, "eaag_s03_identity")
        return LocalIdentityService(
            AtomicBootstrapStore(engine),
            Argon2Passwords(),
            OpaqueTokens(),
            clock,
            security,
            security,
            ActualInitialGrant(security),
            policy,
        )
    except BaseException:
        engine.dispose()
        raise
