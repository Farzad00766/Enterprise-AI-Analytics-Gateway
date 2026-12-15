import { useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button, MotionPolicy } from "@eaag/shared-ui";
import { DataGrid, type ColumnDef, type DataGridMessages } from "@eaag/shared-ui/velora-catalogue";
import { catalogue, type ComponentRecord } from "./catalogue";
import { ComponentPreview } from "./ComponentPreview";

export function DesignSystemPage() {
  const { t, i18n } = useTranslation();
  const [selected, setSelected] = useState("bento-grid");
  const [playing, setPlaying] = useState(false);
  const previewRef = useRef<HTMLElement>(null);
  // TanStack caches accessor values per row: locale changes need new row values,
  // not just a translated cell, so searching/sorting use the displayed language.
  const rows = useMemo(() => catalogue.map((item) => ({
    ...item, usage: t(`design.usages.${item.usage}`),
  })), [t]);
  const columns = useMemo<ColumnDef<ComponentRecord, unknown>[]>(() => [
    { accessorKey: "name", header: t("design.component"), cell: ({ row }) => <bdi>{row.original.name}</bdi> },
    { accessorKey: "usage", header: t("design.usage") },
    { id: "action", header: t("design.preview"), enableSorting: false, cell: ({ row }) =>
      <Button size="sm" variant="outline" aria-label={`${t("design.preview")} ${row.original.name}`} onClick={() => {
        setSelected(row.original.id); setPlaying(false);
        previewRef.current?.scrollIntoView?.({ block: "start" });
        previewRef.current?.focus({ preventScroll: true });
      }}>{t("design.preview")}</Button> },
  ], [t]);
  const selectedRecord = catalogue.find((item) => item.id === selected)!;
  return <div className="mx-auto flex max-w-6xl flex-col gap-6">
    <div><h1 className="text-2xl font-bold">{t("design.title")}</h1><p className="mt-2 text-sm text-muted-foreground">{t("design.introduction")}</p></div>
    <section ref={previewRef} tabIndex={-1} aria-labelledby="component-preview-title" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="component-preview-title" className="font-semibold"><bdi>{selectedRecord.name}</bdi></h2>
        <Button variant="outline" aria-pressed={playing} onClick={() => setPlaying((value) => !value)}>{t(playing ? "design.pause" : "design.play")}</Button>
      </div>
      <p className="text-xs text-muted-foreground">{t("design.previewNote")}</p>
      <MotionPolicy paused={!playing}>
        <div className="eaag-preview" data-motion-paused={!playing}>
          <ComponentPreview key={`${selected}:${playing}`} id={selected} playing={playing} />
        </div>
      </MotionPolicy>
      <a className="inline-block text-xs underline" href={`https://velora.colorlib.com/components/${selected}`} target="_blank" rel="noreferrer">{t("design.officialSource")}</a>
    </section>
    <section id="catalogue" className="space-y-3" aria-labelledby="component-catalogue-title">
      <h2 id="component-catalogue-title" className="font-semibold">{t("design.catalogue")}</h2>
      <DataGrid data={rows} columns={columns} getRowId={(row) => row.id}
        locale={i18n.language} label={t("design.catalogue")} searchPlaceholder={t("design.search")}
        empty={t("design.empty")} pageSize={6} pageSizes={[6, 12, 24]}
        messages={t("design.gridMessages", { returnObjects: true }) as DataGridMessages} />
    </section>
  </div>;
}
