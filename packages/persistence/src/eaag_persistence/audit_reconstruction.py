"""Owned persisted Audit reconstruction. No database or transport effects.

The legacy strict record read remains available for history/readback and the historical
regression. The new candidate decoder validates the scoped relational projection first,
then classifies only record-local failures. This is not a chain or delivery decision.
"""

import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from eaag_application.audit.ports import (
    AuditCandidate,
    AuditCandidateIdentity,
    InvalidPersistedAuditCandidate,
    PersistedIntegrityFailure,
    ReconstructedAuditCandidate,
)
from eaag_domain.audit import (
    SCHEMA_VERSION,
    SCHEMA_VERSION_V2,
    ActorResolution,
    ActorRole,
    AuditActor,
    AuditEvent,
    AuditOutboxEntry,
    AuditRecord,
    AuditResource,
    DeliveryState,
    DualActorAuditEvent,
    EventType,
    Outcome,
    RedactedMetadata,
    compute_digest,
    compute_digest_v2,
)
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import (
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    WorkspaceId,
    aware_timestamp,
    identifier,
)


def reconstruct_record(row: Mapping[str, Any]) -> AuditRecord:
    """Historical strict reconstruction behavior, shared with the existing adapter."""
    event = _reconstruct_event(row)
    return AuditRecord(event, int(row["sequence"]), row["previous_digest"], row["integrity_digest"])


def _reconstruct_event(row: Mapping[str, Any]) -> AuditEvent:
    occurred = row["occurred_at"]
    if isinstance(occurred, str):
        occurred = datetime.fromisoformat(occurred)
    return AuditEvent(
        row["audit_event_id"],
        EventType(row["event_type"]),
        occurred.astimezone(UTC),
        Scope(row["scope_type"], OrganizationId(row["organization_id"])),
        row["action"],
        Outcome(row["outcome"]),
        row["reason_code"],
        row["request_id"],
        row["correlation_id"],
        row["classification"],
        ActorResolution(row["actor_resolution"]),
        PrincipalReference(row["principal_id"], PrincipalType(row["principal_type"]))
        if row["principal_id"]
        else None,
        AuditResource(row["resource_id"], row["resource_kind"], row["resource_revision"])
        if row["resource_id"]
        else None,
        row["execution_id"],
        row["policy_decision_id"],
        RedactedMetadata(
            tuple(row["changed_field_names"]), row["attempt_id"], row["destination_id"]
        ),
        row["schema_version"],
    )


def _reconstruct_event_v2(row: Mapping[str, Any]) -> DualActorAuditEvent:
    """Reconstruct the versioned dual-actor event, preserving exact Workspace attribution."""
    occurred = row["occurred_at"]
    if isinstance(occurred, str):
        occurred = datetime.fromisoformat(occurred)
    scope = (
        Scope(
            "workspace",
            OrganizationId(row["organization_id"]),
            WorkspaceId(row["workspace_id"]),
        )
        if row["scope_type"] == "workspace"
        else Scope("organization", OrganizationId(row["organization_id"]))
    )
    return DualActorAuditEvent(
        row["audit_event_id"],
        EventType(row["event_type"]),
        occurred.astimezone(UTC),
        scope,
        row["action"],
        Outcome(row["outcome"]),
        row["reason_code"],
        row["request_id"],
        row["correlation_id"],
        row["classification"],
        AuditActor(
            ActorRole.INITIATOR,
            PrincipalReference(
                row["initiating_principal_id"], PrincipalType(row["initiating_principal_type"])
            ),
            ActorResolution.AUTHENTICATED,
        ),
        AuditActor(
            ActorRole.EXECUTOR,
            PrincipalReference(
                row["executing_principal_id"], PrincipalType(row["executing_principal_type"])
            ),
            ActorResolution.AUTHENTICATED,
        ),
        AuditResource(row["resource_id"], row["resource_kind"], row["resource_revision"])
        if row["resource_id"]
        else None,
        row["execution_id"],
        row["policy_decision_id"],
        RedactedMetadata(
            tuple(row["changed_field_names"]), row["attempt_id"], row["destination_id"]
        ),
        SCHEMA_VERSION_V2,
    )


# Exact projection of audit.pending_events() and to_jsonb(audit.events). A changed
# projection is a compatibility/infrastructure problem, not an ordinary corrupt event.
_REQUIRED_IDENTIFIERS = (
    "action",
    "reason_code",
    "request_id",
    "correlation_id",
    "classification",
)
_OPTIONAL_IDENTIFIERS = (
    "principal_id",
    "resource_id",
    "resource_revision",
    "execution_id",
    "policy_decision_id",
    "attempt_id",
    "destination_id",
)
# Legacy projection: the applied s064_001 audit.events row without the versioned actor columns.
_EVENT_FIELDS_V1 = frozenset(
    (
        "audit_event_id",
        "organization_id",
        "scope_type",
        "workspace_id",
        "sequence",
        "schema_version",
        "event_type",
        "occurred_at",
        "principal_type",
        "resource_kind",
        "outcome",
        "changed_field_names",
        "actor_resolution",
        "previous_digest",
        "integrity_digest",
        *_REQUIRED_IDENTIFIERS,
        *_OPTIONAL_IDENTIFIERS,
    )
)
# Post-migration projection: the same row plus four nullable versioned dual-actor columns.
_EVENT_FIELDS_V2 = _EVENT_FIELDS_V1 | frozenset(
    (
        "initiating_principal_id",
        "initiating_principal_type",
        "executing_principal_id",
        "executing_principal_type",
    )
)
_DUAL_ACTOR_COLUMNS = (
    "initiating_principal_id",
    "initiating_principal_type",
    "executing_principal_id",
    "executing_principal_type",
)
_PENDING_FIELDS = frozenset(
    (
        "event_payload",
        "delivery_state",
        "attempts",
        "claimed_at",
        "claim_expires_at",
        "last_error_reason",
    )
)
_DIGEST = re.compile(r"[0-9a-f]{64}")
_TIMESTAMP = re.compile(
    r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})",
    re.ASCII,
)


def _persisted_timestamp(value: object) -> datetime:
    try:
        if type(value) is str and _TIMESTAMP.fullmatch(value):
            occurred = datetime.fromisoformat(value)
        elif type(value) is datetime:
            occurred = value
        else:
            raise InvalidValue("invalid-persisted-timestamp")
        aware_timestamp(occurred)
        return occurred.astimezone(UTC)
    except (ValueError, OverflowError):
        raise InvalidValue("invalid-persisted-timestamp") from None


def _scoped_identity(
    payload: Mapping[str, Any], organization_id: OrganizationId
) -> AuditCandidateIdentity:
    # These are actual relational columns returned by the existing scoped capability,
    # not a user-provided nested event, caller header, or redacted metadata field.
    scope_type = payload.get("scope_type")
    workspace_id = payload.get("workspace_id")
    if (
        not isinstance(organization_id, OrganizationId)
        or payload.get("organization_id") != organization_id.value
        or scope_type not in ("organization", "workspace")
        or "workspace_id" not in payload
        or (scope_type == "organization" and workspace_id is not None)
        or (scope_type == "workspace" and workspace_id is None)
    ):
        raise AuthorizationDenied("Unresolved audit candidate scope")
    event_id = payload.get("audit_event_id")
    sequence = payload.get("sequence")
    if type(event_id) is not str or type(sequence) is not int:
        raise AuthorizationDenied("Unresolved audit candidate identity")
    try:
        return AuditCandidateIdentity(organization_id, event_id, sequence)
    except InvalidValue:
        raise AuthorizationDenied("Unresolved audit candidate identity") from None


def _event_shape(payload: Mapping[str, Any]) -> datetime:
    """Validate flattened stored values before any potentially lossy reconstruction."""
    for key in _REQUIRED_IDENTIFIERS:
        identifier(payload[key])
    for key in _OPTIONAL_IDENTIFIERS:
        if payload[key] is not None:
            identifier(payload[key])
    for key, enum_type in (
        ("event_type", EventType),
        ("outcome", Outcome),
        ("actor_resolution", ActorResolution),
    ):
        if type(payload[key]) is not str or payload[key] not in {item.value for item in enum_type}:
            raise InvalidValue("invalid-persisted-enumeration")
    principal_id, principal_type = payload["principal_id"], payload["principal_type"]
    if (principal_id is None) != (principal_type is None) or (
        principal_type is not None
        and (
            type(principal_type) is not str
            or principal_type not in {item.value for item in PrincipalType}
        )
    ):
        raise InvalidValue("invalid-persisted-actor")
    resource_id, resource_kind = payload["resource_id"], payload["resource_kind"]
    if resource_id is None:
        if resource_kind is not None or payload["resource_revision"] is not None:
            raise InvalidValue("invalid-persisted-resource")
    elif (
        type(resource_kind) is not str
        or not 1 <= len(resource_kind) <= 512
        or any(ord(char) < 32 or ord(char) == 127 for char in resource_kind)
    ):
        raise InvalidValue("invalid-persisted-resource")
    else:
        try:
            resource_kind.encode("utf-8")
        except UnicodeEncodeError:
            raise InvalidValue("invalid-persisted-resource") from None
    fields = payload["changed_field_names"]
    if type(fields) is not list or len(fields) > 256:
        raise InvalidValue("invalid-persisted-metadata")
    for field in fields:
        identifier(field)
    if len(set(fields)) != len(fields):
        raise InvalidValue("invalid-persisted-metadata")
    for key in ("integrity_digest", "previous_digest"):
        value = payload[key]
        if key == "previous_digest" and value is None:
            continue
        if type(value) is not str or _DIGEST.fullmatch(value) is None:
            raise InvalidValue("invalid-persisted-digest")
    return _persisted_timestamp(payload["occurred_at"])


def _event_shape_v2(payload: Mapping[str, Any]) -> datetime:
    """Validate the versioned dual-actor flattened values before reconstruction."""
    for key in _REQUIRED_IDENTIFIERS:
        identifier(payload[key])
    for key in _OPTIONAL_IDENTIFIERS:
        if payload[key] is not None:
            identifier(payload[key])
    for key, enum_type in (
        ("event_type", EventType),
        ("outcome", Outcome),
    ):
        if type(payload[key]) is not str or payload[key] not in {item.value for item in enum_type}:
            raise InvalidValue("invalid-persisted-enumeration")
    # The legacy single-actor columns are unused for the dual-actor representation.
    if (
        payload["principal_id"] is not None
        or payload["principal_type"] is not None
        or payload["actor_resolution"] != ActorResolution.AUTHENTICATED.value
    ):
        raise InvalidValue("invalid-persisted-dual-actor")
    initiator_id = payload["initiating_principal_id"]
    initiator_type = payload["initiating_principal_type"]
    executor_id = payload["executing_principal_id"]
    executor_type = payload["executing_principal_type"]
    for value in (initiator_id, executor_id):
        if type(value) is not str:
            raise InvalidValue("invalid-persisted-dual-actor")
        identifier(value)
    for value in (initiator_type, executor_type):
        if type(value) is not str or value not in {item.value for item in PrincipalType}:
            raise InvalidValue("invalid-persisted-dual-actor")
    if initiator_id == executor_id:
        raise InvalidValue("invalid-persisted-dual-actor")
    if payload["scope_type"] == "workspace":
        workspace_id = payload["workspace_id"]
        if type(workspace_id) is not str:
            raise InvalidValue("invalid-persisted-workspace")
        identifier(workspace_id)
    elif payload["scope_type"] != "organization" or payload["workspace_id"] is not None:
        raise InvalidValue("invalid-persisted-scope")
    resource_id, resource_kind = payload["resource_id"], payload["resource_kind"]
    if resource_id is None:
        if resource_kind is not None or payload["resource_revision"] is not None:
            raise InvalidValue("invalid-persisted-resource")
    elif (
        type(resource_kind) is not str
        or not 1 <= len(resource_kind) <= 512
        or any(ord(char) < 32 or ord(char) == 127 for char in resource_kind)
    ):
        raise InvalidValue("invalid-persisted-resource")
    else:
        try:
            resource_kind.encode("utf-8")
        except UnicodeEncodeError:
            raise InvalidValue("invalid-persisted-resource") from None
    fields = payload["changed_field_names"]
    if type(fields) is not list or len(fields) > 256:
        raise InvalidValue("invalid-persisted-metadata")
    for field in fields:
        identifier(field)
    if len(set(fields)) != len(fields):
        raise InvalidValue("invalid-persisted-metadata")
    for key in ("integrity_digest", "previous_digest"):
        value = payload[key]
        if key == "previous_digest" and value is None:
            continue
        if type(value) is not str or _DIGEST.fullmatch(value) is None:
            raise InvalidValue("invalid-persisted-digest")
    return _persisted_timestamp(payload["occurred_at"])


def decode_persisted_record(
    payload: Mapping[str, Any], organization_id: OrganizationId
) -> AuditRecord | InvalidPersistedAuditCandidate:
    """Version-aware strict record-local validation shared by pending and history projections.

    Historical v1alpha1 rows keep their exact single-actor reconstruction and digest. Versioned
    v1alpha2 rows reconstruct the dual-actor representation with exact Workspace attribution.
    Unknown versions remain an unsupported-representation classification, never corruption.
    """
    identity = _scoped_identity(payload, organization_id)
    keys = frozenset(payload)
    if keys == _EVENT_FIELDS_V1:
        has_actor_columns = False
    elif keys == _EVENT_FIELDS_V2:
        has_actor_columns = True
    else:
        raise DependencyUnavailable("Unexpected audit event projection")
    version = payload["schema_version"]
    if type(version) is not str:
        return InvalidPersistedAuditCandidate(identity, PersistedIntegrityFailure.INVALID_STRUCTURE)
    if version == SCHEMA_VERSION:
        if has_actor_columns and any(payload[column] is not None for column in _DUAL_ACTOR_COLUMNS):
            # A v1alpha1 row never carries dual-actor attribution.
            return InvalidPersistedAuditCandidate(
                identity, PersistedIntegrityFailure.INVALID_STRUCTURE
            )
        try:
            occurred = _event_shape(payload)
            event = _reconstruct_event({**payload, "occurred_at": occurred})
            if event.scope != Scope("organization", organization_id):
                raise AuthorizationDenied("Unresolved audit candidate scope")
            if compute_digest(event) != payload["integrity_digest"]:
                return InvalidPersistedAuditCandidate(
                    identity, PersistedIntegrityFailure.DIGEST_MISMATCH
                )
            record = AuditRecord(
                event, identity.sequence, payload["previous_digest"], payload["integrity_digest"]
            )
        except InvalidValue:
            return InvalidPersistedAuditCandidate(
                identity, PersistedIntegrityFailure.INVALID_STRUCTURE
            )
        return record
    if version == SCHEMA_VERSION_V2:
        if not has_actor_columns:
            # The versioned representation cannot be decoded from the legacy projection.
            return InvalidPersistedAuditCandidate(
                identity, PersistedIntegrityFailure.UNSUPPORTED_REPRESENTATION
            )
        try:
            occurred = _event_shape_v2(payload)
            dual_event = _reconstruct_event_v2({**payload, "occurred_at": occurred})
            if dual_event.scope.organization_id != organization_id:
                raise AuthorizationDenied("Unresolved audit candidate scope")
            if compute_digest_v2(dual_event) != payload["integrity_digest"]:
                return InvalidPersistedAuditCandidate(
                    identity, PersistedIntegrityFailure.DIGEST_MISMATCH
                )
            record = AuditRecord(
                dual_event,
                identity.sequence,
                payload["previous_digest"],
                payload["integrity_digest"],
            )
        except InvalidValue:
            return InvalidPersistedAuditCandidate(
                identity, PersistedIntegrityFailure.INVALID_STRUCTURE
            )
        return record
    return InvalidPersistedAuditCandidate(
        identity, PersistedIntegrityFailure.UNSUPPORTED_REPRESENTATION
    )


def _decode_pending_row(row: Mapping[str, Any], organization_id: OrganizationId) -> AuditCandidate:
    if not isinstance(row, Mapping) or frozenset(row) != _PENDING_FIELDS:
        raise DependencyUnavailable("Unexpected audit pending projection")
    payload = row["event_payload"]
    if not isinstance(payload, Mapping):
        raise DependencyUnavailable("Unexpected audit event projection")
    identity = _scoped_identity(payload, organization_id)
    if frozenset(payload) not in (_EVENT_FIELDS_V1, _EVENT_FIELDS_V2):
        raise DependencyUnavailable("Unexpected audit event projection")
    attempts = row["attempts"]
    # Pending state comes from the relational outbox. A malformed envelope must not
    # be mistaken for an independently corrupt immutable record or used to claim it.
    if (
        row["delivery_state"] != DeliveryState.PENDING.value
        or type(attempts) is not int
        or not 0 <= attempts <= 1_000_000
        or row["claimed_at"] is not None
        or row["claim_expires_at"] is not None
        or row["last_error_reason"] is not None
    ):
        raise DependencyUnavailable("Invalid audit pending delivery state")
    record = decode_persisted_record(payload, organization_id)
    if isinstance(record, InvalidPersistedAuditCandidate):
        return record
    return ReconstructedAuditCandidate(
        identity, AuditOutboxEntry(record, DeliveryState.PENDING, attempts)
    )


def decode_pending_candidates(
    rows: Sequence[Mapping[str, Any]], organization_id: OrganizationId, limit: int
) -> tuple[AuditCandidate, ...]:
    """Decode bounded scoped rows independently; no external effects or chain authorization."""
    if type(limit) is not int or not 1 <= limit <= 256:
        raise InvalidValue("Invalid audit batch")
    if not isinstance(organization_id, OrganizationId):
        raise AuthorizationDenied("Explicit audit organization required")
    if len(rows) > limit:
        raise DependencyUnavailable("Audit pending bound exceeded")
    candidates: list[AuditCandidate] = []
    seen: set[str] = set()
    previous_sequence = 0
    for row in rows:
        candidate = _decode_pending_row(row, organization_id)
        identity = candidate.identity
        # Gaps are valid: sequence is global. No chain traversal or ACK ordering is
        # implied by this check of the returned batch's existing SQL order.
        if identity.sequence <= previous_sequence or identity.audit_event_id in seen:
            raise DependencyUnavailable("Invalid audit pending candidate order")
        seen.add(identity.audit_event_id)
        previous_sequence = identity.sequence
        candidates.append(candidate)
    return tuple(candidates)
