import { useEffect, useState } from "react";
import { Menu } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, Outlet, useLocation } from "react-router-dom";

import { Brand, Button } from "@eaag/shared-ui";

import { AccountMenu } from "../features/identity/AccountMenu";
import { useSession } from "../features/identity/session";
import { GlobalContextSwitcher } from "./GlobalContextSwitcher";
import i18n, { type AppLocale } from "./i18n";
import {
  activeGroupFor,
  findNavItem,
  visibleNavigation,
  type NavGroupId,
} from "./navigation";
import { LanguageToggle, ThemeToggle } from "./PresentationControls";
import {
  clampSidebarWidth,
  persistSidebarPreferences,
  readSidebarPreferences,
  toggleCollapsedGroup,
  type SidebarPreferences,
} from "./shellPreferences";
import { Sidebar } from "./Sidebar";
import { applyTheme, storedTheme } from "./theme";

export { LanguageToggle, ThemeToggle } from "./PresentationControls";

function applyDirection(locale: AppLocale) {
  document.documentElement.lang = locale;
  document.documentElement.dir = locale === "fa" ? "rtl" : "ltr";
}

export function AppShell() {
  const { t, i18n: translation } = useTranslation();
  const location = useLocation();
  const session = useSession();
  const [preferences, setPreferences] = useState<SidebarPreferences>(() => readSidebarPreferences());
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    applyDirection(i18n.resolvedLanguage === "fa" ? "fa" : "en");
    applyTheme(storedTheme());
  }, []);

  useEffect(() => {
    applyDirection(translation.resolvedLanguage === "fa" ? "fa" : "en");
  }, [translation.resolvedLanguage]);

  const activeItem = findNavItem(location.pathname);
  const activeGroup = activeGroupFor(location.pathname);

  useEffect(() => {
    if (!activeGroup) return;
    setPreferences((current) => {
      if (!current.collapsedGroups.has(activeGroup.id)) return current;
      const nextGroups = new Set(current.collapsedGroups);
      nextGroups.delete(activeGroup.id);
      const next = { ...current, collapsedGroups: nextGroups };
      persistSidebarPreferences(next);
      return next;
    });
  }, [activeGroup]);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!mobileOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMobileOpen(false);
    };
    document.documentElement.style.overflow = "hidden";
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.documentElement.style.overflow = "";
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [mobileOpen]);

  const updatePreferences = (change: (current: SidebarPreferences) => SidebarPreferences) => {
    setPreferences((current) => {
      const next = change(current);
      persistSidebarPreferences(next);
      return next;
    });
  };

  const authenticated = session.phase === "authenticated" || session.phase === "initializing";
  const groups = visibleNavigation({ authenticated });
  const showOverviewLink = activeItem?.id !== "overview";

  return (
    <div className="flex h-full min-h-0 flex-col bg-background text-foreground">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-control focus:bg-primary focus:px-3 focus:py-2 focus:text-primary-foreground"
      >
        {t("app.skipToContent")}
      </a>
      <header className="flex min-h-16 shrink-0 items-center gap-3 border-b border-border bg-panel px-3 shadow-sm sm:px-4">
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          className="lg:hidden"
          aria-label={t("shell.openMobileNavigation")}
          aria-expanded={mobileOpen}
          aria-controls="nexus-mobile-navigation"
          onClick={() => setMobileOpen(true)}
        >
          <Menu aria-hidden />
        </Button>
        <div className="min-w-0 flex-1 lg:hidden">
          <Brand variant="compact" className="text-sm" />
        </div>
        <div className="hidden min-w-0 flex-1 lg:block">
          <p className="truncate text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
            {activeGroup ? t(activeGroup.labelKey) : t("app.name")}
          </p>
          <p className="truncate text-base font-semibold">
            {activeItem ? t(activeItem.labelKey) : t("app.name")}
          </p>
        </div>
        <div className="ms-auto flex shrink-0 items-center gap-1">
          <GlobalContextSwitcher />
          <AccountMenu />
          <ThemeToggle />
          <LanguageToggle />
        </div>
      </header>

      <div className="flex min-h-0 flex-1">
        <Sidebar
          groups={groups}
          collapsed={preferences.collapsed}
          width={preferences.width}
          collapsedGroups={preferences.collapsedGroups}
          onToggleCollapsed={() => updatePreferences((current) => ({
            ...current, collapsed: !current.collapsed,
          }))}
          onToggleGroup={(groupId: NavGroupId) => updatePreferences((current) => ({
            ...current, collapsedGroups: toggleCollapsedGroup(current.collapsedGroups, groupId),
          }))}
          onWidthChange={(width) => updatePreferences((current) => ({
            ...current, width: clampSidebarWidth(width),
          }))}
        />

        <div className="flex min-w-0 flex-1 flex-col">
          <nav
            aria-label={t("shell.breadcrumb")}
            className="flex min-h-10 shrink-0 items-center gap-2 border-b border-border bg-panel/60 px-4 text-xs text-muted-foreground"
          >
            {showOverviewLink ? (
              <>
                <Link to="/overview" className="hover:text-foreground hover:underline">
                  {t("nav.items.overview")}
                </Link>
                <span aria-hidden>/</span>
              </>
            ) : null}
            {activeGroup ? <span>{t(activeGroup.labelKey)}</span> : null}
            {activeItem ? (
              <>
                {activeGroup ? <span aria-hidden>/</span> : null}
                <span aria-current="page" className="truncate font-medium text-foreground">
                  {t(activeItem.labelKey)}
                </span>
              </>
            ) : (
              <span className="truncate font-medium text-foreground">{t("app.name")}</span>
            )}
          </nav>
          <main
            id="main-content"
            className="min-w-0 flex-1 overflow-auto p-4 sm:p-6"
            tabIndex={-1}
          >
            <Outlet />
          </main>
        </div>
      </div>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden" role="presentation">
          <button
            type="button"
            aria-label={t("shell.closeMobileNavigation")}
            className="absolute inset-0 h-full w-full cursor-default bg-background/60 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <div
            id="nexus-mobile-navigation"
            role="dialog"
            aria-modal="true"
            aria-label={t("shell.navigation")}
            className="absolute inset-y-0 start-0 flex max-w-[88vw] shadow-xl"
          >
            <Sidebar
              mobile
              groups={groups}
              collapsed={false}
              width={280}
              collapsedGroups={preferences.collapsedGroups}
              onToggleCollapsed={() => undefined}
              onToggleGroup={(groupId: NavGroupId) => updatePreferences((current) => ({
                ...current, collapsedGroups: toggleCollapsedGroup(current.collapsedGroups, groupId),
              }))}
              onWidthChange={() => undefined}
              onNavigate={() => setMobileOpen(false)}
              onCloseMobile={() => setMobileOpen(false)}
            />
          </div>
        </div>
      ) : null}
    </div>
  );
}
