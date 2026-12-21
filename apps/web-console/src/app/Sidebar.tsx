import { useEffect, useRef } from "react";
import type { KeyboardEvent, PointerEvent as ReactPointerEvent } from "react";
import {
  ChevronDown,
  ChevronRight,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useLocation } from "react-router-dom";

import { BrandMark, BrandWordmark, Button, cn } from "@eaag/shared-ui";

import {
  activeGroupFor,
  findNavItem,
  navGroups,
  type NavGroup,
  type NavGroupId,
  type NavItem,
} from "./navigation";
import {
  nextSidebarWidth,
  SIDEBAR_COLLAPSED_WIDTH,
  SIDEBAR_MAX_WIDTH,
  SIDEBAR_MIN_WIDTH,
  clampSidebarWidth,
} from "./shellPreferences";

export interface SidebarProps {
  groups?: readonly NavGroup[];
  collapsed: boolean;
  width: number;
  collapsedGroups: ReadonlySet<NavGroupId>;
  onToggleCollapsed: () => void;
  onToggleGroup: (groupId: NavGroupId) => void;
  onWidthChange: (width: number) => void;
  mobile?: boolean;
  onNavigate?: () => void;
  onCloseMobile?: () => void;
}

function isActiveItem(item: NavItem, pathname: string): boolean {
  return pathname === item.route || pathname.startsWith(item.route + "/");
}

export function Sidebar({
  groups = navGroups,
  collapsed,
  width,
  collapsedGroups,
  onToggleCollapsed,
  onToggleGroup,
  onWidthChange,
  mobile = false,
  onNavigate,
  onCloseMobile,
}: SidebarProps) {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const activeItem = findNavItem(pathname);
  const activeGroup = activeGroupFor(pathname);
  const isExpanded = !collapsed || mobile;
  const resizeCleanup = useRef<(() => void) | null>(null);

  useEffect(() => () => {
    resizeCleanup.current?.();
    resizeCleanup.current = null;
  }, []);

  const startResize = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (mobile || collapsed || event.button !== 0) return;
    event.preventDefault();
    resizeCleanup.current?.();
    const startX = event.clientX;
    const startWidth = width;
    const rtl = document.documentElement.dir === "rtl";
    const move = (nextEvent: PointerEvent) => {
      const delta = rtl ? startX - nextEvent.clientX : nextEvent.clientX - startX;
      onWidthChange(clampSidebarWidth(startWidth + delta));
    };
    const cleanup = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", cleanup);
      window.removeEventListener("pointercancel", cleanup);
      if (document.body.style.cursor === "col-resize") document.body.style.cursor = "";
      if (resizeCleanup.current === cleanup) resizeCleanup.current = null;
    };
    document.body.style.cursor = "col-resize";
    resizeCleanup.current = cleanup;
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", cleanup);
    window.addEventListener("pointercancel", cleanup);
  };

  const resizeWithKeyboard = (event: KeyboardEvent<HTMLDivElement>) => {
    if (mobile || collapsed) return;
    if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      onWidthChange(event.key === "Home" ? SIDEBAR_MIN_WIDTH : SIDEBAR_MAX_WIDTH);
      return;
    }
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    onWidthChange(nextSidebarWidth(width, event.key, document.documentElement.dir === "rtl"));
  };

  const renderGroup = (group: NavGroup) => {
    const groupExpanded = !isExpanded || (
      group.id === activeGroup?.id || !collapsedGroups.has(group.id)
    );
    const groupLabel = t(group.labelKey);
    const toggleLabel = groupExpanded
      ? `${t("shell.collapseGroup")}: ${groupLabel}`
      : `${t("shell.expandGroup")}: ${groupLabel}`;
    return (
      <section key={group.id} className="space-y-1" data-nav-group={group.id}>
        {isExpanded ? (
          <button
            type="button"
            aria-expanded={groupExpanded}
            aria-controls={`nav-group-items-${group.id}`}
            aria-label={toggleLabel}
            title={toggleLabel}
            onClick={() => onToggleGroup(group.id)}
            className={cn(
              "flex min-h-8 w-full items-center gap-2 rounded-control px-2.5 py-1.5 text-start text-[11px] font-semibold uppercase tracking-[0.08em] transition-colors hover:bg-selection hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              group.id === activeGroup?.id ? "text-foreground" : "text-muted-foreground",
            )}
          >
            {groupExpanded ? (
              <ChevronDown className="size-3.5 shrink-0" aria-hidden />
            ) : (
              <ChevronRight className="nexus-chevron-collapsed size-3.5 shrink-0" aria-hidden />
            )}
            <span className="truncate">{groupLabel}</span>
          </button>
        ) : null}
        {groupExpanded ? (
          <ul id={`nav-group-items-${group.id}`} className="flex flex-col gap-0.5">
            {group.items.map((entry) => {
              const Icon = entry.icon;
              const label = t(entry.labelKey);
              const active = isActiveItem(entry, pathname) || activeItem?.id === entry.id;
              return (
                <li key={entry.id}>
                  <Link
                    to={entry.route}
                    onClick={onNavigate}
                    aria-current={active ? "page" : undefined}
                    title={collapsed && !mobile ? label : undefined}
                    data-availability={entry.availability}
                    className={cn(
                      "group/nav-item flex min-h-10 items-center gap-3 rounded-control border border-transparent px-2.5 text-sm text-muted-foreground transition-colors hover:bg-selection hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      active && "border-primary/15 bg-primary/10 font-semibold text-foreground shadow-sm",
                    )}
                  >
                    <Icon
                      className={cn(
                        "size-[18px] shrink-0 transition-colors",
                        active ? "text-primary" : "text-muted-foreground group-hover/nav-item:text-foreground",
                      )}
                      aria-hidden
                    />
                    <span className={collapsed && !mobile ? "sr-only" : "truncate"}>{label}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        ) : null}
      </section>
    );
  };

  return (
    <aside
      data-nexus-sidebar
      data-collapsed={collapsed && !mobile ? "true" : "false"}
      data-mobile={mobile ? "true" : "false"}
      style={{ width: mobile ? 280 : collapsed ? SIDEBAR_COLLAPSED_WIDTH : width }}
      className={cn(
        "relative flex h-full min-h-0 shrink-0 flex-col border-e border-border bg-card text-card-foreground",
        !mobile && "hidden lg:flex",
      )}
    >
      <nav
        aria-label={t("shell.navigation")}
        className="flex min-h-0 w-full flex-1 flex-col"
      >
        <div className="flex min-h-14 shrink-0 items-center gap-2 border-b border-border px-3">
          <span className="grid size-8 shrink-0 place-items-center">
            <BrandMark />
          </span>
          {isExpanded ? (
            <span className="min-w-0 flex-1">
              <BrandWordmark className="block truncate text-[15px]" />
              <span className="block truncate text-[10px] text-muted-foreground">
                {t("shell.productDescription")}
              </span>
            </span>
          ) : null}
          {mobile ? (
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label={t("shell.closeMobileNavigation")}
              onClick={onCloseMobile}
            >
              <X aria-hidden />
            </Button>
          ) : null}
        </div>

        <div
          className={cn(
            "nexus-sidebar-scroll min-h-0 flex-1 overflow-y-auto overflow-x-hidden px-2 py-3",
            isExpanded ? "space-y-3" : "space-y-2",
          )}
        >
          {groups.map((group, index) => (
            <div
              key={group.id}
              className={cn(index > 0 && isExpanded && "border-t border-border/70 pt-3")}
            >
              {renderGroup(group)}
              {!isExpanded ? <div className="mx-2 my-1 border-t border-border" aria-hidden /> : null}
            </div>
          ))}
        </div>

        <div className="flex shrink-0 items-center border-t border-border p-2">
          {!mobile ? (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="w-full justify-start gap-2"
              aria-label={collapsed ? t("shell.expandSidebar") : t("shell.collapseSidebar")}
              aria-pressed={!collapsed}
              title={collapsed ? t("shell.expandSidebar") : t("shell.collapseSidebar")}
              onClick={onToggleCollapsed}
            >
              {collapsed ? <PanelLeftOpen aria-hidden /> : <PanelLeftClose aria-hidden />}
              <span className={collapsed ? "sr-only" : "truncate"}>
                {collapsed ? t("shell.expandSidebar") : t("shell.collapseSidebar")}
              </span>
            </Button>
          ) : null}
        </div>
      </nav>

      {!mobile && !collapsed ? (
        <div
          role="separator"
          aria-orientation="vertical"
          aria-label={t("shell.resizeSidebar")}
          aria-valuemin={SIDEBAR_MIN_WIDTH}
          aria-valuemax={SIDEBAR_MAX_WIDTH}
          aria-valuenow={width}
          title={t("shell.resizeSidebarHint")}
          tabIndex={0}
          onPointerDown={startResize}
          onKeyDown={resizeWithKeyboard}
          className="absolute inset-y-0 end-0 z-10 w-1 cursor-col-resize touch-none bg-transparent transition-colors hover:bg-primary/40 focus-visible:bg-primary/60"
        />
      ) : null}
    </aside>
  );
}
