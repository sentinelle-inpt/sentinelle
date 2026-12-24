import { normalize } from "@/lib/proof";
import type { Gap, Position, Value } from "@/lib/results";
import { ValueLink } from "./proof-panel";

/** Sentences written by Gemini, each followed by links to the values it uses. */
export function Sentences({ list, values, large = false }: { list: { id: number; text: string; value_ids: number[] }[]; values: Value[]; large?: boolean }) {
  return (
    <ul className={`grid gap-3 ${large ? "text-lg" : ""}`}>
      {list.map((i) => (
        <li key={i.id} className="break-words">{i.text}{" "}
          <span className="whitespace-nowrap text-sm">{i.value_ids.map((id, n) => {
            const v = values.find((x) => x.id === id);
            return v && <span key={id}>{n > 0 && ", "}<ValueLink id={id} label={`Proof ${n + 1}: ${v.company}, ${v.aspect}`}>{n + 1}</ValueLink></span>;
          })}</span></li>
      ))}
    </ul>
  );
}

function place({ rank, of, tied }: Position) {
  const where = rank === 1 ? "Lowest" : rank === of ? "Highest" : `Number ${rank} from the lowest`;
  return tied ? `${where}, shared, of ${of}` : `${where} of ${of}`;
}

export function PositionTable({ list, locale }: { list: Position[]; locale: string }) {
  const n = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }), signed = new Intl.NumberFormat(locale, { maximumFractionDigits: 2, signDisplay: "exceptZero" });
  const percent = new Intl.NumberFormat(locale, { maximumFractionDigits: 0, signDisplay: "exceptZero", style: "percent" });
  const companies = (values: Value[]) => values.map((v, i) => <span key={v.id}>{i > 0 && ", "}<ValueLink id={v.id}><span translate="no">{v.company}</span>: {n.format(v.comparable!)}</ValueLink></span>);
  return (
    <section className="mt-10">
      <h2>Your Position</h2>
      {!list.length ? <p className="mt-2">No aspect has 1 comparable number for you and for at least 1 competitor in this scan.</p> : (
        <>
          <p className="muted text-sm">Calculated by the app from the values above. The median is that of the competitors with a value.</p>
          <div className="mt-3 overflow-x-auto" tabIndex={0} role="region" aria-label="Your position">
            <table className="compare compact">
              <thead><tr><th scope="col">Aspect</th><th scope="col" className="mine">You</th><th scope="col">Place</th><th scope="col">Competitor Median</th><th scope="col">Your Difference</th><th scope="col">Lowest</th><th scope="col">Highest</th></tr></thead>
              <tbody>{list.map((p) => (
                <tr key={p.mine.id}>
                  <th scope="row">{p.aspect}{p.unit && <span className="muted block text-sm font-normal">In {p.unit}</span>}</th>
                  <td className="mine"><ValueLink id={p.mine.id}>{n.format(p.mine.comparable!)}</ValueLink></td>
                  <td>{place(p)}</td>
                  <td>{n.format(p.median)}</td>
                  <td>{p.difference === 0 ? "Same as the median" : <>{signed.format(p.difference)}{p.percent !== null && ` (${percent.format(p.percent / 100)})`}</>}</td>
                  <td>{companies(p.lowest)}</td><td>{companies(p.highest)}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

export function Gaps({ missing, extra, values }: { missing: Gap[]; extra: Gap[]; values: Value[] }) {
  const names = (list: Gap["found"]) => list.map((t) => t.name).join(", ");
  return (
    <section className="mt-10 max-w-3xl">
      <h2>Found for Others, Not for You</h2>
      <p className="muted text-sm">Not found on the pages read of your website. You may offer it without showing it clearly.</p>
      {!missing.length ? <p className="mt-2">Nothing: every aspect found for a competitor was also found for you, or could not be checked.</p> : (
        <ul className="mt-3">{missing.map((g) => (
          <li key={g.aspectId} className="break-words border-t py-3"><p className="font-medium">{g.aspect}</p>
            <ul>{g.found.map((t) => {
              const list = values.filter((v) => v.target_id === t.id && v.aspect_id === g.aspectId);
              return <li key={t.id}><span className="muted" translate="no">{t.name}: </span>{list.map((v, i) => <span key={v.id}>{i > 0 && "; "}<ValueLink id={v.id}>{v.value}</ValueLink></span>)}</li>;
            })}</ul></li>
        ))}</ul>
      )}
      <h2 className="mt-10">Found for You, Not for Some Others</h2>
      <p className="muted text-sm">Not found on the pages read of these competitors. They may still offer it.</p>
      {!extra.length ? <p className="mt-2">Nothing in this scan.</p> : (
        <ul className="mt-3">{extra.map((g) => {
          const list = values.filter((v) => v.mine && v.aspect_id === g.aspectId);
          return (
            <li key={g.aspectId} className="break-words border-t py-3"><p className="font-medium">{g.aspect}</p>
              <p>You: {list.map((v, i) => <span key={v.id}>{i > 0 && "; "}<ValueLink id={v.id}>{v.value}</ValueLink></span>)}</p>
              <p className="muted">Not found for: <span translate="no">{names(g.notFound)}</span></p></li>
          );
        })}</ul>
      )}
    </section>
  );
}

/** On paper the proof panel cannot open, so each value is listed with its quote, link and time. */
export function Sources({ values, locale }: { values: Value[]; locale: string }) {
  const date = new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" });
  return (
    <section className="print-only mt-10 text-xs">
      <h2>Sources</h2>
      <ul>{values.map((v) => <li key={v.id} className="mt-2 break-words">{v.company}, {v.aspect}: {v.label && `${v.label}: `}{v.value}. “{normalize(v.quote)}” {v.url}, {date.format(new Date(v.scraped_at))}</li>)}</ul>
    </section>
  );
}
