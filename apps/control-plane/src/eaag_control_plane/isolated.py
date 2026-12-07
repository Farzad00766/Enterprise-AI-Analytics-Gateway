"""Explicitly synthetic, non-networked composition; never an operational API host."""

from dataclasses import dataclass
from datetime import datetime

from eaag_application.organizations import CreationService
from eaag_application.testing.memory import MemoryStore, MemoryUnitOfWorkFactory
from eaag_application.testing.security import (
    DeterministicClock,
    DeterministicIdentifiers,
    FakeAuditIntent,
    FakeAuthorization,
    FakeMembershipLookup,
    FakePrincipalLookup,
    FakeSecretAccess,
)
from eaag_domain.errors import AuthorizationDenied
from eaag_domain.values import OrganizationId, WorkspaceId


@dataclass(frozen=True)
class IsolatedComposition:
    service: CreationService
    store: MemoryStore
    units: MemoryUnitOfWorkFactory
    principals: FakePrincipalLookup
    memberships: FakeMembershipLookup
    policy: FakeAuthorization
    audit: FakeAuditIntent
    secrets: FakeSecretAccess


def compose_isolated(
    *,
    mode: str,
    at: datetime,
    organization_ids: tuple[OrganizationId, ...] = (),
    workspace_ids: tuple[WorkspaceId, ...] = (),
) -> IsolatedComposition:
    if mode != "isolated-test":
        raise AuthorizationDenied("Production-enabled composition is unavailable")
    principals = FakePrincipalLookup()
    memberships = FakeMembershipLookup()
    policy = FakeAuthorization()
    audit = FakeAuditIntent()
    secrets = FakeSecretAccess()
    store = MemoryStore()
    units = MemoryUnitOfWorkFactory(store, audit)
    service = CreationService(
        principals,
        memberships,
        policy,
        units,
        DeterministicClock(at),
        DeterministicIdentifiers(organization_ids, workspace_ids),
    )
    return IsolatedComposition(
        service, store, units, principals, memberships, policy, audit, secrets
    )
