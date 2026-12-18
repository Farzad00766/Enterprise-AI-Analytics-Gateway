import { lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { ProtectedRoute, SessionProvider } from "./features/identity/session";
const AppShell = lazy(() => import("./app/AppShell").then(module => ({ default: module.AppShell })));
const SystemHealthPage = lazy(() => import("./features/system-health/SystemHealthPage").then(module => ({ default: module.SystemHealthPage })));
const LoginPage = lazy(() => import("./features/identity/LoginPage").then(module => ({ default: module.LoginPage })));
const OrganizationsPage = lazy(() => import("./features/organizations/OrganizationsPage").then(module => ({ default: module.OrganizationsPage })));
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
      <SessionProvider>
      <Suspense fallback={<p role="status">{t("health.checking")}</p>}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route index element={<Navigate to="/system-health" replace />} />
          <Route path="/system-health" element={<SystemHealthPage />} />
          <Route path="/organizations" element={<OrganizationsPage />} />
          <Route path="/organizations/:organizationId" element={<OrganizationsPage />} />
          <Route path="/organizations/:organizationId/workspaces" element={<OrganizationsPage />} />
          <Route path="/organizations/:organizationId/workspaces/:workspaceId" element={<OrganizationsPage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
        </Route>
        <Route element={<AppShell />}>
          {ComponentStudio && <Route path="/__dev/components" element={<Suspense fallback={<p role="status">{t("health.checking")}</p>}><ComponentStudio /></Suspense>} />}
          {ComponentStudio && <Route path="/design-system" element={<Navigate to="/__dev/components" replace />} />}
        </Route>
      </Routes>
      </Suspense>
      </SessionProvider>
    </BrowserRouter>
  );
}
