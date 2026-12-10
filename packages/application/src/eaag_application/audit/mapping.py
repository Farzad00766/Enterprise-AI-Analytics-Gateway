"""Explicit canonical AuditEvent mapping; delivery metadata never enters the wire payload."""

from eaag_domain.audit import AuditEvent
from eaag_domain.governance import Scope


def scope_contract(scope: Scope) -> dict[str, object]:
    value: dict[str, object] = {"type": scope.kind}
    if scope.organization_id is not None:
        value["organizationId"] = scope.organization_id.value
    if scope.workspace_id is not None:
        value["workspaceId"] = scope.workspace_id.value
    return value


def audit_event_contract(event: AuditEvent) -> dict[str, object]:
    event.__post_init__()
    result: dict[str, object] = {
        "schemaVersion": event.schema_version,
        "auditEventId": event.audit_event_id,
        "eventType": event.event_type.value,
        "occurredAt": event.occurred_at.isoformat(),
        "scope": scope_contract(event.scope),
        "action": event.action,
        "outcome": event.outcome.value,
        "reasonCode": event.reason_code,
        "requestId": event.request_id,
        "correlationId": event.correlation_id,
        "classification": event.classification,
        "redactedMetadata": {
            "changedFieldNames": list(event.redacted_metadata.changed_field_names),
            **(
                {"attemptId": event.redacted_metadata.attempt_id}
                if event.redacted_metadata.attempt_id
                else {}
            ),
            **(
                {"destinationId": event.redacted_metadata.destination_id}
                if event.redacted_metadata.destination_id
                else {}
            ),
        },
        "actorResolution": event.actor_resolution.value,
    }
    if event.principal is not None:
        result["principal"] = {
            "principalId": event.principal.principal_id,
            "principalType": event.principal.principal_type.value,
        }
    if event.resource is not None:
        result["resource"] = {
            "resourceId": event.resource.resource_id,
            "kind": event.resource.kind,
            **({"revision": event.resource.revision} if event.resource.revision else {}),
        }
    if event.execution_id is not None:
        result["executionId"] = event.execution_id
    if event.policy_decision_id is not None:
        result["policyDecisionId"] = event.policy_decision_id
    return result
