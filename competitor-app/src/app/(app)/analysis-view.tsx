import Link from "next/link";
import { analyse, asValue, findings, profile, quantile, type Item, type Shop } from "@/lib/analysis";
import type { Scan, Target, Value } from "@/lib/results";
import { BarChart, TypeChart } from "./charts";
import { ProfitCalculator } from "./profit-calculator";
import { ProofPanel, ValueLink } from "./proof-panel";

/** The 2 views of the Comparison screen. */
export function Views({ analysis }: { analysis: boolean }) {
  return (
    <nav aria-label="Views" className="no-print mt-6 flex gap-6 border-b">
      {([["/", "Comparison", !analysis], ["/?view=analysis", "Price Analysis", analysis]] as const).map(([href, name, on]) => (
        <Link key={href} href={href} aria-current={on ? "page" : undefined} className={`-mb-px py-2.5 no-underline ${on ? "border-b-2 border-(--accent) font-semibold" : "muted"}`}>{name}</Link>
      ))}
    </nav>
  );
}

export function AnalysisView({ scan, before, locale }: { scan: Scan; before: Scan | undefined; locale: string }) {
  const a = analyse(scan, before), n = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 });
  const whole = new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }), signed = new Intl.NumberFormat(locale, { maximumFractionDigits: 0, signDisplay: "exceptZero" });
  if (!a.total) return <p className="mt-8">No product with a price was recognised on the pages of this scan. The analysis needs pages that list products with their prices.</p>;
  // Only the products shown go to the browser, each with its proof.
  const shown: Value[] = [];
  const proof = (x: Item, t: Target, text: React.ReactNode) => { shown.push(asValue(x, t, -shown.length - 1)); return <ValueLink id={-shown.length}>{text}</ValueLink>; };
  const max = Math.max(...a.big.map((s) => s.sorted.at(-1)!)), at = (x: number) => `${(x / max) * 100}%`;
  const name = (s: Shop) => <span className={s.target.mine ? "font-semibold" : ""} translate="no">{s.target.name}</span>;
  const color = (s: Shop) => (s.target.mine ? "var(--accent)" : "var(--field)");
  const cheapest = (s: Shop) => s.items.reduce((x, y) => (y.price < x.price ? y : x)), dearest = (s: Shop) => s.items.reduce((x, y) => (y.price > x.price ? y : x));
  const range = (r: { from: number; to: number | null }) => (r.to === null ? `${n.format(r.from)} or more` : r.from === 0 ? `Under ${n.format(r.to)}` : `${n.format(r.from)} to ${n.format(r.to)}`);
  const facts = findings(a, locale), few = a.shops.filter((s) => !a.big.includes(s));
  const money = (x: number) => `${n.format(x)} ${a.currency}`;
  const body = (
    <>
      <p className="muted mt-6 max-w-3xl text-sm">Calculated by the app, without AI, from {whole.format(a.total)} products listed on the pages of this scan. These are the products on the pages read, not whole catalogues. Prices are in {a.currency}.
        {few.length > 0 && ` Too few products to analyse: ${few.map((s) => `${s.target.name} (${s.items.length})`).join(", ")}.`}</p>
      {facts.length > 0 ? <section aria-labelledby="facts" className="mt-6 max-w-3xl"><h2 id="facts">Key Findings</h2><ul className="mt-3 grid gap-3 text-lg">{facts.map((f) => <li key={f} className="break-words">{f}</li>)}</ul></section>
        : <p className="mt-6">Fewer than 5 of your own products were read, so nothing can be said about your prices yet.</p>}

      {a.big.length > 0 && <>
        <section className="mt-10">
          <h2>Who Is Cheaper Overall?</h2>
          <p className="muted text-sm">The typical price of each shop: half of its products cost less, half cost more. Shops that sell different things are not fully comparable.</p>
          <BarChart rows={a.big.map((s) => ({ id: s.target.id, name: s.target.name, mine: !!s.target.mine, value: quantile(s.sorted, 0.5), text: money(quantile(s.sorted, 0.5)), note: `${s.items.length} products` }))} />
        </section>

        <section className="mt-10">
          <h2>Same Kind of Product: You and Them</h2>
          <p className="muted text-sm">Typical price for each kind of product, found from the first words of the names. This is the fairest comparison here, but size and quality can still differ.</p>
          {!a.types.length ? <p className="mt-2">No kind of product was found at least 3 times both on your pages and on a competitor’s.</p> : <TypeChart locale={locale} currency={a.currency} rows={a.types.map((k) => ({ type: k.type, mine: k.typical, count: k.items.length, percent: k.percent, others: k.others.map((o) => ({ name: o.shop.target.name, price: o.typical, count: o.items.length })) }))} />}
        </section>

        {a.outliers.length > 0 && a.mine && <section className="mt-10">
          <h2>Your Prices to Check</h2>
          <p className="muted text-sm">Your products furthest from the typical competitor price for the same kind. Click a price to see its proof.</p>
          <div className="mt-4 grid gap-10 lg:grid-cols-2">{([["high", "Expensive Next to Others", "Is the quality or size better? If not, customers may buy elsewhere."], ["low", "Cheaper Than Every Similar Product", "Good for attracting customers. Check that you still earn enough."]] as const).map(([side, title, help]) => {
            const list = a.outliers.filter((x) => x.side === side).sort((x, y) => Math.abs(y.percent) - Math.abs(x.percent)).slice(0, 8);
            return (
              <div key={side}><h3 className="font-medium">{title}</h3><p className="muted text-sm">{help}</p>
                {!list.length ? <p className="mt-3">None in this scan.</p> : <ul className="mt-3">{list.map((x) => (
                  <li key={x.item.key} className="grid grid-cols-[1fr_auto] gap-4 border-t py-2"><span className="min-w-0 break-words">{x.item.name}<span className="muted block text-sm">Others: about {money(x.market)} for “{x.type}”</span></span>
                    <span className="text-right">{proof(x.item, a.mine!.target, money(x.item.price))}<span className="muted block text-sm">{signed.format(x.percent)}%</span></span></li>
                ))}</ul>}</div>
            );
          })}</div>
        </section>}

        {a.absent.length > 0 && <section className="mt-10">
          <h2>What Competitors Sell That You May Not</h2>
          <p className="muted text-sm">Kinds of products found several times at a competitor and never on the pages read of your website. You may sell them on a page that was not read.</p>
          <BarChart rows={a.absent.map((x) => ({ id: `${x.shop.target.id} ${x.type}`, name: x.type, mine: false, value: x.items.length, text: `${x.items.length} products`, note: `${x.shop.target.name}, typical price ${money(x.typical)}` }))} />
        </section>}

        <section className="mt-10">
          <h2>Who Uses Sales the Most?</h2>
          <p className="muted text-sm">Only products that show an old price next to the new one are counted.</p>
          <div className="mt-4 grid gap-10 lg:grid-cols-2">
            <div><h3 className="font-medium">Products on Sale</h3><BarChart top={100} rows={a.discounts.map((d) => ({ id: d.shop.target.id, name: d.shop.target.name, mine: !!d.shop.target.mine, value: (d.count / d.shop.items.length) * 100, text: `${whole.format((d.count / d.shop.items.length) * 100)}%`, note: `${d.count} of ${d.shop.items.length}` }))} /></div>
            <div><h3 className="font-medium">Usual Reduction</h3><BarChart top={100} rows={a.discounts.map((d) => ({ id: d.shop.target.id, name: d.shop.target.name, mine: !!d.shop.target.mine, value: d.median ?? 0, text: d.median === null ? "No sale found" : `${whole.format(d.median)}% off` }))} /></div>
          </div>
        </section>

        <ProfitCalculator currency={a.currency} locale={locale} shops={a.big.filter((s) => !s.target.mine).map((s) => ({ name: s.target.name, prices: s.sorted }))} usual={a.discounts.find((d) => d.shop === a.mine)?.median ?? null} />

        <section className="mt-10">
          <h2>Each Competitor in Brief</h2>
          <ul className="mt-3">{a.big.filter((s) => !s.target.mine).map((s) => (
            <li key={s.target.id} className="grid gap-x-6 border-t py-3 sm:grid-cols-[12rem_1fr]"><Link href={`/company/${s.target.id}`} translate="no" className="font-medium">{s.target.name}</Link>
              <ul className="max-w-3xl">{profile(a, s, locale).map((p) => <li key={p}>{p}</li>)}{s.items.length < 20 && <li className="muted text-sm">Only {s.items.length} products were read, so take this with care.</li>}</ul></li>
          ))}</ul>
        </section>
        <section className="mt-10">
          <h2>Price Range of Each Shop</h2>
          <p className="muted text-sm">The line goes from the cheapest to the most expensive product. The thick bar holds half of the products, and the white or black mark is the typical price.</p>
          <ul className="mt-4 grid gap-3">{a.big.map((s) => {
            const [q1, mid, q3] = [0.25, 0.5, 0.75].map((x) => quantile(s.sorted, x)), low = s.sorted[0], high = s.sorted.at(-1)!;
            return (
              <li key={s.target.id} className="grid grid-cols-[minmax(0,8rem)_1fr] items-center gap-3" title={`${s.target.name}: ${n.format(low)} to ${n.format(high)}, middle half ${n.format(q1)} to ${n.format(q3)}, median ${n.format(mid)}`}>
                <span className="truncate text-sm">{name(s)}</span>
                <span aria-hidden className="relative block h-6">
                  <span className="absolute top-1/2 h-px" style={{ left: at(low), width: at(high - low), background: color(s) }} />
                  <span className="absolute inset-y-1 rounded-sm" style={{ left: at(q1), width: `max(${at(q3 - q1)}, 3px)`, background: color(s) }} />
                  <span className="absolute inset-y-0 w-1" style={{ left: `calc(${at(mid)} - 2px)`, background: "var(--fg)", outline: "1px solid var(--bg)" }} />
                </span>
              </li>
            );
          })}</ul>
          <div aria-hidden className="muted mt-1 flex justify-between pl-[8.75rem] text-xs"><span>0</span><span>{n.format(max / 2)}</span><span>{n.format(max)}</span></div>
          <div className="mt-4 overflow-x-auto" tabIndex={0} role="region" aria-label="Price spread in numbers">
            <table className="compare compact"><thead><tr><th scope="col">Company</th><th scope="col">Products</th><th scope="col">Cheapest</th><th scope="col">Half Cost Between</th><th scope="col">Typical Price</th><th scope="col">Most Expensive</th></tr></thead>
              <tbody>{a.big.map((s) => (
                <tr key={s.target.id}><th scope="row">{name(s)}</th><td>{s.items.length}</td><td>{proof(cheapest(s), s.target, n.format(s.sorted[0]))}</td><td>{n.format(quantile(s.sorted, 0.25))} to {n.format(quantile(s.sorted, 0.75))}</td>
                  <td>{n.format(quantile(s.sorted, 0.5))}</td><td>{proof(dearest(s), s.target, n.format(s.sorted.at(-1)!))}</td></tr>
              ))}</tbody></table>
          </div>
        </section>

        <section className="mt-10">
          <h2>How Many Products in Each Price Range</h2>
          <p className="muted text-sm">Share of each company’s products in each price range. A range that a competitor fills and you do not may be a gap to look at.</p>
          <div className="mt-3 overflow-x-auto" tabIndex={0} role="region" aria-label="Products by price range">
            <table className="compare compact"><thead><tr><th scope="col">{a.currency}</th>{a.big.map((s) => <th key={s.target.id} scope="col" className={s.target.mine ? "mine" : undefined}>{name(s)}</th>)}</tr></thead>
              <tbody>{a.ranges.map((r, i) => (
                <tr key={r.from}><th scope="row">{range(r)}</th>{a.spread.map(({ shop, counts }) => {
                  const share = (counts[i] / shop.items.length) * 100;
                  return <td key={shop.target.id}>{whole.format(share)}% <span className="muted text-sm">({counts[i]})</span><span aria-hidden className="mt-1 block h-2"><span className={`bar ${shop.target.mine ? "bar-mine" : ""}`} style={{ width: `${share}%` }} /></span></td>;
                })}</tr>
              ))}</tbody></table>
          </div>
        </section>


      </>}
      <section className="mt-10 max-w-3xl">
        <h2>Price Changes by Product</h2>
        {!before ? <p className="mt-2">Price changes will appear after the next scan.</p> : !a.compared ? <p className="mt-2">No product was read in both of the last 2 scans.</p>
          : !a.moves.length ? <p className="mt-2">None of the {whole.format(a.compared)} products read in both of the last 2 scans changed price.</p> : <>
            <p className="muted text-sm">{a.moves.length} of {whole.format(a.compared)} products read in both of the last 2 scans.{a.moves.length > 20 && " The 20 largest changes are shown."}</p>
            <ul className="mt-3">{a.moves.slice(0, 20).map((m) => (
              <li key={`${m.shop.target.id} ${m.item.key}`} className="break-words border-t py-3">{name(m.shop)}, {m.item.name}: {n.format(m.before)} to {proof(m.item, m.shop.target, n.format(m.item.price))} ({signed.format(m.percent)}%)</li>
            ))}</ul></>}
      </section>
      <details className="mt-10"><summary>More Detailed Numbers</summary>
      {a.big.length > 0 && <>
        <section className="mt-10">
          <h2>Sales in Numbers</h2>
          <p className="muted text-sm">Products that show an old price next to the new one.</p>
          <div className="mt-3 overflow-x-auto" tabIndex={0} role="region" aria-label="Reduced prices">
            <table className="compare compact"><thead><tr><th scope="col">Company</th><th scope="col">Reduced Products</th><th scope="col">Usual Reduction</th><th scope="col">Largest Reduction</th></tr></thead>
              <tbody>{a.discounts.map((d) => (
                <tr key={d.shop.target.id}><th scope="row">{name(d.shop)}</th>
                  <td>{d.count ? `${whole.format((d.count / d.shop.items.length) * 100)}% (${d.count} of ${d.shop.items.length})` : <span className="muted text-sm">None found in {d.shop.items.length} products</span>}</td>
                  <td>{d.median === null ? <span className="muted">–</span> : `${whole.format(d.median)}%`}</td>
                  <td>{d.deepest ? proof(d.deepest.item, d.shop.target, `${whole.format(d.deepest.percent)}%, ${d.deepest.item.name}`) : <span className="muted">–</span>}</td></tr>
              ))}</tbody></table>
          </div>
        </section>
      </>}
      <section className="mt-10">
        <h2>Products That Share a Word</h2>
        <p className="muted text-sm">Typical price of products whose names share a word. Closer than comparing whole shops, but sizes and quality differ, and a word can have 2 meanings.</p>
        {!a.alike.length ? <p className="mt-2">No word is shared by at least 3 of your products and 3 of a competitor’s.</p> : (
          <div className="mt-3 overflow-x-auto" tabIndex={0} role="region" aria-label="Similar products">
            <table className="compare compact"><thead><tr><th scope="col">Word</th>{a.shops.filter((s) => a.alike.some((w) => w.rows.some((r) => r.shop === s))).map((s) => <th key={s.target.id} scope="col" className={s.target.mine ? "mine" : undefined}>{name(s)}</th>)}</tr></thead>
              <tbody>{a.alike.map((w) => (
                <tr key={w.word}><th scope="row" translate="no">{w.word}</th>{a.shops.filter((s) => a.alike.some((x) => x.rows.some((r) => r.shop === s))).map((s) => {
                  const r = w.rows.find((x) => x.shop === s);
                  return <td key={s.target.id}>{r ? <>{n.format(r.median)} <span className="muted text-sm">({r.count} products)</span><span className="block text-sm">From {proof(r.cheapest, s.target, n.format(r.cheapest.price))}</span></> : <span className="muted text-sm">Fewer than 3 products</span>}</td>;
                })}</tr>
              ))}</tbody></table>
          </div>
        )}
      </section>

      </details>
    </>
  );
  return <>{body}<ProofPanel values={shown} locale={locale} /></>;
}
