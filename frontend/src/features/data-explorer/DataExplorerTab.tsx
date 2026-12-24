// Data Explorer: read-only raw and processed records + quality indicators (owner: M2, fields from M4).
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { Dialog } from "radix-ui";
import { api, fetchBlob, type Page, type ProcessedRecord, type RawRecord } from "../../api/client";
import { Badge, Button, Card, Empty, Input, Stat, Table, fmtNum } from "../../components/ui";
import ExecutionPicker from "../executions/ExecutionPicker";
import { pickExecution, useExecution, useExecutions } from "../executions/useExecutions";
import type { TabProps } from "../projects/ProjectPage";

type Quality = { raw_records: number; processed_records: number; duplicates_removed: number; completeness: Record<string, number>; warnings: string[] };

export default function DataExplorerTab({ projectId, executionId, setExecutionId }: TabProps) {
  const { t } = useTranslation();
  const list = useExecutions(projectId);
  const ex = pickExecution(list.data, executionId);
  const detail = useExecution(ex?.id);
  const [view, setView] = useState<"processed" | "raw">("processed");
  const [search, setSearch] = useState("");
  const [shot, setShot] = useState<string | null>(null);

  const processed = useQuery({
    queryKey: ["processed", ex?.id, search], enabled: !!ex && view === "processed",
    queryFn: () => api.get<Page<ProcessedRecord>>(`/api/executions/${ex!.id}/processed?limit=200&search=${encodeURIComponent(search)}`),
  });
  const raw = useQuery({
    queryKey: ["raw", ex?.id], enabled: !!ex && view === "raw",
    queryFn: () => api.get<Page<RawRecord>>(`/api/executions/${ex!.id}/records?limit=200`),
  });

  async function openEvidence(key: string) {
    setShot(URL.createObjectURL(await fetchBlob(`/api/executions/${ex!.id}/evidence?key=${encodeURIComponent(key)}`)));
  }

  if (!list.data?.length) return <Empty>{t("common.runFirst")}</Empty>;
  const q = detail.data?.quality as Quality | null | undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <ExecutionPicker list={list.data} value={ex?.id} onChange={setExecutionId} />
        <div className="flex gap-1">
          <Button variant={view === "processed" ? "primary" : "secondary"} onClick={() => setView("processed")}>{t("data.processed")}</Button>
          <Button variant={view === "raw" ? "primary" : "secondary"} onClick={() => setView("raw")}>{t("data.raw")}</Button>
        </div>
      </div>

      {q && (
        <div className="grid gap-4 sm:grid-cols-4">
          <Stat label={t("data.raw")} value={q.raw_records} />
          <Stat label={t("data.processedShort")} value={q.processed_records} sub={t("data.duplicates", { count: q.duplicates_removed })} />
          {Object.entries(q.completeness).slice(0, 2).map(([k, v]) => (
            <Stat key={k} label={t("data.filled", { field: k === "price" ? t("common.price") : k === "entity" ? t("data.entity") : k })} value={`${Math.round(v * 100)}%`} />
          ))}
        </div>
      )}
      {q?.warnings.map((w) => <p key={w} className="rounded-lg bg-warning-soft px-4 py-2 text-sm text-warning">⚠ {w}</p>)}

      {view === "processed" ? (
        <Card title={`${t("data.processed")} (${processed.data?.total ?? 0})`} actions={<Input className="w-56" placeholder={t("data.search")} aria-label={t("data.search")} value={search} onChange={(e) => setSearch(e.target.value)} />}>
          <Table head={[t("common.competitor"), t("data.entity"), t("common.price"), t("data.availability"), t("data.language"), t("data.attributes"), t("common.source")]}>
            {processed.data?.items.map((p) => (
              <tr key={p.id}>
                <td className="px-3 py-2">{p.competitor ?? "—"}</td>
                <td className="px-3 py-2 font-medium">{p.entity}</td>
                <td className="px-3 py-2 text-end">{p.price != null ? `${fmtNum(p.price)} ${p.currency ?? ""}` : p.record_type === "product_offer" ? <span className="text-danger">{t("data.missing")}</span> : "—"}</td>
                <td className="px-3 py-2"><Badge value={p.availability} /></td>
                <td className="px-3 py-2">{p.language ?? "—"}</td>
                <td className="px-3 py-2 text-xs text-muted-foreground">{Object.entries(p.attributes).map(([k, v]) => `${k}: ${v}`).join(" · ")}</td>
                <td className="max-w-[14rem] truncate px-3 py-2 text-xs"><a className="text-primary hover:underline" href={p.source_url} target="_blank" rel="noreferrer">{p.source_url}</a></td>
              </tr>
            ))}
          </Table>
        </Card>
      ) : (
        <Card title={t("data.rawTitle", { count: raw.data?.total ?? 0 })}>
          <Table head={[t("common.competitor"), t("common.type"), t("data.fields"), t("data.evidence"), t("data.hash")]}>
            {raw.data?.items.map((r) => (
              <tr key={r.id}>
                <td className="px-3 py-2">{r.competitor ?? "—"}</td>
                <td className="px-3 py-2">{t(`recordType.${r.record_type}`)}</td>
                <td className="px-3 py-2 font-mono text-xs">{Object.entries(r.fields).map(([k, v]) => <div key={k}><span className="text-muted-foreground">{k}:</span> {String(v ?? "")}</div>)}</td>
                <td className="px-3 py-2 text-xs">
                  {r.screenshot_key && <button className="text-primary hover:underline" onClick={() => openEvidence(r.screenshot_key!)}>{t("data.screenshot")}</button>}
                </td>
                <td className="px-3 py-2 font-mono text-xs text-muted-foreground">{r.content_hash.slice(0, 8)}</td>
              </tr>
            ))}
          </Table>
        </Card>
      )}

      {shot && (
        <Dialog.Root open onOpenChange={() => { URL.revokeObjectURL(shot); setShot(null); }}>
          <Dialog.Portal>
            <Dialog.Overlay className="fixed inset-0 z-40 bg-black/60" />
            <Dialog.Content aria-describedby={undefined} className="fixed inset-6 z-50 mx-auto flex max-w-5xl flex-col gap-3 rounded-xl border bg-popover p-4">
              <div className="flex items-center justify-between"><Dialog.Title className="text-sm font-medium">{t("data.screenshotAlt")}</Dialog.Title>
                <Dialog.Close asChild><Button variant="secondary">{t("common.close")}</Button></Dialog.Close></div>
              <div className="min-h-0 flex-1 overflow-auto"><img src={shot} alt={t("data.screenshotAlt")} className="w-full rounded-lg" /></div>
            </Dialog.Content>
          </Dialog.Portal>
        </Dialog.Root>
      )}
    </div>
  );
}
