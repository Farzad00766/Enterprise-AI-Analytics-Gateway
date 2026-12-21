"""Owner-run durable hierarchical organization/workspace journey probe.

Reuses the accepted sanitized request/trace primitives. No Docker, database or
network operation occurs on import; execution is Owner-only against the
numeric-loopback ACC-01 task runtime. Evidence never contains passwords, tokens,
cookies, raw response bodies or connection details.
"""

import argparse
import json
import os
import sys
import urllib.parse
from pathlib import Path

import acc01_durable_probe as base

IDENTIFIER = base.IDENTIFIER
TASK = base.TASK
ORG_PREFIX = "ACC-01-ORG"
DEFAULT_WORKSPACE = "Default Workspace"
CHILD_WORKSPACE = "Hierarchy Child Workspace"
ROOT_WORKSPACE = "Hierarchy Root Workspace"
CHECKPOINT_KEYS = {
    "schemaVersion", "taskId", "organizationId", "organizationName",
    "organizationVersion", "defaultWorkspaceId", "defaultWorkspaceVersion",
    "childWorkspaceId", "childWorkspaceName",
    "rootWorkspaceId", "rootWorkspaceName", "otherOrganizationId",
}


def _hierarchy_resource(value, *, workspace):
    row = base.validate_resource(value, workspace=workspace)
    if workspace:
        if not {"parentId", "effectiveStatus", "blockingReason", "path", "pathRestricted"} <= set(row):
            base._contract_failure()
        if row["effectiveStatus"] not in {"active", "blocked"}:
            base._contract_failure()
        if row["effectiveStatus"] == "active" and row["blockingReason"] is not None:
            base._contract_failure()
        if row["effectiveStatus"] == "blocked" and not isinstance(row["blockingReason"], str):
            base._contract_failure()
    elif not {"effectiveStatus", "blockingReason"} <= set(row):
        base._contract_failure()
    return row


def _find_organization(token, name, *, step_id, operation):
    query = urllib.parse.urlencode({"offset": 0, "limit": 25, "search": name})
    with base.probe_step(
        step_id, operation, "GET", "/api/v1/organizations", 200,
    ):
        status, _, body, _ = base.request("GET", "/api/v1/organizations?" + query, token=token)
        base.expect(status, 200, "organization discovery")
        page = body
        if not isinstance(page, dict) or set(page) != {"items", "total", "offset", "limit"}:
            base._contract_failure()
        items = page["items"]
        if not isinstance(items, list):
            base._contract_failure()
        matches = [_hierarchy_resource(item, workspace=False) for item in items
                   if isinstance(item, dict) and item.get("name") == name]
        return matches


def _read_organization(token, organization_id, *, step_id):
    with base.probe_step(
        step_id, "read_organization", "GET",
        "/api/v1/organizations/{organizationId}", 200,
    ):
        status, _, body, _ = base.request(
            "GET", f"/api/v1/organizations/{organization_id}", token=token,
        )
        base.expect(status, 200, "read organization")
        value = _hierarchy_resource(body, workspace=False)
        if value["organizationId"] != organization_id:
            base._contract_failure()
        return value


def _read_workspace(token, organization_id, workspace_id, *, step_id):
    with base.probe_step(
        step_id, "read_workspace", "GET", "/api/v1/workspaces/{workspaceId}", 200,
    ):
        status, _, body, _ = base.request(
            "GET", f"/api/v1/workspaces/{workspace_id}", token=token,
        )
        base.expect(status, 200, "read workspace")
        value = _hierarchy_resource(body, workspace=True)
        if value["workspaceId"] != workspace_id or value["organizationId"] != organization_id:
            base._contract_failure()
        return value


def _delete_allowed_but_private(token, path, *, step_id):
    """Concealed paths must remain 404 even when the resource was just created."""
    with base.probe_step(step_id, "concealed_resource_denial", "GET", path, 404):
        status, _, body, _ = base.request("GET", path, token=token)
        base.expect(status, 404, "concealed resource denial")
        base.expect_error(body, "not_found")


def _create_workspace(token, organization_id, body, *, step_id, operation):
    with base.probe_step(
        step_id, operation, "POST",
        "/api/v1/organizations/{organizationId}/workspaces", 201,
    ):
        status, _, value, _ = base.request(
            "POST", f"/api/v1/organizations/{organization_id}/workspaces",
            token=token, body=body,
        )
        base.expect(status, 201, "create workspace")
        row = _hierarchy_resource(value, workspace=True)
        if row["organizationId"] != organization_id:
            base._contract_failure()
        return row


def _load_checkpoint(path):
    if (
        not isinstance(path, Path) or path.is_symlink()
        or not path.is_file() or path.stat().st_size > 16384
    ):
        base._checkpoint_failure()
    try:
        state = json.loads(path.read_text("utf-8"))
    except (OSError, UnicodeError, ValueError):
        base._checkpoint_failure()
    task = os.environ.get("NEXUS_DEMO_TASK_ID", "")
    if (
        not isinstance(state, dict) or set(state) != CHECKPOINT_KEYS
        or state.get("schemaVersion") != "acc01-org-checkpoint-v1"
        or state.get("taskId") != task
        or TASK.fullmatch(task) is None
        or not all(IDENTIFIER.fullmatch(str(state.get(key, ""))) for key in (
            "organizationId", "defaultWorkspaceId", "childWorkspaceId",
            "rootWorkspaceId", "otherOrganizationId",
        ))
        or not isinstance(state.get("organizationName"), str)
        or not isinstance(state.get("childWorkspaceName"), str)
        or not isinstance(state.get("rootWorkspaceName"), str)
        or any(
            type(state.get(key)) is not int or state[key] < 1
            for key in ("organizationVersion", "defaultWorkspaceVersion")
        )
    ):
        base._checkpoint_failure()
    return state


def _write_checkpoint(path, state):
    if not path.parent.is_dir() or path.exists() or path.is_symlink():
        base._checkpoint_failure()
    created = False
    try:
        with path.open("x", encoding="utf-8") as stream:
            created = True
            json.dump(state, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
    except (OSError, UnicodeError):
        if created:
            try:
                if path.is_file() and not path.is_symlink():
                    path.unlink()
            except OSError:
                pass
        raise base.ProbeFailure(
            "ACC01_ORG_PROBE_CHECKPOINT_WRITE_FAILED", "persistence_failure",
        ) from None


def _create_or_find_organization(token, admin, task, name):
    matches = _find_organization(
        token, name, step_id="organization.discover", operation="discover_task_organization",
    )
    if len(matches) > 1:
        base._validation_failure("ACC01_ORG_PROBE_DUPLICATE_ORGANIZATION")
    if matches:
        return matches[0], None
    organization, workspace = base.create_organization(
        token, name, admin, step_id="organization.create", operation="create_task_organization",
    )
    organization = _hierarchy_resource(organization, workspace=False)
    workspace = _hierarchy_resource(workspace, workspace=True)
    if (
        organization["name"] != name
        or workspace["organizationId"] != organization["organizationId"]
        or workspace["name"] != DEFAULT_WORKSPACE or workspace["parentId"] is not None
        or workspace["effectiveStatus"] != "active" or workspace["pathRestricted"] is not False
    ):
        base._contract_failure()
    return organization, workspace


def _default_workspace(token, organization_id):
    query = urllib.parse.urlencode({
        "offset": 0, "limit": 25, "search": DEFAULT_WORKSPACE,
        "parentId": "root",
    })
    with base.probe_step(
        "workspace.default.discover", "discover_default_workspace", "GET",
        "/api/v1/organizations/{organizationId}/workspaces", 200,
    ):
        status, _, page, _ = base.request(
            "GET", f"/api/v1/organizations/{organization_id}/workspaces?" + query,
            token=token,
        )
        base.expect(status, 200, "discover default workspace")
        if not isinstance(page, dict) or set(page) != {"items", "total", "offset", "limit"}:
            base._contract_failure()
        rows = [_hierarchy_resource(item, workspace=True) for item in page["items"]]
        matches = [row for row in rows if row["name"] == DEFAULT_WORKSPACE and row["parentId"] is None]
        if len(matches) != 1:
            base._validation_failure("ACC01_ORG_PROBE_DEFAULT_WORKSPACE_MISSING")
        return matches[0]


def _journey(admin, checkpoint):
    task = os.environ.get("NEXUS_DEMO_TASK_ID", "")
    with base.probe_step("environment.check", "validate_environment", "LOCAL", "environment"):
        if TASK.fullmatch(task) is None:
            base._validation_failure("ACC01_ORG_PROBE_ENVIRONMENT_INVALID")
        if checkpoint.exists() or checkpoint.is_symlink() or not checkpoint.parent.is_dir():
            base._checkpoint_failure()
    name = f"{ORG_PREFIX} {task}"
    child_name = f"{CHILD_WORKSPACE} {task}"
    root_name = f"{ROOT_WORKSPACE} {task}"
    hidden_name = f"Hidden Root Workspace {task}"
    other_name = f"{ORG_PREFIX} Other {task}"
    password = ""
    try:
        with base.probe_step(
            "journey.readiness", "readiness", "GET", "/api/v1/health/ready", 200,
        ):
            status, _, _, _ = base.request("GET", "/api/v1/health/ready")
            base.expect(status, 200, "readiness")
        password = base.read_secret_input("journey.password_input")
        token = base.login(admin, password, step_id="journey.login", operation="journey_login")
        organization, default_workspace = _create_or_find_organization(token, admin, task, name)
        organization_id = organization["organizationId"]
        if default_workspace is None:
            default_workspace = _default_workspace(token, organization_id)
        default_id = default_workspace["workspaceId"]
        if (
            default_workspace["organizationId"] != organization_id
            or default_workspace["parentId"] is not None
        ):
            base._contract_failure()

        child = _create_workspace(
            token, organization_id,
            {"name": child_name, "parentId": default_id, "administratorId": admin},
            step_id="workspace.child.create", operation="create_child_workspace",
        )
        child_id = child["workspaceId"]
        if (
            child["parentId"] != default_id
            or child["effectiveStatus"] != "active"
            or child["blockingReason"] is not None
            or child["pathRestricted"] is not False
            or len(child["path"]) != 2
            or child["path"][-1]["workspaceId"] != child_id
            or child["path"][0]["workspaceId"] != default_id
        ):
            base._validation_failure("ACC01_ORG_PROBE_CHILD_HIERARCHY_INVALID")
        child_read = _read_workspace(
            token, organization_id, child_id, step_id="workspace.child.read",
        )
        if (
            child_read["name"] != child_name
            or child_read["parentId"] != default_id
            or child_read["status"] != "active"
            or child_read["effectiveStatus"] != "active"
            or child_read["blockingReason"] is not None
        ):
            base._validation_failure("ACC01_ORG_PROBE_CHILD_READ_MISMATCH")
        child_actions = base.actions(
            token, organization_id, child_id,
            step_id="management.actions.child", operation="read_child_actions",
        )
        if not {"workspace.update", "workspace.suspend", "workspace.reactivate"} <= child_actions:
            base._validation_failure("ACC01_ORG_PROBE_CHILD_MANAGEMENT_MISSING")

        # R09: three levels exercise multiple recursive steps in the real
        # trigger, initial-admin executor, management lineage and context path.
        grandchild = _create_workspace(
            token, organization_id,
            {"name": f"R09 Grandchild {task}", "parentId": child_id, "administratorId": admin},
            step_id="r09.workspace.grandchild.create", operation="create_grandchild_workspace",
        )
        grandchild_read = _read_workspace(
            token, organization_id, grandchild["workspaceId"],
            step_id="r09.workspace.grandchild.read",
        )
        if (
            grandchild_read["parentId"] != child_id
            or grandchild_read["effectiveStatus"] != "active"
            or grandchild_read["pathRestricted"] is not False
            or [item["workspaceId"] for item in grandchild_read["path"]]
            != [default_id, child_id, grandchild["workspaceId"]]
        ):
            base._validation_failure("ACC01_ORG_PROBE_R09_RECURSION_INVALID")
        with base.probe_step(
            "r09.initial_admin.denied", "ineligible_initial_administrator", "POST",
            "/api/v1/organizations/{organizationId}/workspaces", 404,
        ):
            status, _, body, _ = base.request(
                "POST", f"/api/v1/organizations/{organization_id}/workspaces",
                token=token, body={
                    "name": f"R09 Rejected {task}", "parentId": child_id,
                    "administratorId": "r09-nonmember-" + task,
                },
            )
            base.expect(status, 404, "ineligible initial administrator")
            base.expect_error(body, "not_found")

        hidden = _create_workspace(
            token, organization_id, {"name": hidden_name},
            step_id="workspace.hidden.create", operation="create_hidden_root_workspace",
        )
        hidden_id = hidden["workspaceId"]
        if (
            hidden["parentId"] is not None
            or hidden["effectiveStatus"] != "active"
            or hidden["pathRestricted"] is not False
            or len(hidden["path"]) != 1
        ):
            base._validation_failure("ACC01_ORG_PROBE_HIDDEN_ROOT_INVALID")
        _delete_allowed_but_private(
            token, f"/api/v1/workspaces/{hidden_id}",
            step_id="workspace.hidden.read_denied",
        )

        with base.probe_step(
            "workspace.grandchild.denial", "parent_must_be_readable", "POST",
            "/api/v1/organizations/{organizationId}/workspaces", 404,
        ):
            status, _, body, _ = base.request(
                "POST", f"/api/v1/organizations/{organization_id}/workspaces",
                token=token,
                body={
                    "name": "Hidden Parent Child", "parentId": hidden_id,
                    "administratorId": admin,
                },
            )
            base.expect(status, 404, "unreadable parent denied")
            base.expect_error(body, "not_found")

        root = _create_workspace(
            token, organization_id, {"name": root_name, "administratorId": admin},
            step_id="workspace.root.create", operation="create_root_workspace",
        )
        root_id = root["workspaceId"]
        if (
            root["parentId"] is not None
            or root["effectiveStatus"] != "active"
            or root["pathRestricted"] is not False
            or len(root["path"]) != 1
        ):
            base._validation_failure("ACC01_ORG_PROBE_ROOT_HIERARCHY_INVALID")
        root_read = _read_workspace(
            token, organization_id, root_id, step_id="workspace.root.read",
        )
        if (
            root_read["name"] != root_name
            or root_read["parentId"] is not None
            or root_read["status"] != "active"
            or root_read["effectiveStatus"] != "active"
        ):
            base._validation_failure("ACC01_ORG_PROBE_ROOT_READ_MISMATCH")

        query = urllib.parse.urlencode({
            "offset": 0, "limit": 25, "parentId": "root",
        })
        with base.probe_step(
            "workspace.root.list", "list_authorized_root_workspaces", "GET",
            "/api/v1/organizations/{organizationId}/workspaces", 200,
        ):
            status, _, page, _ = base.request(
                "GET", f"/api/v1/organizations/{organization_id}/workspaces?" + query,
                token=token,
            )
            base.expect(status, 200, "list root workspaces")
            rows = [_hierarchy_resource(item, workspace=True) for item in page["items"]]
            ids = {row["workspaceId"] for row in rows}
            if (
                default_id not in ids or root_id not in ids
                or child_id in ids or hidden_id in ids
            ):
                base._validation_failure("ACC01_ORG_PROBE_ROOT_LIST_DISCLOSURE")

        query = urllib.parse.urlencode({
            "offset": 0, "limit": 25, "search": hidden_name,
        })
        with base.probe_step(
            "workspace.search.secret", "search_hides_unreadable_workspace", "GET",
            "/api/v1/organizations/{organizationId}/workspaces", 200,
        ):
            status, _, page, _ = base.request(
                "GET", f"/api/v1/organizations/{organization_id}/workspaces?" + query,
                token=token,
            )
            base.expect(status, 200, "search workspaces")
            rows = [_hierarchy_resource(item, workspace=True) for item in page["items"]]
            if any(row["workspaceId"] == hidden_id for row in rows) or page["total"] != 0:
                base._validation_failure("ACC01_ORG_PROBE_SEARCH_DISCLOSURE")

        query = urllib.parse.urlencode({
            "offset": 0, "limit": 25, "search": child_name,
        })
        with base.probe_step(
            "workspace.search.authorized", "search_finds_authorized_workspace", "GET",
            "/api/v1/organizations/{organizationId}/workspaces", 200,
        ):
            status, _, page, _ = base.request(
                "GET", f"/api/v1/organizations/{organization_id}/workspaces?" + query,
                token=token,
            )
            base.expect(status, 200, "search authorized workspaces")
            rows = [_hierarchy_resource(item, workspace=True) for item in page["items"]]
            if (
                not any(row["workspaceId"] == child_id for row in rows)
                or page["total"] != 1 or any(row["workspaceId"] == hidden_id for row in rows)
            ):
                base._validation_failure("ACC01_ORG_PROBE_AUTHORIZED_SEARCH_MISMATCH")

        with base.probe_step(
            "contexts.created_workspaces", "contexts_include_authorized_workspaces", "GET",
            "/api/v1/contexts", 200,
        ):
            status, _, body, _ = base.request("GET", "/api/v1/contexts", token=token)
            base.expect(status, 200, "contexts after workspace creation")
            items = base.validate_contexts(body)
            context_ids = {item.get("workspaceId") for item in items}
            if not {default_id, child_id, root_id} <= context_ids or hidden_id in context_ids:
                base._validation_failure("ACC01_ORG_PROBE_CREATED_CONTEXTS_MISMATCH")

        current_org = _read_organization(
            token, organization_id, step_id="organization.read.before_lifecycle",
        )
        org_version = current_org["version"]
        with base.probe_step(
            "organization.suspend", "suspend_organization", "POST",
            "/api/v1/organizations/{organizationId}/{transition}", 200,
        ):
            status, _, body, _ = base.request(
                "POST", f"/api/v1/organizations/{organization_id}/suspend",
                token=token, body={"version": org_version},
            )
            base.expect(status, 200, "suspend organization")
            suspended = _hierarchy_resource(body, workspace=False)
            if (
                suspended["status"] != "suspended"
                or suspended["effectiveStatus"] != "blocked"
                or suspended["blockingReason"] != "organization_suspended"
                or suspended["version"] != org_version + 1
            ):
                base._validation_failure("ACC01_ORG_PROBE_ORG_SUSPEND_INVALID")
            org_version = suspended["version"]
        with base.probe_step(
            "contexts.org_suspended", "contexts_exclude_suspended_hierarchy", "GET",
            "/api/v1/contexts", 200,
        ):
            status, _, body, _ = base.request("GET", "/api/v1/contexts", token=token)
            base.expect(status, 200, "contexts after organization suspend")
            items = base.validate_contexts(body)
            if any(item.get("organizationId") == organization_id for item in items):
                base._validation_failure("ACC01_ORG_PROBE_SUSPENDED_ORG_CONTEXT_VISIBLE")
        blocked_ws = _read_workspace(
            token, organization_id, default_id, step_id="workspace.default.blocked",
        )
        if (
            blocked_ws["status"] != "active"
            or blocked_ws["effectiveStatus"] != "blocked"
            or blocked_ws["blockingReason"] != "organization_suspended"
        ):
            base._validation_failure("ACC01_ORG_PROBE_EFFECTIVE_ORG_BLOCK_INVALID")
        org_actions = base.actions(
            token, organization_id, step_id="management.actions.org_recovery",
            operation="read_suspended_org_actions",
        )
        if "organization.reactivate" not in org_actions:
            base._validation_failure("ACC01_ORG_PROBE_ORG_RECOVERY_ACTION_MISSING")
        with base.probe_step(
            "organization.reactivate", "reactivate_organization", "POST",
            "/api/v1/organizations/{organizationId}/{transition}", 200,
        ):
            status, _, body, _ = base.request(
                "POST", f"/api/v1/organizations/{organization_id}/reactivate",
                token=token, body={"version": org_version},
            )
            base.expect(status, 200, "reactivate organization")
            active = _hierarchy_resource(body, workspace=False)
            if (
                active["status"] != "active"
                or active["effectiveStatus"] != "active"
                or active["blockingReason"] is not None
            ):
                base._validation_failure("ACC01_ORG_PROBE_ORG_REACTIVATE_INVALID")
            org_version = active["version"]

        current_ws = _read_workspace(
            token, organization_id, default_id, step_id="workspace.default.read.before_lifecycle",
        )
        ws_version = current_ws["version"]
        with base.probe_step(
            "workspace.suspend", "suspend_workspace", "POST",
            "/api/v1/workspaces/{workspaceId}/{transition}", 200,
        ):
            status, _, body, _ = base.request(
                "POST", f"/api/v1/workspaces/{default_id}/suspend",
                token=token, body={"version": ws_version},
            )
            base.expect(status, 200, "suspend workspace")
            suspended = _hierarchy_resource(body, workspace=True)
            if (
                suspended["status"] != "suspended"
                or suspended["effectiveStatus"] != "blocked"
                or suspended["blockingReason"] != "workspace_suspended"
                or suspended["version"] != ws_version + 1
            ):
                base._validation_failure("ACC01_ORG_PROBE_WS_SUSPEND_INVALID")
            ws_version = suspended["version"]
        blocked_child = _read_workspace(
            token, organization_id, child_id, step_id="r09.workspace.child.ancestor_blocked",
        )
        if (
            blocked_child["status"] != "active"
            or blocked_child["effectiveStatus"] != "blocked"
            or blocked_child["blockingReason"] != "ancestor_suspended"
        ):
            base._validation_failure("ACC01_ORG_PROBE_R09_ANCESTOR_LIFECYCLE_INVALID")
        with base.probe_step(
            "contexts.workspace_suspended", "contexts_exclude_suspended_workspace", "GET",
            "/api/v1/contexts", 200,
        ):
            status, _, body, _ = base.request("GET", "/api/v1/contexts", token=token)
            base.expect(status, 200, "contexts after workspace suspend")
            items = base.validate_contexts(body)
            if any(item.get("workspaceId") == default_id for item in items):
                base._validation_failure("ACC01_ORG_PROBE_SUSPENDED_WS_CONTEXT_VISIBLE")
        ws_actions = base.actions(
            token, organization_id, default_id,
            step_id="management.actions.ws_recovery",
            operation="read_suspended_workspace_actions",
        )
        if "workspace.reactivate" not in ws_actions:
            base._validation_failure("ACC01_ORG_PROBE_WS_RECOVERY_ACTION_MISSING")
        with base.probe_step(
            "workspace.reactivate", "reactivate_workspace", "POST",
            "/api/v1/workspaces/{workspaceId}/{transition}", 200,
        ):
            status, _, body, _ = base.request(
                "POST", f"/api/v1/workspaces/{default_id}/reactivate",
                token=token, body={"version": ws_version},
            )
            base.expect(status, 200, "reactivate workspace")
            active = _hierarchy_resource(body, workspace=True)
            if (
                active["status"] != "active"
                or active["effectiveStatus"] != "active"
                or active["blockingReason"] is not None
                or active["version"] != ws_version + 1
            ):
                base._validation_failure("ACC01_ORG_PROBE_WS_REACTIVATE_INVALID")
            ws_version = active["version"]
        with base.probe_step(
            "contexts.workspace_active", "contexts_include_reactivated_workspace", "GET",
            "/api/v1/contexts", 200,
        ):
            status, _, body, _ = base.request("GET", "/api/v1/contexts", token=token)
            base.expect(status, 200, "contexts after workspace reactivation")
            items = base.validate_contexts(body)
            if not any(item.get("workspaceId") == default_id for item in items):
                base._validation_failure("ACC01_ORG_PROBE_ACTIVE_WS_CONTEXT_MISSING")

        with base.probe_step(
            "workspace.reparent.denied", "unsupported_reparenting_rejected", "PATCH",
            "/api/v1/workspaces/{workspaceId}", 400,
        ):
            status, _, body, _ = base.request(
                "PATCH", f"/api/v1/workspaces/{default_id}", token=token,
                body={"parentId": root_id, "version": ws_version},
            )
            base.expect(status, 400, "reparenting unsupported")
            base.expect_error(body, "invalid_request")

        query = urllib.parse.urlencode({"offset": 0, "limit": 25, "search": name, "status": "active"})
        with base.probe_step(
            "organization.status_filter", "filter_active_organizations", "GET",
            "/api/v1/organizations", 200,
        ):
            status, _, page, _ = base.request("GET", "/api/v1/organizations?" + query, token=token)
            base.expect(status, 200, "active organization filter")
            rows = [_hierarchy_resource(item, workspace=False) for item in page["items"]]
            if not any(row["organizationId"] == organization_id for row in rows):
                base._validation_failure("ACC01_ORG_PROBE_ACTIVE_FILTER_MISSING")
        query = urllib.parse.urlencode({"offset": 0, "limit": 25, "search": name, "status": "suspended"})
        with base.probe_step(
            "organization.status_filter_suspended", "filter_suspended_organizations", "GET",
            "/api/v1/organizations", 200,
        ):
            status, _, page, _ = base.request("GET", "/api/v1/organizations?" + query, token=token)
            base.expect(status, 200, "suspended organization filter")
            rows = [_hierarchy_resource(item, workspace=False) for item in page["items"]]
            if any(row["organizationId"] == organization_id for row in rows):
                base._validation_failure("ACC01_ORG_PROBE_SUSPENDED_FILTER_LEAK")

        other_matches = _find_organization(
            token, other_name, step_id="organization.other.discover",
            operation="discover_other_organization",
        )
        if len(other_matches) > 1:
            base._validation_failure("ACC01_ORG_PROBE_DUPLICATE_OTHER_ORGANIZATION")
        if not other_matches:
            other, _ = base.create_organization(
                token, other_name, admin, step_id="organization.other.create",
                operation="create_other_organization",
            )
            other = _hierarchy_resource(other, workspace=False)
        else:
            other = other_matches[0]
        with base.probe_step(
            "isolation.owner_pair", "owner_pair_isolation", "GET",
            "/api/v1/management/actions", 404,
        ):
            status, _, body, _ = base.request(
                "GET",
                f"/api/v1/management/actions?organizationId={other['organizationId']}"
                f"&workspaceId={default_id}",
                token=token,
            )
            base.expect(status, 404, "owner-pair isolation")
            base.expect_error(body, "not_found")

        with base.probe_step(
            "r09.hierarchy.cross_tenant_parent", "cross_tenant_parent_denied", "POST",
            "/api/v1/organizations/{organizationId}/workspaces", 404,
        ):
            status, _, body, _ = base.request(
                "POST", f"/api/v1/organizations/{other['organizationId']}/workspaces",
                token=token, body={
                    "name": f"R09 Cross Tenant Rejected {task}",
                    "parentId": child_id, "administratorId": admin,
                },
            )
            base.expect(status, 404, "cross-tenant parent denied")
            base.expect_error(body, "not_found")

        with base.probe_step(
            "checkpoint.write", "write_checkpoint", "LOCAL", "checkpoint",
        ):
            _write_checkpoint(checkpoint, {
                "schemaVersion": "acc01-org-checkpoint-v1",
                "taskId": task,
                "organizationId": organization_id,
                "organizationName": name,
                "organizationVersion": org_version,
                "defaultWorkspaceId": default_id,
                "defaultWorkspaceVersion": ws_version,
                "childWorkspaceId": child_id,
                "childWorkspaceName": child_name,
                "rootWorkspaceId": root_id,
                "rootWorkspaceName": root_name,
                "otherOrganizationId": other["organizationId"],
            })
        base.logout(token, step_id="journey.logout", operation="journey_logout")
        return "DURABLE_HIERARCHY_JOURNEY_VERIFIED"
    finally:
        password = ""


def _restart(admin, checkpoint):
    with base.probe_step(
        "checkpoint.validate", "validate_checkpoint", "LOCAL", "checkpoint",
    ):
        state = _load_checkpoint(checkpoint)
    with base.probe_step(
        "restart.readiness", "readiness", "GET", "/api/v1/health/ready", 200,
    ):
        status, _, _, _ = base.request("GET", "/api/v1/health/ready")
        base.expect(status, 200, "readiness after restart")
    password = ""
    try:
        password = base.read_secret_input("restart.password_input")
        token = base.login(admin, password, step_id="restart.login", operation="restart_login")
        organization = _read_organization(
            token, state["organizationId"], step_id="restart.organization.read",
        )
        if (
            organization["name"] != state["organizationName"]
            or organization["version"] != state["organizationVersion"]
            or organization["status"] != "active"
            or organization["effectiveStatus"] != "active"
        ):
            base._validation_failure("ACC01_ORG_PROBE_RESTART_ORGANIZATION_MISMATCH")
        workspace = _read_workspace(
            token, state["organizationId"], state["defaultWorkspaceId"],
            step_id="restart.workspace.read",
        )
        if (
            workspace["name"] != DEFAULT_WORKSPACE
            or workspace["version"] != state["defaultWorkspaceVersion"]
            or workspace["status"] != "active"
            or workspace["effectiveStatus"] != "active"
            or workspace["parentId"] is not None
        ):
            base._validation_failure("ACC01_ORG_PROBE_RESTART_WORKSPACE_MISMATCH")
        child = _read_workspace(
            token, state["organizationId"], state["childWorkspaceId"],
            step_id="restart.child.read",
        )
        if (
            child["name"] != state["childWorkspaceName"]
            or child["parentId"] != state["defaultWorkspaceId"]
            or child["status"] != "active"
            or child["effectiveStatus"] != "active"
            or child["blockingReason"] is not None
        ):
            base._validation_failure("ACC01_ORG_PROBE_RESTART_CHILD_MISMATCH")
        root = _read_workspace(
            token, state["organizationId"], state["rootWorkspaceId"],
            step_id="restart.root.read",
        )
        if (
            root["name"] != state["rootWorkspaceName"]
            or root["parentId"] is not None
            or root["status"] != "active"
            or root["effectiveStatus"] != "active"
            or root["blockingReason"] is not None
        ):
            base._validation_failure("ACC01_ORG_PROBE_RESTART_ROOT_MISMATCH")
        child_actions = base.actions(
            token, state["organizationId"], state["childWorkspaceId"],
            step_id="restart.child.actions", operation="read_restarted_child_actions",
        )
        if "workspace.update" not in child_actions:
            base._validation_failure("ACC01_ORG_PROBE_RESTART_CHILD_MANAGEMENT_MISSING")
        with base.probe_step(
            "restart.contexts", "contexts_preserved", "GET", "/api/v1/contexts", 200,
        ):
            status, _, body, _ = base.request("GET", "/api/v1/contexts", token=token)
            base.expect(status, 200, "contexts after restart")
            items = base.validate_contexts(body)
            context_ids = {item.get("workspaceId") for item in items}
            if not {
                state["defaultWorkspaceId"], state["childWorkspaceId"], state["rootWorkspaceId"],
            } <= context_ids:
                base._validation_failure("ACC01_ORG_PROBE_RESTART_CONTEXT_MISSING")
        base.logout(token, step_id="restart.logout", operation="restart_logout")
        return "DURABLE_HIERARCHY_RESTART_VERIFIED"
    finally:
        password = ""


def _parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["journey", "restart"])
    parser.add_argument("--administrator-id")
    parser.add_argument("--checkpoint")
    parser.add_argument("--evidence")
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    trace = base._set_trace(args.mode)
    failure = None
    success_token = None
    try:
        with base.probe_step("arguments.validate", "validate_arguments", "LOCAL", "arguments"):
            if not isinstance(args.administrator_id, str) or IDENTIFIER.fullmatch(args.administrator_id) is None:
                base._validation_failure("ACC01_ORG_PROBE_ADMINISTRATOR_REQUIRED")
            if not isinstance(args.checkpoint, str):
                base._validation_failure("ACC01_ORG_PROBE_CHECKPOINT_PATH_REQUIRED")
        checkpoint = Path(args.checkpoint)
        success_token = (
            _journey(args.administrator_id, checkpoint)
            if args.mode == "journey"
            else _restart(args.administrator_id, checkpoint)
        )
    except base.ProbeFailure as error:
        failure = error
        if trace.current is not None or not any(item.get("status") == "failed" for item in trace.steps):
            trace.fail(failure)
    except BaseException:
        failure = base.ProbeFailure("ACC01_ORG_PROBE_UNEXPECTED_FAILURE", "unexpected_failure")
        trace.fail(failure)
    status = "failed" if failure is not None else "passed"
    if args.evidence:
        try:
            base._write_evidence(Path(args.evidence), trace.evidence(status))
        except base.ProbeFailure as error:
            if failure is None:
                failure = error
                status = "failed"
    if failure is not None:
        print(base.format_probe_failure(failure, trace), file=sys.stderr)
        print(
            f"ACC-01-ORG probe summary: mode={trace.mode}; status=failed; "
            f"completedSteps={trace.completed_count}; failedStep={trace.failed_step or 'none'}",
            file=sys.stderr,
        )
        return 1
    print(success_token)
    print(
        f"ACC-01-ORG probe summary: mode={trace.mode}; status=passed; "
        f"completedSteps={trace.completed_count}; failedStep=none"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
