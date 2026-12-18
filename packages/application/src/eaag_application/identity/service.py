"""Isolated security orchestration, not a production login/bootstrap endpoint."""

from dataclasses import dataclass, field
from datetime import timedelta

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.identity import (
    AccountStatus,
    AuthenticatedIdentity,
    AuthenticationContext,
    ExternalIdentityReference,
    Principal,
    SecretText,
    Session,
)
from eaag_domain.policy import Effect
from eaag_domain.values import (
    ConcurrencyVersion,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    identifier,
)

from eaag_application.identity.ports import (
    AuthenticationAudit,
    Clock,
    IdentityStore,
    IdentityTransaction,
    InitialAdministratorGrant,
    OIDCVerifier,
    OperatorAuthorization,
    PasswordHasher,
    PrincipalSelfAuthorization,
    Tokens,
)


@dataclass(frozen=True)
class PasswordPolicy:
    blocked: frozenset[str] = field(repr=False)
    minimum: int = 15
    maximum_bytes: int = 1024

    def __post_init__(self) -> None:
        if (
            not self.blocked
            or not isinstance(self.blocked, frozenset)
            or not 15 <= self.minimum <= 256
        ):
            raise InvalidValue("Explicit offline password screening and candidate limits required")
        if not self.minimum <= self.maximum_bytes <= 1024:
            raise InvalidValue("Invalid candidate password size bound")

    def require(self, value: SecretText) -> None:
        try:
            valid = (
                isinstance(value, SecretText)
                and self.minimum <= len(value.value) <= self.maximum_bytes
                and len(value.value.encode("utf-8")) <= self.maximum_bytes
                and value.value not in self.blocked
            )
        except UnicodeError:
            valid = False
        if not valid:
            raise InvalidValue("Password does not meet the configured policy")


@dataclass(frozen=True)
class SessionIssued:
    identity: AuthenticatedIdentity
    token: SecretText = field(repr=False)


class LocalIdentityService:
    def __init__(
        self,
        store: IdentityStore,
        passwords: PasswordHasher,
        tokens: Tokens,
        clock: Clock,
        audit: AuthenticationAudit,
        operator: OperatorAuthorization,
        grants: InitialAdministratorGrant,
        policy: PasswordPolicy,
    ) -> None:
        self.store, self.passwords, self.tokens, self.clock = store, passwords, tokens, clock
        self.audit, self.operator, self.grants, self.policy = audit, operator, grants, policy
        self._dummy = passwords.hash(tokens.new())

    def close(self) -> None:
        self.store.close()

    def _audit(
        self, tx: IdentityTransaction, action: str, outcome: str, principal_id: str | None = None
    ) -> None:
        if self.audit.stage(tx, action, outcome, principal_id) is not True:
            raise DependencyUnavailable("Required authentication audit unavailable")

    def _operator(self, action: str, target: str | None = None) -> None:
        if self.operator.permit(action, target) is not True:
            raise AuthorizationDenied("Operator authorization required")

    def create_local(self, principal: Principal, password: SecretText) -> None:
        self._operator("identity.create", principal.reference.principal_id)
        principal.require_active(human=True)
        self.policy.require(password)
        verifier = self.passwords.hash(password)
        with self.store.begin() as tx:
            tx.create_local(principal, verifier)
            self._audit(tx, "identity.create", "allowed", principal.reference.principal_id)
            tx.commit_isolated()

    def login(
        self, principal_id: str, password: SecretText, *, trusted_origin: str | None = None
    ) -> SessionIssued:
        now = self.clock.now()
        try:
            identifier(principal_id)
            account = principal_id
        except InvalidValue:
            account = "invalid-account"
        # Mandatory global bucket covers missing origin and changing login names.
        keys = [("global", 100), ("account:" + account, 5)]
        if trusted_origin is not None:
            identifier(trusted_origin)  # Internal trusted origin ID, never a forwarded header.
            keys.append(("origin:" + trusted_origin, 20))
        with self.store.begin() as tx:
            permitted = [tx.reserve(key, now, 60, limit) for key, limit in keys]
            self._audit(tx, "identity.login.admission", "allowed" if all(permitted) else "denied")
            tx.commit_isolated()
        if not all(permitted):
            raise AuthorizationDenied("Authentication failed")
        with self.store.begin() as tx:
            principal = tx.principal(account)
            credential = tx.credential(account)
        verifier = credential.verifier if credential is not None else self._dummy
        try:
            verified = self.passwords.verify(verifier, password)
        except InvalidValue:
            verified = False
        eligible = (
            verified
            and principal is not None
            and credential is not None
            and not credential.revoked
            and principal.status is AccountStatus.ACTIVE
            and principal.reference.principal_type is PrincipalType.HUMAN_USER
        )
        if not eligible:
            with self.store.begin() as tx:
                self._audit(tx, "identity.login", "denied")
                tx.commit_isolated()
            raise AuthorizationDenied("Authentication failed")
        assert credential is not None and principal is not None
        upgraded = self.passwords.hash(password) if self.passwords.needs_rehash(verifier) else None
        token = self.tokens.new()
        context = AuthenticationContext(
            "eaag-local-isolated",
            account,
            self.tokens.identifier(),
            now,
            now + timedelta(hours=1),
            ("password",),
            "single-factor",
        )
        with self.store.begin() as tx:
            current = tx.principal(account)
            current_credential = tx.credential(account)
            if (
                current != principal
                or current_credential is None
                or current_credential.revoked
                or current_credential.version != credential.version
            ):
                raise AuthorizationDenied("Authentication failed")
            version = credential.version
            if upgraded is not None:
                tx.replace_password(account, upgraded, version)
                tx.revoke(account)
                version += 1
            tx.add_session(
                Session(
                    account,
                    context,
                    self.tokens.digest(token),
                    version,
                    now + timedelta(minutes=15),
                )
            )
            self._audit(tx, "identity.session.create", "allowed", account)
            tx.commit_isolated()
        return SessionIssued(AuthenticatedIdentity(principal.reference, context), token)

    def validate(self, token: SecretText) -> AuthenticatedIdentity:
        with self.store.begin() as tx:
            principal, session = self._validate_on(tx, token)
            tx.commit_isolated()
        return AuthenticatedIdentity(principal.reference, session.context)

    def _validate_on(
        self, tx: IdentityTransaction, token: SecretText
    ) -> tuple[Principal, Session]:
        """One owning transaction for lifecycle validation and idle renewal."""
        now = self.clock.now()
        digest = self.tokens.digest(token)
        session = tx.session(digest)
        if session is None:
            raise AuthorizationDenied("Authentication failed")
        principal, credential = (
            tx.principal(session.principal_id), tx.credential(session.principal_id),
        )
        if principal is None or credential is None:
            raise AuthorizationDenied("Authentication failed")
        session.require_live(now, principal, credential)
        tx.touch_session(digest, min(session.context.expires_at, now + timedelta(minutes=15)))
        return principal, session

    def authenticate_on(
        self, tx: IdentityTransaction, token: SecretText,
    ) -> AuthenticatedIdentity:
        """Owning Identity participant for a coordinated request transaction.

        Does not commit or grant tenant authority; the outer owner must complete
        canonical Audit and commit the same transaction or roll everything back.
        """
        principal, session = self._validate_on(tx, token)
        return AuthenticatedIdentity(principal.reference, session.context)

    def current_account(
        self, token: SecretText, authorization: PrincipalSelfAuthorization | None
    ) -> Principal:
        """Validated self read, Policy and mandatory Audit under the same port transaction."""
        if authorization is None:
            raise DependencyUnavailable("Policy unavailable")
        with self.store.begin() as tx:
            principal, session = self._validate_on(tx, token)
            identity = AuthenticatedIdentity(principal.reference, session.context)
            decision = authorization.evaluate_current_principal(identity, self.clock.now())
            if decision.effect is not Effect.ALLOW or decision.obligations:
                raise AuthorizationDenied("Self access denied")
            self._audit(tx, "identity.read-self", "allowed", principal.reference.principal_id)
            tx.commit_isolated()
        return principal

    def logout(self, token: SecretText) -> None:
        digest = self.tokens.digest(token)
        with self.store.begin() as tx:
            session = tx.session(digest)
            if session is None:
                raise AuthorizationDenied("Authentication failed")
            tx.revoke(session.principal_id, digest)
            self._audit(tx, "identity.session.revoke", "allowed", session.principal_id)
            tx.commit_isolated()

    def disable(self, principal_id: str) -> None:
        self._operator("identity.disable", principal_id)
        with self.store.begin() as tx:
            principal = tx.principal(principal_id)
            if principal is None:
                raise AuthorizationDenied("Identity operation denied")
            tx.disable(principal.disable(principal.version))
            tx.revoke(principal_id)
            self._audit(tx, "identity.disable", "allowed", principal_id)
            tx.commit_isolated()

    def change_password(
        self, token: SecretText, old_password: SecretText, new_password: SecretText
    ) -> None:
        identity = self.validate(token)
        self._reserve_security_attempt(identity.principal.principal_id)
        self.policy.require(new_password)
        principal_id = identity.principal.principal_id
        with self.store.begin() as tx:
            credential = tx.credential(principal_id)
        if credential is None or not self.passwords.verify(credential.verifier, old_password):
            raise AuthorizationDenied("Authentication failed")
        verifier = self.passwords.hash(new_password)
        with self.store.begin() as tx:
            session = tx.session(self.tokens.digest(token))
            principal, current = tx.principal(principal_id), tx.credential(principal_id)
            if session is None or principal is None or current is None:
                raise AuthorizationDenied("Authentication failed")
            session.require_live(self.clock.now(), principal, current)
            tx.replace_password(principal_id, verifier, credential.version)
            tx.revoke(principal_id)
            self._audit(tx, "identity.password.change", "allowed", principal_id)
            tx.commit_isolated()

    def arm(self, kind: str, target: str | None = None) -> SecretText:
        if kind not in {"bootstrap", "recovery"}:
            raise InvalidValue("Unsupported capability purpose")
        self._operator("identity." + kind + ".arm", target)
        token = self.tokens.new()
        with self.store.begin() as tx:
            if kind == "bootstrap" and (target is not None or tx.initialized()):
                raise AuthorizationDenied("Bootstrap unavailable")
            if kind == "recovery":
                principal = tx.principal(target or "")
                if principal is None:
                    raise AuthorizationDenied("Recovery unavailable")
                principal.require_active(human=True)
            tx.arm(
                kind, self.tokens.digest(token), target, self.clock.now() + timedelta(minutes=10)
            )
            self._audit(tx, "identity." + kind + ".arm", "allowed", target)
            tx.commit_isolated()
        return token

    def cancel(self, kind: str, token: SecretText) -> None:
        self._operator("identity.capability.revoke")
        with self.store.begin() as tx:
            tx.cancel(kind, self.tokens.digest(token))
            self._audit(tx, "identity.capability.revoke", "allowed")
            tx.commit_isolated()

    def bootstrap(
        self, capability: SecretText, principal_id: str, name: ResourceName, password: SecretText
    ) -> Principal:
        self._reserve_security_attempt("bootstrap")
        self.policy.require(password)
        principal = Principal(
            PrincipalReference(principal_id, PrincipalType.HUMAN_USER),
            name,
            AccountStatus.ACTIVE,
            ConcurrencyVersion(1),
        )
        verifier = self.passwords.hash(password)
        with self.store.begin() as tx:
            if tx.initialized():
                raise AuthorizationDenied("Bootstrap unavailable")
            tx.consume("bootstrap", self.tokens.digest(capability), self.clock.now())
            tx.create_local(principal, verifier)
            if self.grants.stage(tx, principal_id) is not True:
                raise DependencyUnavailable("Initial administrator grant unavailable")
            tx.complete_bootstrap(principal_id)
            self._audit(tx, "identity.bootstrap.complete", "allowed", principal_id)
            tx.commit_isolated()
        return principal

    def recover(self, capability: SecretText, password: SecretText) -> None:
        self._reserve_security_attempt("recovery")
        self.policy.require(password)
        verifier = self.passwords.hash(password)
        with self.store.begin() as tx:
            target = tx.consume("recovery", self.tokens.digest(capability), self.clock.now())
            principal, credential = tx.principal(target or ""), tx.credential(target or "")
            if principal is None or credential is None:
                raise AuthorizationDenied("Recovery unavailable")
            principal.require_active(human=True)
            tx.replace_password(principal.reference.principal_id, verifier, credential.version)
            tx.revoke(principal.reference.principal_id)
            self._audit(
                tx, "identity.recovery.complete", "allowed", principal.reference.principal_id
            )
            tx.commit_isolated()

    def external_identity(
        self,
        verifier: OIDCVerifier,
        response: SecretText,
        state: SecretText,
        nonce: SecretText,
        pkce: SecretText,
    ) -> Principal:
        reference = verifier.verify(response, state, nonce, pkce)
        if not isinstance(reference, ExternalIdentityReference):
            raise AuthorizationDenied("Authentication failed")
        with self.store.begin() as tx:
            principal = tx.external(reference)
            if principal is None:
                raise AuthorizationDenied("Authentication failed")
            principal.require_active()
        return principal  # No session, membership, provisioning or claim-to-role mapping.

    def _reserve_security_attempt(self, account: str) -> None:
        now = self.clock.now()
        with self.store.begin() as tx:
            allowed = [
                tx.reserve("global-security", now, 60, 100),
                tx.reserve("security-account:" + account, now, 60, 10),
            ]
            self._audit(tx, "identity.security.admission", "allowed" if all(allowed) else "denied")
            tx.commit_isolated()
        if not all(allowed):
            raise AuthorizationDenied("Authentication failed")
