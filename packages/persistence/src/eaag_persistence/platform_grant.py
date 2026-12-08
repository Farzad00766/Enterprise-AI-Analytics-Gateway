"""Governance-owned fixed bootstrap participant, not general platform-role management."""

from collections.abc import Callable
from typing import Any

from eaag_domain.errors import AuthorizationDenied
from eaag_domain.governance import Role, RoleAssignment, Scope
from eaag_domain.values import ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName


class InitialPlatformGrant:
    def __init__(self, execute: Callable[..., Any]) -> None:
        # Infrastructure-only executor bound to the existing Identity physical transaction.
        self.execute = execute

    def stage(self, principal_id: str) -> None:
        row = (
            self.execute("SELECT * FROM governance.initial_platform_role()")
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise AuthorizationDenied("Initial platform role unavailable")
        role = Role(
            row["role_id"],
            ResourceName(row["name"]),
            Scope("platform"),
            tuple(row["permissions"]),
            ConcurrencyVersion(row["version"]),
        )
        assignment = RoleAssignment(
            "candidate-initial-assignment",
            PrincipalReference(principal_id, PrincipalType.HUMAN_USER),
            role.role_id,
            role.scope,
            ConcurrencyVersion(1),
        )
        self.execute(
            "SELECT governance.stage_initial_platform_grant(:id)",
            {"id": assignment.principal.principal_id},
        )
