"""Private explicit aggregate/record mappings, not public wire contracts."""

from collections.abc import Mapping
from typing import Any

from eaag_domain.errors import InvalidValue
from eaag_domain.organizations import (
    Organization,
    OrganizationSettings,
    OrganizationStatus,
    Workspace,
    WorkspaceSettings,
    WorkspaceStatus,
)
from eaag_domain.values import (
    BusinessTimezone,
    ConcurrencyVersion,
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    ResourceReference,
    WorkspaceId,
)


def common_record(value: Organization | Workspace) -> dict[str, Any]:
    return {
        "organization_id": value.organization_id.value,
        "name": value.name.value,
        "owner_id": value.owner.principal_id,
        "owner_type": value.owner.principal_type.value,
        "status": value.status.value,
        "version": value.version.value,
        "created_at": value.created_at,
        "updated_at": value.updated_at,
    }


def organization_record(value: Organization) -> dict[str, Any]:
    return common_record(value) | {
        "business_timezone": value.settings.business_timezone.value,
        "locale": value.settings.locale,
        "retention_policy_ref": value.settings.retention_policy_ref,
        "locality_policy_ref": value.settings.locality_policy_ref,
    }


def workspace_record(value: Workspace) -> dict[str, Any]:
    return common_record(value) | {
        "workspace_id": value.workspace_id.value,
        "parent_workspace_id": (
            value.parent_workspace_id.value
            if value.parent_workspace_id is not None else None
        ),
        "business_timezone": value.settings.business_timezone.value
        if value.settings.business_timezone
        else None,
        "policy_refs": [
            {"resourceId": ref.resource_id, "revision": ref.revision}
            for ref in value.settings.policy_refs
        ],
    }


def organization_domain(row: Mapping[str, Any]) -> Organization:
    try:
        return Organization(
            OrganizationId(row["organization_id"]),
            ResourceName(row["name"]),
            PrincipalReference(row["owner_id"], PrincipalType(row["owner_type"])),
            OrganizationSettings(
                BusinessTimezone(row["business_timezone"]),
                row["locale"],
                row["retention_policy_ref"],
                row["locality_policy_ref"],
            ),
            OrganizationStatus(row["status"]),
            ConcurrencyVersion(row["version"]),
            row["created_at"],
            row["updated_at"],
        )
    except (KeyError, TypeError, ValueError):
        raise InvalidValue("Stored organization state is invalid") from None


def workspace_domain(row: Mapping[str, Any]) -> Workspace:
    try:
        refs = row["policy_refs"]
        if not isinstance(refs, list) or any(
            not isinstance(ref, dict) or set(ref) != {"resourceId", "revision"} for ref in refs
        ):
            raise InvalidValue("Stored workspace policy references are invalid")
        parent = (
            row["parent_workspace_id"]
            if "parent_workspace_id" in row and row["parent_workspace_id"] is not None
            else None
        )
        return Workspace(
            WorkspaceId(row["workspace_id"]),
            OrganizationId(row["organization_id"]),
            ResourceName(row["name"]),
            PrincipalReference(row["owner_id"], PrincipalType(row["owner_type"])),
            WorkspaceSettings(
                tuple(ResourceReference(ref["resourceId"], ref["revision"]) for ref in refs),
                BusinessTimezone(row["business_timezone"])
                if row["business_timezone"] is not None
                else None,
            ),
            WorkspaceStatus(row["status"]),
            ConcurrencyVersion(row["version"]),
            row["created_at"],
            row["updated_at"],
            parent_workspace_id=WorkspaceId(parent) if parent is not None else None,
        )
    except (KeyError, TypeError, ValueError):
        raise InvalidValue("Stored workspace state is invalid") from None
