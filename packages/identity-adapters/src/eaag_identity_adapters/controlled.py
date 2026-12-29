"""Explicit single-process development IdentityStore. No disk/database/restart durability.

Real LocalIdentityService owns password/session/bootstrap invariants. Copy-on-write
transactions serialize state and canonical audit admission; no canned login results.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from threading import RLock

from eaag_application.audit.service import AuditService
from eaag_application.coordination.service import ActualInitialGrant
from eaag_application.identity.service import LocalIdentityService, PasswordPolicy
from eaag_application.testing.audit import MemoryAuditStore
from eaag_domain.audit import ActorResolution, AuditEvent, EventType, Outcome
from eaag_domain.errors import AuthorizationDenied, ConcurrencyConflict, DependencyUnavailable
from eaag_domain.governance import Role, RoleAssignment, Scope
from eaag_domain.identity import Credential
from eaag_domain.values import ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName

from eaag_identity_adapters.security import Argon2Passwords, OpaqueTokens

REQUEST = ContextVar("fp004_request", default="controlled-bootstrap")
OPERATOR = ContextVar("fp004_operator", default=False)


class Clock:
    def now(self):
        return datetime.now(UTC)


@dataclass
class State:
    principals: dict = field(default_factory=dict, repr=False)
    credentials: dict = field(default_factory=dict, repr=False)
    sessions: dict = field(default_factory=dict, repr=False)
    windows: dict = field(default_factory=dict, repr=False)
    capabilities: dict = field(default_factory=dict, repr=False)
    initial_assignment: RoleAssignment | None = None
    initialized: bool = False
    management_receipts: dict = field(default_factory=dict, repr=False)


class ControlledStore:
    def __init__(self, *, mode, clock, max_records=1024):
        if mode != "controlled-development":
            raise AuthorizationDenied("Controlled identity only")
        self.lock = RLock()
        self.state = State()
        self.closed = False
        self.audit_available = True
        self.max_records = max_records
        self.clock = clock
        # Reuse the canonical Audit foundation's controlled synthetic partition.
        # No delivery worker or external durable-audit claim.
        self.audit = MemoryAuditStore(max_pending=4096)
        tokens = OpaqueTokens()
        self.audit_service = AuditService(self.audit, self.audit, self.audit, tokens, clock)

    def begin(self):
        return Transaction(self)

    def runtime_ready(self):
        return not self.closed and self.audit_available

    def close(self):
        with self.lock:
            self.closed = True
            self.state = State()


class Transaction:
    def __init__(self, store):
        self.store = store
        self.active = False
        self.finished = False
        self.events = []

    def __enter__(self):
        self.store.lock.acquire()
        if self.store.closed:
            self.store.lock.release()
            raise DependencyUnavailable("Identity unavailable")
        self.state = deepcopy(self.store.state)
        self.active = True
        return self

    def __exit__(self, *_):
        self.active = False
        self.store.lock.release()

    def principal(self, key):
        return self.state.principals.get(key)

    def principals(self):
        return tuple(self.state.principals.values())

    def management_activity(self, scope, principal_id, authentication_digest):
        return self.store.audit.identity_activity(scope, principal_id)

    def save_principal(self, principal, expected):
        current = self.principal(principal.reference.principal_id)
        if (
            current is None or current.reference != principal.reference
            or current.version.value != expected or principal.version.value != expected + 1
        ):
            raise ConcurrencyConflict("Principal version conflict")
        if current.status != principal.status:
            grant = self.state.initial_assignment
            if grant is not None and grant.principal == principal.reference:
                raise AuthorizationDenied("Platform administrator replacement is unavailable")
        self.state.principals[principal.reference.principal_id] = principal

    def sessions_for(self, principal_id):
        return tuple(s for s in self.state.sessions.values() if s.principal_id == principal_id)

    def revoke_session_id(self, principal_id, session_id):
        for digest, session in tuple(self.state.sessions.items()):
            if session.principal_id == principal_id and session.context.session_id == session_id:
                self.state.sessions[digest] = replace(session, revoked=True)
                return
        raise AuthorizationDenied("Session unavailable")

    def management_receipt(self, actor_id, operation_id):
        return deepcopy(self.state.management_receipts.get((actor_id, operation_id)))

    def save_management_receipt(self, actor_id, operation_id, receipt):
        key = (actor_id, operation_id)
        if key in self.state.management_receipts:
            raise ConcurrencyConflict("Operation already recorded")
        if len(self.state.management_receipts) >= self.store.max_records:
            raise DependencyUnavailable("Receipt capacity unavailable")
        self.state.management_receipts[key] = deepcopy(receipt)

    def initial_platform_assignment(self):
        return self.state.initial_assignment

    def external(self, _):
        return None  # External identities are not enrolled in this profile.

    def credential(self, key):
        return self.state.credentials.get(key)

    def create_local(self, principal, verifier):
        key = principal.reference.principal_id
        if key in self.state.principals or len(self.state.principals) >= self.store.max_records:
            raise ConcurrencyConflict("Identity unavailable")
        principal.require_active(human=True)
        self.state.principals[key] = principal
        self.state.credentials[key] = Credential(key, verifier)

    def replace_password(self, key, verifier, expected):
        credential = self.credential(key)
        if credential is None or credential.version != expected:
            raise ConcurrencyConflict("Credential changed")
        self.state.credentials[key] = Credential(key, verifier, expected + 1)

    def disable(self, principal):
        key = principal.reference.principal_id
        grant = self.state.initial_assignment
        if grant is not None and grant.principal.principal_id == key:
            raise AuthorizationDenied("Platform administrator replacement is unavailable")
        current = self.principal(key)
        if current is None or principal.version.value != current.version.value + 1:
            raise ConcurrencyConflict("Account changed")
        self.state.principals[key] = principal

    def bind_external(self, *_):
        raise AuthorizationDenied("External identity unavailable")

    def session(self, digest):
        return self.state.sessions.get(digest)

    def add_session(self, session):
        if session.digest in self.state.sessions:
            raise ConcurrencyConflict("Session exists")
        if len(self.state.sessions) >= self.store.max_records:
            raise DependencyUnavailable("Session capacity")
        self.state.sessions[session.digest] = session

    def touch_session(self, digest, expiry):
        self.state.sessions[digest] = replace(self.state.sessions[digest], idle_expires_at=expiry)

    def revoke(self, key, digest=None):
        for token_hash, session in tuple(self.state.sessions.items()):
            if session.principal_id == key and (digest is None or token_hash == digest):
                self.state.sessions[token_hash] = replace(session, revoked=True)

    def reserve(self, key, now, window, maximum):
        # Match accepted SQL fixed-window admission; success never clears a bucket.
        for bucket, (started, _) in tuple(self.state.windows.items()):
            if now >= started + timedelta(seconds=window):
                del self.state.windows[bucket]
        if key not in self.state.windows and len(self.state.windows) >= self.store.max_records:
            return False
        started, attempts = self.state.windows.get(key, (now, 0))
        if attempts >= maximum:
            return False
        self.state.windows[key] = (started, attempts + 1)
        return True

    def initialized(self):
        return self.state.initialized

    def arm(self, kind, digest, target, expires_at):
        self.state.capabilities[kind] = (digest, target, expires_at)

    def consume(self, kind, digest, now):
        proof = self.state.capabilities.get(kind)
        if proof is None or proof[0] != digest or now >= proof[2]:
            raise AuthorizationDenied("Capability denied")
        del self.state.capabilities[kind]
        return proof[1]

    def cancel(self, kind, digest):
        if self.state.capabilities.get(kind, (None,))[0] == digest:
            del self.state.capabilities[kind]

    def stage_initial_platform_grant(self, principal_id):
        # Exact fixed Governance-owned initial role, not a universal administrator.
        if self.state.initial_assignment is not None:
            raise AuthorizationDenied("Bootstrap closed")
        role = Role(
            "candidate-initial-platform", ResourceName("Controlled initial platform role"),
            Scope("platform"), ("organization.create",), ConcurrencyVersion(1),
        )
        self.state.initial_assignment = RoleAssignment(
            "candidate-initial-assignment",
            PrincipalReference(principal_id, PrincipalType.HUMAN_USER),
            role.role_id, role.scope, ConcurrencyVersion(1),
        )

    def complete_bootstrap(self, key):
        grant = self.state.initial_assignment
        if self.state.initialized or grant is None or grant.principal.principal_id != key:
            raise AuthorizationDenied("Actual initial binding required")
        self.state.initialized = True

    def synthetic_evidence(self, *_):
        raise AuthorizationDenied("Use canonical Audit participant")

    def synthetic_grant(self, *_):
        raise AuthorizationDenied("Use actual Governance participant")

    def commit_isolated(self):
        if not self.active or self.finished or not self.store.audit_available:
            raise DependencyUnavailable("Security transaction unavailable")
        # Identity stages one event; coordinated management stages a bounded batch.
        # The canonical writer publishes the whole chain or nothing at saturation.
        if len(self.events) > 1:
            self.store.audit.append_atomic_intents(tuple(self.events))
        else:
            for event in self.events:
                self.store.audit_service.append_intent(event)
        self.store.state = self.state
        self.finished = True

    def stage_audit(self, event):
        if not self.active or self.finished or not self.store.audit_available:
            return False
        event.__post_init__()
        self.events.append(event)
        return True


class SecurityParticipant:
    def __init__(self, clock, tokens):
        self.clock, self.tokens = clock, tokens

    def permit(self, action, target):
        return OPERATOR.get() is True and action in {
            "identity.bootstrap.arm", "identity.coordinated.bootstrap",
            "identity.disable", "identity.create",
            "organization.initial-administration",
            "identity.management.enroll", "identity.subject.admit",
        }

    def stage(self, tx, action, outcome, principal_id):
        principal = (
            PrincipalReference(principal_id, PrincipalType.HUMAN_USER)
            if principal_id is not None else None
        )
        if principal is None and outcome == "allowed":
            # Attribute internal admission/arming to the local executor, never the
            # unauthenticated supplied login ID. No authorization derives from it.
            principal = PrincipalReference("fp004-local-executor", PrincipalType.RUNTIME_IDENTITY)
        # Before authentication no caller-supplied identifier becomes an audit actor.
        event = AuditEvent(
            self.tokens.identifier(),
            EventType.RESOURCE_READ if action == "identity.read-self" else EventType.AUTHENTICATION,
            self.clock.now(),
            Scope("platform"), action,
            Outcome.SUCCEEDED if outcome == "allowed" else Outcome.DENIED,
            "controlled-identity", "req-" + REQUEST.get(), "req-" + REQUEST.get(), "internal",
            ActorResolution.AUTHENTICATED if principal else ActorResolution.UNRESOLVED,
            principal=principal,
        )
        return tx.stage_audit(event) is True


@contextmanager
def operator_channel():
    token = OPERATOR.set(True)
    try:
        yield
    finally:
        OPERATOR.reset(token)


def compose(*, mode="controlled-development", clock=None, store=None):
    if mode != "controlled-development":
        raise AuthorizationDenied("Controlled identity only")
    clock = clock or Clock()
    store = store if store is not None else ControlledStore(mode=mode, clock=clock)
    tokens = OpaqueTokens()
    participant = SecurityParticipant(clock, tokens)
    service = LocalIdentityService(
        store, Argon2Passwords(), tokens, clock, participant, participant,
        ActualInitialGrant(participant),
        PasswordPolicy(frozenset({"password", "password123456789", "123456789012345"})),
    )
    return service, store, participant
