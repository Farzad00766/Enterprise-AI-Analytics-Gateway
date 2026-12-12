"""Single-process broker candidate for the explicit synthetic fixture boundary."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum
from hashlib import sha256
from threading import Lock
from typing import Never, Protocol

from eaag_domain.audit import (
    ActorResolution,
    ActorRole,
    AuditActor,
    AuditEvent,
    AuditRecord,
    AuditResource,
    DualActorAuditEvent,
    EventType,
)
from eaag_domain.audit import Outcome as AuditOutcome
from eaag_domain.context import FactOrigin, ResolvedTenantContext
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.policy import Decision, Effect
from eaag_domain.secrets import SecretBinding, SecretOperation, SecretPurpose
from eaag_domain.values import PrincipalReference

from eaag_application.secrets.ports import (
    AccessPhase,
    AdmissionStatus,
    Clock,
    DualActorAuditIntent,
    HandleEntropy,
    ProviderResult,
    SecretAuthorization,
    SecretPermit,
    SecretProvider,
    VersionedAuditAdmission,
)


class AuditIntent(Protocol):
    def append_intent(self, event: AuditEvent) -> AuditRecord: ...
    def committed(self, audit_event_id: str) -> AuditRecord | None: ...


class AuditReferences(Protocol):
    def audit_event_id(self) -> str: ...


class SecretOutcomeUncertain(DependencyUnavailable):
    """Credential use may have occurred. The handle is spent."""


class SecretHandle:
    """Opaque bearer input. The ledger only sees its verifier."""

    __slots__ = ("__token",)
    __token: bytes

    def __init__(self, token: bytes) -> None:
        if type(token) is not bytes or len(token) != 32:
            raise InvalidValue("Invalid secret handle")
        object.__setattr__(self, "_SecretHandle__token", token)

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError("Secret handle is immutable")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("Secret handle is immutable")

    def __repr__(self) -> str:
        return "SecretHandle(<redacted>)"

    def __reduce__(self) -> Never:
        raise TypeError("Secret handles cannot be serialized")

    def _verifier(self) -> bytes:
        return sha256(self.__token).digest()


class _Status(StrEnum):
    ACTIVE = "active"
    CONSUMED = "consumed"
    REVOKED = "revoked"


@dataclass(frozen=True, slots=True)
class _HandleRecord:
    issue: SecretPermit
    issued_at: datetime
    expires_at: datetime
    status: _Status = _Status.ACTIVE


class RevocationState(StrEnum):
    """Closed result distinguishing completed local revocation from confirmed durable evidence."""

    REVOKED_AUDITED = "revoked-audit-confirmed"
    REVOKED_UNAUDITED = "revoked-audit-unconfirmed"
    ALREADY_INACTIVE = "already-inactive"
    UNKNOWN = "unknown-or-inaccessible"
    DENIED = "authorization-denied"
    AUTHORITY_UNAVAILABLE = "authority-unavailable"
    LOST_TO_CONSUMPTION = "revocation-lost-to-consumption"


@dataclass(frozen=True, slots=True)
class RevocationOutcome:
    """Typed revocation result. Never exposes handle tokens or foreign existence."""

    state: RevocationState
    correlation_id: str | None = None
    audit_status: AdmissionStatus | None = None
    policy_audit_confirmed: bool | None = None
    reconciliation_recorded: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.state, RevocationState):
            raise InvalidValue("invalid-revocation-outcome")
        if self.correlation_id is not None:
            from eaag_domain.values import identifier

            identifier(self.correlation_id)


@dataclass(frozen=True, slots=True)
class _ReconciliationRecord:
    """Bounded sanitized local evidence for a completed revocation lacking durable Audit."""

    correlation_id: str
    organization_id: str
    workspace_id: str | None
    local_time: datetime
    failure_category: str
    recorded_at: datetime
    requester: PrincipalReference
    workload: PrincipalReference | None


class IsolatedSecretBroker:
    """One exact synthetic source-read binding and one enrolled in-process workload proof."""

    def __init__(
        self,
        binding: SecretBinding,
        workload_proof: object,
        authority: SecretAuthorization,
        provider: SecretProvider,
        audit: AuditIntent,
        references: AuditReferences,
        clock: Clock,
        entropy: HandleEntropy,
        *,
        capacity: int = 128,
        dual_actor_audit: DualActorAuditIntent | None = None,
        protected_admission: VersionedAuditAdmission | None = None,
        scripted_unit_test: bool = False,
    ) -> None:
        if (
            type(binding) is not SecretBinding
            or binding.reference.scope.kind not in {"organization", "workspace"}
            or binding.reference.purpose is not SecretPurpose.SOURCE_READ
            or binding.operation is not SecretOperation.CONNECT_READ_ONLY
            or workload_proof is None
            or type(capacity) is not int
            or not 1 <= capacity <= 128
            or type(scripted_unit_test) is not bool
            or (
                scripted_unit_test
                and (dual_actor_audit is not None or protected_admission is not None)
            )
            or (
                not scripted_unit_test
                and (dual_actor_audit is not None) == (protected_admission is not None)
            )
        ):
            raise InvalidValue("Unsupported isolated secret configuration")
        self._binding = binding
        self._workload_proof = workload_proof
        self._authority = authority
        self._provider = provider
        self._audit = audit
        self._dual_actor_audit = dual_actor_audit
        self._protected_admission = protected_admission
        self._references = references
        self._clock = clock
        self._entropy = entropy
        self._capacity = capacity
        self._records: dict[bytes, _HandleRecord] = {}
        self._admitting: set[bytes] = set()
        self._reconciliation: list[_ReconciliationRecord] = []
        self._lock = Lock()

    def _authorize(
        self, authentication: object, proof: object, binding: SecretBinding, phase: AccessPhase
    ) -> SecretPermit:
        if proof is not self._workload_proof or type(binding) is not SecretBinding:
            raise AuthorizationDenied("Secret access unavailable")
        if binding != self._binding:
            raise AuthorizationDenied("Secret access unavailable")
        try:
            permit = self._authority.authorize(authentication, proof, self._binding, phase)
        except DependencyUnavailable:
            raise DependencyUnavailable("Secret authority unavailable") from None
        except Exception:
            pass
        else:
            if (
                type(permit) is SecretPermit
                and type(permit.context) is ResolvedTenantContext
                and type(permit.decision) is Decision
                and permit.context.origin is FactOrigin.SYNTHETIC
                and permit.context.scope == binding.reference.scope
                and permit.context.correlation_id == permit.decision.correlation_id
                and permit.context.resolved_at <= permit.decision.evaluated_at
                and permit.decision.result.effect is Effect.ALLOW
                and not permit.decision.result.obligations
                and (permit.workload is not None)
                == (self._dual_actor_audit is not None or self._protected_admission is not None)
                and self._valid_workload(permit, binding)
            ):
                self._require_current(permit, self._clock.now())
                return permit
        raise AuthorizationDenied("Secret access unavailable")

    @staticmethod
    def _valid_workload(permit: SecretPermit, binding: SecretBinding) -> bool:
        workload, decision = permit.workload, permit.workload_decision
        if workload is None or decision is None:
            return workload is None and decision is None
        return (
            workload.scope == binding.reference.scope
            and workload.audience == binding.audience
            and decision.result.effect is Effect.ALLOW
            and not decision.result.obligations
            and decision.correlation_id == permit.context.correlation_id
        )

    @staticmethod
    def _require_current(permit: SecretPermit, now: datetime) -> None:
        permit.context.require_current_time(now)
        if not permit.decision.evaluated_at <= now < permit.decision.expires_at:
            raise AuthorizationDenied("Secret access unavailable")
        if permit.workload is not None and permit.workload_decision is not None:
            permit.workload.require_current_time(now)
            decision = permit.workload_decision
            if not decision.evaluated_at <= now < decision.expires_at:
                raise AuthorizationDenied("Secret access unavailable")

    def _record(
        self,
        permit: SecretPermit,
        phase: AccessPhase,
        reason: str,
        outcome: AuditOutcome,
        *,
        admission: bool = False,
    ) -> None:
        if self._protected_admission is not None:
            self._record_versioned(permit, phase, reason, outcome, admission)
            return
        try:
            context, decision = permit.context, permit.decision
            reference = self._binding.reference
            resource = (
                AuditResource(reference.secret_id, "secret-binding", reference.version)
                if permit.workload is None
                else AuditResource(
                    self._binding.target.resource_id,
                    self._binding.target_kind,
                    self._binding.target.revision,
                )
            )
            event = AuditEvent(
                self._references.audit_event_id(),
                EventType.SECRET_ACCESS,
                self._clock.now(),
                context.scope,
                f"secret.source-read.{phase.value}",
                outcome,
                reason,
                context.request_id,
                context.correlation_id,
                "security",
                ActorResolution.AUTHENTICATED,
                principal=context.identity.principal,
                resource=resource,
                policy_decision_id=decision.decision_id,
            )
            if permit.workload is not None:
                if (
                    self._dual_actor_audit is not None
                    and self._dual_actor_audit.confirm(event, permit.workload) is True
                ):
                    return
            elif self._dual_actor_audit is None:
                accepted = self._audit.append_intent(event)
                if (
                    type(accepted) is AuditRecord
                    and accepted.event == event
                    and self._audit.committed(event.audit_event_id) == accepted
                ):
                    return
        except Exception:
            pass
        raise DependencyUnavailable("Mandatory secret audit record unavailable")

    def _build_dual_actor_event(
        self,
        permit: SecretPermit,
        phase: AccessPhase,
        reason: str,
        outcome: AuditOutcome,
        occurred_at: datetime | None = None,
    ) -> DualActorAuditEvent:
        workload = permit.workload
        if workload is None:
            raise DependencyUnavailable("Mandatory secret audit attribution unavailable")
        context, decision = permit.context, permit.decision
        initiator = AuditActor(
            ActorRole.INITIATOR, context.identity.principal, ActorResolution.AUTHENTICATED
        )
        executor = AuditActor(ActorRole.EXECUTOR, workload.principal, ActorResolution.AUTHENTICATED)
        return DualActorAuditEvent(
            self._references.audit_event_id(),
            EventType.SECRET_ACCESS,
            occurred_at if occurred_at is not None else self._clock.now(),
            context.scope,
            f"secret.source-read.{phase.value}",
            outcome,
            reason,
            context.request_id,
            context.correlation_id,
            "security",
            initiator,
            executor,
            resource=AuditResource(
                self._binding.target.resource_id,
                self._binding.target_kind,
                self._binding.target.revision,
            ),
            policy_decision_id=decision.decision_id,
        )

    def _record_versioned(
        self,
        permit: SecretPermit,
        phase: AccessPhase,
        reason: str,
        outcome: AuditOutcome,
        admission: bool,
    ) -> None:
        assert self._protected_admission is not None
        event = self._build_dual_actor_event(permit, phase, reason, outcome)
        try:
            status = (
                self._protected_admission.admit(event)
                if admission
                else self._protected_admission.terminal(event)
            )
        except Exception:
            status = AdmissionStatus.UNCONFIRMED
        if status is AdmissionStatus.CONFIRMED:
            return
        if status is AdmissionStatus.BLOCKED:
            raise DependencyUnavailable("Secret protected admission blocked by integrity state")
        raise DependencyUnavailable("Mandatory secret audit record unavailable")

    def _provider_attempt(self, phase: AccessPhase) -> ProviderResult:
        try:
            result = (
                self._provider.probe(self._binding)
                if phase is AccessPhase.ISSUE
                else self._provider.use(self._binding)
            )
            if type(result) is ProviderResult:
                return result
        except Exception:
            pass
        return ProviderResult.AMBIGUOUS

    def _check_final_integrity(self, permit: SecretPermit) -> None:
        if self._protected_admission is not None:
            organization = permit.context.scope.organization_id
            try:
                if (
                    organization is not None
                    and self._protected_admission.check_integrity(organization)
                    is AdmissionStatus.CONFIRMED
                ):
                    return
            except Exception:
                pass
            raise DependencyUnavailable("Final secret integrity status unavailable or blocked")

    def _provider_outcome(self, permit: SecretPermit, phase: AccessPhase) -> None:
        result = self._provider_attempt(phase)
        if result is not ProviderResult.OK:
            try:
                self._record(permit, phase, f"provider-{result.value}", AuditOutcome.FAILED)
            except DependencyUnavailable:
                if phase is AccessPhase.REDEEM:
                    raise SecretOutcomeUncertain("Secret terminal Audit not confirmed") from None
                raise
            if result is ProviderResult.AMBIGUOUS and phase is AccessPhase.REDEEM:
                raise SecretOutcomeUncertain("Secret provider outcome uncertain")
            raise DependencyUnavailable("Secret provider operation unavailable")

    def _require_capacity(self, now: datetime) -> None:
        for key in [key for key, record in self._records.items() if record.expires_at <= now]:
            del self._records[key]
        if len(self._records.keys() | self._admitting) >= self._capacity:
            raise DependencyUnavailable("Isolated secret handle capacity exhausted")

    def issue(self, authentication: object, proof: object, binding: SecretBinding) -> SecretHandle:
        phase = AccessPhase.ISSUE
        permit = self._authorize(authentication, proof, binding, phase)
        with self._lock:
            now = self._clock.now()
            self._require_current(permit, now)
            self._require_capacity(now)
        self._record(permit, phase, "provider-probe-intent", AuditOutcome.SUCCEEDED, admission=True)
        probe_permit = self._authorize(authentication, proof, binding, phase)
        if not self._matches_issue(probe_permit, permit):
            raise AuthorizationDenied("Secret access unavailable")
        self._check_final_integrity(probe_permit)
        self._require_current(probe_permit, self._clock.now())
        self._provider_outcome(permit, phase)
        try:
            handle = SecretHandle(self._entropy.token())
        except Exception:
            handle = None
        if handle is None:
            raise DependencyUnavailable("Secret handle generation unavailable")
        key = handle._verifier()
        # Admission can block on Audit. Keep the lock limited to local state.
        with self._lock:
            now = self._clock.now()
            self._require_current(permit, now)
            expiry = min(
                now + timedelta(seconds=30), permit.context.expires_at, permit.decision.expires_at
            )
            if permit.workload is not None and permit.workload_decision is not None:
                expiry = min(
                    expiry, permit.workload.expires_at, permit.workload_decision.expires_at
                )
        self._record(
            permit, phase, "handle-issuance-intent", AuditOutcome.SUCCEEDED, admission=True
        )
        issue_permit = self._authorize(authentication, proof, binding, phase)
        if not self._matches_issue(issue_permit, permit):
            raise AuthorizationDenied("Secret access unavailable")
        self._check_final_integrity(issue_permit)
        with self._lock:
            completed = self._clock.now()
            self._require_current(permit, completed)
            self._require_current(issue_permit, completed)
            if not now <= completed < expiry:
                raise AuthorizationDenied("Secret access unavailable")
            self._require_capacity(completed)
            if key in self._records:
                raise DependencyUnavailable("Secret handle generation unavailable")
            self._records[key] = _HandleRecord(permit, now, expiry)
        return handle

    def _transition(
        self, handle: SecretHandle, permit: SecretPermit, phase: AccessPhase, status: _Status
    ) -> _HandleRecord:
        if type(handle) is not SecretHandle:
            raise AuthorizationDenied("Secret access unavailable")
        key = handle._verifier()
        with self._lock:
            now = self._clock.now()
            self._require_current(permit, now)
            record = self._records.get(key)
            eligible = (
                record is not None
                and record.issued_at <= now < record.expires_at
                and record.status is _Status.ACTIVE
                and self._matches_issue(permit, record.issue)
                and (phase is AccessPhase.REVOKE or key not in self._admitting)
            )
            if eligible and phase is AccessPhase.REDEEM:
                self._admitting.add(key)
        if not eligible or record is None:
            self._record(permit, phase, "handle-rejected", AuditOutcome.DENIED)
            raise AuthorizationDenied("Secret access unavailable")
        try:
            self._record(
                permit,
                phase,
                f"handle-{phase.value}-intent",
                AuditOutcome.SUCCEEDED,
                admission=True,
            )
            with self._lock:
                completed = self._clock.now()
                self._require_current(permit, completed)
                if self._records.get(key) is not record or not now <= completed < record.expires_at:
                    raise AuthorizationDenied("Secret access unavailable")
                self._records[key] = replace(record, status=status)
        finally:
            if phase is AccessPhase.REDEEM:
                with self._lock:
                    self._admitting.discard(key)
        return record

    @staticmethod
    def _matches_issue(current: SecretPermit, issued: SecretPermit) -> bool:
        new, old = current.context, issued.context
        return (
            new.identity == old.identity
            and new.versions == old.versions
            and new.permissions == old.permissions
            and new.catalogue == old.catalogue
            and new.authentication_valid_until == old.authentication_valid_until
            and new.correlation_id == old.correlation_id
            and current.decision.policies == issued.decision.policies
            and current.workload == issued.workload
            and (current.workload_decision.policies if current.workload_decision else ())
            == (issued.workload_decision.policies if issued.workload_decision else ())
        )

    def redeem(
        self, authentication: object, proof: object, binding: SecretBinding, handle: SecretHandle
    ) -> None:
        phase = AccessPhase.REDEEM
        permit = self._authorize(authentication, proof, binding, phase)
        record = self._transition(handle, permit, phase, _Status.CONSUMED)
        # Audit admission can take time. A changed context or policy burns the
        # handle without reaching the provider. This is a local check, not a
        # distributed fence against changes after the final authority read.
        try:
            use_permit = self._authorize(authentication, proof, binding, phase)
            now = self._clock.now()
            self._require_current(use_permit, now)
            if not self._matches_issue(use_permit, permit) or not (
                record.issued_at <= now < record.expires_at
            ):
                raise AuthorizationDenied("Secret access unavailable")
            self._check_final_integrity(use_permit)
            now = self._clock.now()
            self._require_current(use_permit, now)
            if not record.issued_at <= now < record.expires_at:
                raise AuthorizationDenied("Secret access unavailable")
        except AuthorizationDenied:
            self._record(permit, phase, "provider-use-cancelled", AuditOutcome.DENIED)
            raise
        self._provider_outcome(permit, phase)
        try:
            self._record(permit, phase, "synthetic-use-confirmed", AuditOutcome.SUCCEEDED)
        except DependencyUnavailable:
            raise SecretOutcomeUncertain("Secret terminal Audit not confirmed") from None

    def revoke(
        self, authentication: object, proof: object, binding: SecretBinding, handle: SecretHandle
    ) -> RevocationOutcome:
        result = self.revoke_failsafe(authentication, proof, binding, handle)
        if result.state is RevocationState.AUTHORITY_UNAVAILABLE:
            raise DependencyUnavailable("Secret authority unavailable")
        if result.state not in {RevocationState.REVOKED_AUDITED, RevocationState.REVOKED_UNAUDITED}:
            raise AuthorizationDenied("Secret access unavailable")
        return result

    def _revoke_local(
        self, handle: SecretHandle, permit: SecretPermit
    ) -> tuple[RevocationState, datetime | None]:
        """Apply the authorized irreversible local revocation without any Audit dependency.

        Returns REVOKED_UNAUDITED as the internal marker for a completed transition; the caller
        then attempts durable evidence. All other returns are terminal states.
        """
        if type(handle) is not SecretHandle:
            return RevocationState.UNKNOWN, None
        key = handle._verifier()
        with self._lock:
            now = self._clock.now()
            try:
                self._require_current(permit, now)
            except AuthorizationDenied:
                return RevocationState.DENIED, None
            record = self._records.get(key)
            if (
                record is None
                or not self._matches_issue(permit, record.issue)
                or not (record.issued_at <= now < record.expires_at)
            ):
                return RevocationState.UNKNOWN, None
            if record.status is _Status.REVOKED:
                return RevocationState.ALREADY_INACTIVE, None
            if record.status is _Status.CONSUMED:
                return RevocationState.LOST_TO_CONSUMPTION, None
            # Privilege-reducing transition. A competing redemption either already consumed the
            # handle (reported as LOST_TO_CONSUMPTION above) or is still admitting and loses here.
            self._records[key] = replace(record, status=_Status.REVOKED)
            return RevocationState.REVOKED_UNAUDITED, now

    def _reconcile(
        self, permit: SecretPermit, failure_category: str, occurred_at: datetime
    ) -> bool:
        with self._lock:
            if len(self._reconciliation) >= self._capacity:
                return False
            scope = permit.context.scope
            assert scope.organization_id is not None
            self._reconciliation.append(
                _ReconciliationRecord(
                    correlation_id=permit.context.correlation_id,
                    organization_id=scope.organization_id.value,
                    workspace_id=scope.workspace_id.value if scope.workspace_id else None,
                    local_time=occurred_at,
                    failure_category=failure_category,
                    recorded_at=self._clock.now(),
                    requester=permit.context.identity.principal,
                    workload=permit.workload.principal if permit.workload is not None else None,
                )
            )
            return True

    def reconciliation(self) -> tuple[_ReconciliationRecord, ...]:
        """Sanitized bounded evidence of completed revocations lacking durable Audit recording."""
        with self._lock:
            return tuple(self._reconciliation)

    def revoke_failsafe(
        self, authentication: object, proof: object, binding: SecretBinding, handle: SecretHandle
    ) -> RevocationOutcome:
        """Authorized privilege-reducing revocation that never depends on Audit success.

        Authority resolution must still succeed; Audit outage is the only tolerated dependency
        outage. The handle is never reactivated after the local transition, even if recording fails.
        """
        phase = AccessPhase.REVOKE
        try:
            permit = self._authorize(authentication, proof, binding, phase)
        except AuthorizationDenied:
            return RevocationOutcome(RevocationState.DENIED)
        except DependencyUnavailable:
            return RevocationOutcome(RevocationState.AUTHORITY_UNAVAILABLE)
        local, occurred_at = self._revoke_local(handle, permit)
        if occurred_at is None:
            return RevocationOutcome(local)
        status = AdmissionStatus.UNCONFIRMED
        try:
            if self._protected_admission is not None:
                event = self._build_dual_actor_event(
                    permit, phase, "handle-revoke-completed", AuditOutcome.SUCCEEDED, occurred_at
                )
                result = self._protected_admission.terminal(event)
                if type(result) is AdmissionStatus:
                    status = result
            else:
                self._record(permit, phase, "handle-revoke-completed", AuditOutcome.SUCCEEDED)
                status = AdmissionStatus.CONFIRMED
        except Exception:
            pass
        retained = False
        if status is not AdmissionStatus.CONFIRMED or not permit.policy_audit_confirmed:
            category = (
                status.value
                if status is not AdmissionStatus.CONFIRMED
                else "policy-audit-unconfirmed"
            )
            try:
                retained = self._reconcile(permit, category, occurred_at)
            except Exception:
                pass
        return RevocationOutcome(
            RevocationState.REVOKED_AUDITED if status is AdmissionStatus.CONFIRMED else local,
            permit.context.correlation_id,
            status,
            permit.policy_audit_confirmed,
            retained,
        )
