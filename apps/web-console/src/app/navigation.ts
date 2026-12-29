import type { LucideIcon } from "lucide-react";
import {
  Activity,
  BookOpen,
  Bot,
  Building2,
  Code2,
  Database,
  FileText,
  FolderSearch,
  History,
  KeyRound,
  LayoutDashboard,
  Lock,
  Monitor,
  Network,
  Settings,
  Share2,
  ShieldCheck,
  Table2,
  Tags,
  Users,
  Workflow,
  Wrench,
} from "lucide-react";

export type NavGroupId =
  | "platform"
  | "data-management"
  | "data-access-studio"
  | "ai-connectivity"
  | "security-governance"
  | "operations";

export type NavAvailability = "available" | "not-implemented";

export interface NavAuthorization {
  /** Navigation metadata only; backend Policy and route authorization remain authoritative. */
  requiresSession: true;
  capability: string;
  enforcement: "backend-policy";
}

export interface NavItem {
  id: string;
  labelKey: string;
  purposeKey: string;
  route: string;
  groupId: NavGroupId;
  icon: LucideIcon;
  availability: NavAvailability;
  authorization: NavAuthorization;
  legacyRoutes?: readonly string[];
}

export interface NavGroup {
  id: NavGroupId;
  labelKey: string;
  items: readonly NavItem[];
}

function item(
  id: string,
  labelKey: string,
  purposeKey: string,
  route: string,
  groupId: NavGroupId,
  icon: LucideIcon,
  availability: NavAvailability = "not-implemented",
  legacyRoutes?: readonly string[],
): NavItem {
  return {
    id,
    labelKey,
    purposeKey,
    route,
    groupId,
    icon,
    availability,
    authorization: {
      requiresSession: true,
      capability: `nexus.${route.slice(1).replaceAll("/", ".")}`,
      enforcement: "backend-policy",
    },
    ...(legacyRoutes?.length ? { legacyRoutes } : {}),
  };
}

/** Owner-approved information architecture: exactly six groups and 23 entries. */
export const navGroups: readonly NavGroup[] = [
  {
    id: "platform",
    labelKey: "nav.groups.platform",
    items: [
      item("overview", "nav.items.overview", "nav.purposes.overview", "/overview", "platform", LayoutDashboard, "available"),
      item("organizations", "nav.items.organizationsWorkspaces", "nav.purposes.organizationsWorkspaces", "/organizations", "platform", Building2, "available"),
      item("users", "nav.items.usersRoles", "nav.purposes.usersRoles", "/users", "platform", Users, "available"),
    ],
  },
  {
    id: "data-management",
    labelKey: "nav.groups.dataManagement",
    items: [
      item("data-sources", "nav.items.dataSources", "nav.purposes.dataSources", "/data-sources", "data-management", Database, "not-implemented", ["/connections"]),
      item("data-catalog", "nav.items.dataCatalog", "nav.purposes.dataCatalog", "/data-catalog", "data-management", FolderSearch, "not-implemented", ["/catalog"]),
      item("datasets", "nav.items.datasets", "nav.purposes.datasets", "/datasets", "data-management", Table2),
      item("semantic-models", "nav.items.semanticModels", "nav.purposes.semanticModels", "/semantic-models", "data-management", Network, "not-implemented", ["/modeler"]),
      item("knowledge-sources", "nav.items.knowledgeSources", "nav.purposes.knowledgeSources", "/knowledge-sources", "data-management", BookOpen),
    ],
  },
  {
    id: "data-access-studio",
    labelKey: "nav.groups.dataAccessStudio",
    items: [
      item("query-workbench", "nav.items.queryWorkbench", "nav.purposes.queryWorkbench", "/query-workbench", "data-access-studio", Code2, "not-implemented", ["/workbench"]),
      item("access-flow-designer", "nav.items.accessFlowDesigner", "nav.purposes.accessFlowDesigner", "/access-flow-designer", "data-access-studio", Workflow),
      item("data-access-tools", "nav.items.dataAccessTools", "nav.purposes.dataAccessTools", "/data-access-tools", "data-access-studio", Wrench, "not-implemented", ["/registry"]),
    ],
  },
  {
    id: "ai-connectivity",
    labelKey: "nav.groups.aiConnectivity",
    items: [
      item("ai-consumers", "nav.items.aiConsumers", "nav.purposes.aiConsumers", "/ai-consumers", "ai-connectivity", Bot),
      item("exposure-profiles", "nav.items.exposureProfiles", "nav.purposes.exposureProfiles", "/exposure-profiles", "ai-connectivity", Share2, "not-implemented", ["/publication"]),
      item("mcp-rest-endpoints", "nav.items.mcpRestEndpoints", "nav.purposes.mcpRestEndpoints", "/mcp-rest-endpoints", "ai-connectivity", Network),
    ],
  },
  {
    id: "security-governance",
    labelKey: "nav.groups.securityGovernance",
    items: [
      item("access-policies", "nav.items.accessPolicies", "nav.purposes.accessPolicies", "/access-policies", "security-governance", ShieldCheck),
      item("data-classification", "nav.items.dataClassification", "nav.purposes.dataClassification", "/data-classification", "security-governance", Tags),
      item("data-protection", "nav.items.dataProtection", "nav.purposes.dataProtection", "/data-protection", "security-governance", Lock),
      item("secrets-credentials", "nav.items.secretsCredentials", "nav.purposes.secretsCredentials", "/secrets-credentials", "security-governance", KeyRound),
      item("audit-logs", "nav.items.auditLogs", "nav.purposes.auditLogs", "/audit-logs", "security-governance", FileText, "not-implemented", ["/governance"]),
    ],
  },
  {
    id: "operations",
    labelKey: "nav.groups.operations",
    items: [
      item("request-history", "nav.items.requestHistory", "nav.purposes.requestHistory", "/request-history", "operations", History),
      item("monitoring", "nav.items.monitoring", "nav.purposes.monitoring", "/monitoring", "operations", Monitor),
      item("system-health", "nav.items.systemHealth", "nav.purposes.systemHealth", "/system-health", "operations", Activity, "available"),
      item("settings", "nav.items.settings", "nav.purposes.settings", "/settings", "operations", Settings),
    ],
  },
];

export const primaryNavItems: readonly NavItem[] = navGroups.flatMap((group) => group.items);

export const legacyRouteMappings: Readonly<Record<string, string>> = Object.fromEntries(
  primaryNavItems.flatMap((entry) => (entry.legacyRoutes ?? []).map((legacy) => [legacy, entry.route])),
);

export function findNavItem(pathname: string): NavItem | undefined {
  return primaryNavItems.find((entry) =>
    pathname === entry.route || pathname.startsWith(entry.route + "/")
  );
}

export function findNavItemById(id: string): NavItem | undefined {
  return primaryNavItems.find((entry) => entry.id === id);
}

export function activeGroupFor(pathname: string): NavGroup | undefined {
  const active = findNavItem(pathname);
  return active ? navGroups.find((group) => group.id === active.groupId) : undefined;
}

export function legacyTarget(pathname: string): string | undefined {
  return legacyRouteMappings[pathname];
}

export interface NavigationFilter {
  authenticated: boolean;
  /** Optional presentation filter from an authoritative capability projection. Never an authorization substitute. */
  capabilities?: ReadonlySet<string>;
}

/** Navigation visibility only; protected routes and backend Policy still enforce access. */
export function visibleNavigation({ authenticated, capabilities }: NavigationFilter): readonly NavGroup[] {
  if (!authenticated) return [];
  if (capabilities === undefined) return navGroups;
  const filtered: NavGroup[] = [];
  for (const group of navGroups) {
    const items = group.items.filter((entry) => capabilities.has(entry.authorization.capability));
    if (items.length) filtered.push({ ...group, items });
  }
  return filtered;
}
