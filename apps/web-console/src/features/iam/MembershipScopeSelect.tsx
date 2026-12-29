import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { SearchableSelect } from "@eaag/shared-ui";
import { ManagementFailure, request } from "./api";

type Option = { value: string; label: string };
export function MembershipScopeSelect({
  organizationId, principalId, value, onChange, disabled,
}: {
  organizationId: string; principalId: string; value: string;
  onChange: (value: string) => void; disabled?: boolean;
}) {
  const { i18n } = useTranslation();
  const fa = i18n.resolvedLanguage === "fa";
  const [search, setSearch] = useState("");
  const [options, setOptions] = useState<Option[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError(null); setOptions([]);
    const query = new URLSearchParams({ organizationId, search, limit: "25" });
    void request(`/api/v1/iam/users/${principalId}/membership-scopes?${query}`, controller.signal)
      .then(raw => {
        if (!raw || typeof raw !== "object" || !("items" in raw) || !Array.isArray(raw.items) || raw.items.length > 25) throw new ManagementFailure("invalid");
        const values = raw.items.map(row => {
          if (!row || typeof row !== "object" || Object.keys(row).sort().join(",") !== "label,scope"
            || typeof row.label !== "string" || !row.label || row.label.length > 512
            || !row.scope || row.scope.type !== "workspace" || row.scope.organizationId !== organizationId
            || Object.keys(row.scope).sort().join(",") !== "organizationId,type,workspaceId"
            || typeof row.scope.workspaceId !== "string" || !/^[a-z][a-z0-9._-]{0,127}$/.test(row.scope.workspaceId)) throw new ManagementFailure("invalid");
          return { value: row.scope.workspaceId as string, label: row.label as string };
        });
        if (!controller.signal.aborted) setOptions(values);
      }).catch(() => {
        if (!controller.signal.aborted) { setOptions([]); setError(fa ? "محدوده‌های مجاز در دسترس نیستند." : "Authorized scopes unavailable."); }
      }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [organizationId, principalId, search, fa]);
  return <SearchableSelect label={fa ? "فضای کاری مجاز" : "Authorized workspace"}
    value={value} options={options} onValueChange={onChange} onSearchChange={setSearch}
    disabled={disabled} loading={loading} error={error} filterLocally={false}
    placeholder={fa ? "جست‌وجوی محدوده‌ها" : "Search scopes"}
    emptyText={fa ? "محدودهٔ واجد شرایطی نیست" : "No eligible scopes"}
    loadingText={fa ? "در حال بارگذاری…" : "Loading…"}
    help={fa ? "مجوز نوشتن هنگام ثبت دوباره بررسی می‌شود؛ عضویت نقش ایجاد نمی‌کند." : "Write authority is rechecked on submit; membership never assigns a role."} />;
}
