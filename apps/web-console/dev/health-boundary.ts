import type { IncomingMessage, ServerResponse } from "node:http";

export const healthPaths = new Set(["/api/v1/health/live", "/api/v1/health/ready"]);
export const proxyFailureBody = JSON.stringify({ error: { code: "backend_unavailable", message: "Backend unavailable." } });

export function isAPIRequest(raw: string): boolean {
  let decoded = raw.split("?", 1)[0];
  for (let count = 0; count < 4; count++) {
    try {
      const next = decodeURIComponent(decoded);
      if (next === decoded) break;
      decoded = next;
    } catch { break; }
  }
  if (/^\/+api(?:\/|$|%|\\)/i.test(decoded)) return true;
  try { decoded = new URL(decoded.replaceAll("\\", "/"), "http://127.0.0.1").pathname; } catch { /* Deny raw API prefix below. */ }
  return /^\/+api(?:\/|$|%|\\)/i.test(decoded) || /^\/api/i.test(raw);
}

export function deny(response: ServerResponse, status: number, code: string): void {
  response.writeHead(status, { "Content-Type": "application/json", "Cache-Control": "no-store", ...(status === 405 ? { Allow: "GET" } : {}) });
  response.end(JSON.stringify({ error: { code, message: "Development request denied." } }));
}

/** Transport allowlist only; never an authorization substitute for protected APIs. */
export function developmentBoundary(port: number, allowAPI: boolean, allowStudio: boolean) {
  return (request: IncomingMessage, response: ServerResponse, next: () => void): void => {
    const hosts = request.rawHeaders.filter((_value, index) => index % 2 === 0 && request.rawHeaders[index].toLowerCase() === "host");
    if (hosts.length !== 1 || request.headers.host !== `127.0.0.1:${port}`) return deny(response, 403, "host_denied");
    const raw = request.url ?? "";
    if (!allowStudio && (/^\/__dev(?:\/|$)/.test(raw) || /^\/design-system(?:[/?]|$)/.test(raw))) return deny(response, 404, "studio_disabled");
    if (!isAPIRequest(raw)) return next();
    if (!allowAPI || !healthPaths.has(raw)) return deny(response, 404, "proxy_path_denied");
    if (request.method !== "GET") return deny(response, 405, "proxy_method_denied");
    next();
  };
}
