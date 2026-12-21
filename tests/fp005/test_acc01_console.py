"""Loopback product asset routing and link/authority denials; not executed here."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from eaag_control_plane.console_runtime import ProductConsole
from eaag_domain.errors import InvalidValue


class API:
    runtime = SimpleNamespace(config=SimpleNamespace(port=8765))

    def __init__(self):
        self.calls = []

    async def __call__(self, scope, receive, send):
        self.calls.append(scope["path"])
        await send({"type": "http.response.start", "status": 418, "headers": []})
        await send({"type": "http.response.body", "body": b"api"})


class ProductConsoleBoundary(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "index.html").write_text("<html>product</html>", encoding="utf-8")
        (self.root / "private.txt").write_text("not public", encoding="utf-8")
        assets = self.root / "assets"
        assets.mkdir()
        (assets / "app-123.js").write_text("console.log('product');", encoding="utf-8")
        (assets / "font-123.woff").write_text("font-data", encoding="utf-8")
        self.api = API()
        self.app = ProductConsole(self.api, self.root)

    async def asyncTearDown(self):
        self.temp.cleanup()

    async def request(self, path, *, host=b"127.0.0.1:8765", peer="127.0.0.1",
                      method="GET", headers=(), query=b""):
        sent = []

        async def send(value):
            sent.append(value)

        async def receive():
            return {"type": "http.request", "body": b""}

        await self.app({
            "type": "http", "method": method, "path": path, "raw_path": path.encode(),
            "query_string": query, "headers": [(b"host", host), *headers],
            "client": (peer, 1),
        }, receive, send)
        return sent

    async def test_spa_routes_share_same_origin_with_security_headers(self):
        for path in (
            "/", "/login", "/overview", "/organizations",
            "/organizations/org-a", "/organizations/org-a/workspaces",
            "/organizations/org-a/workspaces/ws-a", "/users", "/data-sources",
            "/data-catalog", "/datasets", "/semantic-models", "/knowledge-sources",
            "/query-workbench", "/access-flow-designer", "/data-access-tools",
            "/ai-consumers", "/exposure-profiles", "/mcp-rest-endpoints",
            "/access-policies", "/data-classification", "/data-protection",
            "/secrets-credentials", "/audit-logs", "/request-history",
            "/monitoring", "/system-health", "/settings",
            "/connections", "/catalog", "/workbench", "/modeler", "/registry",
            "/publication", "/governance",
        ):
            sent = await self.request(path)
            self.assertEqual(sent[0]["status"], 200, path)
            self.assertIn(b"product", sent[1]["body"])
            self.assertIn((b"cache-control", b"no-store"), sent[0]["headers"])

    async def test_built_assets_are_served_but_missing_assets_stay_404(self):
        def assert_content_type(headers, media_type, parameters, path):
            values = [value for key, value in headers if key.lower() == b"content-type"]
            self.assertEqual(len(values), 1, path)
            parts = [part.strip() for part in values[0].decode("ascii").split(";") if part.strip()]
            self.assertTrue(parts, path)
            self.assertEqual(parts[0].lower(), media_type.lower(), path)
            actual = {}
            for parameter in parts[1:]:
                key, separator, value = parameter.partition("=")
                self.assertEqual(separator, "=", path)
                key = key.strip().lower()
                self.assertNotIn(key, actual, path)
                actual[key] = value.strip().strip('"').lower()
            self.assertEqual(actual, parameters, path)

        for path, body, media_type, parameters in (
            ("/assets/app-123.js", b"product", "text/javascript", {"charset": "utf-8"}),
            ("/assets/font-123.woff", b"font-data", "font/woff", {}),
        ):
            sent = await self.request(path)
            self.assertEqual(sent[0]["status"], 200, path)
            self.assertIn(body, sent[1]["body"])
            assert_content_type(sent[0]["headers"], media_type, parameters, path)
            headers = {key.lower(): value for key, value in sent[0]["headers"]}
            self.assertEqual(headers.get(b"cache-control"), b"no-store", path)
            self.assertEqual(headers.get(b"x-content-type-options"), b"nosniff", path)
            self.assertEqual(headers.get(b"referrer-policy"), b"no-referrer", path)
            self.assertIn(b"default-src 'self'", headers.get(b"content-security-policy", b""), path)
        for path in ("/assets/missing.js", "/assets/missing.woff", "/assets/nested/app.js"):
            self.assertEqual((await self.request(path))[0]["status"], 404, path)

    async def test_api_never_becomes_spa_success(self):
        for path in ("/api/v1/organizations", "/API/v1/auth/me", "/api%2fv1"):
            sent = await self.request(path)
            self.assertEqual(sent[0]["status"], 418)
        self.assertEqual(len(self.api.calls), 3)

    async def test_organization_tab_deep_links_get_shell_without_resource_disclosure(self):
        for organization in ("org-a", "foreign-org", "id-53581fc4562acca9282fd74755f04fbb"):
            for tab in (b"overview", b"workspaces", b"settings", b"lifecycle"):
                path = "/organizations/" + organization
                sent = await self.request(path, query=b"tab=" + tab)
                self.assertEqual(sent[0]["status"], 200)
                self.assertEqual(sent[1]["body"], b"<html>product</html>")
                self.assertEqual((await self.request(path, query=b"tab=" + tab,
                                                      method="HEAD"))[1]["body"], b"")
        # Shell availability is independent of tenant existence/authority.
        # Resource reads still go to the protected API, never static fallback.
        self.assertEqual((await self.request("/api/v1/organizations/foreign-org",
                                             query=b"tab=settings"))[0]["status"], 418)

    async def test_tab_query_is_narrow_and_preserves_request_boundaries(self):
        for query in (b"tab=", b"tab=Settings", b"tab=unknown", b"tab=settings&tab=overview",
                      b"tab=settings&x=1", b"tab=%73ettings", b"tab=settings#x",
                      b"x=1", b"tab=settings\n", b"tab=settings" + b"x" * 100):
            self.assertEqual((await self.request("/organizations/org-a", query=query))[0]["status"], 404)
        for path in ("/organizations", "/organizations/org-a/workspaces", "/overview",
                     "/assets/app-123.js", "/assets/missing.js", "/unknown"):
            self.assertEqual((await self.request(path, query=b"tab=settings"))[0]["status"], 404)
        for values in ({"host": b"localhost:8765"}, {"peer": "172.20.0.2"},
                       {"headers": ((b"x-forwarded-host", b"127.0.0.1:8765"),)}):
            self.assertEqual((await self.request("/organizations/org-a",
                                                 query=b"tab=settings", **values))[0]["status"], 403)
        self.assertEqual((await self.request("/organizations/org-a", query=b"tab=settings",
                                             method="POST"))[0]["status"], 405)

    async def test_studio_private_files_traversal_and_arbitrary_routes_are_not_served(self):
        for path in ("/__dev/components", "/design-system", "/private.txt",
                     "/../private.txt", "/organizations/a/../../private.txt",
                     "/not-a-route", "/overview/extra", "/data-sources/extra",
                     "/settings/extra"):
            self.assertEqual((await self.request(path))[0]["status"], 404, path)
        sent = []
        async def send(value): sent.append(value)
        async def receive(): return {"type": "http.request", "body": b""}
        await self.app({
            "type": "http", "method": "GET", "path": "/overview",
            "raw_path": b"/overview", "query_string": b"x=1",
            "headers": [(b"host", b"127.0.0.1:8765")], "client": ("127.0.0.1", 1),
        }, receive, send)
        self.assertEqual(sent[0]["status"], 404)

    async def test_remote_alias_duplicate_host_and_forwarding_reject(self):
        for values in (
            {"host": b"localhost:8765"}, {"peer": "172.20.0.2"},
            {"headers": ((b"host", b"127.0.0.1:8765"),)},
            {"headers": ((b"x-forwarded-host", b"127.0.0.1:8765"),)},
        ):
            self.assertEqual((await self.request("/", **values))[0]["status"], 403)

    async def test_head_is_bodyless_and_non_get_denied(self):
        self.assertEqual((await self.request("/", method="HEAD"))[1]["body"], b"")
        self.assertEqual((await self.request("/", method="POST"))[0]["status"], 405)

    def test_missing_product_build_is_not_silently_substituted(self):
        with self.assertRaises(InvalidValue):
            ProductConsole(self.api, self.root / "absent")
