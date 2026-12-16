import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Outlet, useLocation } from "react-router-dom";

import { AnimatedSidebar, Brand } from "@eaag/shared-ui";

import i18n, { type AppLocale } from "./i18n";
import { environments } from "./navigation";
import { Sidebar } from "./Sidebar";
import { applyTheme, storedTheme } from "./theme";
import { LanguageToggle, ThemeToggle } from "./PresentationControls";
export { LanguageToggle, ThemeToggle } from "./PresentationControls";
import { AccountMenu } from "../features/identity/AccountMenu";

function applyDirection(locale: AppLocale) {
  const dir = locale === "fa" ? "rtl" : "ltr";
  document.documentElement.lang = locale;
  document.documentElement.dir = dir;
}

export function AppShell() {
  const { t } = useTranslation();
  const location = useLocation();
  const [pinned, setPinned] = useState(() => {
    try { return localStorage.getItem("eaag.sidebar.pinned") !== "false"; }
    catch { return true; }
  });

  useEffect(() => {
    applyDirection(i18n.resolvedLanguage === "fa" ? "fa" : "en");
    applyTheme(storedTheme());
  }, []);

  const active = environments.find((env) =>
    env.items.some((item) => item.available && location.pathname.startsWith(item.route))
  );

  return (
    <div className="flex h-full flex-col">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-control focus:bg-primary focus:px-3 focus:py-2 focus:text-primary-foreground"
      >
        {t("app.skipToContent")}
      </a>
      <header className="flex min-h-14 shrink-0 items-center gap-3 border-b border-border bg-panel px-4">
        <Brand variant="full" className="text-base" />
        <span className="min-w-0 text-xs sm:text-sm font-semibold text-muted-foreground">
          {active ? t(active.labelKey) : t("nav.environments.platform")}
        </span>
        <div className="ms-auto flex items-center gap-1">
          <AccountMenu />
          <ThemeToggle />
          <LanguageToggle />
        </div>
      </header>
      <AnimatedSidebar
        className="min-h-0 flex-1"
        pinned={pinned}
        onPinnedChange={(next) => {
          setPinned(next);
          try { localStorage.setItem("eaag.sidebar.pinned", String(next)); } catch { /* Optional preference. */ }
        }}
      >
        <Sidebar />
        <main
          id="main-content"
          className="min-w-0 flex-1 overflow-auto p-4 sm:p-6"
          tabIndex={-1}
        >
          <Outlet />
        </main>
      </AnimatedSidebar>
    </div>
  );
}
