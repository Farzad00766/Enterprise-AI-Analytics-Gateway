import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import "@fontsource/vazirmatn/400.css";
import "@fontsource/vazirmatn/500.css";
import "@fontsource/vazirmatn/700.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import "@eaag/shared-ui/tokens.css";
import "./index.css";
import { storedLocale } from "./app/i18n";
import { applyTheme, storedTheme } from "./app/theme";

import { App } from "./App";

// Apply persisted presentation preferences before the first React paint so
// hard reloads never flash the opposite theme or direction.
const initialLocale = storedLocale();
document.documentElement.lang = initialLocale;
document.documentElement.dir = initialLocale === "fa" ? "rtl" : "ltr";
applyTheme(storedTheme());

const container = document.getElementById("root");
if (!container) {
  throw new Error("Root container missing");
}

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>
);
