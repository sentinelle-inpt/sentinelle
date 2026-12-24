import Link from "next/link";
import type { Answer, Position, Target } from "@/lib/results";
import { ValueLink } from "./proof-panel";

/** My difference with the competitor median, 1 bar per aspect: left is below, right is above. */
export function DifferenceChart({ list, locale }: { list: Position[]; locale: string }) {
  const rows = list.filter((p) => p.percent !== null), max = Math.max(...rows.map((p) => Math.abs(p.percent!)), 1);
  const percent = new Intl.NumberFormat(locale, { maximumFractionDigits: 0, signDisplay: "exceptZero", style: "percent" });
  return (
    <section>
      <h3 className="font-medium">You Against the Competitor Median</h3>
      <p className="muted text-sm">Left is below the median, right is above. Lower is not always better.</p>
      {!rows.length ? <p className="mt-3">No number can be compared yet.</p> : (
        <ul className="mt-3 grid gap-2">{rows.map((p) => {
          const width = (Math.abs(p.percent!) / max) * 50;
          return (
            <li key={p.mine.id} className="grid grid-cols-[minmax(0,9rem)_1fr_4rem] items-center gap-3">
              <span className="break-words text-sm">{p.aspect}</span>
              <span aria-hidden className="relative block h-4"><span className="absolute inset-y-0 left-1/2 border-l" />
                <span className="absolute inset-y-0 rounded-sm" style={{ background: "var(--accent)", width: `${width}%`, left: p.percent! < 0 ? `${50 - width}%` : "50%" }} /></span>
              <span className="text-right"><ValueLink id={p.mine.id} label={`${p.aspect}: ${percent.format(p.percent! / 100)} against the median`}>{percent.format(p.percent! / 100)}</ValueLink></span>
            </li>
          );
        })}</ul>
      )}
    </section>
  );
}

/** How many aspects each website answers clearly. */
export function CoverageChart({ targets, answers }: { targets: Target[]; answers: Answer[] }) {
  const rows = targets.filter((t) => t.status === "read").map((t) => {
    const own = answers.filter((a) => a.target_id === t.id);
    return { t, found: own.filter((a) => a.status === "found").length, of: own.length };
  }).filter((r) => r.of).sort((a, b) => b.found / b.of - a.found / a.of);
  return (
    <section>
      <h3 className="font-medium">Aspects Found on Each Website</h3>
      <p className="muted text-sm">Counted on the pages read. Fewer can mean that the website shows less, not that it offers less.</p>
      <ul className="mt-3 grid gap-2">{rows.map(({ t, found, of }) => (
        <li key={t.id} className="grid grid-cols-[minmax(0,9rem)_1fr_4rem] items-center gap-3">
          <Link href={`/company/${t.id}`} className={`truncate text-sm ${t.mine ? "font-semibold" : ""}`} translate="no">{t.name}</Link>
          <span aria-hidden className="block h-4 border-l"><span className={`bar ${t.mine ? "bar-mine" : ""}`} style={{ width: `${(found / of) * 100}%` }} /></span>
          <span className="text-right">{found} of {of}</span>
        </li>
      ))}</ul>
    </section>
  );
}
