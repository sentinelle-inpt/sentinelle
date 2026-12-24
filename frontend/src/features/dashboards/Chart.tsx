// Draws one query result. The table in "Data and sources" always holds the same figures.
import { useTranslation } from "react-i18next";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { QueryResult, Vocabulary, Widget } from "../../api/client";
import { Table, fmtNum } from "../../components/ui";
import { currentLanguage } from "../../i18n";
import { PERIODS, colorOf, shape, type Row } from "./shape";

const AXIS = { fontSize: 12, fill: "var(--muted-foreground)" };

export function fmtPeriod(v: unknown, dimension: string): string {
  if (!PERIODS.includes(dimension) || typeof v !== "string") return String(v ?? "—");
  return new Date(`${v}T12:00:00Z`).toLocaleDateString(currentLanguage().locale, dimension === "month" ? { month: "short", year: "numeric" } : { day: "numeric", month: "short" });
}

export function ResultTable({ result }: { result: QueryResult }) {
  const { t } = useTranslation();
  return (
    <Table head={[...result.by.map((d) => t(`col.${d}`)), `${t("col.value")}${result.unit ? ` (${result.unit})` : ""}`, t("col.n")]}>
      {(result.rows as Row[]).slice(0, 100).map((r, i) => (
        <tr key={i}>
          {result.by.map((d) => <td key={d} className="px-3 py-1.5"><bdi>{fmtPeriod(r[d], d)}</bdi></td>)}
          <td className="px-3 py-1.5 text-end tabular-nums">{fmtNum(r.value as number)}</td>
          <td className="px-3 py-1.5 text-end tabular-nums text-muted-foreground">{fmtNum(r.n as number)}</td>
        </tr>
      ))}
    </Table>
  );
}

function Heatmap({ result }: { result: QueryResult }) {
  const [a, b] = result.by, rows = result.rows as Row[];
  const lines = [...new Set(rows.map((r) => String(r[a] ?? "—")))].slice(0, 30), columns = [...new Set(rows.map((r) => String(r[b] ?? "—")))].sort().slice(0, 20);
  const at = new Map(rows.map((r) => [`${r[a] ?? "—"}|${r[b] ?? "—"}`, r.value as number]));
  const values = [...at.values()], low = Math.min(...values), span = Math.max(...values) - low || 1;
  return (
    <Table head={["", ...columns.map((c) => <bdi key={c}>{fmtPeriod(c, b)}</bdi>)]}>
      {lines.map((l) => (
        <tr key={l}>
          <th scope="row" className="px-3 py-1.5 text-start font-medium"><bdi>{fmtPeriod(l, a)}</bdi></th>
          {columns.map((c) => {
            const v = at.get(`${l}|${c}`);
            // One hue; at most 45% so that the text keeps its contrast in both themes.
            return <td key={c} className="px-3 py-1.5 text-end tabular-nums" style={v == null ? undefined : { background: `color-mix(in oklab, var(--chart-1) ${Math.round(5 + ((v - low) / span) * 40)}%, var(--card))` }}>{fmtNum(v)}</td>;
          })}
        </tr>
      ))}
    </Table>
  );
}

export default function Chart({ type, result, vocabulary }: { type: Widget["type"]; result: QueryResult; vocabulary: Vocabulary }) {
  const { t, i18n } = useTranslation();
  const rtl = i18n.dir() === "rtl", unit = result.unit ? ` ${result.unit}` : "";
  if (!result.rows.length) return <p className="py-8 text-center text-sm text-muted-foreground">{t("dash.noData")}</p>;
  if (type === "kpi") {
    const r = result.rows[0] as Row;
    return <div><p className="text-3xl font-semibold">{fmtNum(r.value as number)}<span className="text-base font-normal text-muted-foreground">{unit}</span></p><p className="mt-1 text-xs text-muted-foreground">{t("dash.offers", { count: r.n as number })}</p></div>;
  }
  if (type === "table") return <ResultTable result={result} />;
  if (type === "heatmap") return <Heatmap result={result} />;
  const s = shape(result), color = (n: string) => (s.series ? colorOf(n, s.series, vocabulary, s.names) : "var(--chart-1)");
  const tip = <Tooltip cursor={{ fill: "var(--muted)", stroke: "var(--border)" }} contentStyle={{ background: "var(--popover)", border: "1px solid var(--border)", borderRadius: 8 }} labelFormatter={(v) => fmtPeriod(v, s.x)} formatter={(v, n) => [`${fmtNum(Number(v))}${unit}`, s.series ? n : t("col.value")]} />;
  const legend = s.series && <Legend formatter={(v) => <span className="text-sm text-foreground">{v}</span>} />;
  const tall = type === "bar" ? Math.max(180, s.data.length * (s.series ? 14 * s.names.length + 18 : 34) + 50) : 280;
  return (
    <>
      <div dir="ltr"><ResponsiveContainer width="100%" height={tall}>
        {type === "line" ? (
          <LineChart data={s.data} margin={{ left: 8, right: 16, top: 8 }}>
            <CartesianGrid stroke="var(--border)" vertical={false} />
            <XAxis dataKey="x" reversed={rtl} tick={AXIS} tickFormatter={(v) => fmtPeriod(v, s.x)} minTickGap={24} />
            <YAxis orientation={rtl ? "right" : "left"} tick={AXIS} tickFormatter={(v) => fmtNum(v)} domain={["auto", "auto"]} width={64} />
            {tip}{legend}
            {s.names.map((n) => <Line key={n} dataKey={n} stroke={color(n)} strokeWidth={2} dot={s.data.length < 15 ? { r: 4, fill: color(n) } : false} activeDot={{ r: 5 }} connectNulls isAnimationActive={false} />)}
          </LineChart>
        ) : (
          <BarChart data={s.data} layout="vertical" barGap={2} margin={{ left: 8, right: 16 }}>
            <CartesianGrid stroke="var(--border)" horizontal={false} />
            <XAxis type="number" reversed={rtl} tick={AXIS} tickFormatter={(v) => fmtNum(v)} />
            <YAxis type="category" orientation={rtl ? "right" : "left"} dataKey="x" width={130} tick={AXIS} tickFormatter={(v) => fmtPeriod(v, s.x)} />
            {tip}{legend}
            {s.names.map((n) => <Bar key={n} dataKey={n} fill={color(n)} radius={[0, 4, 4, 0]} maxBarSize={22} isAnimationActive={false} />)}
          </BarChart>
        )}
      </ResponsiveContainer></div>
      {s.hidden > 0 && <p className="mt-2 text-xs text-muted-foreground">{t("dash.more", { count: s.hidden })}</p>}
    </>
  );
}
