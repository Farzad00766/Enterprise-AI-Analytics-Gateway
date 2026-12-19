import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { Button, Card, CardContent } from "@eaag/shared-ui";
import { DataGrid, type ColumnDef } from "@eaag/shared-ui/velora-catalogue";
import { useSession } from "../identity/session";
import { availableActions, managementRequest, ManagementFailure, resource, tenantScope, type ManagedResource, type ManagementAction, type TenantScope } from "./api";

/** Route/session key remounts every scoped view, discarding forms, rows and requests. */
export function OrganizationsPage() {
  const { pathname } = useLocation();
  const { account } = useSession();
  return <ManagementView key={`${account?.principalId}:${pathname}`} />;
}
function ManagementView() {
  const { organizationId, workspaceId } = useParams();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { restore } = useSession();
  const { i18n } = useTranslation();
  const fa = i18n.resolvedLanguage === "fa";
  const text = (en: string, persian: string) => fa ? persian : en;
  const [rows, setRows] = useState<ManagedResource[]>([]);
  const [detail, setDetail] = useState<ManagedResource | null>(null);
  const [contexts, setContexts] = useState<TenantScope[]>([]);
  const [phase, setPhase] = useState("loading");
  const [name, setName] = useState("");
  const [timezone, setTimezone] = useState("UTC");
  const [locale, setLocale] = useState("en");
  const [retention, setRetention] = useState("");
  const [locality, setLocality] = useState("");
  const [policyRefs, setPolicyRefs] = useState("[]");
  const [administratorId, setAdministratorId] = useState("");
  const [version, setVersion] = useState(0);
  const [pending, setPending] = useState(false);
  const [offset, setOffset] = useState(0);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [actions, setActions] = useState<ManagementAction[]>([]);
  const generation = useRef(0);
  const operation = useRef<AbortController | null>(null);
  const listing = pathname === "/organizations" || pathname.endsWith("/workspaces");
  const base = workspaceId ? `/api/v1/workspaces/${workspaceId}` : "/api/v1" + pathname;
  useEffect(() => {
    const controller = new AbortController();
    const current = ++generation.current;
    setRows([]); setDetail(null); setContexts([]); setActions([]); setPhase("loading");
    const selector = new URLSearchParams();
    if (organizationId) selector.set("organizationId", organizationId);
    if (workspaceId) selector.set("workspaceId", workspaceId);
    void Promise.all([
      managementRequest(base + (listing ? `?offset=${offset}&limit=25&search=${encodeURIComponent(search)}` : ""), controller.signal),
      managementRequest("/api/v1/contexts", controller.signal),
      managementRequest("/api/v1/management/actions" + (selector.size ? `?${selector}` : ""), controller.signal),
    ]).then(([body, available, permitted]) => {
      if (current !== generation.current) return;
      const contextItems = (available as { items?: unknown }).items;
      if (!Array.isArray(contextItems)) throw new ManagementFailure("invalid");
      const validatedContexts = contextItems.map(tenantScope);
      setContexts(validatedContexts);
      setActions(availableActions(permitted));
      if (listing) {
        const page = body as { items?: unknown; total?: unknown };
        if (!Array.isArray(page.items) || !Number.isSafeInteger(page.total) || Number(page.total) < 0) throw new ManagementFailure("invalid");
        const resources = page.items.map(resource);
        if (resources.some(row => organizationId
          ? row.organizationId !== organizationId || !row.workspaceId
          : row.workspaceId !== undefined)) throw new ManagementFailure("invalid");
        setRows(resources); setTotal(Number(page.total));
      } else {
        const row = resource(body);
        if (row.organizationId !== organizationId || row.workspaceId !== workspaceId) throw new ManagementFailure("invalid");
        setDetail(row); setName(row.name);
        if (row.workspaceId) {
          const s = row.settings as { businessTimezone: string | null; policyRefs: { resourceId: string; revision: string }[] };
          setTimezone(s.businessTimezone ?? ""); setPolicyRefs(JSON.stringify(s.policyRefs));
        } else {
          const s = row.settings as { businessTimezone: string; locale: string; retentionPolicyRef: string | null; localityPolicyRef: string | null };
          setTimezone(s.businessTimezone); setLocale(s.locale);
          setRetention(s.retentionPolicyRef ?? ""); setLocality(s.localityPolicyRef ?? "");
        }
      }
      setPhase("ready");
    }).catch(error => {
      if (controller.signal.aborted || current !== generation.current) return;
      setRows([]); setDetail(null); setContexts([]); setActions([]);
      setPhase(error instanceof ManagementFailure ? error.kind : "unavailable");
      if (error instanceof ManagementFailure && error.kind === "expired") void restore();
    });
    return () => { ++generation.current; controller.abort(); operation.current?.abort(); };
  }, [base, listing, offset, search, version, organizationId, workspaceId, restore]);
  const mutate = async (path: string, method: string, body: object) => {
    if (pending) return;
    const controller = new AbortController();
    operation.current = controller;
    const current = generation.current;
    setPending(true);
    try {
      await managementRequest(path, controller.signal, method, body);
      if (current !== generation.current) return;
      setName(""); setAdministratorId(""); setVersion(v => v + 1);
    } catch (error) {
      if (controller.signal.aborted || current !== generation.current) return;
      setActions([]);
      setPhase(error instanceof ManagementFailure ? error.kind : "unavailable");
      if (error instanceof ManagementFailure && error.kind === "expired") void restore();
    } finally { if (current === generation.current) setPending(false); }
  };
  const detailsSettings = () => workspaceId
    ? { businessTimezone: timezone || null, policyRefs: JSON.parse(policyRefs) }
    : {
      businessTimezone: timezone, locale,
      retentionPolicyRef: retention || null, localityPolicyRef: locality || null,
    };
  const columns: ColumnDef<ManagedResource, unknown>[] = [
    { accessorKey: "name", header: text("Name", "نام"), cell: ({ row }) => <Link className="underline" to={`/organizations/${row.original.organizationId}${row.original.workspaceId ? `/workspaces/${row.original.workspaceId}` : ""}`}>{row.original.name}</Link> },
    { accessorKey: "status", header: text("Status", "وضعیت"), cell: ({ row }) => row.original.status === "active" ? text("Active", "فعال") : row.original.status === "suspended" ? text("Suspended", "تعلیق‌شده") : text("Archived", "بایگانی") },
    { accessorKey: "version", header: text("Revision", "نسخه") },
  ];
  const organizations = contexts.filter(s => s.type === "organization");
  const workspaces = contexts.filter(s => s.type === "workspace" && s.organizationId === organizationId);
  const can = (action: ManagementAction) => actions.includes(action);
  const canUpdate = can(workspaceId ? "workspace.update" : "organization.update");
  const canCreate = can(organizationId ? "workspace.create" : "organization.create");
  return <section className="space-y-4" aria-busy={pending || phase === "loading"}>
    <h1 className="text-2xl font-bold">{workspaceId ? text("Workspace details", "جزئیات فضای کاری") : organizationId ? text("Organization", "سازمان") : text("Organizations", "سازمان‌ها")}</h1>
    <nav className="flex flex-wrap gap-3" aria-label={text("Current context", "زمینهٔ جاری")}>
      <Link to="/organizations">{text("Organizations", "سازمان‌ها")}</Link>
      <label>{text("Organization context", "زمینهٔ سازمان")}<select className="ms-2 border border-border bg-panel p-2" value={organizationId ?? ""} onChange={event => navigate(event.target.value ? `/organizations/${event.target.value}` : "/organizations")}>
        <option value="">{text("Select organization", "انتخاب سازمان")}</option>
        {organizations.map(s => <option key={s.organizationId} value={s.organizationId}>{s.organizationId}</option>)}
      </select></label>
      {organizationId && <label>{text("Workspace context", "زمینهٔ فضای کاری")}<select className="ms-2 border border-border bg-panel p-2" value={workspaceId ?? ""} onChange={event => navigate(`/organizations/${organizationId}/workspaces${event.target.value ? `/${event.target.value}` : ""}`)}>
        <option value="">{text("Workspaces", "فضاهای کاری")}</option>
        {workspaces.map(s => <option key={s.workspaceId} value={s.workspaceId}>{s.workspaceId}</option>)}
      </select></label>}
    </nav>
    <p>{text("Current context", "زمینهٔ جاری")}: {workspaceId ?? organizationId ?? text("Platform discovery", "کاوش سکو")}</p>
    {phase !== "ready" && <div role={phase === "loading" ? "status" : "alert"}>
      {phase === "loading" ? text("Loading…", "در حال بارگذاری…") : phase === "conflict" ? text("Revision conflict. Reload before editing.", "تعارض نسخه؛ پیش از ویرایش دوباره بارگذاری کنید.") : phase === "forbidden" ? text("Resource unavailable or forbidden.", "منبع در دسترس نیست یا مجوز ندارید.") : phase === "invalid" ? text("Validation failed.", "اعتبارسنجی ناموفق بود.") : text("Backend unavailable or session expired.", "سرویس در دسترس نیست یا نشست منقضی شده است.")}
      {phase !== "loading" && <Button onClick={() => setVersion(v => v + 1)}>{text("Reload", "بارگذاری مجدد")}</Button>}
    </div>}
    {phase === "ready" && <>
      {listing ? <>
        <form className="flex items-end gap-2" onSubmit={event => {
          event.preventDefault(); setOffset(0); setSearch(searchInput);
        }}>
          <label>{text("Search permitted resources", "جست‌وجوی منابع مجاز")}
            <input className="block rounded-control border border-border bg-panel p-2" maxLength={128} value={searchInput} onChange={(event: ChangeEvent<HTMLInputElement>) => setSearchInput(event.target.value)} />
          </label>
          <Button type="submit" disabled={pending}>{text("Search", "جست‌وجو")}</Button>
        </form>
        <DataGrid data={rows} columns={columns} searchable={false} locale={fa ? "fa-IR" : "en-US"} getRowId={row => row.workspaceId ?? row.organizationId}
          messages={fa ? {
            filterBy: "فیلتر بر اساس {title}", selected: "{count} انتخاب‌شده", clearFilter: "پاک‌کردن فیلتر",
            selectAll: "انتخاب همهٔ ردیف‌های صفحه", selectRow: "انتخاب ردیف {count}",
            reset: "بازنشانی", columns: "ستون‌ها", showColumns: "نمایش ستون‌ها", clear: "پاک‌کردن",
            loading: "در حال بارگذاری…", noResults: "نتیجه‌ای نیست", rowsPerPage: "ردیف در صفحه",
            range: "{first} تا {last} از {total}", page: "صفحهٔ {page} از {total}",
            firstPage: "صفحهٔ نخست", previousPage: "صفحهٔ قبلی", nextPage: "صفحهٔ بعدی", lastPage: "صفحهٔ آخر",
          } : undefined} />
        <div className="flex gap-2"><Button disabled={!offset || pending} onClick={() => setOffset(v => Math.max(0, v - 25))}>{text("Previous", "قبلی")}</Button><span>{new Intl.NumberFormat(fa ? "fa" : "en").format(total)}</span><Button disabled={offset + 25 >= total || pending} onClick={() => setOffset(v => v + 25)}>{text("Next", "بعدی")}</Button></div>
      </> : detail && <Card><CardContent className="space-y-3 pt-4">
        <h2 className="text-xl">{detail.name}</h2><p>{detail.status === "active" ? text("Active", "فعال") : text("Suspended context; management recovery only.", "زمینه تعلیق شده؛ فقط بازیابی مدیریتی مجاز است.")}</p>
        {!workspaceId && <Link to={`/organizations/${organizationId}/workspaces`}>{text("Workspaces", "فضاهای کاری")}</Link>}
        {can(detail.workspaceId
          ? detail.status === "active" ? "workspace.suspend" : "workspace.reactivate"
          : detail.status === "active" ? "organization.suspend" : "organization.reactivate") &&
          <Button disabled={pending || detail.status === "archived"} onClick={() => void mutate(base + (detail.status === "active" ? "/suspend" : "/reactivate"), "POST", { version: detail.version })}>{detail.status === "active" ? text("Suspend", "تعلیق") : text("Reactivate", "فعال‌سازی مجدد")}</Button>}
      </CardContent></Card>}
      {!listing && detail && canUpdate && detail.status === "active" && <form className="flex flex-wrap items-end gap-3" onSubmit={event => {
        event.preventDefault();
        let parsed: unknown;
        try { parsed = detailsSettings(); } catch { setPhase("invalid"); return; }
        void mutate(base, "PATCH", { version: detail.version, settings: parsed });
      }}>
        <label>{text("Business timezone", "منطقهٔ زمانی کسب‌وکار")}<input className="block rounded-control border border-border bg-panel p-2" required={!workspaceId} value={timezone} onChange={event => setTimezone(event.target.value)} /></label>
        {workspaceId ? <label>{text("Policy references (JSON)", "ارجاعات سیاست (JSON)")}<textarea className="block rounded-control border border-border bg-panel p-2" required value={policyRefs} onChange={event => setPolicyRefs(event.target.value)} /></label> : <>
          <label>{text("Locale", "زبان")}<input className="block rounded-control border border-border bg-panel p-2" required value={locale} onChange={event => setLocale(event.target.value)} /></label>
          <label>{text("Retention policy reference", "ارجاع سیاست نگهداشت")}<input className="block rounded-control border border-border bg-panel p-2" value={retention} onChange={event => setRetention(event.target.value)} /></label>
          <label>{text("Locality policy reference", "ارجاع سیاست محلی")}<input className="block rounded-control border border-border bg-panel p-2" value={locality} onChange={event => setLocality(event.target.value)} /></label>
        </>}
        <Button type="submit" disabled={pending}>{text("Save settings", "ذخیرهٔ تنظیمات")}</Button>
      </form>}
      {(listing ? canCreate : canUpdate) && <form className="flex flex-wrap items-end gap-3" onSubmit={event => {
        event.preventDefault();
        void mutate(base, listing ? "POST" : "PATCH", listing ? { name, ...(!organizationId ? { administratorId } : {}) } : { name, version: detail?.version });
      }}>
        <label>{text("Name", "نام")}<input className="block rounded-control border border-border bg-panel p-2" required maxLength={256} value={name} onChange={event => setName(event.target.value)} /></label>
        {listing && !organizationId && <label>{text("Operator-approved administrator ID", "شناسهٔ مدیر تأییدشده توسط اپراتور")}<input className="block rounded-control border border-border bg-panel p-2" required pattern="[a-z][a-z0-9._-]{0,127}" value={administratorId} onChange={event => setAdministratorId(event.target.value)} /></label>}
        <Button type="submit" disabled={pending || !name.trim() || (!!detail && detail.status !== "active")}>{listing ? text("Create", "ایجاد") : text("Save name", "ذخیرهٔ نام")}</Button>
      </form>}
    </>}
  </section>;
}
