"use client";

import { useState } from "react";
import { profit, typed } from "@/lib/profit";

/** Uses only what the user types and the prices read. Nothing is saved or sent. */
export function ProfitCalculator({ currency, locale, shops, usual }: { currency: string; locale: string; shops: { name: string; prices: number[] }[]; usual: number | null }) {
  const [text, setText] = useState({ cost: "", price: "", off: "" });
  const n = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }), money = (x: number) => `${n.format(x)} ${currency}`;
  const cost = typed(text.cost), price = typed(text.price), off = text.off.trim() ? typed(text.off) : 0;
  const bad = { cost: !!text.cost.trim() && cost === null, price: !!text.price.trim() && !price, off: off === null || off > 100 };
  const r = cost !== null && price && !bad.off ? profit(cost, price, off!) : null;
  const field = (key: "cost" | "price" | "off", label: string, error: string, hint?: string) => (
    <div><label htmlFor={`calc-${key}`} className="font-medium">{label}</label>
      <input id={`calc-${key}`} inputMode="decimal" autoComplete="off" className="input" value={text[key]} onChange={(e) => setText({ ...text, [key]: e.target.value })}
        aria-invalid={bad[key]} aria-describedby={`calc-${key}-note`} />
      <p id={`calc-${key}-note`} className={`mt-1 text-sm ${bad[key] ? "error" : "muted"}`}>{bad[key] ? error : hint}</p></div>
  );
  return (
    <section className="no-print mt-10 max-w-3xl">
      <h2>How Much Do You Earn?</h2>
      <p className="muted text-sm">Type the numbers of 1 of your products. They stay on this page and are not saved. Use prices without tax for an exact result.</p>
      <div className="mt-4 grid gap-4 sm:grid-cols-3">
        {field("cost", `You Pay (${currency})`, "Enter a number.", "What the product costs you")}
        {field("price", `You Sell It At (${currency})`, "Enter a number above 0.", "Its normal price")}
        {field("off", "Reduction (%)", "Enter a number from 0 to 100.", usual === null ? "Optional" : `Optional. You usually give ${Math.round(usual)}%`)}
      </div>
      <div aria-live="polite" className="mt-4">
        {!r ? <p className="muted">Fill in the first 2 fields to see the result.</p> : (
          <ul className="grid gap-2">
            <li>{r.earned > 0 ? <>You earn <strong>{money(r.earned)}</strong> on each sale. That is {n.format(Math.round(r.margin!))}% of the price, before rent, salaries and other costs.</> : r.earned === 0 ? "You earn nothing on each sale." : <>You lose <strong>{money(-r.earned)}</strong> on each sale.</>}</li>
            {off! > 0 && <li>{r.onSale > 0 ? <>On sale at {money(r.salePrice)}, you earn <strong>{money(r.onSale)}</strong>.{r.times && <> You must sell <strong>{n.format(Math.ceil(r.times * 10) / 10)} times</strong> as many to earn the same.</>}</> : <>On sale at {money(r.salePrice)}, you {r.onSale === 0 ? "earn nothing" : <>lose <strong>{money(-r.onSale)}</strong></>} on each sale.</>}</li>}
            {r.earned > 0 && <li>Any reduction above {n.format(Math.floor(r.mostOff))}% makes you lose money.</li>}
            {shops.map((s) => <li key={s.name}>{Math.round((s.prices.filter((p) => p < price!).length / s.prices.length) * 100)}% of the products read at <span translate="no">{s.name}</span> cost less than {money(price!)}.</li>)}
          </ul>
        )}
      </div>
    </section>
  );
}
