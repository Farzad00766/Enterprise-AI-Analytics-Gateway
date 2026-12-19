"""FP-004 explicit controlled-only composition; original FP-002 host remains unchanged."""

import argparse
import asyncio
import getpass
import json
import sys
from contextlib import asynccontextmanager
from http.cookies import SimpleCookie
from ipaddress import ip_address
from uuid import uuid4

from eaag_application.audit.operation_ports import (
    reset_request_correlation,
    set_request_correlation,
)
from eaag_application.identity.mapping import principal_to_contract
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.identity import SecretText
from eaag_domain.values import ResourceName
from eaag_identity_adapters.controlled import REQUEST, compose, operator_channel
from eaag_policy_engine.reference import ReferenceEvaluator

from eaag_control_plane.http import create_app
from eaag_control_plane.identity_profiles import (
    PersistenceProfile,
    PostgreSQLTarget,
    require_profile,
)
from eaag_control_plane.runtime import ApplicationRuntime, ExecutionMode, RuntimeConfig

COOKIE = "eaag_controlled_session"
LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"
LOGOUT = "/api/v1/auth/logout"
METHODS = {LOGIN: "POST", ME: "GET", LOGOUT: "POST"}
ORIGINS = {"http://127.0.0.1:5173", "http://127.0.0.1:8765"}


def pairs(values):
    result = {}
    for key, value in values:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


class IdentityHTTP:
    """Fixed routes, no forwarding authority or arbitrary resource selectors."""
    cookie_path = "/api/v1/auth"

    def __init__(self, runtime, service, store, participant):
        self.runtime, self.service, self.store = runtime, service, store
        self.participant = participant
        self.health = create_app(runtime)
        self.active = 0
        self.policy = ReferenceEvaluator()
        self.origins = {
            "http://127.0.0.1:5173", f"http://127.0.0.1:{runtime.config.port}",
        }

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.health(scope, receive, send)
        # A global outer admission limit bounds health and identity together.
        if self.active >= self.runtime.config.max_concurrent_requests:
            return await self.response(send, 503, {"error": {
                "code": "busy", "message": "Runtime is busy.",
            }}, str(uuid4()))
        self.active += 1
        try:
            path = scope.get("path", "")
            if not self.handles_path(path):
                return await self.health(scope, receive, send)
            request_id = str(uuid4())
            token = REQUEST.set(request_id)
            correlation_token = set_request_correlation(request_id)
            started = False

            async def tracked_send(message):
                nonlocal started
                if message["type"] == "http.response.start":
                    started = True
                await send(message)

            try:
                async with asyncio.timeout(self.runtime.config.request_timeout_seconds):
                    await self.identity(scope, receive, tracked_send, request_id)
            except TimeoutError:
                if not started:
                    await self.error(send, 504, "request_timeout", request_id)
            except Exception as error:
                try:
                    from eaag_persistence.acc01_diagnostics import report_failure
                    report_failure(
                        operation="http_dispatch", stage="unhandled_request_exception",
                        error=error, transaction_outcome="not_established",
                    )
                except Exception:
                    pass
                if not started:
                    await self.error(send, 500, "internal_error", request_id)
            finally:
                reset_request_correlation(correlation_token)
                REQUEST.reset(token)
        finally:
            self.active -= 1

    def handles_path(self, path):
        return path.startswith("/api/v1/auth")

    async def response(self, send, status, body, request_id, cookie=None, allow=None):
        headers = [(b"content-type", b"application/json"), (b"cache-control", b"no-store"),
                   (b"x-request-id", request_id.encode()), (b"x-content-type-options", b"nosniff")]
        if cookie is not None:
            headers.append((b"set-cookie", cookie.encode("ascii")))
            if self.cookie_path == "/api/v1":
                # FP005 transport decision: remove legacy narrow-path credential.
                headers.append((b"set-cookie", (
                    f"{COOKIE}=; HttpOnly; SameSite=Strict; Path=/api/v1/auth; Max-Age=0"
                ).encode("ascii")))
        if allow is not None:
            headers.append((b"allow", allow.encode("ascii")))
        raw = json.dumps(body, separators=(",", ":"), ensure_ascii=True).encode()
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": raw})

    async def error(self, send, status, code, request_id, allow=None):
        messages = {
            400: "Invalid request.", 401: "Authentication required.",
            403: "Request is not allowed.",
            404: "Resource not found.", 405: "Method not allowed.", 413: "Request too large.",
            415: "Unsupported content type.", 500: "Internal server error.",
            503: "Identity unavailable.", 504: "Request deadline exceeded.",
        }
        await self.response(send, status, {"error": {
            "code": code, "message": messages.get(status, "Request denied."),
        }}, request_id, allow=allow)

    async def identity(self, scope, receive, send, request_id):
        headers = {}
        for key, value in scope["headers"]:
            key = key.lower()
            if key in headers:
                return await self.error(send, 400, "invalid_request", request_id)
            headers[key] = value
        peer = scope.get("client")
        try:
            local = peer and ip_address(peer[0]).is_loopback
        except ValueError:
            local = False
        authority = f"127.0.0.1:{self.runtime.config.port}".encode()
        if not local or headers.get(b"host") != authority:
            return await self.error(send, 403, "forbidden", request_id)
        if scope.get("query_string") or scope.get("raw_path", b"") != scope["path"].encode():
            return await self.error(send, 404, "not_found", request_id)
        path = scope["path"]
        if path not in METHODS:
            return await self.error(send, 404, "not_found", request_id)
        if scope["method"] != METHODS[path]:
            return await self.error(send, 405, "method_not_allowed", request_id, METHODS[path])
        if any(key in headers for key in (
            b"authorization", b"x-principal-id", b"x-identity", b"x-role",
            b"x-organization-id", b"x-workspace-id", b"forwarded",
        )) or any(key.startswith(b"x-forwarded-") for key in headers):
            return await self.error(send, 403, "forbidden", request_id)
        origin = headers.get(b"origin", b"").decode("ascii", "replace")
        if (origin and origin not in self.origins) or (
            scope["method"] == "POST"
            and (origin not in self.origins or headers.get(b"x-eaag-csrf") != b"1")
        ):
            return await self.error(send, 403, "origin_denied", request_id)
        if headers.get(b"sec-fetch-site") == b"cross-site":
            return await self.error(send, 403, "origin_denied", request_id)
        # No missing-Origin fallback through Referer or forwarded headers.
        maximum = 4096 if path == LOGIN else 0
        if path == LOGIN and headers.get(b"content-type") not in (
            b"application/json", b"application/json; charset=utf-8",
        ):
            return await self.error(send, 415, "unsupported_content_type", request_id)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > maximum:
                return await self.error(send, 413, "request_too_large", request_id)
            body.extend(chunk)
            if not message.get("more_body", False):
                break
        if not await self.runtime.ready():
            return await self.error(send, 503, "identity_unavailable", request_id)
        cookies = SimpleCookie()
        try:
            raw_cookie = headers.get(b"cookie", b"").decode("ascii")
            if sum(part.strip().split("=", 1)[0] == COOKIE for part in raw_cookie.split(";")) > 1:
                raise ValueError("Ambiguous cookie")
            cookies.load(raw_cookie)
            session = SecretText(cookies[COOKIE].value if COOKIE in cookies else "")
        except (ValueError, UnicodeError):
            return await self.error(send, 401, "unauthenticated", request_id)
        try:
            if path == LOGIN:
                try:
                    value = json.loads(body.decode("utf-8"), object_pairs_hook=pairs)
                    if (
                        type(value) is not dict or set(value) != {"principalId", "password"}
                        or type(value["principalId"]) is not str
                        or not 1 <= len(value["principalId"]) <= 128
                        or type(value["password"]) is not str
                        or not 1 <= len(value["password"].encode("utf-8")) <= 1024
                    ):
                        raise ValueError("Invalid input")
                except (ValueError, UnicodeError):
                    return await self.error(send, 400, "invalid_request", request_id)
                # Thread cancellation cannot roll back a submitted operation. Bound the
                # hash worker with the existing Argon2 slots; no cookie is sent on timeout.
                issued = await asyncio.to_thread(
                    self.service.login, value["principalId"], SecretText(value["password"]),
                    trusted_origin="numeric-loopback",
                )
                value.clear()
                # Revoke any previously held valid session: session fixation/rotation.
                if session.value:
                    try:
                        await asyncio.to_thread(self.service.logout, session)
                    except AuthorizationDenied:
                        pass
                data = await asyncio.to_thread(self.current, issued.token)
                return await self.response(
                    send, 200, data, request_id,
                    f"{COOKIE}={issued.token.value}; HttpOnly; SameSite=Strict; "
                    f"Path={self.cookie_path}; Max-Age=3600",
                )
            if path == ME:
                data = await asyncio.to_thread(self.current, session)
                return await self.response(send, 200, data, request_id)
            await asyncio.to_thread(self.service.logout, session)
            return await self.response(
                send, 200, {"loggedOut": True}, request_id,
                f"{COOKIE}=; HttpOnly; SameSite=Strict; Path={self.cookie_path}; Max-Age=0",
            )
        except AuthorizationDenied:
            # Denied attempts are non-disclosing; no account existence/throttle oracle.
            with self.store.begin() as tx:
                if self.participant.stage(tx, "identity.http.denial", "denied", None) is not True:
                    return await self.error(send, 503, "identity_unavailable", request_id)
                tx.commit_isolated()
            return await self.error(send, 401, "authentication_failed", request_id)
        except (DependencyUnavailable, InvalidValue):
            return await self.error(send, 503, "identity_unavailable", request_id)

    def current(self, token):
        return principal_to_contract(self.service.current_account(token, self.policy))


def create_identity_app(
    config, *, clock=None, persistence_profile="memory", postgresql_target=None,
    postgresql_credentials=None, http_type=IdentityHTTP,
):
    selected = require_profile(config.mode.value, persistence_profile, postgresql_target)
    if config.host != "127.0.0.1":
        raise ValueError("Controlled browser identity requires numeric loopback")
    store = None
    if selected is PersistenceProfile.POSTGRESQL:
        if postgresql_credentials is None:
            raise DependencyUnavailable("Explicit dedicated PostgreSQL credentials required")
        from eaag_persistence.fp004_configuration import acquire_store

        store = acquire_store(postgresql_target.port, postgresql_credentials)
    elif postgresql_credentials is not None:
        raise InvalidValue("Memory profile does not accept PostgreSQL credentials")
    try:
        service, store, participant = compose(mode=config.mode.value, clock=clock, store=store)
    except Exception:
        if store is not None:
            store.close()
        raise

    @asynccontextmanager
    async def identity_dependency():
        try:
            async def ready():
                return host.policy is not None and await asyncio.to_thread(store.runtime_ready)
            yield ready
        finally:
            service.close()

    runtime = ApplicationRuntime(config, dependencies=(identity_dependency,))
    if not issubclass(http_type, IdentityHTTP):
        raise ValueError("Explicit controlled HTTP composition required")
    host = http_type(runtime, service, store, participant)
    return host


def main():
    parser = argparse.ArgumentParser(description="ORACLE NEXUS FP-004 controlled identity host")
    parser.add_argument("--mode", required=True, choices=["controlled-development"])
    parser.add_argument("--bootstrap", action="store_true")
    parser.add_argument("--persistence-profile", required=True, choices=["memory", "postgresql"])
    parser.add_argument("--postgresql-port", type=int)
    parser.add_argument("--postgresql-credentials")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        target = (
            PostgreSQLTarget(args.postgresql_port) if args.postgresql_port is not None else None
        )
        app = create_identity_app(
            RuntimeConfig(ExecutionMode(args.mode), port=args.port),
            persistence_profile=args.persistence_profile, postgresql_target=target,
            postgresql_credentials=args.postgresql_credentials,
        )
    except (AuthorizationDenied, DependencyUnavailable, InvalidValue) as error:
        parser.error(str(error))
    if args.bootstrap:
        if not sys.stdin.isatty():
            parser.error("Bootstrap requires an interactive local operator terminal")
        principal_id = input("Synthetic PrincipalId (not email): ")
        name = input("Synthetic display name: ")
        password = getpass.getpass("Password (15+ characters): ")
        confirmation = getpass.getpass("Confirm password: ")
        if password != confirmation:
            parser.error("Passwords do not match")
        try:
            with operator_channel():
                proof = app.service.arm("bootstrap")
                app.service.bootstrap(proof, principal_id, ResourceName(name), SecretText(password))
        except Exception:
            parser.error("Bootstrap denied; no secret details are emitted")
        finally:
            password = confirmation = ""
        print("Controlled identity initialized. No credentials printed; state is process-local.")
    import uvicorn

    uvicorn.run(
        app, host="127.0.0.1", port=app.runtime.config.port, loop="asyncio", http="h11", ws="none",
        lifespan="on", workers=1, proxy_headers=False, server_header=False,
        access_log=False, limit_concurrency=32, timeout_keep_alive=5,
        timeout_graceful_shutdown=10, h11_max_incomplete_event_size=16384,
    )


if __name__ == "__main__":
    main()
