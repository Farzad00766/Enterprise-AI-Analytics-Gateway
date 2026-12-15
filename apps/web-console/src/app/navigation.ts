import type { LucideIcon } from "lucide-react";
import {
  Activity,
  BarChart3,
  Bot,
  Building2,
  Code2,
  Database,
  FolderSearch,
  Palette,
  MessageSquare,
  Network,
  Package,
  Share2,
  Sigma,
  Users,
  ShieldCheck,
} from "lucide-react";

export type EnvironmentKey = "platform" | "studio" | "workspace";

export interface NavItem {
  key: string;
  labelKey: string;
  route: string;
  available: boolean;
  icon: LucideIcon;
}

export interface NavEnvironment {
  key: EnvironmentKey;
  labelKey: string;
  scopeKey: string;
  items: NavItem[];
}

export const environments: NavEnvironment[] = [
  {
    key: "platform",
    labelKey: "nav.environments.platform",
    scopeKey: "nav.scope.platform",
    items: [
      { key: "systemHealth", labelKey: "nav.items.systemHealth", route: "/system-health", available: true, icon: Activity },
      ...((import.meta.env.DEV || __EAAG_STUDIO_BUILD__) ? [
        { key: "designSystem", labelKey: "nav.componentStudio", route: "/__dev/components", available: true, icon: Palette },
      ] : []),
      { key: "organizations", labelKey: "nav.items.organizations", route: "/organizations", available: false, icon: Building2 },
      { key: "users", labelKey: "nav.items.users", route: "/users", available: false, icon: Users },
      { key: "governance", labelKey: "nav.items.governance", route: "/governance", available: false, icon: ShieldCheck },
    ],
  },
  {
    key: "studio",
    labelKey: "nav.environments.studio",
    scopeKey: "nav.scope.workspace",
    items: [
      { key: "connections", labelKey: "nav.items.connections", route: "/connections", available: false, icon: Database },
      { key: "catalog", labelKey: "nav.items.catalog", route: "/catalog", available: false, icon: FolderSearch },
      { key: "workbench", labelKey: "nav.items.workbench", route: "/workbench", available: false, icon: Code2 },
      { key: "modeler", labelKey: "nav.items.modeler", route: "/modeler", available: false, icon: Network },
      { key: "metrics", labelKey: "nav.items.metrics", route: "/metrics", available: false, icon: Sigma },
      { key: "registry", labelKey: "nav.items.registry", route: "/registry", available: false, icon: Package },
      { key: "publication", labelKey: "nav.items.publication", route: "/publication", available: false, icon: Share2 },
      { key: "providers", labelKey: "nav.items.providers", route: "/providers", available: false, icon: Bot },
    ],
  },
  {
    key: "workspace",
    labelKey: "nav.environments.workspace",
    scopeKey: "nav.scope.workspace",
    items: [
      { key: "assistants", labelKey: "nav.items.assistants", route: "/assistants", available: false, icon: Bot },
      { key: "conversations", labelKey: "nav.items.conversations", route: "/conversations", available: false, icon: MessageSquare },
      { key: "results", labelKey: "nav.items.results", route: "/results", available: false, icon: BarChart3 },
    ],
  },
];

export function activeEnvironment(pathname: string): EnvironmentKey {
  if (pathname.startsWith("/system-health")) return "platform";
  return "platform";
}
