"""FP-002 health API and transport guards for the control plane."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from ipaddress import ip_address
from typing import TYPE_CHECKING, Literal

from eaag_control_plane.runtime import ApplicationRuntime, RuntimeConfig, new_correlation_id

if TYPE_CHECKING:
    from fastapi import FastAPI
    from starlette.responses import JSONResponse
    from starlette.types import ASGIApp, Message, Receive, Scope, Send

LIVE_PATH = "/api/v1/health/live"
READY_PATH = "/api/v1/health/ready"

_ERRORS = {
    400: ("invalid_request", "Invalid request."),
    403: ("forbidden", "Request is not allowed."),
    404: ("not_found", "Resource not found."),
    405: ("method_not_allowed", "Method not allowed."),
    413: ("request_too_large", "Request body is not allowed."),
    500: ("internal_error", "Internal server error."),
    503: ("busy", "Runtime is busy."),
    504: ("request_timeout", "Request deadline exceeded."),
}


def _error(status: int, headers: dict[str, str] | None = None) -> "JSONResponse":
    from starlette.responses import JSONResponse

    if status not in _ERRORS:
        status = 500
    code, message = _ERRORS[status]
    return JSONResponse({"error": {"code": code, "message": message}}, status, headers)


class RuntimeHTTPGuard:
    """Bound application requests before routing, including body and probe waits."""

    def __init__(self, app: "ASGIApp", config: RuntimeConfig) -> None:
        self.app = app
        self.config = config
        host = b"[::1]" if config.host == "::1" else b"127.0.0.1"
        self.authorities = {host, host + b":" + str(config.port).encode("ascii")}
        self.active = 0

    def _local_authority(self, scope: "Scope") -> bool:
        peer = scope.get("client")
        try:
            if not peer or not ip_address(peer[0]).is_loopback:
                return False
        except ValueError:
            return False
        hosts = [value for name, value in scope["headers"] if name == b"host"]
        return len(hosts) == 1 and hosts[0] in self.authorities

    async def __call__(self, scope: "Scope", receive: "Receive", send: "Send") -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = new_correlation_id().encode("ascii")
        started = False

        async def send_with_headers(message: "Message") -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                headers = [
                    (name, value)
                    for name, value in message.get("headers", ())
                    if name.lower() not in {b"x-request-id", b"cache-control"}
                ]
                message = {
                    **message,
                    "headers": [
                        *headers,
                        (b"x-request-id", request_id),
                        (b"cache-control", b"no-store"),
                    ],
                }
                started = True
            await send(message)

        if not self._local_authority(scope):
            await _error(403)(scope, receive, send_with_headers)
            return
        if self.active >= self.config.max_concurrent_requests:
            await _error(503)(scope, receive, send_with_headers)
            return

        self.active += 1
        try:
            async with asyncio.timeout(self.config.request_timeout_seconds):
                length = 0
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    length += len(message.get("body", b""))
                    if length > self.config.max_request_body_bytes:
                        await _error(413, {"Connection": "close"})(
                            scope, receive, send_with_headers
                        )
                        return
                    if not message.get("more_body", False):
                        break

                pending = True

                async def bodyless_receive() -> "Message":
                    nonlocal pending
                    if pending:
                        pending = False
                        return {"type": "http.request", "body": b"", "more_body": False}
                    return await receive()

                await self.app(scope, bodyless_receive, send_with_headers)
        except TimeoutError:
            if started:
                raise
            await _error(504, {"Connection": "close"})(scope, receive, send_with_headers)
        except Exception:
            if started:
                raise
            await _error(500)(scope, receive, send_with_headers)
        finally:
            self.active -= 1


def create_app(runtime: ApplicationRuntime) -> "FastAPI":
    # Import the optional host stack only at the explicit composition boundary.
    from fastapi import FastAPI, Request, Response
    from pydantic import BaseModel
    from starlette.exceptions import HTTPException
    from starlette.responses import JSONResponse

    class HealthStatus(BaseModel):
        status: Literal["alive", "unavailable", "ready", "not_ready"]

    class ErrorDetail(BaseModel):
        code: str
        message: str

    class ErrorEnvelope(BaseModel):
        error: ErrorDetail

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with runtime.lifespan():
            yield

    app = FastAPI(
        title="ORACLE NEXUS Control Plane",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
        responses={
            code: {"model": ErrorEnvelope, "description": message}
            for code, (_, message) in _ERRORS.items()
            if code != 503
        },
    )
    app.add_middleware(RuntimeHTTPGuard, config=runtime.config)

    @app.exception_handler(HTTPException)
    async def sanitized_http_error(_: Request, error: HTTPException) -> JSONResponse:
        headers = {"Allow": "GET"} if error.status_code == 405 else None
        return _error(error.status_code, headers)

    unavailable: dict[int | str, dict[str, object]] = {
        503: {"model": HealthStatus | ErrorEnvelope, "description": "Unavailable or busy"}
    }

    @app.get(LIVE_PATH, responses=unavailable)
    async def live(response: Response) -> HealthStatus:
        alive = runtime.live
        response.status_code = 200 if alive else 503
        return HealthStatus(status="alive" if alive else "unavailable")

    @app.get(READY_PATH, responses=unavailable)
    async def ready(response: Response) -> HealthStatus:
        available = await runtime.ready()
        response.status_code = 200 if available else 503
        return HealthStatus(status="ready" if available else "not_ready")

    return app
