import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import { en } from "./locales/en";
import { fa } from "./locales/fa";

export type AppLocale = "en" | "fa";

const LOCALE_STORAGE_KEY = "eaag.locale";

export function storedLocale(): AppLocale {
  try {
    const value = localStorage.getItem(LOCALE_STORAGE_KEY);
    return value === "fa" ? "fa" : "en";
  } catch {
    return "en";
  }
}

export function persistLocale(locale: AppLocale): void {
  try {
    localStorage.setItem(LOCALE_STORAGE_KEY, locale);
  } catch { /* Locale preference remains process-local when storage is unavailable. */ }
}

void i18n.use(initReactI18next).init({
  resources: {
    en: { translation: en },
    fa: { translation: fa },
  },
  lng: storedLocale(),
  fallbackLng: "en",
  supportedLngs: ["en", "fa"],
  interpolation: {
    escapeValue: false,
  },
});

export default i18n;
