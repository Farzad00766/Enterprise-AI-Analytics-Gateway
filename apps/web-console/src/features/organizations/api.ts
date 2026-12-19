/** Closed same-origin FP005 client. No bearer storage, synthetic fallback or authority headers. */
export type OrganizationSettings = {
  businessTimezone: string; locale: string;
  retentionPolicyRef: string | null; localityPolicyRef: string | null;
};
export type WorkspaceSettingsView = {
  businessTimezone: string | null;
  policyRefs: { resourceId: string; revision: string }[];
};
export type ManagedResource = {
  organizationId: string; workspaceId?: string; name: string;
  status: "active" | "suspended" | "archived"; version: number;
  createdAt: string; updatedAt: string;
  settings: OrganizationSettings | WorkspaceSettingsView;
};
export type TenantScope = { type: "platform" | "organization" | "workspace"; organizationId?: string; workspaceId?: string };
const managementActions = [
  "organization.create", "organization.update", "organization.suspend",
  "organization.reactivate", "workspace.create", "workspace.update",
  "workspace.suspend", "workspace.reactivate",
] as const;
export type ManagementAction = typeof managementActions[number];
export function availableActions(value: unknown): ManagementAction[] {
  if (!value || typeof value !== "object" || Object.keys(value).length !== 1
    || !("actions" in value) || !Array.isArray(value.actions)
    || value.actions.some(action => !managementActions.includes(action))
    || new Set(value.actions).size !== value.actions.length) throw new ManagementFailure("invalid");
  return value.actions as ManagementAction[];
}
export class ManagementFailure extends Error {
  constructor(public kind: "expired" | "forbidden" | "conflict" | "invalid" | "unavailable") { super(kind); }
}
const identifier = /^[a-z][a-z0-9._-]{0,127}$/;
export function resource(value: unknown): ManagedResource {
  if (!value || typeof value !== "object") throw new ManagementFailure("invalid");
  const row = value as Record<string, unknown>;
  if (Object.keys(row).some(key => !["organizationId", "workspaceId", "name", "status", "version", "createdAt", "updatedAt", "settings"].includes(key))
    || typeof row.organizationId !== "string" || !identifier.test(row.organizationId)
    || (row.workspaceId !== undefined && (typeof row.workspaceId !== "string" || !identifier.test(row.workspaceId)))
    || typeof row.name !== "string" || !row.name || row.name.length > 512
    || !["active", "suspended", "archived"].includes(String(row.status))
    || !Number.isSafeInteger(row.version) || Number(row.version) < 1
    || typeof row.createdAt !== "string" || !Number.isFinite(Date.parse(row.createdAt))
    || typeof row.updatedAt !== "string" || !Number.isFinite(Date.parse(row.updatedAt))
    || !settings(row.settings, row.workspaceId !== undefined))
    throw new ManagementFailure("invalid");
  return row as ManagedResource;
}
function settings(value: unknown, workspace: boolean): boolean {
  if (!value || typeof value !== "object") return false;
  const row = value as Record<string, unknown>;
  if (workspace) {
    return Object.keys(row).every(key => ["businessTimezone", "policyRefs"].includes(key))
      && Object.keys(row).length === 2
      && (row.businessTimezone === null || (typeof row.businessTimezone === "string" && !!row.businessTimezone))
      && Array.isArray(row.policyRefs) && row.policyRefs.length <= 256
      && row.policyRefs.every(ref => ref && typeof ref === "object"
        && Object.keys(ref).length === 2
        && typeof (ref as Record<string, unknown>).resourceId === "string"
        && identifier.test(String((ref as Record<string, unknown>).resourceId))
        && typeof (ref as Record<string, unknown>).revision === "string"
        && identifier.test(String((ref as Record<string, unknown>).revision)));
  }
  return Object.keys(row).length === 4
    && ["businessTimezone", "locale", "retentionPolicyRef", "localityPolicyRef"].every(key => key in row)
    && typeof row.businessTimezone === "string" && !!row.businessTimezone
    && typeof row.locale === "string" && !!row.locale && row.locale.length <= 512
    && (row.retentionPolicyRef === null || (typeof row.retentionPolicyRef === "string" && identifier.test(row.retentionPolicyRef)))
    && (row.localityPolicyRef === null || (typeof row.localityPolicyRef === "string" && identifier.test(row.localityPolicyRef)));
}
export function tenantScope(value: unknown): TenantScope {
  if (!value || typeof value !== "object") throw new ManagementFailure("invalid");
  const row = value as Record<string, unknown>;
  if (Object.keys(row).some(key => !["type", "organizationId", "workspaceId"].includes(key))
    || !["platform", "organization", "workspace"].includes(String(row.type))
    || (row.type === "platform" && (row.organizationId !== undefined || row.workspaceId !== undefined))
    || (row.type !== "platform" && (typeof row.organizationId !== "string" || !identifier.test(row.organizationId)))
    || (row.type === "workspace" && (typeof row.workspaceId !== "string" || !identifier.test(row.workspaceId)))
    || (row.type === "organization" && row.workspaceId !== undefined)) throw new ManagementFailure("invalid");
  return row as TenantScope;
}
export async function managementRequest(path: string, signal: AbortSignal, method = "GET", data?: object): Promise<unknown> {
  if (!/^\/api\/v1\/(?:organizations(?:\/[a-z0-9._/-]+)?|workspaces\/[a-z0-9._/-]+|contexts|management\/actions)$/.test(path.split("?")[0])) throw new ManagementFailure("invalid");
  const controller = new AbortController();
  const abort = () => controller.abort();
  signal.addEventListener("abort", abort, { once: true });
  if (signal.aborted) abort();
  const timer = setTimeout(abort, 6500);
  try {
    const response = await fetch(path, {
      method, signal: controller.signal, credentials: "same-origin", cache: "no-store",
      headers: method === "GET" ? {} : { "X-EAAG-CSRF": "1", "Content-Type": "application/json" },
      ...(data ? { body: JSON.stringify(data) } : {}),
    });
    if (!response.ok) throw new ManagementFailure(response.status === 401 ? "expired"
      : response.status === 403 || response.status === 404 ? "forbidden"
      : response.status === 409 ? "conflict" : response.status >= 500 ? "unavailable" : "invalid");
    try { return await response.json(); } catch { throw new ManagementFailure("invalid"); }
  } catch (error) {
    if (signal.aborted) throw new DOMException("Aborted", "AbortError");
    if (error instanceof ManagementFailure) throw error;
    throw new ManagementFailure("unavailable");
  } finally {
    clearTimeout(timer);
    signal.removeEventListener("abort", abort);
  }
}
