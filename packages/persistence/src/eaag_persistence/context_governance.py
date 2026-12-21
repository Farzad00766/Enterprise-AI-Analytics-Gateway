"""Governance-owned read projection using the shared public candidate assembler."""

from datetime import datetime

from eaag_application.governance import CandidatePermissions, assemble_candidates
from eaag_domain.errors import AuthorizationDenied
from eaag_domain.governance import Role, RoleAssignment, Scope, permission
from eaag_domain.values import ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName
from sqlalchemy import Connection, text


def candidate_projection(
    connection: Connection,
    parameters: dict[str, object],
    principal: PrincipalReference,
    scope: Scope,
    memberships: tuple[int, ...],
    now: datetime,
) -> CandidatePermissions:
    rows = (
        connection.execute(
            text("SELECT * FROM governance.context_roles(:digest,:org,:ws)"), parameters
        )
        .mappings()
        .all()
    )
    roles = []
    assignments = []
    for row in rows:
        if (
            PrincipalReference(row["principal_id"], PrincipalType(row["principal_type"]))
            != principal
        ):
            raise AuthorizationDenied("Inconsistent candidate facts")
        items = row["permissions"]
        if not isinstance(items, list) or not items:
            raise AuthorizationDenied("Permission facts unavailable")
        ids = []
        for item in items:
            recognized = permission(item["id"], scope)
            if item["action"] != recognized.action or item["scope"] != recognized.scope_type:
                raise AuthorizationDenied("Permission catalogue inconsistent")
            ids.append(recognized.permission_id)
        # The SQL projection has already resolved only exact/inherited assignments
        # applicable to this target scope from current effective membership and
        # explicit assignment inheritance mode. Candidate evidence is target-scoped.
        roles.append(
            Role(
                row["role_id"],
                ResourceName(row["role_name"]),
                scope,
                tuple(ids),
                ConcurrencyVersion(row["role_version"]),
            )
        )
        assignments.append(
            RoleAssignment(
                row["assignment_id"],
                principal,
                row["role_id"],
                scope,
                ConcurrencyVersion(row["assignment_version"]),
            )
        )
    return assemble_candidates(principal, scope, memberships, tuple(assignments), tuple(roles), now)
