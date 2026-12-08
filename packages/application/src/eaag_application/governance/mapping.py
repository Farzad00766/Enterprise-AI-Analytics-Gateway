"""Canonical wire parity, no authorization response DTO or secret-bearing projections."""

from eaag_domain.governance import Permission, Role, RoleAssignment, Scope
from eaag_domain.organizations import OrganizationMembership, WorkspaceMembership


def scope_contract(value: Scope) -> dict[str, object]:
    result: dict[str, object] = {"type": value.kind}
    if value.organization_id is not None:
        result["organizationId"] = value.organization_id.value
    if value.workspace_id is not None:
        result["workspaceId"] = value.workspace_id.value
    return result


def membership_contract(value: OrganizationMembership | WorkspaceMembership) -> dict[str, object]:
    result: dict[str, object] = {
        "organizationId": value.organization_id.value,
        "principalId": value.principal_id,
        "status": value.status.value,
        "version": value.version.value,
    }
    if isinstance(value, WorkspaceMembership):
        result["workspaceId"] = value.workspace_id.value
    return result


def role_contract(value: Role) -> dict[str, object]:
    return {
        "roleId": value.role_id,
        "name": value.name.value,
        "scope": scope_contract(value.scope),
        "permissions": list(value.permissions),
        "version": value.version.value,
    }


def assignment_contract(value: RoleAssignment) -> dict[str, object]:
    return {
        "assignmentId": value.assignment_id,
        "principal": {
            "principalId": value.principal.principal_id,
            "principalType": value.principal.principal_type.value,
        },
        "roleId": value.role_id,
        "scope": scope_contract(value.scope),
        "version": value.version.value,
        "status": value.status,
    }


def permission_contract(value: Permission) -> dict[str, object]:
    return {
        "permissionId": value.permission_id,
        "description": value.description,
        "scopeType": value.scope_type,
    }
