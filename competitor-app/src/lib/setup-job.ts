// Reads my site, turns my aspects into definitions, and proposes competitors. Runs in the background.
import { z } from "zod";
import { aspectsOf, competitorsOf, db, type Business } from "./db.ts";
import { askGemini, untrusted } from "./gemini.ts";
import { requireKey } from "./keys.ts";
import { startJob, type JobContext } from "./job.ts";
import { quoteIsInPage } from "./proof.ts";
import { firecrawl, patiently, savePage, type SavedPage } from "./scrape.ts";
import { hostOf } from "./url.ts";
import { VALUE_TYPES } from "./value-types.ts";

const QUERIES = 3, RESULTS_PER_QUERY = 10, CANDIDATES = 8;

export const Plan = z.object({
  aspects: z.array(z.object({
    id: z.number().int(),
    question: z.string().min(1).describe("The question to answer from a company's website"),
    value_type: z.enum(VALUE_TYPES),
    unit: z.string().nullable().describe("Unit of the value, such as days or per month. null if it has none"),
    page_kinds: z.array(z.string()).describe("Kinds of page that probably hold the answer"),
  })),
  queries: z.array(z.string()).describe(`${QUERIES} web searches that find businesses selling the same thing in the same market`),
});

export const Verdicts = z.object({
  candidates: z.array(z.object({
    page: z.number().int().describe("The number of the page, exactly as given"),
    kind: z.enum(["business", "directory", "marketplace", "news", "other"]),
    sells_the_same: z.boolean(),
    name: z.string().nullable().describe("The business name as written on its page"),
    reason: z.string().describe("One short sentence, from this page only"),
    quote: z.string().nullable().describe("Exact text copied from the page that shows what it sells"),
  })),
});

export const startSetup = (business: Business) => startJob(business.id, "setup", (job) => run(job, business));

async function run({ jobId, step, problem }: JobContext, b: Business): Promise<void> {
  requireKey("FIRECRAWL_API_KEY");
  requireKey("GEMINI_API_KEY"); // before any credit is spent
  step(`Reading ${hostOf(b.website)}`);
  const mine = await savePage(b.id, jobId, b.website, { fresh: true });

  step("Defining your aspects");
  const aspects = aspectsOf(b.id);
  const market = `Category: ${b.category}\nCountry: ${b.country}\nLanguage: ${b.language}`;
  const plan = await askGemini(Plan, `Prepare a comparison of a business with its competitors.
1. For each aspect the user wrote, define what to look for on a company's website. Stay close to the user's words. Do not answer the question.
2. Write ${QUERIES} web searches, in the language of the market, that find other businesses selling the same thing there. Base them only on the page and market below.

${market}
Aspects: ${JSON.stringify(aspects.map(({ id, text }) => ({ id, text })))}

${untrusted("THE BUSINESS'S OWN PAGE", mine.markdown.slice(0, 20_000))}`);
  const define = db().prepare("UPDATE aspect SET question = ?, value_type = ?, unit = ?, page_kinds = ? WHERE id = ? AND question IS NULL");
  for (const a of aspects) {
    const d = plan.aspects.find((x) => x.id === a.id);
    if (d) define.run(d.question, d.value_type, d.unit, d.page_kinds.join(", "), a.id);
    else if (!a.question) problem(`Gemini gave no definition for “${a.text}”. Write it below.`);
  }

  if (competitorsOf(b.id).some((c) => c.source === "you" && c.status !== "removed")) return; // you named them: no search
  db().prepare("DELETE FROM competitor WHERE business_id = ? AND source = 'search' AND status IN ('proposed', 'rejected')").run(b.id);

  const known = new Set([hostOf(b.website), ...competitorsOf(b.id).map((c) => c.host)]);
  const queries = plan.queries.slice(0, QUERIES);
  const lists: string[][] = [];
  for (const [i, query] of queries.entries()) {
    step(`Searching the web, ${i + 1} of ${queries.length}: ${query}`);
    try {
      const found = await patiently(() => firecrawl().search(query, { limit: RESULTS_PER_QUERY, location: b.country }));
      lists.push((found.web ?? []).flatMap((r) => ("url" in r && r.url ? [r.url] : [])));
    } catch (e) {
      problem(`Firecrawl could not search “${query}”: ${e instanceof Error ? e.message : String(e)}`);
    }
  }
  if (!lists.length) throw new Error("No web search worked. The reasons are listed below.");
  const candidates: string[] = [];
  for (let rank = 0; rank < RESULTS_PER_QUERY; rank++) for (const list of lists) {
    if (!list[rank] || candidates.length >= CANDIDATES) continue;
    const host = hostOf(list[rank]);
    if (known.has(host)) continue;
    known.add(host);
    candidates.push(`${new URL(list[rank]).origin}/`);
  }
  if (!candidates.length) throw new Error("The searches found no new website. Add competitors yourself, or describe what you sell in other words.");

  const pages: SavedPage[] = [];
  for (const [i, url] of candidates.entries()) {
    step(`Reading ${hostOf(url)}, ${i + 1} of ${candidates.length}`);
    try {
      pages.push(await savePage(b.id, jobId, url));
    } catch (e) {
      problem(e instanceof Error ? e.message : String(e));
    }
  }
  if (!pages.length) throw new Error("None of the websites found could be read. The reasons are listed below.");

  step(`Checking which of ${pages.length} websites are competitors`);
  const { candidates: verdicts } = await askGemini(Verdicts, `Decide which of these websites are businesses that sell the same thing as the user, in the same market.
Directories, marketplaces, news sites and blogs are not competitors. Use only the text of each page, never your own knowledge.
Give one answer for every page, with its page number.

The user sells:
${market}

${pages.map((p, i) => untrusted(`PAGE NUMBER ${i + 1}: ${p.url}`, p.markdown.slice(0, 8_000))).join("\n\n")}`);

  const save = db().prepare(`INSERT INTO competitor (business_id, host, url, name, source, status, reason, quote, page_id)
    VALUES (?, ?, ?, ?, 'search', ?, ?, ?, ?) ON CONFLICT DO NOTHING`);
  for (const [i, p] of pages.entries()) {
    const v = verdicts.find((x) => x.page === i + 1);
    if (!v) { problem(`Gemini did not judge ${p.url}`); continue; }
    const host = hostOf(p.url);
    const name = v.name && (quoteIsInPage(v.name, p.markdown) || p.title?.includes(v.name)) ? v.name : host;
    let status = v.kind === "business" && v.sells_the_same ? "proposed" : "rejected";
    if (status === "proposed" && !(v.quote && quoteIsInPage(v.quote, p.markdown))) {
      status = "rejected";
      problem(`${host} was left out: the quote Gemini gave is not on its homepage`);
    }
    save.run(b.id, host, p.url, name, status, v.reason, v.quote, p.id);
  }
}

