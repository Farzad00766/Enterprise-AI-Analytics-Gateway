"""Closed P01 dispatch after the existing same-origin/session HTTP boundary."""

import re

from eaag_application.identity.directory import DirectoryQuery
from eaag_application.identity.management import IdentityCommand, parse_scope
from eaag_domain.errors import DependencyUnavailable, InvalidValue
from eaag_domain.identity import AccountStatus, IdentityPreferences, SecretText
from eaag_domain.organizations import MembershipStatus
from eaag_domain.values import BusinessTimezone, ConcurrencyVersion, ResourceName


ROOT = "/api/v1/iam"
ID = r"[a-z][a-z0-9._-]{0,127}"
USER = re.compile(rf"^{ROOT}/users/({ID})(?:/(memberships|membership-scopes|sessions|activity))?$")
OPERATION = re.compile(rf"^{ROOT}/operations/({ID})$")
QUERY_KEYS = {
    "organizationId", "workspaceId", "search", "identityStatus", "membershipStatus",
    "sort", "descending", "offset", "limit", "action",
}


def allowed_methods(path):
    if path == ROOT + "/operations":
        return ("POST",)
    if path == ROOT + "/users" or USER.fullmatch(path) or OPERATION.fullmatch(path):
        return ("GET",)
    return ()


def dispatch(service, authentication, method, path, value, query):
    if service is None:
        raise DependencyUnavailable("Identity management profile unavailable")
    one = lambda key, default=None: query.get(key, [default])[0]
    raw_scope = {"type": "platform"}
    if one("organizationId") is not None:
        raw_scope = {"type": "organization", "organizationId": one("organizationId")}
    if one("workspaceId") is not None:
        raw_scope = {"type": "workspace", "organizationId": one("organizationId"),
                     "workspaceId": one("workspaceId")}
    scope = parse_scope(raw_scope)
    if path == ROOT + "/users" and method == "GET":
        if set(query) - (QUERY_KEYS - {"workspaceId", "action"}):
            raise InvalidValue("Unsupported directory query")
        if one("descending", "false") not in {"true", "false"}:
            raise InvalidValue("Invalid sort direction")
        return service.discover(authentication, scope, DirectoryQuery(
            search=one("search", ""),
            identity_status=AccountStatus(one("identityStatus")) if one("identityStatus") else None,
            membership_status=MembershipStatus(one("membershipStatus")) if one("membershipStatus") else None,
            sort=one("sort", "principalId"), descending=one("descending", "false") == "true",
            offset=int(one("offset", "0")), limit=int(one("limit", "25")),
        ))
    match = USER.fullmatch(path)
    if match is not None and method == "GET":
        target, kind = match.groups()
        if kind == "membership-scopes":
            if set(query) - {"organizationId", "search", "offset", "limit"}:
                raise InvalidValue("Unsupported scope selector query")
            return service.membership_scopes(authentication, scope, target, DirectoryQuery(
                search=one("search", ""), offset=int(one("offset", "0")), limit=int(one("limit", "25")),
            ))
        if set(query) - {"organizationId", "workspaceId"}:
            raise InvalidValue("Unsupported detail query")
        return service.read(authentication, scope, target, {
            None: "identity.read", "memberships": "membership.read",
            "sessions": "identity.sessions.read",
            "activity": "identity.activity.read",
        }[kind])
    match = OPERATION.fullmatch(path)
    if match is not None and method == "GET":
        if set(query) - {"organizationId", "workspaceId", "action"} or one("action") is None:
            raise InvalidValue("Original operation authority required")
        return service.reconcile(authentication, scope, match.group(1), one("action"))
    if path == ROOT + "/operations" and method == "POST":
        if query:
            raise InvalidValue("Operation query is not supported")
        required = {"operationId", "action", "scope", "principalId"}
        fields = required | {"expectedVersion", "displayName", "password", "sessionId", "preferences"}
        if not required <= set(value) or set(value) - fields:
            raise InvalidValue("Invalid operation fields")
        action = value["action"]
        allowed = required | (
            {"displayName", "password"} if action == "identity.create" else
            {"displayName", "expectedVersion"} if action == "identity.update" else
            {"sessionId", "expectedVersion"} if action == "identity.sessions.revoke" else
            set() if action == "membership.add" else {"expectedVersion"}
        )
        optional = {"preferences"} if action in {"identity.create", "identity.update"} else set()
        if not allowed <= set(value) or set(value) - (allowed | optional):
            raise InvalidValue("Exact operation fields required")
        preferences = value.get("preferences")
        if "preferences" in value and (
            type(preferences) is not dict or set(preferences) != {"locale", "timezone"}
        ):
            raise InvalidValue("Exact regional preference fields required")
        command = IdentityCommand(
            value["operationId"], action, parse_scope(value["scope"]), value["principalId"],
            ConcurrencyVersion(value["expectedVersion"]) if "expectedVersion" in value else None,
            ResourceName(value["displayName"]) if "displayName" in value else None,
            value.get("sessionId"),
            IdentityPreferences(preferences["locale"], BusinessTimezone(preferences["timezone"]))
            if preferences is not None else None,
        )
        return service.execute(
            authentication, command,
            SecretText(value["password"]) if "password" in value else None,
        )
    raise InvalidValue("Unsupported identity management route")
