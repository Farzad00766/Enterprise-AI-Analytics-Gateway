"""Authoritative management approval and durable-intent binding contracts.

The binding is server-issued and independently verified/consumed at the coordinated
execution boundary. No caller-supplied boolean, arbitrary ID, GUC or selector
substitutes for the protected durable approval and intent records.
"""

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from eaag_domain.errors import InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import PrincipalReference, identifier

APPROVAL_OPERATIONS = frozenset({
    "organization.create", "organization.initial-administration", "organization.update",
    "organization.settings.update", "organization.suspend", "organization.reactivate",
    "workspace.create", "workspace.update", "workspace.settings.update",
    "workspace.suspend", "workspace.reactivate",
})
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_NULL_PART = "<null>"


def payload_digest(parts) -> str:
    """Mirror the SQL payload digest exactly (ordered parts, chr(31), <null>)."""
    values = []
    for part in parts:
        values.append(_NULL_PART if part is None else str(part))
    return hashlib.sha256("\x1f".join(values).encode("utf-8")).hexdigest()


def organization_payload(operation, approval_org, approval_ws, policy,
                         org_id, workspace_id, name, timezone, locale, retention,
                         locality, role_org, role_ws, assignment_org, assignment_ws,
                         request_id, event_create, event_workspace, event_admin):
    return payload_digest([
        "organization.execution", operation, approval_org, approval_ws, policy, org_id,
        workspace_id, name, timezone, locale, retention, locality, role_org, role_ws,
        assignment_org, assignment_ws, request_id, event_create, event_workspace, event_admin,
    ])


def organization_update_payload(operation, org, policy, expected, name, timezone, locale,
                                retention, locality, request_id, event_id):
    return payload_digest([
        "organization.execution", operation, org, policy, str(expected), name, timezone,
        locale, retention, locality, request_id, event_id,
    ])


def workspace_create_payload(operation, org, policy, workspace_id, name, timezone,
                             policy_refs, request_id, event_id):
    return payload_digest([
        "workspace.execution", operation, org, policy, workspace_id, name, timezone,
        policy_refs, request_id, event_id,
    ])


def workspace_create_hierarchy_payload(operation, org, policy, workspace_id,
                                       parent_workspace_id, name, timezone,
                                       policy_refs, request_id, event_id):
    """Payload including the immutable parent link; mirrors acc01 execution SQL."""
    return payload_digest([
        "workspace.execution", operation, org, policy, workspace_id,
        parent_workspace_id, name, timezone, policy_refs, request_id, event_id,
    ])


def workspace_create_initial_admin_payload(
    operation, org, policy, workspace_id, parent_workspace_id, name, timezone,
    policy_refs, administrator_id, role_id, assignment_id, request_id,
    event_id, event_admin_id,
):
    """Bind workspace creation plus explicit initial administrator provisioning."""
    return payload_digest([
        "workspace.execution", operation, org, policy, workspace_id,
        parent_workspace_id, name, timezone, policy_refs, administrator_id,
        role_id, assignment_id, request_id, event_id, event_admin_id,
    ])


def workspace_update_payload(operation, org, policy, workspace_id, expected, name,
                             timezone, policy_refs, request_id, event_id):
    return payload_digest([
        "workspace.execution", operation, org, policy, workspace_id, str(expected), name,
        timezone, policy_refs, request_id, event_id,
    ])


@dataclass(frozen=True, slots=True)
class ManagementApprovalBinding:
    approval_id: str
    intent_id: str
    actor: PrincipalReference
    operator: PrincipalReference
    subject: PrincipalReference
    operation: str
    scope: Scope
    policy_ref: str
    correlation_ref: str
    payload_digest: str
    session_digest: str
    issued_at: datetime
    expires_at: datetime

    def __post_init__(self):
        identifier(self.approval_id)
        identifier(self.intent_id)
        identifier(self.policy_ref)
        identifier(self.correlation_ref)
        if not isinstance(self.payload_digest, str) or not _SHA256.fullmatch(
            self.payload_digest
        ):
            raise InvalidValue("Approval payload digest required")
        if not isinstance(self.session_digest, str) or not _SHA256.fullmatch(
            self.session_digest
        ):
            raise InvalidValue("Approval session digest required")
        for principal in (self.actor, self.operator, self.subject):
            if not isinstance(principal, PrincipalReference):
                raise InvalidValue("Verified approval principals required")
        if self.actor.principal_id == self.operator.principal_id:
            raise InvalidValue("Actor and operator must differ")
        if self.actor.principal_type.value != "human-user":
            raise InvalidValue("Human business actor required")
        if self.operation not in APPROVAL_OPERATIONS:
            raise InvalidValue("Unsupported management approval operation")
        if not isinstance(self.scope, Scope) or self.scope.kind not in {
            "platform", "organization", "workspace",
        }:
            raise InvalidValue("Explicit approval scope required")
        if self.scope.kind == "platform" and self.scope.organization_id is not None:
            raise InvalidValue("Platform approval cannot carry an organization")
        if self.scope.kind != "platform" and self.scope.organization_id is None:
            raise InvalidValue("Scoped approval requires an organization")
        if self.scope.kind == "workspace" and self.scope.workspace_id is None:
            raise InvalidValue("Workspace approval requires a workspace")
        if self.issued_at >= self.expires_at:
            raise InvalidValue("Invalid approval validity")

    def organization_value(self):
        return self.scope.organization_id.value if self.scope.organization_id else None

    def workspace_value(self):
        return self.scope.workspace_id.value if self.scope.workspace_id else None


class ApprovalIssuer(Protocol):
    def issue(self, binding: ManagementApprovalBinding) -> bool: ...


class ApprovalConsumer(Protocol):
    def consume(
        self,
        approval_id: str,
        intent_id: str,
        actor: PrincipalReference,
        subject: PrincipalReference,
        operation: str,
        scope: Scope,
        policy_ref: str,
        payload_digest: str,
        session_digest: str,
    ) -> bool: ...
