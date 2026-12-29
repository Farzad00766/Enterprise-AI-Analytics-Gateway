import { lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AppLoading } from "./app/AppLoading";
import { ProtectedRoute, SessionProvider } from "./features/identity/session";
import { legacyRouteMappings, primaryNavItems } from "./app/navigation";

const AppShell = lazy(() => import("./app/AppShell").then(module => ({ default: module.AppShell })));
const OverviewPage = lazy(() => import("./features/overview/OverviewPage").then(module => ({ default: module.OverviewPage })));
const CapabilityPlaceholderPage = lazy(() => import("./features/placeholders/CapabilityPlaceholderPage").then(module => ({ default: module.CapabilityPlaceholderPage })));
const SystemHealthPage = lazy(() => import("./features/system-health/SystemHealthPage").then(module => ({ default: module.SystemHealthPage })));
const LoginPage = lazy(() => import("./features/identity/LoginPage").then(module => ({ default: module.LoginPage })));
const OrganizationsPage = lazy(() => import("./features/organizations/OrganizationsPage").then(module => ({ default: module.OrganizationsPage })));
const UsersPage = lazy(() => import("./features/iam/UsersPage").then(module => ({ default: module.UsersPage })));
const ComponentStudio = (import.meta.env.DEV || __EAAG_STUDIO_BUILD__)
  ? lazy(() => import("./features/design-system/ComponentStudio").then((module) => ({ default: module.ComponentStudio })))
  : null;

const placeholderItems = primaryNavItems.filter((item) => item.availability === "not-implemented");
const legacyRoutes = Object.entries(legacyRouteMappings);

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
  return (
    <BrowserRouter>
      <SessionProvider>
      <Suspense fallback={<AppLoading />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route index element={<Navigate to="/overview" replace />} />
          <Route path="/overview" element={<OverviewPage />} />
          <Route path="/system-health" element={<SystemHealthPage />} />
          <Route path="/users" element={<UsersPage />} />
          <Route path="/users/:principalId" element={<UsersPage />} />
          <Route path="/organizations" element={<OrganizationsPage />} />
          <Route path="/organizations/:organizationId" element={<OrganizationsPage />} />
          <Route path="/organizations/:organizationId/workspaces" element={<OrganizationsPage />} />
          <Route path="/organizations/:organizationId/workspaces/:workspaceId" element={<OrganizationsPage />} />
          {placeholderItems.map((item) => (
            <Route
              key={item.id}
              path={item.route}
              element={<CapabilityPlaceholderPage itemId={item.id} />}
            />
          ))}
          {legacyRoutes.map(([legacy, target]) => (
            <Route key={legacy} path={legacy} element={<Navigate to={target} replace />} />
          ))}
          <Route path="*" element={<NotFound />} />
        </Route>
        </Route>
        <Route element={<AppShell />}>
          {ComponentStudio && <Route path="/__dev/components" element={<Suspense fallback={<AppLoading />}><ComponentStudio /></Suspense>} />}
          {ComponentStudio && <Route path="/design-system" element={<Navigate to="/__dev/components" replace />} />}
        </Route>
      </Routes>
      </Suspense>
      </SessionProvider>
    </BrowserRouter>
  );
}
