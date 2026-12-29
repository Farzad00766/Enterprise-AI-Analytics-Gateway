"""FP005 controlled composition and closed management HTTP binding.

No public provisioning endpoint. Operator approvals are explicit process-local
capabilities, not request headers or inferred creator privileges.
"""

import asyncio
import json
import re
from datetime import datetime
from http.cookies import SimpleCookie
from ipaddress import ip_address
from urllib.parse import parse_qs

from eaag_application.coordination.organization_management import (
    ManagementService,
    Page,
    WorkspaceView,
)
from eaag_application.organizations.creation import CreateOrganization
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    DomainError,
    InvalidValue,
    MissingReference,
)
from eaag_domain.governance import Scope
from eaag_domain.identity import SecretText
from eaag_domain.organizations import (
    Organization,
    OrganizationSettings,
    OrganizationStatus,
    Workspace,
    WorkspaceSettings,
)
from eaag_domain.values import (
    BusinessTimezone,
    ConcurrencyVersion,
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    ResourceReference,
    WorkspaceId,
)
from eaag_identity_adapters.security import OpaqueTokens
from eaag_persistence.memory_management import MemoryManagementStore

from eaag_control_plane.identity_runtime import COOKIE, IdentityHTTP, create_identity_app, pairs

ROOT = "/api/v1/organizations"
CONTEXTS = "/api/v1/contexts"
WORKSPACES = "/api/v1/workspaces"
ACTIONS = "/api/v1/management/actions"
TIMEZONES = "/api/v1/reference-data/timezones"
IDENTIFIER = r"[a-z][a-z0-9._-]{0,127}"
PRINCIPALS = re.compile(rf"^{ROOT}/({IDENTIFIER})/principals$")
ROUTE = re.compile(
    rf"^{ROOT}(?:/({IDENTIFIER})(?:/(workspaces))?"
    rf"(?:/(suspend|reactivate))?)?$"
)
WORKSPACE_ROUTE = re.compile(
    rf"^{WORKSPACES}/({IDENTIFIER})(?:/(suspend|reactivate))?$"
)


def organization_representation(value: Organization):
    active = value.status is OrganizationStatus.ACTIVE
    return {
        "organizationId": value.organization_id.value, "name": value.name.value,
        "status": value.status.value, "version": value.version.value,
        "createdAt": value.created_at.isoformat(), "updatedAt": value.updated_at.isoformat(),
        "effectiveStatus": "active" if active else "blocked",
        "blockingReason": None if active else "organization_suspended",
        "settings": {
            "businessTimezone": value.settings.business_timezone.value,
            "locale": value.settings.locale,
            "retentionPolicyRef": value.settings.retention_policy_ref,
            "localityPolicyRef": value.settings.locality_policy_ref,
        },
    }


def organization_creation_receipt(organization: Organization, default: Workspace):
    """Authorized mutation output, not a resource read or a reusable permit.

    Only newly generated identities and the submitted/validated name leave the
    committed result. No settings, policy, membership, grants or read hydration.
    """
    return {
        "organization": {
            "organizationId": organization.organization_id.value,
            "name": organization.name.value,
        },
        "defaultWorkspace": {
            "organizationId": default.organization_id.value,
            "workspaceId": default.workspace_id.value,
        },
    }


def workspace_representation(view: WorkspaceView):
    value = view.workspace
    result = {
        "organizationId": value.organization_id.value,
        "workspaceId": value.workspace_id.value,
        "parentId": (
            view.parent_workspace_id.value
            if view.parent_workspace_id is not None else None
        ),
        "name": value.name.value,
        "status": value.status.value,
        "effectiveStatus": view.effective_status.value,
        "blockingReason": (
            view.blocking_reason.value if view.blocking_reason is not None else None
        ),
        "path": [
            {"workspaceId": entry.workspace_id.value, "name": entry.name.value}
            for entry in view.path
        ],
        "pathRestricted": view.path_restricted,
        "version": value.version.value,
        "createdAt": value.created_at.isoformat(), "updatedAt": value.updated_at.isoformat(),
        "settings": {
            "policyRefs": [
                {"resourceId": ref.resource_id, "revision": ref.revision}
                for ref in value.settings.policy_refs
            ],
            "businessTimezone": (
                value.settings.business_timezone.value
                if value.settings.business_timezone is not None else None
            ),
        },
    }
    return result


def representation(value):
    if isinstance(value, Organization):
        return organization_representation(value)
    if isinstance(value, WorkspaceView):
        return workspace_representation(value)
    raise InvalidValue("Typed management representation required")


def parse_settings(value, kind):
    if kind == "organization":
        if set(value) != {
            "businessTimezone", "locale", "retentionPolicyRef", "localityPolicyRef",
        } or any(type(value[key]) is not str for key in ("businessTimezone", "locale")) or any(
            value[key] is not None and (type(value[key]) is not str or not value[key])
            for key in ("retentionPolicyRef", "localityPolicyRef")
        ):
            raise ValueError("Invalid organization settings")
        return OrganizationSettings(
            BusinessTimezone(value["businessTimezone"]), value["locale"],
            value["retentionPolicyRef"], value["localityPolicyRef"],
        )
    if set(value) != {"policyRefs", "businessTimezone"} or type(value["policyRefs"]) is not list:
        raise ValueError("Invalid workspace settings")
    if value["businessTimezone"] is not None and type(value["businessTimezone"]) is not str:
        raise ValueError("Invalid workspace timezone")
    refs = []
    for ref in value["policyRefs"]:
        if (
            type(ref) is not dict or set(ref) != {"resourceId", "revision"}
            or any(type(ref[key]) is not str for key in ref)
        ):
            raise ValueError("Invalid workspace policy reference")
        refs.append(ResourceReference(ref["resourceId"], ref["revision"]))
    return WorkspaceSettings(
        tuple(refs),
        BusinessTimezone(value["businessTimezone"])
        if value["businessTimezone"] is not None else None,
    )


def scope_representation(scope):
    result = {"type": scope.kind}
    if scope.organization_id is not None:
        result["organizationId"] = scope.organization_id.value
    if scope.workspace_id is not None:
        result["workspaceId"] = scope.workspace_id.value
    return result


class OrganizationHTTP(IdentityHTTP):
    cookie_path = "/api/v1"
    iam = None

    def handles_path(self, path):
        return (
            super().handles_path(path) or path.startswith(ROOT)
            or path.startswith(CONTEXTS) or path.startswith(WORKSPACES)
            or path.startswith("/api/v1/management") or path.startswith("/api/v1/reference-data")
            or path.startswith("/api/v1/iam")
        )

    async def identity(self, scope, receive, send, request_id):
        path = scope["path"]
        if path.startswith("/api/v1/auth"):
            return await super().identity(scope, receive, send, request_id)
        try:
            headers = {}
            for key, value in scope["headers"]:
                key = key.lower()
                if key in headers:
                    return await self.error(send, 400, "invalid_request", request_id)
                headers[key] = value
            peer = scope.get("client")
            if (
                not peer or not ip_address(peer[0]).is_loopback
                or headers.get(b"host") != f"127.0.0.1:{self.runtime.config.port}".encode()
            ):
                return await self.error(send, 403, "forbidden", request_id)
            if any(k in headers for k in (
                b"authorization", b"x-principal-id", b"x-identity", b"x-role",
                b"x-organization-id", b"x-workspace-id", b"forwarded",
            )) or any(k.startswith(b"x-forwarded-") for k in headers):
                return await self.error(send, 403, "forbidden", request_id)
            origin = headers.get(b"origin", b"").decode("ascii", "replace")
            method = scope["method"]
            if (
                (origin and origin not in self.origins)
                or (method != "GET" and (
                    origin not in self.origins or headers.get(b"x-eaag-csrf") != b"1"
                )) or headers.get(b"sec-fetch-site") == b"cross-site"
            ):
                return await self.error(send, 403, "origin_denied", request_id)
            if scope.get("raw_path") != path.encode():
                return await self.error(send, 404, "not_found", request_id)
            match = ROUTE.fullmatch(path)
            ws_match = WORKSPACE_ROUTE.fullmatch(path)
            principal_match = PRINCIPALS.fullmatch(path)
            iam_path = path.startswith("/api/v1/iam/")
            if iam_path:
                from eaag_control_plane.iam_runtime import allowed_methods
                iam_methods = allowed_methods(path)
                if not iam_methods:
                    return await self.error(send, 404, "not_found", request_id)
                if len(scope.get("query_string", b"")) > 4096:
                    return await self.error(send, 400, "invalid_request", request_id)
            if not iam_path and path not in {CONTEXTS, ACTIONS, TIMEZONES} and match is None and ws_match is None and principal_match is None:
                return await self.error(send, 404, "not_found", request_id)
            org, collection, transition = match.groups() if match else (None,) * 3
            workspace = None
            if ws_match:
                workspace, transition = ws_match.groups()
            if collection and transition:
                return await self.error(send, 404, "not_found", request_id)
            if principal_match:
                org = principal_match.group(1)
            listing = path == ROOT or (collection and workspace is None and transition is None) or principal_match is not None
            allowed = (
                iam_methods if iam_path else
                ("GET",) if path in {CONTEXTS, ACTIONS, TIMEZONES} or principal_match else ("POST",) if transition
                else ("GET", "POST") if listing else ("GET", "PATCH")
            )
            if method not in allowed:
                return await self.error(
                    send, 405, "method_not_allowed", request_id, ", ".join(allowed),
                )
            query = parse_qs(scope.get("query_string", b"").decode("ascii"), keep_blank_values=True)
            if iam_path:
                from eaag_control_plane.iam_runtime import QUERY_KEYS
                allowed_query = QUERY_KEYS if method == "GET" else set()
            elif path == TIMEZONES:
                allowed_query = {"at"}
            elif principal_match:
                allowed_query = {"offset", "limit", "search"}
            elif path == ACTIONS:
                allowed_query = {"organizationId", "workspaceId"}
            elif listing and method == "GET":
                allowed_query = {"offset", "limit", "search", "status"}
                if path != ROOT:
                    allowed_query.add("parentId")
            else:
                allowed_query = set()
            if (
                any(len(v) != 1 for v in query.values())
                or set(query) - allowed_query
                or (query and not iam_path and path not in {ACTIONS, TIMEZONES} and (not listing or method != "GET"))
            ):
                return await self.error(send, 400, "invalid_request", request_id)
            body = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                if len(body) + len(chunk) > (4096 if method != "GET" else 0):
                    return await self.error(send, 413, "request_too_large", request_id)
                body.extend(chunk)
                if not message.get("more_body", False):
                    break
            value = {}
            if method != "GET":
                if headers.get(b"content-type") not in (
                    b"application/json", b"application/json; charset=utf-8",
                ):
                    return await self.error(send, 415, "unsupported_content_type", request_id)
                value = json.loads(body.decode("utf-8"), object_pairs_hook=pairs)
                if type(value) is not dict:
                    raise ValueError()
            cookie = headers.get(b"cookie", b"").decode("ascii")
            if sum(p.strip().split("=", 1)[0] == COOKIE for p in cookie.split(";")) != 1:
                return await self.error(send, 401, "unauthenticated", request_id)
            cookies = SimpleCookie()
            cookies.load(cookie)
            token = SecretText(cookies[COOKIE].value)
            if not await self.runtime.ready():
                return await self.error(send, 503, "identity_unavailable", request_id)
            try:
                await asyncio.to_thread(self.service.validate, token)
            except AuthorizationDenied:
                return await self.error(send, 401, "unauthenticated", request_id)
            data = await asyncio.to_thread(
                self.dispatch_management, token, method, path, org, collection, workspace,
                transition, value, query,
            )
            return await self.response(send, 201 if method == "POST" and not transition else 200,
                                       data, request_id)
        except AuthorizationDenied:
            # Do not distinguish a forbidden ID from a missing ID.
            return await self.error(send, 404, "not_found", request_id)
        except MissingReference:
            return await self.error(send, 404, "not_found", request_id)
        except ConcurrencyConflict:
            return await self.response(send, 409, {"error": {
                "code": "revision_conflict", "message": "Resource changed.",
            }}, request_id)
        except DependencyUnavailable:
            return await self.error(send, 503, "identity_unavailable", request_id)
        except (ValueError, KeyError, UnicodeError, InvalidValue):
            return await self.error(send, 400, "invalid_request", request_id)
        except DomainError:
            return await self.error(send, 400, "invalid_transition", request_id)

    def dispatch_management(
        self, token, method, path, org, collection, workspace, transition, value, query,
    ):
        service = self.management
        if path.startswith("/api/v1/iam/"):
            from eaag_control_plane.iam_runtime import dispatch
            return dispatch(self.iam, token, method, path, value, query)
        if path == TIMEZONES:
            raw = query.get("at", [None])[0]
            if raw is not None and len(raw) > 40:
                raise ValueError()
            at = datetime.fromisoformat(raw.replace("Z", "+00:00")) if raw is not None else None
            return service.reference_timezones(token, at)
        principal_match = PRINCIPALS.fullmatch(path)
        if principal_match:
            page = Page(int(query.get("offset", ["0"])[0]), int(query.get("limit", ["25"])[0]),
                        query.get("search", [""])[0])
            items, total = service.discover_principals(
                token, Scope("organization", OrganizationId(principal_match.group(1))), page,
            )
            return {"organizationId": principal_match.group(1), "items": list(items),
                    "total": total, "offset": page.offset, "limit": page.limit}
        # Identity validation is repeated inside the same transaction as each
        # business use case; this precheck only maps invalid sessions consistently.
        if path == CONTEXTS:
            return {"items": [scope_representation(s) for s in service.contexts(token)]}
        if path == ACTIONS:
            selected_org = query.get("organizationId", [None])[0]
            selected_ws = query.get("workspaceId", [None])[0]
            if selected_ws is not None and selected_org is None:
                raise ValueError()
            selected = Scope(
                "workspace" if selected_ws is not None else
                "organization" if selected_org is not None else "platform",
                OrganizationId(selected_org) if selected_org is not None else None,
                WorkspaceId(selected_ws) if selected_ws is not None else None,
            )
            # Exact owner pair is checked by the owning transaction, not a header
            # or a cached workspace-only selector.
            if selected_ws is not None:
                actual = service.workspace_scope(token, WorkspaceId(selected_ws))
                if actual != selected:
                    raise MissingReference("Scoped resource unavailable")
            return {"actions": list(service.available_actions(token, selected))}
        target = Scope("platform") if org is None else Scope(
            "workspace" if workspace else "organization", OrganizationId(org),
            WorkspaceId(workspace) if workspace else None,
        )
        if workspace is not None:
            target = service.workspace_scope(token, WorkspaceId(workspace))
        def workspace_result(workspace):
            return workspace_representation(service.workspace_view(
                token,
                Scope("workspace", workspace.organization_id, workspace.workspace_id),
            ))

        if method == "GET":
            if path == ROOT:
                page = Page(
                    int(query.get("offset", ["0"])[0]),
                    int(query.get("limit", ["25"])[0]),
                    query.get("search", [""])[0],
                    query.get("status", [None])[0],
                )
                items, total = service.discover(token, target, page)
                return {"items": [organization_representation(v) for v in items],
                        "total": total, "offset": page.offset, "limit": page.limit}
            if collection and workspace is None:
                page = Page(
                    int(query.get("offset", ["0"])[0]),
                    int(query.get("limit", ["25"])[0]),
                    query.get("search", [""])[0],
                    query.get("status", [None])[0],
                )
                parent_raw = query.get("parentId", [None])[0]
                root_only = parent_raw == "root"
                parent_id = None
                if parent_raw is not None and not root_only:
                    if not re.fullmatch(IDENTIFIER, parent_raw):
                        raise ValueError()
                    parent_id = WorkspaceId(parent_raw)
                views, total = service.discover_workspace_views(
                    token, target, page,
                    parent_workspace_id=parent_id, root_only=root_only,
                )
                return {"items": [workspace_representation(v) for v in views],
                        "total": total, "offset": page.offset, "limit": page.limit}
            if target.kind == "organization":
                return organization_representation(service.read(token, target))
            return workspace_result(service.read(token, target))
        if transition:
            if set(value) != {"version"} or type(value["version"]) is not int:
                raise ValueError()
            result = service.lifecycle(
                token, target, ConcurrencyVersion(value["version"]), transition,
            )
            return (
                workspace_result(result) if isinstance(result, Workspace)
                else organization_representation(result)
            )
        if method == "PATCH":
            if type(value.get("version")) is not int:
                raise ValueError()
            if set(value) == {"name", "version"}:
                result = service.rename(
                    token, target, ConcurrencyVersion(value["version"]),
                    ResourceName(value["name"]),
                )
                return (
                    workspace_result(result) if isinstance(result, Workspace)
                    else organization_representation(result)
                )
            if set(value) == {"settings", "version"} and type(value["settings"]) is dict:
                result = service.update_settings(
                    token, target, ConcurrencyVersion(value["version"]),
                    parse_settings(value["settings"], target.kind),
                )
                return (
                    workspace_result(result) if isinstance(result, Workspace)
                    else organization_representation(result)
                )
            raise ValueError()
        if path == ROOT:
            if set(value) != {"name", "administratorId"}:
                raise ValueError()
            command = CreateOrganization(
                ResourceName(value["name"]),
                PrincipalReference(value["administratorId"], PrincipalType.HUMAN_USER),
                OrganizationSettings(BusinessTimezone("UTC"), "en"),
            )
            organization, default = service.create_organization(token, command)
            return organization_creation_receipt(organization, default)
        if "name" not in value or set(value) - {"name", "parentId", "administratorId"}:
            raise ValueError()
        parent_id = None
        if "parentId" in value and value["parentId"] is not None:
            if type(value["parentId"]) is not str or value["parentId"] == "root" or not re.fullmatch(
                IDENTIFIER, value["parentId"],
            ):
                raise ValueError()
            parent_id = WorkspaceId(value["parentId"])
        initial_administrator = None
        if "administratorId" in value and value["administratorId"] is not None:
            if type(value["administratorId"]) is not str or not re.fullmatch(
                IDENTIFIER, value["administratorId"],
            ):
                raise ValueError()
            initial_administrator = PrincipalReference(
                value["administratorId"], PrincipalType.HUMAN_USER,
            )
        return workspace_representation(service.create_workspace_view(
            token, target, ResourceName(value["name"]), parent_id,
            initial_administrator,
        ))


def create_organization_app(config, *, clock=None, platform_permission_reader=None):
    """Explicit Memory composition only; never silently substitutes for requested SQL."""
    host = create_identity_app(
        config, clock=clock, persistence_profile="memory", http_type=OrganizationHTTP,
    )
    store = MemoryManagementStore(
        host.service, host.policy, OpaqueTokens(), host.service.clock, host.participant,
        lambda tx: tx.initial_platform_assignment(),
        platform_permission_reader=platform_permission_reader,
    )
    host.management_store = store
    host.management = ManagementService(store, host.service.clock)
    from eaag_application.identity.management import IdentityManagement
    host.iam = IdentityManagement(store, host.service)
    return host


def main():
    """Local operator channel; never an HTTP provisioning or secret-in-argv path."""
    import argparse
    import getpass
    import sys

    import uvicorn
    from eaag_identity_adapters.controlled import operator_channel

    from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig

    parser = argparse.ArgumentParser(description="ORACLE NEXUS controlled FP005 host")
    parser.add_argument("--mode", required=True, choices=["controlled-development"])
    parser.add_argument("--persistence-profile", required=True, choices=["memory", "postgresql"])
    parser.add_argument("--bootstrap", action="store_true")
    parser.add_argument("--initial-admin", required=True)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--console-directory", help="Explicit built product assets; never Studio")
    args = parser.parse_args()
    if args.persistence_profile != "memory":
        parser.error("FP005 PostgreSQL composition is not implemented; no Memory fallback")
    if not args.bootstrap or not sys.stdin.isatty():
        parser.error("Process-local Memory requires explicit interactive operator bootstrap")
    app = create_organization_app(RuntimeConfig(ExecutionMode(args.mode), port=args.port))
    password = confirmation = ""
    try:
        principal_id = input("Synthetic bootstrap PrincipalId (not email): ")
        name = input("Synthetic display name: ")
        password = getpass.getpass("Password (15+ characters): ")
        confirmation = getpass.getpass("Confirm password: ")
        if password != confirmation:
            parser.error("Passwords do not match")
        # Explicit --initial-admin is separate from authentication/bootstrap.
        with operator_channel():
            proof = app.service.arm("bootstrap")
            app.service.bootstrap(proof, principal_id, ResourceName(name), SecretText(password))
            app.management_store.approve_initial_administrator(PrincipalReference(
                args.initial_admin, PrincipalType.HUMAN_USER,
            ))
    except Exception:
        app.service.close()
        parser.error("Operator initialization denied; no secret details emitted")
    finally:
        password = confirmation = ""
    served_app = app
    if args.console_directory:
        from eaag_control_plane.console_runtime import ProductConsole

        served_app = ProductConsole(app, args.console_directory)
    uvicorn.run(
        served_app, host="127.0.0.1", port=args.port, loop="asyncio", http="h11", ws="none",
        lifespan="on", workers=1, proxy_headers=False, server_header=False,
        access_log=False, limit_concurrency=32, timeout_keep_alive=5,
        timeout_graceful_shutdown=10, h11_max_incomplete_event_size=16384,
    )


if __name__ == "__main__":
    main()
