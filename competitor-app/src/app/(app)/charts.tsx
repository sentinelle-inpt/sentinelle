export type Bar = { id: string | number; name: string; mine: boolean; value: number; text: string; note?: string };

/** 1 bar per row, with its number written next to it. `top` fixes the full length, such as 100 for percentages. */
export function BarChart({ rows, top }: { rows: Bar[]; top?: number }) {
  const max = top ?? Math.max(...rows.map((r) => r.value), 1);
  return (
    <ul className="mt-3 grid gap-3">{rows.map((r) => (
      <li key={r.id} className="grid grid-cols-[minmax(0,8rem)_1fr] items-center gap-3">
        <span className={`truncate text-sm ${r.mine ? "font-semibold" : ""}`} title={r.name} translate="no">{r.name}</span>
        <span className="flex min-w-0 items-center gap-2">
          <span aria-hidden className="block h-5 shrink-0 border-l" style={{ width: `${(r.value / max) * 55}%` }}><span className={`bar ${r.mine ? "bar-mine" : ""}`} /></span>
          <span className="min-w-0 break-words text-sm"><span className="font-medium">{r.text}</span>{r.note && <span className="muted"> {r.note}</span>}</span>
        </span>
      </li>
    ))}</ul>
  );
}

type Row = { type: string; mine: number; count: number; percent: number; others: { name: string; price: number; count: number }[] };

/** My typical price (round mark) and those of competitors (square marks) for the same kind of product, on 1 scale. */
export function TypeChart({ rows, currency, locale }: { rows: Row[]; currency: string; locale: string }) {
  const n = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }), max = Math.max(...rows.flatMap((r) => [r.mine, ...r.others.map((o) => o.price)]));
  const at = (x: number) => `${(x / max) * 100}%`;
  return (
    <>
      <p className="mt-3 flex flex-wrap gap-x-5 text-sm"><span><span aria-hidden className="mr-1.5 inline-block size-3 rounded-full bg-(--accent)" />You</span><span><span aria-hidden className="mr-1.5 inline-block size-3 bg-(--field)" />Competitor</span></p>
      <ul className="mt-3">{rows.map((r) => {
        const all = [r.mine, ...r.others.map((o) => o.price)], low = Math.min(...all), gap = Math.round(r.percent);
        return (
          <li key={r.type} className="grid items-center gap-x-6 gap-y-1 border-t py-3 sm:grid-cols-[8rem_1fr_19rem]">
            <span className="break-words font-medium" translate="no">{r.type}</span>
            <span aria-hidden className="relative mx-2 block h-5">
              <span className="absolute inset-x-0 top-1/2 border-t" />
              <span className="absolute top-1/2 h-0.5 -translate-y-1/2 bg-(--field)" style={{ left: at(low), width: at(Math.max(...all) - low) }} />
              {r.others.map((o) => <span key={o.name} title={`${o.name}: ${n.format(o.price)} ${currency}`} className="absolute top-1/2 size-3 -translate-1/2 bg-(--field) outline-2 outline-(--bg)" style={{ left: at(o.price) }} />)}
              <span title={`You: ${n.format(r.mine)} ${currency}`} className="absolute top-1/2 size-3.5 -translate-1/2 rounded-full bg-(--accent) outline-2 outline-(--bg)" style={{ left: at(r.mine) }} />
            </span>
            <span className="text-sm"><span className="font-medium">{gap === 0 ? "Same price" : `You are ${Math.abs(gap)}% ${gap > 0 ? "more expensive" : "cheaper"}`}</span>
              <span className="muted block">You {n.format(r.mine)} ({r.count}); {r.others.map((o) => `${o.name} ${n.format(o.price)} (${o.count})`).join("; ")}</span></span>
          </li>
        );
      })}</ul>
      <p className="muted text-sm">Prices in {currency}. The number of products is in brackets.</p>
    </>
  );
}
