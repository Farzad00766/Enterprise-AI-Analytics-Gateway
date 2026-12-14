"""Transport-independent lifecycle for the product control-plane host."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from enum import StrEnum
from uuid import uuid4


class ExecutionMode(StrEnum):
    CONTROLLED_DEVELOPMENT = "controlled-development"


@dataclass(frozen=True, slots=True)
class RuntimeConfig:
    mode: ExecutionMode
    host: str = "127.0.0.1"
    port: int = 8765
    startup_timeout_seconds: int = 10
    readiness_timeout_seconds: int = 2
    shutdown_grace_seconds: int = 10
    request_timeout_seconds: int = 5
    max_concurrent_requests: int = 16
    max_request_body_bytes: int = 0
    log_level: str = "INFO"

    def __post_init__(self) -> None:
        if self.mode is not ExecutionMode.CONTROLLED_DEVELOPMENT:
            raise ValueError("Unsupported runtime mode")
        if self.host not in ("127.0.0.1", "::1"):
            raise ValueError("Runtime must bind to a numeric loopback address")
        if self.log_level not in ("INFO", "WARNING", "ERROR"):
            raise ValueError("Unsupported runtime log level")
        for field, value, minimum, maximum in (
            ("port", self.port, 1, 65535),
            ("startup_timeout_seconds", self.startup_timeout_seconds, 1, 60),
            ("readiness_timeout_seconds", self.readiness_timeout_seconds, 1, 10),
            ("shutdown_grace_seconds", self.shutdown_grace_seconds, 1, 60),
            ("request_timeout_seconds", self.request_timeout_seconds, 1, 30),
            ("max_concurrent_requests", self.max_concurrent_requests, 1, 128),
            ("max_request_body_bytes", self.max_request_body_bytes, 0, 0),
        ):
            if type(value) is not int or not minimum <= value <= maximum:
                raise ValueError(f"Invalid runtime setting: {field}")
        if self.readiness_timeout_seconds >= self.request_timeout_seconds:
            raise ValueError("Readiness timeout must be shorter than the request timeout")


type Probe = Callable[[], Awaitable[bool]]
type ManagedDependency = Callable[[], AbstractAsyncContextManager[Probe]]


class RuntimeStartupError(RuntimeError):
    """Public startup failure with no dependency or exception details."""


class RuntimeShutdownError(RuntimeError):
    """Public cleanup failure with no dependency or exception details."""


def new_correlation_id() -> str:
    """Issue a server-owned correlation identifier without reflecting caller input."""
    return str(uuid4())


class ApplicationRuntime:
    """Compose only explicitly supplied dependencies for one event loop."""

    def __init__(
        self, config: RuntimeConfig, *, dependencies: tuple[ManagedDependency, ...]
    ) -> None:
        self.config = config
        self._dependencies = dependencies
        self._live = False
        self._probes: tuple[Probe, ...] | None = None
        self._cleanup: asyncio.Task[None] | None = None

    @property
    def live(self) -> bool:
        return self._live

    async def ready(self) -> bool:
        probes = self._probes
        if probes is None:
            return False
        try:
            async with asyncio.timeout(self.config.readiness_timeout_seconds):
                for probe in probes:
                    if await probe() is not True:
                        return False
        except Exception:
            # Cancellation propagates. Untrusted dependency details stay inside the boundary.
            return False
        return self._probes is probes

    @asynccontextmanager
    async def lifespan(self) -> AsyncIterator[None]:
        if self._live or self._cleanup is not None:
            raise RuntimeError("Runtime lifecycle is already active")
        self._live = True
        stack = AsyncExitStack()
        try:
            probes: list[Probe] = []
            try:
                async with asyncio.timeout(self.config.startup_timeout_seconds):
                    for dependency in self._dependencies:
                        probes.append(await stack.enter_async_context(dependency()))
            except Exception:
                raise RuntimeStartupError("Runtime initialization failed") from None
            self._probes = tuple(probes)
            yield
        finally:
            self._probes = None
            try:
                await self._close(stack)
            finally:
                self._live = False

    def _cleanup_finished(self, cleanup: asyncio.Task[None]) -> None:
        self._cleanup = None
        # Retrieve failures even if the bounded caller has already returned.
        if not cleanup.cancelled():
            cleanup.exception()

    async def _close(self, stack: AsyncExitStack) -> None:
        # Isolate the deadline from individual exit hooks. The event loop continues
        # cooperative cleanup after a timeout and prevents reacquisition meanwhile.
        cleanup = asyncio.create_task(stack.aclose())
        self._cleanup = cleanup
        cleanup.add_done_callback(self._cleanup_finished)
        try:
            done, _ = await asyncio.wait((cleanup,), timeout=self.config.shutdown_grace_seconds)
        except asyncio.CancelledError:
            cleanup.cancel()
            raise
        if not done:
            cleanup.cancel()
            raise RuntimeShutdownError("Runtime cleanup timed out")
        try:
            cleanup.result()
        except Exception:
            raise RuntimeShutdownError("Runtime cleanup failed") from None
