/** P01 uses the existing same-origin/CSRF transport; no bearer or secret storage. */
import { ManagementFailure, managementRequest, tenantScope, type TenantScope } from "../organizations/api";

export { ManagementFailure };
export type Scope = TenantScope;
export type User = {
  principalId: string; displayName: string; identityStatus: "active" | "disabled";
  version: number; membershipStatus: "active" | "suspended" | "revoked" | null;
  membershipVersion: number | null;
  preferences?: { locale: "en" | "fa"; timezone: string };
};
export type Page = { scope: Scope; items: User[]; total: number; offset: number; limit: number };
export type Receipt = {
  operationId: string; action: string; scope: Scope; principalId: string;
  version: number; outcome: "committed";
};
export type Membership = { scope: Scope; status: "active" | "suspended" | "revoked"; version: number; effectiveEligible?: boolean };
export type Session = { sessionId: string; issuedAt: string; expiresAt: string; idleExpiresAt: string; revoked: boolean; version: number; live: boolean };
export type Activity = { auditEventId: string; occurredAt: string; action: string; outcome: string; scope: Scope };
const id = /^[a-z][a-z0-9._-]{0,127}$/;
const record = (value: unknown): Record<string, unknown> => {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new ManagementFailure("invalid");
  return value as Record<string, unknown>;
};
const version = (value: unknown): value is number => Number.isSafeInteger(value) && Number(value) > 0;
const principalId = (value: unknown): value is string => typeof value === "string" && id.test(value);
export function user(value: unknown): User {
  const row = record(value);
  if (Object.keys(row).some(key => !["principalId", "displayName", "identityStatus", "version", "membershipStatus", "membershipVersion", "scope", "preferences"].includes(key))
    || !principalId(row.principalId) || typeof row.displayName !== "string" || !row.displayName || row.displayName.length > 512
    || !["active", "disabled"].includes(String(row.identityStatus)) || !version(row.version)
    || ![null, "active", "suspended", "revoked"].includes(row.membershipStatus as null)
    || (row.membershipStatus === null ? row.membershipVersion !== null : !version(row.membershipVersion))) {
    throw new ManagementFailure("invalid");
  }
  if (row.scope !== undefined) tenantScope(row.scope);
  if (row.preferences !== undefined) {
    const prefs = record(row.preferences);
    if (Object.keys(prefs).sort().join(",") !== "locale,timezone" || !["en", "fa"].includes(String(prefs.locale))
      || typeof prefs.timezone !== "string" || !prefs.timezone || prefs.timezone.length > 512) throw new ManagementFailure("invalid");
  }
  return row as unknown as User;
}
export function page(value: unknown): Page {
  const row = record(value);
  const scope = tenantScope(row.scope);
  if (Object.keys(row).sort().join(",") !== "items,limit,offset,scope,total"
    || scope.type === "workspace" || !Array.isArray(row.items) || !Number.isSafeInteger(row.total) || Number(row.total) < 0
    || !Number.isSafeInteger(row.offset) || Number(row.offset) < 0 || !version(row.limit) || Number(row.limit) > 25) throw new ManagementFailure("invalid");
  const items = row.items.map(user);
  if (items.length !== Math.min(Number(row.limit), Math.max(0, Number(row.total) - Number(row.offset)))
    || new Set(items.map(item => item.principalId)).size !== items.length
    || items.some(item => (item.membershipStatus !== null) !== (scope.type === "organization"))) throw new ManagementFailure("invalid");
  return { scope, items, total: Number(row.total), offset: Number(row.offset), limit: Number(row.limit) };
}
export function receipt(value: unknown): Receipt {
  const row = record(value);
  if (Object.keys(row).sort().join(",") !== "action,operationId,outcome,principalId,scope,version"
    || !principalId(row.operationId) || !principalId(row.principalId) || typeof row.action !== "string"
    || row.outcome !== "committed" || !version(row.version)) throw new ManagementFailure("invalid");
  return { ...row, scope: tenantScope(row.scope) } as Receipt;
}
export function memberships(value: unknown): Membership[] {
  const row = record(value);
  if (!Array.isArray(row.items)) throw new ManagementFailure("invalid");
  return row.items.map(value => {
    const item = record(value);
    if (Object.keys(item).some(key => !["scope", "status", "version", "effectiveEligible"].includes(key))
      || !["active", "suspended", "revoked"].includes(String(item.status)) || !version(item.version)
      || (item.effectiveEligible !== undefined && typeof item.effectiveEligible !== "boolean")) throw new ManagementFailure("invalid");
    return { ...item, scope: tenantScope(item.scope) } as Membership;
  });
}
export function sessions(value: unknown): Session[] {
  const row = record(value);
  if (!Array.isArray(row.items)) throw new ManagementFailure("invalid");
  return row.items.map(value => {
    const item = record(value);
    if (Object.keys(item).sort().join(",") !== "expiresAt,idleExpiresAt,issuedAt,live,revoked,sessionId,version"
      || !principalId(item.sessionId) || !version(item.version) || typeof item.revoked !== "boolean" || typeof item.live !== "boolean"
      || ["issuedAt", "expiresAt", "idleExpiresAt"].some(key => typeof item[key] !== "string" || !Number.isFinite(Date.parse(item[key] as string)))) {
      throw new ManagementFailure("invalid");
    }
    return item as unknown as Session;
  });
}
export function activity(value: unknown): Activity[] {
  const row = record(value);
  if (Object.keys(row).join(",") !== "items" || !Array.isArray(row.items) || row.items.length > 25) throw new ManagementFailure("invalid");
  return row.items.map(value => {
    const item = record(value);
    if (Object.keys(item).sort().join(",") !== "action,auditEventId,occurredAt,outcome,scope"
      || !principalId(item.auditEventId) || typeof item.action !== "string"
      || !["succeeded", "denied", "failed", "cancelled"].includes(String(item.outcome))
      || typeof item.occurredAt !== "string" || !Number.isFinite(Date.parse(item.occurredAt))) throw new ManagementFailure("invalid");
    return { ...item, scope: tenantScope(item.scope) } as Activity;
  });
}
export function queryScope(scope: Scope) {
  const params = new URLSearchParams();
  if (scope.organizationId) params.set("organizationId", scope.organizationId);
  if (scope.workspaceId) params.set("workspaceId", scope.workspaceId);
  return params;
}
export const request = managementRequest;
