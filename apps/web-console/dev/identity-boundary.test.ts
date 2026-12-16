// @vitest-environment node
import type { IncomingMessage, ServerResponse } from "node:http";
import { describe, expect, it, vi } from "vitest";
import { developmentBoundary } from "./health-boundary";

function request(path: string, method: string, extra = {}) {
  const response = { writeHead: vi.fn(), end: vi.fn() };
  const next = vi.fn();
  developmentBoundary(5173, true, true)({
    url: path, method, headers: { host: "127.0.0.1:5173", ...extra }, rawHeaders: ["Host", "127.0.0.1:5173"],
  } as IncomingMessage, response as unknown as ServerResponse, next);
  return { response, next };
}
describe("FP004 explicit proxy additions", () => {
  it("reports the exact login method on rejection", () => {
    expect(request("/api/v1/auth/login", "GET").response.writeHead).toHaveBeenCalledWith(405, expect.objectContaining({ Allow: "POST" }));
  });
  it.each([["login", "POST"], ["me", "GET"], ["logout", "POST"]])("allows exact %s and required method", (name, method) => {
    expect(request(`/api/v1/auth/${name}`, method).next).toHaveBeenCalledOnce();
  });
  it.each(["/api/v1/auth/users", "/api/v1/auth/me?principalId=foreign", "/api/v1/auth/%6de"])("denies path/selector %s", (path) => {
    expect(request(path, "GET").response.writeHead).toHaveBeenCalledWith(404, expect.anything());
  });
  it.each(["authorization", "x-role", "x-principal-id", "x-organization-id", "x-forwarded-host"])("denies spoofed %s", (header) => {
    expect(request("/api/v1/auth/me", "GET", { [header]: "spoofed" }).response.writeHead).toHaveBeenCalledWith(403, expect.anything());
  });
});
