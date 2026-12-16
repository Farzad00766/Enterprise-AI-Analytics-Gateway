import { useEffect, useState } from "react";
import { Languages } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button, ThemeToggler } from "@eaag/shared-ui";
import { persistLocale, type AppLocale } from "./i18n";
import { applyTheme, persistTheme, storedTheme, type Theme } from "./theme";

export function LanguageToggle() {
  const { t, i18n } = useTranslation();
  const current = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const next: AppLocale = current === "fa" ? "en" : "fa";
  return <Button variant="ghost" size="sm" aria-label={t("nav.language")} onClick={() => {
    void i18n.changeLanguage(next);
    persistLocale(next);
    document.documentElement.lang = next;
    document.documentElement.dir = next === "fa" ? "rtl" : "ltr";
  }}><Languages />{current === "fa" ? "EN" : "فارسی"}</Button>;
}

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(() => storedTheme());
  const { t } = useTranslation();
  useEffect(() => {
    const update = () => setTheme(storedTheme());
    window.addEventListener("eaag-theme-change", update);
    return () => window.removeEventListener("eaag-theme-change", update);
  }, []);
  return <ThemeToggler isDark={theme === "dark"}
    label={t(theme === "dark" ? "nav.lightTheme" : "nav.darkTheme")}
    onToggle={() => {
      const next = theme === "dark" ? "light" : "dark";
      setTheme(next); persistTheme(next); applyTheme(next);
    }} />;
}
