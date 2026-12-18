"""Real numeric-loopback HTTP socket, real Identity/Policy/canonical Memory composition."""

import asyncio
import http.client
import json
import socket
import unittest

import uvicorn
from eaag_control_plane.organization_runtime import create_organization_app
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig
from eaag_domain.values import PrincipalReference, PrincipalType, ResourceName
from eaag_identity_adapters.controlled import operator_channel
from eaag_identity_adapters.security import OpaqueTokens


class WireManagement(unittest.IsolatedAsyncioTestCase):
    async def test_real_socket_login_atomic_create_context_logout(self):
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.addCleanup(listener.close)
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        app = create_organization_app(RuntimeConfig(
            ExecutionMode.CONTROLLED_DEVELOPMENT, port=port,
        ))
        password = OpaqueTokens().new()
        principal = PrincipalReference("synthetic-wire", PrincipalType.HUMAN_USER)
        with operator_channel():
            proof = app.service.arm("bootstrap")
            app.service.bootstrap(
                proof, principal.principal_id, ResourceName("Wire subject"), password,
            )
            app.management_store.approve_initial_administrator(principal)
        server = uvicorn.Server(uvicorn.Config(
            app, host="127.0.0.1", port=port, loop="asyncio", http="h11", ws="none",
            lifespan="on", access_log=False, proxy_headers=False, log_level="critical",
            timeout_graceful_shutdown=2,
        ))
        task = asyncio.create_task(server.serve(sockets=[listener]))

        async def stop():
            server.should_exit = True
            await asyncio.wait_for(task, 5)

        self.addAsyncCleanup(stop)
        async with asyncio.timeout(5):
            while not server.started:
                if task.done():
                    self.fail("Controlled Memory wire host failed to start")
                await asyncio.sleep(0.01)

        def request(method, path, body=None, cookie=None):
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                headers = {"Origin": "http://127.0.0.1:5173", "X-EAAG-CSRF": "1"}
                if cookie:
                    headers["Cookie"] = cookie
                if body is not None:
                    headers["Content-Type"] = "application/json"
                connection.request(
                    method, path, body=json.dumps(body) if body is not None else None,
                    headers=headers,
                )
                response = connection.getresponse()
                return response.status, response.getheaders(), json.loads(response.read())
            finally:
                connection.close()

        status, headers, _ = await asyncio.to_thread(request, "POST", "/api/v1/auth/login", {
            "principalId": principal.principal_id, "password": password.value,
        })
        self.assertEqual(status, 200)
        cookies = [value for key, value in headers if key.lower() == "set-cookie"]
        cookie = cookies[0].split(";", 1)[0]
        self.assertIn("Path=/api/v1;", cookies[0])
        status, headers, created = await asyncio.to_thread(
            request, "POST", "/api/v1/organizations",
            {"name": "Wire organization", "administratorId": principal.principal_id}, cookie,
        )
        self.assertEqual(status, 201)
        self.assertEqual(created["organization"]["organizationId"],
                         created["defaultWorkspace"]["organizationId"])
        self.assertEqual(dict(headers).get("cache-control"), "no-store")
        status, _, contexts = await asyncio.to_thread(
            request, "GET", "/api/v1/contexts", None, cookie,
        )
        self.assertEqual(status, 200)
        self.assertEqual({s["type"] for s in contexts["items"]},
                         {"platform", "organization", "workspace"})
        self.assertEqual((await asyncio.to_thread(
            request, "POST", "/api/v1/auth/logout", None, cookie,
        ))[0], 200)
        self.assertEqual((await asyncio.to_thread(
            request, "GET", "/api/v1/contexts", None, cookie,
        ))[0], 401)
