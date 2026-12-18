"""Private SEC-01 persistence participant, not a runtime authorization capability.

New resource creation and the exact initial memberships/grants use the S02
borrowed root. No participant owns a commit, and no function is granted to
Runtime. The application coordinator must require current Identity, Policy,
explicit operator approval and canonical Audit before an eventual owning commit.
"""

from collections.abc import Callable, Mapping
from typing import Any

from eaag_application.identity.eligibility import PrincipalEligibility
from eaag_application.identity.ports import Tokens
from eaag_application.organizations.ports import OrganizationScope
from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
    InvalidValue,
    InvariantViolation,
    ScopeMismatch,
)
from eaag_domain.governance import Role, RoleAssignment, Scope, permission
from eaag_domain.identity import AccountStatus
from eaag_domain.organizations import (
    MembershipStatus,
    Organization,
    OrganizationMembership,
    OrganizationStatus,
    Workspace,
    WorkspaceMembership,
    WorkspaceSettings,
    WorkspaceStatus,
)
from eaag_domain.values import (
    ConcurrencyVersion,
    PrincipalReference,
    PrincipalType,
    ResourceName,
)
from sqlalchemy import text

from eaag_persistence.fp005_resources import (
    BorrowedResourceTransaction,
    FP005OrganizationRepository,
    FP005WorkspaceRepository,
)
from eaag_persistence.fp005_unit_of_work import FP005ResourceUnitOfWork

# Exact FP005 management vocabulary; no membership.manage, role.manage, or platform grants.
ORG_PERMISSIONS = (
    "organization.list", "organization.read", "organization.update", "organization.suspend",
    "organization.reactivate", "workspace.create", "workspace.list",
)
WS_PERMISSIONS = ("workspace.read", "workspace.update", "workspace.suspend", "workspace.reactivate")
_ROLE_NAME = ResourceName("Explicit initial management")
_INITIAL = ConcurrencyVersion(1)
_PRINCIPAL = text("SELECT * FROM identity.principal_eligibility(:principal_id)")
_MEMBERS = text("SELECT organization.fp005_initial_memberships(:org,:ws,:subject)")
_MEMBER_FACTS = text("SELECT * FROM organization.fp005_initial_membership_facts(:org,:ws,:subject)")
_GRANTS = text(
    "SELECT governance.fp005_initial_grants(:org,:ws,:subject,"
    ":org_role,:ws_role,:org_assignment,:ws_assignment)"
)
_GRANT_FACTS = text("SELECT * FROM governance.fp005_initial_grant_facts(:org,:ws,:subject)")


class FP005InitialAdministrationStorage:
    """One-shot staging for an entirely new organization and its default workspace.

    This is storage, not evidence that the caller is an authorized operator.
    Use from_unit on the existing root, never start a second transaction.
    The new-resource INSERTs are deliberately part of stage_new: this is not
    a grant-to-existing-organization or grant-to-arbitrary-workspace API.
    """

    def __init__(
        self, transaction: BorrowedResourceTransaction, scope: OrganizationScope, tokens: Tokens,
    ) -> None:
        if not isinstance(transaction, BorrowedResourceTransaction):
            raise InvalidValue("Borrowed resource transaction required")
        if not isinstance(scope, OrganizationScope):
            raise ScopeMismatch("Explicit organization scope required")
        self._transaction, self._scope, self._tokens = transaction, scope, tokens
        self._used = False

    @classmethod
    def from_unit(cls, unit: FP005ResourceUnitOfWork, tokens: Tokens):
        """Bind only to the same live S02 resource participant, not another connection."""
        if type(unit) is not FP005ResourceUnitOfWork:
            raise InvalidValue("FP005 root unit of work required")
        return cls(unit._resources(), unit._scope, tokens)

    def perform[T](self, operation: Callable[[], T]) -> T:
        """Propagate even non-SQL coordinator failures to the root's failure latch."""
        return self._transaction.perform(operation)

    def principal_eligibility(self, principal: PrincipalReference) -> PrincipalEligibility | None:
        def read():
            if not isinstance(principal, PrincipalReference):
                raise AuthorizationDenied("Explicit principal required")
            row = self._transaction._execute(
                _PRINCIPAL, {"principal_id": principal.principal_id},
            ).mappings().one_or_none()
            if row is None:
                return None
            if (
                row["principal_id"] != principal.principal_id
                or row["principal_type"] != principal.principal_type.value
            ):
                raise AuthorizationDenied("Principal eligibility unavailable")
            return PrincipalEligibility(
                principal, AccountStatus(row["status"]), ConcurrencyVersion(row["version"]),
            )

        return self.perform(read)

    def stage_new(
        self, organization: Organization, workspace: Workspace, administrator: PrincipalReference,
    ) -> tuple[
        OrganizationMembership, WorkspaceMembership, tuple[Role, ...], tuple[RoleAssignment, ...],
    ]:
        def stage():
            if self._used:
                raise InvariantViolation("Initial administration cannot be reused")
            self._used = True
            self._validate_new(organization, workspace, administrator)
            roles, assignments = self._plan(organization, workspace, administrator)
            parameters = {
                "org": organization.organization_id.value,
                "ws": workspace.workspace_id.value,
                "subject": administrator.principal_id,
            }
            FP005OrganizationRepository(self._transaction, self._scope).add(organization)
            FP005WorkspaceRepository(self._transaction, self._scope).add(workspace)
            self._required_write(_MEMBERS, parameters)
            self._required_write(_GRANTS, parameters | {
                "org_role": roles[0].role_id, "ws_role": roles[1].role_id,
                "org_assignment": assignments[0].assignment_id,
                "ws_assignment": assignments[1].assignment_id,
            })
            org_member, ws_member = self._read_members(parameters, organization, workspace)
            actual_roles, actual_assignments = self._read_grants(parameters, roles, assignments)
            return org_member, ws_member, actual_roles, actual_assignments

        return self.perform(stage)

    def _validate_new(self, organization, workspace, administrator):
        if (
            not isinstance(organization, Organization) or not isinstance(workspace, Workspace)
            or not isinstance(administrator, PrincipalReference)
            or administrator.principal_type is not PrincipalType.HUMAN_USER
        ):
            raise AuthorizationDenied("Explicit human initial administrator required")
        if (
            organization.organization_id != self._scope.organization_id
            or workspace.organization_id != organization.organization_id
            or organization.owner != administrator or workspace.owner != administrator
        ):
            raise ScopeMismatch("Initial administration scope or owner mismatch")
        if (
            organization.status is not OrganizationStatus.ACTIVE
            or workspace.status is not WorkspaceStatus.ACTIVE
            or organization.version != _INITIAL or workspace.version != _INITIAL
            or workspace.name != ResourceName("Default Workspace")
            or workspace.settings != WorkspaceSettings()
            or organization.created_at != organization.updated_at
            or workspace.created_at != workspace.updated_at
            or organization.created_at != workspace.created_at
        ):
            raise InvariantViolation("New default workspace and organization required")

    def _plan(self, organization, workspace, administrator):
        org = Scope("organization", organization.organization_id)
        ws = Scope("workspace", organization.organization_id, workspace.workspace_id)
        roles = tuple(
            Role(self._tokens.identifier(), _ROLE_NAME, scope, permissions, _INITIAL)
            for scope, permissions in ((org, ORG_PERMISSIONS), (ws, WS_PERMISSIONS))
        )
        assignments = tuple(
            RoleAssignment(
                self._tokens.identifier(), administrator, role.role_id, role.scope, _INITIAL,
            ) for role in roles
        )
        ids = {role.role_id for role in roles} | {a.assignment_id for a in assignments}
        if len(ids) != 4:
            raise InvariantViolation("Distinct initial grant identifiers required")
        return roles, assignments

    def _required_write(self, statement, parameters):
        if self._transaction._execute(statement, parameters).scalar_one() is not True:
            raise DependencyUnavailable("Initial administration storage unavailable")

    def _read_members(self, parameters, organization, workspace):
        row = self._transaction._execute(_MEMBER_FACTS, parameters).mappings().one_or_none()
        if row is None or any(row[key] != value for key, value in parameters.items()):
            raise AuthorizationDenied("Initial membership facts unavailable")
        org_member = OrganizationMembership(
            organization.organization_id, row["subject"], MembershipStatus(row["org_status"]),
            ConcurrencyVersion(row["org_version"]),
        )
        ws_member = WorkspaceMembership(
            organization.organization_id, workspace.workspace_id, row["subject"],
            MembershipStatus(row["ws_status"]), ConcurrencyVersion(row["ws_version"]),
        )
        if any(
            member.status is not MembershipStatus.ACTIVE or member.version != _INITIAL
            for member in (org_member, ws_member)
        ):
            raise AuthorizationDenied("Initial membership facts unavailable")
        return org_member, ws_member

    @staticmethod
    def _row_binding(row: Mapping[str, Any]) -> tuple:
        return tuple(row[key] for key in (
            "org", "ws", "subject", "principal_type", "assignment_id", "assignment_status",
            "assignment_version", "role_id", "role_name", "role_version", "scope_type",
            "permission_id", "permission_action", "permission_scope", "permission_owner",
        ))

    def _read_grants(self, parameters, roles, assignments):
        rows = self._transaction._execute(_GRANT_FACTS, parameters).mappings().all()
        expected = set()
        for role, assignment in zip(roles, assignments, strict=True):
            for identifier in role.permissions:
                item = permission(identifier, role.scope)
                expected.add((
                    parameters["org"], role.scope.workspace_id.value if role.scope.workspace_id
                    else None, parameters["subject"], assignment.principal.principal_type.value,
                    assignment.assignment_id, "active", 1, role.role_id, role.name.value, 1,
                    role.scope.kind, item.permission_id, item.action, item.scope_type, item.owner,
                ))
        # Do not accept missing/duplicate/extra permission, assignment, or scope rows.
        if len(rows) != len(expected) or {self._row_binding(row) for row in rows} != expected:
            raise AuthorizationDenied("Initial grant facts unavailable")
        actual_roles, actual_assignments = [], []
        for role in roles:
            selected = [row for row in rows if row["role_id"] == role.role_id]
            row = selected[0]
            # Exact persisted rows were validated above. Build canonical domain values
            # from that read-back rather than treating an INSERT acknowledgement as authority.
            actual_roles.append(Role(
                row["role_id"], ResourceName(row["role_name"]), role.scope,
                tuple(sorted(item["permission_id"] for item in selected)),
                ConcurrencyVersion(row["role_version"]),
            ))
            actual_assignments.append(RoleAssignment(
                row["assignment_id"],
                PrincipalReference(row["subject"], PrincipalType(row["principal_type"])),
                row["role_id"], role.scope, ConcurrencyVersion(row["assignment_version"]),
                row["assignment_status"],
            ))
        return tuple(actual_roles), tuple(actual_assignments)
