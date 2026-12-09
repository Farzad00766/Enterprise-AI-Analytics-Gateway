"""Owning exact-scope candidate assembly shared by management and PIP consumers."""

from datetime import datetime

from eaag_domain.errors import AuthorizationDenied
from eaag_domain.governance import Role, RoleAssignment, Scope, permission
from eaag_domain.values import PrincipalReference

from eaag_application.governance.ports import CandidatePermissions


def assemble_candidates(
    principal: PrincipalReference,
    scope: Scope,
    memberships: tuple[int, ...],
    assignments: tuple[RoleAssignment, ...],
    roles: tuple[Role, ...],
    now: datetime,
) -> CandidatePermissions:
    selected = tuple(
        a
        for a in assignments
        if a.scope == scope and a.principal == principal and a.status == "active"
    )
    available = {role.role_id: role for role in roles}
    permissions: set[str] = set()
    role_versions: set[tuple[str, int]] = set()
    for assignment in selected:
        role = available.get(assignment.role_id)
        if role is None or role.scope != scope:
            raise AuthorizationDenied("Role reference unavailable")
        for item in role.permissions:
            permission(item, scope)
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
