import { beforeEach, describe, expect, it } from "vitest";
import { loadRecovery, saveRecovery } from "./recovery";

describe("P01 non-secret recovery routing", () => {
  beforeEach(() => sessionStorage.clear());
  it("survives remount/reload under the same actor without mutation payloads", () => {
    const marker = { operationId: "op-a", action: "identity.create", scope: { type: "platform" as const } };
    expect(saveRecovery("actor-a", marker)).toBe(true);
    expect(loadRecovery("actor-a")).toEqual(marker);
    expect(loadRecovery("actor-b")).toBeNull();
    expect(Object.keys(JSON.parse(sessionStorage.getItem("eaag.iam.pending.actor-a")!)).sort()).toEqual(["action", "operationId", "scope"]);
  });
  it("rejects payload, subject and credential-bearing persisted objects", () => {
    sessionStorage.setItem("eaag.iam.pending.actor-a", JSON.stringify({
      operationId: "op-a", action: "identity.create", scope: { type: "platform" },
      principalId: "person-a", password: "not-a-password",
    }));
    expect(loadRecovery("actor-a")).toBeNull();
  });
  it("removes a confirmed receipt marker, not a missing or ambiguous outcome", () => {
    saveRecovery("actor-a", { operationId: "op-a", action: "membership.add",
      scope: { type: "organization", organizationId: "org-a" } });
    expect(saveRecovery("actor-a", null)).toBe(true);
    expect(loadRecovery("actor-a")).toBeNull();
  });
});
