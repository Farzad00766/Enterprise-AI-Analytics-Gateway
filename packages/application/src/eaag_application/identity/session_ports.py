"""Identity-owned opaque input binding and minimal read-only session projection."""

from dataclasses import dataclass
from datetime import datetime
from threading import Lock
from typing import Protocol
from weakref import WeakKeyDictionary

from eaag_domain.errors import AuthorizationDenied
from eaag_domain.identity import AuthenticatedIdentity, SecretText
from eaag_domain.values import ConcurrencyVersion

from eaag_application.identity.ports import Tokens


class SessionInput:
    """Opaque in-process credential binding, not verified until authoritative acquisition."""

    __slots__ = ("__weakref__",)


class SessionInputs:
    def __init__(self, tokens: Tokens) -> None:
        self._tokens = tokens
        self._inputs: WeakKeyDictionary[SessionInput, str] = WeakKeyDictionary()
        self._lock = Lock()

    def bind(self, token: SecretText) -> SessionInput:
        digest = self._tokens.digest(token)
        value = SessionInput()
        with self._lock:
            self._inputs[value] = digest
        return value

    def identity_adapter_digest(self, value: SessionInput) -> str:
        # Identity infrastructure only; never part of TenantContext or resolver output.
        if type(value) is not SessionInput:
            raise AuthorizationDenied("Authentication failed")
        with self._lock:
            digest = self._inputs.get(value)
        if digest is None:
            raise AuthorizationDenied("Authentication failed")
        return digest


@dataclass(frozen=True)
class SessionFacts:
    identity: AuthenticatedIdentity
    principal_version: ConcurrencyVersion
    credential_version: ConcurrencyVersion
    valid_until: datetime


class SessionFactsReader(Protocol):
    def authentication(self, value: SessionInput) -> SessionFacts: ...
