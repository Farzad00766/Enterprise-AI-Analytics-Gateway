"""ORG-R03-OWNER-AUTH-001: response projection/adapter parity, no SQL execution."""
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from eaag_control_plane.organization_runtime import organization_creation_receipt
from eaag_domain.organizations import (
    Organization, OrganizationSettings, Workspace, WorkspaceSettings, WorkspacePolicyCompatibility,
)
from eaag_domain.values import (
    BusinessTimezone, OrganizationId, PrincipalReference, PrincipalType,
    ResourceName, ResourceReference, WorkspaceId,
)
from eaag_persistence.mapping import (
    organization_domain, organization_record, workspace_domain, workspace_record,
)
import acc01_durable_probe as probe

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("sql_mapping_roundtrip", [False, True])
def test_memory_and_postgresql_mutation_models_produce_identical_minimal_receipts(sql_mapping_roundtrip):
    now = datetime(2026, 12, 20, tzinfo=UTC)
    owner = PrincipalReference("distinct-admin", PrincipalType.HUMAN_USER)
    org = Organization.create(
        OrganizationId("org-created"), ResourceName("Created name"), owner,
        OrganizationSettings(BusinessTimezone("UTC"), "en", "hidden-retention", "hidden-locality"),
        now,
    )
    ws_id = WorkspaceId("ws-created")
    settings = WorkspaceSettings((ResourceReference("hidden-policy", "r1"),), BusinessTimezone("Asia/Tehran"))
    workspace = Workspace.create(
        ws_id, org, ResourceName("Default Workspace"), owner, settings, now,
        WorkspacePolicyCompatibility(org.organization_id, ws_id, org.version, settings, True),
    )
    if sql_mapping_roundtrip:
        org = organization_domain(organization_record(org))
        workspace = workspace_domain(workspace_record(workspace))
    expected = {
        "organization": {"organizationId": "org-created", "name": "Created name"},
        "defaultWorkspace": {"organizationId": "org-created", "workspaceId": "ws-created"},
    }
    assert organization_creation_receipt(org, workspace) == expected
    assert probe.validate_creation_receipt(expected) == (expected["organization"], expected["defaultWorkspace"])


def test_http_creation_branch_has_no_resource_read_after_commit():
    source = (ROOT / "apps/control-plane/src/eaag_control_plane/organization_runtime.py").read_text("utf-8")
    branch = source[source.index('        if path == ROOT:\n            if set(value)'):source.index('        if "name" not in value')]
    assert "service.create_organization(token, command)" in branch
    assert "return organization_creation_receipt(organization, default)" in branch
    assert "workspace_result(" not in branch and "workspace_view(" not in branch


def test_probe_distinguishes_committed_receipt_from_separate_authorized_reads():
    receipt = {
        "organization": {"organizationId": "org-a", "name": "Created"},
        "defaultWorkspace": {"organizationId": "org-a", "workspaceId": "ws-a"},
    }
    org = {"organizationId": "org-a", "name": "Created", "version": 1}
    workspace = {"organizationId": "org-a", "workspaceId": "ws-a", "name": probe.DEFAULT_WORKSPACE, "version": 1}
    with patch.object(probe, "_TRACE", probe.ProbeTrace("journey")), \
         patch.object(probe, "request", return_value=(201, {}, receipt, None)) as request, \
         patch.object(probe, "read_organization", return_value=org) as read_org, \
         patch.object(probe, "read_workspace", return_value=workspace) as read_ws:
        assert probe.create_organization("synthetic-token", "Created", "admin") == (org, workspace)
    request.assert_called_once()
    read_org.assert_called_once()
    read_ws.assert_called_once()


@pytest.mark.parametrize("invalid", [
    {"organization": {}, "defaultWorkspace": {}},
    {"organization": {"organizationId": "org-a", "name": "Name"},
     "defaultWorkspace": {"organizationId": "org-b", "workspaceId": "ws-a"}},
    {"organization": {"organizationId": "org-a", "name": "Name"},
     "defaultWorkspace": {"organizationId": "org-a", "workspaceId": "ws-a", "settings": {}}},
])
def test_probe_rejects_nonminimal_or_mismatched_receipts(invalid):
    with pytest.raises(probe.ProbeFailure):
        probe.validate_creation_receipt(invalid)
