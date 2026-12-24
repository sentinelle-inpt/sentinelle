// 1 scan: choose pages, read them, extract each aspect with its proof, then write insights.
import { z } from "zod";
import { all, aspectsOf, competitorsOf, db, now, type Business } from "./db.ts";
import { countryCode } from "./country.ts";
import { askGemini, untrusted } from "./gemini.ts";
import { startJob, type JobContext } from "./job.ts";
import { requireKey } from "./keys.ts";
import { comparable, hasNumber, numbersAreIn } from "./numbers.ts";
import { linksIn } from "./links.ts";
import { quoteIsInPage, readable, withoutRepeats } from "./proof.ts";
import { gaps, standings, scanValues } from "./results.ts";
import { firecrawl, patiently, savePage, type SavedPage } from "./scrape.ts";
import { hostOf } from "./url.ts";

const LINKS_PER_SITE = 400, PAGE_CHARS = 120_000, SITE_CHARS = 500_000, INSIGHTS = 3, ACTIONS = 3;
const message = (e: unknown) => (e instanceof Error ? e.message : String(e));

type Target = { id: number; mine: number; name: string; host: string; url: string; urls: string | null; status: string };

const Choice = z.object({ sites: z.array(z.object({ site: z.number().int(), links: z.array(z.number().int()).describe("Numbers of the chosen links, best first") })) });

const Answers = z.object({
  answers: z.array(z.object({
    aspect: z.number().int().describe("The number of the aspect, exactly as given"),
    found: z.boolean(),
    values: z.array(z.object({
      label: z.string().nullable().describe("What this value belongs to, such as the name of a plan, copied exactly from the page. null if there is only one value"),
      value: z.string().describe("The value, short, in the words of the page"),
      amount: z.number().nullable().describe("The number alone, only if it is written in digits in the quote"),
      currency: z.string().nullable().describe("ISO 4217 code, for money only"),
      period: z.enum(["hour", "day", "week", "month", "year"]).nullable().describe("What a price is charged per, for money only. null for a single payment"),
      unit: z.string().nullable().describe("Unit of a number that is not money, in English, such as days"),
      quote: z.string().describe("Exact text copied from one page that proves the value and holds its number"),
      page: z.number().int().describe("The number of the page the quote is copied from"),
    })),
  })),
});

const Sentences = z.array(z.object({ text: z.string().describe("One plain sentence"), values: z.array(z.number().int()).describe("IDs of every value used") }));
const Insights = z.object({ insights: Sentences, actions: Sentences });

export function startScan(b: Business): boolean {
  return startJob(b.id, "scan", (job) => {
    const scanId = Number(db().prepare("INSERT INTO scan (business_id, started_at) VALUES (?, ?)").run(b.id, now()).lastInsertRowid);
    const add = db().prepare("INSERT INTO target (scan_id, mine, name, host, url) VALUES (?, ?, ?, ?, ?)");
    add.run(scanId, 1, b.name, hostOf(b.website), b.website);
    for (const c of competitorsOf(b.id)) if (c.status === "confirmed") add.run(scanId, 0, c.name, c.host, c.url);
    return run(job, b, scanId);
  });
}

/** Continues the latest scan: only the companies and insights that failed. Pages already read are used again. */
export function resumeScan(b: Business): boolean {
  const scan = all<{ id: number }>("SELECT id FROM scan WHERE business_id = ? ORDER BY id DESC LIMIT 1", b.id)[0];
  return scan ? startJob(b.id, "scan", (job) => run(job, b, scan.id)) : startScan(b);
}

async function run(job: JobContext, b: Business, scanId: number): Promise<void> {
  requireKey("FIRECRAWL_API_KEY");
  requireKey("GEMINI_API_KEY"); // before any credit is spent
  if (!countryCode(b.country)) job.problem(`“${b.country}” is not a country name the app knows, so sites may show prices for another country.`);
  const fresh = all("SELECT id FROM scan WHERE business_id = ? AND id < ? LIMIT 1", b.id, scanId).length > 0;
  const open = () => all<Target>("SELECT * FROM target WHERE scan_id = ? AND status <> 'read' ORDER BY id", scanId);
  await choosePages(job, b, open().filter((t) => !t.urls), fresh);
  for (const t of open()) {
    try {
      await extract(job, b, t, await readPages(job, b, t, fresh));
      db().prepare("UPDATE target SET status = 'read', error = NULL WHERE id = ?").run(t.id);
    } catch (e) {
      db().prepare("UPDATE target SET status = 'failed', error = ? WHERE id = ?").run(message(e), t.id);
      job.problem(`${t.name}: ${message(e)}`);
    }
  }
  const failed = open();
  if (failed.length === all("SELECT id FROM target WHERE scan_id = ?", scanId).length) throw new Error("No website gave a result. The reasons are listed below.");
  db().prepare("UPDATE scan SET finished_at = COALESCE(finished_at, ?) WHERE id = ?").run(now(), scanId);
  job.step("Writing insights");
  try {
    await writeInsights(job, scanId);
    db().prepare("UPDATE scan SET insight_error = NULL WHERE id = ?").run(scanId);
  } catch (e) {
    db().prepare("UPDATE scan SET insight_error = ? WHERE id = ?").run(message(e), scanId);
  }
}

async function choosePages({ jobId, step, problem }: JobContext, b: Business, targets: Target[], fresh: boolean): Promise<void> {
  if (!targets.length) return;
  const aspects = aspectsOf(b.id);
  const sites: { target: Target; links: { url: string; title?: string }[] }[] = [];
  for (const target of targets) {
    step(`Listing the pages of ${target.host}`);
    const links = [{ url: target.url, title: "Homepage" }] as { url: string; title?: string }[];
    const seen = new Set([target.url.replace(/\/$/, "")]);
    const add = (found: { url: string; title?: string }[]) => {
      for (const l of found) {
        if (links.length > LINKS_PER_SITE) return;
        if (!URL.canParse(l.url)) continue;
        const host = hostOf(l.url), key = l.url.replace(/#.*$/, "").replace(/\/$/, "");
        if ((host !== target.host && !host.endsWith(`.${target.host}`)) || /\.(jpe?g|png|gif|svg|webp|mp4|zip|css|js|xml)$/i.test(key) || seen.has(key)) continue;
        seen.add(key);
        links.push({ url: l.url, title: l.title });
      }
    };
    // The whole homepage first: its menu and footer name the pages that a list of addresses can miss.
    try {
      const home = all<SavedPage>("SELECT id, url, title, markdown FROM page WHERE target_id = ? AND url = ? AND error IS NULL", target.id, target.url)[0]
        ?? await savePage(b.id, jobId, target.url, { fresh, whole: true, targetId: target.id });
      add(linksIn(home.markdown, target.url, LINKS_PER_SITE * 0.75));
    } catch (e) {
      problem(message(e)); // it is tried again with the other pages
    }
    try {
      add((await patiently(() => firecrawl().map(target.url, { limit: LINKS_PER_SITE, ignoreQueryParameters: true }))).links);
    } catch (e) {
      problem(`Firecrawl could not list the pages of ${target.host}, so only pages linked from its homepage are read: ${message(e)}`);
    }
    sites.push({ target, links });
  }
  const big = sites.filter((s) => s.links.length > b.max_pages);
  const chosen = new Map<number, number[]>();
  if (big.length) {
    step("Choosing the pages to read");
    const { sites: picks } = await askGemini(Choice, `For each website, choose up to ${b.max_pages - 1} links that most probably answer the questions. The homepage is always read, so leave it out.
Go through the questions one by one: for each, choose the link most likely to answer it before choosing a second link for any other. Conditions are often on help, policy or terms pages.
Prefer pages about the whole offer to pages about one article or one product. Skip blogs, account, cart and search pages. Never choose 2 links to the same content.

Questions: ${JSON.stringify(aspects.map((a) => ({ question: a.question ?? a.text, pages: a.page_kinds })))}

${big.map((s) => untrusted(`SITE NUMBER ${sites.indexOf(s)}: ${s.target.host}`, s.links.map((l, i) => (i ? `${i} ${l.url} ${l.title?.slice(0, 80) ?? ""}` : "")).join("\n"))).join("\n\n")}`);
    for (const p of picks) chosen.set(p.site, p.links);
  }
  for (const [i, s] of sites.entries()) {
    if (big.includes(s) && !chosen.has(i)) problem(`Gemini chose no page for ${s.target.host}, so only its homepage is read.`);
    const picks = big.includes(s) ? [0, ...(chosen.get(i) ?? [])] : s.links.map((_, n) => n);
    const urls = [...new Set([s.target.url, ...provenBefore(b.id, s.target), ...picks.flatMap((n) => s.links[n]?.url ?? [])])].slice(0, b.max_pages);
    db().prepare("UPDATE target SET urls = ? WHERE id = ?").run(JSON.stringify(urls), s.target.id);
  }
}

/** Pages that gave a value in the last finished scan of this website. Reading them again makes 2 scans comparable. */
function provenBefore(businessId: number, t: Target): string[] {
  return all<{ url: string }>(`SELECT p.url FROM value v JOIN page p ON p.id = v.page_id JOIN target x ON x.id = p.target_id
    WHERE x.id = (SELECT max(y.id) FROM target y JOIN scan s ON s.id = y.scan_id WHERE s.business_id = ? AND s.finished_at IS NOT NULL AND y.host = ? AND y.status = 'read' AND y.id < ?)
    GROUP BY p.url ORDER BY count(DISTINCT v.answer_id) DESC`, businessId, t.host, t.id).map((p) => p.url);
}

async function readPages({ jobId, step }: JobContext, b: Business, t: Target, fresh: boolean): Promise<SavedPage[]> {
  const urls = JSON.parse(t.urls ?? "[]") as string[];
  const pages = all<SavedPage>("SELECT id, url, title, markdown FROM page WHERE target_id = ? AND error IS NULL", t.id);
  const todo = urls.filter((u) => !pages.some((p) => p.url === u));
  db().prepare("DELETE FROM page WHERE target_id = ? AND error IS NOT NULL").run(t.id); // they are tried again now
  let last: unknown, done = 0;
  const reader = async () => {
    for (let url = todo.shift(); url; url = todo.shift()) {
      step(`Reading page ${++done} of ${urls.length} on ${t.host}`);
      try { pages.push(await savePage(b.id, jobId, url, { fresh, targetId: t.id })); } catch (e) { last = e; } // saved with its reason
    }
  };
  done = pages.length;
  await Promise.all([reader(), reader()]);
  if (!pages.length) throw last ?? new Error(`No page to read on ${t.host}`);
  return pages.sort((x, y) => urls.indexOf(x.url) - urls.indexOf(y.url));
}

async function extract({ step }: JobContext, b: Business, t: Target, pages: SavedPage[]): Promise<void> {
  step(`Looking for your aspects in ${pages.length} ${pages.length === 1 ? "page" : "pages"} of ${t.host}`);
  const aspects = aspectsOf(b.id);
  let room = SITE_CHARS, cut = 0;
  const texts = withoutRepeats(pages.map((p) => readable(p.markdown))).map((full) => {
    const text = full.slice(0, Math.min(PAGE_CHARS, room));
    room -= text.length;
    if (text.length < full.length) cut++;
    return text;
  });
  const { answers } = await askGemini(Answers, `Read the pages of one company, ${t.name}, and answer each question from them.
Rules:
- Use only these pages, never your own knowledge. If they do not answer a question, set found to false and give no value. Never guess.
- Not mentioned does not mean "no". Answer "no" only if a page says so.
- Give one value per plan, product or case the question asks about, and only current prices, not crossed-out ones.
- If the same price or fact appears twice, give it once.
- A page rarely uses the words of the question: a headline can state a promise, a button can state a trial length.
- Copy each quote exactly, as one unbroken piece of one page, with the number in it, and with the name of the plan or case when it stands next to it.

Questions:
${aspects.map((a, i) => `${i + 1}. ${a.question ?? a.text} (the user wrote “${a.text}”; type: ${a.value_type ?? "text"}${a.unit ? `; unit: ${a.unit}` : ""})`).join("\n")}

${pages.map((p, i) => untrusted(`PAGE NUMBER ${i + 1}: ${p.url}`, texts[i])).join("\n\n")}`, { careful: true });

  const d = db();
  d.exec("BEGIN");
  try {
    d.prepare("DELETE FROM value WHERE answer_id IN (SELECT id FROM answer WHERE target_id = ?)").run(t.id);
    d.prepare("DELETE FROM answer WHERE target_id = ?").run(t.id);
    const addAnswer = d.prepare("INSERT INTO answer (target_id, aspect_id, definition, status, pages_checked, note) VALUES (?, ?, ?, ?, ?, ?)");
    const addValue = d.prepare(`INSERT INTO value (answer_id, page_id, label, value, amount, currency, period, unit, quote, comparable, comparable_unit)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`);
    for (const [i, a] of aspects.entries()) {
      const type = a.value_type ?? "text", given = answers.find((x) => x.aspect === i + 1);
      const good: (z.infer<typeof Answers>["answers"][number]["values"][number] & { pageId: number })[] = [], refused: string[] = [];
      for (const v of given?.found ? given.values : []) {
        const page = pages[v.page - 1];
        const proven = page && quoteIsInPage(v.quote, page.markdown) ? page : pages.find((p) => quoteIsInPage(v.quote, p.markdown));
        if (!v.value.trim() || !proven) refused.push(`“${v.value}”: its quote is not on a page that was read`);
        else if (!numbersAreIn(v.value, v.quote)) refused.push(`“${v.value}”: its number is not in the quote`);
        else good.push({ ...v, amount: v.amount !== null && hasNumber(v.quote, v.amount) ? v.amount : null, label: v.label && quoteIsInPage(v.label, proven.markdown) ? v.label : null, pageId: proven.id });
      }
      const status = good.length ? "found" : refused.length ? "rejected" : given ? "not_found" : "failed";
      const notes = [refused.length && `Left out for lack of proof: ${refused.join("; ")}.`, !given && "Gemini gave no answer for this aspect.",
        cut && `${cut} long ${cut === 1 ? "page was" : "pages were"} read only in part.`].filter(Boolean).join(" ");
      const id = addAnswer.run(t.id, a.id, JSON.stringify([a.question, type, a.unit]), status, pages.length, notes || null).lastInsertRowid;
      for (const v of good) {
        const c = comparable(v, type);
        addValue.run(id, v.pageId, v.label, v.value, v.amount, v.currency, v.period, v.unit, v.quote, c?.amount ?? null, c?.unit ?? null);
      }
    }
    d.exec("COMMIT");
  } catch (e) {
    d.exec("ROLLBACK");
    throw e;
  }
}

async function writeInsights({ problem }: JobContext, scanId: number): Promise<void> {
  db().prepare("DELETE FROM insight WHERE scan_id = ?").run(scanId);
  const values = scanValues(scanId);
  if (new Set(values.map((v) => v.target_id)).size < 2) return; // nothing to compare
  const { missing } = gaps(scanId);
  const { insights, actions } = await askGemini(Insights, `Help the business marked "mine" compare itself with the others.
1. insights: up to ${INSIGHTS} short, plain sentences that say what the values show. No advice here.
2. actions: up to ${ACTIONS} short, plain sentences, each with one thing the business could consider doing, and the values that are the reason for it. Start with a verb. Give the most useful first.
   Never promise or predict a result. Do not suggest what its own values show it already does. If the values support no action, give none.
Rules for both: use only the values below, and give the IDs of all the values each sentence uses. Do not calculate, count or estimate, and write no number that is not in those values.
Say that one company is the lowest or highest only if the standings, computed by the app, say so. A missing company was not found: that does not mean "no". For something not found on the pages of "mine", suggest showing it clearly on the website, not that the business lacks it.

${untrusted("VALUES", values.map((v) => JSON.stringify({ id: v.id, company: v.company, mine: !!v.mine, aspect: v.aspect, label: v.label, value: v.value })).join("\n"))}

${untrusted("STANDINGS", standings(scanId).map((s) => `${s.aspect} (${s.unit}): lowest ${s.lowest.join(" and ")}; highest ${s.highest.join(" and ")}`).join("\n") || "none")}

${untrusted("NOT FOUND ON THE PAGES OF MINE, BUT FOUND FOR OTHERS", missing.map((g) => g.aspect).join("\n") || "none")}`);
  const save = db().prepare("INSERT INTO insight (scan_id, kind, text, value_ids) VALUES (?, ?, ?, ?)");
  const kept = { insight: 0, action: 0 }, most = { insight: INSIGHTS, action: ACTIONS };
  for (const { kind, text, values: ids } of [...insights.map((x) => ({ ...x, kind: "insight" as const })), ...actions.map((x) => ({ ...x, kind: "action" as const }))]) {
    const used = values.filter((v) => ids.includes(v.id));
    const known = ids.length > 0 && ids.every((id) => used.some((v) => v.id === id));
    if (!known || !numbersAreIn(text, used.map((v) => `${v.label ?? ""} | ${v.value} | ${v.company} | ${v.aspect} | ${v.quote}`).join(" | "))) {
      problem(`An ${kind} was left out because the saved values do not prove it: “${text}”`);
    } else if (kept[kind]++ < most[kind]) save.run(scanId, kind, text, JSON.stringify([...new Set(ids)]));
  }
}
