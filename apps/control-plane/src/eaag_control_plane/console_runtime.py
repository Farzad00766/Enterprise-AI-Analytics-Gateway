"""Same-origin, loopback-only serving of an explicitly built product console.

No development proxy, forwarding headers, extra origin, or public binding.
Studio, arbitrary filesystem paths and non-product assets are not served.
"""

import asyncio
import re
from pathlib import Path

from eaag_domain.errors import InvalidValue

_SPA = re.compile(
    r"^/(?:login|overview|system-health|organizations"
    r"(?:/[a-z][a-z0-9._-]{0,127}(?:/workspaces"
    r"(?:/[a-z][a-z0-9._-]{0,127})?)?)?"
    r"|users(?:/[a-z][a-z0-9._-]{0,127})?|data-sources|data-catalog|datasets|semantic-models|knowledge-sources"
    r"|query-workbench|access-flow-designer|data-access-tools|ai-consumers"
    r"|exposure-profiles|mcp-rest-endpoints|access-policies|data-classification"
    r"|data-protection|secrets-credentials|audit-logs|request-history|monitoring"
    r"|settings|connections|catalog|workbench|modeler|registry|publication"
    r"|governance)?$"
)
_ASSET = re.compile(
    r"^/assets/[A-Za-z0-9_-]+\.(?:js|css|woff|woff2|svg|png|jpe?g|webp|ico)$"
)
_NOTICE = re.compile(r"^/third-party-notices/[a-z0-9-]+\.txt$")
_ORGANIZATION_DETAIL = re.compile(r"^/organizations/[a-z][a-z0-9._-]{0,127}$")
_ORGANIZATION_TAB = re.compile(rb"tab=(?:overview|workspaces|settings|lifecycle)")
_IAM_DETAIL = re.compile(r"^/users(?:/[a-z][a-z0-9._-]{0,127})?$")
_IAM_SCOPE = re.compile(rb"organizationId=[a-z][a-z0-9._-]{0,127}")
_TYPES = {
    ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8", ".woff": "font/woff",
    ".woff2": "font/woff2", ".svg": "image/svg+xml",
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".webp": "image/webp", ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
}


class ProductConsole:
    """Wrap the existing ASGI application without replacing its API enforcement."""

    def __init__(self, app, directory):
        # Preserve the lexical path for ancestor/link checks before resolve.
        self.directory = Path(directory).absolute()
        self._safe(self.directory)
        if not self.directory.is_dir() or not (self.directory / "index.html").is_file():
            raise InvalidValue("Explicit built product console required")
        self.app = app

    @staticmethod
    def _safe(path):
        for item in (path, *path.parents):
            if item.is_symlink() or item.is_junction():
                raise InvalidValue("Console links are forbidden")

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope.get("path", "")
        # API-like paths always stay with the protected API, including malformed
        # aliases. They must never fall back to index.html.
        if path.lower().startswith("/api") or "\\" in path or "%" in path:
            return await self.app(scope, receive, send)
        if scope.get("raw_path") != path.encode("ascii", "replace"):
            return await self._response(send, 404, b"Not found.")
        headers = scope.get("headers", ())
        if (
            [v for k, v in headers if k.lower() == b"host"] != [
                f"127.0.0.1:{self.app.runtime.config.port}".encode()
            ]
            or scope.get("client", (None,))[0] != "127.0.0.1"
            or any(k.lower() in {b"forwarded", b"authorization"} or
                   k.lower().startswith(b"x-forwarded-") for k, _ in headers)
        ):
            return await self._response(send, 403, b"Forbidden.")
        if scope.get("method") not in {"GET", "HEAD"}:
            return await self._response(send, 405, b"Method not allowed.")
        # Product navigation stores its detail tab in the URL. Permit only this
        # closed presentation contract; never turn arbitrary query-bearing API,
        # asset or unknown routes into an index.html success.
        query = scope.get("query_string", b"")
        if query and not (
            _ORGANIZATION_DETAIL.fullmatch(path) and _ORGANIZATION_TAB.fullmatch(query)
            or _IAM_DETAIL.fullmatch(path) and _IAM_SCOPE.fullmatch(query)
        ):
            return await self._response(send, 404, b"Not found.")
        if _SPA.fullmatch(path):
            relative = "index.html"
        elif _ASSET.fullmatch(path) or _NOTICE.fullmatch(path):
            relative = path[1:]
        else:
            return await self._response(send, 404, b"Not found.")
        candidate = self.directory / relative
        try:
            self._safe(candidate)
            if not candidate.is_file() or candidate.stat().st_size > 8 * 1024 * 1024:
                return await self._response(send, 404, b"Not found.")
            data = await asyncio.to_thread(candidate.read_bytes)
            if len(data) > 8 * 1024 * 1024:
                return await self._response(send, 404, b"Not found.")
        except (OSError, InvalidValue):
            return await self._response(send, 404, b"Not found.")
        return await self._response(
            send, 200, data, _TYPES[candidate.suffix], scope["method"] == "HEAD",
        )

    @staticmethod
    async def _response(send, status, data, content_type="text/plain; charset=utf-8", head=False):
        await send({
            "type": "http.response.start", "status": status, "headers": [
                (b"content-type", content_type.encode()), (b"cache-control", b"no-store"),
                (b"content-length", str(len(data)).encode()),
                (b"x-content-type-options", b"nosniff"),
                (b"referrer-policy", b"no-referrer"),
                (b"content-security-policy", (
                    "default-src 'self'; connect-src 'self'; script-src 'self'; "
                    "style-src 'self' 'unsafe-inline'; font-src 'self'; "
                    "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
                ).encode()),
            ],
        })
        await send({"type": "http.response.body", "body": b"" if head else data})
