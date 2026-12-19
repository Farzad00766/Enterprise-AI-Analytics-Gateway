"""FP005 controlled composition and closed management HTTP binding.

No public provisioning endpoint. Operator approvals are explicit process-local
capabilities, not request headers or inferred creator privileges.
"""

import asyncio
import json
import re
from http.cookies import SimpleCookie
from ipaddress import ip_address
from urllib.parse import parse_qs

from eaag_application.coordination.organization_management import ManagementService, Page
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
from eaag_domain.organizations import OrganizationSettings, Workspace, WorkspaceSettings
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
IDENTIFIER = r"[a-z][a-z0-9._-]{0,127}"
ROUTE = re.compile(
    rf"^{ROOT}(?:/({IDENTIFIER})(?:/(workspaces))?"
    rf"(?:/(suspend|reactivate))?)?$"
)
WORKSPACE_ROUTE = re.compile(
    rf"^{WORKSPACES}/({IDENTIFIER})(?:/(suspend|reactivate))?$"
)


def representation(value):
    result = {
        "organizationId": value.organization_id.value, "name": value.name.value,
        "status": value.status.value, "version": value.version.value,
        "createdAt": value.created_at.isoformat(), "updatedAt": value.updated_at.isoformat(),
    }
    if isinstance(value, Workspace):
        result["workspaceId"] = value.workspace_id.value
        result["settings"] = {
            "policyRefs": [
                {"resourceId": ref.resource_id, "revision": ref.revision}
                for ref in value.settings.policy_refs
            ],
            "businessTimezone": (
                value.settings.business_timezone.value
                if value.settings.business_timezone is not None else None
            ),
        }
    else:
        result["settings"] = {
            "businessTimezone": value.settings.business_timezone.value,
            "locale": value.settings.locale,
            "retentionPolicyRef": value.settings.retention_policy_ref,
            "localityPolicyRef": value.settings.locality_policy_ref,
        }
    return result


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

    def handles_path(self, path):
        return (
            super().handles_path(path) or path.startswith(ROOT)
            or path.startswith(CONTEXTS) or path.startswith(WORKSPACES)
            or path.startswith("/api/v1/management")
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
            if path not in {CONTEXTS, ACTIONS} and match is None and ws_match is None:
                return await self.error(send, 404, "not_found", request_id)
            org, collection, transition = match.groups() if match else (None,) * 3
            workspace = None
            if ws_match:
                workspace, transition = ws_match.groups()
            if collection and transition:
                return await self.error(send, 404, "not_found", request_id)
            listing = path == ROOT or (collection and workspace is None and transition is None)
            allowed = (
                ("GET",) if path in {CONTEXTS, ACTIONS} else ("POST",) if transition
                else ("GET", "POST") if listing else ("GET", "PATCH")
            )
            if method not in allowed:
                return await self.error(
                    send, 405, "method_not_allowed", request_id, ", ".join(allowed),
                )
            query = parse_qs(scope.get("query_string", b"").decode("ascii"), keep_blank_values=True)
            if (
                any(len(v) != 1 for v in query.values())
                or set(query) - (
                    {"organizationId", "workspaceId"} if path == ACTIONS
                    else {"offset", "limit", "search"}
                )
                or (query and path != ACTIONS and (not listing or method != "GET"))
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
        if method == "GET":
            if path == ROOT or (collection and workspace is None):
                page = Page(
                    int(query.get("offset", ["0"])[0]), int(query.get("limit", ["25"])[0]),
                    query.get("search", [""])[0],
                )
                items, total = service.discover(token, target, page)
                return {"items": [representation(v) for v in items], "total": total,
                        "offset": page.offset, "limit": page.limit}
            return representation(service.read(token, target))
        if transition:
            if set(value) != {"version"} or type(value["version"]) is not int:
                raise ValueError()
            return representation(service.lifecycle(
                token, target, ConcurrencyVersion(value["version"]), transition,
            ))
        if method == "PATCH":
            if type(value.get("version")) is not int:
                raise ValueError()
            if set(value) == {"name", "version"}:
                return representation(service.rename(
                    token, target, ConcurrencyVersion(value["version"]),
                    ResourceName(value["name"]),
                ))
            if set(value) == {"settings", "version"} and type(value["settings"]) is dict:
                return representation(service.update_settings(
                    token, target, ConcurrencyVersion(value["version"]),
                    parse_settings(value["settings"], target.kind),
                ))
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
            return {"organization": representation(organization),
                    "defaultWorkspace": representation(default)}
        if set(value) != {"name"}:
            raise ValueError()
        return representation(service.create_workspace(token, target, ResourceName(value["name"])))


def create_organization_app(config, *, clock=None):
    """Explicit Memory composition only; never silently substitutes for requested SQL."""
    host = create_identity_app(
        config, clock=clock, persistence_profile="memory", http_type=OrganizationHTTP,
    )
    store = MemoryManagementStore(
        host.service, host.policy, OpaqueTokens(), host.service.clock, host.participant,
        lambda tx: tx.initial_platform_assignment(),
    )
    host.management_store = store
    host.management = ManagementService(store, host.service.clock)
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
