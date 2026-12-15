import { useEffect, useState } from "react";
import { Languages } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Outlet, useLocation } from "react-router-dom";

import { AnimatedSidebar, Button, ThemeToggler } from "@eaag/shared-ui";

import i18n, { persistLocale, type AppLocale } from "./i18n";
import { environments } from "./navigation";
import { Sidebar } from "./Sidebar";
import { applyTheme, persistTheme, storedTheme, type Theme } from "./theme";

function applyDirection(locale: AppLocale) {
  const dir = locale === "fa" ? "rtl" : "ltr";
  document.documentElement.lang = locale;
  document.documentElement.dir = dir;
}

function LanguageToggle() {
  const { t, i18n: instance } = useTranslation();
  const current = instance.resolvedLanguage === "fa" ? "fa" : "en";
  const next: AppLocale = current === "fa" ? "en" : "fa";

  return (
    <Button
      variant="ghost"
      size="sm"
      onClick={() => {
        void instance.changeLanguage(next);
        persistLocale(next);
        applyDirection(next);
      }}
      aria-label={t("nav.language")}
    >
      <Languages />
      {current === "fa" ? "EN" : "فارسی"}
    </Button>
  );
}

function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(() => storedTheme());
  const { t } = useTranslation();
  useEffect(() => {
    const update = () => setTheme(storedTheme());
    window.addEventListener("eaag-theme-change", update);
    return () => window.removeEventListener("eaag-theme-change", update);
  }, []);

  return (
    <ThemeToggler
      isDark={theme === "dark"}
      label={t(theme === "dark" ? "nav.lightTheme" : "nav.darkTheme")}
      onToggle={() => {
        const next: Theme = theme === "dark" ? "light" : "dark";
        setTheme(next);
        persistTheme(next);
        applyTheme(next);
      }}
    />
  );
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
        <span className="text-base font-bold tracking-tight">{t("app.name")}</span>
        <span className="min-w-0 text-xs sm:text-sm font-semibold text-muted-foreground">
          {active ? t(active.labelKey) : t("nav.environments.platform")}
        </span>
        <div className="ms-auto flex items-center gap-1">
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
