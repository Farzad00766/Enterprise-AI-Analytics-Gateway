import { useCallback, useEffect, useRef, useState, type ReactElement } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";
import { Badge, Button, CardContent, CardHeader, Input, SpotlightCard } from "@eaag/shared-ui";
import { ChevronRight, Plus } from "lucide-react";
import { LifecycleBadge, ManagementNote, ScopeAvatar } from "./presentation";
import { TimezoneSelect } from "../reference-data/TimezoneSelect";
import { PolicyReferencesEditor, parsePolicyReferences } from "./PolicyReferencesEditor";
import { PrincipalSelect } from "./PrincipalSelect";
import { HierarchyLoader, MAX_TREE_DEPTH, MAX_TREE_NODES, workspacePage, type WorkspacePage } from "./hierarchy-loader";

import { useSession } from "../identity/session";
import { Dialog } from "./Dialog";
import {
  availableActions,
  managementRequest,
  ManagementFailure,
  resource,
  type ManagedResource,
  type ManagementAction,
} from "./api";

type LoadPhase = "loading" | "ready" | "forbidden" | "unavailable" | "invalid" | "conflict";
type ResourcePhase = LoadPhase | "expired";
type NodeState = { node: ManagedResource; expanded: boolean; loaded: boolean; loading: boolean; children: ManagedResource[]; truncated: boolean };

function failurePhase(error: unknown): ResourcePhase {
  return error instanceof ManagementFailure ? error.kind : "unavailable";
}

function settledPhase(phase: ResourcePhase): LoadPhase {
  return phase === "expired" ? "unavailable" : phase;
}

function failureText(phase: ResourcePhase, tx: (en: string, fa: string) => string) {
  if (phase === "conflict") return tx("Revision conflict. Reload before editing.", "تعارض نسخه؛ پیش از ویرایش دوباره بارگذاری کنید.");
  if (phase === "forbidden") return tx("Resource unavailable or forbidden.", "منبع در دسترس نیست یا مجوز ندارید.");
  if (phase === "invalid") return tx("Validation failed.", "اعتبارسنجی ناموفق بود.");
  return tx("Backend unavailable or session expired.", "سرویس در دسترس نیست یا نشست منقضی شده است.");
}

function statusLabel(value: string, tx: (en: string, fa: string) => string) {
  if (value === "active") return tx("Active", "فعال");
  if (value === "suspended") return tx("Suspended", "تعلیق‌شده");
  if (value === "archived") return tx("Archived", "بایگانی");
  if (value === "blocked") return tx("Blocked", "مسدود");
  return value;
}

function reasonLabel(reason: string | null | undefined, tx: (en: string, fa: string) => string) {
  switch (reason) {
    case "organization_suspended": return tx("The owning organization is suspended.", "سازمان مالک تعلیق شده است.");
    case "workspace_suspended": return tx("This workspace is suspended.", "این فضای کاری تعلیق شده است.");
    case "workspace_archived": return tx("This workspace is archived.", "این فضای کاری بایگانی شده است.");
    case "ancestor_suspended": return tx("An ancestor workspace is suspended.", "یکی از فضاهای کاری والد تعلیق شده است.");
    case "ancestor_archived": return tx("An ancestor workspace is archived.", "یکی از فضاهای کاری والد بایگانی شده است.");
    case "hierarchy_invalid": return tx("Workspace hierarchy state is invalid and blocked.", "وضعیت سلسله‌مراتب فضای کاری نامعتبر و مسدود است.");
    default: return null;
  }
}

function effective(resourceValue: ManagedResource) {
  return resourceValue.effectiveStatus
    ?? (resourceValue.status === "active" ? "active" : "blocked");
}

export function WorkspaceDetailsView({ organizationId, workspaceId, compact = false }: { organizationId: string; workspaceId: string; compact?: boolean }) {
  const { i18n } = useTranslation();
  const { restore } = useSession();
  const fa = i18n.resolvedLanguage === "fa";
  const tx = useCallback((en: string, persian: string) => fa ? persian : en, [fa]);
  const [detail, setDetail] = useState<ManagedResource | null>(null);
  const [actions, setActions] = useState<ManagementAction[]>([]);
  const [phase, setPhase] = useState<LoadPhase>("loading");
  const [name, setName] = useState("");
  const [timezone, setTimezone] = useState("");
  const [policyRefs, setPolicyRefs] = useState("[]");
  const [pending, setPending] = useState(false);
  const [reload, setReload] = useState(0);
  const [confirming, setConfirming] = useState<"suspend" | "reactivate" | null>(null);
  const [operationError, setOperationError] = useState<string | null>(null);
  const [operationNotice, setOperationNotice] = useState<string | null>(null);
  const generation = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    const current = ++generation.current;
    setPhase("loading"); setDetail(null); setActions([]); setOperationError(null);
    const selector = new URLSearchParams({ organizationId, workspaceId });
    void Promise.all([
      managementRequest(`/api/v1/workspaces/${workspaceId}`, controller.signal),
      managementRequest(`/api/v1/management/actions?${selector}`, controller.signal),
      managementRequest("/api/v1/contexts", controller.signal),
    ]).then(([body, permitted]) => {
      if (current !== generation.current) return;
      const row = resource(body);
      if (row.organizationId !== organizationId || row.workspaceId !== workspaceId) {
        throw new ManagementFailure("invalid");
      }
      setActions(availableActions(permitted));
      setDetail(row);
      setName(row.name);
      const settings = row.settings as { businessTimezone: string | null; policyRefs: { resourceId: string; revision: string }[] };
      setTimezone(settings.businessTimezone ?? "");
      setPolicyRefs(JSON.stringify(settings.policyRefs));
      setPhase("ready");
    }).catch((error) => {
      if (controller.signal.aborted || current !== generation.current) return;
      setPhase(settledPhase(failurePhase(error)));
      if (error instanceof ManagementFailure && error.kind === "expired") void restore();
    });
    return () => { ++generation.current; controller.abort(); };
  }, [organizationId, workspaceId, reload, restore]);

  const mutate = async (path: string, method: string, body: object) => {
    if (pending) return;
    const controller = new AbortController();
    const current = generation.current;
    setPending(true); setOperationError(null); setOperationNotice(null);
    try {
      const result = await managementRequest(path, controller.signal, method, body);
      if (current !== generation.current) return;
      const updated = resource(result);
      if (updated.organizationId !== organizationId || updated.workspaceId !== workspaceId) {
        throw new ManagementFailure("invalid");
      }
      setDetail(updated); setName(updated.name);
      const settings = updated.settings as { businessTimezone: string | null; policyRefs: { resourceId: string; revision: string }[] };
      setTimezone(settings.businessTimezone ?? "");
      setPolicyRefs(JSON.stringify(settings.policyRefs));
      setConfirming(null);
      setOperationNotice(tx("Workspace updated.", "فضای کاری به‌روزرسانی شد."));
      setReload(value => value + 1);
    } catch (error) {
      if (controller.signal.aborted || current !== generation.current) return;
      setOperationError(failureText(failurePhase(error), tx));
      if (error instanceof ManagementFailure && error.kind === "expired") void restore();
    } finally {
      if (current === generation.current) setPending(false);
    }
  };

  if (phase !== "ready" || !detail) {
    return (
      <section className="space-y-4" aria-busy={phase === "loading"}>
        <Link className="text-sm underline" to={`/organizations/${organizationId}/workspaces`}>
          {tx("Back to Workspace Explorer", "بازگشت به کاوشگر فضاهای کاری")}
        </Link>
        {phase !== "loading" ? (
          <div role="alert" className="rounded-panel border border-error bg-error-bg p-4 text-sm">
            <p>{failureText(phase, tx)}</p>
            <Button className="mt-3" variant="outline" onClick={() => setReload(value => value + 1)}>
              {tx("Reload", "بارگذاری مجدد")}
            </Button>
          </div>
        ) : (
          <p role="status" className="text-sm text-muted-foreground">{tx("Loading workspace details…", "در حال بارگذاری جزئیات فضای کاری…")}</p>
        )}
      </section>
    );
  }

  const can = (action: ManagementAction) => actions.includes(action);
  const effectiveState = effective(detail);
  const blockedReason = reasonLabel(detail.blockingReason, tx);
  const isActive = detail.status === "active" && effectiveState === "active";
  const canSuspend = isActive && can("workspace.suspend");
  const canReactivate = detail.status === "suspended" && can("workspace.reactivate");
  const canUpdate = detail.status === "active" && effectiveState === "active" && can("workspace.update");
  const pathEntries = detail.path ?? [{ workspaceId, name: detail.name }];
  const parentEntry = detail.parentId
    ? pathEntries.find((entry) => entry.workspaceId === detail.parentId) : undefined;
  const Heading = compact ? "h2" : "h1";

  return (
    <section className="org-page space-y-4" aria-busy={pending}>
      <div className="org-heading">
        <ScopeAvatar workspace />
        <div className="org-heading-copy space-y-1">
          <Link className="text-sm underline" to={`/organizations/${organizationId}/workspaces`}>
            {tx("Workspace Explorer", "کاوشگر فضاهای کاری")}
          </Link>
          <Heading className="text-2xl font-bold">{detail.name}</Heading>
          <p className="text-sm text-muted-foreground">
            {tx("Workspace details and authorized lifecycle management.", "جزئیات فضای کاری و مدیریت چرخهٔ عمر مجاز.")}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <LifecycleBadge value={detail.status}>{statusLabel(detail.status, tx)}</LifecycleBadge>
          <LifecycleBadge value={effectiveState}>
            {tx("Effective", "اثربخش")}: {statusLabel(effectiveState, tx)}
          </LifecycleBadge>
        </div>
      </div>

      {operationError ? <div role="alert" className="rounded-panel border border-error bg-error-bg p-3 text-sm">{operationError}</div> : null}
      {operationNotice ? <div role="status" className="rounded-panel border border-success bg-success-bg p-3 text-sm text-success">{operationNotice}</div> : null}

      <SpotlightCard>
        <CardHeader className="org-card-header">
          <h2 className="text-base font-semibold">{tx("Hierarchy and lifecycle", "سلسله‌مراتب و چرخهٔ عمر")}</h2>
          <p className="text-sm text-muted-foreground">
            {tx("Resource ownership and permissions remain separate from workspace visibility.", "مالکیت منابع و مجوزها از نمایش فضای کاری جداست.")}
          </p>
        </CardHeader>
        <CardContent className="org-card-content space-y-3 text-sm">
          <nav aria-label={tx("Workspace hierarchy", "سلسله‌مراتب فضای کاری")} className="flex flex-wrap items-center gap-1">
            {pathEntries.map((entry, index) => (
              <span key={entry.workspaceId} className="flex items-center gap-1">
                {index > 0 ? <span aria-hidden>/</span> : null}
                {entry.workspaceId === workspaceId ? (
                  <span aria-current="page" className="font-medium">{entry.name}</span>
                ) : (
                  <Link className="underline" to={`/organizations/${organizationId}/workspaces/${entry.workspaceId}`}>
                    {entry.name}
                  </Link>
                )}
              </span>
            ))}
          </nav>
          {detail.pathRestricted ? (
            <p className="rounded-control border border-warning bg-warning-bg p-2 text-warning">
              {tx("Some ancestor workspace information is restricted in your current authority.", "برخی اطلاعات فضاهای کاری والد در اختیارات فعلی شما محدود است.")}
            </p>
          ) : null}
          <dl className="org-definition-grid grid gap-2">
            <div><dt className="text-muted-foreground">{tx("Parent workspace", "فضای کاری والد")}</dt><dd>{parentEntry?.name ?? (detail.parentId || detail.pathRestricted ? tx("Restricted", "محدود") : tx("Root workspace", "فضای کاری ریشه"))}</dd></div>
          </dl>
          <dl className="org-lifecycle-readout">
            <div><dt className="text-muted-foreground">{tx("Stored lifecycle", "چرخهٔ عمر ذخیره‌شده")}</dt><dd><LifecycleBadge value={detail.status}>{statusLabel(detail.status, tx)}</LifecycleBadge></dd></div>
            <div><dt className="text-muted-foreground">{tx("Effective lifecycle", "چرخهٔ عمر اثربخش")}</dt><dd><LifecycleBadge value={effectiveState}>{statusLabel(effectiveState, tx)}</LifecycleBadge></dd></div>
          </dl>
          {effectiveState === "blocked" && blockedReason ? (
            <p role="status" className="rounded-control border border-warning bg-warning-bg p-3 text-warning">{blockedReason}</p>
          ) : null}
          <div className="flex flex-wrap gap-2">
            {canSuspend ? <Button variant="destructive" size="sm" disabled={pending} onClick={() => setConfirming("suspend")}>{tx("Suspend workspace", "تعلیق فضای کاری")}</Button> : null}
            {canReactivate ? <Button variant="outline" size="sm" disabled={pending} onClick={() => setConfirming("reactivate")}>{tx("Reactivate workspace", "فعال‌سازی مجدد فضای کاری")}</Button> : null}
            <Button asChild variant="outline" size="sm">
              <Link to={`/organizations/${organizationId}/workspaces`}>{tx("Open Workspace Explorer", "باز کردن کاوشگر فضاهای کاری")}</Link>
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">
            {tx("Selecting a workspace for administrative inspection does not activate it as an operational context. Operational requests still use the backend's authoritative per-request context selection.", "انتخاب فضای کاری برای بررسی مدیریتی آن را به‌عنوان زمینهٔ عملیاتی فعال نمی‌کند. درخواست‌های عملیاتی همچنان از انتخاب زمینهٔ معتبر و هر‌درخواستی بک‌اند استفاده می‌کنند.")}
          </p>
        </CardContent>
      </SpotlightCard>

      {canUpdate ? (
        <SpotlightCard>
          <CardHeader className="org-card-header">
            <h2 className="text-base font-semibold">{tx("Workspace settings", "تنظیمات فضای کاری")}</h2>
            <p className="text-sm text-muted-foreground">{tx("Only current authorized settings are shown.", "فقط تنظیمات مجاز فعلی نمایش داده می‌شود.")}</p>
          </CardHeader>
          <CardContent className="org-card-content space-y-4">
            <form className="flex flex-wrap items-end gap-3" onSubmit={(event) => {
              event.preventDefault();
              let parsed: unknown;
              try { parsed = parsePolicyReferences(policyRefs); } catch { setOperationError(tx("Correct policy-reference JSON before saving.", "پیش از ذخیره JSON ارجاع سیاست را اصلاح کنید.")); return; }
              void mutate(`/api/v1/workspaces/${workspaceId}`, "PATCH", {
                version: detail.version,
                settings: { businessTimezone: timezone || null, policyRefs: parsed },
              });
            }}>
              <TimezoneSelect label={tx("Business timezone", "منطقهٔ زمانی کسب‌وکار")} value={timezone || null} allowUnset disabled={pending}
                onChange={next => setTimezone(next ?? "")} />
              <PolicyReferencesEditor value={policyRefs} disabled={pending} onChange={next => { setPolicyRefs(next); setOperationError(null); }} />
              <Button type="submit" disabled={pending}>{tx("Save settings", "ذخیرهٔ تنظیمات")}</Button>
            </form>
            <form className="flex flex-wrap items-end gap-3 border-t border-border pt-4" onSubmit={(event) => {
              event.preventDefault();
              void mutate(`/api/v1/workspaces/${workspaceId}`, "PATCH", { name, version: detail.version });
            }}>
              <label className="min-w-[14rem] flex-1 space-y-1.5 text-sm font-medium">
                {tx("Name", "نام")}
                <Input required maxLength={256} value={name} onChange={(event) => setName(event.target.value)} />
              </label>
              <Button type="submit" disabled={pending || !name.trim()}>{tx("Save name", "ذخیرهٔ نام")}</Button>
            </form>
          </CardContent>
        </SpotlightCard>
      ) : null}

      <details className="rounded-panel border border-border bg-panel p-4 text-sm">
        <summary className="cursor-pointer font-medium">{tx("Technical information", "اطلاعات فنی")}</summary>
        <dl className="mt-3 grid gap-2 sm:grid-cols-2">
          <div><dt className="text-muted-foreground">{tx("Organization identifier", "شناسهٔ سازمان")}</dt><dd dir="ltr" className="font-mono text-xs">{detail.organizationId}</dd></div>
          <div><dt className="text-muted-foreground">{tx("Workspace identifier", "شناسهٔ فضای کاری")}</dt><dd dir="ltr" className="font-mono text-xs">{workspaceId}</dd></div>
          <div><dt className="text-muted-foreground">{tx("Revision", "نسخه")}</dt><dd>{detail.version}</dd></div>
        </dl>
      </details>
      {compact ? <Button asChild variant="outline"><Link to={`/organizations/${organizationId}/workspaces/${workspaceId}`}>{tx("Open full details", "باز کردن جزئیات کامل")}</Link></Button> : null}

      <Dialog
        open={confirming !== null}
        title={confirming === "suspend" ? tx("Suspend workspace?", "تعلیق فضای کاری؟") : tx("Reactivate workspace?", "فعال‌سازی مجدد فضای کاری؟")}
        description={confirming === "suspend"
          ? tx("Descendant workspaces become operationally blocked without rewriting their stored states.", "فضاهای کاری فرزند بدون تغییر وضعیت ذخیره‌شده به‌صورت عملیاتی مسدود می‌شوند.")
          : tx("Only this workspace's stored lifecycle is reactivated. Suspended ancestors remain blocked.", "فقط چرخهٔ عمر ذخیره‌شدهٔ همین فضای کاری فعال می‌شود. والدهای تعلیق‌شده همچنان مسدود می‌مانند.")}
        onClose={() => { if (!pending) setConfirming(null); }}
        closeLabel={tx("Close", "بستن")}
        footer={<>
          <Button variant="outline" disabled={pending} onClick={() => setConfirming(null)}>{tx("Cancel", "انصراف")}</Button>
          <Button variant={confirming === "suspend" ? "destructive" : "default"} disabled={pending} onClick={() => {
            if (!confirming) return;
            void mutate(`/api/v1/workspaces/${workspaceId}/${confirming}`, "POST", { version: detail.version });
          }}>{confirming === "suspend" ? tx("Suspend", "تعلیق") : tx("Reactivate", "فعال‌سازی مجدد")}</Button>
        </>}
      >
        <p className="text-sm text-muted-foreground">{tx("Authorized lifecycle actions are revalidated by the backend.", "اقدامات مجاز چرخهٔ عمر دوباره توسط بک‌اند بررسی می‌شوند.")}</p>
      </Dialog>
    </section>
  );
}

export function WorkspaceExplorerView({ organizationId }: { organizationId: string }) {
  const { i18n } = useTranslation();
  const { restore } = useSession();
  const fa = i18n.resolvedLanguage === "fa";
  const tx = useCallback((en: string, persian: string) => fa ? persian : en, [fa]);
  const [actions, setActions] = useState<ManagementAction[]>([]);
  const [phase, setPhase] = useState<LoadPhase>("loading");
  const [roots, setRoots] = useState<ManagedResource[]>([]);
  const [nodes, setNodes] = useState<Record<string, NodeState>>({});
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [results, setResults] = useState<ManagedResource[] | null>(null);
  const [rootTruncated, setRootTruncated] = useState(false);
  const [reload, setReload] = useState(0);
  const [createParent, setCreateParent] = useState<ManagedResource | "root" | null>(null);
  const [newName, setNewName] = useState("");
  const [administratorId, setAdministratorId] = useState("");
  const [pending, setPending] = useState(false);
  const [operationError, setOperationError] = useState<string | null>(null);
  const [createdNotice, setCreatedNotice] = useState<string | null>(null);
  const [selectedWorkspaceId, setSelectedWorkspaceId] = useState<string | null>(null);
  const generation = useRef(0);
  const nodesRef = useRef(nodes);
  const loadedOrganization = useRef<string | null>(null);
  const loader = useRef<HierarchyLoader | null>(null);
  const expansion = useRef(0);
  const [expanding, setExpanding] = useState(false);
  const [progress, setProgress] = useState(0);
  const [refreshProblem, setRefreshProblem] = useState<string | null>(null);
  const receipt = useRef<{ id: string | null; parent: string | null } | null>(null);
  const creationLock = useRef(false);
  const refreshController = useRef<AbortController | null>(null);
  const treeContainer = useRef<HTMLDivElement>(null);
  const [focusWorkspaceId, setFocusWorkspaceId] = useState<string | null>(null);
  const [expansionNotice, setExpansionNotice] = useState<string | null>(null);

  useEffect(() => {
    if (!focusWorkspaceId) return;
    const element = Array.from(treeContainer.current?.querySelectorAll<HTMLButtonElement>("[data-workspace-select]") ?? [])
      .find(button => button.dataset.workspaceSelect === focusWorkspaceId);
    element?.focus({ preventScroll: true });
    setFocusWorkspaceId(null);
  }, [focusWorkspaceId, nodes, roots]);

  useEffect(() => {
    const controller = new AbortController();
    const current = ++generation.current;
    loader.current?.cancel();
    const changedOrganization = loadedOrganization.current !== organizationId;
    if (changedOrganization || !loader.current) loader.current = new HierarchyLoader(organizationId);
    loadedOrganization.current = organizationId;
    ++expansion.current; setExpanding(false); setProgress(0);
    refreshController.current?.abort(); receipt.current = null; setRefreshProblem(null);
    setPhase("loading"); setActions([]); setOperationError(null); setExpansionNotice(null); setResults(null);
    if (changedOrganization) {
      nodesRef.current = {}; setNodes({}); setRoots([]); setRootTruncated(false);
      setExpanded(new Set()); setSelectedWorkspaceId(null); setCreateParent(null);
      setNewName(""); setAdministratorId(""); setCreatedNotice(null); setPending(false);
    }
    const selector = new URLSearchParams({ organizationId });
    const workspaceQuery = `/api/v1/organizations/${organizationId}/workspaces?offset=0&limit=100&search=${encodeURIComponent(search)}${search.trim() ? "" : "&parentId=root"}`;
    void Promise.all([
      managementRequest("/api/v1/management/actions?" + selector, controller.signal),
      managementRequest(workspaceQuery, controller.signal),
    ]).then(([permitted, body]) => {
      if (current !== generation.current) return;
      setActions(availableActions(permitted));
      const page = workspacePage(body, organizationId, search.trim() ? undefined : null);
      const items = page.items;
      if (search.trim()) {
        setResults(items); setRootTruncated(false);
      } else {
        setRoots(items); setRootTruncated(page.truncated);
        const initialNodes = { ...nodesRef.current };
        for (const item of items) initialNodes[item.workspaceId!] = initialNodes[item.workspaceId!]
          ? { ...initialNodes[item.workspaceId!], node: item, loading: false }
          : { node: item, expanded: false, loaded: false, loading: false, children: [], truncated: false };
        nodesRef.current = initialNodes; setNodes(initialNodes);
      }
      setPhase("ready");
    }).catch((error) => {
      if (controller.signal.aborted || current !== generation.current) return;
      setPhase(settledPhase(failurePhase(error)));
      if (error instanceof ManagementFailure && error.kind === "expired") void restore();
    });
    return () => { ++generation.current; ++expansion.current; controller.abort(); loader.current?.cancel(); refreshController.current?.abort(); };
  }, [organizationId, search, reload, restore]);

  const applyChildren = (workspaceId: string, page: WorkspacePage, expand: boolean) => {
    const next = { ...nodesRef.current };
    if (!next[workspaceId]) return;
    const ancestors = new Set<string>();
    let ancestor: string | null | undefined = workspaceId;
    while (ancestor && ancestors.size <= MAX_TREE_DEPTH && !ancestors.has(ancestor)) {
      ancestors.add(ancestor); ancestor = next[ancestor]?.node.parentId;
    }
    if (page.items.some(item => ancestors.has(item.workspaceId!))) throw new ManagementFailure("invalid");
    const added = page.items.filter(item => !next[item.workspaceId!]).length;
    if (Object.keys(next).length + added > MAX_TREE_NODES) throw new ManagementFailure("unavailable");
    next[workspaceId] = { ...next[workspaceId], loaded: true, loading: false, expanded: expand,
      children: page.items, truncated: page.truncated };
    for (const item of page.items) {
      next[item.workspaceId!] = next[item.workspaceId!]
        ? { ...next[item.workspaceId!], node: item }
        : { node: item, expanded: false, loaded: false, loading: false, children: [], truncated: false };
    }
    nodesRef.current = next; setNodes(next);
    setExpanded(state => { const updated = new Set(state); if (expand) updated.add(workspaceId); else updated.delete(workspaceId); return updated; });
  };

  const loadChildren = async (workspaceId: string, bulk = false): Promise<WorkspacePage | null> => {
    const current = generation.current;
    const ticket = expansion.current;
    const existing = nodesRef.current[workspaceId];
    if (existing?.loaded) {
      const page = { items: existing.children, truncated: existing.truncated };
      applyChildren(workspaceId, page, !bulk || page.items.length > 0);
      return page;
    }
    nodesRef.current = { ...nodesRef.current, [workspaceId]: { ...nodesRef.current[workspaceId], loading: true } };
    setNodes(nodesRef.current);
    try {
      const page = await loader.current!.load(workspaceId);
      if (current !== generation.current || ticket !== expansion.current) return null;
      applyChildren(workspaceId, page, !bulk || page.items.length > 0);
      return page;
    } catch (error) {
      if (current !== generation.current || ticket !== expansion.current) return null;
      nodesRef.current = { ...nodesRef.current, [workspaceId]: { ...nodesRef.current[workspaceId], loading: false } };
      setNodes(nodesRef.current);
      if (error instanceof DOMException && error.name === "AbortError") return null;
      setOperationError(failureText(failurePhase(error), tx));
      if (error instanceof ManagementFailure && error.kind === "expired") { stopExpansion(); void restore(); }
      return null;
    }
  };

  const stopExpansion = (collapse = false) => {
    ++expansion.current; loader.current?.cancel(); setExpanding(false);
    const next = Object.fromEntries(Object.entries(nodesRef.current).map(([id, state]) =>
      [id, { ...state, loading: false, expanded: collapse ? false : state.expanded }]));
    nodesRef.current = next; setNodes(next);
    if (collapse) setExpanded(new Set()); // selection/loaded data/scroll deliberately retained
  };
  const expandAll = async () => {
    if (search || expanding || phase !== "ready") return;
    const ticket = ++expansion.current; const context = generation.current;
    setExpanding(true); setProgress(0); setOperationError(null); setExpansionNotice(null);
    const queue = roots.map(node => ({ id: node.workspaceId!, depth: 1 }));
    const seen = new Set<string>(); let completed = 0;
    try {
      while (queue.length && ticket === expansion.current && context === generation.current) {
        const batch = queue.splice(0, 2).filter(item => item.depth < MAX_TREE_DEPTH && !seen.has(item.id));
        for (const item of batch) seen.add(item.id);
        const pages = await Promise.all(batch.map(item => loadChildren(item.id, true)));
        if (ticket !== expansion.current || context !== generation.current) break;
        pages.forEach((page, index) => {
          completed++; setProgress(completed);
          if (page) queue.push(...page.items.map(node => ({ id: node.workspaceId!, depth: batch[index].depth + 1 })));
        });
        if (seen.size >= 128 || Object.keys(nodesRef.current).length >= MAX_TREE_NODES) {
          if (queue.length) setOperationError(tx("Expansion limit reached. Loaded branches are retained; refine your view.", "حد گسترش رسید. شاخه‌های بارگذاری‌شده حفظ شدند؛ نما را محدود کنید."));
          break;
        }
      }
    } finally {
      if (ticket === expansion.current && context === generation.current) {
        setExpanding(false);
        setExpansionNotice(tx(`Expansion finished after ${completed} branch reads; truncation and any failures are shown separately.`, `گسترش پس از بررسی ${completed} شاخه پایان یافت؛ محدودیت‌ها و خطاها جداگانه نمایش داده می‌شوند.`));
      }
    }
  };

  const toggle = (workspaceId: string) => {
    if (expanding) stopExpansion();
    const item = nodes[workspaceId];
    if (!item) return;
    if (item.expanded) {
      setSelectedWorkspaceId(workspaceId);
      setExpanded((state) => { const next = new Set(state); next.delete(workspaceId); return next; });
      nodesRef.current = { ...nodesRef.current, [workspaceId]: { ...nodesRef.current[workspaceId], expanded: false } };
      setNodes(nodesRef.current);
    } else if (!item.loaded) {
      void loadChildren(workspaceId);
    } else {
      setExpanded((state) => new Set(state).add(workspaceId));
      nodesRef.current = { ...nodesRef.current, [workspaceId]: { ...nodesRef.current[workspaceId], expanded: true } };
      setNodes(nodesRef.current);
    }
  };

  const identifier = /^[a-z][a-z0-9._-]{0,127}$/;

  const refreshCreated = async () => {
    const target = receipt.current;
    if (!target) return;
    refreshController.current?.abort();
    const controller = new AbortController(); refreshController.current = controller;
    const context = generation.current; const ticket = expansion.current;
    setRefreshProblem(null);
    try {
      let candidates: ManagedResource[];
      if (search || target.parent === null) {
        const body = await managementRequest(
          `/api/v1/organizations/${organizationId}/workspaces?offset=0&limit=100&search=${encodeURIComponent(search)}${search ? "" : "&parentId=root"}`,
          controller.signal,
        );
        if (context !== generation.current || controller.signal.aborted) return;
        const page = workspacePage(body, organizationId, search ? undefined : null);
        candidates = page.items;
        if (search) setResults(page.items);
        else {
          setRoots(page.items); setRootTruncated(page.truncated);
          const next = { ...nodesRef.current };
          for (const item of page.items) next[item.workspaceId!] = next[item.workspaceId!]
            ? { ...next[item.workspaceId!], node: item }
            : { node: item, expanded: false, loaded: false, loading: false, children: [], truncated: false };
          nodesRef.current = next; setNodes(next);
        }
      } else {
        loader.current!.invalidate(target.parent);
        const body = await managementRequest(
          `/api/v1/organizations/${organizationId}/workspaces?parentId=${encodeURIComponent(target.parent)}&offset=0&limit=100`,
          controller.signal,
        );
        if (context !== generation.current || controller.signal.aborted) return;
        const page = workspacePage(body, organizationId, target.parent);
        applyChildren(target.parent, page, ticket === expansion.current);
        candidates = page.items;
      }
      if (ticket !== expansion.current || target.id === null) {
        setCreatedNotice(tx("Workspace creation succeeded and the tree was refreshed; your selection was retained.", "ایجاد فضای کاری موفق بود و درخت تازه‌سازی شد؛ انتخاب شما حفظ شد."));
        return; // respect explicit collapse/cancel or an unverifiable creation receipt
      }
      if (!candidates.some(item => item.workspaceId === target.id)) {
        setCreatedNotice(tx("Workspace created. It is not visible in the current authorized/filter page; existing selection was retained.", "فضای کاری ایجاد شد؛ در صفحهٔ مجاز/فیلتر فعلی قابل مشاهده نیست. انتخاب قبلی حفظ شد."));
        return;
      }
      // Creation receipt is not read authority, even when the creator is named
      // administrator. Independently re-read before selecting the preview.
      try {
        const readable = resource(await managementRequest(`/api/v1/workspaces/${target.id}`, controller.signal));
        if (context !== generation.current || controller.signal.aborted || ticket !== expansion.current) return;
        if (readable.organizationId !== organizationId || readable.workspaceId !== target.id) throw new ManagementFailure("invalid");
        setSelectedWorkspaceId(target.id); setFocusWorkspaceId(target.id);
        setCreatedNotice(tx("Workspace created and selected.", "فضای کاری ایجاد و انتخاب شد."));
      } catch (failure) {
        if (controller.signal.aborted || context !== generation.current) return;
        if (failure instanceof ManagementFailure && failure.kind === "forbidden") {
          setCreatedNotice(tx("Workspace created. Details are not readable by your current account; selection was retained.", "فضای کاری ایجاد شد. حساب فعلی مجوز خواندن جزئیات را ندارد؛ انتخاب قبلی حفظ شد."));
        } else throw failure;
      }
    } catch (failure) {
      if (controller.signal.aborted || context !== generation.current) return;
      setRefreshProblem(tx("Creation succeeded, but refreshing the authorized tree/details failed. Retry refresh, not creation.", "ایجاد موفق بود، اما تازه‌سازی درخت/جزئیات مجاز ناموفق شد. تازه‌سازی را تکرار کنید، نه ایجاد را."));
      if (failure instanceof ManagementFailure && failure.kind === "expired") void restore();
    }
  };

  const create = async () => {
    const administrator = administratorId.trim();
    if (!createParent || !newName.trim() || !administrator || pending || creationLock.current) return;
    if (!identifier.test(administrator)) {
      setOperationError(failureText("invalid", tx));
      return;
    }
    const controller = new AbortController();
    const current = generation.current;
    const parent = createParent === "root" ? null : createParent.workspaceId!;
    stopExpansion();
    creationLock.current = true;
    let committed = false;
    setPending(true); setOperationError(null);
    try {
      const path = `/api/v1/organizations/${organizationId}/workspaces`;
      const body = createParent === "root"
        ? { name: newName.trim(), administratorId: administrator }
        : { name: newName.trim(), parentId: createParent.workspaceId, administratorId: administrator };
      const result = await managementRequest(path, controller.signal, "POST", body);
      if (current !== generation.current) return;
      committed = true;
      const created = resource(result);
      if (created.organizationId !== organizationId || !created.workspaceId || created.parentId !== parent) throw new ManagementFailure("invalid");
      setCreateParent(null); setNewName(""); setAdministratorId("");
      receipt.current = { id: created.workspaceId, parent };
      setCreatedNotice(tx(`Created "${created.name}". Refreshing the current view…`, `"${created.name}" ایجاد شد. در حال تازه‌سازی نمای فعلی…`));
      await refreshCreated();
    } catch (error) {
      if (controller.signal.aborted || current !== generation.current) return;
      if (committed) {
        setCreateParent(null); setNewName(""); setAdministratorId("");
        receipt.current = { id: null, parent };
        setCreatedNotice(tx("Workspace creation succeeded, but its response could not be verified. Do not submit creation again.", "ایجاد فضای کاری موفق بود، اما پاسخ آن قابل تأیید نیست. ایجاد را دوباره ارسال نکنید."));
        setRefreshProblem(tx("Refresh the authorized tree without repeating creation.", "درخت مجاز را بدون تکرار ایجاد تازه‌سازی کنید."));
        return;
      }
      setOperationError(failureText(failurePhase(error), tx));
      if (error instanceof ManagementFailure && error.kind === "expired") void restore();
    } finally {
      creationLock.current = false;
      if (current === generation.current) setPending(false);
    }
  };

  const canCreate = actions.includes("workspace.create");
  const visibleIds = new Set<string>();
  const collectVisible = (items: ManagedResource[], depth: number) => {
    if (depth > MAX_TREE_DEPTH) return;
    for (const item of items) {
      if (visibleIds.has(item.workspaceId!)) continue;
      visibleIds.add(item.workspaceId!);
      if (expanded.has(item.workspaceId!)) collectVisible(nodes[item.workspaceId!]?.children ?? [], depth + 1);
    }
  };
  collectVisible(roots, 1);
  const selectionVisible = selectedWorkspaceId !== null && visibleIds.has(selectedWorkspaceId);

  function renderTreeNode({ workspaceId, depth }: { workspaceId: string; depth: number }): ReactElement | null {
    const state = nodes[workspaceId];
    if (!state || depth >= MAX_TREE_DEPTH) return null;
    const isExpanded = expanded.has(workspaceId);
    const effectiveState = effective(state.node);
    return (
      <li key={workspaceId} role="treeitem" aria-level={depth + 1} aria-expanded={isExpanded} aria-selected={selectedWorkspaceId === workspaceId} aria-label={state.node.name} className="space-y-1">
        <div className="org-tree-row flex items-center gap-1 rounded-control" data-selected={selectedWorkspaceId === workspaceId} style={{ marginInlineStart: `${depth * 1}rem` }}>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            className="org-tree-disclosure"
            data-expanded={isExpanded}
            aria-label={isExpanded ? tx(`Collapse ${state.node.name}`, `جمع کردن ${state.node.name}`) : tx(`Expand ${state.node.name}`, `باز کردن ${state.node.name}`)}
            onClick={() => toggle(workspaceId)}
          >
            <span aria-hidden>{state.loading ? "…" : isExpanded ? "▾" : "▸"}</span>
          </Button>
          <button type="button" className="min-w-0 flex-1 truncate font-medium" data-workspace-select={workspaceId}
            tabIndex={selectedWorkspaceId === workspaceId || (!selectionVisible && roots[0]?.workspaceId === workspaceId) ? 0 : -1}
            onClick={() => setSelectedWorkspaceId(workspaceId)}>
            {state.node.name}
          </button>
          {state.node.pathRestricted ? <Badge variant="outline">{tx("Restricted ancestry", "تبار محدود")}</Badge> : null}
          <LifecycleBadge value={effectiveState}>{statusLabel(effectiveState, tx)}</LifecycleBadge>
          {canCreate ? (
            <Button type="button" variant="ghost" size="sm" onClick={() => { setNewName(""); setAdministratorId(""); setOperationError(null); setCreateParent(state.node); }}>
              {tx("Add child", "افزودن فرزند")}
            </Button>
          ) : null}
        </div>
        {isExpanded && state.loaded ? (
          state.children.length ? (
            <ul role="group" className="space-y-1">
              {state.children.map((child) => renderTreeNode({ workspaceId: child.workspaceId!, depth: depth + 1 }))}
            </ul>
          ) : (
            <p className="ps-10 text-xs text-muted-foreground">{tx("No child workspaces are visible.", "هیچ فضای کاری فرزندی قابل مشاهده نیست.")}</p>
          )
        ) : null}
        {isExpanded && state.loaded && state.truncated ? (
          <p role="status" className="ps-10 text-xs text-warning">{tx("Only the first 100 authorized child workspaces are shown; use search to locate others.", "فقط ۱۰۰ فضای کاری فرزند مجاز نخست نمایش داده می‌شود؛ برای یافتن بقیه از جست‌وجو استفاده کنید.")}</p>
        ) : null}
      </li>
    );
  }

  return (
    <section className="org-page space-y-4" aria-busy={pending || phase === "loading"}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <Link className="text-sm underline" to={`/organizations/${organizationId}`}>
            {tx("Organization details", "جزئیات سازمان")}
          </Link>
          <h1 className="text-2xl font-bold">{tx("Workspace Explorer", "کاوشگر فضاهای کاری")}</h1>
          <p className="text-sm text-muted-foreground">
            {tx("Inspect authorized hierarchy, effective lifecycle and child workspaces. Selecting a workspace is management inspection only.", "سلسله‌مراتب مجاز، چرخهٔ عمر اثربخش و فضاهای کاری فرزند را بررسی کنید. انتخاب فضای کاری فقط برای بررسی مدیریتی است.")}
          </p>
        </div>
        {canCreate ? (
          <Button onClick={() => { setNewName(""); setAdministratorId(""); setOperationError(null); setCreateParent("root"); }}><Plus size={16} aria-hidden />
            {tx("Create root workspace", "ایجاد فضای کاری ریشه")}
          </Button>
        ) : null}
      </div>

      {operationError && createParent === null ? <div role="alert" className="rounded-panel border border-error bg-error-bg p-3 text-sm">{operationError}</div> : null}
      {createdNotice ? <div role="status" className="rounded-panel border border-success bg-success-bg p-3 text-sm text-success">{createdNotice}</div> : null}
      {refreshProblem ? <div role="alert" className="rounded-panel border border-warning bg-warning-bg p-3 text-sm text-warning">
        <p>{refreshProblem}</p><Button variant="outline" size="sm" onClick={() => void refreshCreated()}>{tx("Retry tree refresh", "تلاش مجدد برای تازه‌سازی درخت")}</Button>
      </div> : null}
      {expanding ? <p role="status" className="text-sm">{tx(`Loaded ${progress} branches…`, `${progress} شاخه بارگذاری شد…`)}
        <Button size="sm" variant="ghost" onClick={() => stopExpansion()}>{tx("Cancel expansion", "لغو گسترش")}</Button></p> : null}
      {expansionNotice ? <p role="status" className="text-sm">{expansionNotice}</p> : null}

      <div className="org-explorer-layout">
      <div className="org-explorer-tree" ref={treeContainer}>
      <form className="flex flex-wrap items-end gap-3 bg-panel" onSubmit={(event) => {
        event.preventDefault(); if (!pending) setSearch(searchInput.trim());
      }}>
        <label className="min-w-[16rem] flex-1 space-y-1.5 text-sm font-medium">
          {tx("Search workspaces", "جست‌وجوی فضاهای کاری")}
          <Input maxLength={128} value={searchInput} disabled={pending} onChange={(event) => setSearchInput(event.target.value)} />
        </label>
        <Button type="submit" disabled={pending || phase === "loading"}>{tx("Search", "جست‌وجو")}</Button>
        {search ? <Button type="button" variant="outline" disabled={pending} onClick={() => { setSearchInput(""); setSearch(""); }}>{tx("Clear", "پاک کردن")}</Button> : null}
      </form>

      {phase !== "ready" ? (
        phase === "loading"
          ? <p role="status" className="text-sm text-muted-foreground">{tx("Loading workspace hierarchy…", "در حال بارگذاری سلسله‌مراتب فضاهای کاری…")}</p>
          : (
            <div role="alert" className="rounded-panel border border-error bg-error-bg p-4 text-sm">
              <p>{failureText(phase, tx)}</p>
              <Button className="mt-3" variant="outline" onClick={() => setReload(value => value + 1)}>{tx("Reload", "بارگذاری مجدد")}</Button>
            </div>
          )
      ) : search ? (
        <SpotlightCard>
          <CardHeader className="org-card-header">
            <h2 className="text-base font-semibold">{tx("Search results", "نتایج جست‌وجو")}</h2>
            <p className="text-sm text-muted-foreground">{tx("Authorized matches are shown as a list, not as an incomplete tree. Expand All and Collapse All are unavailable while searching; clear search to use hierarchy controls.", "نتایج مجاز به‌صورت فهرست نمایش داده می‌شوند، نه درخت ناقص. باز کردن و جمع کردن همه هنگام جست‌وجو در دسترس نیست؛ برای کنترل درخت جست‌وجو را پاک کنید.")}</p>
          </CardHeader>
          <CardContent className="org-card-content">
            {results && results.length ? (
              <ul className="space-y-2">
                {results.map((item) => (
                  <li key={item.workspaceId} className="rounded-control border border-border bg-panel p-3">
                    <Link className="font-medium underline" to={`/organizations/${organizationId}/workspaces/${item.workspaceId}`}>{item.name}</Link>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                      {item.path && item.path.length > 1 ? (
                        <span>{item.path.map((entry) => entry.name).join(" / ")}</span>
                      ) : null}
                      <Badge variant={effective(item) === "active" ? "success" : "warning"}>{statusLabel(effective(item), tx)}</Badge>
                    </div>
                  </li>
                ))}
              </ul>
            ) : <p className="text-sm text-muted-foreground">{tx("No authorized workspaces match this search.", "هیچ فضای کاری مجازی با این جست‌وجو مطابقت ندارد.")}</p>}
          </CardContent>
        </SpotlightCard>
      ) : (
        <SpotlightCard>
          <CardHeader className="org-card-header">
            <h2 className="text-base font-semibold">{tx("Root workspaces", "فضاهای کاری ریشه")}</h2>
            <div className="flex flex-wrap gap-2">
              <Button type="button" size="sm" variant="outline" disabled={expanding || !roots.length} onClick={() => void expandAll()}>{tx("Expand All", "باز کردن همه")}</Button>
              <Button type="button" size="sm" variant="outline" onClick={() => stopExpansion(true)}>{tx("Collapse All", "جمع کردن همه")}</Button>
            </div>
            <p className="text-sm text-muted-foreground">{tx("Loaded lazily from authorized hierarchy endpoints; no fabricated nodes or counts.", "به‌صورت تدریجی از نقاط پایانی مجاز سلسله‌مراتب بارگذاری می‌شود؛ بدون گره یا شمارش ساختگی.")}</p>
          </CardHeader>
          <CardContent className="org-card-content">
            {rootTruncated ? (
              <p role="status" className="mb-2 rounded-control border border-warning bg-warning-bg p-2 text-xs text-warning">
                {tx("Only the first 100 authorized root workspaces are shown; use search to locate others without treating this page as complete.", "فقط ۱۰۰ فضای کاری ریشهٔ مجاز نخست نمایش داده می‌شود؛ برای یافتن بقیه از جست‌وجو استفاده کنید و این صفحه را کامل فرض نکنید.")}
              </p>
            ) : null}
            {roots.length ? (
              <ul role="tree" aria-label={tx("Workspace hierarchy", "سلسله‌مراتب فضاهای کاری")} className="space-y-1"
                onKeyDown={(event) => {
                  const target = event.target instanceof HTMLElement ? event.target.closest<HTMLButtonElement>("button[data-workspace-select]") : null;
                  if (!target) return;
                  const buttons = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>("button[data-workspace-select]"));
                  const index = buttons.indexOf(target);
                  const next = event.key === "Home" ? 0 : event.key === "End" ? buttons.length - 1
                    : event.key === "ArrowDown" ? Math.min(buttons.length - 1, index + 1)
                    : event.key === "ArrowUp" ? Math.max(0, index - 1) : -1;
                  if (next >= 0) {
                    event.preventDefault(); buttons[next]?.focus(); setSelectedWorkspaceId(buttons[next]?.dataset.workspaceSelect ?? null); return;
                  }
                  const id = target.dataset.workspaceSelect!;
                  const rtl = target.closest("[dir]")?.getAttribute("dir") === "rtl";
                  if (event.key === (rtl ? "ArrowLeft" : "ArrowRight") && !expanded.has(id)) { event.preventDefault(); toggle(id); }
                  if (event.key === (rtl ? "ArrowRight" : "ArrowLeft")) {
                    event.preventDefault();
                    if (expanded.has(id)) toggle(id);
                    else {
                      const parent = target.closest('[role="treeitem"]')?.parentElement?.closest('[role="treeitem"]')?.querySelector<HTMLButtonElement>("button[data-workspace-select]");
                      if (parent) { parent.focus(); setSelectedWorkspaceId(parent.dataset.workspaceSelect ?? null); }
                    }
                  }
                }}>
                {roots.map((item) => renderTreeNode({ workspaceId: item.workspaceId!, depth: 0 }))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">{tx("No authorized root workspaces are visible.", "هیچ فضای کاری ریشهٔ مجازی قابل مشاهده نیست.")}</p>
            )}
          </CardContent>
        </SpotlightCard>
      )}
      </div>
      <aside className="org-preview" aria-label={tx("Workspace preview", "پیش‌نمایش فضای کاری")}>
        {selectedWorkspaceId ? <WorkspaceDetailsView key={`${organizationId}:${selectedWorkspaceId}`} organizationId={organizationId} workspaceId={selectedWorkspaceId} compact /> : (
          <div className="org-preview-empty">
            <ScopeAvatar workspace />
            <h2 className="text-base font-semibold text-foreground">{tx("Select a workspace", "یک فضای کاری انتخاب کنید")}</h2>
            <p>{tx("Choose a visible node to inspect its authorized path, stored and effective lifecycle, and settings.", "برای بررسی مسیر مجاز، چرخهٔ عمر ذخیره‌شده و اثربخش و تنظیمات، یک گرهٔ قابل مشاهده را انتخاب کنید.")}</p>
            <ChevronRight className="rtl:rotate-180" size={20} aria-hidden />
          </div>
        )}
      </aside>
      </div>
      <ManagementNote>{tx("Workspace visibility is not permission inheritance. Membership, approvals and Policy remain enforced by the backend.", "نمایش فضای کاری به معنای ارث‌بری مجوز نیست. عضویت، تأییدها و سیاست همچنان در بک‌اند اعمال می‌شوند.")}</ManagementNote>

      <Dialog
        open={createParent !== null}
        title={createParent === "root" ? tx("Create root workspace", "ایجاد فضای کاری ریشه") : tx("Create child workspace", "ایجاد فضای کاری فرزند")}
        description={createParent === "root"
          ? tx("A root workspace belongs directly to this organization.", "فضای کاری ریشه مستقیماً به این سازمان تعلق دارد.")
          : createParent
            ? tx(`Parent: ${createParent.name}`, `والد: ${createParent.name}`)
            : undefined}
        onClose={() => { if (!pending) setCreateParent(null); }}
        closeLabel={tx("Close", "بستن")}
        footer={<>
          <Button variant="outline" disabled={pending} onClick={() => setCreateParent(null)}>{tx("Cancel", "انصراف")}</Button>
          <Button disabled={pending || !newName.trim() || !administratorId.trim()} onClick={() => void create()}>{tx("Create workspace", "ایجاد فضای کاری")}</Button>
        </>}
      >
        <form className="space-y-3" onSubmit={(event) => { event.preventDefault(); void create(); }}>
          <label className="block space-y-1.5 text-sm font-medium">
            {tx("Workspace name", "نام فضای کاری")}
            <Input required maxLength={256} value={newName} onChange={(event) => setNewName(event.target.value)} />
          </label>
          <PrincipalSelect key={organizationId} organizationId={organizationId} value={administratorId} onChange={setAdministratorId} disabled={pending} />
          {operationError ? <p role="alert" className="text-sm text-error">{operationError}</p> : null}
          <div className="space-y-1 text-xs text-muted-foreground">
            <p>
              {tx(
                "Explicitly select an active human organization member. Discovery is not operator approval; approval is independently revalidated on creation.",
                "یک عضو انسانی فعال سازمان را صریحاً انتخاب کنید. جست‌وجو به معنای تأیید اپراتور نیست؛ تأیید هنگام ایجاد دوباره بررسی می‌شود.",
              )}
            </p>
            <p>
              {tx(
                "The backend revalidates current workspace.create authority and the operator-bound approval, then atomically creates the workspace, the initial Workspace membership and a fixed self-scoped workspace administrator role. No organization role, ancestor, sibling or implicit descendant access is granted.",
                "بک‌اند اختیار فعلی workspace.create و تأیید متصل به اپراتور را دوباره بررسی می‌کند و سپس فضای کاری، عضویت اولیهٔ آن و یک نقش ثابت مدیر فضای کاری با دامنهٔ خود فضای کاری را به‌صورت اتمیک ایجاد می‌کند. هیچ نقش سازمانی، والد، هم‌سطح یا دسترسی ضمنی فرزند اعطا نمی‌شود.",
              )}
            </p>
          </div>
        </form>
      </Dialog>
    </section>
  );
}

export function WorkspaceRoute() {
  const { organizationId, workspaceId } = useParams();
  if (!organizationId) return null;
  return workspaceId
    ? <WorkspaceDetailsView key={`${organizationId}:${workspaceId}`} organizationId={organizationId} workspaceId={workspaceId} />
    : <WorkspaceExplorerView key={organizationId} organizationId={organizationId} />;
}
