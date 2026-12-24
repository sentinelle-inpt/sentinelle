// Analysis: competitor comparison and price monitoring, every finding linked to its evidence (owner: M6).
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type AnalysisResult } from "../../api/client";
import { Badge, Card, Empty, Stat, Table, fmtNum, fmtPercent } from "../../components/ui";
import ExecutionPicker from "../executions/ExecutionPicker";
import { pickExecution, useExecutions } from "../executions/useExecutions";
import type { TabProps } from "../projects/ProjectPage";
import ChooseAnalyses from "./ChooseAnalyses";
import MoreAnalyses, { Briefing } from "./MoreAnalyses";
import SwotSection, { type SwotRow } from "./SwotSection";
import TrendsSection, { type Share, type TrendRow } from "./TrendsSection";

type Row = Record<string, unknown> & { entity: string; cheapest?: string | null; lowest?: string[]; gap_pct?: number | null; currencies?: string[] };
type Profile = { competitor: string; offers: number; cheapest_on: number; avg_price_index: number | null };
type Finding = { title: string; detail: string; confidence: string; evidence: { source_url: string; raw_record_id: string }[] };
type Payload = { summary: string; table: Row[]; secondary_table: Profile[]; findings: Finding[]; limitations: string[]; method_version: string };

const COLORS = [1, 2, 3, 4, 5, 6, 7, 8].map((n) => `var(--chart-${n})`);

const AXIS = { fontSize: 12, fill: "var(--muted-foreground)" };

export default function AnalysisTab({ projectId, executionId, setExecutionId }: TabProps) {
  const { t, i18n } = useTranslation();
  const list = useExecutions(projectId);
  const ex = pickExecution(list.data, executionId);
  const { data } = useQuery({ queryKey: ["results", ex?.id], enabled: !!ex,
    queryFn: () => api.get<AnalysisResult[]>(`/api/executions/${ex!.id}/results`) });

  if (!list.data?.length) return <Empty>{t("common.runFirst")}</Empty>;
  const comp = data?.find((r) => r.analysis_type === "competitor_comparison")?.payload as Payload | undefined;
  const mon = data?.find((r) => r.analysis_type === "price_monitoring")?.payload as Payload | undefined;
  const swot = data?.find((r) => r.analysis_type === "swot")?.payload as (Omit<Payload, "table"> & { table: SwotRow[] }) | undefined;
  const trends = data?.find((r) => r.analysis_type === "trend_detection")?.payload as
    (Omit<Payload, "table" | "secondary_table"> & { table: TrendRow[]; secondary_table: Share[] }) | undefined;
  const rtl = i18n.dir() === "rtl";
  const competitors = comp?.secondary_table.map((p) => p.competitor) ?? [];
  const compared = comp?.table.filter((r) => r.gap_pct != null) ?? [];
  const chart = compared.map((r) => Object.fromEntries([["entity", r.entity], ...competitors.map((c) => [c, r[c]])]));

  return (
    <div className="space-y-6">
      <ExecutionPicker list={list.data} value={ex?.id} onChange={setExecutionId} />
      {data && <Briefing results={data} />}
      {!comp && <Empty>{t("analysis.none")}</Empty>}
      {comp && <>
        <p className="text-sm text-muted-foreground"><bdi>{comp.summary}</bdi></p>
        <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-6">
          {comp.secondary_table.map((p) => (
            <Stat key={p.competitor} label={p.competitor} value={p.cheapest_on} sub={t("analysis.cheapestOn", { index: fmtNum(p.avg_price_index), count: p.offers })} />
          ))}
        </div>

        <Card title={t("analysis.findings")}>
          <ul className="space-y-3">
            {comp.findings.concat(mon?.findings ?? [], trends?.findings ?? []).map((f) => (
              <li key={f.title} className="border-s-2 border-primary ps-3">
                <p className="font-medium"><bdi>{f.title}</bdi> <span className="ms-1 text-xs font-normal text-muted-foreground">{t("analysis.confidence", { level: t(`confidence.${f.confidence}`) })}</span></p>
                <p className="text-sm text-muted-foreground"><bdi>{f.detail}</bdi></p>
                <p className="mt-1 text-xs text-muted-foreground">{t("analysis.evidence")} {f.evidence.slice(0, 4).map((e, i) => (
                  <a key={i} href={e.source_url} target="_blank" rel="noreferrer" className="me-2 text-primary hover:underline">{t("analysis.record", { id: e.raw_record_id.slice(0, 8) })}</a>
                ))}</p>
              </li>
            ))}
          </ul>
        </Card>

        {chart.length > 0 && (
          <Card title={t("analysis.priceChart")}>
            <div dir="ltr"><ResponsiveContainer width="100%" height={Math.max(220, chart.length * 70)}>
              <BarChart data={chart} layout="vertical" margin={rtl ? { left: 20, right: 40 } : { left: 40, right: 20 }}>
                <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" horizontal={false} />
                <XAxis tick={AXIS} type="number" reversed={rtl} tickFormatter={(v) => fmtNum(v)} />
                <YAxis type="category" orientation={rtl ? "right" : "left"} dataKey="entity" width={170} tick={AXIS} />
                <Tooltip contentStyle={{ background: "var(--popover)", border: "1px solid var(--border)", borderRadius: 8 }} formatter={(v) => fmtNum(Number(v))} />
                <Legend />
                {competitors.map((c, i) => <Bar key={c} dataKey={c} fill={COLORS[i % COLORS.length]} radius={[0, 4, 4, 0]} isAnimationActive={false} />)}
              </BarChart>
            </ResponsiveContainer></div>
          </Card>
        )}

        <Card title={t("analysis.table")}>
          <Table head={[t("common.product"), ...competitors, t("analysis.cheapest"), t("analysis.gap")]}>
            {comp.table.map((r) => (
              <tr key={r.entity}>
                <td className="px-3 py-2 font-medium">{r.entity}</td>
                {competitors.map((c) => (
                  <td key={c} className={`px-3 py-2 text-end ${r.gap_pct && (r.lowest ?? [r.cheapest]).includes(c) ? "bg-success-soft font-semibold text-success" : ""}`}>
                    {fmtNum(r[c] as number | null)}
                  </td>
                ))}
                <td className="px-3 py-2">{r.cheapest ?? (r.lowest?.length ? (r.gap_pct ? r.lowest.join(", ") : t("analysis.samePrice")) : (r.currencies?.length ?? 0) > 1 ? <span className="text-warning">{t("analysis.mixed")}: {r.currencies!.join(", ")}</span> : "—")}</td>
                <td className="px-3 py-2 text-end">{r.gap_pct != null ? fmtPercent(r.gap_pct) : "—"}</td>
              </tr>
            ))}
          </Table>
        </Card>
      </>}

      {mon && (
        <Card title={t("analysis.monitoring")} actions={<span className="text-sm text-muted-foreground"><bdi>{mon.summary}</bdi></span>}>
          {mon.table.length > 0 ? (
            <Table head={[t("common.competitor"), t("common.product"), t("analysis.previous"), t("analysis.current"), t("analysis.change")]}>
              {mon.table.map((r, i) => (
                <tr key={i}>
                  <td className="px-3 py-2">{String(r.competitor)}</td>
                  <td className="px-3 py-2">{r.entity}</td>
                  <td className="px-3 py-2 text-end">{fmtNum(r.previous as number | null)}</td>
                  <td className="px-3 py-2 text-end">{fmtNum(r.current as number)}</td>
                  <td className="px-3 py-2"><Badge value={String(r.change)} /> {r.change_pct ? fmtPercent(Number(r.change_pct)) : ""}</td>
                </tr>
              ))}
            </Table>
          ) : <Empty>{t("analysis.baseline")}</Empty>}
        </Card>
      )}

      {swot && <SwotSection rows={swot.table} summary={swot.summary} />}
      {trends && <TrendsSection rows={trends.table} share={trends.secondary_table} summary={trends.summary} />}

      {data && <MoreAnalyses results={data} />}
      <ChooseAnalyses projectId={projectId} />

      {comp && (
        <Card title={t("analysis.limitations")}>
          <ul className="list-disc space-y-1 ps-5 text-sm text-muted-foreground">
            {[...comp.limitations, ...(mon?.limitations ?? []), ...(swot?.limitations ?? []), ...(trends?.limitations ?? [])].map((l) => <li key={l}><bdi>{l}</bdi></li>)}
          </ul>
        </Card>
      )}
    </div>
  );
}
