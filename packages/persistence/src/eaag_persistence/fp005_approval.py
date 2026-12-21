"""Bounded approval issuance and atomic execution adapters.

The SQL functions independently enforce operator/management session boundaries,
SERIALIZABLE, authoritative actor authority, durable-intent binding and atomic
consumption. These adapters only marshal typed parameters and never grant
authority, open connections or manage transactions.
"""

from eaag_application.audit.approval_binding import ManagementApprovalBinding
from eaag_domain.errors import InvalidValue
from sqlalchemy import text

_ISSUE = text(
    "SELECT governance.fp005_issue_management_approval_bound("
    ":approval,:intent,:actor,:actor_type,:operator,:subject,:operation,:org,:ws,"
    ":policy,:correlation,:payload_digest,:session,:issued,:expires)"
)


class FP005ApprovalIssuer:
    def __init__(self, connection):
        self._connection = connection

    def issue(self, binding):
        if not isinstance(binding, ManagementApprovalBinding):
            raise InvalidValue("Typed management approval binding required")
        return self._connection.execute(_ISSUE, {
            "approval": binding.approval_id,
            "intent": binding.intent_id,
            "actor": binding.actor.principal_id,
            "actor_type": binding.actor.principal_type.value,
            "operator": binding.operator.principal_id,
            "subject": binding.subject.principal_id,
            "operation": binding.operation,
            "org": binding.organization_value(),
            "ws": binding.workspace_value(),
            "policy": binding.policy_ref,
            "correlation": binding.correlation_ref,
            "payload_digest": binding.payload_digest,
            "session": binding.session_digest,
            "issued": binding.issued_at,
            "expires": binding.expires_at,
        }).scalar_one()


class FP005ManagementExecutionBinding:
    """Marshal only closed execution entrypoint calls; no connection ownership."""

    def __init__(self, connection):
        self._connection = connection

    @staticmethod
    def _binding_parameters(binding, operation, approval_org, approval_ws, policy_digest):
        if not isinstance(binding, ManagementApprovalBinding):
            raise InvalidValue("Typed management approval binding required")
        if binding.operation != operation:
            raise InvalidValue("Approval operation mismatch")
        return {
            "approval": binding.approval_id,
            "intent": binding.intent_id,
            "session": binding.session_digest,
            "actor": binding.actor.principal_id,
            "actor_type": binding.actor.principal_type.value,
            "subject": binding.subject.principal_id,
            "operation": operation,
            "org": approval_org,
            "ws": approval_ws,
            "policy": binding.policy_ref,
            "_digest": policy_digest,
        }

    def execute_organization_create(
        self, binding, *, org_id, workspace_id, name, timezone, locale, retention,
        locality, role_org, role_ws, assignment_org, assignment_ws, now, request_id,
        event_create, event_workspace, event_admin, digest_create, digest_workspace,
        digest_admin,
    ):
        from eaag_application.audit.approval_binding import organization_payload

        operation = binding.operation
        if operation not in {"organization.create", "organization.initial-administration"}:
            raise InvalidValue("Organization execution operation required")
        approval_org, approval_ws = binding.organization_value(), binding.workspace_value()
        digest = organization_payload(
            operation, approval_org, approval_ws, binding.policy_ref, org_id,
            workspace_id, name, timezone, locale, retention, locality, role_org, role_ws,
            assignment_org, assignment_ws, request_id, event_create, event_workspace,
            event_admin,
        )
        params = self._binding_parameters(
            binding, operation, approval_org, approval_ws, digest,
        )
        params.update({
            "org_id": org_id,
            "workspace_id": workspace_id,
            "name": name,
            "timezone": timezone,
            "locale": locale,
            "retention": retention,
            "locality": locality,
            "role_org": role_org,
            "role_ws": role_ws,
            "assignment_org": assignment_org,
            "assignment_ws": assignment_ws,
            "now": now,
            "request": request_id,
            "event_create": event_create,
            "event_workspace": event_workspace,
            "event_admin": event_admin,
            "digest_create": digest_create,
            "digest_workspace": digest_workspace,
            "digest_admin": digest_admin,
        })
        return self._call(
            "governance.fp005_execute_organization_create("
            ":approval,:intent,:session,:actor,:actor_type,:subject,:operation,:org,:ws,"
            ":policy,:org_id,:workspace_id,:name,:timezone,:locale,:retention,:locality,"
            ":role_org,:role_ws,:assignment_org,:assignment_ws,:now,:request,"
            ":event_create,:event_workspace,:event_admin,:digest_create,"
            ":digest_workspace,:digest_admin)",
            params,
        )

    def execute_organization_update(
        self, binding, *, expected, now, name, timezone, locale, retention, locality,
        request_id, event_id, event_digest,
    ):
        from eaag_application.audit.approval_binding import organization_update_payload

        operation = binding.operation
        if operation not in {
            "organization.update", "organization.settings.update",
            "organization.suspend", "organization.reactivate",
        }:
            raise InvalidValue("Organization update operation required")
        approval_org, approval_ws = binding.organization_value(), binding.workspace_value()
        digest = organization_update_payload(
            operation, approval_org, binding.policy_ref, expected, name, timezone,
            locale, retention, locality, request_id, event_id,
        )
        params = self._binding_parameters(
            binding, operation, approval_org, approval_ws, digest,
        )
        params.update({
            "expected": expected,
            "now": now,
            "name": name,
            "timezone": timezone,
            "locale": locale,
            "retention": retention,
            "locality": locality,
            "request": request_id,
            "event_id": event_id,
            "event_digest": event_digest,
        })
        return self._call(
            "governance.fp005_execute_organization_update("
            ":approval,:intent,:session,:actor,:actor_type,:subject,:operation,:org,:ws,"
            ":policy,:expected,:now,:name,:timezone,:locale,:retention,:locality,"
            ":request,:event_id,:event_digest)",
            params,
        )

    def execute_workspace_create(
        self, binding, *, workspace_id, name, timezone, policy_refs, now, request_id,
        event_id, event_digest,
    ):
        from eaag_application.audit.approval_binding import workspace_create_payload

        operation = binding.operation
        if operation != "workspace.create":
            raise InvalidValue("Workspace create operation required")
        approval_org, approval_ws = binding.organization_value(), binding.workspace_value()
        digest = workspace_create_payload(
            operation, approval_org, binding.policy_ref, workspace_id, name, timezone,
            policy_refs, request_id, event_id,
        )
        params = self._binding_parameters(
            binding, operation, approval_org, approval_ws, digest,
        )
        params.update({
            "workspace_id": workspace_id,
            "name": name,
            "timezone": timezone,
            "policy_refs": policy_refs,
            "now": now,
            "request": request_id,
            "event_id": event_id,
            "event_digest": event_digest,
        })
        return self._call(
            "governance.fp005_execute_workspace_create("
            ":approval,:intent,:session,:actor,:actor_type,:subject,:operation,:org,:ws,"
            ":policy,:workspace_id,:name,:timezone,:policy_refs,:now,:request,"
            ":event_id,:event_digest)",
            params,
        )

    def execute_workspace_create_hierarchy(
        self, binding, *, workspace_id, parent_workspace_id, name, timezone,
        policy_refs, now, request_id, event_id, event_digest,
    ):
        from eaag_application.audit.approval_binding import (
            workspace_create_hierarchy_payload,
        )

        operation = binding.operation
        if operation != "workspace.create":
            raise InvalidValue("Workspace create operation required")
        approval_org, approval_ws = binding.organization_value(), binding.workspace_value()
        digest = workspace_create_hierarchy_payload(
            operation, approval_org, binding.policy_ref, workspace_id,
            parent_workspace_id, name, timezone, policy_refs, request_id, event_id,
        )
        params = self._binding_parameters(
            binding, operation, approval_org, approval_ws, digest,
        )
        params.update({
            "workspace_id": workspace_id,
            "parent_workspace_id": parent_workspace_id,
            "name": name,
            "timezone": timezone,
            "policy_refs": policy_refs,
            "now": now,
            "request": request_id,
            "event_id": event_id,
            "event_digest": event_digest,
        })
        return self._call(
            "governance.acc01_execute_workspace_create("
            ":approval,:intent,:session,:actor,:actor_type,:subject,:operation,:org,:ws,"
            ":policy,:workspace_id,:parent_workspace_id,:name,:timezone,:policy_refs,:now,"
            ":request,:event_id,:event_digest)",
            params,
        )

    def execute_workspace_create_initial_admin(
        self, binding, *, workspace_id, parent_workspace_id, name, timezone,
        policy_refs, administrator_id, role_id, assignment_id, now, request_id,
        event_id, event_digest, event_admin_id, event_admin_digest,
    ):
        from eaag_application.audit.approval_binding import (
            workspace_create_initial_admin_payload,
        )

        operation = binding.operation
        if operation != "workspace.create":
            raise InvalidValue("Workspace create operation required")
        approval_org, approval_ws = binding.organization_value(), binding.workspace_value()
        digest = workspace_create_initial_admin_payload(
            operation, approval_org, binding.policy_ref, workspace_id,
            parent_workspace_id, name, timezone, policy_refs, administrator_id,
            role_id, assignment_id, request_id, event_id, event_admin_id,
        )
        params = self._binding_parameters(
            binding, operation, approval_org, approval_ws, digest,
        )
        params.update({
            "workspace_id": workspace_id,
            "parent_workspace_id": parent_workspace_id,
            "name": name,
            "timezone": timezone,
            "policy_refs": policy_refs,
            "administrator_id": administrator_id,
            "role_id": role_id,
            "assignment_id": assignment_id,
            "now": now,
            "request_id": request_id,
            "event_id": event_id,
            "event_digest": event_digest,
            "event_admin_id": event_admin_id,
            "event_admin_digest": event_admin_digest,
        })
        return self._call(
            "governance.acc01_execute_workspace_create_initial_admin("
            ":approval,:intent,:session,:actor,:actor_type,:subject,:operation,:org,:ws,"
            ":policy,:workspace_id,:parent_workspace_id,:name,:timezone,:policy_refs,"
            ":administrator_id,:role_id,:assignment_id,:now,:request_id,:event_id,"
            ":event_digest,:event_admin_id,:event_admin_digest)",
            params,
        )

    def execute_workspace_update(
        self, binding, *, expected, now, name, timezone, policy_refs, request_id,
        event_id, event_digest,
    ):
        from eaag_application.audit.approval_binding import workspace_update_payload

        operation = binding.operation
        if operation not in {
            "workspace.update", "workspace.settings.update",
            "workspace.suspend", "workspace.reactivate",
        }:
            raise InvalidValue("Workspace update operation required")
        approval_org, approval_ws = binding.organization_value(), binding.workspace_value()
        digest = workspace_update_payload(
            operation, approval_org, binding.policy_ref, approval_ws, expected, name,
            timezone, policy_refs, request_id, event_id,
        )
        params = self._binding_parameters(
            binding, operation, approval_org, approval_ws, digest,
        )
        params.update({
            "expected": expected,
            "now": now,
            "name": name,
            "timezone": timezone,
            "policy_refs": policy_refs,
            "request": request_id,
            "event_id": event_id,
            "event_digest": event_digest,
        })
        return self._call(
            "governance.fp005_execute_workspace_update("
            ":approval,:intent,:session,:actor,:actor_type,:subject,:operation,:org,:ws,"
            ":policy,:expected,:now,:name,:timezone,:policy_refs,:request,"
            ":event_id,:event_digest)",
            params,
        )

    def _call(self, sql, params):
        params = {k: v for k, v in params.items() if not k.startswith("_")}
        return self._connection.execute(text("SELECT " + sql), params).scalar_one()


class FP005ApprovalConsumer:
    """Retired standalone consume adapter; intentionally fails before SQL.

    Approvals may only be consumed atomically by the bounded execution entrypoints.
    """

    def __init__(self, connection=None):
        self._connection = connection

    def consume(self, *args, **kwargs):
        raise InvalidValue(
            "Standalone approval consumption is forbidden; use atomic management execution"
        )
