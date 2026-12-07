"""Explicit JSON-compatible shape mapping, not a competing public DTO schema."""

from datetime import UTC, datetime

from eaag_domain.organizations import (
    Organization,
    OrganizationSettings,
    Workspace,
    WorkspaceSettings,
)
from eaag_domain.values import PrincipalReference


def principal_to_contract(principal: PrincipalReference) -> dict[str, object]:
    return {"principalId": principal.principal_id, "principalType": principal.principal_type.value}


def organization_settings_to_contract(settings: OrganizationSettings) -> dict[str, object]:
    value: dict[str, object] = {
        "businessTimezone": settings.business_timezone.value,
        "locale": settings.locale,
    }
    if settings.retention_policy_ref is not None:
        value["retentionPolicyRef"] = settings.retention_policy_ref
    if settings.locality_policy_ref is not None:
        value["localityPolicyRef"] = settings.locality_policy_ref
    return value


def workspace_settings_to_contract(settings: WorkspaceSettings) -> dict[str, object]:
    value: dict[str, object] = {
        "policyRefs": [
            {"resourceId": ref.resource_id, "revision": ref.revision}
            for ref in settings.policy_refs
        ],
    }
    if settings.business_timezone is not None:
        value["businessTimezone"] = settings.business_timezone.value
    return value


def _timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def organization_to_contract(organization: Organization) -> dict[str, object]:
    return {
        "organizationId": organization.organization_id.value,
        "name": organization.name.value,
        "status": organization.status.value,
        "owner": principal_to_contract(organization.owner),
        "settings": organization_settings_to_contract(organization.settings),
        "version": organization.version.value,
        "createdAt": _timestamp(organization.created_at),
        "updatedAt": _timestamp(organization.updated_at),
    }


def workspace_to_contract(workspace: Workspace) -> dict[str, object]:
    return {
        "workspaceId": workspace.workspace_id.value,
        "organizationId": workspace.organization_id.value,
        "name": workspace.name.value,
        "owner": principal_to_contract(workspace.owner),
        "status": workspace.status.value,
        "settings": workspace_settings_to_contract(workspace.settings),
        "version": workspace.version.value,
        "createdAt": _timestamp(workspace.created_at),
        "updatedAt": _timestamp(workspace.updated_at),
    }
