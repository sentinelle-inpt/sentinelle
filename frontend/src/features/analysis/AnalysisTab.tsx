// Analysis: competitor comparison and price monitoring, every finding linked to its evidence (owner: M6).
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type AnalysisResult } from "../../api/client";
import { Badge, Card, Empty, Stat, Table, fmtNum } from "../../components/ui";
import ExecutionPicker from "../executions/ExecutionPicker";
import { pickExecution, useExecutions } from "../executions/useExecutions";
import type { TabProps } from "../projects/ProjectPage";
import { AnalysisTab as GenericAnalysisTab } from "../projects/ResultPanels";
import SwotSection, { type SwotRow } from "./SwotSection";
import TrendsSection, { type Share, type TrendRow } from "./TrendsSection";

type Row = Record<string, unknown> & { entity: string; cheapest?: string | null; gap_pct?: number | null };
type Profile = { competitor: string; offers: number; cheapest_on: number; avg_price_index: number | null };
type Finding = { title: string; detail: string; confidence: string; evidence: { source_url: string; raw_record_id: string }[] };
type Payload = { summary: string; table: Row[]; secondary_table: Profile[]; findings: Finding[]; limitations: string[]; method_version: string };

const COLORS = ["#4f46e5", "#0891b2", "#d97706", "#db2777", "#16a34a", "#7c3aed"];

// True when a payload follows the analytics contract (summary, table, findings...).
const structured = (p: unknown) =>
  !!p && typeof p === "object" && Array.isArray((p as Payload).table) && Array.isArray((p as Payload).findings);

export default function AnalysisTab(props: TabProps) {
  const { projectId, executionId, setExecutionId } = props;
  const list = useExecutions(projectId);
  const ex = pickExecution(list.data, executionId);
  const { data } = useQuery({ queryKey: ["results", ex?.id], enabled: !!ex,
    queryFn: () => api.get<AnalysisResult[]>(`/api/executions/${ex!.id}/results`) });

  if (!list.data?.length) return <Empty>Run an execution first.</Empty>;
  // Payloads outside the contract (e.g. the offline rehearsal fixtures) use M2's generic reader.
  if (data?.some((r) => !structured(r.payload))) return <GenericAnalysisTab {...props} />;
  const comp = data?.find((r) => r.analysis_type === "competitor_comparison")?.payload as Payload | undefined;
  const mon = data?.find((r) => r.analysis_type === "price_monitoring")?.payload as Payload | undefined;
  const swot = data?.find((r) => r.analysis_type === "swot")?.payload as (Omit<Payload, "table"> & { table: SwotRow[] }) | undefined;
  const trends = data?.find((r) => r.analysis_type === "trend_detection")?.payload as
    (Omit<Payload, "table" | "secondary_table"> & { table: TrendRow[]; secondary_table: Share[] }) | undefined;
  const competitors = comp?.secondary_table.map((p) => p.competitor) ?? [];
  const compared = comp?.table.filter((r) => r.gap_pct != null) ?? [];
  const chart = compared.map((r) => Object.fromEntries([["entity", r.entity], ...competitors.map((c) => [c, r[c]])]));

  return (
    <div className="space-y-6">
      <ExecutionPicker list={list.data} value={ex?.id} onChange={setExecutionId} />
      {!comp && <Empty>No analysis for this execution yet.</Empty>}
      {comp && <>
        <p className="text-sm text-slate-600">{comp.summary}</p>
        <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-6">
          {comp.secondary_table.map((p) => (
            <Stat key={p.competitor} label={p.competitor} value={p.cheapest_on} sub={`cheapest on · index ${p.avg_price_index ?? "—"} · ${p.offers} offers`} />
          ))}
        </div>

        <Card title="Key findings">
          <ul className="space-y-3">
            {comp.findings.concat(mon?.findings ?? [], trends?.findings ?? []).map((f) => (
              <li key={f.title} className="border-l-4 border-indigo-500 pl-3">
                <p className="font-medium">{f.title} <span className="ml-1 text-xs font-normal text-slate-500">confidence: {f.confidence}</span></p>
                <p className="text-sm text-slate-600">{f.detail}</p>
                <p className="mt-1 text-xs text-slate-500">Evidence: {f.evidence.slice(0, 4).map((e, i) => (
                  <a key={i} href={e.source_url} target="_blank" rel="noreferrer" className="mr-2 text-indigo-600 hover:underline">record {e.raw_record_id.slice(0, 8)}</a>
                ))}</p>
              </li>
            ))}
          </ul>
        </Card>

        {chart.length > 0 && (
          <Card title="Price per product and competitor">
            <ResponsiveContainer width="100%" height={Math.max(220, chart.length * 70)}>
              <BarChart data={chart} layout="vertical" margin={{ left: 40, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" tickFormatter={(v) => fmtNum(v)} />
                <YAxis type="category" dataKey="entity" width={170} tick={{ fontSize: 12 }} />
                <Tooltip formatter={(v) => fmtNum(Number(v))} />
                <Legend />
                {competitors.map((c, i) => <Bar key={c} dataKey={c} fill={COLORS[i % COLORS.length]} radius={[0, 4, 4, 0]} isAnimationActive={false} />)}
              </BarChart>
            </ResponsiveContainer>
          </Card>
        )}

        <Card title="Comparison table">
          <Table head={["Product", ...competitors, "Cheapest", "Gap"]}>
            {comp.table.map((r) => (
              <tr key={r.entity}>
                <td className="px-3 py-2 font-medium">{r.entity}</td>
                {competitors.map((c) => (
                  <td key={c} className={`px-3 py-2 text-right ${r.cheapest === c ? "bg-emerald-50 font-semibold text-emerald-800" : ""}`}>
                    {fmtNum(r[c] as number | null)}
                  </td>
                ))}
                <td className="px-3 py-2">{r.cheapest ?? "—"}</td>
                <td className="px-3 py-2 text-right">{r.gap_pct != null ? `${r.gap_pct}%` : "—"}</td>
              </tr>
            ))}
          </Table>
        </Card>
      </>}

      {mon && (
        <Card title="Price monitoring" actions={<span className="text-sm text-slate-500">{mon.summary}</span>}>
          {mon.table.length > 0 ? (
            <Table head={["Competitor", "Product", "Previous", "Current", "Change"]}>
              {mon.table.map((r, i) => (
                <tr key={i}>
                  <td className="px-3 py-2">{String(r.competitor)}</td>
                  <td className="px-3 py-2">{r.entity}</td>
                  <td className="px-3 py-2 text-right">{fmtNum(r.previous as number | null)}</td>
                  <td className="px-3 py-2 text-right">{fmtNum(r.current as number)}</td>
                  <td className="px-3 py-2"><Badge value={String(r.change)} /> {r.change_pct ? `${r.change_pct}%` : ""}</td>
                </tr>
              ))}
            </Table>
          ) : <Empty>Baseline recorded. Run the project again to see price changes.</Empty>}
        </Card>
      )}

      {swot && <SwotSection rows={swot.table} summary={swot.summary} />}
      {trends && <TrendsSection rows={trends.table} share={trends.secondary_table} summary={trends.summary} />}

      {comp && (
        <Card title="Limitations">
          <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600">
            {[...comp.limitations, ...(mon?.limitations ?? []), ...(swot?.limitations ?? []), ...(trends?.limitations ?? [])].map((l) => <li key={l}>{l}</li>)}
          </ul>
        </Card>
      )}
    </div>
  );
}
