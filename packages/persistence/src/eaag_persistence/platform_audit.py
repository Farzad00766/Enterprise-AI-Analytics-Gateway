"""Canonical platform reconstruction shared by closed Identity/Management writers.

Read validation is not authorization. No connection, filtering, normalization or
transaction ownership; canonical domain types/digests remain authoritative.
"""

from eaag_domain.audit import (
    ActorResolution,
    AuditEvent,
    AuditRecord,
    AuditResource,
    EventType,
    Outcome,
)
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable
from eaag_domain.governance import Scope
from eaag_domain.values import PrincipalReference, PrincipalType

IDENTITY_ACTIONS = frozenset({
    "identity.bootstrap.arm", "identity.security.admission", "identity.bootstrap.complete",
    "identity.create", "identity.login.admission", "identity.login", "identity.session.create",
    "identity.session.revoke", "identity.password.change", "identity.disable",
    "identity.read-self", "identity.http.denial",
})
ORG_ACTIONS = frozenset({
    "organization.create", "organization.update", "organization.settings.update",
    "organization.suspend", "organization.reactivate", "organization.initial-administration",
})
WS_ACTIONS = frozenset({
    "workspace.create", "workspace.initial-administration", "workspace.update",
    "workspace.settings.update", "workspace.suspend", "workspace.reactivate",
})


def require_identity_write(event):
    """Same closed constraints as fp004_001 SQL; does not grant authorization."""
    expected = EventType.RESOURCE_READ if event.action == "identity.read-self" else (
        EventType.AUTHENTICATION
    )
    if (
        event.action not in IDENTITY_ACTIONS or event.event_type is not expected
        or event.resource is not None or event.reason_code != "controlled-identity"
        or event.outcome not in {Outcome.SUCCEEDED, Outcome.DENIED}
    ):
        raise AuthorizationDenied("Platform Identity Audit required")
    if event.principal is not None and (
        event.principal.principal_type not in {
            PrincipalType.HUMAN_USER, PrincipalType.RUNTIME_IDENTITY,
        }
        or (
            event.principal.principal_type is PrincipalType.RUNTIME_IDENTITY
            and event.principal.principal_id != "fp004-local-executor"
        )
    ):
        raise AuthorizationDenied("Platform Identity Audit actor required")


def _validate_representation(event):
    if event.reason_code == "iam-p01":
        from eaag_domain.audit.iam import validate_iam_event
        validate_iam_event(event)
        return
    if event.action in IDENTITY_ACTIONS and event.reason_code == "controlled-identity":
        require_identity_write(event)
        return
    if event.action == "identity.http.denial" and (
        event.principal is None and event.resource is None
        and event.event_type is EventType.AUTHENTICATION
        and event.outcome in {Outcome.DENIED, Outcome.FAILED}
    ):
        return  # Approved unresolved management authentication failure.
    if (
        event.action not in ORG_ACTIONS | WS_ACTIONS or event.principal is None
        or event.outcome not in {Outcome.SUCCEEDED, Outcome.DENIED, Outcome.FAILED}
    ):
        raise DependencyUnavailable("Unsupported platform Audit taxonomy")
    if event.principal.principal_type is not PrincipalType.HUMAN_USER:
        raise DependencyUnavailable("Unsupported management Audit actor")
    expected = EventType.ORGANIZATION_CHANGE if event.action in ORG_ACTIONS else (
        EventType.WORKSPACE_CHANGE
    )
    if event.outcome is Outcome.DENIED:
        expected = EventType.AUTHORIZATION_DENIED
        if event.resource is not None:
            raise DependencyUnavailable("Denial resource disclosure rejected")
    elif event.resource is not None:
        kind = (
            "principal" if event.action in {
                "organization.initial-administration", "workspace.initial-administration",
            }
            else "organization" if event.action in ORG_ACTIONS else "workspace"
        )
        if event.resource.kind != kind:
            raise DependencyUnavailable("Management Audit resource mismatch")
    if event.event_type is not expected:
        raise DependencyUnavailable("Unsupported platform Audit event type")
    if event.outcome is Outcome.SUCCEEDED and event.action in {
        "organization.create", "workspace.create",
        "organization.initial-administration", "workspace.initial-administration",
    } and event.resource is None:
        raise DependencyUnavailable("Required creation Audit resource unavailable")


def reconstruct_platform_history(rows, *, previous_digest=None, after_sequence=0):
    if (
        previous_digest is not None
        and (not isinstance(previous_digest, str) or len(previous_digest) != 64)
    ) or type(after_sequence) is not int or after_sequence < 0:
        raise DependencyUnavailable("Unsupported platform Audit verification cursor")
    records, previous, sequence, seen = [], previous_digest, after_sequence, set()
    for row in rows:
        if (
            row["scope_type"] != "platform" or row["schema_version"] != "v1alpha1"
            or row["organization_id"] is not None or row["workspace_id"] is not None
            or row["classification"] != "internal" or row["changed_field_names"] != []
            or any(row[key] is not None for key in (
                "execution_id", "policy_decision_id", "attempt_id", "destination_id",
                "initiating_principal_id", "initiating_principal_type",
                "executing_principal_id", "executing_principal_type",
            ))
            or (row["principal_id"] is None and row["principal_type"] is not None)
            or (
                row["resource_id"] is None
                and (row["resource_kind"] is not None or row["resource_revision"] is not None)
            )
        ):
            raise DependencyUnavailable("Unsupported platform Audit representation")
        principal = None if row["principal_id"] is None else PrincipalReference(
            row["principal_id"], PrincipalType(row["principal_type"]),
        )
        resource = None if row["resource_id"] is None else AuditResource(
            row["resource_id"], row["resource_kind"], row["resource_revision"],
        )
        event = AuditEvent(
            row["audit_event_id"], EventType(row["event_type"]), row["occurred_at"],
            Scope("platform"), row["action"], Outcome(row["outcome"]), row["reason_code"],
            row["request_id"], row["correlation_id"], row["classification"],
            ActorResolution(row["actor_resolution"]), principal=principal, resource=resource,
        )
        _validate_representation(event)
        record = AuditRecord(
            event, row["sequence"], row["previous_digest"], row["integrity_digest"],
        )
        if (
            record.sequence <= sequence or record.previous_digest != previous
            or event.audit_event_id in seen
        ):
            raise DependencyUnavailable("Platform Audit chain unavailable")
        records.append(record)
        seen.add(event.audit_event_id)
        sequence, previous = record.sequence, record.integrity_digest
    return records
