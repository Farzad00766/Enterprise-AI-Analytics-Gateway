import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button, SearchableSelect } from "@eaag/shared-ui";
import { useSession } from "../identity/session";
import { managementRequest, ManagementFailure } from "./api";

type Candidate = { principalId: string; displayName: string };
const id = /^[a-z][a-z0-9._-]{0,127}$/;
function candidatePage(body: unknown, organizationId: string, offset = 0) {
  const page = body as { organizationId?: unknown; items?: unknown; total?: unknown; offset?: unknown; limit?: unknown };
  if (!page || page.organizationId !== organizationId || !Array.isArray(page.items)
    || page.offset !== offset || page.limit !== 25
    || page.items.length > 25 || !Number.isSafeInteger(page.total) || Number(page.total) < page.items.length
    || new Set(page.items.map(item => item?.principalId)).size !== page.items.length
    || page.items.some(item => !item || typeof item.principalId !== "string"
      || !id.test(item.principalId) || typeof item.displayName !== "string" || !item.displayName || item.displayName.length > 512
      || Object.keys(item).length !== 2))
    throw new ManagementFailure("invalid");
  return { items: page.items as Candidate[], total: Number(page.total) };
}

export function PrincipalSelect({ organizationId, value, onChange, disabled }: {
  organizationId: string; value: string; onChange: (id: string) => void; disabled?: boolean;
}) {
  const { i18n } = useTranslation(); const fa = i18n.resolvedLanguage === "fa";
  const tx = (en: string, persian: string) => fa ? persian : en;
  const { account, restore } = useSession();
  const [search, setSearch] = useState(""); const [offset, setOffset] = useState(0);
  const [items, setItems] = useState<Candidate[]>([]); const [total, setTotal] = useState(0);
  const [selected, setSelected] = useState<Candidate | null>(null);
  const [loading, setLoading] = useState(true); const [error, setError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0); const generation = useRef(0);
  const selfController = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController(); const current = ++generation.current;
    setLoading(true); setError(null);
    if (!offset) setItems([]);
    const timer = window.setTimeout(() => {
      void managementRequest(`/api/v1/organizations/${organizationId}/principals?offset=${offset}&limit=25&search=${encodeURIComponent(search)}`, controller.signal)
        .then(body => {
          if (current !== generation.current) return;
          const page = candidatePage(body, organizationId, offset);
          setItems(previous => offset ? [...new Map([...previous, ...page.items].map(item => [item.principalId, item])).values()] : page.items);
          setTotal(page.total);
        }).catch(failure => {
          if (controller.signal.aborted || current !== generation.current) return;
          setError(fa ? "جست‌وجوی اعضای این سازمان در دسترس نیست یا مجوز ندارید." : "Organization principal discovery unavailable or forbidden.");
          if (failure instanceof ManagementFailure && failure.kind === "expired") void restore();
        }).finally(() => { if (current === generation.current) setLoading(false); });
    }, 250);
    return () => { ++generation.current; controller.abort(); selfController.current?.abort(); window.clearTimeout(timer); };
  }, [organizationId, search, offset, retry, fa, restore]);
  // The dialog is keyed by Organization. A changed/cleared value never reuses a
  // previous principal's label. Discovery is not approval or a cached permit.
  const label = selected?.principalId === value ? selected.displayName : items.find(item => item.principalId === value)?.displayName;
  const self = async () => {
    if (!account || loading || disabled) return;
    const current = generation.current; const controller = new AbortController();
    selfController.current?.abort(); selfController.current = controller;
    setLoading(true); setError(null);
    try {
      const body = await managementRequest(`/api/v1/organizations/${organizationId}/principals?offset=0&limit=25&search=${encodeURIComponent(account.principalId)}`, controller.signal);
      if (current !== generation.current || controller.signal.aborted) return;
      const candidate = candidatePage(body, organizationId).items.find(item => item.principalId === account.principalId);
      if (!candidate) throw new ManagementFailure("forbidden");
      setSelected(candidate); onChange(candidate.principalId);
    } catch (failure) {
      if (current !== generation.current || controller.signal.aborted) return;
      setError(tx("Your account is not discoverable for this organization.", "حساب شما برای این سازمان قابل انتخاب نیست."));
      if (failure instanceof ManagementFailure && failure.kind === "expired") void restore();
    } finally { if (current === generation.current && !controller.signal.aborted) setLoading(false); }
  };
  return <div className="space-y-2">
    <SearchableSelect label={tx("Initial workspace administrator", "مدیر اولیهٔ فضای کاری")}
      value={value} selectedLabel={label ?? (value ? tx("Review selected principal", "انتخاب کاربر را بازبینی کنید") : "")}
      options={items.map(item => ({ value: item.principalId, label: item.displayName, detail: item.principalId }))}
      onValueChange={next => { const candidate = items.find(item => item.principalId === next); if (candidate) { setSelected(candidate); onChange(next); } }}
      onSearchChange={next => { setSearch(next); setOffset(0); }} filterLocally={false}
      disabled={disabled} loading={loading} error={error}
      placeholder={tx("Search organization members", "جست‌وجوی اعضای سازمان")}
      emptyText={tx("No active human members match.", "عضو انسانی فعالی یافت نشد.")}
      loadingText={tx("Searching members…", "در حال جست‌وجوی اعضا…")}
      help={tx("Active human organization members only. Operator approval and current eligibility are independently checked when creating; listing is not approval.", "فقط اعضای انسانی فعال سازمان. تأیید اپراتور و شرایط جاری هنگام ایجاد مستقل بررسی می‌شوند؛ حضور در فهرست به معنای تأیید نیست.")} />
    <div className="flex flex-wrap gap-2">
      {account ? <Button type="button" size="sm" variant="ghost" disabled={disabled || loading} onClick={() => void self()}>{tx("Use my account", "استفاده از حساب من")}</Button> : null}
      {error ? <Button type="button" size="sm" variant="outline" onClick={() => setRetry(value => value + 1)}>{tx("Retry discovery", "تلاش مجدد برای جست‌وجو")}</Button> : null}
      {!error && items.length < total && items.length < 500 ? <Button type="button" size="sm" variant="outline" disabled={loading} onClick={() => setOffset(value => value + 25)}>{tx("More members", "اعضای بیشتر")}</Button> : null}
      {!error && items.length >= 500 && items.length < total ? <p role="status" className="text-xs text-muted-foreground">{tx("Showing the first 500 matches; refine your search.", "۵۰۰ نتیجهٔ نخست نمایش داده می‌شود؛ جست‌وجو را محدود کنید.")}</p> : null}
    </div>
  </div>;
}
