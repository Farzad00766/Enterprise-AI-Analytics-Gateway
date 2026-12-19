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
        self.api = API()
        self.app = ProductConsole(self.api, self.root)

    async def asyncTearDown(self):
        self.temp.cleanup()

    async def request(self, path, *, host=b"127.0.0.1:8765", peer="127.0.0.1",
                      method="GET", headers=()):
        sent = []

        async def send(value):
            sent.append(value)

        async def receive():
            return {"type": "http.request", "body": b""}

        await self.app({
            "type": "http", "method": method, "path": path, "raw_path": path.encode(),
            "query_string": b"", "headers": [(b"host", host), *headers],
            "client": (peer, 1),
        }, receive, send)
        return sent

    async def test_spa_routes_share_same_origin_with_security_headers(self):
        for path in ("/", "/login", "/organizations/org-a/workspaces/ws-a"):
            sent = await self.request(path)
            self.assertEqual(sent[0]["status"], 200)
            self.assertIn(b"product", sent[1]["body"])
            self.assertIn((b"cache-control", b"no-store"), sent[0]["headers"])

    async def test_api_never_becomes_spa_success(self):
        for path in ("/api/v1/organizations", "/API/v1/auth/me", "/api%2fv1"):
            sent = await self.request(path)
            self.assertEqual(sent[0]["status"], 418)
        self.assertEqual(len(self.api.calls), 3)

    async def test_studio_private_files_traversal_and_arbitrary_routes_are_not_served(self):
        for path in ("/__dev/components", "/design-system", "/private.txt",
                     "/../private.txt", "/organizations/a/../../private.txt"):
            self.assertEqual((await self.request(path))[0]["status"], 404)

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
