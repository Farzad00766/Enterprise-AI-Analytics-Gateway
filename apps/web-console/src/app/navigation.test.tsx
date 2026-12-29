import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import { CapabilityPlaceholderPage } from "../features/placeholders/CapabilityPlaceholderPage";
import i18n from "./i18n";
import { en } from "./locales/en";
import { fa } from "./locales/fa";
import {
  activeGroupFor,
  findNavItem,
  legacyRouteMappings,
  legacyTarget,
  navGroups,
  primaryNavItems,
  visibleNavigation,
  type NavGroupId,
} from "./navigation";
import {
  clampSidebarWidth,
  nextSidebarWidth,
  persistSidebarPreferences,
  readSidebarPreferences,
  toggleCollapsedGroup,
} from "./shellPreferences";
import { Sidebar } from "./Sidebar";

const expectedGroups = [
  "platform",
  "data-management",
  "data-access-studio",
  "ai-connectivity",
  "security-governance",
  "operations",
] as const;

const expectedItems: ReadonlyArray<readonly [string, string, string]> = [
  ["overview", "/overview", "platform"],
  ["organizations", "/organizations", "platform"],
  ["users", "/users", "platform"],
  ["data-sources", "/data-sources", "data-management"],
  ["data-catalog", "/data-catalog", "data-management"],
  ["datasets", "/datasets", "data-management"],
  ["semantic-models", "/semantic-models", "data-management"],
  ["knowledge-sources", "/knowledge-sources", "data-management"],
  ["query-workbench", "/query-workbench", "data-access-studio"],
  ["access-flow-designer", "/access-flow-designer", "data-access-studio"],
  ["data-access-tools", "/data-access-tools", "data-access-studio"],
  ["ai-consumers", "/ai-consumers", "ai-connectivity"],
  ["exposure-profiles", "/exposure-profiles", "ai-connectivity"],
  ["mcp-rest-endpoints", "/mcp-rest-endpoints", "ai-connectivity"],
  ["access-policies", "/access-policies", "security-governance"],
  ["data-classification", "/data-classification", "security-governance"],
  ["data-protection", "/data-protection", "security-governance"],
  ["secrets-credentials", "/secrets-credentials", "security-governance"],
  ["audit-logs", "/audit-logs", "security-governance"],
  ["request-history", "/request-history", "operations"],
  ["monitoring", "/monitoring", "operations"],
  ["system-health", "/system-health", "operations"],
  ["settings", "/settings", "operations"],
];

function valueAt(source: unknown, key: string): unknown {
  return key.split(".").reduce<unknown>((value, part) => {
    if (!value || typeof value !== "object") return undefined;
    return (value as Record<string, unknown>)[part];
  }, source);
}

describe("Oracle Nexus approved navigation architecture", () => {
  it("matches the exact six-group, 23-entry inventory and ordering", () => {
    expect(navGroups.map((group) => group.id)).toEqual(expectedGroups);
    expect(primaryNavItems.map((item) => [item.id, item.route, item.groupId])).toEqual(expectedItems);
    expect(primaryNavItems).toHaveLength(23);
    expect(new Set(primaryNavItems.map((item) => item.id)).size).toBe(23);
    expect(new Set(primaryNavItems.map((item) => item.route)).size).toBe(23);
  });

  it("removes Oracle AI and Oracle Insight primary entries while keeping explicit legacy mappings", () => {
    const removed = ["providers", "assistants", "conversations", "results", "metrics"];
    for (const id of removed) {
      expect(primaryNavItems.some((item) => item.id === id || item.route.includes(id))).toBe(false);
    }
    for (const label of [
      en.nav.items.dataSources,
      en.nav.items.aiConsumers,
      en.nav.items.exposureProfiles,
    ]) expect(label).toBeTruthy();
    expect(legacyRouteMappings).toMatchObject({
      "/connections": "/data-sources",
      "/catalog": "/data-catalog",
      "/workbench": "/query-workbench",
      "/modeler": "/semantic-models",
      "/registry": "/data-access-tools",
      "/publication": "/exposure-profiles",
      "/governance": "/audit-logs",
    });
    expect(legacyTarget("/connections")).toBe("/data-sources");
    expect(legacyTarget("/providers")).toBeUndefined();
  });

  it("has complete English and Persian localization for every group, item and purpose", () => {
    const keys = navGroups.flatMap((group) => [
      group.labelKey,
      ...group.items.flatMap((item) => [item.labelKey, item.purposeKey]),
    ]);
    for (const key of keys) {
      expect(valueAt(en, key), `en:${key}`).toEqual(expect.any(String));
      expect(valueAt(fa, key), `fa:${key}`).toEqual(expect.any(String));
      expect(String(valueAt(en, key)).length).toBeGreaterThan(0);
      expect(String(valueAt(fa, key)).length).toBeGreaterThan(0);
    }
    for (const key of ["shell.navigation", "overview.title", "placeholder.status", "placeholder.description"]) {
      expect(valueAt(en, key)).toEqual(expect.any(String));
      expect(valueAt(fa, key)).toEqual(expect.any(String));
    }
  });

  it("keeps capability and authorization metadata honest and permission-aware", () => {
    for (const item of primaryNavItems) {
      expect(item.authorization).toEqual({
        requiresSession: true,
        capability: `nexus.${item.route.slice(1).replaceAll("/", ".")}`,
        enforcement: "backend-policy",
      });
    }
    expect(visibleNavigation({ authenticated: false })).toEqual([]);
    expect(primaryNavItems.filter((item) => item.availability === "available").map((item) => item.id))
      .toEqual(["overview", "organizations", "users", "system-health"]);
    const filtered = visibleNavigation({
      authenticated: true,
      capabilities: new Set(["nexus.organizations", "nexus.overview"]),
    });
    expect(filtered.map((group) => group.id)).toEqual(["platform"]);
    expect(filtered[0].items.map((item) => item.id)).toEqual(["overview", "organizations"]);
    expect(visibleNavigation({ authenticated: true })).toEqual(navGroups);
  });

  it("resolves active routes, nested management routes and groups", () => {
    expect(findNavItem("/overview")?.id).toBe("overview");
    expect(findNavItem("/organizations/org-a/workspaces/ws-a")?.id).toBe("organizations");
    expect(activeGroupFor("/organizations/org-a")?.id).toBe("platform");
    expect(findNavItem("/system-health")?.id).toBe("system-health");
    expect(activeGroupFor("/system-health")?.id).toBe("operations");
    expect(findNavItem("/not-a-route")).toBeUndefined();
  });

  it("renders honest placeholders without operational action buttons", async () => {
    await i18n.changeLanguage("en");
    const { container } = render(
      <MemoryRouter>
        <CapabilityPlaceholderPage itemId="query-workbench" />
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { name: "Query Workbench" })).toBeInTheDocument();
    expect(screen.getByText("Planned capability")).toBeInTheDocument();
    expect(screen.getByText(/not implemented in this package/i)).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to Overview" })).toHaveAttribute("href", "/overview");
    expect(container.querySelector('[data-placeholder="query-workbench"]')).toBeInTheDocument();
  });
});

describe("sidebar preferences and shell controls", () => {
  beforeEach(() => localStorage.clear());

  it("clamps widths, supports direction-aware keyboard resizing and persists preferences", () => {
    expect(readSidebarPreferences()).toMatchObject({ collapsed: false, width: 280 });
    expect(clampSidebarWidth(100)).toBe(240);
    expect(clampSidebarWidth(999)).toBe(360);
    expect(clampSidebarWidth(Number.NaN)).toBe(280);
    expect(nextSidebarWidth(280, "ArrowRight", false)).toBe(296);
    expect(nextSidebarWidth(280, "ArrowLeft", false)).toBe(264);
    expect(nextSidebarWidth(280, "ArrowRight", true)).toBe(264);
    expect(nextSidebarWidth(280, "ArrowLeft", true)).toBe(296);
    persistSidebarPreferences({
      collapsed: true, width: 320, collapsedGroups: new Set(["operations"]),
    });
    const loaded = readSidebarPreferences();
    expect(loaded.collapsed).toBe(true);
    expect(loaded.width).toBe(320);
    expect([...loaded.collapsedGroups]).toEqual(["operations"]);
    expect([...toggleCollapsedGroup(loaded.collapsedGroups, "platform")]).toEqual(["operations", "platform"]);
    expect([...toggleCollapsedGroup(loaded.collapsedGroups, "operations")]).toEqual([]);
  });

  it("honors the prior pinned preference when no newer collapsed preference exists", () => {
    localStorage.setItem("eaag.sidebar.pinned", "false");
    expect(readSidebarPreferences().collapsed).toBe(true);
  });

  it("renders collapsible groups, active route indication, keyboard resize and collapsed tooltips", async () => {
    await i18n.changeLanguage("en");
    const onToggleGroup = vi.fn();
    const onWidthChange = vi.fn();
    const onToggleCollapsed = vi.fn();
    const props = {
      collapsed: false, width: 280, collapsedGroups: new Set<NavGroupId>(),
      onToggleCollapsed, onToggleGroup, onWidthChange,
    };
    const { rerender } = render(
      <MemoryRouter initialEntries={["/organizations/org-a"]}>
        <Sidebar {...props} />
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "Organizations & Workspaces" })).toHaveAttribute("aria-current", "page");
    expect(screen.getAllByRole("link")).toHaveLength(23);
    fireEvent.click(screen.getByRole("button", { name: /Collapse group: Platform/ }));
    expect(onToggleGroup).toHaveBeenCalledWith("platform");
    const separator = screen.getByRole("separator", { name: "Resize sidebar" });
    fireEvent.keyDown(separator, { key: "ArrowRight" });
    expect(onWidthChange).toHaveBeenCalledWith(296);
    expect(separator).toHaveAttribute("aria-valuenow", "280");

    rerender(
      <MemoryRouter initialEntries={["/organizations/org-a"]}>
        <Sidebar {...props} collapsed width={320} />
      </MemoryRouter>,
    );
    expect(document.querySelector("[data-nexus-sidebar]")).toHaveAttribute("data-collapsed", "true");
    expect(screen.getByRole("link", { name: "Organizations & Workspaces" })).toHaveAttribute("title", "Organizations & Workspaces");
    expect(screen.queryByRole("button", { name: /Collapse group/ })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Expand sidebar" }));
    expect(onToggleCollapsed).toHaveBeenCalledOnce();
  });
});
