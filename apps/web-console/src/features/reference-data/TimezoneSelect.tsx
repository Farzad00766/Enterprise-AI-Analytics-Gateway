import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button, SearchableSelect } from "@eaag/shared-ui";
import { offsetLabel, timezoneCatalogue, type TimezoneEntry } from "./timezones";

export function TimezoneSelect({
  label, value, onChange, allowUnset = false, disabled = false, at,
}: {
  label: string; value: string | null; onChange: (value: string | null) => void;
  allowUnset?: boolean; disabled?: boolean; at?: string;
}) {
  const { i18n } = useTranslation();
  const fa = i18n.resolvedLanguage === "fa";
  const tx = (en: string, persian: string) => fa ? persian : en;
  const [entries, setEntries] = useState<TimezoneEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let active = true;
    setLoading(true); setError(null);
    void timezoneCatalogue(at).then(catalogue => { if (active) setEntries(catalogue.items); })
      .catch(() => { if (active) setError(fa ? "فهرست مناطق زمانی در دسترس نیست؛ مقدار فعلی حفظ شد." : "Timezone catalogue unavailable; current value preserved."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [at, retry, fa]);
  const options = entries.map(entry => {
    let name = entry.id;
    try {
      const formatter = new Intl.DateTimeFormat(fa ? "fa" : "en", { timeZone: entry.id, timeZoneName: "long" });
      name = formatter.formatToParts(at ? new Date(at) : new Date()).find(part => part.type === "timeZoneName")?.value ?? entry.id;
    } catch { /* Older ICU may lack a label; authoritative backend ID/offset remain. */ }
    return { value: entry.id, label: `${entry.id} (${offsetLabel(entry.offsetSeconds)})`, detail: name };
  });
  if (allowUnset) options.unshift({ value: "", label: tx("Not set", "تعیین نشده"), detail: tx("No timezone inheritance is implied.", "به معنای ارث‌بری منطقهٔ زمانی نیست.") });
  return <div className="min-w-0 flex-1 space-y-1">
    <SearchableSelect label={label} value={value ?? ""} options={options}
      selectedLabel={options.find(option => option.value === (value ?? ""))?.label ?? value ?? tx("Not set", "تعیین نشده")}
      onValueChange={next => onChange(next || null)} disabled={disabled}
      loading={loading} error={error} placeholder={tx("Search timezones", "جست‌وجوی منطقهٔ زمانی")}
      emptyText={tx("No matching timezone", "منطقهٔ زمانی مطابقی نیست")} loadingText={tx("Loading timezones…", "در حال بارگذاری مناطق زمانی…")}
      help={tx("Only the IANA identifier is saved when you save settings. Existing values are never rewritten.", "فقط هنگام ذخیرهٔ تنظیمات، شناسهٔ IANA ذخیره می‌شود. مقادیر موجود بازنویسی نمی‌شوند.")} />
    {error ? <Button type="button" variant="outline" size="sm" onClick={() => setRetry(value => value + 1)}>{tx("Retry", "تلاش مجدد")}</Button> : null}
  </div>;
}
