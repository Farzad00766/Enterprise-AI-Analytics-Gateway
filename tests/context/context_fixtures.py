"""Synthetic, deterministic owning-facade fixtures only; not production authentication."""

from copy import deepcopy
from dataclasses import dataclass
from datetime import timedelta
from types import SimpleNamespace

from eaag_application.context.service import ContextResolver, DenyDelegation
from eaag_application.governance import assemble_candidates
from eaag_application.identity.session_ports import SessionFacts, SessionInputs
from eaag_application.organizations.context_ports import MembershipFacts
from eaag_application.organizations.eligibility import ScopeEligibility
from eaag_domain.context import FactOrigin
from eaag_domain.errors import AuthorizationDenied
from eaag_domain.governance import Role, RoleAssignment, Scope
from eaag_domain.identity import AuthenticatedIdentity, AuthenticationContext, SecretText
from eaag_domain.organizations import MembershipStatus, OrganizationMembership, WorkspaceMembership
from eaag_domain.values import ConcurrencyVersion, ResourceName
from slice_fixtures import ALICE, AT, ORG_A, WS_A


class Tokens:
    number = 0

    def digest(self, value):
        if not isinstance(value, SecretText):
            raise AuthorizationDenied("Authentication failed")
        return "d" * 64

    def identifier(self):
        self.number += 1
        return "synthetic-context-" + str(self.number)


@dataclass
class Clock:
    value: object = AT

    def now(self):
        return self.value


class SyntheticSnapshot:
    origin = FactOrigin.SYNTHETIC

    def __init__(self, store):
        self.store = store

    def __enter__(self):
        self.state = deepcopy(self.store.state)
        self.store.entered += 1
        return self

    def __exit__(self, *args):
        self.store.closed += 1

    def authentication(self, proof):
        self.store.inputs.identity_adapter_digest(proof)
        if not self.state.principal_active or not self.state.session_active:
            raise AuthorizationDenied("Authentication failed")
        return self.state.session

    def membership(self, proof, scope):
        self.authentication(proof)
        value = self.state.memberships.get(scope)
        if value is None:
            raise AuthorizationDenied("Scoped context unavailable")
        return value

    def candidates(self, proof, scope, versions, now):
        principal = self.authentication(proof).identity.principal
        return assemble_candidates(
            principal, scope, versions, self.state.assignments, self.state.roles, now
        )


class SyntheticStore:
    def __init__(self, inputs, state):
        self.inputs, self.state = inputs, state
        self.entered = self.closed = 0

    def begin(self):
        return SyntheticSnapshot(self)

    def close(self):
        pass


def fixture():
    clock = Clock()
    tokens = Tokens()
    inputs = SessionInputs(tokens)
    proof = inputs.bind(SecretText("synthetic-only"))
    orgscope = Scope("organization", ORG_A)
    wsscope = Scope("workspace", ORG_A, WS_A)
    identity = AuthenticatedIdentity(
        ALICE,
        AuthenticationContext(
            "eaag-local-isolated",
            ALICE.principal_id,
            "session-synthetic",
            AT - timedelta(seconds=10),
            AT + timedelta(hours=1),
            ("password",),
            "single-factor",
        ),
    )
    session = SessionFacts(
        identity, ConcurrencyVersion(1), ConcurrencyVersion(1), AT + timedelta(minutes=15)
    )
    member = OrganizationMembership(
        ORG_A, ALICE.principal_id, MembershipStatus.ACTIVE, ConcurrencyVersion(1)
    )
    workspace = WorkspaceMembership(
        ORG_A, WS_A, ALICE.principal_id, MembershipStatus.ACTIVE, ConcurrencyVersion(1)
    )
    memberships = {
        orgscope: MembershipFacts(
            ScopeEligibility(ORG_A, None, ConcurrencyVersion(1), None, True), member, None
        ),
        wsscope: MembershipFacts(
            ScopeEligibility(ORG_A, WS_A, ConcurrencyVersion(1), ConcurrencyVersion(1), True),
            member,
            workspace,
        ),
    }
    roles = (
        Role(
            "synthetic-role",
            ResourceName("Synthetic"),
            orgscope,
            ("membership.manage",),
            ConcurrencyVersion(1),
        ),
        Role(
            "synthetic-work-role",
            ResourceName("Synthetic"),
            wsscope,
            ("workspace.manage",),
            ConcurrencyVersion(1),
        ),
    )
    assignments = (
        RoleAssignment(
            "synthetic-assignment", ALICE, roles[0].role_id, orgscope, ConcurrencyVersion(1)
        ),
        RoleAssignment(
            "synthetic-work-assignment", ALICE, roles[1].role_id, wsscope, ConcurrencyVersion(1)
        ),
    )
    state = SimpleNamespace(
        session=session,
        principal_active=True,
        session_active=True,
        memberships=memberships,
        roles=roles,
        assignments=assignments,
    )
    store = SyntheticStore(inputs, state)
    return SimpleNamespace(
        clock=clock,
        tokens=tokens,
        inputs=inputs,
        proof=proof,
        state=state,
        store=store,
        orgscope=orgscope,
        wsscope=wsscope,
        resolver=ContextResolver(store, clock, tokens, DenyDelegation()),
    )
