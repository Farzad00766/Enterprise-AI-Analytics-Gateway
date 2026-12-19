import { describe, expect, it } from "vitest";
import { managementMethod } from "./management-boundary";

describe("ACC-01 closed management transport; not authorization", () => {
  it("allows only reviewed management paths/methods and query shapes", () => {
    for (const [path, method] of [
      ["/api/v1/organizations?search=%D8%B3&offset=0&limit=25", "GET"],
      ["/api/v1/organizations", "POST"],
      ["/api/v1/organizations/org-a/workspaces", "POST"],
      ["/api/v1/workspaces/ws-a", "PATCH"],
      ["/api/v1/workspaces/ws-a/suspend", "POST"],
      ["/api/v1/management/actions?organizationId=org-a&workspaceId=ws-a", "GET"],
      ["/api/v1/contexts", "GET"],
    ]) expect(managementMethod(path, method)).toBe(true);
  });
  it("denies arbitrary, encoded, duplicate, privilege and unsupported method dispatch", () => {
    for (const [path, method] of [
      ["/api/v1/organizations", "DELETE"],
      ["/api/v1/organizations?role=admin", "GET"],
      ["/api/v1/organizations?offset=0&offset=1", "GET"],
      ["/api/v1/workspaces/ws-a?search=x", "GET"],
      ["/api/v1/organizations/org-a/suspend", "GET"],
      ["/api/v1/organizations/../users", "PATCH"],
      ["/api/v1/organizations/%6frg", "GET"],
      ["/api/v1/organizations/org/workspaces/foreign", "PATCH"],
      ["/api/v1/management/actions", "POST"],
      ["/api/v1/users", "POST"],
      ["/api/v1/contexts?organizationId=org-a", "GET"],
    ]) expect(managementMethod(path, method)).toBe(false);
  });
});
