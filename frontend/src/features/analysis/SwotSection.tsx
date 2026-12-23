// Data-derived SWOT per competitor (owner: M6 visualization, data from M5).
import { Card } from "../../components/ui";

type Item = { text: string; evidence: { source_url: string; raw_record_id: string }[] };
export type SwotRow = { competitor: string; price_index: number | null; strengths: Item[]; weaknesses: Item[]; opportunities: Item[]; threats: Item[] };

const QUADRANTS = [
  ["strengths", "Strengths", "border-emerald-300 bg-emerald-50"],
  ["weaknesses", "Weaknesses", "border-red-300 bg-red-50"],
  ["opportunities", "Opportunities", "border-sky-300 bg-sky-50"],
  ["threats", "Threats", "border-amber-300 bg-amber-50"],
] as const;

export default function SwotSection({ rows, summary }: { rows: SwotRow[]; summary: string }) {
  return (
    <Card title="SWOT per competitor (from the collected data)" actions={<span className="text-sm text-slate-500">{summary}</span>}>
      <div className="grid gap-6 xl:grid-cols-3">
        {rows.map((r) => (
          <div key={r.competitor}>
            <p className="mb-2 font-semibold">{r.competitor}
              {r.price_index != null && <span className="ml-2 text-xs font-normal text-slate-500">price index {r.price_index}</span>}
            </p>
            <div className="grid grid-cols-2 gap-2">
              {QUADRANTS.map(([key, label, style]) => (
                <div key={key} className={`rounded-lg border p-2.5 ${style}`}>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-700">{label}</p>
                  <ul className="mt-1 space-y-1 text-xs text-slate-800">
                    {r[key].length === 0 && <li className="text-slate-400">none in the data</li>}
                    {r[key].map((i) => (
                      <li key={i.text}>
                        {i.text}
                        {i.evidence[0] && <a className="ml-1 text-indigo-600 hover:underline" href={i.evidence[0].source_url} target="_blank" rel="noreferrer">source</a>}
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
