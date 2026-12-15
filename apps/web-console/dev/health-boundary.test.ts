// @vitest-environment node
import { describe, expect, it, vi } from "vitest";
import type { IncomingMessage, ServerResponse } from "node:http";
import { developmentBoundary, isAPIRequest } from "./health-boundary";

function probe(url: string, method = "GET", host = "127.0.0.1:5173") {
  const response = { writeHead: vi.fn(), end: vi.fn() };
  const next = vi.fn();
  developmentBoundary(5173, true, true)({
    url, method, headers: { host }, rawHeaders: ["Host", host],
  } as IncomingMessage, response as unknown as ServerResponse, next);
  return { response, next };
}
describe("restricted development proxy", () => {
  it.each(["/api/v1/health/live", "/api/v1/health/ready"])("allows only exact numeric-loopback GET %s", (path) => {
    expect(probe(path).next).toHaveBeenCalledOnce();
  });
  it.each(["/api/v1/users", "/api/v1/health/live?target=x", "/api//v1/health/live", "/api/v1/health/%6cive",
    "/api/v1/health/live/..", "/api/../api/v1/health/live", "/%61pi/v1/health/live", "/%2561pi/v1/health/live",
    "//api/v1/health/live", "/api\\v1\\health\\live"])("rejects unauthorized or normalized path %s", (path) => {
    const result = probe(path); expect(result.next).not.toHaveBeenCalled(); expect(result.response.writeHead).toHaveBeenCalledWith(404, expect.anything());
  });
  it.each(["POST", "PUT", "DELETE", "OPTIONS", "HEAD"])("rejects method %s", (method) => {
    expect(probe("/api/v1/health/live", method).response.writeHead).toHaveBeenCalledWith(405, expect.objectContaining({ Allow: "GET" }));
  });
  it.each(["localhost:5173", "evil.example:5173", "127.0.0.1:8888"])("rejects Host %s", (host) => {
    expect(probe("/api/v1/health/live", "GET", host).response.writeHead).toHaveBeenCalledWith(403, expect.anything());
  });
  it("recognizes encoded API forms without treating all product routes as proxy routes", () => {
    expect(isAPIRequest("/%61pi/v1/health/live")).toBe(true);
    expect(isAPIRequest("/system-health")).toBe(false);
  });
});
