import { requireBusiness } from "@/lib/auth";
import { itemsOf } from "@/lib/analysis";
import { csv } from "@/lib/csv";
import { browserLocale } from "@/lib/locale";
import { normalize } from "@/lib/proof";
import { answersOf, finishedScans, scanValues, targetsOf } from "@/lib/results";

const STATUS = { found: "Found", not_found: "Not found", rejected: "Left out for lack of proof", failed: "No answer" };

const file = (rows: Parameters<typeof csv>[0], locale: string, name: string) => new Response(csv(rows, locale), {
  headers: { "Content-Type": "text/csv; charset=utf-8", "Content-Disposition": `attachment; filename="${name}.csv"`, "Cache-Control": "no-store" },
});

/** The latest scan, 1 row per value or, with ?list=products, 1 row per product. Each row has its proof. */
export async function GET(request: Request) {
  const b = await requireBusiness(), scan = finishedScans(b.id)[0];
  if (!scan) return new Response("There is no finished scan to export yet.", { status: 404 });
  if (new URL(request.url).searchParams.get("list") === "products") {
    const rows = targetsOf(scan.id).flatMap((t) => itemsOf(t.id).map((x) => [t.name, t.mine ? "Yes" : "No", x.name, x.price, x.oldPrice, x.currency, x.quote, x.link, x.page, x.scraped_at]));
    return file([["Company", "Your business", "Product", "Price", "Price before reduction", "Currency", "Quote", "Product link", "Page read", "Read on (UTC)"], ...rows], await browserLocale(), `products-${scan.finished_at.slice(0, 10)}`);
  }
  const targets = targetsOf(scan.id), values = scanValues(scan.id);
  const rows = answersOf(scan.id).flatMap((a) => {
    const t = targets.find((x) => x.id === a.target_id)!, start = [t.name, t.mine ? "Yes" : "No", a.aspect, STATUS[a.status], a.pages_checked];
    const own = values.filter((v) => v.answer_id === a.id);
    if (!own.length) return [[...start, null, null, null, null, null, null, null, a.note]];
    return own.map((v) => [...start, v.label, v.value, v.comparable, v.comparable_unit, normalize(v.quote), v.url, v.scraped_at, a.note]);
  });
  const failed = targets.filter((t) => t.status === "failed").map((t) => [t.name, t.mine ? "Yes" : "No", null, "Website could not be read", null, null, null, null, null, null, t.url, null, t.error]);
  const head = ["Company", "Your business", "Aspect", "Result", "Pages checked", "Label", "Value", "Comparable number", "Unit", "Quote", "Link", "Read on (UTC)", "Note"];
  return file([head, ...rows, ...failed], await browserLocale(), `comparison-${scan.finished_at.slice(0, 10)}`);
}
