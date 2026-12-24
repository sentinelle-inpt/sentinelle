import { Firecrawl } from "firecrawl";
import { countryCode } from "./country.ts";
import { all, db, now } from "./db.ts";
import { requireKey } from "./keys.ts";

export const firecrawl = () => new Firecrawl({ apiKey: requireKey("FIRECRAWL_API_KEY") });
const NEARLY_EMPTY = 200;

const TRIES = 5;
let pausedUntil = 0; // shared, so that parallel readers wait together

/** Plans allow a number of requests per minute. When Firecrawl says to wait, the app waits and asks again. Any other error is reported. */
export async function patiently<R>(ask: () => Promise<R>): Promise<R> {
  for (let left = TRIES; ; left--) {
    const pause = pausedUntil - Date.now();
    if (pause > 0) await new Promise((done) => setTimeout(done, pause));
    try {
      return await ask();
    } catch (e) {
      const wait = secondsToWait(e);
      if (wait === null || left <= 1) throw e;
      pausedUntil = Math.max(pausedUntil, Date.now() + (wait + 2) * 1000);
    }
  }
}

/** Seconds that Firecrawl asks to wait, or null if the error is not about its rate limit. */
export function secondsToWait(e: unknown): number | null {
  const text = e instanceof Error ? e.message : String(e);
  if ((e as { status?: number } | null)?.status !== 429 && !/rate limit exceeded/i.test(text)) return null;
  return Math.min(Number(text.match(/retry after (\d+)\s*s/i)?.[1] ?? 60), 120);
}

export type SavedPage = { id: number; url: string; title: string | null; markdown: string };

/** Reads one public page and saves its full text before anything uses it. `whole` keeps the menu and the footer. */
export async function savePage(businessId: number, jobId: number, url: string, { fresh = false, whole = false, targetId = null as number | null } = {}): Promise<SavedPage> {
  const save = db().prepare("INSERT INTO page (business_id, job_id, target_id, url, title, status_code, markdown, error, scraped_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)");
  let status: number | null = null, title: string | null = null;
  const fail = (message: string, cause?: unknown): never => {
    save.run(businessId, jobId, targetId, url, title, status, "", message, now());
    throw new Error(message, { cause });
  };
  // Many sites change prices and currency with the visitor, so every page is read from the same country: my market.
  const country = countryCode(all<{ country: string }>("SELECT country FROM business WHERE id = ?", businessId)[0].country);
  const options = { ...(country ? { location: { country } } : {}), formats: ["markdown" as const], ...(whole ? { onlyMainContent: false } : {}), ...(fresh ? { maxAge: 0 } : {}) };
  let doc;
  try {
    doc = await patiently(() => firecrawl().scrape(url, options));
    if (!whole && (doc.markdown ?? "").trim().length < NEARLY_EMPTY) doc = await patiently(() => firecrawl().scrape(url, { ...options, onlyMainContent: false }));
  } catch (e) {
    return fail(`Firecrawl could not read ${url}: ${e instanceof Error ? e.message : String(e)}`, e);
  }
  const markdown = doc.markdown ?? "";
  status = doc.metadata?.statusCode ?? null;
  title = doc.metadata?.title ?? null;
  if (status !== null && status >= 400) return fail(`${url} answered with error ${status}`);
  if (!markdown.trim()) return fail(`${url} has no readable text`);
  const { lastInsertRowid } = save.run(businessId, jobId, targetId, url, title, status, markdown, null, now());
  return { id: Number(lastInsertRowid), url, title, markdown };
}
