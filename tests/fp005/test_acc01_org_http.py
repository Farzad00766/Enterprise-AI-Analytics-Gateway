"""ACC-01-ORG real Memory ASGI management HTTP regressions; no SQL claim."""

import json
import unittest
from urllib.parse import urlencode

from eaag_control_plane.organization_runtime import create_organization_app
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig
from eaag_domain.values import PrincipalReference, PrincipalType, ResourceName
from eaag_identity_adapters.controlled import operator_channel
from eaag_identity_adapters.security import OpaqueTokens


class HierarchyHTTP(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = create_organization_app(RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT))
        self.lifecycle = self.app.runtime.lifespan()
        await self.lifecycle.__aenter__()
        self.password = OpaqueTokens().new()
        self.principal = PrincipalReference("synthetic-hierarchy", PrincipalType.HUMAN_USER)
        with operator_channel():
            proof = self.app.service.arm("bootstrap")
            self.app.service.bootstrap(
                proof, self.principal.principal_id, ResourceName("Hierarchy Owner"), self.password,
            )
            self.app.management_store.approve_initial_administrator(self.principal)

    async def asyncTearDown(self):
        await self.lifecycle.__aexit__(None, None, None)

    async def request(self, path, *, method="GET", body=None, cookie=None, query=b"", headers=None):
        sent = []

        async def receive():
            raw = json.dumps(body).encode() if body is not None else b""
            return {"type": "http.request", "body": raw, "more_body": False}

        async def send(value):
            sent.append(value)

        values = {
            b"host": b"127.0.0.1:8765",
            b"origin": b"http://127.0.0.1:8765",
            b"x-eaag-csrf": b"1",
        }
        if body is not None:
            values[b"content-type"] = b"application/json"
        if cookie is not None:
            values[b"cookie"] = cookie
        values.update(headers or {})
        await self.app({
            "type": "http", "method": method, "path": path,
            "raw_path": path.encode(), "query_string": query,
            "client": ("127.0.0.1", 23456), "headers": list(values.items()),
        }, receive, send)
        parsed = json.loads(sent[1]["body"]) if sent[1]["body"] else None
        return sent[0]["status"], parsed

    async def login(self):
        status, headers = None, None
        sent = []

        async def receive():
            return {
                "type": "http.request",
                "body": json.dumps({
                    "principalId": self.principal.principal_id,
                    "password": self.password.value,
                }).encode(),
                "more_body": False,
            }

        async def send(value):
            sent.append(value)

        await self.app({
            "type": "http", "method": "POST", "path": "/api/v1/auth/login",
            "raw_path": b"/api/v1/auth/login", "query_string": b"",
            "client": ("127.0.0.1", 23456),
            "headers": [
                (b"host", b"127.0.0.1:8765"),
                (b"origin", b"http://127.0.0.1:8765"),
                (b"x-eaag-csrf", b"1"),
                (b"content-type", b"application/json"),
            ],
        }, receive, send)
        status = sent[0]["status"]
        self.assertEqual(status, 200)
        cookies = [value for key, value in sent[0]["headers"] if key == b"set-cookie"]
        return next(
            value.split(b";", 1)[0] for value in cookies
            if value.startswith(b"eaag_controlled_session=")
            and b"Max-Age=0" not in value
        )

    async def create_org(self, cookie, name="Hierarchy Org"):
        status, body = await self.request(
            "/api/v1/organizations", method="POST", cookie=cookie,
            body={"name": name, "administratorId": self.principal.principal_id},
        )
        self.assertEqual(status, 201)
        self.assertEqual(set(body["organization"]), {"organizationId", "name"})
        self.assertEqual(set(body["defaultWorkspace"]), {"organizationId", "workspaceId"})
        status, organization = await self.request(
            "/api/v1/organizations/" + body["organization"]["organizationId"], cookie=cookie,
        )
        self.assertEqual(status, 200)
        status, workspace = await self.request(
            "/api/v1/workspaces/" + body["defaultWorkspace"]["workspaceId"], cookie=cookie,
        )
        self.assertEqual(status, 200)
        self.assertEqual(organization["effectiveStatus"], "active")
        self.assertIsNone(organization["blockingReason"])
        self.assertIsNone(workspace["parentId"])
        self.assertEqual(workspace["effectiveStatus"], "active")
        self.assertEqual(workspace["path"][-1]["workspaceId"], workspace["workspaceId"])
        return organization, workspace

    async def test_child_creation_path_visibility_concealment_and_parent_authorization(self):
        cookie = await self.login()
        org, default = await self.create_org(cookie)
        org_id = org["organizationId"]
        default_id = default["workspaceId"]
        status, child = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", method="POST", cookie=cookie,
            body={"name": "Child Workspace", "parentId": default_id},
        )
        self.assertEqual(status, 201)
        self.assertEqual(child["parentId"], default_id)
        self.assertEqual(child["effectiveStatus"], "active")
        self.assertIsNone(child["blockingReason"])
        self.assertEqual(
            [entry["workspaceId"] for entry in child["path"]], [default_id, child["workspaceId"]],
        )
        self.assertFalse(child["pathRestricted"])
        status, body = await self.request(f"/api/v1/workspaces/{child['workspaceId']}", cookie=cookie)
        self.assertEqual(status, 404)
        self.assertEqual(body["error"]["code"], "not_found")
        # A parent that the actor cannot read cannot be used to create a grandchild.
        status, body = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", method="POST", cookie=cookie,
            body={"name": "Grandchild", "parentId": child["workspaceId"]},
        )
        self.assertEqual(status, 404)
        self.assertEqual(body["error"]["code"], "not_found")
        # Unknown and malformed parents are non-disclosing.
        for parent in ("missing-parent", "Bad Parent"):
            status, _ = await self.request(
                f"/api/v1/organizations/{org_id}/workspaces", method="POST", cookie=cookie,
                body={"name": "Bad Child", "parentId": parent},
            )
            self.assertIn(status, {400, 404})
        # Reparenting is not an exposed mutation.
        status, body = await self.request(
            f"/api/v1/workspaces/{default_id}", method="PATCH", cookie=cookie,
            body={"parentId": child["workspaceId"], "version": default["version"]},
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "invalid_request")
        # Root listing/filtering contains only readable roots; hidden child/root are absent.
        query = urlencode({"offset": 0, "limit": 25, "parentId": "root"}).encode()
        status, page = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", cookie=cookie, query=query,
        )
        self.assertEqual(status, 200)
        ids = {row["workspaceId"] for row in page["items"]}
        self.assertEqual(ids, {default_id})
        query = urlencode({"offset": 0, "limit": 25, "search": "Child Workspace"}).encode()
        status, page = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", cookie=cookie, query=query,
        )
        self.assertEqual((status, page["total"]), (200, 0))

    async def test_workspace_discovery_parent_filter_concealment_contract(self):
        cookie = await self.login()
        org, default = await self.create_org(cookie, name="Hierarchy Parent Contract Org")
        other_org, other_default = await self.create_org(cookie, name="Hierarchy Cross Org")
        org_id, default_id = org["organizationId"], default["workspaceId"]
        other_org_id, other_default_id = (
            other_org["organizationId"], other_default["workspaceId"],
        )
        status, hidden = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", method="POST", cookie=cookie,
            body={"name": "Concealed Child", "parentId": default_id},
        )
        self.assertEqual(status, 201)
        hidden_id = hidden["workspaceId"]
        status, visible = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", method="POST", cookie=cookie,
            body={
                "name": "Visible Child",
                "parentId": default_id,
                "administratorId": self.principal.principal_id,
            },
        )
        self.assertEqual(status, 201)
        visible_id = visible["workspaceId"]

        def parent_query(parent_id):
            return urlencode({"offset": 0, "limit": 25, "parentId": parent_id}).encode()

        # Existing authorized parent returns only independently authorized children.
        status, page = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", cookie=cookie,
            query=parent_query(default_id),
        )
        self.assertEqual(status, 200)
        self.assertEqual(page["total"], 1)
        self.assertEqual([row["workspaceId"] for row in page["items"]], [visible_id])
        self.assertNotIn(hidden_id, [row["workspaceId"] for row in page["items"]])

        # Existing unauthorized parent, missing parent and cross-Organization parent
        # all preserve the same non-enumerating public 404 response.
        concealed = []
        for parent_id in (hidden_id, "missing-parent", other_default_id):
            status, body = await self.request(
                f"/api/v1/organizations/{org_id}/workspaces", cookie=cookie,
                query=parent_query(parent_id),
            )
            self.assertEqual(status, 404, parent_id)
            self.assertEqual(body["error"]["code"], "not_found")
            concealed.append(body)
        self.assertEqual(concealed[0], concealed[1])
        self.assertEqual(concealed[0], concealed[2])

        # Structurally invalid parent identifiers remain malformed input, not a lookup.
        status, body = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", cookie=cookie,
            query=parent_query("Bad Parent"),
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "invalid_request")
        # Cross-Organization parent remains concealed even when the actor is a
        # member/administrator of that other Organization.
        self.assertNotEqual(org_id, other_org_id)
        self.assertNotEqual(default_id, other_default_id)

    async def test_status_filters_and_effective_lifecycle_recovery_views(self):
        cookie = await self.login()
        org, default = await self.create_org(cookie)
        org_id, default_id = org["organizationId"], default["workspaceId"]
        query = urlencode({"offset": 0, "limit": 25, "search": "Hierarchy", "status": "active"}).encode()
        status, page = await self.request("/api/v1/organizations", cookie=cookie, query=query)
        self.assertEqual(status, 200)
        self.assertIn(org_id, {row["organizationId"] for row in page["items"]})
        # Suspend organization: stored state changes, workspace stored state does not.
        status, suspended_org = await self.request(
            f"/api/v1/organizations/{org_id}/suspend", method="POST", cookie=cookie,
            body={"version": org["version"]},
        )
        self.assertEqual(status, 200)
        self.assertEqual(suspended_org["effectiveStatus"], "blocked")
        self.assertEqual(suspended_org["blockingReason"], "organization_suspended")
        status, contexts = await self.request("/api/v1/contexts", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertFalse(any(item.get("organizationId") == org_id for item in contexts["items"]))
        status, blocked_ws = await self.request(f"/api/v1/workspaces/{default_id}", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertEqual(blocked_ws["status"], "active")
        self.assertEqual(blocked_ws["effectiveStatus"], "blocked")
        self.assertEqual(blocked_ws["blockingReason"], "organization_suspended")
        query = urlencode({"organizationId": org_id}).encode()
        status, actions = await self.request("/api/v1/management/actions", cookie=cookie, query=query)
        self.assertEqual(status, 200)
        self.assertIn("organization.reactivate", actions["actions"])
        # Suspended organization status filter includes it.
        query = urlencode({"offset": 0, "limit": 25, "search": "Hierarchy", "status": "suspended"}).encode()
        status, page = await self.request("/api/v1/organizations", cookie=cookie, query=query)
        self.assertEqual(status, 200)
        self.assertIn(org_id, {row["organizationId"] for row in page["items"]})
        status, active_org = await self.request(
            f"/api/v1/organizations/{org_id}/reactivate", method="POST", cookie=cookie,
            body={"version": suspended_org["version"]},
        )
        self.assertEqual(status, 200)
        self.assertEqual(active_org["effectiveStatus"], "active")
        # Suspend workspace and verify recovery read/action/list, then reactivate.
        status, suspended_ws = await self.request(
            f"/api/v1/workspaces/{default_id}/suspend", method="POST", cookie=cookie,
            body={"version": default["version"]},
        )
        self.assertEqual(status, 200)
        self.assertEqual(suspended_ws["status"], "suspended")
        self.assertEqual(suspended_ws["effectiveStatus"], "blocked")
        self.assertEqual(suspended_ws["blockingReason"], "workspace_suspended")
        status, blocked = await self.request(f"/api/v1/workspaces/{default_id}", cookie=cookie)
        self.assertEqual((status, blocked["blockingReason"]), (200, "workspace_suspended"))
        query = urlencode({"organizationId": org_id, "workspaceId": default_id}).encode()
        status, actions = await self.request("/api/v1/management/actions", cookie=cookie, query=query)
        self.assertEqual(status, 200)
        self.assertIn("workspace.reactivate", actions["actions"])
        status, active_ws = await self.request(
            f"/api/v1/workspaces/{default_id}/reactivate", method="POST", cookie=cookie,
            body={"version": suspended_ws["version"]},
        )
        self.assertEqual(status, 200)
        self.assertEqual(active_ws["status"], "active")
        self.assertEqual(active_ws["effectiveStatus"], "active")
        self.assertIn("workspaceId", active_ws)

    async def test_query_shape_and_unknown_routes_fail_closed(self):
        cookie = await self.login()
        org, _ = await self.create_org(cookie)
        org_id = org["organizationId"]
        for query in (
            b"status=deleted", b"parentId=", b"parentId=root&parentId=root",
            b"unknown=1", b"status=active&status=suspended",
        ):
            status, _ = await self.request(
                f"/api/v1/organizations/{org_id}/workspaces", cookie=cookie, query=query,
            )
            self.assertEqual(status, 400, query)
        status, _ = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", method="POST", cookie=cookie,
            body={"name": "X", "parentId": "root"},
        )
        self.assertEqual(status, 400)
        status, _ = await self.request("/api/v1/organizations/foreign/workspaces", cookie=cookie)
        self.assertEqual(status, 404)
        status, _ = await self.request("/api/v1/management/users", cookie=cookie)
        self.assertEqual(status, 404)

    async def test_initial_admin_workspace_creation_enables_immediate_details_and_management(self):
        cookie = await self.login()
        org, default = await self.create_org(cookie, name="H01 HTTP Org")
        org_id, default_id = org["organizationId"], default["workspaceId"]
        status, child = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", method="POST", cookie=cookie,
            body={
                "name": "Provisioned Child",
                "parentId": default_id,
                "administratorId": self.principal.principal_id,
            },
        )
        self.assertEqual(status, 201)
        child_id = child["workspaceId"]
        self.assertEqual(child["parentId"], default_id)
        self.assertEqual(child["effectiveStatus"], "active")
        self.assertEqual(
            [entry["workspaceId"] for entry in child["path"]], [default_id, child_id],
        )
        status, body = await self.request(f"/api/v1/workspaces/{child_id}", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertEqual(body["name"], "Provisioned Child")
        self.assertEqual(body["effectiveStatus"], "active")
        selector = urlencode({"organizationId": org_id, "workspaceId": child_id}).encode()
        status, actions = await self.request(
            "/api/v1/management/actions", cookie=cookie, query=selector,
        )
        self.assertEqual(status, 200)
        self.assertIn("workspace.update", actions["actions"])
        status, renamed = await self.request(
            f"/api/v1/workspaces/{child_id}", method="PATCH", cookie=cookie,
            body={"name": "Provisioned Child Renamed", "version": child["version"]},
        )
        self.assertEqual((status, renamed["name"]), (200, "Provisioned Child Renamed"))
        status, root = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", method="POST", cookie=cookie,
            body={
                "name": "Provisioned Root",
                "administratorId": self.principal.principal_id,
            },
        )
        self.assertEqual(status, 201)
        root_id = root["workspaceId"]
        self.assertIsNone(root["parentId"])
        status, root_body = await self.request(f"/api/v1/workspaces/{root_id}", cookie=cookie)
        self.assertEqual((status, root_body["effectiveStatus"]), (200, "active"))
        query = urlencode({"offset": 0, "limit": 25, "parentId": "root"}).encode()
        status, page = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", cookie=cookie, query=query,
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            {row["workspaceId"] for row in page["items"]}, {default_id, root_id},
        )
        query = urlencode({"offset": 0, "limit": 25, "search": "Provisioned Child"}).encode()
        status, page = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", cookie=cookie, query=query,
        )
        self.assertEqual((status, page["total"]), (200, 1))
        self.assertEqual(page["items"][0]["workspaceId"], child_id)

    async def test_workspace_initial_admin_rejects_unknown_invalid_and_escalating_requests(self):
        cookie = await self.login()
        org, _ = await self.create_org(cookie, name="H01 HTTP Reject Org")
        org_id = org["organizationId"]
        for body, expected in (
            ({"name": "Rejected H01", "administratorId": "missing-principal"}, 404),
            ({"name": "Rejected H01", "administratorId": "Bad ID"}, 400),
            ({
                "name": "Rejected H01",
                "administratorId": self.principal.principal_id,
                "roleId": "caller-chosen-role",
            }, 400),
            ({
                "name": "Rejected H01",
                "administratorId": self.principal.principal_id,
                "permissions": ["workspace.read", "organization.read"],
            }, 400),
        ):
            status, _ = await self.request(
                f"/api/v1/organizations/{org_id}/workspaces", method="POST",
                cookie=cookie, body=body,
            )
            self.assertEqual(status, expected, body)
        query = urlencode({"offset": 0, "limit": 25, "search": "Rejected H01"}).encode()
        status, page = await self.request(
            f"/api/v1/organizations/{org_id}/workspaces", cookie=cookie, query=query,
        )
        self.assertEqual((status, page["total"]), (200, 0))
