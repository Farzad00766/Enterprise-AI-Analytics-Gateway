import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Badge, Button, Input, SearchableSelect, SpotlightCard } from "@eaag/shared-ui";
import { DataGrid, type ColumnDef } from "@eaag/shared-ui/velora-catalogue";
import { Dialog } from "../organizations/Dialog";
import { TimezoneSelect } from "../reference-data/TimezoneSelect";
import { useSession } from "../identity/session";
import { loadRecovery, saveRecovery, type Recovery } from "./recovery";
import { MembershipScopeSelect } from "./MembershipScopeSelect";
import { activity, ManagementFailure, memberships, page, queryScope, receipt, request, sessions, user,
  type Activity, type Membership, type Page, type Receipt, type Scope, type Session, type User } from "./api";

const sections = [
  ["Users", "کاربران"], ["Groups", "گروه‌ها"], ["Roles", "نقش‌ها"], ["Permissions", "مجوزها"],
  ["Assignments", "انتساب‌ها"], ["Service Accounts", "حساب‌های سرویس"], ["Effective Access", "دسترسی مؤثر"],
] as const;
type Draft = { action: string; scope: Scope; principalId: string; expectedVersion?: number; sessionId?: string };

export function UsersPage() {
  const { i18n } = useTranslation();
  const { account } = useSession();
  const actor = account?.principalId ?? "";
  const activeActor = useRef(actor);
  activeActor.current = actor;
  const fa = i18n.resolvedLanguage === "fa";
  const tx = useCallback((en: string, persian: string) => fa ? persian : en, [fa]);
  const stateLabel = useCallback((value: string | null) => value === "active" ? tx("Active", "فعال")
    : value === "disabled" ? tx("Suspended identity (disabled)", "هویت تعلیق‌شده (غیرفعال)")
    : value === "suspended" ? tx("Suspended membership", "عضویت تعلیق‌شده")
    : value === "revoked" ? tx("Revoked", "لغوشده") : "—", [tx]);
  const navigate = useNavigate();
  const { principalId } = useParams();
  const [params] = useSearchParams();
  const org = params.get("organizationId") ?? "";
  const scope = useMemo<Scope>(() => org ? { type: "organization", organizationId: org } : { type: "platform" }, [org]);
  const [scopeDraft, setScopeDraft] = useState(org);
  const [section, setSection] = useState(0);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [sort, setSort] = useState("principalId");
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState<Page | null>(null);
  const [loadedPageKey, setLoadedPageKey] = useState("");
  const [detail, setDetail] = useState<User | null>(null);
  const [tab, setTab] = useState("overview");
  const [memberRows, setMemberRows] = useState<Membership[]>([]);
  const [sessionRows, setSessionRows] = useState<Session[]>([]);
  const [activityRows, setActivityRows] = useState<Activity[]>([]);
  const [loadedKey, setLoadedKey] = useState("");
  const [loading, setLoading] = useState(true);
  const [failure, setFailure] = useState<string | null>(null);
  const [refresh, setRefresh] = useState(0);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [profileLocale, setProfileLocale] = useState("en");
  const [timezone, setTimezone] = useState("UTC");
  const [target, setTarget] = useState("");
  const [workspace, setWorkspace] = useState("");
  const [busy, setBusy] = useState(false);
  const [results, setResults] = useState<Receipt[]>([]);
  const [resultsActor, setResultsActor] = useState(actor);
  const [uncertain, setUncertain] = useState<Recovery | null>(() => loadRecovery(actor));
  const [recoveryUnavailable, setRecoveryUnavailable] = useState(false);
  const generation = useRef(0);
  const origin = useMemo(() => queryScope(scope).toString(), [scope]);
  const directoryKey = `${actor}/${org}/${search}/${status}/${sort}/${offset}`;
  const sameScope = loadedPageKey === directoryKey && data?.scope.type === scope.type && data?.scope.organizationId === scope.organizationId;
  const detailKey = `${actor}/${org}/${principalId ?? ""}/${tab}`;
  const visibleDetail = loadedKey === detailKey ? detail : null;
  const problem = useCallback((error: unknown) => error instanceof ManagementFailure ? error.kind : "unavailable", []);

  useEffect(() => {
    const controller = new AbortController();
    const ticket = ++generation.current;
    setFailure(null); setLoading(true);
    if (!principalId) { setDetail(null); setMemberRows([]); setSessionRows([]); setActivityRows([]); }
    const load = async () => {
      try {
        const query = queryScope(scope);
        if (principalId) {
          if (tab === "memberships") {
            const value = memberships(await request(`/api/v1/iam/users/${principalId}/memberships?${query}`, controller.signal));
            if (generation.current === ticket) { setMemberRows(value); setLoadedKey(detailKey); }
          } else if (tab === "sessions") {
            const value = sessions(await request(`/api/v1/iam/users/${principalId}/sessions?${query}`, controller.signal));
            if (generation.current === ticket) { setSessionRows(value); setLoadedKey(detailKey); }
          } else if (tab === "activity") {
            const value = activity(await request(`/api/v1/iam/users/${principalId}/activity?${query}`, controller.signal));
            if (generation.current === ticket) { setActivityRows(value); setLoadedKey(detailKey); }
          } else {
            const value = user(await request(`/api/v1/iam/users/${principalId}?${query}`, controller.signal));
            if (generation.current === ticket) { setDetail(value); setLoadedKey(detailKey); }
          }
        } else {
          query.set("search", search); query.set("offset", String(offset)); query.set("limit", "25"); query.set("sort", sort);
          if (status) query.set("identityStatus", status);
          const value = page(await request(`/api/v1/iam/users?${query}`, controller.signal));
          if (generation.current === ticket) { setData(value); setLoadedPageKey(directoryKey); }
        }
      } catch (error) {
        if (controller.signal.aborted || generation.current !== ticket) return;
        const kind = problem(error); setFailure(kind);
        if (kind === "forbidden" || kind === "expired") { setData(null); setDetail(null); setMemberRows([]); setSessionRows([]); setActivityRows([]); }
      } finally { if (generation.current === ticket) setLoading(false); }
    };
    void load();
    return () => { controller.abort(); ++generation.current; };
  }, [actor, scope, principalId, tab, search, offset, sort, status, refresh, problem, detailKey, directoryKey]);

  useEffect(() => {
    setUncertain(loadRecovery(actor));
    setResults([]);
  }, [actor]);

  useEffect(() => {
    const onFocus = () => setRefresh(value => value + 1);
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, []);

  const open = (value: Draft) => {
    setDraft(value); setName(visibleDetail?.displayName ?? ""); setPassword(""); setTarget(value.principalId); setWorkspace("");
    setProfileLocale(visibleDetail?.preferences?.locale ?? "en");
    setTimezone(visibleDetail?.preferences?.timezone ?? "UTC");
  };
  const complete = (value: Receipt) => {
    if (activeActor.current !== actor) { saveRecovery(actor, null); return; }
    setResultsActor(actor);
    setResults(previous => [...previous.filter(row => row.operationId !== value.operationId), value].slice(-25));
    saveRecovery(actor, null); setUncertain(null); setDraft(null);
    setRefresh(value => value + 1);
  };
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!draft || busy || uncertain) return;
    setBusy(true); setFailure(null);
    const command: Draft & { operationId: string; displayName?: string; password?: string; preferences?: { locale: string; timezone: string } } = {
      ...draft, operationId: "op-" + crypto.randomUUID(), principalId: target,
      ...(workspace ? { scope: { type: "workspace", organizationId: org, workspaceId: workspace } as Scope } : {}),
    };
    if (draft.action === "identity.create" || draft.action === "identity.update") {
      command.displayName = name; command.preferences = { locale: profileLocale, timezone };
    }
    // Save before sending. This marker cannot contain the command, name, subject,
    // password, verifier or any session material, including during reload/unmount.
    const marker: Recovery = { operationId: command.operationId, action: command.action, scope: command.scope };
    if (!saveRecovery(actor, marker)) {
      setRecoveryUnavailable(true); setPassword(""); setBusy(false); return;
    }
    setRecoveryUnavailable(false); setUncertain(marker);
    if (draft.action === "identity.create") command.password = password;
    try {
      const value = receipt(await request("/api/v1/iam/operations", new AbortController().signal, "POST", command));
      complete(value);
    } catch (error) {
      const kind = problem(error); setFailure(kind);
      // Only a definitive server rejection clears the marker. In particular a
      // malformed successful receipt is ambiguous, not a rejected mutation.
      if (error instanceof ManagementFailure && error.httpStatus !== undefined && error.httpStatus < 500) {
        saveRecovery(actor, null); setUncertain(null);
        if (error.httpStatus === 409) { setDraft(null); setRefresh(value => value + 1); }
      }
    } finally { setPassword(""); setBusy(false); }
  };
  const reconcile = async () => {
    if (!uncertain) return;
    setBusy(true);
    const query = queryScope(uncertain.scope); query.set("action", uncertain.action);
    try {
      complete(receipt(await request(`/api/v1/iam/operations/${uncertain.operationId}?${query}`, new AbortController().signal)));
      setFailure(null);
    } catch { setFailure("unavailable"); } finally { setBusy(false); }
  };
  const columns = useMemo<ColumnDef<User, unknown>[]>(() => [
    { accessorKey: "displayName", header: tx("Name", "نام"), enableSorting: false,
      cell: ({ row }) => <Link className="underline" to={`/users/${row.original.principalId}${origin ? "?" + origin : ""}`}>{row.original.displayName}</Link> },
    { accessorKey: "principalId", header: tx("Principal ID", "شناسهٔ هویت"), enableSorting: false,
      cell: ({ row }) => <code dir="ltr">{row.original.principalId}</code> },
    { accessorKey: "identityStatus", header: tx("Identity status", "وضعیت هویت"), enableSorting: false,
      cell: ({ row }) => stateLabel(row.original.identityStatus) },
    { accessorKey: "membershipStatus", header: tx("Membership status", "وضعیت عضویت"), enableSorting: false,
      cell: ({ row }) => stateLabel(row.original.membershipStatus) },
  ], [tx, origin, stateLabel]);

  return <section className="flex flex-col gap-4" aria-label={tx("Users & Roles", "کاربران و نقش‌ها")}>
    <h1 className="text-2xl font-bold">{tx("Users & Roles", "کاربران و نقش‌ها")}</h1>
    <nav className="flex flex-wrap gap-2" aria-label={tx("IAM sections", "بخش‌های مدیریت هویت")}>
      {sections.map((entry, index) => <Button key={entry[0]} variant={section === index ? "default" : "outline"} aria-pressed={section === index} onClick={() => setSection(index)}>{entry[fa ? 1 : 0]}</Button>)}
    </nav>
    {section !== 0 ? <SpotlightCard><p className="p-6">{tx("Not operational in P01. Access management: P02; service identities: P03.", "در P01 عملیاتی نیست؛ مدیریت دسترسی در P02 و حساب سرویس در P03 ارائه می‌شود.")}</p></SpotlightCard> : <>
      <form className="flex flex-wrap items-end gap-3" onSubmit={event => {
        event.preventDefault(); setOffset(0); setData(null);
        const next = new URLSearchParams(scopeDraft ? { organizationId: scopeDraft } : {});
        navigate("/users" + (next.size ? "?" + next : ""));
      }}>
        <label>{tx("Organization scope (empty = platform)", "محدودهٔ سازمان (خالی = پلتفرم)")}<Input dir="ltr" value={scopeDraft} onChange={event => setScopeDraft(event.target.value)} /></label>
        <Button type="submit">{tx("Apply scope", "اعمال محدوده")}</Button>
        <Badge>{org ? tx("Organization: ", "سازمان: ") + org : tx("Platform identities", "هویت‌های پلتفرم")}</Badge>
      </form>
      {(resultsActor === actor ? results : []).map(result => <p role="status" key={result.operationId}>{tx("Committed operation: ", "عملیات ثبت‌شده: ")}<code dir="ltr">{result.action} · {result.operationId}</code> — {tx("Revision ", "نسخهٔ ")}{result.version}. {tx("Following reads are independently authorized.", "خواندن بعدی مجوز مستقلی دارد.")}</p>)}
      {recoveryUnavailable && <p role="alert">{tx("Recovery storage unavailable. No mutation was submitted.", "ذخیرهٔ نشانگر بازیابی ممکن نیست؛ هیچ درخواست تغییری ارسال نشد.")}</p>}
      {failure && <div role="alert">
        {failure === "conflict" ? tx("Revision conflict. Refresh and review; do not retry unchanged.", "تعارض نسخه؛ دوباره بارگذاری و بررسی کنید، درخواست قبلی را تکرار نکنید.")
          : failure === "forbidden" || failure === "expired" ? tx("Unavailable or forbidden in this scope.", "در این محدوده در دسترس نیست یا مجوز ندارید.")
          : failure === "invalid" ? tx("Request validation failed.", "اعتبارسنجی درخواست ناموفق بود.")
          : tx("Backend unavailable. Any displayed rows are last verified, not current.", "سرویس در دسترس نیست؛ ردیف‌های نمایش‌داده‌شده آخرین دادهٔ تأییدشده‌اند، نه وضعیت فعلی.")}
        <Button variant="outline" onClick={() => setRefresh(value => value + 1)}>{tx("Refresh", "بازخوانی")}</Button>
      </div>}
      {uncertain && <div role="alert">{tx("Outcome uncertain. Reconcile before any retry; absence is not proof of rollback.", "نتیجه نامعلوم است؛ پیش از تکرار تطبیق دهید. نبود رسید اثبات بازگشت عملیات نیست.")}
        <code dir="ltr">{uncertain.operationId}</code><Button disabled={busy} onClick={() => void reconcile()}>{tx("Reconcile", "تطبیق نتیجه")}</Button></div>}
      {!principalId ? <>
        <div className="flex flex-wrap items-end gap-3">
          <label>{tx("Search", "جست‌وجو")}<Input value={search} maxLength={128} onChange={event => { setSearch(event.target.value); setOffset(0); }} /></label>
          <SearchableSelect label={tx("Identity status", "وضعیت هویت")} value={status} onValueChange={value => { setStatus(value); setOffset(0); }}
            placeholder={tx("Choose status", "انتخاب وضعیت")} emptyText={tx("No matches", "نتیجه‌ای نیست")} loadingText={tx("Loading…", "در حال بارگذاری…")}
            options={[{ value: "", label: tx("All", "همه") }, { value: "active", label: tx("Active", "فعال") }, { value: "disabled", label: tx("Suspended identity", "هویت تعلیق‌شده") }]} />
          <SearchableSelect label={tx("Sort", "ترتیب")} value={sort} onValueChange={value => { setSort(value); setOffset(0); }}
            placeholder={tx("Choose order", "انتخاب ترتیب")} emptyText={tx("No matches", "نتیجه‌ای نیست")} loadingText={tx("Loading…", "در حال بارگذاری…")}
            options={[{ value: "principalId", label: tx("Principal ID", "شناسه") }, { value: "displayName", label: tx("Name", "نام") }, { value: "identityStatus", label: tx("Status", "وضعیت") }]} />
          <Button disabled={!!uncertain} onClick={() => open({ action: "identity.create", scope: { type: "platform" }, principalId: "" })}>{tx("Create platform identity", "ایجاد هویت پلتفرم")}</Button>
          {org && <Button disabled={!!uncertain} onClick={() => open({ action: "membership.add", scope, principalId: "" })}>{tx("Add organization member", "افزودن عضو سازمان")}</Button>}
        </div>
        <DataGrid data={sameScope ? data?.items ?? [] : []} columns={columns} getRowId={row => row.principalId} searchable={false} pagination={false} columnToggle={false}
          locale={fa ? "fa-IR" : "en-US"} loading={loading && !sameScope} label={tx("Users", "کاربران")}
          error={failure === "forbidden" || failure === "expired" ? tx("Directory unavailable in this scope.", "فهرست در این محدوده در دسترس نیست.") : undefined}
          empty={failure ? tx("Directory unavailable.", "فهرست در دسترس نیست.") : tx("No visible identities.", "هویت قابل مشاهده‌ای وجود ندارد.")} />
        <div className="flex items-center gap-3">
          <Button variant="outline" disabled={!offset || loading} onClick={() => setOffset(value => Math.max(0, value - 25))}>{tx("Previous", "قبلی")}</Button>
          <span>{sameScope ? data?.total ?? 0 : "—"} {tx("visible matches", "نتیجهٔ قابل مشاهده")}</span>
          <Button variant="outline" disabled={!sameScope || offset + 25 >= (data?.total ?? 0) || loading} onClick={() => setOffset(value => value + 25)}>{tx("Next", "بعدی")}</Button>
        </div>
      </> : <>
        <Link className="underline" to={`/users${origin ? "?" + origin : ""}`}>{tx("Back to users", "بازگشت به کاربران")}</Link>
        <h2><code dir="ltr">{principalId}</code></h2>
        <nav className="flex flex-wrap gap-2">{[["overview", "Overview", "نمای کلی"], ["memberships", "Memberships", "عضویت‌ها"], ["authentication", "Authentication", "احراز هویت"], ["sessions", "Sessions", "نشست‌ها"], ["activity", "Activity", "فعالیت"]].map(([key, en, persian]) =>
          <Button key={key} variant={tab === key ? "default" : "outline"} aria-pressed={tab === key} onClick={() => setTab(key)}>{tx(en, persian)}</Button>)}</nav>
        {loading && loadedKey !== detailKey && <p role="status">{tx("Loading…", "در حال بارگذاری…")}</p>}
        {tab === "overview" && visibleDetail && <SpotlightCard><div className="flex flex-col gap-3 p-6">
          <h3>{visibleDetail.displayName}</h3><p>{tx("Identity: ", "هویت: ")}{stateLabel(visibleDetail.identityStatus)} · {tx("Membership: ", "عضویت: ")}{stateLabel(visibleDetail.membershipStatus)} · {visibleDetail.version}</p>
          <Button disabled={!!uncertain} onClick={() => open({ action: "identity.update", scope: { type: "platform" }, principalId, expectedVersion: visibleDetail.version })}>{tx("Edit profile", "ویرایش نمایه")}</Button>
          <Button disabled={!!uncertain} variant="outline" onClick={() => open({ action: visibleDetail.identityStatus === "active" ? "identity.suspend" : "identity.reactivate", scope: { type: "platform" }, principalId, expectedVersion: visibleDetail.version })}>{tx("Change platform identity lifecycle", "تغییر وضعیت هویت در پلتفرم")}</Button>
        </div></SpotlightCard>}
        {tab === "memberships" && <>
          {!org && <p>{tx("Select an organization scope. Platform identity does not imply membership authority.", "محدودهٔ سازمان را انتخاب کنید؛ هویت پلتفرم به معنی اختیار عضویت نیست.")}</p>}
          {org && <Button disabled={!!uncertain} onClick={() => open({ action: "membership.add", scope, principalId })}>{tx("Add workspace membership", "افزودن عضویت فضای کاری")}</Button>}
          {(loadedKey === detailKey ? memberRows : []).map(row => <SpotlightCard key={JSON.stringify(row.scope)}><div className="flex flex-wrap items-center gap-3 p-4">
            <code dir="ltr">{row.scope.workspaceId ?? row.scope.organizationId}</code><Badge>{stateLabel(row.status)}</Badge><span>{row.version}</span>
            {row.effectiveEligible !== undefined && <span>{tx("Effective eligibility: ", "واجد شرایط مؤثر: ")}{String(row.effectiveEligible)}</span>}
            {row.status !== "revoked" && <><Button disabled={!!uncertain} variant="outline" onClick={() => open({ action: row.status === "active" ? "membership.suspend" : "membership.reactivate", scope: row.scope, principalId, expectedVersion: row.version })}>{row.status === "active" ? tx("Suspend", "تعلیق") : tx("Reactivate", "فعال‌سازی")}</Button>
              <Button disabled={!!uncertain} variant="outline" onClick={() => open({ action: "membership.revoke", scope: row.scope, principalId, expectedVersion: row.version })}>{tx("Revoke", "لغو")}</Button></>}
          </div></SpotlightCard>)}
        </>}
        {tab === "sessions" && (loadedKey === detailKey ? sessionRows : []).map(row => <SpotlightCard key={row.sessionId}><div className="flex flex-wrap gap-3 p-4">
          <code dir="ltr">{row.sessionId}</code><time>{new Date(row.expiresAt).toLocaleString(fa ? "fa-IR" : "en-US")}</time><Badge>{row.revoked ? tx("Revoked", "لغوشده") : row.live ? tx("Live", "زنده") : tx("Expired or ineligible", "منقضی یا فاقد شرایط")}</Badge>
          <Button disabled={row.revoked || !!uncertain} onClick={() => open({ action: "identity.sessions.revoke", scope: { type: "platform" }, principalId, sessionId: row.sessionId, expectedVersion: row.version })}>{tx("Revoke session", "لغو نشست")}</Button>
        </div></SpotlightCard>)}
        {tab === "authentication" && <p>{tx("Local sign-in is supported. Provider management and linking are pending P03; no activation email is sent.", "ورود محلی پشتیبانی می‌شود. مدیریت ارائه‌دهنده و اتصال حساب در P03 است؛ ایمیل فعال‌سازی ارسال نمی‌شود.")}</p>}
        {tab === "activity" && loadedKey === detailKey && <div>
          <p>{tx("Canonical identity activity in this scope only; up to 25 latest authorized records.", "فقط فعالیت ممیزی هویت در این محدوده؛ حداکثر ۲۵ رکورد مجاز اخیر.")}</p>
          {!activityRows.length && !failure && <p>{tx("No visible activity.", "فعالیت قابل مشاهده‌ای وجود ندارد.")}</p>}
          {activityRows.map(row => <SpotlightCard key={row.auditEventId}><div className="flex flex-wrap gap-3 p-4">
            <time>{new Date(row.occurredAt).toLocaleString(fa ? "fa-IR" : "en-US")}</time>
            <code dir="ltr">{row.action}</code><Badge>{row.outcome === "succeeded" ? tx("Succeeded", "موفق") : row.outcome === "denied" ? tx("Denied", "ردشده") : tx("Failed", "ناموفق")}</Badge>
          </div></SpotlightCard>)}
        </div>}
        <p>{tx("Groups, roles and effective access remain pending P02.", "گروه‌ها، نقش‌ها و دسترسی مؤثر در انتظار P02 هستند.")}</p>
      </>}
    </>}
    <Dialog open={draft !== null} onClose={() => { if (!busy) { setDraft(null); setPassword(""); } }}
      title={tx("Review identity operation", "بررسی عملیات هویت")} closeLabel={tx("Close", "بستن")}
      description={tx("One operation only. No roles or additional memberships are automatically granted.", "فقط یک عملیات؛ هیچ نقش یا عضویت اضافی خودکار اعطا نمی‌شود.")}>
      {draft && <form className="flex flex-col gap-3" onSubmit={event => void submit(event)}>
        <code dir="ltr">{draft.action} · {draft.scope.type} · {draft.scope.organizationId ?? "platform"}</code>
        <label>{tx("Principal ID", "شناسهٔ هویت")}<Input dir="ltr" required value={target} disabled={!!draft.principalId} onChange={event => setTarget(event.target.value)} /></label>
        {(draft.action === "identity.create" || draft.action === "identity.update") && <label>{tx("Display name", "نام نمایشی")}<Input required maxLength={512} value={name} onChange={event => setName(event.target.value)} /></label>}
        {(draft.action === "identity.create" || draft.action === "identity.update") && <>
          <SearchableSelect label={tx("Preferred language", "زبان ترجیحی")} value={profileLocale} onValueChange={setProfileLocale}
            options={[{ value: "en", label: "English" }, { value: "fa", label: "فارسی" }]}
            placeholder={tx("Choose language", "انتخاب زبان")} emptyText={tx("No matches", "نتیجه‌ای نیست")} loadingText={tx("Loading…", "در حال بارگذاری…")} />
          <TimezoneSelect label={tx("Identity timezone", "منطقهٔ زمانی هویت")} value={timezone} onChange={value => { if (value) setTimezone(value); }} disabled={busy} />
        </>}
        {draft.action === "identity.create" && <label>{tx("Local password (15+ characters)", "گذرواژهٔ محلی (حداقل ۱۵ نویسه)")}<Input dir="ltr" type="password" autoComplete="new-password" required minLength={15} maxLength={1024} value={password} onChange={event => setPassword(event.target.value)} /></label>}
        {draft.action === "membership.add" && !!draft.principalId && <MembershipScopeSelect
          organizationId={org} principalId={draft.principalId} value={workspace} onChange={setWorkspace} disabled={busy} />}
        {draft.expectedVersion !== undefined && <p>{tx("Expected revision: ", "نسخهٔ مورد انتظار: ")}{draft.expectedVersion}</p>}
        <Button type="submit" disabled={busy || !!uncertain || (draft.action === "membership.add" && !!draft.principalId && !workspace)}>{busy ? tx("Submitting…", "در حال ارسال…") : tx("Confirm operation", "تأیید عملیات")}</Button>
      </form>}
    </Dialog>
  </section>;
}
