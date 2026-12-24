// Statistics on the products listed in the pages of 1 scan. Everything is calculated here from saved text.
import { all } from "./db.ts";
import { productsIn, type Product } from "./products.ts";
import { median, targetsOf, type Scan, type Target, type Value } from "./results.ts";

export type Item = Product & { page: string; title: string | null; scraped_at: string };
export type Shop = { target: Target; items: Item[]; sorted: number[] };
const ENOUGH = 5; // fewer products say nothing about a whole shop
const ENOUGH_FOR_WORD = 3;

/** The value below which a share of the sorted numbers lies, between the 2 nearest numbers if needed. */
export function quantile(sorted: number[], share: number): number {
  const at = (sorted.length - 1) * share, low = Math.floor(at);
  return sorted[low] + ((sorted[low + 1] ?? sorted[low]) - sorted[low]) * (at - low);
}

export function itemsOf(targetId: number): Item[] {
  const items = new Map<string, Item>();
  for (const p of all<{ url: string; title: string | null; markdown: string; scraped_at: string }>("SELECT url, title, markdown, scraped_at FROM page WHERE target_id = ? AND error IS NULL ORDER BY id", targetId)) {
    for (const x of productsIn(p.markdown, p.url)) if (!items.has(x.key)) items.set(x.key, { ...x, page: p.url, title: p.title, scraped_at: p.scraped_at });
  }
  return [...items.values()];
}

/** Words of a product name, without accents and plural, to match the same kind of product in 2 shops. */
export function wordsOf(name: string): string[] {
  const plain = name.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  return [...new Set((plain.match(/\p{L}{4,}/gu) ?? []).map((w) => w.replace(/s$/, "")).filter((w) => !["avec", "pour", "dans", "san", "with", "from", "your"].includes(w)))];
}

/** The kind of product: the first word of its name that says what it is. “Coussin en peluche” is a cushion, not a plush toy. */
export const typeOf = (name: string): string | undefined => wordsOf(name).find((w) => !["mini", "maxi", "pack", "coffret", "collection", "grand", "grande", "petit", "petite", "nouveau", "nouvelle", "ensemble", "piece", "trio"].includes(w));

/** About 5 price ranges with round limits, taken from all the prices together. */
export function rangesFor(prices: number[]): number[] {
  const sorted = prices.toSorted((a, b) => a - b);
  const round = (n: number) => { const step = n >= 1000 ? 500 : n >= 200 ? 50 : n >= 50 ? 25 : n >= 10 ? 10 : 1; return Math.max(step, Math.round(n / step) * step); };
  return [...new Set([0.2, 0.4, 0.6, 0.8].map((s) => round(quantile(sorted, s))))];
}

export type Analysis = ReturnType<typeof analyse>;

export function analyse(scan: Scan, before: Scan | undefined) {
  const read = targetsOf(scan.id).map((target) => ({ target, items: itemsOf(target.id) }));
  // Prices are compared in 1 currency only: the one most products use.
  const count = new Map<string, number>();
  for (const { items } of read) for (const x of items) count.set(x.currency, (count.get(x.currency) ?? 0) + 1);
  const currency = [...count].sort((a, b) => b[1] - a[1])[0]?.[0] ?? "";
  const shops: Shop[] = read.map(({ target, items }) => {
    const same = items.filter((x) => x.currency === currency);
    return { target, items: same, sorted: same.map((x) => x.price).sort((a, b) => a - b) };
  });
  const listed = shops.filter((s) => s.items.length), big = shops.filter((s) => s.items.length >= ENOUGH), mine = big.find((s) => s.target.mine);

  const limits = big.length ? rangesFor(big.flatMap((s) => s.sorted)) : [];
  const ranges = [0, ...limits].map((from, i) => ({ from, to: limits[i] ?? null }));
  const spread = big.map((s) => ({ shop: s, counts: ranges.map((r) => s.sorted.filter((p) => p >= r.from && (r.to === null || p < r.to)).length) }));

  const discounts = big.map((s) => {
    const cuts = s.items.filter((x) => x.oldPrice).map((x) => ({ item: x, percent: (1 - x.price / x.oldPrice!) * 100 })).sort((a, b) => b.percent - a.percent);
    return { shop: s, count: cuts.length, median: cuts.length ? median(cuts.map((c) => c.percent)) : null, deepest: cuts[0] ?? null };
  });

  // Same words in product names: a closer comparison than whole shops, though not the same products.
  const byWord = new Map<string, Map<Shop, Item[]>>();
  for (const s of listed) for (const x of s.items) for (const w of wordsOf(x.name)) {
    const group = byWord.get(w) ?? byWord.set(w, new Map()).get(w)!;
    group.set(s, [...(group.get(s) ?? []), x]);
  }
  const names = new Set(shops.flatMap((s) => wordsOf(`${s.target.name.replace(/\.[a-z]+$/i, "")} ${s.target.host.split(".")[0]}`)));
  const alike = [...byWord].flatMap(([word, group]) => {
    const rows = [...group].filter(([, items]) => items.length >= ENOUGH_FOR_WORD).map(([shop, items]) => ({ shop, count: items.length, median: median(items.map((x) => x.price)), cheapest: items.toSorted((a, b) => a.price - b.price)[0] }));
    return !names.has(word) && rows.length > 1 && rows.some((r) => r.shop.target.mine) ? [{ word, rows, total: rows.reduce((n, r) => n + r.count, 0) }] : [];
  }).sort((a, b) => b.total - a.total).slice(0, 8);

  // The same kind of product in my shop and in a competitor's: the fairest price comparison names allow.
  const kinds = new Map(listed.map((s) => [s, Map.groupBy(s.items, (x) => typeOf(x.name) ?? "")]));
  const own = mine && kinds.get(mine)!, rivals = listed.filter((s) => !s.target.mine);
  const typical = (items: Item[]) => median(items.map((x) => x.price));
  const types = [...(own ?? [])].flatMap(([type, items]) => {
    if (!type || items.length < ENOUGH_FOR_WORD) return [];
    const others = rivals.flatMap((shop) => { const list = kinds.get(shop)!.get(type) ?? []; return list.length >= ENOUGH_FOR_WORD ? [{ shop, items: list, typical: typical(list) }] : []; });
    if (!others.length) return [];
    const price = typical(items), market = typical(others.flatMap((o) => o.items));
    return [{ type, items, typical: price, others, market, percent: (price / market - 1) * 100 }];
  }).sort((a, b) => b.percent - a.percent);

  // Single products far from the prices of the same kind elsewhere.
  const outliers = types.flatMap((k) => {
    const prices = k.others.flatMap((o) => o.items.map((x) => x.price)).sort((a, b) => a - b), high = quantile(prices, 0.75), low = prices[0];
    return k.items.map((item) => ({ item, type: k.type, market: k.market, percent: (item.price / k.market - 1) * 100, side: item.price > high ? "high" as const : item.price < low ? "low" as const : null }));
  }).filter((x) => x.side);

  // Kinds that a competitor lists and that no name in my list mentions.
  const known = new Set(mine?.items.flatMap((x) => wordsOf(x.name)) ?? []);
  const absent = mine ? rivals.flatMap((shop) => [...kinds.get(shop)!].flatMap(([type, items]) => (type && !names.has(type) && !known.has(type) && items.length >= ENOUGH_FOR_WORD ? [{ type, shop, items, typical: typical(items) }] : [])))
    .sort((a, b) => b.items.length - a.items.length).slice(0, 10) : [];

  const old = before ? targetsOf(before.id) : [];
  const moves = listed.flatMap((s) => {
    const was = old.find((t) => t.host === s.target.host), then = new Map((was ? itemsOf(was.id) : []).map((x) => [x.key, x]));
    return s.items.flatMap((x) => { const o = then.get(x.key); return o && o.currency === x.currency && o.price !== x.price ? [{ shop: s, item: x, before: o.price, percent: (x.price / o.price - 1) * 100 }] : []; });
  }).sort((a, b) => Math.abs(b.percent) - Math.abs(a.percent));
  const compared = listed.reduce((n, s) => { const was = old.find((t) => t.host === s.target.host), keys = new Set((was ? itemsOf(was.id) : []).map((x) => x.key)); return n + s.items.filter((x) => keys.has(x.key)).length; }, 0);

  return { currency, shops, big, mine, ranges, spread, discounts, alike, types, outliers, absent, moves, compared, total: listed.reduce((n, s) => n + s.items.length, 0) };
}

/** Plain sentences written by code from the numbers above. */
export function findings(a: Analysis, locale: string): string[] {
  const { mine, currency } = a, out: string[] = [];
  if (!mine) return out;
  const n = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }), money = (x: number) => `${n.format(x)} ${currency}`, share = (x: number, of: number) => Math.round((x / of) * 100);
  const list = (x: string[]) => new Intl.ListFormat("en").format(x), rivals = a.big.filter((s) => s !== mine), own = median(mine.sorted);
  if (rivals.length) out.push(`Your typical product costs ${money(own)}. At your competitors: ${list(rivals.map((s) => `${money(median(s.sorted))} at ${s.target.name}`))}.`);
  const say = (k: Analysis["types"][number]) => `${k.type} (${Math.abs(Math.round(k.percent))}%)`, dear = a.types.filter((k) => k.percent >= 5), cheap = a.types.filter((k) => k.percent <= -5).reverse();
  if (dear.length) out.push(`For the same kind of product, you are more expensive on ${list(dear.slice(0, 4).map(say))}.`);
  if (cheap.length) out.push(`You are cheaper on ${list(cheap.slice(0, 4).map(say))}.`);
  if (a.absent.length) out.push(`Competitors list kinds of products not found on your pages: ${list(a.absent.slice(0, 4).map((x) => `${x.type} (${x.items.length} at ${x.shop.target.name})`))}.`);
  const cut = a.discounts.find((d) => d.shop === mine)!, top = a.discounts.filter((d) => d.shop !== mine && d.median !== null).sort((x, y) => y.count / y.shop.items.length - x.count / x.shop.items.length)[0];
  if (cut.median !== null) out.push(`${share(cut.count, mine.items.length)}% of your products are on sale, usually ${Math.round(cut.median)}% off${top ? `. At ${top.shop.target.name}: ${share(top.count, top.shop.items.length)}% of products, usually ${Math.round(top.median!)}% off` : ""}.`);
  if (a.moves.length) out.push(`${a.moves.length} of ${a.compared} products seen in both of the last 2 scans changed price: ${a.moves.filter((m) => m.percent < 0).length} down, ${a.moves.filter((m) => m.percent > 0).length} up.`);
  return out;
}

/** A competitor in a few plain sentences. */
export function profile(a: Analysis, s: Shop, locale: string): string[] {
  const n = new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }), money = (x: number) => `${n.format(x)} ${a.currency}`, typical = median(s.sorted), out: string[] = [];
  if (a.mine) {
    const gap = Math.round((typical / median(a.mine.sorted) - 1) * 100);
    out.push(gap === 0 ? "Its typical price is the same as yours." : `Its typical price is ${Math.abs(gap)}% ${gap > 0 ? "higher" : "lower"} than yours: ${money(typical)}.`);
  }
  out.push(`Half of its products cost between ${money(quantile(s.sorted, 0.25))} and ${money(quantile(s.sorted, 0.75))}.`);
  const d = a.discounts.find((x) => x.shop === s)!;
  out.push(d.median === null ? "No sale price was found." : `${n.format((d.count / s.items.length) * 100)}% of its products are on sale, usually ${n.format(d.median)}% off.`);
  const top = [...Map.groupBy(s.items, (x) => typeOf(x.name) ?? "")].filter(([k, x]) => k && x.length >= ENOUGH_FOR_WORD).sort((x, y) => y[1].length - x[1].length).slice(0, 4);
  if (top.length) out.push(`Listed most: ${top.map(([k, x]) => `${k} (${x.length})`).join(", ")}.`);
  return out;
}

/** A product in the form the proof panel shows. Its id is negative, so that it never meets the id of a saved value. */
export const asValue = (x: Item, t: Target, id: number): Value => ({
  id, answer_id: 0, target_id: t.id, aspect_id: 0, company: t.name, mine: t.mine, aspect: x.name, label: x.oldPrice ? `Before: ${x.oldPrice} ${x.currency}` : null, value: `${x.price} ${x.currency}`,
  amount: x.price, currency: x.currency, quote: x.quote, url: x.page, title: x.title, scraped_at: x.scraped_at, comparable: null, comparable_unit: null,
});
