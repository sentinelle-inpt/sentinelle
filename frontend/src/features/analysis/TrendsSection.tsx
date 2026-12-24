// News trends: share of voice and rising terms (owner: M6 visualization, data from M5).
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useTranslation } from "react-i18next";
import { Badge, Card, Table } from "../../components/ui";

export type TrendRow = { term: string; kind: string; current: number; previous: number | null; trend: string };
export type Share = { competitor: string; mentions: number; share_pct: number };

const AXIS = { fontSize: 12, fill: "var(--muted-foreground)" };

export default function TrendsSection({ rows, share, summary }: { rows: TrendRow[]; share: Share[]; summary: string }) {
  const { t, i18n } = useTranslation();
  const rtl = i18n.dir() === "rtl";
  return (
    <Card title={t("trends.title")} actions={<span className="text-sm text-muted-foreground"><bdi>{summary}</bdi></span>}>
      <div className="grid gap-6 lg:grid-cols-2">
        <div>
          <p className="mb-2 text-sm font-medium text-foreground">{t("trends.share")}</p>
          {share.length ? (
            <div dir="ltr"><ResponsiveContainer width="100%" height={Math.max(160, share.length * 48)}>
              <BarChart data={share} layout="vertical" margin={rtl ? { left: 30, right: 20 } : { left: 20, right: 30 }}>
                <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" horizontal={false} />
                <XAxis tick={AXIS} type="number" reversed={rtl} unit="%" domain={[0, 100]} />
                <YAxis type="category" orientation={rtl ? "right" : "left"} dataKey="competitor" width={110} tick={AXIS} />
                <Tooltip contentStyle={{ background: "var(--popover)", border: "1px solid var(--border)", borderRadius: 8 }} formatter={(v, _n, p) => [`${v}% (${t("trends.articles", { count: (p.payload as Share).mentions })})`, t("trends.shareShort")]} />
                <Bar dataKey="share_pct" fill="var(--chart-1)" radius={[0, 4, 4, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer></div>
          ) : <p className="text-sm text-muted-foreground">{t("trends.none")}</p>}
        </div>
        <Table head={[t("trends.term"), t("common.type"), t("trends.now"), t("trends.before"), t("trends.trend")]}>
          {rows.slice(0, 12).map((r) => (
            <tr key={`${r.kind}-${r.term}`}>
              <td className="px-3 py-1.5 font-medium">{r.term}</td>
              <td className="px-3 py-1.5 text-muted-foreground">{t(`kind.${r.kind}`)}</td>
              <td className="px-3 py-1.5 text-end">{r.current}</td>
              <td className="px-3 py-1.5 text-end">{r.previous ?? "—"}</td>
              <td className="px-3 py-1.5"><Badge value={r.trend} /></td>
            </tr>
          ))}
        </Table>
      </div>
    </Card>
  );
}
