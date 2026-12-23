// The analyses added in version 2. They share one layout: summary, findings with sources, table, method.
import { useTranslation } from "react-i18next";
import type { AnalysisResult } from "../../api/client";
import { Badge, Card, Table, fmtNum, fmtPercent } from "../../components/ui";

type Finding = { title: string; detail: string; confidence: string; evidence: { source_url: string; raw_record_id: string }[] };
type Row = Record<string, unknown>;
type Payload = { summary: string; table: Row[]; secondary_table: Row[]; findings: Finding[]; limitations: string[] };
type Battlecard = { competitor: string; cheapest_on: number; offers: number; tone: string | null; index_by_country: Record<string, number>; price_moves: { item: string; change_pct: number }[];
  promotions: { item: string; discount_pct: number }[]; missing_items: string[]; strengths: string[]; weaknesses: string[] };

const GENERIC = ["price_index", "promotions", "assortment", "anomalies", "forecast", "sentiment"];

function cell(key: string, v: unknown) {
  if (v == null || v === "") return "—";
  if (Array.isArray(v)) return v.join(", ");
  if (key.endsWith("_pct")) return fmtPercent(Number(v));
  return typeof v === "number" ? fmtNum(v) : key === "tone" || key === "kind" ? <Badge value={String(v)} /> : String(v);
}

function Rows({ rows }: { rows: Row[] }) {
  const { t } = useTranslation();
  const keys = Object.keys(rows[0]);
  return (
    <Table head={keys.map((k) => t(`col.${k}`, { defaultValue: k }))}>
      {rows.slice(0, 30).map((r, i) => <tr key={i}>{keys.map((k) => <td key={k} className={`px-3 py-1.5 ${typeof r[k] === "number" ? "text-end tabular-nums" : ""}`}><bdi>{cell(k, r[k])}</bdi></td>)}</tr>)}
    </Table>
  );
}

function Findings({ items }: { items: Finding[] }) {
  const { t } = useTranslation();
  return (
    <ul className="space-y-3">
      {items.map((f) => (
        <li key={f.title} className="border-s-2 border-primary ps-3">
          <p className="font-medium"><bdi>{f.title}</bdi> <span className="text-xs font-normal text-muted-foreground">{t("analysis.confidence", { level: t(`confidence.${f.confidence}`) })}</span></p>
          <p className="text-sm text-muted-foreground"><bdi>{f.detail}</bdi> {f.evidence.filter((e) => /^https?:/.test(e.source_url)).slice(0, 3).map((e, i) => <a key={i} href={e.source_url} target="_blank" rel="noreferrer" className="me-2 text-primary underline">{t("common.source")} {i + 1}</a>)}</p>
        </li>
      ))}
    </ul>
  );
}

function Battlecards({ cards }: { cards: Battlecard[] }) {
  const { t } = useTranslation();
  const lines = (c: Battlecard): [string, string[]][] => [
    ["strengths", c.strengths], ["weaknesses", c.weaknesses], ["moves", c.price_moves.map((m) => `${m.item} ${fmtPercent(m.change_pct)}`)],
    ["promotions", c.promotions.map((p) => `${p.item} −${fmtPercent(p.discount_pct)}`)], ["missing", c.missing_items]];
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {cards.map((c) => (
        <article key={c.competitor} className="space-y-2 rounded-lg border p-4 text-sm">
          <h3 className="flex items-center justify-between gap-2 font-semibold"><bdi>{c.competitor}</bdi>{c.tone && <Badge value={c.tone} />}</h3>
          <p className="text-muted-foreground">{t("card.cheapest", { count: c.cheapest_on, total: c.offers })}{Object.entries(c.index_by_country).map(([k, v]) => ` · ${k || t("col.index")} ${fmtNum(v)}`)}</p>
          {lines(c).filter(([, v]) => v.length).map(([k, v]) => <div key={k}><p className="text-xs font-medium text-muted-foreground">{t(`card.${k}`)}</p><ul className="list-disc ps-4">{v.map((x) => <li key={x}><bdi>{x}</bdi></li>)}</ul></div>)}
        </article>
      ))}
    </div>
  );
}

export function Briefing({ results }: { results: AnalysisResult[] }) {
  const { t } = useTranslation();
  const p = results.find((r) => r.analysis_type === "briefing")?.payload as Payload | undefined;
  return p ? <Card title={t("module.briefing")}>{p.findings.length ? <Findings items={p.findings} /> : <p className="text-sm text-muted-foreground"><bdi>{p.summary}</bdi></p>}</Card> : null;
}

export default function MoreAnalyses({ results }: { results: AnalysisResult[] }) {
  const { t } = useTranslation();
  const get = (type: string) => results.find((r) => r.analysis_type === type)?.payload as Payload | undefined;
  const cards = get("battlecards");
  return (
    <>
      {cards && <Card title={t("module.battlecards")}><Battlecards cards={cards.table as unknown as Battlecard[]} /></Card>}
      {GENERIC.map((type) => {
        const p = get(type);
        return p && (
          <Card key={type} title={t(`module.${type}`)} actions={<span className="text-sm text-muted-foreground"><bdi>{p.summary}</bdi></span>}>
            <div className="space-y-4">
              {p.findings.length > 0 && <Findings items={p.findings} />}
              {p.table.length > 0 ? <Rows rows={p.table} /> : <p className="text-sm text-muted-foreground">{t("analysis.noRows")}</p>}
              {type === "forecast" && p.secondary_table.length > 0 && <Rows rows={p.secondary_table} />}
              <ul className="list-disc ps-5 text-xs text-muted-foreground">{p.limitations.map((l) => <li key={l}><bdi>{l}</bdi></li>)}</ul>
            </div>
          </Card>
        );
      })}
    </>
  );
}
