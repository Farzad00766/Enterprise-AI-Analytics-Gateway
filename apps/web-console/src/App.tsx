import { lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AppShell } from "./app/AppShell";
import { SystemHealthPage } from "./features/system-health/SystemHealthPage";
const ComponentStudio = (import.meta.env.DEV || __EAAG_STUDIO_BUILD__)
  ? lazy(() => import("./features/design-system/ComponentStudio").then((module) => ({ default: module.ComponentStudio })))
  : null;

function NotFound() {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-2">
      <h1 className="text-2xl font-bold">{t("notFound.title")}</h1>
      <p className="text-sm text-muted-foreground">{t("notFound.description")}</p>
    </div>
  );
}

export function App() {
  const { t } = useTranslation();
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<Navigate to="/system-health" replace />} />
          <Route path="/system-health" element={<SystemHealthPage />} />
          {ComponentStudio && <Route path="/__dev/components" element={<Suspense fallback={<p role="status">{t("health.checking")}</p>}><ComponentStudio /></Suspense>} />}
          {ComponentStudio && <Route path="/design-system" element={<Navigate to="/__dev/components" replace />} />}
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
