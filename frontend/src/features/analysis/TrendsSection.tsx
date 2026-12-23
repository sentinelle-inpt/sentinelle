// News trends: share of voice and rising terms (owner: M6 visualization, data from M5).
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, Card, Table } from "../../components/ui";

export type TrendRow = { term: string; kind: string; current: number; previous: number | null; trend: string };
export type Share = { competitor: string; mentions: number; share_pct: number };

export default function TrendsSection({ rows, share, summary }: { rows: TrendRow[]; share: Share[]; summary: string }) {
  return (
    <Card title="News trends" actions={<span className="text-sm text-slate-500">{summary}</span>}>
      <div className="grid gap-6 lg:grid-cols-2">
        <div>
          <p className="mb-2 text-sm font-medium text-slate-700">Share of voice in the news</p>
          {share.length ? (
            <ResponsiveContainer width="100%" height={Math.max(160, share.length * 48)}>
              <BarChart data={share} layout="vertical" margin={{ left: 20, right: 30 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" unit="%" domain={[0, 100]} />
                <YAxis type="category" dataKey="competitor" width={110} tick={{ fontSize: 12 }} />
                <Tooltip formatter={(v, _n, p) => [`${v}% (${(p.payload as Share).mentions} articles)`, "Share"]} />
                <Bar dataKey="share_pct" fill="#4f46e5" radius={[0, 4, 4, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          ) : <p className="text-sm text-slate-500">No competitor mentioned.</p>}
        </div>
        <Table head={["Term", "Kind", "Now", "Before", "Trend"]}>
          {rows.slice(0, 12).map((r) => (
            <tr key={`${r.kind}-${r.term}`}>
              <td className="px-3 py-1.5 font-medium">{r.term}</td>
              <td className="px-3 py-1.5 text-slate-500">{r.kind}</td>
              <td className="px-3 py-1.5 text-right">{r.current}</td>
              <td className="px-3 py-1.5 text-right">{r.previous ?? "—"}</td>
              <td className="px-3 py-1.5"><Badge value={r.trend} /></td>
            </tr>
          ))}
        </Table>
      </div>
    </Card>
  );
}
