import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@eaag/shared-ui";

export type PolicyReference = { resourceId: string; revision: string };
const identifier = /^[a-z][a-z0-9._-]{0,127}$/;
class PolicyReferenceProblem extends Error {
  constructor(public path: string, public syntax = false) { super("Invalid policy reference structure"); }
}
/** Mirrors ResourceReference + WorkspaceSettings and the existing OpenAPI schema.
 * No examples assert existence/resolution of a real Policy revision.
 */
export function parsePolicyReferences(text: string): PolicyReference[] {
  let value: unknown;
  try { value = JSON.parse(text); } catch { throw new PolicyReferenceProblem("$", true); }
  if (!Array.isArray(value) || value.length > 256) throw new PolicyReferenceProblem("$");
  value.forEach((item, index) => {
    if (!item || typeof item !== "object" || Array.isArray(item)
      || Object.keys(item).length !== 2 || !("resourceId" in item) || !("revision" in item)) {
      throw new PolicyReferenceProblem(`$[${index}]`);
    }
    for (const field of ["resourceId", "revision"] as const) {
      if (typeof item[field] !== "string" || !identifier.test(item[field])) {
        throw new PolicyReferenceProblem(`$[${index}].${field}`);
      }
    }
  });
  return value;
}
export const EMPTY_POLICY_EXAMPLE = "[]";
export const STRUCTURAL_POLICY_EXAMPLE = '[\n  { "resourceId": "example-policy", "revision": "example-revision" }\n]';

export function PolicyReferencesEditor({ value, onChange, disabled }: { value: string; onChange: (value: string) => void; disabled?: boolean }) {
  const { i18n } = useTranslation(); const fa = i18n.resolvedLanguage === "fa";
  const tx = (en: string, persian: string) => fa ? persian : en;
  const id = useId(); const [example, setExample] = useState(false); const [notice, setNotice] = useState("");
  let problem: PolicyReferenceProblem | null = null;
  try { parsePolicyReferences(value); } catch (error) {
    problem = error instanceof PolicyReferenceProblem ? error : new PolicyReferenceProblem("$");
  }
  const valid = problem === null;
  return <details className="w-full">
    <summary className="cursor-pointer text-sm text-muted-foreground">{tx("Advanced policy references", "ارجاعات پیشرفتهٔ سیاست")}</summary>
    <label htmlFor={id} className="mt-2 block text-sm font-medium">{tx("Policy references (JSON)", "ارجاعات سیاست (JSON)")}</label>
    <textarea id={id} dir="ltr" value={value} disabled={disabled} aria-invalid={!valid} aria-describedby={`${id}-help ${id}-error`}
      className="block min-h-28 w-full rounded-control border border-border-control bg-panel p-2 font-mono text-sm"
      onChange={event => { setNotice(""); onChange(event.target.value); }} />
    <p id={`${id}-help`} className="mt-2 text-xs text-muted-foreground">{tx("An array of up to 256 objects, each containing only resourceId and revision identifiers. [] is valid. Policy resolution remains server-side.", "آرایه‌ای تا ۲۵۶ شیء؛ هر شیء فقط شناسه‌های resourceId و revision دارد. [] معتبر است. تعیین اعتبار سیاست در سرور انجام می‌شود.")}</p>
    <p id={`${id}-error`} role={valid ? undefined : "alert"} className="text-xs text-error">{problem ? <>
      {tx("Invalid JSON or policy-reference schema. Correct the editor before saving.", "JSON یا ساختار ارجاع سیاست نامعتبر است؛ پیش از ذخیره اصلاح کنید.")}
      {" "}<bdi dir="ltr">{problem.path}</bdi>{" "}
      {problem.syntax
        ? tx("Use double-quoted keys/strings and check commas and closing brackets.", "کلیدها و رشته‌ها را داخل گیومهٔ دوتایی قرار دهید و ویرگول‌ها و براکت‌های پایانی را بررسی کنید.")
        : tx("Use an array of at most 256 objects with only resourceId/revision; each identifier must start with a–z and contain only a–z, 0–9, dot, underscore or hyphen, up to 128 characters.", "آرایه حداکثر ۲۵۶ شیء با فقط resourceId/revision داشته باشد؛ هر شناسه با a–z آغاز شود، فقط a–z، 0–9، نقطه، زیرخط یا خط تیره و حداکثر ۱۲۸ نویسه داشته باشد.")}
    </> : ""}</p>
    <div className="mt-2 flex flex-wrap gap-2">
      <Button type="button" variant="outline" size="sm" onClick={() => setExample(open => !open)}>{tx("View example", "نمایش نمونه")}</Button>
      <Button type="button" variant="outline" size="sm" disabled={disabled} onClick={() => {
        try { onChange(JSON.stringify(parsePolicyReferences(value), null, 2)); setNotice(tx("JSON formatted.", "JSON قالب‌بندی شد.")); }
        catch { setNotice(tx("Fix invalid JSON before formatting.", "پیش از قالب‌بندی، JSON نامعتبر را اصلاح کنید.")); }
      }}>{tx("Format JSON", "قالب‌بندی JSON")}</Button>
      <Button type="button" variant="outline" size="sm" onClick={() => {
        void navigator.clipboard?.writeText(EMPTY_POLICY_EXAMPLE).then(
          () => setNotice(tx("Empty example copied; editor unchanged.", "نمونهٔ خالی کپی شد؛ ویرایشگر تغییر نکرد.")),
          () => setNotice(tx("Clipboard unavailable; select the displayed example to copy.", "کلیپ‌بورد در دسترس نیست؛ نمونهٔ نمایش‌داده‌شده را برای کپی انتخاب کنید.")),
        );
        if (!navigator.clipboard) { setExample(true); setNotice(tx("Clipboard unavailable; copy the displayed example.", "کلیپ‌بورد در دسترس نیست؛ نمونهٔ نمایش‌داده‌شده را کپی کنید.")); }
      }}>{tx("Copy example", "کپی نمونه")}</Button>
    </div>
    {example ? <div className="mt-2 space-y-2 rounded-control border border-border p-3 text-xs">
      <pre dir="ltr">{EMPTY_POLICY_EXAMPLE}</pre><pre dir="ltr" className="overflow-auto">{STRUCTURAL_POLICY_EXAMPLE}</pre>
      <p>{tx("Structural examples only. example-policy/example-revision do not identify a real, resolvable policy. No policy engine or inheritance is enabled by this editor.", "فقط نمونهٔ ساختاری است؛ example-policy/example-revision سیاست واقعی و قابل ارجاع نیستند. این ویرایشگر موتور سیاست یا ارث‌بری را فعال نمی‌کند.")}</p>
    </div> : null}
    {notice ? <p role="status" className="mt-2 text-xs">{notice}</p> : null}
  </details>;
}
