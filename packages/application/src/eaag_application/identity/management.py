"""P01 commands over owning Identity/Organization transaction participants.

One mutation per request. No implicit membership/role provisioning, protected
read hydration, HTTP types, persistence imports or password-bearing receipts.
"""

import hashlib
import json
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol

from eaag_application.identity.directory import DirectoryQuery, IdentityDirectory
from eaag_domain.errors import AuthorizationDenied, ConcurrencyConflict, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.identity import AccountStatus, IdentityPreferences, SecretText
from eaag_domain.organizations import MembershipStatus
from eaag_domain.policy import Effect, Evaluation
from eaag_domain.values import ConcurrencyVersion, OrganizationId, ResourceName, WorkspaceId, identifier


IDENTITY_WRITES = frozenset({
    "identity.create", "identity.update", "identity.suspend", "identity.reactivate",
    "identity.sessions.revoke",
})
MEMBER_WRITES = frozenset({
    "membership.add", "membership.suspend", "membership.reactivate", "membership.revoke",
})


def parse_scope(value):
    if type(value) is not dict or set(value) - {"type", "organizationId", "workspaceId"}:
        raise InvalidValue("Explicit scope required")
    kind = value.get("type")
    if type(kind) is not str:
        raise InvalidValue("Explicit scope type required")
    expected = {
        "platform": {"type"}, "organization": {"type", "organizationId"},
        "workspace": {"type", "organizationId", "workspaceId"},
    }.get(kind)
    if expected is None or set(value) != expected:
        raise InvalidValue("Invalid scope")
    return Scope(
        kind,
        OrganizationId(value["organizationId"]) if "organizationId" in value else None,
        WorkspaceId(value["workspaceId"]) if "workspaceId" in value else None,
    )


def scope_contract(scope):
    value = {"type": scope.kind}
    if scope.organization_id is not None:
        value["organizationId"] = scope.organization_id.value
    if scope.workspace_id is not None:
        value["workspaceId"] = scope.workspace_id.value
    return value


def authority_action(action, scope):
    if action in MEMBER_WRITES or action in {"membership.read", "membership.scopes.read"}:
        if scope.kind not in {"organization", "workspace"}:
            raise InvalidValue("Membership scope required")
        return "membership.manage" if scope.kind == "organization" else "workspace.membership.manage"
    if action in {"identity.list", "identity.read", "identity.activity.read"} and scope.kind == "organization":
        return "organization." + action
    if scope.kind != "platform":
        raise AuthorizationDenied("Platform identity authority required")
    if action not in IDENTITY_WRITES | {"identity.list", "identity.read", "identity.sessions.read", "identity.activity.read"}:
        raise InvalidValue("Unsupported identity action")
    return action


@dataclass(frozen=True)
class IdentityCommand:
    operation_id: str
    action: str
    scope: Scope
    target: str
    expected: ConcurrencyVersion | None
    display_name: ResourceName | None = None
    session_id: str | None = None
    preferences: IdentityPreferences | None = None

    def __post_init__(self):
        identifier(self.operation_id)
        identifier(self.target)
        if not isinstance(self.scope, Scope):
            raise InvalidValue("Typed command scope required")
        if self.action not in IDENTITY_WRITES | MEMBER_WRITES:
            raise InvalidValue("Unsupported identity mutation")
        authority_action(self.action, self.scope)
        initial = self.action in {"identity.create", "membership.add"}
        if initial != (self.expected is None):
            raise InvalidValue("Expected revision required except for creation")
        if self.expected is not None and not isinstance(self.expected, ConcurrencyVersion):
            raise InvalidValue("Typed expected revision required")
        named = self.action in {"identity.create", "identity.update"}
        if named != isinstance(self.display_name, ResourceName):
            raise InvalidValue("Supported display name required")
        if self.preferences is not None and (not named or not isinstance(self.preferences, IdentityPreferences)):
            raise InvalidValue("Regional preferences apply only to profile operations")
        if (self.action == "identity.sessions.revoke") != (self.session_id is not None):
            raise InvalidValue("Explicit session target required")
        if self.session_id is not None:
            identifier(self.session_id)

    def fingerprint(self):
        # Excludes password/verifier: a duplicate request key never reapplies a
        # password, including when a client accidentally supplies a different one.
        value = {
            "fingerprintVersion": "iam-p01-nonsecret-v2",
            "action": self.action, "scope": scope_contract(self.scope), "target": self.target,
            "expectedVersion": self.expected.value if self.expected else None,
            "displayName": self.display_name.value if self.display_name else None,
            "sessionId": self.session_id,
            "preferences": (
                {"locale": self.preferences.locale, "timezone": self.preferences.timezone.value}
                if self.preferences else None
            ),
        }
        return hashlib.sha256(json.dumps(value, sort_keys=True).encode("utf-8")).hexdigest()


class IdentityManagementStore(Protocol):
    def begin(self, authentication: SecretText): ...


class IdentityManagement:
    def __init__(self, store: IdentityManagementStore, identity_service):
        self.store, self.identity_service = store, identity_service
        self.directory = IdentityDirectory(store)

    @contextmanager
    def transaction(self, authentication, action, scope):
        try:
            with self.store.begin(authentication) as tx:
                yield tx
        except AuthorizationDenied:
            # The mutation root has exited/rolled back before a denial is
            # recorded. Never commit denied staged business state just to Audit.
            with self.store.begin(authentication) as denial:
                denial.deny(action)
            raise

    @staticmethod
    def require(tx, action, scope):
        decision = tx.decide(authority_action(action, scope), scope)
        if (
            not isinstance(decision, Evaluation) or decision.effect is not Effect.ALLOW
            or decision.obligations or decision.composition is not None
        ):
            raise AuthorizationDenied("Identity operation unavailable")

    def discover(self, authentication, scope, query: DirectoryQuery):
        page = self.directory.discover(authentication, scope, query)
        return {
            "scope": scope_contract(page.scope), "total": page.total,
            "offset": page.offset, "limit": page.limit,
            "items": [{
                "principalId": item.principal.principal_id,
                "displayName": item.display_name.value,
                "identityStatus": item.identity_status.value,
                "version": item.identity_version.value,
                "membershipStatus": item.membership_status.value if item.membership_status else None,
                "membershipVersion": item.membership_version.value if item.membership_version else None,
            } for item in page.items],
        }

    def read(self, authentication, scope, target, kind="identity.read"):
        identifier(target)
        with self.transaction(authentication, kind, scope) as tx:
            self.require(tx, kind, scope)
            result = tx.iam_read(scope, target, kind)
            audit_action = (
                "organization.identity.read" if kind == "identity.read" and scope.kind == "organization"
                else "organization.identity.activity.read"
                if kind == "identity.activity.read" and scope.kind == "organization"
                else kind
            )
            tx.iam_audit(audit_action, scope, target)
            tx.commit()
            return result

    def membership_scopes(self, authentication, scope, target, query: DirectoryQuery):
        identifier(target)
        if scope.kind != "organization" or not isinstance(query, DirectoryQuery):
            raise InvalidValue("Organization selector scope and bounded query required")
        with self.transaction(authentication, "membership.scopes.read", scope) as tx:
            self.require(tx, "membership.scopes.read", scope)
            result = tx.iam_membership_scopes(scope, target, query)
            tx.iam_audit("membership.scopes.read", scope, target)
            tx.commit()
            return result

    def reconcile(self, authentication, scope, operation_id, action):
        identifier(operation_id)
        with self.transaction(authentication, action, scope) as tx:
            self.require(tx, action, scope)
            receipt = tx.id_management_receipt(operation_id)
            if receipt is None or receipt["scope"] != scope_contract(scope) or receipt["action"] != action:
                # Not-found is not evidence that an earlier timed-out write rolled back.
                raise AuthorizationDenied("Operation outcome unavailable; do not retry blindly")
            result = {k: v for k, v in receipt.items() if k != "fingerprint"}
            tx.iam_audit("identity.operation.read", scope, operation_id, kind="operation")
            tx.commit()
            return result

    def execute(self, authentication, command: IdentityCommand, password: SecretText | None = None):
        if not isinstance(command, IdentityCommand):
            raise InvalidValue("Typed identity command required")
        verifier = None
        if command.action == "identity.create":
            # Authorize before hashing; reauthorize under the mutation transaction.
            with self.transaction(authentication, command.action, command.scope) as tx:
                self.require(tx, command.action, command.scope)
                previous = tx.id_management_receipt(command.operation_id)
                if previous is not None:
                    if previous["fingerprint"] != command.fingerprint():
                        raise ConcurrencyConflict("Operation key already used")
                    tx.iam_audit("identity.operation.read", command.scope, command.operation_id, kind="operation")
                    tx.commit()
                    # Credential material is not a request-equality oracle. A
                    # completed creation is never rehashed, reapplied or reset.
                    return {k: v for k, v in previous.items() if k != "fingerprint"}
            if not isinstance(password, SecretText):
                raise InvalidValue("Local provisioning password required")
            self.identity_service.policy.require(password)
            verifier = self.identity_service.passwords.hash(password)
        elif password is not None:
            raise InvalidValue("Password is not supported by this operation")
        with self.transaction(authentication, command.action, command.scope) as tx:
            self.require(tx, command.action, command.scope)
            previous = tx.id_management_receipt(command.operation_id)
            if previous is not None:
                if previous["fingerprint"] != command.fingerprint():
                    raise ConcurrencyConflict("Operation key already used")
                tx.iam_audit("identity.operation.read", command.scope, command.operation_id, kind="operation")
                tx.commit()
                return {k: v for k, v in previous.items() if k != "fingerprint"}
            version = tx.iam_mutate(command, verifier)
            receipt = {
                "operationId": command.operation_id, "action": command.action,
                "scope": scope_contract(command.scope), "principalId": command.target,
                "version": version, "outcome": "committed",
                "fingerprint": command.fingerprint(),
            }
            tx.save_id_management_receipt(command.operation_id, receipt)
            tx.iam_audit(command.action, command.scope, command.target)
            tx.commit()
            # Sole post-commit operation is projection of the already-built receipt.
            return {k: v for k, v in receipt.items() if k != "fingerprint"}
