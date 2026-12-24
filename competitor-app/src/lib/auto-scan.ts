// Scans again every week, for the businesses where the user turned it on. Works only while the app is running.
import { all, competitorsOf, currentBusiness, type Business } from "./db.ts";
import { isBusy } from "./job.ts";
import { startScan } from "./scan-job.ts";

const WEEK = 7 * 86_400_000, CHECK_EVERY = 10 * 60_000;

/** When the next scan is due, or null if none is planned. A scan that failed counts too, so that credits are not spent in a loop. */
export function nextScan(b: Business): Date | null {
  if (!b.auto_scan || !b.confirmed_at || !competitorsOf(b.id).some((c) => c.status === "confirmed")) return null;
  const last = all<{ started_at: string }>("SELECT started_at FROM scan WHERE business_id = ? ORDER BY id DESC LIMIT 1", b.id)[0];
  return last ? new Date(Date.parse(last.started_at) + WEEK) : null;
}

export function dueBusinesses(at: Date): Business[] {
  return all<Business>("SELECT * FROM business WHERE auto_scan = 1").filter((b) => {
    const user = all<{ user_id: number }>("SELECT user_id FROM business WHERE id = ?", b.id)[0].user_id, next = nextScan(b);
    return next !== null && next <= at && currentBusiness(user)?.id === b.id && !isBusy(b.id);
  });
}

const store = globalThis as unknown as { autoScan?: NodeJS.Timeout };

export function watchForDueScans(): void {
  clearInterval(store.autoScan);
  store.autoScan = setInterval(() => {
    try {
      for (const b of dueBusinesses(new Date())) startScan(b);
    } catch (e) {
      console.error("The weekly scan could not be checked:", e);
    }
  }, CHECK_EVERY);
}
