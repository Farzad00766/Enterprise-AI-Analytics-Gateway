import { describe, expect, it } from "vitest";
import { activity, page, receipt, sessions, user } from "./api";

const summary = {
  principalId: "person-a", displayName: "Person", identityStatus: "disabled", version: 3,
  membershipStatus: "active", membershipVersion: 2,
};
describe("P01 safe projections", () => {
  it("accepts supported regional metadata and rejects sensitive activity fields", () => {
    expect(user({ ...summary, preferences: { locale: "fa", timezone: "Asia/Tehran" } }).preferences?.locale).toBe("fa");
    const row = { auditEventId: "audit-a", occurredAt: "2026-12-22T00:00:00Z",
      action: "identity.update", outcome: "succeeded", scope: { type: "platform" } };
    expect(activity({ items: [row] })).toHaveLength(1);
    expect(() => activity({ items: [{ ...row, rawMetadata: {} }] })).toThrow();
  });
  it("preserves independent identity and membership lifecycle", () => {
    expect(user(summary).identityStatus).toBe("disabled");
    expect(user(summary).membershipStatus).toBe("active");
  });
  it("rejects unknown summary fields and incomplete membership versions", () => {
    expect(() => user({ ...summary, verifier: "not-a-verifier" })).toThrow();
    expect(() => user({ ...summary, membershipVersion: null })).toThrow();
  });
  it("rejects inconsistent counts, duplicates and membership scope", () => {
    const data = { scope: { type: "organization", organizationId: "org-a" }, items: [summary], total: 1, offset: 0, limit: 25 };
    expect(page(data).total).toBe(1);
    expect(() => page({ ...data, total: 2 })).toThrow();
    expect(() => page({ ...data, scope: { type: "platform" } })).toThrow();
  });
  it("accepts minimal committed receipts, not credential-bearing responses", () => {
    const value = { operationId: "op-a", action: "identity.create", scope: { type: "platform" },
      principalId: "person-a", version: 1, outcome: "committed" };
    expect(receipt(value).outcome).toBe("committed");
    expect(() => receipt({ ...value, password: "not-a-password" })).toThrow();
    expect(() => receipt({ ...value, fingerprint: "not-a-fingerprint" })).toThrow();
  });
  it("rejects credential or digest fields in session metadata", () => {
    const session = { sessionId: "session-a", issuedAt: "2026-12-22T00:00:00Z",
      expiresAt: "2026-12-22T01:00:00Z", idleExpiresAt: "2026-12-22T00:30:00Z",
      revoked: false, version: 1, live: true };
    expect(sessions({ items: [session] })).toHaveLength(1);
    expect(() => sessions({ items: [{ ...session, digest: "not-a-digest" }] })).toThrow();
  });
});
