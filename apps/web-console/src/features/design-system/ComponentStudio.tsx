import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button, MotionPolicy } from "@eaag/shared-ui";
import { persistLocale } from "../../app/i18n";
import { applyTheme, persistTheme, storedTheme } from "../../app/theme";
import { ComponentPreview } from "./ComponentPreview";
import { studioCatalogue, studioCategories, type StudioCategory } from "./catalogue";
import "./studio-i18n";
import "./studio.css";

export function ComponentStudio() {
  const { t, i18n } = useTranslation();
  const [category, setCategory] = useState<StudioCategory>("navigation");
  const [selected, setSelected] = useState("animated-sidebar");
  const [reduced, setReduced] = useState(false);
  const [systemReduced, setSystemReduced] = useState(() =>
    typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const [playing, setPlaying] = useState(false);
  const [width, setWidth] = useState("full");
  const [direction, setDirection] = useState<"rtl" | "ltr">(() => document.documentElement.dir === "rtl" ? "rtl" : "ltr");
  const [theme, setTheme] = useState(storedTheme);
  useEffect(() => {
    const update = () => setTheme(storedTheme());
    window.addEventListener("eaag-theme-change", update);
    return () => window.removeEventListener("eaag-theme-change", update);
  }, []);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setSystemReduced(media.matches);
    update();
    media.addEventListener?.("change", update);
    media.addListener?.(update);
    return () => { media.removeEventListener?.("change", update); media.removeListener?.(update); };
  }, []);
  const visible = useMemo(() => studioCatalogue.filter((item) => item.category === category), [category]);
  const record = studioCatalogue.find((item) => item.id === selected)!;
  const effectiveReduced = reduced || systemReduced;
  const paused = effectiveReduced || !playing;
  return <div className="eaag-studio space-y-5" data-reduced={effectiveReduced} data-system-reduced={systemReduced} dir={direction}>
    <h1 className="text-2xl font-bold">{t("studio.title")}</h1>
    <p className="rounded-panel border border-warning bg-warning-bg p-3 text-sm text-warning">{t("studio.synthetic")}</p>
    <div className="eaag-studio-controls">
      <label>{t("studio.language")}<select value={i18n.resolvedLanguage === "fa" ? "fa" : "en"} onChange={(event) => {
        const locale = event.target.value === "fa" ? "fa" : "en"; void i18n.changeLanguage(locale); persistLocale(locale);
        document.documentElement.lang = locale;
        const next = locale === "fa" ? "rtl" : "ltr"; setDirection(next); document.documentElement.dir = next;
      }}><option value="en">English</option><option value="fa">فارسی</option></select></label>
      <label>{t("studio.direction")}<select value={direction} onChange={(event) => {
        const next = event.target.value === "rtl" ? "rtl" : "ltr"; setDirection(next); document.documentElement.dir = next;
      }}><option value="ltr">LTR</option><option value="rtl">RTL</option></select></label>
      <label>{t("studio.theme")}<select value={theme} onChange={(event) => {
        const next = event.target.value === "dark" ? "dark" : "light"; setTheme(next); persistTheme(next); applyTheme(next);
      }}><option value="light">{t("studio.light")}</option><option value="dark">{t("studio.dark")}</option></select></label>
      <label>{t("studio.viewport")}<select value={width} onChange={(event) => setWidth(event.target.value)}><option value="full">{t("studio.full")}</option><option value="390">390px</option><option value="768">768px</option></select></label>
      <Button variant="outline" aria-pressed={effectiveReduced} disabled={systemReduced} onClick={() => setReduced((old) => !old)}>{t("studio.reduced")} · {t(effectiveReduced ? "studio.on" : "studio.off")}</Button>
    </div>
    {systemReduced && <p role="status" className="rounded-panel border border-info bg-info-bg p-3 text-sm text-info">{t("studio.systemReduced")}</p>}
    <nav aria-label={t("studio.category")} className="eaag-studio-categories">
      {studioCategories.map((item) => <Button key={item} variant={category === item ? "default" : "outline"} aria-pressed={category === item} onClick={() => {
        setCategory(item); setPlaying(false); const first = studioCatalogue.find((entry) => entry.category === item); if (first) setSelected(first.id);
      }}>{t(`studio.${item}`)}</Button>)}
    </nav>
    {category === "tokens" ? <section className="grid gap-3 sm:grid-cols-2" aria-label={t("studio.tokens")}>
      <p className="sm:col-span-2">{t("studio.tokenNote")}</p>
      {["primary", "panel", "foreground", "success", "warning", "error", "border", "selection"].map((token) => <div key={token} className="eaag-token-swatch" style={{ "--swatch": `var(--${token})` } as React.CSSProperties}><code dir="ltr">--{token}</code></div>)}
    </section> : category === "typography" ? <section className="space-y-4 rounded-panel border border-border p-6">
      <h2 className="text-3xl font-bold">{t("studio.typographySample")}</h2><p>{t("studio.typographySample")}</p><code dir="ltr">ORACLE NEXUS / API / X-Request-ID / 0123456789</code><p>{new Intl.NumberFormat(i18n.language).format(123456.78)}</p>
    </section> : <>
      <div className="flex flex-wrap gap-2" aria-label={t("design.component")}>{visible.map((item) => <Button key={item.id} variant={selected === item.id ? "default" : "outline"} onClick={() => { setSelected(item.id); setPlaying(false); }} aria-pressed={selected === item.id}><bdi>{item.name}</bdi></Button>)}</div>
      <section className="space-y-3" aria-labelledby="studio-component-name">
        <div className="flex flex-wrap items-center justify-between gap-3"><h2 id="studio-component-name" className="text-lg font-semibold"><bdi>{record.name}</bdi></h2>
          <Button variant="outline" aria-pressed={playing} disabled={effectiveReduced} onClick={() => setPlaying((old) => !old)}>{t(playing ? "design.pause" : "design.play")}</Button></div>
        <dl className="grid gap-2 rounded-panel border border-border p-4 text-sm">
          <div><dt className="inline font-semibold">{t("studio.source")}: </dt><dd className="inline"><a href={`https://velora.colorlib.com/components/${record.module}`} target="_blank" rel="noreferrer"><bdi>Velora / {record.module}</bdi></a></dd></div>
          <div><dt className="inline font-semibold">{t("studio.license")}: </dt><dd className="inline">{record.license} · © 2026 Aigars Silkalns</dd></div>
          <div><dt className="inline font-semibold">{t("studio.states")}: </dt><dd className="inline"><bdi>{record.states.join(" · ")}</bdi></dd></div>
          <div><dt className="inline font-semibold">{t("studio.intended")}: </dt><dd className="inline">{i18n.resolvedLanguage === "fa" ? record.intendedUseFa : record.intendedUse}</dd></div>
          <div><dt className="sr-only">{t("studio.limitations")}</dt><dd>{t("studio.limitations")}</dd></div>
        </dl>
        <MotionPolicy paused={paused}><div className="eaag-preview mx-auto" data-motion-paused={paused} style={{ width: width === "full" ? "100%" : `${width}px`, maxWidth: "100%" }}>
          <ComponentPreview key={selected} id={selected} playing={!paused} />
        </div></MotionPolicy>
      </section>
    </>}
  </div>;
}
