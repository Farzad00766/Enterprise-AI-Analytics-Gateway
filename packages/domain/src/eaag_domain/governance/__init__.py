"""Governance public RBAC model. Candidate permissions never mean final policy Allow."""

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Protocol

from eaag_domain.errors import AuthorizationDenied, InvalidValue, InvariantViolation
from eaag_domain.values import (
    ConcurrencyVersion,
    OrganizationId,
    PrincipalReference,
    ResourceName,
    WorkspaceId,
    identifier,
)


@dataclass(frozen=True)
class Scope:
    kind: str
    organization_id: OrganizationId | None = None
    workspace_id: WorkspaceId | None = None

    def __post_init__(self) -> None:
        if self.kind not in {"platform", "organization", "workspace"}:
            raise InvalidValue("Unsupported scope")
        if self.kind == "platform":
            if self.organization_id is not None or self.workspace_id is not None:
                raise InvalidValue("Platform scope must be explicit")
        elif not isinstance(self.organization_id, OrganizationId):
            raise InvalidValue("Organization scope required")
        if self.kind == "workspace" and not isinstance(self.workspace_id, WorkspaceId):
            raise InvalidValue("Workspace scope required")
        if self.kind == "organization" and self.workspace_id is not None:
            raise InvalidValue("Organization scope cannot contain workspace")


@dataclass(frozen=True)
class Permission:
    permission_id: str
    description: str
    scope_type: str
    action: str
    owner: str


# Explicit canonical action mapping, not prefix inheritance or an arbitrary database catalogue.
PERMISSIONS = (
    *(
        Permission(action, action, scope, action, owner)
        for owner, scope, actions in (
            ("Identity Management", "platform", (
                "identity.list", "identity.read", "identity.create", "identity.update",
                "identity.suspend", "identity.reactivate", "identity.sessions.read",
                "identity.sessions.revoke", "identity.activity.read",
            )),
            ("Identity Management", "organization", (
                "organization.identity.list", "organization.identity.read", "organization.identity.activity.read",
            )),
            ("Organization Management", "workspace", ("workspace.membership.manage",)),
        )
        for action in actions
    ),
    Permission(
        "organization.create",
        "Create organization",
        "platform",
        "organization.create",
        "Organization Management",
    ),
    Permission(
        "membership.manage",
        "Manage organization membership",
        "organization",
        "membership.edit",
        "Organization Management",
    ),
    Permission("role.manage", "Manage scoped roles", "organization", "role.edit", "Governance"),
    Permission(
        "workspace.create",
        "Create workspace",
        "organization",
        "workspace.create",
        "Organization Management",
    ),
    Permission(
        "workspace.manage",
        "Manage workspace",
        "workspace",
        "workspace.edit",
        "Organization Management",
    ),
    *(
        Permission(f"{kind}.{action}", f"{action} {kind}", scope, f"{kind}.{action}",
                   "Organization Management")
        for kind, scope, actions in (
            ("organization", "organization", ("list", "read", "update", "suspend", "reactivate")),
            ("workspace", "organization", ("list",)),
            ("workspace", "workspace", ("read", "update", "suspend", "reactivate")),
        )
        for action in actions
    ),
)

# Isolated evaluator vocabulary only. Do not feed these entries into the durable
# permission catalogue or role assignment path.
ISOLATED_SECRET_PERMISSIONS = tuple(
    Permission(action, description, scope, action, "Governance")
    for scope in ("organization", "workspace")
    for action, description in (
        ("resource.read", "Read an enrolled synthetic secret target"),
        ("secret.use", "Use an enrolled synthetic credential at its pinned target"),
    )
)


def permission(permission_id: str, scope: Scope) -> Permission:
    for value in PERMISSIONS:
        if value.permission_id == permission_id and value.scope_type == scope.kind:
            return value
    raise AuthorizationDenied("Unknown or incompatible permission")


@dataclass(frozen=True)
class Role:
    role_id: str
    name: ResourceName
    scope: Scope
    permissions: tuple[str, ...]
    version: ConcurrencyVersion

    def __post_init__(self) -> None:
        identifier(self.role_id)
        if (
            not isinstance(self.name, ResourceName)
            or not isinstance(self.scope, Scope)
            or not isinstance(self.version, ConcurrencyVersion)
        ):
            raise InvalidValue("Typed role metadata required")
        if (
            not isinstance(self.permissions, tuple)
            or not 1 <= len(self.permissions) <= 256
            or len(set(self.permissions)) != len(self.permissions)
        ):
            raise InvalidValue("Role permissions must be nonempty unique immutable references")
        for item in self.permissions:
            permission(item, self.scope)

    def change(self, permissions: tuple[str, ...], expected: ConcurrencyVersion) -> "Role":
        self.version.require(expected)
        return replace(self, permissions=permissions, version=self.version.next())


class AssignmentInheritanceScope(StrEnum):
    """Explicit assignment scope; hierarchy never implies expansion by default."""

    SELF = "self"
    DESCENDANTS = "descendants"
    SELF_AND_DESCENDANTS = "self_and_descendants"


@dataclass(frozen=True)
class RoleAssignment:
    assignment_id: str
    principal: PrincipalReference
    role_id: str
    scope: Scope
    version: ConcurrencyVersion
    status: str = "active"
    inheritance_scope: AssignmentInheritanceScope = AssignmentInheritanceScope.SELF

    def __post_init__(self) -> None:
        identifier(self.assignment_id)
        identifier(self.role_id)
        if (
            not isinstance(self.principal, PrincipalReference)
            or not isinstance(self.scope, Scope)
            or not isinstance(self.version, ConcurrencyVersion)
            or self.status not in {"active", "revoked"}
            or not isinstance(self.inheritance_scope, AssignmentInheritanceScope)
        ):
            raise InvalidValue("Invalid assignment")
        if (
            self.scope.kind != "workspace"
            and self.inheritance_scope is not AssignmentInheritanceScope.SELF
        ):
            raise InvalidValue("Descendant assignment scope is supported only on workspaces")

    def revoke(self, expected: ConcurrencyVersion) -> "RoleAssignment":
        self.version.require(expected)
        if self.status == "revoked":
            raise InvariantViolation("Assignment already revoked")
        return replace(self, status="revoked", version=self.version.next())


class RoleRepository(Protocol):
    def role(self, role_id: str) -> Role | None: ...
    def assignment(self, assignment_id: str) -> RoleAssignment | None: ...
    def assignments(self, principal_id: str | None = None) -> tuple[RoleAssignment, ...]: ...
    def add_role(self, value: Role) -> None: ...
    def save_role(self, value: Role, expected: ConcurrencyVersion) -> None: ...
    def add_assignment(self, value: RoleAssignment) -> None: ...
    def save_assignment(self, value: RoleAssignment, expected: ConcurrencyVersion) -> None: ...
