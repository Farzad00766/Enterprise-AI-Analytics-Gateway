import asyncio
import runpy
import subprocess
import sys
import unittest
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any
from uuid import UUID

from eaag_control_plane.runtime import (
    ApplicationRuntime,
    ExecutionMode,
    Probe,
    RuntimeConfig,
    RuntimeShutdownError,
    RuntimeStartupError,
    new_correlation_id,
)

CONFIG = RuntimeConfig(mode=ExecutionMode.CONTROLLED_DEVELOPMENT)


class RuntimeConfigurationTests(unittest.TestCase):
    def test_controlled_development_and_explicit_loopback(self) -> None:
        self.assertEqual(CONFIG.host, "127.0.0.1")
        self.assertEqual(replace(CONFIG, host="::1").host, "::1")

    def test_rejects_prohibited_modes_and_invalid_http_configuration(self) -> None:
        invalid: tuple[dict[str, Any], ...] = (
            {"mode": "production"},
            {"mode": "isolated-test"},
            {"mode": None},
            {"host": "0.0.0.0"},
            {"host": "::"},
            {"host": "192.0.2.1"},
            {"host": "localhost"},
            {"port": True},
            {"port": 0},
            {"port": 65536},
            {"startup_timeout_seconds": 0},
            {"readiness_timeout_seconds": 5},
            {"max_concurrent_requests": 0},
            {"max_request_body_bytes": 1},
            {"log_level": "DEBUG"},
        )
        for overrides in invalid:
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                replace(CONFIG, **overrides)

    def test_correlation_ids_are_distinct_uuid4_values(self) -> None:
        first, second = new_correlation_id(), new_correlation_id()
        self.assertNotEqual(first, second)
        self.assertEqual(UUID(first).version, 4)
        self.assertEqual(UUID(second).version, 4)

    def test_import_has_no_runtime_side_effects(self) -> None:
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                """
import asyncio
import socket
import sys
from unittest.mock import patch

with patch.object(socket, 'socket', side_effect=AssertionError('unexpected socket')):
    import eaag_control_plane.runtime
assert not {'fastapi', 'uvicorn', 'sqlalchemy', 'psycopg'} & sys.modules.keys()
""",
            ],
            check=True,
        )

    def test_transport_dependencies_are_restricted_to_the_http_host(self) -> None:
        checker = Path(__file__).resolve().parents[2] / "scripts/check_import_boundaries.py"
        violations = runpy.run_path(str(checker))["violations"]
        self.assertFalse(
            violations("eaag_control_plane.http", {"fastapi", "pydantic", "starlette"})
        )
        self.assertFalse(violations("eaag_control_plane.__main__", {"uvicorn"}))
        for module in (
            "eaag_control_plane.runtime",
            "eaag_application.organizations.ports",
            "eaag_domain.organizations",
        ):
            with self.subTest(module=module):
                self.assertEqual(len(violations(module, {"fastapi", "uvicorn", "starlette"})), 3)


class RuntimeLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_empty_controlled_profile_only_reports_its_own_lifecycle(self) -> None:
        runtime = ApplicationRuntime(CONFIG, dependencies=())
        self.assertFalse(runtime.live)
        self.assertFalse(await runtime.ready())
        async with runtime.lifespan():
            self.assertTrue(runtime.live)
            self.assertTrue(await runtime.ready())
            with self.assertRaises(RuntimeError):
                async with runtime.lifespan():
                    self.fail("Concurrent startup must be refused")
        self.assertFalse(runtime.live)
        self.assertFalse(await runtime.ready())

    async def test_dependency_readiness_fails_closed_and_recovers(self) -> None:
        outcome = "pending"

        async def probe() -> bool:
            if outcome == "error":
                raise RuntimeError("synthetic private diagnostic")
            return outcome == "available"

        @asynccontextmanager
        async def dependency() -> AsyncIterator[Probe]:
            self.assertTrue(runtime.live)
            self.assertFalse(await runtime.ready())
            yield probe
            self.assertFalse(await runtime.ready())

        runtime = ApplicationRuntime(CONFIG, dependencies=(dependency,))
        async with runtime.lifespan():
            self.assertTrue(runtime.live)
            self.assertFalse(await runtime.ready())
            outcome = "error"
            self.assertFalse(await runtime.ready())
            outcome = "available"
            self.assertTrue(await runtime.ready())

    async def test_partial_startup_unwinds_and_error_is_sanitized(self) -> None:
        events: list[str] = []

        async def probe() -> bool:
            return True

        @asynccontextmanager
        async def first() -> AsyncIterator[Probe]:
            events.append("opened")
            try:
                yield probe
            finally:
                events.append("closed")

        def broken() -> AbstractAsyncContextManager[Probe]:
            raise RuntimeError("synthetic private diagnostic")

        runtime = ApplicationRuntime(CONFIG, dependencies=(first, broken))
        with self.assertRaisesRegex(RuntimeStartupError, "^Runtime initialization failed$"):
            async with runtime.lifespan():
                self.fail("Failed startup must not serve")
        self.assertEqual(events, ["opened", "closed"])
        self.assertFalse(runtime.live)
        self.assertFalse(await runtime.ready())

    async def test_unresponsive_dependency_readiness_is_bounded(self) -> None:
        async def probe() -> bool:
            await asyncio.Future[None]()
            return True

        @asynccontextmanager
        async def dependency() -> AsyncIterator[Probe]:
            yield probe

        runtime = ApplicationRuntime(
            replace(CONFIG, readiness_timeout_seconds=1), dependencies=(dependency,)
        )
        async with runtime.lifespan():
            async with asyncio.timeout(3):
                self.assertFalse(await runtime.ready())
            self.assertTrue(runtime.live)

    async def test_startup_timeout_releases_already_acquired_dependencies(self) -> None:
        released = asyncio.Event()

        async def probe() -> bool:
            return True

        @asynccontextmanager
        async def acquired() -> AsyncIterator[Probe]:
            try:
                yield probe
            finally:
                released.set()

        @asynccontextmanager
        async def stalled() -> AsyncIterator[Probe]:
            await asyncio.Future[None]()
            yield probe

        runtime = ApplicationRuntime(
            replace(CONFIG, startup_timeout_seconds=1), dependencies=(acquired, stalled)
        )
        async with asyncio.timeout(3):
            with self.assertRaisesRegex(RuntimeStartupError, "^Runtime initialization failed$"):
                async with runtime.lifespan():
                    self.fail("Startup timeout must not serve")
        self.assertTrue(released.is_set())
        self.assertFalse(runtime.live)
        self.assertFalse(await runtime.ready())

    async def test_shutdown_timeout_cancels_stalled_cleanup(self) -> None:
        cancelled = asyncio.Event()

        async def probe() -> bool:
            return True

        @asynccontextmanager
        async def dependency() -> AsyncIterator[Probe]:
            try:
                yield probe
            finally:
                try:
                    await asyncio.Future[None]()
                except asyncio.CancelledError:
                    cancelled.set()
                    raise

        runtime = ApplicationRuntime(
            replace(CONFIG, shutdown_grace_seconds=1), dependencies=(dependency,)
        )
        async with asyncio.timeout(3):
            with self.assertRaisesRegex(RuntimeShutdownError, "^Runtime cleanup timed out$"):
                async with runtime.lifespan():
                    self.assertTrue(await runtime.ready())
            await cancelled.wait()
        self.assertFalse(runtime.live)
        self.assertFalse(await runtime.ready())

    async def test_cancelled_runtime_releases_dependencies(self) -> None:
        started = asyncio.Event()
        released = asyncio.Event()

        async def probe() -> bool:
            return True

        @asynccontextmanager
        async def dependency() -> AsyncIterator[Probe]:
            try:
                yield probe
            finally:
                released.set()

        runtime = ApplicationRuntime(CONFIG, dependencies=(dependency,))

        async def run() -> None:
            async with runtime.lifespan():
                started.set()
                await asyncio.Future[None]()

        task = asyncio.create_task(run())
        await started.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(released.is_set())
        self.assertFalse(runtime.live)
        self.assertFalse(await runtime.ready())

    async def test_shutdown_error_is_sanitized_and_state_is_cleared(self) -> None:
        async def probe() -> bool:
            return True

        @asynccontextmanager
        async def dependency() -> AsyncIterator[Probe]:
            yield probe
            raise RuntimeError("synthetic private diagnostic")

        runtime = ApplicationRuntime(CONFIG, dependencies=(dependency,))
        with self.assertRaisesRegex(RuntimeShutdownError, "^Runtime cleanup failed$"):
            async with runtime.lifespan():
                self.assertTrue(await runtime.ready())
        self.assertFalse(runtime.live)
        self.assertFalse(await runtime.ready())
