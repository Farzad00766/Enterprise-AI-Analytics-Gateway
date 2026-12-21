"""ACC-01-ORG pure domain/hierarchy/effective-lifecycle/inheritance regressions.

Authored source tests only; no database, runtime, build or test execution is
part of this source-authoring package.
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from eaag_application.governance.candidates import assemble_candidates
from eaag_domain.errors import InvalidValue, InvariantViolation, ScopeMismatch
from eaag_domain.governance import (
    AssignmentInheritanceScope,
    Role,
    RoleAssignment,
    Scope,
)
from eaag_domain.organizations import (
    MAX_WORKSPACE_DEPTH,
    EffectiveLifecycleStatus,
    LifecycleBlockReason,
    Organization,
    OrganizationSettings,
    OrganizationStatus,
    Workspace,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
    WorkspaceStatus,
    effective_organization_lifecycle,
    effective_workspace_lifecycle,
    require_new_workspace_parent,
    resolve_workspace_hierarchy,
)
from eaag_domain.values import (
    BusinessTimezone,
    ConcurrencyVersion,
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    WorkspaceId,
)

AT = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
OWNER = PrincipalReference("admin", PrincipalType.HUMAN_USER)
ORG_ID = OrganizationId("org-a")
OTHER_ORG_ID = OrganizationId("org-b")


def make_org(org_id=ORG_ID, name="Synthetic Organization"):
    return Organization.create(
        org_id, ResourceName(name), OWNER,
        OrganizationSettings(BusinessTimezone("UTC"), "en"), AT,
    )


def make_workspace(org, workspace_id, *, parent_id=None, name=None, at=AT):
    ws_id = WorkspaceId(workspace_id)
    settings = WorkspaceSettings()
    compatibility = WorkspacePolicyCompatibility(
        org.organization_id, ws_id, org.version, settings, True,
    )
    return Workspace.create(
        ws_id, org, ResourceName(name or workspace_id), OWNER, settings, at,
        compatibility, parent_workspace_id=WorkspaceId(parent_id) if parent_id else None,
    )


def test_root_workspace_and_multi_level_hierarchy_resolution():
    org = make_org()
    root = make_workspace(org, "root")
    child = make_workspace(org, "child", parent_id="root")
    grandchild = make_workspace(org, "grandchild", parent_id="child")
    catalog = {root.workspace_id: root, child.workspace_id: child, grandchild.workspace_id: grandchild}
    assert resolve_workspace_hierarchy(root, catalog).ancestors == ()
    child_hierarchy = resolve_workspace_hierarchy(child, catalog)
    assert child_hierarchy.valid
    assert [item.workspace_id.value for item in child_hierarchy.ancestors] == ["root"]
    grand_hierarchy = resolve_workspace_hierarchy(grandchild, catalog)
    assert grand_hierarchy.valid
    assert [item.workspace_id.value for item in grand_hierarchy.ancestors] == ["root", "child"]
    assert grand_hierarchy.parent == child


def test_workspace_identity_stable_across_rename_and_parent_is_preserved():
    org = make_org()
    root = make_workspace(org, "root")
    child = make_workspace(org, "child", parent_id="root")
    renamed = child.rename(
        org, ResourceName("Renamed Child"), ConcurrencyVersion(1),
        AT + timedelta(seconds=1), ancestors=(root,),
    )
    assert renamed.workspace_id == child.workspace_id
    assert renamed.parent_workspace_id == WorkspaceId("root")
    assert renamed.name.value == "Renamed Child"
    assert renamed.version == ConcurrencyVersion(2)
    hierarchy = resolve_workspace_hierarchy(renamed, {root.workspace_id: root})
    assert effective_workspace_lifecycle(org, renamed, hierarchy).active


def test_self_parent_missing_parent_cross_organization_and_cycle_fail_closed():
    org = make_org()
    with pytest.raises(InvalidValue):
        make_workspace(org, "self", parent_id="self")
    orphan = make_workspace(org, "orphan", parent_id="missing")
    assert resolve_workspace_hierarchy(orphan, {}).blocking_reason is LifecycleBlockReason.HIERARCHY_INVALID
    foreign_org = make_org(OTHER_ORG_ID, "Other Organization")
    foreign_parent = make_workspace(foreign_org, "foreign-parent")
    cross = make_workspace(org, "cross", parent_id="foreign-parent")
    catalog = {foreign_parent.workspace_id: foreign_parent}
    assert not resolve_workspace_hierarchy(cross, catalog).valid
    left = make_workspace(org, "left")
    right = make_workspace(org, "right", parent_id="left")
    cyclic_left = replace(left, parent_workspace_id=WorkspaceId("right"))
    catalog = {left.workspace_id: cyclic_left, right.workspace_id: right}
    assert not resolve_workspace_hierarchy(right, catalog).valid
    assert not resolve_workspace_hierarchy(cyclic_left, catalog).valid


def test_hierarchy_depth_bound_is_eight_and_existing_flat_workspaces_are_roots():
    org = make_org()
    workspaces = []
    parent = None
    for level in range(1, MAX_WORKSPACE_DEPTH + 1):
        item = make_workspace(org, f"level-{level}", parent_id=parent)
        workspaces.append(item)
        parent = f"level-{level}"
    catalog = {item.workspace_id: item for item in workspaces}
    deepest = workspaces[-1]
    hierarchy = resolve_workspace_hierarchy(deepest, catalog)
    assert hierarchy.valid and len(hierarchy.ancestors) == MAX_WORKSPACE_DEPTH - 1
    with pytest.raises(InvariantViolation):
        require_new_workspace_parent(
            org, WorkspaceId("level-9"), deepest.workspace_id, catalog,
        )
    too_deep = make_workspace(org, "level-9", parent_id=deepest.workspace_id.value)
    assert not resolve_workspace_hierarchy(too_deep, catalog).valid
    flat = make_workspace(org, "legacy-flat")
    assert flat.parent_workspace_id is None
    assert resolve_workspace_hierarchy(flat, {}).ancestors == ()


def test_parent_creation_requires_same_org_effective_active_parent():
    org = make_org()
    root = make_workspace(org, "root")
    suspended = replace(root, status=WorkspaceStatus.SUSPENDED)
    with pytest.raises(InvariantViolation):
        require_new_workspace_parent(org, WorkspaceId("child"), root.workspace_id, {root.workspace_id: suspended})
    suspended_org = replace(org, status=OrganizationStatus.SUSPENDED)
    with pytest.raises(InvariantViolation):
        require_new_workspace_parent(suspended_org, WorkspaceId("child"), root.workspace_id, {root.workspace_id: root})
    foreign = make_workspace(make_org(OTHER_ORG_ID, "Other"), "foreign")
    with pytest.raises(ScopeMismatch):
        require_new_workspace_parent(org, WorkspaceId("child"), foreign.workspace_id, {foreign.workspace_id: foreign})
    assert require_new_workspace_parent(org, WorkspaceId("child"), root.workspace_id, {root.workspace_id: root}) == root


def test_effective_lifecycle_organization_workspace_ancestor_and_invalid_states():
    org = make_org()
    root = make_workspace(org, "root")
    child = make_workspace(org, "child", parent_id="root")
    grandchild = make_workspace(org, "grandchild", parent_id="child")
    catalog = {root.workspace_id: root, child.workspace_id: child}

    suspended_org = replace(org, status=OrganizationStatus.SUSPENDED)
    assert effective_organization_lifecycle(suspended_org).status is EffectiveLifecycleStatus.BLOCKED
    assert effective_organization_lifecycle(suspended_org).blocking_reason is LifecycleBlockReason.ORGANIZATION_SUSPENDED
    state = effective_workspace_lifecycle(
        suspended_org, grandchild, resolve_workspace_hierarchy(grandchild, catalog),
    )
    assert state.status is EffectiveLifecycleStatus.BLOCKED
    assert state.blocking_reason is LifecycleBlockReason.ORGANIZATION_SUSPENDED

    suspended_root = replace(root, status=WorkspaceStatus.SUSPENDED)
    child_hierarchy = resolve_workspace_hierarchy(grandchild, {**catalog, root.workspace_id: suspended_root})
    state = effective_workspace_lifecycle(org, grandchild, child_hierarchy)
    assert state.blocking_reason is LifecycleBlockReason.ANCESTOR_SUSPENDED
    assert grandchild.status is WorkspaceStatus.ACTIVE

    archived_root = replace(root, status=WorkspaceStatus.ARCHIVED)
    state = effective_workspace_lifecycle(
        org, grandchild, resolve_workspace_hierarchy(grandchild, {**catalog, root.workspace_id: archived_root}),
    )
    assert state.blocking_reason is LifecycleBlockReason.ANCESTOR_ARCHIVED

    suspended_child = replace(child, status=WorkspaceStatus.SUSPENDED)
    state = effective_workspace_lifecycle(
        org, grandchild, resolve_workspace_hierarchy(grandchild, {**catalog, child.workspace_id: suspended_child}),
    )
    assert state.blocking_reason is LifecycleBlockReason.ANCESTOR_SUSPENDED

    own_suspended = replace(grandchild, status=WorkspaceStatus.SUSPENDED)
    state = effective_workspace_lifecycle(
        org, own_suspended, resolve_workspace_hierarchy(own_suspended, catalog),
    )
    assert state.blocking_reason is LifecycleBlockReason.WORKSPACE_SUSPENDED
    own_archived = replace(grandchild, status=WorkspaceStatus.ARCHIVED)
    state = effective_workspace_lifecycle(
        org, own_archived, resolve_workspace_hierarchy(own_archived, catalog),
    )
    assert state.blocking_reason is LifecycleBlockReason.WORKSPACE_ARCHIVED

    invalid = resolve_workspace_hierarchy(grandchild, {root.workspace_id: root} )
    assert not invalid.valid
    state = effective_workspace_lifecycle(org, grandchild, invalid)
    assert state.status is EffectiveLifecycleStatus.BLOCKED
    assert state.blocking_reason is LifecycleBlockReason.HIERARCHY_INVALID


def test_ancestor_reactivation_does_not_reactivate_independently_suspended_descendant():
    org = make_org()
    root = make_workspace(org, "root")
    child = make_workspace(org, "child", parent_id="root")
    suspended_root = root.suspend(org, root.version, AT + timedelta(seconds=1))
    reactivated_root = suspended_root.reactivate(
        org, suspended_root.version, AT + timedelta(seconds=2),
    )
    suspended_child = replace(child, status=WorkspaceStatus.SUSPENDED)
    state = effective_workspace_lifecycle(
        org, suspended_child,
        resolve_workspace_hierarchy(suspended_child, {root.workspace_id: reactivated_root}),
    )
    assert state.status is EffectiveLifecycleStatus.BLOCKED
    assert state.blocking_reason is LifecycleBlockReason.WORKSPACE_SUSPENDED
    assert suspended_child.status is WorkspaceStatus.SUSPENDED


def _workspace_role(role_id, scope, permissions=("workspace.read", "workspace.update")):
    return Role(role_id, ResourceName(role_id), scope, permissions, ConcurrencyVersion(1))


def _assignment(assignment_id, role, mode=AssignmentInheritanceScope.SELF, *, status="active"):
    return RoleAssignment(
        assignment_id, OWNER, role.role_id, role.scope, ConcurrencyVersion(1), status, mode,
    )


def test_assignment_scope_self_descendants_self_and_descendants_and_no_upward_or_sibling():
    root_scope = Scope("workspace", ORG_ID, WorkspaceId("root"))
    child_scope = Scope("workspace", ORG_ID, WorkspaceId("child"))
    sibling_scope = Scope("workspace", ORG_ID, WorkspaceId("sibling"))
    other_org_scope = Scope("workspace", OTHER_ORG_ID, WorkspaceId("root"))
    ancestors = (WorkspaceId("root"),)
    role = _workspace_role("role-root", root_scope)
    scope_self = _assignment("self", role, AssignmentInheritanceScope.SELF)
    scope_desc = _assignment("descendants", role, AssignmentInheritanceScope.DESCENDANTS)
    scope_both = _assignment("both", role, AssignmentInheritanceScope.SELF_AND_DESCENDANTS)

    def permissions(assignments, target, target_ancestors, roles=(role,)):
        return assemble_candidates(
            OWNER, target, (1,), tuple(assignments), tuple(roles), AT,
            ancestor_workspace_ids=target_ancestors,
        ).permissions

    assert permissions((scope_self,), root_scope, ()) == frozenset({"workspace.read", "workspace.update"})
    assert permissions((scope_self,), child_scope, ancestors) == frozenset()
    assert permissions((scope_desc,), root_scope, ()) == frozenset()
    assert permissions((scope_desc,), child_scope, ancestors) == frozenset({"workspace.read", "workspace.update"})
    assert permissions((scope_both,), root_scope, ()) == frozenset({"workspace.read", "workspace.update"})
    assert permissions((scope_both,), child_scope, ancestors) == frozenset({"workspace.read", "workspace.update"})
    assert permissions((scope_desc,), sibling_scope, ()) == frozenset()
    assert permissions(
        (scope_desc,), sibling_scope, (WorkspaceId("sibling-parent"),),
    ) == frozenset()
    assert permissions((scope_desc,), other_org_scope, ancestors) == frozenset()

    child_role = _workspace_role("role-child", child_scope)
    child_self = _assignment("child-self", child_role, AssignmentInheritanceScope.SELF)
    assert permissions((child_self,), root_scope, (), (child_role,)) == frozenset()
    assert permissions((child_self,), child_scope, ancestors, (child_role,)) == frozenset({"workspace.read", "workspace.update"})
    assert permissions((child_self,), sibling_scope, ancestors, (child_role,)) == frozenset()


def test_revocation_removes_derived_permissions_but_preserves_independent_assignment():
    root_scope = Scope("workspace", ORG_ID, WorkspaceId("root"))
    child_scope = Scope("workspace", ORG_ID, WorkspaceId("child"))
    ancestor_role = _workspace_role("role-ancestor", root_scope, ("workspace.read",))
    child_role = _workspace_role("role-child", child_scope, ("workspace.update",))
    inherited = _assignment("inherited", ancestor_role, AssignmentInheritanceScope.DESCENDANTS)
    direct = _assignment("direct", child_role)
    revoked = inherited.revoke(ConcurrencyVersion(1))
    candidates = assemble_candidates(
        OWNER, child_scope, (1,), (revoked, direct), (ancestor_role, child_role), AT,
        ancestor_workspace_ids=(WorkspaceId("root"),),
    )
    assert candidates.permissions == frozenset({"workspace.update"})
    assert tuple(item[0] for item in candidates.assignments) == ("direct",)
    assert all(item[0] != "inherited" for item in candidates.assignments)


def test_assignment_default_scope_is_self_and_non_workspace_descendants_rejected():
    org_scope = Scope("organization", ORG_ID)
    role = Role(
        "org-role", ResourceName("Org role"), org_scope,
        ("organization.read",), ConcurrencyVersion(1),
    )
    assignment = RoleAssignment("org-assignment", OWNER, role.role_id, org_scope, ConcurrencyVersion(1))
    assert assignment.inheritance_scope is AssignmentInheritanceScope.SELF
    with pytest.raises(InvalidValue):
        RoleAssignment(
            "bad-assignment", OWNER, role.role_id, org_scope, ConcurrencyVersion(1),
            "active", AssignmentInheritanceScope.DESCENDANTS,
        )
    workspace_role = _workspace_role("workspace-role", Scope("workspace", ORG_ID, WorkspaceId("ws")))
    for mode in (AssignmentInheritanceScope.SELF, AssignmentInheritanceScope.DESCENDANTS,
                 AssignmentInheritanceScope.SELF_AND_DESCENDANTS):
        assert _assignment("a-" + mode.value, workspace_role, mode).inheritance_scope is mode
