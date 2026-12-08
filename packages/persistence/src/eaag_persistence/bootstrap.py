"""Existing Identity state machine plus actual same-connection Governance staging."""

from eaag_domain.errors import AuthorizationDenied
from eaag_domain.values import identifier

from eaag_persistence.identity import IdentityPostgresStore, IdentityPostgresTransaction
from eaag_persistence.platform_grant import InitialPlatformGrant


class AtomicBootstrapTransaction(IdentityPostgresTransaction):
    actual_grant_staged = False

    def stage_initial_platform_grant(self, principal_id: str) -> None:
        identifier(principal_id)
        InitialPlatformGrant(self.run).stage(principal_id)
        self.actual_grant_staged = True

    def complete_bootstrap(self, principal_id: str) -> None:
        if not self.actual_grant_staged:
            raise AuthorizationDenied("Actual Governance grant required")
        super().complete_bootstrap(principal_id)


class AtomicBootstrapStore(IdentityPostgresStore):
    def begin(self) -> AtomicBootstrapTransaction:
        return AtomicBootstrapTransaction(self.engine)
