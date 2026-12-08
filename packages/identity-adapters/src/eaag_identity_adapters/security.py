"""Maintained password implementation; high-entropy token digesting is NOT password hashing."""

import hashlib
import re
import secrets
from dataclasses import dataclass
from threading import BoundedSemaphore

from argon2 import PasswordHasher, Type, extract_parameters
from argon2.exceptions import Argon2Error
from eaag_application.identity.ports import IdentityTransaction
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.identity import SecretText


class Argon2Passwords:
    def __init__(self) -> None:
        self._hasher = PasswordHasher(
            time_cost=2, memory_cost=19456, parallelism=1, hash_len=32, salt_len=16, type=Type.ID
        )
        self._slots = BoundedSemaphore(2)

    def _input(self, password: SecretText) -> None:
        try:
            valid = (
                isinstance(password, SecretText)
                and 1 <= len(password.value) <= 1024
                and len(password.value.encode("utf-8")) <= 1024
            )
        except UnicodeError:
            valid = False
        if not valid:
            raise InvalidValue("Password input size is invalid")

    def hash(self, password: SecretText) -> SecretText:
        self._input(password)
        if not self._slots.acquire(blocking=False):
            raise DependencyUnavailable("Password adapter capacity unavailable")
        try:
            return SecretText(self._hasher.hash(password.value))
        except Argon2Error:
            raise DependencyUnavailable("Password adapter unavailable") from None
        finally:
            self._slots.release()

    def verify(self, verifier: SecretText, password: SecretText) -> bool:
        self._input(password)
        try:
            if len(verifier.value) > 512:
                return False
            parameters = extract_parameters(verifier.value)
            if (
                parameters.type is not Type.ID
                or parameters.version != 19
                or not 1 <= parameters.time_cost <= 3
                or not 8 <= parameters.memory_cost <= 65536
                or not 1 <= parameters.parallelism <= 4
                or parameters.salt_len < 16
                or parameters.hash_len != 32
            ):
                return False
        except (Argon2Error, ValueError):
            return False
        if not self._slots.acquire(blocking=False):
            raise DependencyUnavailable("Password adapter capacity unavailable")
        try:
            return self._hasher.verify(verifier.value, password.value)
        except Argon2Error:
            return False
        finally:
            self._slots.release()

    def needs_rehash(self, verifier: SecretText) -> bool:
        parameters = extract_parameters(verifier.value)
        # Never downgrade a stronger stored memory/time profile to the candidate minimum.
        return parameters.memory_cost < 19456 or parameters.time_cost < 2


class OpaqueTokens:
    def new(self) -> SecretText:
        return SecretText(secrets.token_urlsafe(32))

    def digest(self, token: SecretText) -> str:
        if (
            not isinstance(token, SecretText)
            or re.fullmatch(r"[A-Za-z0-9_-]{43}", token.value) is None
        ):
            raise AuthorizationDenied("Authentication failed")
        return hashlib.sha256(token.value.encode("ascii")).hexdigest()

    def identifier(self) -> str:
        return "id-" + secrets.token_hex(16)


@dataclass
class SyntheticSecurity:
    """Explicit test-only policy/audit/grant prerequisites; no production guarantees."""

    operator_allowed: bool = False
    audit_available: bool = False
    grant_available: bool = False

    def permit(self, action: str, target: str | None) -> bool:
        return self.operator_allowed is True

    def stage(
        self, transaction: IdentityTransaction, action: str, outcome: str, principal_id: str | None
    ) -> bool:
        if self.audit_available is not True:
            return False
        transaction.synthetic_evidence(action, outcome, principal_id)
        return True


@dataclass
class SyntheticAdministratorGrant:
    available: bool = False

    def stage(self, transaction: IdentityTransaction, principal_id: str) -> bool:
        if self.available is not True:
            return False
        transaction.synthetic_grant(principal_id)
        return True
