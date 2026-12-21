import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router-dom";
import { Badge, Button, Input } from "@eaag/shared-ui";

import {
  managementRequest,
  resource,
  tenantScope,
  type TenantScope,
} from "../features/organizations/api";

type LoadPhase = "idle" | "loading" | "ready" | "unavailable";

/**
 * Header management-context switcher. It only navigates between authorized
 * management inspection routes. It never treats a local selection as an
 * operational context and does not fabricate server-global activation.
 */
export function GlobalContextSwitcher() {
  const { i18n } = useTranslation();
  const fa = i18n.resolvedLanguage === "fa";
  const tx = useCallback((en: string, persian: string) => fa ? persian : en, [fa]);
  const location = useLocation();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [phase, setPhase] = useState<LoadPhase>("idle");
  const [scopes, setScopes] = useState<TenantScope[]>([]);
  const [orgNames, setOrgNames] = useState<Record<string, string>>({});
  const [workspaceNames, setWorkspaceNames] = useState<Record<string, string>>({});
  const [query, setQuery] = useState("");
  const root = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const generation = useRef(0);

  const load = useCallback(async () => {
    const controller = new AbortController();
    const current = ++generation.current;
    setPhase("loading");
    try {
      const [contextsBody, organizationsBody] = await Promise.all([
        managementRequest("/api/v1/contexts", controller.signal),
        managementRequest("/api/v1/organizations?offset=0&limit=100&search=", controller.signal),
      ]);
      if (current !== generation.current) return;
      const items = (contextsBody as { items?: unknown }).items;
      const orgItems = (organizationsBody as { items?: unknown }).items;
      if (!Array.isArray(items) || !Array.isArray(orgItems)) throw new Error("invalid");
      const validScopes = items.map(tenantScope);
      const organizations = orgItems.map(resource);
      const names: Record<string, string> = {};
      for (const organization of organizations) {
        if (organization.workspaceId === undefined) names[organization.organizationId] = organization.name;
      }
      const organizationIds = Array.from(new Set(
        validScopes.flatMap((scope) => scope.organizationId ? [scope.organizationId] : []),
      ));
      const workspaceResults = await Promise.all(
        organizationIds.map(async (organizationId) => {
          try {
            const body = await managementRequest(
              `/api/v1/organizations/${organizationId}/workspaces?offset=0&limit=100&search=`,
              controller.signal,
            );
            const rows = (body as { items?: unknown }).items;
            return Array.isArray(rows) ? rows.map(resource) : [];
          } catch {
            return [];
          }
        }),
      );
      if (current !== generation.current) return;
      const workspaces: Record<string, string> = {};
      for (const rows of workspaceResults) {
        for (const row of rows) {
          if (row.workspaceId) workspaces[row.workspaceId] = row.name;
        }
      }
      setScopes(validScopes);
      setOrgNames(names);
      setWorkspaceNames(workspaces);
      setPhase("ready");
    } catch {
      if (current !== generation.current) return;
      setScopes([]); setOrgNames({}); setWorkspaceNames({});
      setPhase("unavailable");
    }
  }, []);

  useEffect(() => {
    if (!open) return;
    setQuery("");
    void load();
    const timer = setTimeout(() => input.current?.focus(), 0);
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    const onPointer = (event: MouseEvent) => {
      if (root.current && event.target instanceof Node && !root.current.contains(event.target)) {
        setOpen(false);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    document.addEventListener("mousedown", onPointer);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("mousedown", onPointer);
    };
  }, [open, load]);

  useEffect(() => () => { ++generation.current; }, []);

  const options = scopes.flatMap((scope) => {
    if (scope.type === "platform" || !scope.organizationId) return [];
    if (scope.type === "organization") {
      const name = orgNames[scope.organizationId];
      if (!name) return [];
      return [{
        key: `organization:${scope.organizationId}`,
        label: name,
        kind: tx("Organization", "سازمان"),
        detail: "",
        to: `/organizations/${scope.organizationId}`,
      }];
    }
    if (!scope.workspaceId) return [];
    const orgName = orgNames[scope.organizationId] ?? "";
    const workspaceName = workspaceNames[scope.workspaceId];
    if (!workspaceName) return [];
    return [{
      key: `workspace:${scope.organizationId}:${scope.workspaceId}`,
      label: workspaceName,
      kind: tx("Workspace", "فضای کاری"),
      detail: orgName,
      to: `/organizations/${scope.organizationId}/workspaces/${scope.workspaceId}`,
    }];
  });
  const filtered = options.filter((option) =>
    `${option.label} ${option.detail}`.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()),
  );

  const parts = location.pathname.split("/").filter(Boolean);
  const currentOrg = parts[0] === "organizations" ? parts[1] : undefined;
  const currentWorkspace = parts[0] === "organizations" && parts[2] === "workspaces" ? parts[3] : undefined;
  const currentLabel = currentWorkspace
    ? (workspaceNames[currentWorkspace] ?? tx("Workspace context", "زمینهٔ فضای کاری"))
    : currentOrg
      ? (orgNames[currentOrg] ?? tx("Organization context", "زمینهٔ سازمان"))
      : tx("Management context", "زمینهٔ مدیریت");

  return (
    <div ref={root} className="relative">
      <Button
        type="button"
        variant="outline"
        size="sm"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={tx("Management context switcher", "تغییردهندهٔ زمینهٔ مدیریت")}
        onClick={() => setOpen(value => !value)}
      >
        <span className="max-w-36 truncate">{currentLabel}</span>
      </Button>
      {open ? (
        <div
          role="dialog"
          aria-label={tx("Management context switcher", "تغییردهندهٔ زمینهٔ مدیریت")}
          className="absolute end-0 top-full z-50 mt-2 w-[min(24rem,90vw)] rounded-panel border border-border bg-panel p-3 text-foreground shadow-xl"
        >
          <div className="space-y-1 pb-2">
            <p className="text-sm font-semibold">{tx("Change management context", "تغییر زمینهٔ مدیریت")}</p>
            <p className="text-xs text-muted-foreground">
              {tx("Management inspection only. Selecting a workspace never activates an operational context; operational requests still require authoritative per-request selection.", "فقط برای بررسی مدیریتی. انتخاب فضای کاری هرگز زمینهٔ عملیاتی را فعال نمی‌کند؛ درخواست‌های عملیاتی همچنان به انتخاب معتبر هر‌درخواستی نیاز دارند.")}
            </p>
          </div>
          <label className="block space-y-1 text-xs font-medium">
            {tx("Search authorized contexts", "جست‌وجوی زمینه‌های مجاز")}
            <Input ref={input} value={query} onChange={(event) => setQuery(event.target.value)} maxLength={128} placeholder={tx("Organization or workspace name", "نام سازمان یا فضای کاری")} />
          </label>
          <div className="mt-3 max-h-72 overflow-auto" role="listbox" aria-label={tx("Authorized contexts", "زمینه‌های مجاز")}>
            {phase === "loading" ? <p role="status" className="p-2 text-sm text-muted-foreground">{tx("Loading authorized contexts…", "در حال بارگذاری زمینه‌های مجاز…")}</p> : null}
            {phase === "unavailable" ? (
              <p role="alert" className="p-2 text-sm text-error">{tx("Authorized contexts are unavailable.", "زمینه‌های مجاز در دسترس نیستند.")}</p>
            ) : null}
            {phase === "ready" && !filtered.length ? (
              <p className="p-2 text-sm text-muted-foreground">{tx("No authorized management contexts match this search.", "هیچ زمینهٔ مدیریتی مجازی با این جست‌وجو مطابقت ندارد.")}</p>
            ) : null}
            {phase === "ready" ? filtered.map((option) => (
              <button
                key={option.key}
                type="button"
                role="option"
                aria-selected={location.pathname === option.to}
                className="flex w-full items-center justify-between gap-2 rounded-control px-2 py-2 text-start text-sm hover:bg-selection focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                onClick={() => { setOpen(false); navigate(option.to); }}
              >
                <span className="min-w-0">
                  <span className="block truncate font-medium">{option.label}</span>
                  {option.detail ? <span className="block truncate text-xs text-muted-foreground">{option.detail}</span> : null}
                </span>
                <Badge variant="outline">{option.kind}</Badge>
              </button>
            )) : null}
          </div>
        </div>
      ) : null}
    </div>
  );
}
