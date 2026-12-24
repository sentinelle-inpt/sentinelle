// Data Explorer: read-only raw and processed records + quality indicators (owner: P2, fields from P4).
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, fetchBlob, type Page, type ProcessedRecord, type RawRecord } from "../../api/client";
import { Badge, Button, Card, Empty, Input, Stat, Table, fmtNum } from "../../components/ui";
import ExecutionPicker from "../executions/ExecutionPicker";
import { pickExecution, useExecution, useExecutions } from "../executions/useExecutions";
import type { TabProps } from "../projects/ProjectPage";

type Quality = { raw_records: number; processed_records: number; duplicates_removed: number; completeness: Record<string, number>; warnings: string[] };

export default function DataExplorerTab({ projectId, executionId, setExecutionId }: TabProps) {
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

  if (!list.data?.length) return <Empty>Run an execution first.</Empty>;
  const q = detail.data?.quality as Quality | null | undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <ExecutionPicker list={list.data} value={ex?.id} onChange={setExecutionId} />
        <div className="flex gap-1">
          <Button variant={view === "processed" ? "primary" : "secondary"} onClick={() => setView("processed")}>Processed records</Button>
          <Button variant={view === "raw" ? "primary" : "secondary"} onClick={() => setView("raw")}>Raw records</Button>
        </div>
      </div>

      {q && (
        <div className="grid gap-4 sm:grid-cols-4">
          <Stat label="Raw records" value={q.raw_records} />
          <Stat label="Processed" value={q.processed_records} sub={`${q.duplicates_removed} duplicates removed`} />
          {Object.entries(q.completeness).slice(0, 2).map(([k, v]) => (
            <Stat key={k} label={`${k} filled`} value={`${Math.round(v * 100)}%`} />
          ))}
        </div>
      )}
      {q?.warnings.map((w) => <p key={w} className="rounded-lg bg-amber-50 px-4 py-2 text-sm text-amber-800">⚠ {w}</p>)}

      {view === "processed" ? (
        <Card title={`Processed records (${processed.data?.total ?? 0})`} actions={<Input className="w-56" placeholder="Search text…" value={search} onChange={(e) => setSearch(e.target.value)} />}>
          <Table head={["Competitor", "Entity", "Price", "Availability", "Language", "Attributes", "Source"]}>
            {processed.data?.items.map((p) => (
              <tr key={p.id}>
                <td className="px-3 py-2">{p.competitor ?? "—"}</td>
                <td className="px-3 py-2 font-medium">{p.entity}</td>
                <td className="px-3 py-2 text-right">{p.price != null ? `${fmtNum(p.price)} ${p.currency ?? ""}` : p.record_type === "product_offer" ? <span className="text-red-600">missing</span> : "—"}</td>
                <td className="px-3 py-2"><Badge value={p.availability} /></td>
                <td className="px-3 py-2">{p.language ?? "—"}</td>
                <td className="px-3 py-2 text-xs text-slate-500">{Object.entries(p.attributes).map(([k, v]) => `${k}: ${v}`).join(" · ")}</td>
                <td className="max-w-[14rem] truncate px-3 py-2 text-xs"><a className="text-indigo-600 hover:underline" href={p.source_url} target="_blank" rel="noreferrer">{p.source_url}</a></td>
              </tr>
            ))}
          </Table>
        </Card>
      ) : (
        <Card title={`Raw records, exactly as collected (${raw.data?.total ?? 0})`}>
          <Table head={["Competitor", "Type", "Fields", "Evidence", "Hash"]}>
            {raw.data?.items.map((r) => (
              <tr key={r.id}>
                <td className="px-3 py-2">{r.competitor ?? "—"}</td>
                <td className="px-3 py-2">{r.record_type.replace(/_/g, " ")}</td>
                <td className="px-3 py-2 font-mono text-xs">{Object.entries(r.fields).map(([k, v]) => <div key={k}><span className="text-slate-400">{k}:</span> {String(v ?? "")}</div>)}</td>
                <td className="px-3 py-2 text-xs">
                  {r.screenshot_key && <button className="text-indigo-600 hover:underline" onClick={() => openEvidence(r.screenshot_key!)}>screenshot</button>}
                </td>
                <td className="px-3 py-2 font-mono text-xs text-slate-500">{r.content_hash.slice(0, 8)}</td>
              </tr>
            ))}
          </Table>
        </Card>
      )}

      {shot && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-6" onClick={() => setShot(null)}>
          <img src={shot} alt="Page screenshot taken by the headless browser" className="max-h-full max-w-5xl overflow-auto rounded-lg bg-white" />
        </div>
      )}
    </div>
  );
}
