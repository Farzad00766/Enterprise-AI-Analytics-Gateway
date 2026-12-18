"""Actual controlled ASGI/service/policy/canonical Memory composition; no database mock."""

import json
import unittest

from eaag_control_plane.organization_runtime import create_organization_app
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig
from eaag_domain.values import PrincipalReference, PrincipalType, ResourceName
from eaag_identity_adapters.controlled import operator_channel
from eaag_identity_adapters.security import OpaqueTokens


class ManagementHTTP(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = create_organization_app(RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT))
        self.lifecycle = self.app.runtime.lifespan()
        await self.lifecycle.__aenter__()
        self.password = OpaqueTokens().new()
        self.principal = PrincipalReference("synthetic-http", PrincipalType.HUMAN_USER)
        with operator_channel():
            proof = self.app.service.arm("bootstrap")
            self.app.service.bootstrap(
                proof, self.principal.principal_id, ResourceName("Synthetic HTTP"), self.password,
            )
            self.app.management_store.approve_initial_administrator(self.principal)

    async def asyncTearDown(self):
        await self.lifecycle.__aexit__(None, None, None)

    async def request(self, path, method="GET", body=None, cookie=None, headers=None, raw=None):
        sent = []
        values = {
            b"host": b"127.0.0.1:8765", b"origin": b"http://127.0.0.1:5173",
            b"x-eaag-csrf": b"1",
        }
        data = b""
        if body is not None:
            data = json.dumps(body).encode()
            values[b"content-type"] = b"application/json"
        if cookie is not None:
            values[b"cookie"] = cookie
        values.update(headers or {})
        messages = [{"type": "http.request", "body": data, "more_body": False}]

        async def receive():
            return messages.pop(0) if messages else {"type": "http.disconnect"}

        async def send(value):
            sent.append(value)

        await self.app({
            "type": "http", "path": path, "raw_path": raw or path.encode(),
            "query_string": b"", "method": method, "headers": list(values.items()),
            "client": ("127.0.0.1", 3456), "server": ("127.0.0.1", 8765),
            "scheme": "http", "http_version": "1.1",
        }, receive, send)
        return sent[0]["status"], sent[0]["headers"], json.loads(sent[1]["body"])

    async def login(self):
        status, headers, _ = await self.request("/api/v1/auth/login", "POST", {
            "principalId": self.principal.principal_id, "password": self.password.value,
        })
        self.assertEqual(status, 200)
        cookies = [value for key, value in headers if key == b"set-cookie"]
        self.assertTrue(any(b"Path=/api/v1; Max-Age=3600" in c for c in cookies))
        self.assertTrue(any(b"Path=/api/v1/auth; Max-Age=0" in c for c in cookies))
        return cookies[0].split(b";", 1)[0]

    async def test_real_login_create_default_discovery_context_and_rename(self):
        cookie = await self.login()
        status, _, created = await self.request("/api/v1/organizations", "POST", {
            "name": "Synthetic Org", "administratorId": self.principal.principal_id,
        }, cookie)
        self.assertEqual(status, 201)
        org = created["organization"]
        default = created["defaultWorkspace"]
        path = "/api/v1/organizations/" + org["organizationId"]
        status, _, page = await self.request("/api/v1/organizations", cookie=cookie)
        self.assertEqual((status, page["total"]), (200, 1))
        self.assertEqual((await self.request("/api/v1/contexts", cookie=cookie))[0], 200)
        status, _, updated = await self.request(path, "PATCH", {
            "name": "Renamed Org", "version": org["version"],
        }, cookie)
        self.assertEqual((status, updated["name"]), (200, "Renamed Org"))
        status, _, _ = await self.request(path, "PATCH", {
            "name": "Stale", "version": org["version"],
        }, cookie)
        self.assertEqual(status, 409)
        ws_path = "/api/v1/workspaces/" + default["workspaceId"]
        self.assertEqual((await self.request(ws_path, cookie=cookie))[0], 200)

    async def test_settings_update_validates_shape_revision_and_immutable_owner(self):
        cookie = await self.login()
        status, _, created = await self.request("/api/v1/organizations", "POST", {
            "name": "Settings Org", "administratorId": self.principal.principal_id,
        }, cookie)
        self.assertEqual(status, 201)
        org = created["organization"]
        default = created["defaultWorkspace"]
        path = "/api/v1/organizations/" + org["organizationId"]
        self.assertEqual(org["settings"]["locale"], "en")
        status, _, updated = await self.request(path, "PATCH", {
            "version": org["version"],
            "settings": {
                "businessTimezone": "Asia/Tehran", "locale": "fa",
                "retentionPolicyRef": "retention-1", "localityPolicyRef": None,
            },
        }, cookie)
        self.assertEqual((status, updated["settings"]["locale"]), (200, "fa"))
        self.assertEqual(updated["organizationId"], org["organizationId"])
        self.assertEqual((await self.request(path, "PATCH", {
            "version": org["version"],
            "settings": {
                "businessTimezone": "UTC", "locale": "en",
                "retentionPolicyRef": None, "localityPolicyRef": None,
            },
        }, cookie))[0], 409)
        ws_path = "/api/v1/workspaces/" + default["workspaceId"]
        status, _, changed = await self.request(ws_path, "PATCH", {
            "version": default["version"],
            "settings": {
                "businessTimezone": "UTC",
                "policyRefs": [{"resourceId": "resource-1", "revision": "revision-1"}],
            },
        }, cookie)
        self.assertEqual((status, changed["workspaceId"]), (200, default["workspaceId"]))

    async def test_security_guards_and_no_mass_assignment_or_physical_delete(self):
        cookie = await self.login()
        for headers in (
            {b"host": b"localhost:8765"}, {b"x-role": b"administrator"},
            {b"x-organization-id": b"foreign"}, {b"x-forwarded-host": b"127.0.0.1:8765"},
        ):
            self.assertEqual((await self.request(
                "/api/v1/organizations", cookie=cookie, headers=headers,
            ))[0], 403)
        self.assertEqual((await self.request("/api/v1/organizations"))[0], 401)
        self.assertEqual((await self.request(
            "/api/v1/organizations", "POST", {}, cookie, {b"x-eaag-csrf": b""},
        ))[0], 403)
        self.assertEqual((await self.request(
            "/api/v1/organizations", "POST",
            {"name": "X", "administratorId": self.principal.principal_id, "role": "admin"}, cookie,
        ))[0], 400)
        self.assertEqual((await self.request(
            "/api/v1/organizations", "DELETE", cookie=cookie,
        ))[0], 405)

    async def test_logout_deletes_both_paths_and_protected_access_denies(self):
        cookie = await self.login()
        status, headers, _ = await self.request("/api/v1/auth/logout", "POST", cookie=cookie)
        self.assertEqual(status, 200)
        cookies = [value for key, value in headers if key == b"set-cookie"]
        self.assertEqual(len(cookies), 2)
        self.assertTrue(all(b"Max-Age=0" in c for c in cookies))
        self.assertEqual((await self.request("/api/v1/contexts", cookie=cookie))[0], 401)
