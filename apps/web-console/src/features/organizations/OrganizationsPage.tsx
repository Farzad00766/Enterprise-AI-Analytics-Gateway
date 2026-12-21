import { useCallback, useEffect, useRef, useState, type ChangeEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useParams, useSearchParams } from "react-router-dom";
import { Button, CardContent, CardHeader, Input, Select, SelectContent, SelectItem, SelectTrigger, SelectValue, SpotlightCard } from "@eaag/shared-ui";
import { DataGrid, type ColumnDef } from "@eaag/shared-ui/velora-catalogue";
import { Plus, Search } from "lucide-react";
import { LifecycleBadge, ManagementNote, ScopeAvatar } from "./presentation";
import { TimezoneSelect } from "../reference-data/TimezoneSelect";
import { useSession } from "../identity/session";
import { Dialog } from "./Dialog";
import { WorkspaceRoute } from "./WorkspaceExplorer";
import {
  availableActions,
  managementRequest,
  organizationCreationReceipt,
  ManagementFailure,
  resource,
  tenantScope,
  type ManagedResource,
  type ManagementAction,
  type TenantScope,
  type OrganizationCreationReceipt,
} from "./api";

type Phase = "loading" | "ready" | "conflict" | "forbidden" | "invalid" | "unavailable";
type ResourcePhase = Phase | "expired";

function failurePhase(error: unknown): ResourcePhase {
  return error instanceof ManagementFailure ? error.kind : "unavailable";
}

function failureText(phase: ResourcePhase, tx: (en: string, fa: string) => string) {
  if (phase === "loading") return tx("Loading…", "در حال بارگذاری…");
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

function effectiveStatus(row: ManagedResource) {
  return row.effectiveStatus ?? (row.status === "active" ? "active" : "blocked");
}

function CreateOrganizationDialog({
  open,
  onClose,
  onCreated,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: (organization: OrganizationCreationReceipt["organization"]) => void;
}) {
  const { i18n } = useTranslation();
  const { account } = useSession();
  const fa = i18n.resolvedLanguage === "fa";
  const tx = useCallback((en: string, persian: string) => fa ? persian : en, [fa]);
  const [step, setStep] = useState(0);
  const [name, setName] = useState("");
  const [administratorId, setAdministratorId] = useState("");
  const [pending, setPending] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const generation = useRef(0);

  useEffect(() => {
    if (!open) return;
    setStep(0); setName(""); setAdministratorId(""); setPending(false); setProblem(null);
    return () => { ++generation.current; };
  }, [open]);

  const submit = async () => {
    if (pending) return;
    const controller = new AbortController();
    const current = generation.current;
    setPending(true); setProblem(null);
    try {
      const body = await managementRequest("/api/v1/organizations", controller.signal, "POST", {
        name: name.trim(), administratorId: administratorId.trim(),
      });
      if (current !== generation.current) return;
      onCreated(organizationCreationReceipt(body).organization);
    } catch (error) {
      if (controller.signal.aborted || current !== generation.current) return;
      setProblem(failureText(failurePhase(error), tx));
    } finally {
      if (current === generation.current) setPending(false);
    }
  };

  return (
    <Dialog
      open={open}
      title={tx("Create organization", "ایجاد سازمان")}
      description={tx("Three short steps. The backend enforces operator approval and atomic initial administration.", "سه مرحلهٔ کوتاه. بک‌اند تأیید اپراتور و راه‌اندازی اولیهٔ اتمیک را اعمال می‌کند.")}
      onClose={() => { if (!pending) onClose(); }}
      closeLabel={tx("Close", "بستن")}
      footer={<>
        {step > 0 ? <Button type="button" variant="outline" disabled={pending} onClick={() => setStep(value => value - 1)}>{tx("Back", "بازگشت")}</Button> : null}
        {step < 2 ? (
          <Button type="button" disabled={pending || (step === 0 ? !name.trim() : !administratorId.trim())} onClick={() => setStep(value => value + 1)}>{tx("Next", "بعدی")}</Button>
        ) : (
          <Button type="button" disabled={pending || !name.trim() || !administratorId.trim()} onClick={() => void submit()}>{tx("Confirm and create", "تأیید و ایجاد")}</Button>
        )}
      </>}
    >
      <ol className="org-stepper" aria-label={tx("Creation steps", "مراحل ایجاد")}>
        {[tx("General information", "اطلاعات کلی"), tx("Initial administrator", "مدیر اولیه"), tx("Review", "بازبینی")].map((label, index) => (
          <li key={label} aria-current={index === step ? "step" : undefined}>
            <span>{index + 1}</span><span>{label}</span>
          </li>
        ))}
      </ol>
      {problem ? <div role="alert" className="rounded-panel border border-error bg-error-bg p-3 text-sm">{problem}</div> : null}
      {step === 0 ? (
        <form className="space-y-2" onSubmit={(event) => { event.preventDefault(); if (name.trim()) setStep(1); }}>
          <label className="block space-y-1.5 text-sm font-medium">
            {tx("Organization name", "نام سازمان")}
            <Input autoFocus required maxLength={256} value={name} onChange={(event: ChangeEvent<HTMLInputElement>) => setName(event.target.value)} />
          </label>
          <p className="text-xs text-muted-foreground">{tx("A Default Workspace is created atomically with the organization. Its identifier is generated by the backend.", "یک فضای کاری پیش‌فرض به‌صورت اتمیک با سازمان ایجاد می‌شود. شناسهٔ آن توسط بک‌اند تولید می‌شود.")}</p>
        </form>
      ) : step === 1 ? (
        <form className="space-y-2" onSubmit={(event) => { event.preventDefault(); if (administratorId.trim()) setStep(2); }}>
          <label className="block space-y-1.5 text-sm font-medium">
            {tx("Operator-approved administrator ID", "شناسهٔ مدیر تأییدشده توسط اپراتور")}
            <Input autoFocus dir="ltr" required pattern="[a-z][a-z0-9._-]{0,127}" maxLength={128} value={administratorId} onChange={(event: ChangeEvent<HTMLInputElement>) => setAdministratorId(event.target.value)} />
          </label>
          {account ? <Button type="button" variant="ghost" size="sm" onClick={() => setAdministratorId(account.principalId)}>{tx("Use my account", "استفاده از حساب من")}</Button> : null}
          <p className="text-xs text-muted-foreground">
            {tx("Enter the exact principal ID already approved by the local operator. Administrator discovery is not available in this package and is not simulated.", "شناسهٔ اصلی دقیقی را وارد کنید که پیش‌تر توسط اپراتور محلی تأیید شده است. کشف مدیر در این بسته در دسترس نیست و شبیه‌سازی نمی‌شود.")}
          </p>
        </form>
      ) : (
        <div className="space-y-3 rounded-panel border border-border bg-background p-4 text-sm">
          <dl className="grid gap-2 sm:grid-cols-2">
            <div><dt className="text-muted-foreground">{tx("Organization name", "نام سازمان")}</dt><dd className="font-medium">{name.trim()}</dd></div>
            <div><dt className="text-muted-foreground">{tx("Initial administrator", "مدیر اولیه")}</dt><dd dir="ltr" className="font-mono text-xs">{administratorId.trim()}</dd></div>
          </dl>
          <p className="text-xs text-muted-foreground">
            {tx("The backend revalidates the current platform grant, operator approval, staged memberships/roles and mandatory audit in one transaction.", "بک‌اند مجوز فعلی پلتفرم، تأیید اپراتور، عضویت‌ها/نقش‌های آماده‌شده و ممیزی الزامی را در یک تراکنش دوباره بررسی می‌کند.")}
          </p>
        </div>
      )}
    </Dialog>
  );
}

export function OrganizationsPage() {
  const { pathname } = useLocation();
  const { organizationId, workspaceId } = useParams();
  const { account } = useSession();
  if (organizationId && (workspaceId || pathname.endsWith("/workspaces"))) {
    return <WorkspaceRoute key={`${account?.principalId}:${pathname}`} />;
  }
  return <ManagementView key={`${account?.principalId}:${pathname}`} />;
}

function ManagementView() {
  const { organizationId } = useParams();
  return organizationId
    ? <OrganizationDetailsView organizationId={organizationId} />
    : <OrganizationsListView />;
}

function OrganizationsListView() {
  const { i18n } = useTranslation();
  const { restore } = useSession();
  const fa = i18n.resolvedLanguage === "fa";
  const tx = useCallback((en: string, persian: string) => fa ? persian : en, [fa]);
  const [rows, setRows] = useState<ManagedResource[]>([]);
  const [phase, setPhase] = useState<Phase>("loading");
  const [actions, setActions] = useState<ManagementAction[]>([]);
  const [offset, setOffset] = useState(0);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [reload, setReload] = useState(0);
  const [createOpen, setCreateOpen] = useState(false);
  const [created, setCreated] = useState<OrganizationCreationReceipt["organization"] | null>(null);
  const generation = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    const current = ++generation.current;
    setRows([]); setActions([]); setPhase("loading");
    const query = `/api/v1/organizations?offset=${offset}&limit=25&search=${encodeURIComponent(search)}${statusFilter === "all" ? "" : `&status=${statusFilter}`}`;
    void Promise.all([
      managementRequest(query, controller.signal),
      managementRequest("/api/v1/management/actions", controller.signal),
    ]).then(([body, permitted]) => {
      if (current !== generation.current) return;
      setActions(availableActions(permitted));
      const page = body as { items?: unknown; total?: unknown };
      if (!Array.isArray(page.items) || !Number.isSafeInteger(page.total) || Number(page.total) < 0) {
        throw new ManagementFailure("invalid");
      }
      const resources = page.items.map(resource);
      if (resources.some((row) => row.workspaceId !== undefined)) throw new ManagementFailure("invalid");
      setRows(resources); setTotal(Number(page.total)); setPhase("ready");
    }).catch((error) => {
      if (controller.signal.aborted || current !== generation.current) return;
      const failed = failurePhase(error);
      setRows([]); setActions([]);
      setPhase(failed === "expired" ? "unavailable" : failed);
      if (error instanceof ManagementFailure && error.kind === "expired") void restore();
    });
    return () => { ++generation.current; controller.abort(); };
  }, [offset, search, statusFilter, reload, restore]);

  const columns: ColumnDef<ManagedResource, unknown>[] = [
    {
      accessorKey: "name",
      header: tx("Name", "نام"),
      cell: ({ row }) => (
        <div className="org-row-name">
          <ScopeAvatar />
          <div><Link to={`/organizations/${row.original.organizationId}`}>{row.original.name}</Link>
            <bdi className="org-row-id">{row.original.organizationId}</bdi>
          </div>
        </div>
      ),
    },
    {
      accessorKey: "status",
      header: tx("Stored lifecycle", "چرخهٔ عمر ذخیره‌شده"),
      cell: ({ row }) => (
        <LifecycleBadge value={row.original.status}>
          {statusLabel(row.original.status, tx)}
        </LifecycleBadge>
      ),
    },
    {
      id: "effectiveStatus",
      header: tx("Effective lifecycle", "چرخهٔ عمر اثربخش"),
      cell: ({ row }) => (
        row.original.effectiveStatus
          ? <LifecycleBadge value={row.original.effectiveStatus}>{statusLabel(row.original.effectiveStatus, tx)}</LifecycleBadge>
          : <span aria-label={tx("Not supplied", "ارائه نشده")}>—</span>
      ),
    },
    {
      id: "timezone", header: tx("Timezone", "منطقهٔ زمانی"),
      cell: ({ row }) => <bdi className="font-mono text-xs">{(row.original.settings as { businessTimezone?: string }).businessTimezone ?? "—"}</bdi>,
    },
    {
      id: "locale", header: tx("Locale", "زبان"),
      cell: ({ row }) => <bdi className="font-mono text-xs">{(row.original.settings as { locale?: string }).locale ?? "—"}</bdi>,
    },
    {
      id: "open",
      header: tx("Actions", "اقدامات"),
      cell: ({ row }) => (
        <Button asChild variant="outline" size="sm">
          <Link to={`/organizations/${row.original.organizationId}`}>{tx("Open details", "باز کردن جزئیات")}</Link>
        </Button>
      ),
    },
  ];

  return (
    <section className="org-page space-y-4" aria-busy={phase === "loading"}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <h1 className="text-2xl font-bold">{tx("Organizations & Workspaces", "سازمان‌ها و فضاهای کاری")}</h1>
          <p className="text-sm text-muted-foreground">
            {tx("Each organization is an isolated tenant. Open one to manage its workspaces, settings and lifecycle.", "هر سازمان یک مستأجر مستقل است. برای مدیریت فضاهای کاری، تنظیمات و چرخهٔ عمر آن را باز کنید.")}
          </p>
        </div>
        {actions.includes("organization.create") ? (
          <Button onClick={() => setCreateOpen(true)}><Plus size={16} aria-hidden />{tx("Create organization", "ایجاد سازمان")}</Button>
        ) : null}
      </div>

      <SpotlightCard className="org-directory">
        <CardContent className="org-card-content space-y-4">
          <form className="org-toolbar flex flex-wrap items-center gap-2" onSubmit={(event) => {
            event.preventDefault(); setOffset(0); setSearch(searchInput);
          }}>
            <label className="min-w-[16rem] flex-1 space-y-1.5 text-sm font-medium">
              <span>{tx("Search permitted resources", "جست‌وجوی منابع مجاز")}</span>
              <Input placeholder={tx("Search organizations", "جست‌وجوی سازمان‌ها")} maxLength={128} value={searchInput} onChange={(event: ChangeEvent<HTMLInputElement>) => setSearchInput(event.target.value)} />
            </label>
            <div className="space-y-1.5 text-sm font-medium">
              <span id="organization-status-filter-label">{tx("Status", "وضعیت")}</span>
              <Select value={statusFilter} onValueChange={(value) => { setOffset(0); setStatusFilter(value); }}>
                <SelectTrigger aria-labelledby="organization-status-filter-label" className="min-w-40">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">{tx("All statuses", "همهٔ وضعیت‌ها")}</SelectItem>
                  <SelectItem value="active">{tx("Active", "فعال")}</SelectItem>
                  <SelectItem value="suspended">{tx("Suspended", "تعلیق‌شده")}</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <Button type="submit" variant="outline" disabled={phase === "loading"}><Search size={15} aria-hidden />{tx("Search", "جست‌وجو")}</Button>
            <Button type="button" variant="ghost" onClick={() => { setOffset(0); setSearch(""); setSearchInput(""); setStatusFilter("all"); }}>{tx("Clear", "پاک کردن")}</Button>
          </form>

          {phase !== "ready" ? (
            phase === "loading" ? (
              <p role="status" className="text-sm text-muted-foreground">{failureText("loading", tx)}</p>
            ) : (
              <div role="alert" className="rounded-panel border border-error bg-error-bg p-4 text-sm">
                <p>{failureText(phase, tx)}</p>
                <Button className="mt-3" variant="outline" onClick={() => setReload(value => value + 1)}>{tx("Reload", "بارگذاری مجدد")}</Button>
              </div>
            )
          ) : (
            <>
              <DataGrid
                className="org-grid"
                data={rows}
                columns={columns}
                searchable={false}
                pagination={false}
                pageSize={25}
                locale={fa ? "fa-IR" : "en-US"}
                getRowId={(row) => row.organizationId}
                label={tx("Organizations", "سازمان‌ها")}
                empty={<p className="py-6 text-center text-sm text-muted-foreground">{tx("No authorized organizations match this view.", "هیچ سازمان مجازی با این نما مطابقت ندارد.")}</p>}
                messages={fa ? {
                  filterBy: "فیلتر بر اساس {title}", selected: "{count} انتخاب‌شده", clearFilter: "پاک‌کردن فیلتر",
                  selectAll: "انتخاب همهٔ ردیف‌های صفحه", selectRow: "انتخاب ردیف {count}",
                  reset: "بازنشانی", columns: "ستون‌ها", showColumns: "نمایش ستون‌ها", clear: "پاک‌کردن",
                  loading: "در حال بارگذاری…", noResults: "نتیجه‌ای نیست", rowsPerPage: "ردیف در صفحه",
                  range: "{first} تا {last} از {total}", page: "صفحهٔ {page} از {total}",
                  firstPage: "صفحهٔ نخست", previousPage: "صفحهٔ قبلی", nextPage: "صفحهٔ بعدی", lastPage: "صفحهٔ آخر",
                } : undefined}
              />
              <div className="org-pagination flex flex-wrap items-center justify-between gap-3 bg-panel">
                <span className="text-muted-foreground">
                  {tx("Total", "مجموع")}: <bdi className="font-semibold text-foreground">{new Intl.NumberFormat(fa ? "fa" : "en").format(total)}</bdi>
                </span>
                <div className="flex items-center gap-2">
                  <Button variant="outline" size="sm" disabled={!offset} onClick={() => setOffset(value => Math.max(0, value - 25))}>{tx("Previous", "قبلی")}</Button>
                  <Button variant="outline" size="sm" disabled={offset + 25 >= total} onClick={() => setOffset(value => value + 25)}>{tx("Next", "بعدی")}</Button>
                </div>
              </div>
            </>
          )}
        </CardContent>
      </SpotlightCard>
      <ManagementNote>{tx("Managing an organization is an administrative action. It does not grant access to the data it governs.", "مدیریت سازمان یک اقدام مدیریتی است و به‌خودی‌خود دسترسی به داده‌های آن را اعطا نمی‌کند.")}</ManagementNote>
      {created ? <div role="status" className="rounded-panel border border-success bg-success-bg p-3 text-sm">
        <p>{tx(`Created "${created.name}". Creation does not grant your account access to this organization or its Default Workspace.`, `"${created.name}" ایجاد شد. ایجاد سازمان به حساب شما دسترسی به سازمان یا فضای کاری پیش‌فرض آن نمی‌دهد.`)}</p>
        <Link className="underline" to={`/organizations/${created.organizationId}`}>
          {tx("Open organization details (requires read permission)", "باز کردن جزئیات سازمان (نیازمند مجوز خواندن)")}
        </Link>
      </div> : null}

      <CreateOrganizationDialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={(organization) => {
          setCreateOpen(false);
          setCreated(organization); setReload(value => value + 1);
        }}
      />
    </section>
  );
}

function OrganizationDetailsView({ organizationId }: { organizationId: string }) {
  const { i18n } = useTranslation();
  const { restore } = useSession();
  const [params, setParams] = useSearchParams();
  const fa = i18n.resolvedLanguage === "fa";
  const tx = useCallback((en: string, persian: string) => fa ? persian : en, [fa]);
  const requestedTab = params.get("tab") ?? "overview";
  const tab = ["overview", "workspaces", "settings", "lifecycle"].includes(requestedTab) ? requestedTab : "overview";
  const [detail, setDetail] = useState<ManagedResource | null>(null);
  const [actions, setActions] = useState<ManagementAction[]>([]);
  const [contexts, setContexts] = useState<TenantScope[]>([]);
  const [phase, setPhase] = useState<Phase>("loading");
  const [name, setName] = useState("");
  const [timezone, setTimezone] = useState("UTC");
  const [locale, setLocale] = useState("en");
  const [retention, setRetention] = useState("");
  const [locality, setLocality] = useState("");
  const [version, setVersion] = useState(0);
  const [pending, setPending] = useState(false);
  const [operationError, setOperationError] = useState<string | null>(null);
  const [operationNotice, setOperationNotice] = useState<string | null>(null);
  const [confirming, setConfirming] = useState<"suspend" | "reactivate" | null>(null);
  const [reload, setReload] = useState(0);
  const generation = useRef(0);
  const operation = useRef<AbortController | null>(null);
  const base = `/api/v1/organizations/${organizationId}`;

  useEffect(() => {
    const controller = new AbortController();
    const current = ++generation.current;
    setPhase("loading"); setDetail(null); setActions([]); setContexts([]); setOperationError(null);
    const selector = new URLSearchParams({ organizationId });
    void Promise.all([
      managementRequest(base, controller.signal),
      managementRequest("/api/v1/contexts", controller.signal),
      managementRequest("/api/v1/management/actions?" + selector, controller.signal),
    ]).then(([body, available, permitted]) => {
      if (current !== generation.current) return;
      const row = resource(body);
      if (row.organizationId !== organizationId || row.workspaceId !== undefined) throw new ManagementFailure("invalid");
      const contextItems = (available as { items?: unknown }).items;
      if (!Array.isArray(contextItems)) throw new ManagementFailure("invalid");
      setContexts(contextItems.map(tenantScope));
      setActions(availableActions(permitted));
      setDetail(row); setName(row.name);
      const settings = row.settings as { businessTimezone: string; locale: string; retentionPolicyRef: string | null; localityPolicyRef: string | null };
      setTimezone(settings.businessTimezone); setLocale(settings.locale);
      setRetention(settings.retentionPolicyRef ?? ""); setLocality(settings.localityPolicyRef ?? "");
      setVersion(row.version);
      setPhase("ready");
    }).catch((error) => {
      if (controller.signal.aborted || current !== generation.current) return;
      const failed = failurePhase(error);
      setPhase(failed === "expired" ? "unavailable" : failed);
      if (error instanceof ManagementFailure && error.kind === "expired") void restore();
    });
    return () => { ++generation.current; controller.abort(); operation.current?.abort(); };
  }, [base, organizationId, reload, restore]);

  const mutate = async (path: string, method: string, body: object) => {
    if (pending) return;
    const controller = new AbortController();
    operation.current = controller;
    const current = generation.current;
    setPending(true); setOperationError(null); setOperationNotice(null);
    try {
      const result = await managementRequest(path, controller.signal, method, body);
      if (current !== generation.current) return;
      const updated = resource(result);
      if (updated.organizationId !== organizationId || updated.workspaceId !== undefined) throw new ManagementFailure("invalid");
      setDetail(updated); setName(updated.name); setVersion(updated.version);
      const settings = updated.settings as { businessTimezone: string; locale: string; retentionPolicyRef: string | null; localityPolicyRef: string | null };
      setTimezone(settings.businessTimezone); setLocale(settings.locale);
      setRetention(settings.retentionPolicyRef ?? ""); setLocality(settings.localityPolicyRef ?? "");
      setConfirming(null); setPhase("ready");
      setOperationNotice(tx("Organization updated.", "سازمان به‌روزرسانی شد."));
    } catch (error) {
      if (controller.signal.aborted || current !== generation.current) return;
      setOperationError(failureText(failurePhase(error), tx));
      if (error instanceof ManagementFailure && error.kind === "expired") void restore();
    } finally {
      if (current === generation.current) setPending(false);
    }
  };

  const can = (action: ManagementAction) => actions.includes(action);
  const canUpdate = detail?.status === "active" && can("organization.update");
  const canSuspend = detail?.status === "active" && can("organization.suspend");
  const canReactivate = detail?.status === "suspended" && can("organization.reactivate");
  const activeWorkspaceContexts = contexts.filter((item) => item.type === "workspace" && item.organizationId === organizationId);

  return (
    <section className="org-page space-y-4" aria-busy={pending || phase === "loading"}>
      <div className="org-heading">
        <ScopeAvatar />
        <div className="org-heading-copy space-y-1">
          <Link className="text-sm underline" to="/organizations">{tx("Organizations", "سازمان‌ها")}</Link>
          <h1 className="text-2xl font-bold">{detail?.name ?? tx("Organization", "سازمان")}</h1>
          <p className="text-sm text-muted-foreground">{tx("Organization settings, workspace hierarchy and lifecycle management.", "تنظیمات سازمان، سلسله‌مراتب فضاهای کاری و مدیریت چرخهٔ عمر.")}</p>
        </div>
        {detail ? (
          <div className="flex flex-wrap gap-2">
            <LifecycleBadge value={detail.status}>{statusLabel(detail.status, tx)}</LifecycleBadge>
            <LifecycleBadge value={effectiveStatus(detail)}>
              {tx("Effective", "اثربخش")}: {statusLabel(effectiveStatus(detail), tx)}
            </LifecycleBadge>
          </div>
        ) : null}
      </div>

      {phase !== "ready" ? (
        phase === "loading" ? <p role="status" className="text-sm text-muted-foreground">{failureText("loading", tx)}</p> : (
          <div role="alert" className="rounded-panel border border-error bg-error-bg p-4 text-sm">
            <p>{failureText(phase, tx)}</p>
            <Button className="mt-3" variant="outline" onClick={() => setReload(value => value + 1)}>{tx("Reload", "بارگذاری مجدد")}</Button>
          </div>
        )
      ) : detail ? (
        <>
          <div role="tablist" aria-label={tx("Organization sections", "بخش‌های سازمان")} className="org-tabs flex flex-wrap border-b border-border">
            {[
              ["overview", tx("Overview", "نمای کلی")],
              ["workspaces", tx("Workspaces", "فضاهای کاری")],
              ["settings", tx("Settings", "تنظیمات")],
              ["lifecycle", tx("Lifecycle", "چرخهٔ عمر")],
            ].map(([id, label]) => (
              <button
                key={id}
                type="button"
                role="tab"
                id={`organization-tab-${id}`}
                aria-selected={tab === id}
                 aria-controls={`organization-panel-${id}`}
                 tabIndex={tab === id || (id === "overview" && !["workspaces", "settings", "lifecycle"].includes(tab)) ? 0 : -1}
                 onKeyDown={(event) => {
                   const tabs = Array.from(event.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>('[role="tab"]') ?? []);
                   const index = tabs.indexOf(event.currentTarget);
                   const rtl = event.currentTarget.closest("[dir]")?.getAttribute("dir") === "rtl";
                   const step = event.key === "ArrowRight" ? (rtl ? -1 : 1) : event.key === "ArrowLeft" ? (rtl ? 1 : -1) : 0;
                   const next = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 : step ? (index + step + tabs.length) % tabs.length : -1;
                   if (next >= 0) { event.preventDefault(); tabs[next]?.focus(); tabs[next]?.click(); }
                 }}
                className={`border-b-2 px-3 py-2 text-sm font-medium ${tab === id ? "border-primary text-foreground" : "border-transparent text-muted-foreground hover:text-foreground"}`}
                onClick={() => setParams(id === "overview" ? {} : { tab: id })}
              >
                {label}
              </button>
            ))}
          </div>

          {operationError ? <div role="alert" className="rounded-panel border border-error bg-error-bg p-3 text-sm">{operationError}</div> : null}
          {operationNotice ? <div role="status" className="rounded-panel border border-success bg-success-bg p-3 text-sm text-success">{operationNotice}</div> : null}

          {tab === "overview" || !["workspaces", "settings", "lifecycle"].includes(tab) ? (
            <div id="organization-panel-overview" role="tabpanel" aria-labelledby="organization-tab-overview" className="org-overview-layout">
              <div className="org-overview-main">
              <SpotlightCard>
                <CardHeader className="org-card-header">
                  <h2 className="text-base font-semibold">{tx("Organization overview", "نمای کلی سازمان")}</h2>
                  <p className="text-sm text-muted-foreground">{tx("Identity and regional preferences for this tenant.", "هویت و ترجیحات منطقه‌ای این مستأجر.")}</p>
                </CardHeader>
                <CardContent className="org-card-content space-y-3 text-sm">
                  <dl className="org-definition-grid grid sm:grid-cols-2">
                    <div><dt className="text-muted-foreground">{tx("Default locale", "زبان پیش‌فرض")}</dt><dd>{String((detail.settings as { locale?: string }).locale ?? "en")}</dd></div>
                    <div><dt className="text-muted-foreground">{tx("Business timezone", "منطقهٔ زمانی کسب‌وکار")}</dt><dd>{String((detail.settings as { businessTimezone?: string }).businessTimezone ?? "UTC")}</dd></div>
                    <div><dt className="text-muted-foreground">{tx("Stored lifecycle", "چرخهٔ عمر ذخیره‌شده")}</dt><dd>{statusLabel(detail.status, tx)}</dd></div>
                    <div><dt className="text-muted-foreground">{tx("Effective lifecycle", "چرخهٔ عمر اثربخش")}</dt><dd>{statusLabel(effectiveStatus(detail), tx)}</dd></div>
                  </dl>
                  {detail.status === "suspended" ? (
                    <p role="status" className="rounded-control border border-warning bg-warning-bg p-3 text-warning">
                      {tx("Suspended organization. Management inspection and authorized reactivation remain available; operational contexts are blocked throughout its workspace hierarchy.", "سازمان تعلیق‌شده. بررسی مدیریتی و فعال‌سازی مجدد مجاز در دسترس است؛ زمینه‌های عملیاتی در سراسر سلسله‌مراتب فضاهای کاری مسدود هستند.")}
                    </p>
                  ) : null}
                  <div className="flex flex-wrap gap-2">
                    <Button asChild variant="outline" size="sm"><Link to={`/organizations/${organizationId}/workspaces`}>{tx("Open Workspace Explorer", "باز کردن کاوشگر فضاهای کاری")}</Link></Button>
                    <Button type="button" variant="ghost" size="sm" onClick={() => setParams({ tab: "workspaces" })}>{tx("Browse tab", "مرور در زبانه")}</Button>
                  </div>
                </CardContent>
              </SpotlightCard>

              {canUpdate ? (
                <SpotlightCard>
                  <CardHeader className="org-card-header">
                    <h2 className="text-base font-semibold">{tx("General information", "اطلاعات کلی")}</h2>
                    <p className="text-sm text-muted-foreground">{tx("Rename uses revision-aware optimistic concurrency.", "تغییر نام از هم‌روندی خوش‌بینانهٔ نسخه‌محور استفاده می‌کند.")}</p>
                  </CardHeader>
                  <CardContent className="org-card-content">
                    <form className="flex flex-wrap items-end gap-3" onSubmit={(event) => {
                      event.preventDefault();
                      void mutate(base, "PATCH", { name, version });
                    }}>
                      <label className="min-w-[14rem] flex-1 space-y-1.5 text-sm font-medium">
                        {tx("Name", "نام")}
                        <Input required maxLength={256} value={name} onChange={(event: ChangeEvent<HTMLInputElement>) => setName(event.target.value)} />
                      </label>
                      <Button type="submit" disabled={pending || !name.trim()}>{tx("Save name", "ذخیرهٔ نام")}</Button>
                    </form>
                  </CardContent>
                </SpotlightCard>
              ) : null}
              </div>
              <aside className="org-overview-side">
                <SpotlightCard>
                  <CardHeader className="org-card-header"><h2>{tx("Lifecycle", "چرخهٔ عمر")}</h2></CardHeader>
                  <CardContent className="org-card-content space-y-3">
                    <LifecycleBadge value={detail.status}>{statusLabel(detail.status, tx)}</LifecycleBadge>
                    <p className="text-xs text-muted-foreground">{tx("Stored state is independent. Suspending this organization blocks its workspaces without rewriting their stored states.", "وضعیت ذخیره‌شده مستقل است. تعلیق سازمان بدون تغییر وضعیت ذخیره‌شدهٔ فضاهای کاری، دسترسی عملیاتی آن‌ها را مسدود می‌کند.")}</p>
                    <Button variant="outline" size="sm" onClick={() => setParams({ tab: "lifecycle" })}>{tx("Manage lifecycle", "مدیریت چرخهٔ عمر")}</Button>
                  </CardContent>
                </SpotlightCard>
              <details className="rounded-panel border border-border bg-panel p-4 text-sm">
                <summary className="cursor-pointer font-medium">{tx("Technical information", "اطلاعات فنی")}</summary>
                <dl className="mt-3 grid gap-2 sm:grid-cols-2">
                  <div><dt className="text-muted-foreground">{tx("Organization identifier", "شناسهٔ سازمان")}</dt><dd dir="ltr" className="font-mono text-xs">{organizationId}</dd></div>
                  <div><dt className="text-muted-foreground">{tx("Revision", "نسخه")}</dt><dd>{detail.version}</dd></div>
                  <div><dt className="text-muted-foreground">{tx("Authorized active workspace contexts", "زمینه‌های فعال مجاز فضای کاری")}</dt><dd>{activeWorkspaceContexts.length}</dd></div>
                </dl>
              </details>
              <ManagementNote>{tx("Management selection is not operational context activation. Membership and Policy are checked by the backend.", "انتخاب مدیریتی به معنای فعال‌سازی زمینهٔ عملیاتی نیست. عضویت و سیاست در بک‌اند بررسی می‌شوند.")}</ManagementNote>
              </aside>
            </div>
          ) : null}

          {tab === "workspaces" ? (
            <div id="organization-panel-workspaces" role="tabpanel" aria-labelledby="organization-tab-workspaces">
              <WorkspaceRoute />
            </div>
          ) : null}

          {tab === "settings" ? (
            <div id="organization-panel-settings" role="tabpanel" aria-labelledby="organization-tab-settings">
              <SpotlightCard>
                <CardHeader className="org-card-header">
                  <h2 className="text-base font-semibold">{tx("Organization settings", "تنظیمات سازمان")}</h2>
                  <p className="text-sm text-muted-foreground">{tx("Only supported general settings are shown. Sensitive lifecycle actions are isolated in their own section.", "فقط تنظیمات عمومی پشتیبانی‌شده نمایش داده می‌شود. اقدامات حساس چرخهٔ عمر در بخش جداگانه قرار دارند.")}</p>
                </CardHeader>
                <CardContent className="org-card-content">
                  {canUpdate ? (
                    <form className="flex flex-wrap items-start gap-3" onSubmit={(event) => {
                      event.preventDefault();
                      void mutate(base, "PATCH", {
                        version,
                        settings: {
                          businessTimezone: timezone, locale,
                          retentionPolicyRef: retention || null, localityPolicyRef: locality || null,
                        },
                      });
                    }}>
                      <TimezoneSelect label={tx("Business timezone", "منطقهٔ زمانی کسب‌وکار")} value={timezone} disabled={pending}
                        onChange={next => { if (next !== null) setTimezone(next); }} />
                      <label className="min-w-[12rem] flex-1 space-y-1.5 text-sm font-medium">
                        <span className="block">{tx("Locale", "زبان")}</span>
                        <Input dir="ltr" required value={locale} onChange={(event: ChangeEvent<HTMLInputElement>) => setLocale(event.target.value)} />
                      </label>
                      <label className="min-w-[12rem] flex-1 space-y-1.5 text-sm font-medium">
                        <span className="block">{tx("Retention policy reference", "ارجاع سیاست نگهداشت")}</span>
                        <Input value={retention} onChange={(event: ChangeEvent<HTMLInputElement>) => setRetention(event.target.value)} />
                      </label>
                      <label className="min-w-[12rem] flex-1 space-y-1.5 text-sm font-medium">
                        <span className="block">{tx("Locality policy reference", "ارجاع سیاست محلی")}</span>
                        <Input value={locality} onChange={(event: ChangeEvent<HTMLInputElement>) => setLocality(event.target.value)} />
                      </label>
                      <Button className="mt-[1.625rem]" type="submit" disabled={pending}>{tx("Save settings", "ذخیرهٔ تنظیمات")}</Button>
                    </form>
                  ) : (
                    <p className="text-sm text-muted-foreground">{tx("Current authority allows inspection only.", "اختیارات فعلی فقط امکان بررسی را می‌دهد.")}</p>
                  )}
                </CardContent>
              </SpotlightCard>
            </div>
          ) : null}

          {tab === "lifecycle" ? (
            <div id="organization-panel-lifecycle" role="tabpanel" aria-labelledby="organization-tab-lifecycle">
              <SpotlightCard>
                <CardHeader className="org-card-header">
                  <h2 className="text-base font-semibold">{tx("Organization lifecycle", "چرخهٔ عمر سازمان")}</h2>
                  <p className="text-sm text-muted-foreground">{tx("Lifecycle actions are separated from ordinary settings and confirmed explicitly.", "اقدامات چرخهٔ عمر از تنظیمات معمولی جدا و صریحاً تأیید می‌شوند.")}</p>
                </CardHeader>
                <CardContent className="org-card-content space-y-3 text-sm">
                  <p className="rounded-control border border-border bg-background p-3 text-muted-foreground">
                    {tx("Suspending the organization blocks operational access across every descendant workspace without rewriting their stored lifecycle states. Reactivating the organization does not reactivate independently suspended workspaces.", "تعلیق سازمان دسترسی عملیاتی را در همهٔ فضاهای کاری فرزند بدون تغییر وضعیت ذخیره‌شدهٔ آن‌ها مسدود می‌کند. فعال‌سازی مجدد سازمان، فضاهای کاری مستقلاً تعلیق‌شده را فعال نمی‌کند.")}
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {canSuspend ? <Button variant="destructive" disabled={pending} onClick={() => setConfirming("suspend")}>{tx("Suspend organization", "تعلیق سازمان")}</Button> : null}
                    {canReactivate ? <Button disabled={pending} onClick={() => setConfirming("reactivate")}>{tx("Reactivate organization", "فعال‌سازی مجدد سازمان")}</Button> : null}
                    {!canSuspend && !canReactivate ? <p className="text-muted-foreground">{tx("No lifecycle transition is currently authorized for this scope.", "هیچ انتقال چرخهٔ عمری در حال حاضر برای این محدوده مجاز نیست.")}</p> : null}
                  </div>
                </CardContent>
              </SpotlightCard>
            </div>
          ) : null}

          <Dialog
            open={confirming !== null}
            title={confirming === "suspend" ? tx("Suspend organization?", "تعلیق سازمان؟") : tx("Reactivate organization?", "فعال‌سازی مجدد سازمان؟")}
            description={confirming === "suspend"
              ? tx("All descendant workspaces become operationally blocked while their stored states remain unchanged.", "همهٔ فضاهای کاری فرزند به‌صورت عملیاتی مسدود می‌شوند در حالی که وضعیت ذخیره‌شدهٔ آن‌ها بدون تغییر می‌ماند.")
              : tx("The organization becomes active again. Independently suspended workspaces remain suspended.", "سازمان دوباره فعال می‌شود. فضاهای کاری مستقلاً تعلیق‌شده همچنان تعلیق‌شده می‌مانند.")}
            onClose={() => { if (!pending) setConfirming(null); }}
            closeLabel={tx("Close", "بستن")}
            footer={<>
              <Button variant="outline" disabled={pending} onClick={() => setConfirming(null)}>{tx("Cancel", "انصراف")}</Button>
              <Button variant={confirming === "suspend" ? "destructive" : "default"} disabled={pending} onClick={() => {
                if (!confirming) return;
                void mutate(`${base}/${confirming}`, "POST", { version });
              }}>{confirming === "suspend" ? tx("Suspend", "تعلیق") : tx("Reactivate", "فعال‌سازی مجدد")}</Button>
            </>}
          >
            <p className="text-sm text-muted-foreground">{tx("The backend revalidates current authority and the revision before committing with canonical audit.", "بک‌اند اختیار فعلی و نسخه را پیش از ثبت با ممیزی معتبر دوباره بررسی می‌کند.")}</p>
          </Dialog>
        </>
      ) : null}
    </section>
  );
}
