"""Closed P01 Audit vocabulary; direction/authorization stays in the owning PDP."""

from eaag_domain.audit import ActorResolution, AuditEvent, EventType, Outcome
from eaag_domain.errors import InvalidValue
from eaag_domain.values import PrincipalType


IAM_READS = frozenset({
    "identity.list", "identity.read", "organization.identity.list",
    "organization.identity.read", "identity.sessions.read", "identity.activity.read",
    "organization.identity.activity.read", "identity.operation.read", "membership.read", "membership.scopes.read",
})
IAM_PRINCIPAL_WRITES = frozenset({
    "identity.create", "identity.update", "identity.suspend", "identity.reactivate",
    "identity.sessions.revoke",
})
IAM_MEMBERSHIP_WRITES = frozenset({
    "membership.add", "membership.suspend", "membership.reactivate", "membership.revoke",
})
IAM_OPERATOR_WRITES = frozenset({"identity.subject.admit"})
IAM_AUTHORIZATION_ACTIONS = frozenset({"membership.manage", "workspace.membership.manage"})
IAM_ACTIONS = (
    IAM_READS | IAM_PRINCIPAL_WRITES | IAM_MEMBERSHIP_WRITES | IAM_OPERATOR_WRITES
    | IAM_AUTHORIZATION_ACTIONS | {"identity.management.enroll"}
)


def iam_event_type(action, *, denied=False):
    if action not in IAM_ACTIONS:
        raise InvalidValue("Unsupported IAM Audit action")
    if denied:
        return EventType.AUTHORIZATION_DENIED
    if action in IAM_READS:
        return EventType.RESOURCE_READ
    if action == "identity.management.enroll":
        return EventType.ROLE_ASSIGNMENT
    if action in IAM_PRINCIPAL_WRITES | IAM_OPERATOR_WRITES:
        return EventType.PRINCIPAL_CHANGE
    if action in IAM_MEMBERSHIP_WRITES:
        return EventType.MEMBERSHIP_CHANGE
    raise InvalidValue("Authorization action is not a successful mutation")


def validate_iam_event(event: AuditEvent):
    event.__post_init__()
    denied = event.outcome is Outcome.DENIED
    if (
        event.reason_code != "iam-p01"
        or event.actor_resolution is not ActorResolution.AUTHENTICATED
        or event.principal is None or event.principal.principal_type is not PrincipalType.HUMAN_USER
        or event.outcome not in {Outcome.SUCCEEDED, Outcome.DENIED}
        or event.event_type is not iam_event_type(event.action, denied=denied)
        or event.redacted_metadata.changed_field_names
        or event.redacted_metadata.attempt_id is not None
        or event.redacted_metadata.destination_id is not None
        or event.execution_id is not None or event.policy_decision_id is not None
        or event.classification != "internal"
    ):
        raise InvalidValue("Invalid canonical IAM Audit event")
    if denied:
        if event.resource is not None:
            raise InvalidValue("Denial must not disclose a target")
    else:
        expected_kind = (
            "operation" if event.action == "identity.operation.read" else
            "directory" if event.action in {"identity.list", "organization.identity.list"} else "principal"
        )
        if event.resource is None or event.resource.kind != expected_kind or event.resource.revision is not None:
            raise InvalidValue("Minimal IAM Audit target required")
        if event.action.startswith("organization.identity.") and event.scope.kind != "organization":
            raise InvalidValue("Organization Audit scope required")
        if event.action.startswith("membership.") and event.scope.kind not in {"organization", "workspace"}:
            raise InvalidValue("Membership Audit scope required")
        if event.action in IAM_PRINCIPAL_WRITES | {"identity.list", "identity.read", "identity.sessions.read", "identity.activity.read"} and event.scope.kind != "platform":
            raise InvalidValue("Platform identity Audit scope required")
        if event.action in IAM_OPERATOR_WRITES and event.scope.kind not in {"organization", "workspace"}:
            raise InvalidValue("Scoped operator Audit meta required")
