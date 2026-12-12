"""Explicit offline fixture adapters. No configuration or external provider access."""

from secrets import token_bytes
from threading import Lock

from eaag_domain.audit import AuditRecord, DualActorAuditEvent
from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_domain.secrets import SecretBinding
from eaag_domain.values import OrganizationId

from eaag_application.audit.ports import WorkspaceOwnership
from eaag_application.secrets.ports import AdmissionStatus, ProviderResult, VersionedAuditAdmission
from eaag_application.testing.audit import MemoryAuditStore


class OsHandleEntropy:
    def token(self) -> bytes:
        return token_bytes(32)


class SyntheticSecretProvider:
    def __init__(self, binding: SecretBinding, *, synthetic_only: bool) -> None:
        if synthetic_only is not True:
            raise InvalidValue("Explicit synthetic configuration required")
        self._binding = binding
        self._lock = Lock()
        self._probes = self._uses = 0
        self.result = ProviderResult.OK

    @property
    def calls(self) -> tuple[int, int]:
        with self._lock:
            return self._probes, self._uses

    def _availability(self, binding: SecretBinding) -> ProviderResult:
        if binding != self._binding:
            if binding.reference.version != self._binding.reference.version:
                return ProviderResult.VERSION_UNAVAILABLE
            return ProviderResult.MISSING
        return self.result

    def probe(self, binding: SecretBinding) -> ProviderResult:
        with self._lock:
            self._probes += 1
            return self._availability(binding)

    def use(self, binding: SecretBinding) -> ProviderResult:
        with self._lock:
            self._uses += 1
            result = self._availability(binding)
            if result is not ProviderResult.OK:
                return result
            # Simulate injecting the synthetic bytes at the final adapter boundary.
            return self._synthetic_connection(b"eaag test plaintext canary 07")

    @staticmethod
    def _synthetic_connection(material: bytes) -> ProviderResult:
        if material == b"eaag test plaintext canary 07":
            return ProviderResult.OK
        return ProviderResult.UNAVAILABLE


class IntegrityAwareAuditAdmission(VersionedAuditAdmission):
    """Synthetic integrity-aware versioned admission for the isolated positive composition.

    The block set stands in for the durable ``audit.integrity_blocks`` latch. Absence of a block
    is never presented as full chain verification; it only models the isolated admission gate and
    the fail-closed behavior when status cannot be established.
    """

    def __init__(
        self,
        store: MemoryAuditStore,
        *,
        blocked_organizations: frozenset[str] = frozenset(),
        fail_status: bool = False,
    ) -> None:
        self._store = store
        self._blocked = set(blocked_organizations)
        self._fail_status = fail_status
        self._lock = Lock()

    @property
    def ownership(self) -> WorkspaceOwnership:
        return self._store

    def block(self, organization_id: OrganizationId) -> None:
        with self._lock:
            self._blocked.add(organization_id.value)

    def unblock(self, organization_id: OrganizationId) -> None:
        # Test-only, never a runtime "clear". Not exposed through the admission protocol.
        with self._lock:
            self._blocked.discard(organization_id.value)

    def is_blocked(self, organization_id: OrganizationId) -> bool:
        with self._lock:
            return organization_id.value in self._blocked

    def _confirm(self, event: DualActorAuditEvent) -> AdmissionStatus:
        if self._fail_status:
            return AdmissionStatus.UNCONFIRMED
        try:
            appended: AuditRecord = self._store.append_versioned_intent(event)
            if appended.event == event and self._store.committed(event.audit_event_id) == appended:
                return AdmissionStatus.CONFIRMED
        except (AuthorizationDenied, InvalidValue):
            return AdmissionStatus.UNCONFIRMED
        return AdmissionStatus.UNCONFIRMED

    def admit(self, event: DualActorAuditEvent) -> AdmissionStatus:
        if type(event) is not DualActorAuditEvent:
            raise InvalidValue("typed-versioned-audit-event-required")
        event.__post_init__()
        organization = event.scope.organization_id
        if organization is None:
            return AdmissionStatus.UNCONFIRMED
        with self._lock:
            status = self._status_locked(organization)
            return self._confirm(event) if status is AdmissionStatus.CONFIRMED else status

    def _status_locked(self, organization_id: OrganizationId) -> AdmissionStatus:
        if self._fail_status:
            return AdmissionStatus.UNCONFIRMED
        if organization_id.value in self._blocked:
            return AdmissionStatus.BLOCKED
        return AdmissionStatus.CONFIRMED

    def check_integrity(self, organization_id: OrganizationId) -> AdmissionStatus:
        with self._lock:
            return self._status_locked(organization_id)

    def terminal(self, event: DualActorAuditEvent) -> AdmissionStatus:
        # Terminal evidence is recordable even in a blocked organization; it is not a new
        # protected provider effect and never clears a block.
        if type(event) is not DualActorAuditEvent:
            raise InvalidValue("typed-versioned-audit-event-required")
        event.__post_init__()
        return self._confirm(event)
