"""Fixture-only enrollment, separate from the human session resolver."""

from datetime import timedelta
from threading import Lock
from typing import Never

from eaag_domain.context import security_time
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.secrets import WorkloadIdentity
from eaag_domain.values import PrincipalReference

from eaag_application.secrets.ports import Clock


class WorkloadProof:
    """Authority-instance identity, with no portable credential representation."""

    __slots__ = ()

    def __repr__(self) -> str:
        return "WorkloadProof(<redacted>)"

    def __reduce__(self) -> Never:
        raise TypeError("Workload proof cannot be serialized")


class SyntheticWorkloadAuthority:
    def __init__(self, clock: Clock, *, synthetic_only: bool, capacity: int = 32) -> None:
        if synthetic_only is not True or type(capacity) is not int or not 1 <= capacity <= 32:
            raise InvalidValue("Explicit isolated workload enrollment required")
        self._clock = clock
        self._capacity = capacity
        self._enrolled: dict[WorkloadProof, WorkloadIdentity] = {}
        self._revision = 0
        self._lock = Lock()

    def enroll(
        self, principal: PrincipalReference, scope: Scope, audience: str, *, ttl_seconds: int
    ) -> WorkloadProof:
        """Only the isolated composition owner receives this controller."""
        if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 60:
            raise InvalidValue("Invalid isolated workload TTL")
        with self._lock:
            now = self._clock.now()
            security_time(now)
            for key in [key for key, value in self._enrolled.items() if value.expires_at <= now]:
                del self._enrolled[key]
            if len(self._enrolled) >= self._capacity:
                raise DependencyUnavailable("Synthetic workload capacity exhausted")
            if any(value.principal == principal for value in self._enrolled.values()):
                raise InvalidValue("Workload must be revoked before re-enrollment")
            revision = self._revision + 1
            facts = WorkloadIdentity(
                principal, scope, audience, revision, now, now + timedelta(seconds=ttl_seconds)
            )
            proof = WorkloadProof()
            self._enrolled[proof] = facts
            self._revision = revision
            return proof

    def validate(self, proof: object) -> WorkloadIdentity:
        with self._lock:
            identity = self._enrolled.get(proof) if type(proof) is WorkloadProof else None
            if identity is None:
                raise AuthorizationDenied("Workload authority unavailable")
            now = self._clock.now()
            security_time(now)
            identity.require_current_time(now)
            return identity

    def revoke(self, proof: WorkloadProof) -> None:
        with self._lock:
            if type(proof) is WorkloadProof:
                self._enrolled.pop(proof, None)
