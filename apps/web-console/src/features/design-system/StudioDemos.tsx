import { useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Badge, BlurFade, Button, DotPattern, StatefulButton } from "@eaag/shared-ui";
import { AnimatedList, DataGrid, MultiStepLoader, NumberTicker, ShimmerButton, Timeline, type ColumnDef, type DataGridMessages } from "@eaag/shared-ui/velora-catalogue";
import "./studio-i18n";

type SampleRow = { id: string; name: string; value: number };
export function DataDisplayDemo() {
  const { t, i18n } = useTranslation();
  const [state, setState] = useState("normal");
  const [selected, setSelected] = useState(0);
  const rows = useMemo<SampleRow[]>(() => [
    { id: "demo-01", name: t("studio.sampleA"), value: 12 },
    { id: "demo-02", name: t("studio.sampleB"), value: 4 },
    { id: "demo-03", name: t("studio.sampleC"), value: 27 },
  ], [t]);
  const columns = useMemo<ColumnDef<SampleRow, unknown>[]>(() => [
    { accessorKey: "name", header: t("studio.sample") },
    { accessorKey: "value", header: t("studio.value"), cell: ({ row }) => new Intl.NumberFormat(i18n.language).format(row.original.value) },
  ], [t, i18n.language]);
  return <div className="space-y-4 p-5">
    <p className="text-sm">{t("design.gridNote")} · {t("studio.synthetic")}</p>
    <div className="flex flex-wrap gap-2">{["normal", "loading", "empty", "error"].map((item) =>
      <Button key={item} size="sm" variant="outline" aria-pressed={state === item} onClick={() => setState(item)}>{t(`studio.${item}`)}</Button>)}</div>
    <DataGrid data={state === "empty" ? [] : rows} columns={columns} getRowId={(row) => row.id}
      selectable onSelectionChange={(items) => setSelected(items.length)} pageSize={2} pageSizes={[2, 3]}
      locale={i18n.language} label={t("studio.syntheticTable")} empty={t("design.empty")}
      loading={state === "loading"} error={state === "error" ? t("studio.syntheticFailure") : undefined}
      searchPlaceholder={t("design.search")} messages={t("design.gridMessages", { returnObjects: true }) as DataGridMessages} />
    <p role="status">{t("studio.selected")} · {new Intl.NumberFormat(i18n.language).format(selected)}</p>
  </div>;
}

export function TickerDemo() {
  const { t, i18n } = useTranslation();
  const [value, setValue] = useState(27);
  return <div className="space-y-4 p-8">
    <p>{t("studio.synthetic")}</p>
    <NumberTicker value={value} locale={i18n.language} className="text-4xl font-semibold text-primary" />
    <div className="flex gap-2"><Button onClick={() => setValue((old) => old + 5)}>{t("studio.increase")}</Button><Button variant="outline" onClick={() => setValue((old) => Math.max(0, old - 5))}>{t("studio.decrease")}</Button></div>
  </div>;
}

export function ListDemo({ playing }: { playing: boolean }) {
  const { t, i18n } = useTranslation();
  const [items, setItems] = useState([1, 2]);
  const next = useRef(3);
  return <div className="space-y-4 p-5"><p>{t("studio.synthetic")}</p>
    <div className="flex gap-2"><Button onClick={() => { const id = next.current++; setItems((old) => [...old, id]); }}>{t("studio.add")}</Button><Button variant="outline" disabled={!items.length} onClick={() => setItems((old) => old.slice(0, -1))}>{t("studio.remove")}</Button></div>
    <AnimatedList paused={!playing} delay={1500}>{items.map((id) => <div key={id} className="rounded-control border border-border p-3">{t("studio.sample")} <bdi>{new Intl.NumberFormat(i18n.language).format(id)}</bdi></div>)}</AnimatedList>
  </div>;
}

export function ProcessDemo() {
  const { t, i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const [step, setStep] = useState(0);
  const [status, setStatus] = useState<"pending" | "completed" | "failed">("pending");
  return <div className="space-y-4 p-8"><Button onClick={() => { setStep(0); setStatus("pending"); setOpen(true); }}>{t("design.openLoader")}</Button><p>{t("design.loaderNote")}</p>
    <MultiStepLoader loading={open} current={step} status={status} errorMessage={t("studio.syntheticFailure")}
      steps={[{ text: t("design.step1") }, { text: t("design.step2") }, { text: t("design.step3") }]}
      title={t("design.loaderTitle")} closeLabel={t("design.close")} doneLabel={t("design.done")}
      progressLabel={(index, total, text) => `${new Intl.NumberFormat(i18n.language).format(Math.min(index + 1, total))} / ${new Intl.NumberFormat(i18n.language).format(total)} · ${status === "completed" ? t("studio.completed") : text}`}
      onClose={() => setOpen(false)} controls={<div className="mt-6 flex flex-wrap justify-center gap-2">
        <Button disabled={status !== "pending"} onClick={() => { const next = Math.min(3, step + 1); setStep(next); if (next === 3) setStatus("completed"); }}>{t("design.next")}</Button>
        <Button variant="outline" disabled={status !== "pending"} onClick={() => setStatus("failed")}>{t("studio.fail")}</Button>
        <Button variant="outline" onClick={() => setOpen(false)}>{t("design.close")}</Button>
      </div>} />
  </div>;
}

export function TimelineDemo() {
  const { t, i18n } = useTranslation();
  const container = useRef<HTMLDivElement>(null);
  const records = [
    { at: "2020-01-01T10:00:00Z", state: "completed", variant: "success" as const },
    { at: "2020-01-02T10:00:00Z", state: "pending", variant: "warning" as const },
    { at: "2020-01-03T10:00:00Z", state: "failed", variant: "error" as const },
  ].sort((a, b) => a.at.localeCompare(b.at));
  return <div ref={container} className="relative h-80 overflow-auto p-6 @container-size"><p className="mb-6 text-sm">{t("studio.synthetic")}</p>
    <Timeline container={container} items={records.map((record) => ({
      title: <time dateTime={record.at}>{new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium", timeZone: "UTC" }).format(new Date(record.at))}</time>,
      content: <div><Badge variant={record.variant}>{t(`studio.${record.state}`)}</Badge><p className="mt-2">{t("studio.syntheticRecord")}</p></div>,
    }))} />
  </div>;
}

export function StatefulDemo() {
  const { t } = useTranslation();
  const [pending, setPending] = useState(false);
  const [disabled, setDisabled] = useState(false);
  const settlement = useRef<{ resolve: () => void; reject: () => void } | null>(null);
  return <div className="space-y-4 p-6"><p>{t("studio.syntheticPromise")}</p>
    <StatefulButton disabled={disabled} successText={t("studio.completed")} errorText={t("studio.failed")} onClick={() => new Promise<void>((resolve, reject) => {
      setPending(true); settlement.current = { resolve: () => { resolve(); setPending(false); }, reject: () => { reject(new Error("synthetic")); setPending(false); } };
    })}>{t("studio.start")}</StatefulButton>
    <div className="flex flex-wrap gap-2">
      <Button disabled={!pending} onClick={() => settlement.current?.resolve()}>{t("studio.resolve")}</Button>
      <Button variant="outline" disabled={!pending} onClick={() => settlement.current?.reject()}>{t("studio.reject")}</Button>
      <Button variant="outline" disabled={pending} aria-pressed={disabled} onClick={() => setDisabled((old) => !old)}>{t("studio.disabled")}</Button>
    </div>
  </div>;
}

export function ShimmerDemo() {
  const { t, i18n } = useTranslation();
  const [disabled, setDisabled] = useState(false);
  const [count, setCount] = useState(0);
  return <div className="space-y-4 p-6"><ShimmerButton disabled={disabled} onClick={() => setCount((old) => old + 1)}>{t("design.try")} · {new Intl.NumberFormat(i18n.language).format(count)}</ShimmerButton><div><Button variant="outline" aria-pressed={disabled} onClick={() => setDisabled((old) => !old)}>{t("studio.disabled")}</Button></div></div>;
}

export function BlurDemo() {
  const { t } = useTranslation();
  const [version, setVersion] = useState(0);
  return <div className="space-y-4 p-6"><Button onClick={() => setVersion((old) => old + 1)}>{t("studio.replay")}</Button><BlurFade key={version}><p className="rounded-panel border border-border p-6">{t("studio.synthetic")}</p></BlurFade></div>;
}

export function DotDemo() {
  const { t } = useTranslation();
  return <div className="relative min-h-56 p-8"><DotPattern /><p className="relative z-10">{t("design.decorative")}</p></div>;
}
