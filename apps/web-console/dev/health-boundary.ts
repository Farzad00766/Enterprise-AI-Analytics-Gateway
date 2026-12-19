import type { IncomingMessage, ServerResponse } from "node:http";
import { managementMethod } from "./management-boundary";

export const healthPaths = new Set(["/api/v1/health/live", "/api/v1/health/ready"]);
export const identityMethods = new Map([
  ["/api/v1/auth/login", "POST"], ["/api/v1/auth/me", "GET"], ["/api/v1/auth/logout", "POST"],
]);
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

export function deny(response: ServerResponse, status: number, code: string, allow = "GET"): void {
  response.writeHead(status, { "Content-Type": "application/json", "Cache-Control": "no-store", ...(status === 405 ? { Allow: allow } : {}) });
  response.end(JSON.stringify({ error: { code, message: "Development request denied." } }));
}

/** Transport allowlist only; never an authorization substitute for protected APIs. */
export function developmentBoundary(port: number, allowAPI: boolean, allowStudio: boolean, allowManagement = false) {
  return (request: IncomingMessage, response: ServerResponse, next: () => void): void => {
    const hosts = request.rawHeaders.filter((_value, index) => index % 2 === 0 && request.rawHeaders[index].toLowerCase() === "host");
    if (hosts.length !== 1 || request.headers.host !== `127.0.0.1:${port}`) return deny(response, 403, "host_denied");
    const raw = request.url ?? "";
    if (!allowStudio && (/^\/__dev(?:\/|$)/.test(raw) || /^\/design-system(?:[/?]|$)/.test(raw))) return deny(response, 404, "studio_disabled");
    if (!isAPIRequest(raw)) return next();
    if (allowAPI && allowManagement && managementMethod(raw, request.method)) {
      if (Object.keys(request.headers).some((name) =>
        ["authorization", "forwarded", "x-principal-id", "x-identity", "x-role", "x-organization-id", "x-workspace-id"].includes(name) || name.startsWith("x-forwarded-")
      )) return deny(response, 403, "proxy_authority_denied");
      return next();
    }
    const identityMethod = identityMethods.get(raw);
    if (!allowAPI || (!healthPaths.has(raw) && !identityMethod)) return deny(response, 404, "proxy_path_denied");
    if (request.method !== (identityMethod ?? "GET")) return deny(response, 405, "proxy_method_denied", identityMethod ?? "GET");
    if (identityMethod && Object.keys(request.headers).some((name) =>
      ["authorization", "forwarded", "x-principal-id", "x-identity", "x-role", "x-organization-id", "x-workspace-id"].includes(name) || name.startsWith("x-forwarded-")
    )) return deny(response, 403, "proxy_authority_denied");
    next();
  };
}
