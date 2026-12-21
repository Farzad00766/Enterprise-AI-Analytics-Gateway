"""Owning exact-scope candidate assembly shared by management and PIP consumers."""

from datetime import datetime

from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_domain.governance import (
    AssignmentInheritanceScope,
    Role,
    RoleAssignment,
    Scope,
    permission,
)
from eaag_domain.values import PrincipalReference, WorkspaceId

from eaag_application.governance.ports import CandidatePermissions


def _applies(
    assignment: RoleAssignment,
    principal: PrincipalReference,
    scope: Scope,
    ancestor_workspace_ids: frozenset[WorkspaceId],
) -> bool:
    if assignment.principal != principal or assignment.status != "active":
        return False
    if assignment.scope == scope:
        if scope.kind == "workspace":
            return assignment.inheritance_scope in {
                AssignmentInheritanceScope.SELF,
                AssignmentInheritanceScope.SELF_AND_DESCENDANTS,
            }
        return assignment.inheritance_scope is AssignmentInheritanceScope.SELF
    if (
        scope.kind == "workspace"
        and assignment.scope.kind == "workspace"
        and assignment.scope.organization_id == scope.organization_id
        and assignment.scope.workspace_id in ancestor_workspace_ids
    ):
        return assignment.inheritance_scope in {
            AssignmentInheritanceScope.DESCENDANTS,
            AssignmentInheritanceScope.SELF_AND_DESCENDANTS,
        }
    return False


def assemble_candidates(
    principal: PrincipalReference,
    scope: Scope,
    memberships: tuple[int, ...],
    assignments: tuple[RoleAssignment, ...],
    roles: tuple[Role, ...],
    now: datetime,
    *,
    ancestor_workspace_ids: tuple[WorkspaceId, ...] = (),
) -> CandidatePermissions:
    if not isinstance(ancestor_workspace_ids, tuple) or any(
        not isinstance(item, WorkspaceId) for item in ancestor_workspace_ids
    ) or len(set(ancestor_workspace_ids)) != len(ancestor_workspace_ids):
        raise InvalidValue("Distinct typed ancestor workspace identifiers required")
    ancestor_ids = frozenset(ancestor_workspace_ids if scope.kind == "workspace" else ())
    selected = tuple(
        assignment
        for assignment in assignments
        if _applies(assignment, principal, scope, ancestor_ids)
    )
    available = {role.role_id: role for role in roles}
    permissions: set[str] = set()
    role_versions: set[tuple[str, int]] = set()
    for assignment in selected:
        role = available.get(assignment.role_id)
        if role is None or role.scope != assignment.scope:
            raise AuthorizationDenied("Role reference unavailable")
        for item in role.permissions:
            try:
                permission(item, scope)
            except AuthorizationDenied:
                raise AuthorizationDenied("Role reference unavailable") from None
            permissions.add(item)
        role_versions.add((role.role_id, role.version.value))
    return CandidatePermissions(
        principal,
        scope,
        frozenset(permissions),
        tuple(sorted((a.assignment_id, a.version.value) for a in selected)),
        tuple(sorted(role_versions)),
        memberships,
        now,
    )
