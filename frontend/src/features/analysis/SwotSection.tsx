// Data-derived SWOT per competitor (owner: M6 visualization, data from M5).
import { Card, fmtNum } from "../../components/ui";
import { useTranslation } from "react-i18next";

type Item = { text: string; evidence: { source_url: string; raw_record_id: string }[] };
export type SwotRow = { competitor: string; price_index: number | null; strengths: Item[]; weaknesses: Item[]; opportunities: Item[]; threats: Item[] };

const QUADRANTS = [
  ["strengths", "border-success/30 bg-success-soft"],
  ["weaknesses", "border-danger/30 bg-danger-soft"],
  ["opportunities", "border-info/30 bg-info-soft"],
  ["threats", "border-warning/30 bg-warning-soft"],
] as const;

export default function SwotSection({ rows, summary }: { rows: SwotRow[]; summary: string }) {
  const { t } = useTranslation();
  return (
    <Card title={t("swot.title")} actions={<span className="text-sm text-muted-foreground"><bdi>{summary}</bdi></span>}>
      <div className="grid gap-6 xl:grid-cols-3">
        {rows.map((r) => (
          <div key={r.competitor}>
            <p className="mb-2 font-semibold">{r.competitor}
              {r.price_index != null && <span className="ms-2 text-xs font-normal text-muted-foreground">{t("swot.index", { value: fmtNum(r.price_index) })}</span>}
            </p>
            <div className="grid gap-2 sm:grid-cols-2">
              {QUADRANTS.map(([key, style]) => (
                <div key={key} className={`rounded-lg border p-2.5 ${style}`}>
                  <p className="text-xs font-semibold uppercase tracking-wide text-foreground">{t(`swot.${key}`)}</p>
                  <ul className="mt-1 space-y-1 text-xs text-foreground">
                    {r[key].length === 0 && <li className="text-muted-foreground">{t("swot.none")}</li>}
                    {r[key].map((i) => (
                      <li key={i.text}>
                        <bdi>{i.text}</bdi>
                        {i.evidence[0] && <a className="ms-1 text-primary hover:underline" href={i.evidence[0].source_url} target="_blank" rel="noreferrer">{t("common.source")}</a>}
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}
