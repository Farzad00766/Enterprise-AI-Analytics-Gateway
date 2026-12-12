"""Audit Management pure domain. Append-only protected facts; no framework/engine imports.

The canonical AuditEvent wire shape is authoritative; this module defines the immutable,
bounded product-owned representation plus durable-intent and outbox-delivery value types.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from eaag_domain.errors import InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import PrincipalReference, aware_timestamp, bounded_text, identifier

SCHEMA_VERSION = "v1alpha1"
SCHEMA_VERSION_V2 = "v1alpha2"
# Historical v1alpha1 bytes and digests are frozen; reconstruction must never rewrite them.
SUPPORTED_SCHEMA_VERSIONS = (SCHEMA_VERSION, SCHEMA_VERSION_V2)

# Bounded structural guard, not universal secret detection. Identifiers use canonical lowercase
# grammar and metadata is typed/allowlisted; this canary makes a sensitive-value rejection
# deterministic in tests without embedding real credentials.
SENSITIVE_CANARY = "synthetic-audit-secret-canary"

_MAX_CHANGED_FIELDS = 256
_MAX_STRING = 512


class EventType(StrEnum):
    AUTHENTICATION = "authentication"
    AUTHORIZATION_DENIED = "authorization-denied"
    MEMBERSHIP_CHANGE = "membership-change"
    ROLE_ASSIGNMENT = "role-assignment"
    POLICY_CHANGE = "policy-change"
    SECRET_ACCESS = "secret-access"
    RESOURCE_PUBLISH = "resource-publish"
    DISCOVERY = "discovery"
    QUERY_EXECUTION = "query-execution"
    TOOL_EXECUTION = "tool-execution"
    PIPELINE_EXECUTION = "pipeline-execution"
    AI_EXPOSURE = "ai-exposure"
    BI_EXPORT = "bi-export"
    CONFIGURATION_IMPORT = "configuration-import"
    CONFIGURATION_EXPORT = "configuration-export"
    EXTENSION_INSTALL = "extension-install"
    ORGANIZATION_CHANGE = "organization-change"
    WORKSPACE_CHANGE = "workspace-change"
    PRINCIPAL_CHANGE = "principal-change"
    SECRET_METADATA_CHANGE = "secret-metadata-change"
    AUDIT_READ = "audit-read"
    RESOURCE_READ = "resource-read"
    POLICY_PREVIEW = "policy-preview"


class Outcome(StrEnum):
    SUCCEEDED = "succeeded"
    DENIED = "denied"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ActorResolution(StrEnum):
    AUTHENTICATED = "authenticated"
    UNRESOLVED = "unresolved"


class ActorRole(StrEnum):
    """Versioned attribution role. Not a permission; it only names an actor's operation role."""

    INITIATOR = "initiator"
    EXECUTOR = "executor"


class DeliveryState(StrEnum):
    PENDING = "pending"
    CLAIMED = "claimed"
    ACKED = "acked"
    QUARANTINED = "quarantined"


@dataclass(frozen=True, slots=True)
class AuditResource:
    resource_id: str
    kind: str
    revision: str | None = None

    def __post_init__(self) -> None:
        identifier(self.resource_id)
        bounded_text(self.kind)
        if self.revision is not None:
            identifier(self.revision)


@dataclass(frozen=True, slots=True)
class RedactedMetadata:
    changed_field_names: tuple[str, ...] = ()
    attempt_id: str | None = None
    destination_id: str | None = None

    def __post_init__(self) -> None:
        if (
            type(self.changed_field_names) is not tuple
            or len(self.changed_field_names) > _MAX_CHANGED_FIELDS
            or len(set(self.changed_field_names)) != len(self.changed_field_names)
        ):
            raise InvalidValue("invalid-redacted-metadata")
        for field in self.changed_field_names:
            identifier(field)
        for value in (self.attempt_id, self.destination_id):
            if value is not None:
                identifier(value)


@dataclass(frozen=True, slots=True)
class AuditActor:
    """One attributed actor in the versioned dual-actor representation."""

    role: ActorRole
    principal: PrincipalReference
    resolution: ActorResolution

    def __post_init__(self) -> None:
        if (
            not isinstance(self.role, ActorRole)
            or not isinstance(self.principal, PrincipalReference)
            or not isinstance(self.resolution, ActorResolution)
        ):
            raise InvalidValue("invalid-audit-actor")
        self.principal.__post_init__()
        # Partially resolved or unresolved actors are not representable as a dual actor.
        # Unresolved authentication continues to use the historical single-actor exception.
        if self.resolution is not ActorResolution.AUTHENTICATED:
            raise InvalidValue("audit-actor-requires-authenticated-resolution")


@dataclass(frozen=True, slots=True)
class DualActorAuditEvent:
    """Versioned (v1alpha2) immutable audit fact with independent initiating and executing actors.

    The mandatory dual-actor shape is reserved for operations whose real semantics include both
    actors, such as workload-mediated human operations. Direct human operations and independently
    initiated single-actor operations continue to use the historical v1alpha1 representation.
    """

    audit_event_id: str
    event_type: EventType
    occurred_at: datetime
    scope: Scope
    action: str
    outcome: Outcome
    reason_code: str
    request_id: str
    correlation_id: str
    classification: str
    initiator: AuditActor
    executor: AuditActor
    resource: AuditResource | None = None
    execution_id: str | None = None
    policy_decision_id: str | None = None
    redacted_metadata: RedactedMetadata = RedactedMetadata()
    schema_version: str = SCHEMA_VERSION_V2

    def __post_init__(self) -> None:
        if self.schema_version != SCHEMA_VERSION_V2:
            raise InvalidValue("unsupported-audit-schema")
        identifier(self.audit_event_id)
        if not isinstance(self.event_type, EventType) or not isinstance(self.outcome, Outcome):
            raise InvalidValue("invalid-audit-enumeration")
        if not isinstance(self.scope, Scope):
            raise InvalidValue("invalid-audit-field")
        _utc(self.occurred_at)
        for field in (
            self.action,
            self.reason_code,
            self.request_id,
            self.correlation_id,
            self.classification,
        ):
            identifier(field)
        for optional_field in (self.execution_id, self.policy_decision_id):
            if optional_field is not None:
                identifier(optional_field)
        if self.resource is not None and not isinstance(self.resource, AuditResource):
            raise InvalidValue("invalid-resource")
        if not isinstance(self.redacted_metadata, RedactedMetadata):
            raise InvalidValue("invalid-redacted-metadata")
        self.redacted_metadata.__post_init__()
        # Dual-actor attribution: both roles are required, distinct, and authenticated.
        if self.initiator.role is not ActorRole.INITIATOR:
            raise InvalidValue("initiator-role-required")
        if self.executor.role is not ActorRole.EXECUTOR:
            raise InvalidValue("executor-role-required")
        self.initiator.__post_init__()
        self.executor.__post_init__()
        if self.initiator.principal.principal_id == self.executor.principal.principal_id:
            raise InvalidValue("audit-actors-must-be-distinct")
        # Scope: organization or workspace within its owning organization; never platform,
        # never a missing organization, never a workspace without a workspace identity.
        if self.scope.kind not in ("organization", "workspace"):
            raise InvalidValue("unsupported-dual-actor-audit-scope")
        if self.scope.organization_id is None:
            raise InvalidValue("audit-scope-requires-organization")
        if self.scope.kind == "workspace" and self.scope.workspace_id is None:
            raise InvalidValue("workspace-audit-requires-workspace")
        if self.scope.kind == "organization" and self.scope.workspace_id is not None:
            raise InvalidValue("organization-audit-forbids-workspace")
        # Sensitive-material guard across every free-text field.
        for free_text in (
            self.action,
            self.reason_code,
            self.classification,
            self.resource.kind if self.resource else None,
        ):
            _no_secret(free_text)


def canonical_bytes_v2(event: DualActorAuditEvent) -> bytes:
    """Deterministic v1alpha2 serialization for the integrity digest, not a wire encoding."""
    event.__post_init__()
    parts = [
        event.schema_version,
        event.audit_event_id,
        event.event_type.value,
        event.occurred_at.isoformat(),
        event.scope.kind,
        event.scope.organization_id.value if event.scope.organization_id else "",
        event.scope.workspace_id.value if event.scope.workspace_id else "",
        event.action,
        event.outcome.value,
        event.reason_code,
        event.request_id,
        event.correlation_id,
        event.classification,
        event.initiator.role.value,
        event.initiator.principal.principal_id,
        event.initiator.principal.principal_type.value,
        event.initiator.resolution.value,
        event.executor.role.value,
        event.executor.principal.principal_id,
        event.executor.principal.principal_type.value,
        event.executor.resolution.value,
    ]
    if event.resource is not None:
        parts += [
            event.resource.resource_id,
            event.resource.kind,
            event.resource.revision or "",
        ]
    else:
        parts += ["", "", ""]
    parts += [
        event.execution_id or "",
        event.policy_decision_id or "",
        ",".join(event.redacted_metadata.changed_field_names),
        event.redacted_metadata.attempt_id or "",
        event.redacted_metadata.destination_id or "",
    ]
    return "\x1f".join(parts).encode("utf-8")


def compute_digest_v2(event: DualActorAuditEvent) -> str:
    """Plain SHA-256 digest for the versioned representation; same trust model as v1alpha1."""
    return hashlib.sha256(canonical_bytes_v2(event)).hexdigest()


def _utc(value: datetime) -> None:
    aware_timestamp(value)
    if value.utcoffset() != timedelta(0):
        raise InvalidValue("Audit timestamps must be UTC")


def _no_secret(value: str | None) -> None:
    # Closed allowlist plus a deterministic canary; not a universal detector.
    if value is not None and SENSITIVE_CANARY in value:
        raise InvalidValue("sensitive-material")


@dataclass(frozen=True, slots=True)
class AuditEvent:
    """Immutable canonical audit fact. Caller-supplied mutable structures are not retained."""

    audit_event_id: str
    event_type: EventType
    occurred_at: datetime
    scope: Scope
    action: str
    outcome: Outcome
    reason_code: str
    request_id: str
    correlation_id: str
    classification: str
    actor_resolution: ActorResolution
    principal: PrincipalReference | None = None
    resource: AuditResource | None = None
    execution_id: str | None = None
    policy_decision_id: str | None = None
    redacted_metadata: RedactedMetadata = RedactedMetadata()
    schema_version: str = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != SCHEMA_VERSION:
            raise InvalidValue("unsupported-audit-schema")
        identifier(self.audit_event_id)
        if not isinstance(self.event_type, EventType) or not isinstance(self.outcome, Outcome):
            raise InvalidValue("invalid-audit-enumeration")
        if not isinstance(self.actor_resolution, ActorResolution) or not isinstance(
            self.scope, Scope
        ):
            raise InvalidValue("invalid-audit-field")
        _utc(self.occurred_at)
        for field in (
            self.action,
            self.reason_code,
            self.request_id,
            self.correlation_id,
            self.classification,
        ):
            identifier(field)
        for optional_field in (self.execution_id, self.policy_decision_id):
            if optional_field is not None:
                identifier(optional_field)
        if self.principal is not None and not isinstance(self.principal, PrincipalReference):
            raise InvalidValue("invalid-principal")
        if self.resource is not None and not isinstance(self.resource, AuditResource):
            raise InvalidValue("invalid-resource")
        if not isinstance(self.redacted_metadata, RedactedMetadata):
            raise InvalidValue("invalid-redacted-metadata")
        self.redacted_metadata.__post_init__()
        # Actor resolution consistency (canonical contract).
        if self.actor_resolution is ActorResolution.AUTHENTICATED:
            if self.principal is None:
                raise InvalidValue("authenticated-audit-requires-principal")
        else:
            if self.principal is not None:
                raise InvalidValue("unresolved-audit-cannot-claim-principal")
            if self.event_type is not EventType.AUTHENTICATION or self.outcome not in (
                Outcome.DENIED,
                Outcome.FAILED,
            ):
                raise InvalidValue("unresolved-audit-restricted")
        # Scope forms: omitted organization never implies platform; workspace keeps its owner.
        if self.scope.kind == "workspace" and self.scope.organization_id is None:
            raise InvalidValue("workspace-audit-requires-organization")
        # Sensitive-material guard across every free-text field.
        for free_text in (
            self.action,
            self.reason_code,
            self.classification,
            self.resource.kind if self.resource else None,
        ):
            _no_secret(free_text)


def canonical_bytes(event: AuditEvent) -> bytes:
    """Deterministic field-ordered serialization for the integrity digest, not a wire encoding."""
    event.__post_init__()
    parts = [
        event.schema_version,
        event.audit_event_id,
        event.event_type.value,
        event.occurred_at.isoformat(),
        event.scope.kind,
        event.scope.organization_id.value if event.scope.organization_id else "",
        event.scope.workspace_id.value if event.scope.workspace_id else "",
        event.action,
        event.outcome.value,
        event.reason_code,
        event.request_id,
        event.correlation_id,
        event.classification,
        event.actor_resolution.value,
        event.principal.principal_id if event.principal else "",
        event.principal.principal_type.value if event.principal else "",
    ]
    if event.resource is not None:
        parts += [event.resource.resource_id, event.resource.kind, event.resource.revision or ""]
    else:
        parts += ["", "", ""]
    parts += [
        event.execution_id or "",
        event.policy_decision_id or "",
        ",".join(event.redacted_metadata.changed_field_names),
        event.redacted_metadata.attempt_id or "",
        event.redacted_metadata.destination_id or "",
    ]
    return "\x1f".join(parts).encode("utf-8")


def compute_digest(event: AuditEvent) -> str:
    """Plain SHA-256 candidate digest. Not cryptographic tamper-proofing; a privileged DB actor
    could rewrite content and digest together (see ADR-048 / VAL-017 threat model)."""
    return hashlib.sha256(canonical_bytes(event)).hexdigest()


VersionedAuditEvent = AuditEvent | DualActorAuditEvent


def versioned_canonical_bytes(event: VersionedAuditEvent) -> bytes:
    """Dispatch without ever rewriting historical v1alpha1 bytes."""
    if isinstance(event, DualActorAuditEvent):
        return canonical_bytes_v2(event)
    return canonical_bytes(event)


def versioned_compute_digest(event: VersionedAuditEvent) -> str:
    """Digest dispatch. Historical v1alpha1 digests remain exactly equal to compute_digest."""
    if isinstance(event, DualActorAuditEvent):
        return compute_digest_v2(event)
    return compute_digest(event)


@dataclass(frozen=True, slots=True)
class AuditRecord:
    """Immutable accepted audit fact plus source-local sequence and integrity digest.

    The event may be the historical v1alpha1 representation or the versioned v1alpha2 dual-actor
    representation. Digests are computed by version; historical v1alpha1 digests never change.
    """

    event: VersionedAuditEvent
    sequence: int
    previous_digest: str | None
    integrity_digest: str

    def __post_init__(self) -> None:
        if not isinstance(self.event, AuditEvent | DualActorAuditEvent):
            raise InvalidValue("invalid-audit-record")
        self.event.__post_init__()
        if type(self.sequence) is not int or self.sequence < 1:
            raise InvalidValue("invalid-audit-sequence")
        if self.previous_digest is not None and not (
            isinstance(self.previous_digest, str) and len(self.previous_digest) == 64
        ):
            raise InvalidValue("invalid-audit-chain")
        if self.integrity_digest != versioned_compute_digest(self.event):
            raise InvalidValue("audit-integrity-mismatch")
        if self.previous_digest == self.integrity_digest:
            raise InvalidValue("self-referential-audit-chain")


def chain_record(
    event: VersionedAuditEvent, sequence: int, previous_digest: str | None
) -> AuditRecord:
    return AuditRecord(event, sequence, previous_digest, versioned_compute_digest(event))


@dataclass(frozen=True, slots=True)
class AuditOutboxEntry:
    """Immutable content + mutable delivery metadata, kept as separate values."""

    record: AuditRecord
    delivery_state: DeliveryState
    attempts: int = 0
    claimed_at: datetime | None = None
    claim_expires_at: datetime | None = None
    last_error_reason: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.record, AuditRecord) or not isinstance(
            self.delivery_state, DeliveryState
        ):
            raise InvalidValue("invalid-outbox-entry")
        # The record's own integrity (digest) is validated at append and at read-reconstruction;
        # outbox transitions mutate delivery metadata only and must not re-run that check.
        if type(self.attempts) is not int or not 0 <= self.attempts <= 1_000_000:
            raise InvalidValue("invalid-attempt-count")
        for stamp in (self.claimed_at, self.claim_expires_at):
            if stamp is not None:
                _utc(stamp)
        if self.claimed_at is None and self.claim_expires_at is not None:
            raise InvalidValue("claim-expiry-without-claim")
        if self.last_error_reason is not None:
            bounded_text(self.last_error_reason)
            _no_secret(self.last_error_reason)
        if self.delivery_state is DeliveryState.CLAIMED and self.claimed_at is None:
            raise InvalidValue("claimed-requires-claim-timestamp")


def outbox_entry(record: AuditRecord) -> AuditOutboxEntry:
    return AuditOutboxEntry(record, DeliveryState.PENDING)
