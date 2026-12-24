// Reads the products and prices that a saved page lists. Only code does this: no AI, and each price keeps the words that prove it.
import { normalize } from "./proof.ts";

export type Product = { key: string; name: string; price: number; oldPrice: number | null; currency: string; quote: string; link: string };

const NUMBER = String.raw`\d{1,3}(?:[ \u00a0\u202f.,]\d{3})+(?:[.,]\d{1,2})?(?!\d)|\d+(?:[.,]\d{1,2})?(?!\d)`, MONEY = "dhs?|mad|€|eur|\\$|usd|£|gbp";
const PRICE = new RegExp(`(?<![\\d.,])(${NUMBER})[ \\u00a0\\u202f]?(${MONEY})(?![a-z])|(?<![a-z])(${MONEY})[ \\u00a0\\u202f]?(${NUMBER})`, "gi");
const PRODUCT_PATH = /\/(?:products?|produits?|items?|p|dp)\/[^/]+|\/[^/]*\d[^/]*\.html?$/i;
const LINK = /\[([^\]]*)\]\(\s*<?([^)\s>]+)[^)]*\)/g;
const REACH = 400; // characters after the name in which its price must come
const CODES: Record<string, string> = { dh: "MAD", dhs: "MAD", "€": "EUR", $: "USD", "£": "GBP" };

function amount(text: string): number {
  const t = text.replace(/[ \u00a0\u202f]/g, ""), cents = t.match(/[.,](\d{1,2})$/);
  return cents ? Number(`${t.slice(0, -cents[0].length).replace(/[.,]/g, "")}.${cents[1]}`) : Number(t.replace(/[.,]/g, ""));
}

export function pricesIn(text: string): { amount: number; currency: string; start: number; end: number }[] {
  return [...text.matchAll(PRICE)].flatMap((m) => {
    if (/[−–-]\s?$/.test(text.slice(Math.max(0, m.index - 2), m.index))) return []; // “−50 DH” is a reduction, not a price
    const code = (m[2] ?? m[3]).toLowerCase(), n = amount(m[1] ?? m[4]);
    return n > 0 ? [{ amount: n, currency: CODES[code] ?? code.toUpperCase(), start: m.index, end: m.index + m[0].length }] : [];
  });
}

/** The same product keeps its key in every collection of a shop and in every scan. */
function keyOf(url: URL): string {
  const path = url.pathname.replace(/^.*(?=\/products\/)/, "").replace(/\/$/, "");
  try { return decodeURIComponent(path).toLowerCase(); } catch { return path.toLowerCase(); }
}

export function productsIn(markdown: string, pageUrl: string): Product[] {
  // Images become spaces, so that places in the text stay the same.
  const text = markdown.replace(/!\[[^\]]*\]\([^)]*\)/g, (m) => " ".repeat(m.length)), page = normalize(text).replace(/[[\]]/g, "");
  const links = [...text.matchAll(LINK)].flatMap((m) => {
    if (!URL.canParse(m[2], pageUrl)) return [];
    const url = new URL(m[2], pageUrl);
    return PRODUCT_PATH.test(url.pathname) ? [{ key: keyOf(url), link: `${url.origin}${url.pathname}`, start: m.index, end: m.index + m[0].length, text: m[1] }] : [];
  });
  const found = new Map<string, Product>();
  for (let i = 0; i < links.length; ) {
    let next = i + 1;
    while (next < links.length && links[next].key === links[i].key) next++;
    const own = links.slice(i, next), until = links[next]?.start ?? text.length;
    i = next;
    if (found.has(own[0].key)) continue;
    // The name: the bold words of the link, or its first words that are not a price or a reference number.
    let name = "", from = 0;
    for (const l of own) {
      const bold = l.text.match(/\*\*\s*([^*]+?)\s*\*\*/), plain = l.text.replace(/[*_\\~]/g, " "), first = pricesIn(plain)[0];
      const words = (bold?.[1] ?? plain.slice(0, first?.start ?? plain.length)).replace(/\s+/g, " ").trim();
      if (words.length > 150 || pricesIn(words).length || !/\p{L}{2}/u.test(words)) continue;
      name = words;
      from = text.indexOf(bold ? bold[0] : l.text, l.start);
      break;
    }
    if (!name) continue;
    const region = text.slice(from, until).replace(/\]\([^)]*\)/g, (m) => " ".repeat(m.length)); // addresses hold digits
    const near = pricesIn(region).filter((p) => region.slice(0, p.start).replace(/\s+/g, " ").length <= REACH);
    if (!near.length) continue;
    const [a, b] = near, between = b ? region.slice(a.end, b.start) : "";
    // 2 prices are a reduction only if the page says so: struck through, or named as the usual or the sale price.
    const reduced = b && b.currency === a.currency && b.amount !== a.amount && between.replace(/\s+/g, " ").length <= 40
      && (/~~\s*$/.test(between) || /habituel|initial|régulier|regular|usual|normal|was|avant|au lieu|sold|sale|promo/i.test(between));
    const last = reduced ? b : a, quote = normalize(region.slice(0, last.end)).replace(/[[\]]/g, "").replace(/\s+/g, " ").trim();
    if (!page.replace(/\s+/g, " ").includes(quote)) continue; // no proof, no price
    found.set(own[0].key, { key: own[0].key, name, price: reduced ? Math.min(a.amount, b.amount) : a.amount, oldPrice: reduced ? Math.max(a.amount, b.amount) : null, currency: a.currency, quote, link: own[0].link });
  }
  return [...found.values()];
}
