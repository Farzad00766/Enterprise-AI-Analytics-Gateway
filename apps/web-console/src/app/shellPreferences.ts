import type { NavGroupId } from "./navigation";

export const SIDEBAR_DEFAULT_WIDTH = 280;
export const SIDEBAR_MIN_WIDTH = 240;
export const SIDEBAR_MAX_WIDTH = 360;
export const SIDEBAR_MIN_RESIZE_STEP = 16;
export const SIDEBAR_COLLAPSED_WIDTH = 64;

const COLLAPSED_KEY = "eaag.sidebar.collapsed";
const LEGACY_PINNED_KEY = "eaag.sidebar.pinned";
const WIDTH_KEY = "eaag.sidebar.width";
const GROUPS_KEY = "eaag.sidebar.groups";

export interface SidebarPreferences {
  collapsed: boolean;
  width: number;
  collapsedGroups: ReadonlySet<NavGroupId>;
}

export function clampSidebarWidth(value: unknown): number {
  if (typeof value !== "number" || !Number.isFinite(value)) return SIDEBAR_DEFAULT_WIDTH;
  return Math.min(SIDEBAR_MAX_WIDTH, Math.max(SIDEBAR_MIN_WIDTH, Math.round(value)));
}

export function nextSidebarWidth(current: number, key: string, rtl: boolean): number {
  const direction = key === "ArrowRight" ? 1 : key === "ArrowLeft" ? -1 : 0;
  if (!direction) return clampSidebarWidth(current);
  const logicalDirection = rtl ? -direction : direction;
  return clampSidebarWidth(current + logicalDirection * SIDEBAR_MIN_RESIZE_STEP);
}

function storage(): Storage | null {
  try {
    return typeof localStorage === "undefined" ? null : localStorage;
  } catch {
    return null;
  }
}

const groupIds = new Set<NavGroupId>([
  "platform",
  "data-management",
  "data-access-studio",
  "ai-connectivity",
  "security-governance",
  "operations",
]);

export function readSidebarPreferences(source: Storage | null = storage()): SidebarPreferences {
  if (!source) {
    return { collapsed: false, width: SIDEBAR_DEFAULT_WIDTH, collapsedGroups: new Set() };
  }
  let collapsed = false;
  try {
    const stored = source.getItem(COLLAPSED_KEY);
    if (stored === "true" || stored === "false") collapsed = stored === "true";
    else collapsed = source.getItem(LEGACY_PINNED_KEY) === "false";
  } catch { /* Preferences are optional. */ }
  let width = SIDEBAR_DEFAULT_WIDTH;
  try {
    const storedWidth = source.getItem(WIDTH_KEY);
    if (storedWidth !== null) width = clampSidebarWidth(Number(storedWidth));
  } catch { /* Preferences are optional. */ }
  const collapsedGroups = new Set<NavGroupId>();
  try {
    const raw = source.getItem(GROUPS_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    if (Array.isArray(parsed)) {
      for (const value of parsed) if (groupIds.has(value as NavGroupId)) collapsedGroups.add(value as NavGroupId);
    }
  } catch { /* Preferences are optional. */ }
  return { collapsed, width, collapsedGroups };
}

export function persistSidebarPreferences(preferences: SidebarPreferences, target: Storage | null = storage()): void {
  if (!target) return;
  try {
    target.setItem(COLLAPSED_KEY, String(preferences.collapsed));
    target.setItem(WIDTH_KEY, String(clampSidebarWidth(preferences.width)));
    target.setItem(GROUPS_KEY, JSON.stringify([...preferences.collapsedGroups]));
  } catch { /* Preferences are optional. */ }
}

export function toggleCollapsedGroup(
  current: ReadonlySet<NavGroupId>,
  groupId: NavGroupId,
): Set<NavGroupId> {
  const next = new Set(current);
  if (next.has(groupId)) next.delete(groupId);
  else next.add(groupId);
  return next;
}
