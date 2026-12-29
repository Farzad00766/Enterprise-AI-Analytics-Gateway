"""Closed P01 management profiles, not P02 arbitrary system/custom-role CRUD."""

from eaag_domain.errors import InvalidValue
from eaag_domain.governance import Scope


IDENTITY_ADMIN = (
    "identity.list", "identity.read", "identity.create", "identity.update",
    "identity.suspend", "identity.reactivate", "identity.sessions.read",
    "identity.sessions.revoke", "identity.activity.read",
)
ORGANIZATION_MEMBERSHIP_ADMIN = (
    "membership.manage", "organization.identity.list", "organization.identity.read",
    "organization.identity.activity.read",
)
WORKSPACE_MEMBERSHIP_ADMIN = ("workspace.membership.manage",)


def iam_management_permissions(scope: Scope) -> tuple[str, ...]:
    if not isinstance(scope, Scope):
        raise InvalidValue("Explicit management scope required")
    return {
        "platform": IDENTITY_ADMIN,
        "organization": ORGANIZATION_MEMBERSHIP_ADMIN,
        "workspace": WORKSPACE_MEMBERSHIP_ADMIN,
    }[scope.kind]
