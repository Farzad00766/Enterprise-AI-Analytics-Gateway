"""Pure Workspace hierarchy and effective lifecycle semantics.

No persistence, framework or policy-engine dependency. Stored lifecycle state is
owned by each aggregate; effective operational state is derived from the owning
Organization, the Workspace and every same-Organization ancestor. Invalid,
cross-Organization, cyclic or over-depth hierarchy state fails closed.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from eaag_domain.errors import InvalidValue, InvariantViolation, ScopeMismatch
from eaag_domain.organizations.model import (
    Organization,
    OrganizationStatus,
    Workspace,
    WorkspaceStatus,
)
from eaag_domain.values import WorkspaceId

MAX_WORKSPACE_DEPTH = 8


class EffectiveLifecycleStatus(StrEnum):
    ACTIVE = "active"
    BLOCKED = "blocked"


class LifecycleBlockReason(StrEnum):
    ORGANIZATION_SUSPENDED = "organization_suspended"
    WORKSPACE_SUSPENDED = "workspace_suspended"
    WORKSPACE_ARCHIVED = "workspace_archived"
    ANCESTOR_SUSPENDED = "ancestor_suspended"
    ANCESTOR_ARCHIVED = "ancestor_archived"
    HIERARCHY_INVALID = "hierarchy_invalid"


@dataclass(frozen=True, slots=True)
class EffectiveLifecycle:
    status: EffectiveLifecycleStatus
    blocking_reason: LifecycleBlockReason | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.status, EffectiveLifecycleStatus):
            raise InvalidValue("Typed effective lifecycle status required")
        if self.status is EffectiveLifecycleStatus.ACTIVE:
            if self.blocking_reason is not None:
                raise InvalidValue("Active lifecycle cannot carry a blocking reason")
        elif not isinstance(self.blocking_reason, LifecycleBlockReason):
            raise InvalidValue("Blocked lifecycle requires a safe blocking reason")

    @property
    def active(self) -> bool:
        return self.status is EffectiveLifecycleStatus.ACTIVE


@dataclass(frozen=True, slots=True)
class WorkspaceHierarchy:
    """Resolved same-Organization ancestors ordered root first; excludes self."""

    ancestors: tuple[Workspace, ...] = ()
    valid: bool = True
    blocking_reason: LifecycleBlockReason | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.ancestors, tuple) or any(
            not isinstance(item, Workspace) for item in self.ancestors
        ):
            raise InvalidValue("Workspace ancestors must be immutable typed values")
        if type(self.valid) is not bool:
            raise InvalidValue("Hierarchy validity must be explicit")
        if self.valid and self.blocking_reason is not None:
            raise InvalidValue("Valid hierarchy cannot carry a blocking reason")
        if not self.valid and self.blocking_reason is not LifecycleBlockReason.HIERARCHY_INVALID:
            raise InvalidValue("Invalid hierarchy requires the safe hierarchy_invalid reason")

    @property
    def parent(self) -> Workspace | None:
        return self.ancestors[-1] if self.valid and self.ancestors else None


def invalid_hierarchy() -> WorkspaceHierarchy:
    return WorkspaceHierarchy((), False, LifecycleBlockReason.HIERARCHY_INVALID)


def effective_organization_lifecycle(organization: Organization) -> EffectiveLifecycle:
    if not isinstance(organization, Organization):
        raise InvalidValue("Typed organization required")
    if organization.status is OrganizationStatus.ACTIVE:
        return EffectiveLifecycle(EffectiveLifecycleStatus.ACTIVE)
    return EffectiveLifecycle(
        EffectiveLifecycleStatus.BLOCKED,
        LifecycleBlockReason.ORGANIZATION_SUSPENDED,
    )


def resolve_workspace_hierarchy(
    workspace: Workspace,
    catalog: Mapping[WorkspaceId, Workspace],
    *,
    max_depth: int = MAX_WORKSPACE_DEPTH,
) -> WorkspaceHierarchy:
    """Resolve bounded ancestors without recursion or cross-Organization lookup.

    The workspace itself is not required in ``catalog``. A missing parent, a
    cross-Organization parent, a cycle or an exceeded depth produces an invalid
    hierarchy rather than a partial path.
    """
    if not isinstance(workspace, Workspace) or not isinstance(catalog, Mapping):
        raise InvalidValue("Typed workspace and hierarchy catalog required")
    if type(max_depth) is not int or not 1 <= max_depth <= 32:
        raise InvalidValue("Bounded hierarchy depth required")
    seen = {workspace.workspace_id}
    chain: list[Workspace] = []
    cursor = workspace.parent_workspace_id
    while cursor is not None:
        if len(chain) >= max_depth - 1:
            return invalid_hierarchy()
        if not isinstance(cursor, WorkspaceId) or cursor in seen:
            return invalid_hierarchy()
        parent = catalog.get(cursor)
        if not isinstance(parent, Workspace):
            return invalid_hierarchy()
        if (
            parent.workspace_id != cursor
            or parent.organization_id != workspace.organization_id
            or parent.workspace_id in seen
        ):
            return invalid_hierarchy()
        seen.add(parent.workspace_id)
        chain.append(parent)
        cursor = parent.parent_workspace_id
    ancestors = tuple(reversed(chain))
    # Verify every link is contiguous and same-Organization even if a caller
    # supplied a tampered catalog entry keyed by the wrong ID.
    expected_parent = workspace.parent_workspace_id
    for ancestor in reversed(ancestors):
        if (
            ancestor.organization_id != workspace.organization_id
            or expected_parent != ancestor.workspace_id
        ):
            return invalid_hierarchy()
        expected_parent = ancestor.parent_workspace_id
    if expected_parent is not None:
        return invalid_hierarchy()
    return WorkspaceHierarchy(ancestors, True, None)


def effective_workspace_lifecycle_from_status(
    organization_status: OrganizationStatus | None,
    workspace: Workspace,
    hierarchy: WorkspaceHierarchy,
) -> EffectiveLifecycle:
    if (
        not isinstance(organization_status, OrganizationStatus)
        or not isinstance(workspace, Workspace)
        or not isinstance(hierarchy, WorkspaceHierarchy)
    ):
        return EffectiveLifecycle(
            EffectiveLifecycleStatus.BLOCKED,
            LifecycleBlockReason.HIERARCHY_INVALID,
        )
    if not hierarchy.valid:
        return EffectiveLifecycle(
            EffectiveLifecycleStatus.BLOCKED,
            LifecycleBlockReason.HIERARCHY_INVALID,
        )
    if organization_status is not OrganizationStatus.ACTIVE:
        return EffectiveLifecycle(
            EffectiveLifecycleStatus.BLOCKED,
            LifecycleBlockReason.ORGANIZATION_SUSPENDED,
        )
    if workspace.status is WorkspaceStatus.ARCHIVED:
        return EffectiveLifecycle(
            EffectiveLifecycleStatus.BLOCKED,
            LifecycleBlockReason.WORKSPACE_ARCHIVED,
        )
    if workspace.status is WorkspaceStatus.SUSPENDED:
        return EffectiveLifecycle(
            EffectiveLifecycleStatus.BLOCKED,
            LifecycleBlockReason.WORKSPACE_SUSPENDED,
        )
    for ancestor in hierarchy.ancestors:
        if ancestor.organization_id != workspace.organization_id:
            return EffectiveLifecycle(
                EffectiveLifecycleStatus.BLOCKED,
                LifecycleBlockReason.HIERARCHY_INVALID,
            )
        if ancestor.status is WorkspaceStatus.ARCHIVED:
            return EffectiveLifecycle(
                EffectiveLifecycleStatus.BLOCKED,
                LifecycleBlockReason.ANCESTOR_ARCHIVED,
            )
        if ancestor.status is WorkspaceStatus.SUSPENDED:
            return EffectiveLifecycle(
                EffectiveLifecycleStatus.BLOCKED,
                LifecycleBlockReason.ANCESTOR_SUSPENDED,
            )
    return EffectiveLifecycle(EffectiveLifecycleStatus.ACTIVE)


def effective_workspace_lifecycle(
    organization: Organization,
    workspace: Workspace,
    hierarchy: WorkspaceHierarchy,
) -> EffectiveLifecycle:
    if not isinstance(organization, Organization) or not isinstance(workspace, Workspace):
        raise InvalidValue("Typed organization and workspace required")
    if workspace.organization_id != organization.organization_id:
        return EffectiveLifecycle(
            EffectiveLifecycleStatus.BLOCKED,
            LifecycleBlockReason.HIERARCHY_INVALID,
        )
    return effective_workspace_lifecycle_from_status(
        organization.status, workspace, hierarchy,
    )


def require_new_workspace_parent(
    organization: Organization,
    workspace_id: WorkspaceId,
    parent_workspace_id: WorkspaceId | None,
    catalog: Mapping[WorkspaceId, Workspace],
    *,
    max_depth: int = MAX_WORKSPACE_DEPTH,
) -> Workspace | None:
    """Validate a parent for a new child without granting membership or access.

    A child is created only under an Organization-active, effective-active parent
    and within the documented depth bound. Ownership and authorization remain
    separate concerns of the caller.
    """
    if not isinstance(organization, Organization) or not isinstance(workspace_id, WorkspaceId):
        raise InvalidValue("Typed organization and workspace identifier required")
    if parent_workspace_id is None:
        return None
    if not isinstance(parent_workspace_id, WorkspaceId):
        raise InvalidValue("Typed parent workspace identifier required")
    if parent_workspace_id == workspace_id:
        raise InvariantViolation("A workspace cannot parent itself")
    parent = catalog.get(parent_workspace_id)
    if not isinstance(parent, Workspace) or parent.organization_id != organization.organization_id:
        raise ScopeMismatch("Parent workspace must belong to the same organization")
    hierarchy = resolve_workspace_hierarchy(parent, catalog, max_depth=max_depth)
    if not hierarchy.valid:
        raise InvariantViolation("Invalid workspace hierarchy")
    if len(hierarchy.ancestors) + 2 > max_depth:
        raise InvariantViolation("Workspace hierarchy depth exceeded")
    if not effective_workspace_lifecycle(organization, parent, hierarchy).active:
        raise InvariantViolation("Parent workspace is not effective active")
    return parent
