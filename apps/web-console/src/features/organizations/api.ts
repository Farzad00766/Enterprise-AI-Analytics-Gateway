/** Closed same-origin management client. No bearer storage, synthetic fallback or authority headers. */
export type OrganizationSettings = {
  businessTimezone: string; locale: string;
  retentionPolicyRef: string | null; localityPolicyRef: string | null;
};
export type WorkspaceSettingsView = {
  businessTimezone: string | null;
  policyRefs: { resourceId: string; revision: string }[];
};
export type WorkspacePathEntry = { workspaceId: string; name: string };
export type EffectiveStatus = "active" | "blocked";
export type ManagedResource = {
  organizationId: string; workspaceId?: string; parentId?: string | null; name: string;
  status: "active" | "suspended" | "archived"; version: number;
  createdAt: string; updatedAt: string;
  effectiveStatus?: EffectiveStatus;
  blockingReason?: string | null;
  path?: WorkspacePathEntry[];
  pathRestricted?: boolean;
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
  constructor(public kind: "expired" | "forbidden" | "conflict" | "invalid" | "unavailable", public httpStatus?: number) { super(kind); }
}
const identifier = /^[a-z][a-z0-9._-]{0,127}$/;
export type OrganizationCreationReceipt = {
  organization: { organizationId: string; name: string };
  defaultWorkspace: { organizationId: string; workspaceId: string };
};
export function organizationCreationReceipt(value: unknown): OrganizationCreationReceipt {
  if (!value || typeof value !== "object" || Object.keys(value).length !== 2
    || !("organization" in value) || !("defaultWorkspace" in value)) throw new ManagementFailure("invalid");
  const org = value.organization;
  const workspace = value.defaultWorkspace;
  if (!org || typeof org !== "object" || Object.keys(org).length !== 2
    || !("organizationId" in org) || typeof org.organizationId !== "string" || !identifier.test(org.organizationId)
    || !("name" in org) || typeof org.name !== "string" || !org.name || org.name.length > 512
    || !workspace || typeof workspace !== "object" || Object.keys(workspace).length !== 2
    || !("organizationId" in workspace) || workspace.organizationId !== org.organizationId
    || !("workspaceId" in workspace) || typeof workspace.workspaceId !== "string" || !identifier.test(workspace.workspaceId)) {
    throw new ManagementFailure("invalid");
  }
  return value as OrganizationCreationReceipt;
}
const blockingReasons = new Set([
  "organization_suspended", "workspace_suspended", "workspace_archived",
  "ancestor_suspended", "ancestor_archived", "hierarchy_invalid",
]);
const baseKeys = ["organizationId", "workspaceId", "parentId", "name", "status", "version",
  "createdAt", "updatedAt", "settings", "effectiveStatus", "blockingReason", "path", "pathRestricted"];
export function resource(value: unknown): ManagedResource {
  if (!value || typeof value !== "object") throw new ManagementFailure("invalid");
  const row = value as Record<string, unknown>;
  const isWorkspace = row.workspaceId !== undefined;
  if (Object.keys(row).some(key => !baseKeys.includes(key))
    || typeof row.organizationId !== "string" || !identifier.test(row.organizationId)
    || (row.workspaceId !== undefined && (typeof row.workspaceId !== "string" || !identifier.test(row.workspaceId)))
    || (row.parentId !== undefined && row.parentId !== null && (typeof row.parentId !== "string" || !identifier.test(row.parentId)))
    || typeof row.name !== "string" || !row.name || row.name.length > 512
    || !["active", "suspended", "archived"].includes(String(row.status))
    || !Number.isSafeInteger(row.version) || Number(row.version) < 1
    || typeof row.createdAt !== "string" || !Number.isFinite(Date.parse(row.createdAt))
    || typeof row.updatedAt !== "string" || !Number.isFinite(Date.parse(row.updatedAt))
    || !settings(row.settings, isWorkspace)
    || !effectiveFields(row, isWorkspace)) throw new ManagementFailure("invalid");
  return row as ManagedResource;
}
function effectiveFields(row: Record<string, unknown>, workspace: boolean): boolean {
  if (row.effectiveStatus !== undefined) {
    if (row.effectiveStatus !== "active" && row.effectiveStatus !== "blocked") return false;
    const reason = row.blockingReason;
    if (row.effectiveStatus === "active") {
      if (reason !== undefined && reason !== null) return false;
    } else if (typeof reason !== "string" || !blockingReasons.has(reason)) return false;
  } else if (row.blockingReason !== undefined && row.blockingReason !== null) {
    return false;
  }
  if (!workspace) {
    return row.parentId === undefined && row.path === undefined && row.pathRestricted === undefined;
  }
  if (row.path !== undefined) {
    if (!Array.isArray(row.path) || row.path.length < 1 || row.path.length > 8) return false;
    if (row.path.some((entry: unknown) => !entry || typeof entry !== "object"
      || Object.keys(entry as object).length !== 2
      || typeof (entry as Record<string, unknown>).workspaceId !== "string"
      || !identifier.test(String((entry as Record<string, unknown>).workspaceId))
      || typeof (entry as Record<string, unknown>).name !== "string"
      || !(entry as Record<string, unknown>).name)) return false;
  }
  if (row.pathRestricted !== undefined && typeof row.pathRestricted !== "boolean") return false;
  return true;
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
  const pathname = path.split("?")[0];
  const timezonePath = pathname === "/api/v1/reference-data/timezones";
  if (timezonePath) {
    if (method !== "GET" || data !== undefined) throw new ManagementFailure("invalid");
  } else if (!/^\/api\/v1\/(?:organizations(?:\/[a-z0-9._/-]+)?|workspaces\/[a-z0-9._/-]+|contexts|management\/actions|iam\/(?:users(?:\/[a-z][a-z0-9._-]{0,127}(?:\/(?:memberships|membership-scopes|sessions|activity))?)?|operations(?:\/[a-z][a-z0-9._-]{0,127})?))$/.test(pathname)) {
    throw new ManagementFailure("invalid");
  }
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
      : response.status === 409 ? "conflict" : response.status >= 500 ? "unavailable" : "invalid", response.status);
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
