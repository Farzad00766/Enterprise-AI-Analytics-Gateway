"""Organization-owned scoped membership adapter; no Identity table access."""

from typing import Any

from eaag_domain.errors import ConcurrencyConflict, InvariantViolation, ScopeMismatch
from eaag_domain.organizations import MembershipStatus, OrganizationMembership, WorkspaceMembership
from eaag_domain.values import ConcurrencyVersion, OrganizationId, WorkspaceId
from sqlalchemy import Connection, text

from eaag_persistence.repositories import database_call


class Memberships:
    def __init__(self, connection: Connection, organization_id: OrganizationId) -> None:
        self.connection, self.org = connection, organization_id

    def _run(self, sql: str, values: dict[str, Any]) -> Any:
        if not self.connection.in_transaction():
            raise InvariantViolation("Membership transaction inactive")
        try:
            return database_call(
                lambda: self.connection.execute(text(sql), values | {"org": self.org.value})
            )
        except BaseException:
            self.connection.rollback()
            raise

    def organization(self, principal_id: str) -> OrganizationMembership | None:
        row = (
            self._run(
                "SELECT * FROM organization.organization_memberships "
                "WHERE organization_id=:org AND principal_id=:pid",
                {"pid": principal_id},
            )
            .mappings()
            .one_or_none()
        )
        return (
            OrganizationMembership(
                self.org,
                row["principal_id"],
                MembershipStatus(row["status"]),
                ConcurrencyVersion(row["version"]),
            )
            if row
            else None
        )

    def workspace(self, workspace_id: WorkspaceId, principal_id: str) -> WorkspaceMembership | None:
        row = (
            self._run(
                "SELECT * FROM organization.workspace_memberships "
                "WHERE organization_id=:org AND workspace_id=:ws AND principal_id=:pid",
                {"ws": workspace_id.value, "pid": principal_id},
            )
            .mappings()
            .one_or_none()
        )
        return (
            WorkspaceMembership(
                self.org,
                workspace_id,
                principal_id,
                MembershipStatus(row["status"]),
                ConcurrencyVersion(row["version"]),
            )
            if row
            else None
        )

    def add_organization(self, value: OrganizationMembership) -> None:
        if value.organization_id != self.org:
            raise ScopeMismatch("Membership scope mismatch")
        self._run(
            "INSERT INTO organization.organization_memberships VALUES (:org,:pid,:status,:version)",
            {
                "pid": value.principal_id,
                "status": value.status.value,
                "version": value.version.value,
            },
        )

    def add_workspace(self, value: WorkspaceMembership) -> None:
        if value.organization_id != self.org:
            raise ScopeMismatch("Membership scope mismatch")
        self._run(
            "INSERT INTO organization.workspace_memberships "
            "VALUES (:org,:ws,:pid,:status,:version)",
            {
                "ws": value.workspace_id.value,
                "pid": value.principal_id,
                "status": value.status.value,
                "version": value.version.value,
            },
        )

    def save_organization(
        self, value: OrganizationMembership, expected: ConcurrencyVersion
    ) -> None:
        if value.organization_id != self.org:
            raise ScopeMismatch("Membership scope mismatch")
        if (
            self._run(
                "UPDATE organization.organization_memberships SET status=:status,version=:version "
                "WHERE organization_id=:org AND principal_id=:pid AND version=:expected",
                {
                    "pid": value.principal_id,
                    "status": value.status.value,
                    "version": value.version.value,
                    "expected": expected.value,
                },
            ).rowcount
            != 1
        ):
            raise ConcurrencyConflict("Membership unavailable or stale version")

    def save_workspace(self, value: WorkspaceMembership, expected: ConcurrencyVersion) -> None:
        if value.organization_id != self.org:
            raise ScopeMismatch("Membership scope mismatch")
        if (
            self._run(
                "UPDATE organization.workspace_memberships SET status=:status,version=:version "
                "WHERE organization_id=:org AND workspace_id=:ws "
                "AND principal_id=:pid AND version=:expected",
                {
                    "ws": value.workspace_id.value,
                    "pid": value.principal_id,
                    "status": value.status.value,
                    "version": value.version.value,
                    "expected": expected.value,
                },
            ).rowcount
            != 1
        ):
            raise ConcurrencyConflict("Membership unavailable or stale version")
