"""Wire tests for the FP-002 control plane using an ephemeral loopback socket."""

import asyncio
import http.client
import json
import socket
import subprocess
import sys
import unittest
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from unittest.mock import PropertyMock, patch
from uuid import UUID

import uvicorn
from eaag_control_plane.http import LIVE_PATH, READY_PATH, create_app
from eaag_control_plane.runtime import ApplicationRuntime, ExecutionMode, Probe, RuntimeConfig


class RuntimeHTTPTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.allow_probe = True
        self.enter_probe = asyncio.Event()
        self.release_probe = asyncio.Event()
        self.release_probe.set()
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.addCleanup(listener.close)
        listener.bind(("127.0.0.1", 0))
        self.port = listener.getsockname()[1]
        config = RuntimeConfig(
            mode=ExecutionMode.CONTROLLED_DEVELOPMENT,
            port=self.port,
            request_timeout_seconds=2,
            readiness_timeout_seconds=1,
            max_concurrent_requests=1,
        )

        @asynccontextmanager
        async def dependency() -> AsyncIterator[Probe]:
            async def probe() -> bool:
                self.enter_probe.set()
                await self.release_probe.wait()
                return self.allow_probe

            yield probe

        self.runtime = ApplicationRuntime(config, dependencies=(dependency,))
        self.app = create_app(self.runtime)
        self.server = uvicorn.Server(
            uvicorn.Config(
                self.app,
                host=config.host,
                port=config.port,
                loop="asyncio",
                http="h11",
                ws="none",
                proxy_headers=False,
                lifespan="on",
                access_log=False,
                log_level="critical",
                timeout_graceful_shutdown=2,
            )
        )
        self.task = asyncio.create_task(self.server.serve(sockets=[listener]))
        self.addAsyncCleanup(self.stop)
        async with asyncio.timeout(5):
            while not self.server.started:
                if self.task.done():
                    self.fail("Loopback server failed to start")
                await asyncio.sleep(0.01)

    async def stop(self) -> None:
        self.release_probe.set()
        self.server.should_exit = True
        await asyncio.wait_for(self.task, 5)
        self.assertFalse(self.runtime.live)
        self.assertFalse(await self.runtime.ready())

    async def request(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str] | None = None,
        body: bytes | None = None,
    ) -> tuple[int, dict[str, str], dict[str, object]]:
        def send() -> tuple[int, dict[str, str], dict[str, object]]:
            connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            try:
                connection.request(method, path, body=body, headers=headers or {})
                response = connection.getresponse()
                return response.status, dict(response.getheaders()), json.loads(response.read())
            finally:
                connection.close()

        return await asyncio.to_thread(send)

    async def test_health_uuid_correlation_and_dependency_failure(self) -> None:
        first = await self.request("GET", LIVE_PATH, headers={"X-Request-ID": "caller-value"})
        second = await self.request("GET", READY_PATH)
        self.assertEqual((first[0], first[2]), (200, {"status": "alive"}))
        self.assertEqual((second[0], second[2]), (200, {"status": "ready"}))
        self.assertNotEqual(first[1]["x-request-id"], second[1]["x-request-id"])
        self.assertEqual(UUID(first[1]["x-request-id"]).version, 4)
        self.assertEqual(first[1]["cache-control"], "no-store")
        self.allow_probe = False
        status, _, body = await self.request("GET", READY_PATH)
        self.assertEqual((status, body), (503, {"status": "not_ready"}))
        self.assertEqual((await self.request("GET", LIVE_PATH))[0], 200)

    async def test_routes_body_and_host_are_restricted(self) -> None:
        self.assertEqual(
            {getattr(route, "path", None) for route in self.app.routes}, {LIVE_PATH, READY_PATH}
        )
        for path in ("/api/v1/organizations", "/docs", "/openapi.json", LIVE_PATH + "/"):
            status, headers, body = await self.request("GET", path)
            self.assertEqual(status, 404)
            self.assertEqual(
                body, {"error": {"code": "not_found", "message": "Resource not found."}}
            )
            self.assertEqual(UUID(headers["x-request-id"]).version, 4)
        self.assertEqual((await self.request("POST", LIVE_PATH))[0], 405)
        self.assertEqual((await self.request("GET", LIVE_PATH, body=b"payload"))[0], 413)
        self.assertEqual(
            (await self.request("GET", LIVE_PATH, headers={"Host": "invalid.example"}))[0], 403
        )

    async def test_unhandled_application_failure_uses_sanitized_json(self) -> None:
        with patch.object(
            ApplicationRuntime,
            "live",
            new_callable=PropertyMock,
            side_effect=RuntimeError("synthetic private diagnostic"),
        ):
            status, headers, body = await self.request("GET", LIVE_PATH)
        self.assertEqual(status, 500)
        self.assertEqual(
            body, {"error": {"code": "internal_error", "message": "Internal server error."}}
        )
        self.assertEqual(UUID(headers["x-request-id"]).version, 4)

    async def test_concurrent_request_limit_refuses_excess_work(self) -> None:
        self.release_probe.clear()
        pending = asyncio.create_task(self.request("GET", READY_PATH))
        try:
            await asyncio.wait_for(self.enter_probe.wait(), 2)
            status, _, body = await self.request("GET", LIVE_PATH)
            self.assertEqual(
                (status, body),
                (
                    503,
                    {
                        "error": {
                            "code": "busy",
                            "message": "Runtime is busy.",
                        }
                    },
                ),
            )
        finally:
            self.release_probe.set()
            self.assertEqual((await pending)[0], 200)

    async def test_request_deadline_bounds_body_wait(self) -> None:
        reader, writer = await asyncio.open_connection("127.0.0.1", self.port)
        try:
            writer.write(
                f"GET {LIVE_PATH} HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\n"
                "Content-Length: 1\r\n\r\n".encode("ascii")
            )
            await writer.drain()
            async with asyncio.timeout(5):
                reply = await reader.read()
            self.assertTrue(reply.startswith(b"HTTP/1.1 504"))
            self.assertIn(b'"code":"request_timeout"', reply)
            self.assertIn(b"x-request-id:", reply.lower())
        finally:
            writer.close()
            await writer.wait_closed()


class EntrypointDenialTests(unittest.TestCase):
    def test_forbidden_modes_and_binds_fail_before_http_startup(self) -> None:
        for args in (
            ["--mode", "production"],
            ["--mode", "unknown"],
            ["--mode", "controlled-development", "--host", "0.0.0.0"],
            ["--mode", "controlled-development", "--host", "::"],
        ):
            with self.subTest(args=args):
                result = subprocess.run(
                    [sys.executable, "-B", "-m", "eaag_control_plane", *args],
                    capture_output=True,
                    timeout=10,
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertNotIn(b"Uvicorn running", result.stderr)
