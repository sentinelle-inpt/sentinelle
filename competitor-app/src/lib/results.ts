// Everything the screens show comes from these queries.
import { all } from "./db.ts";
import { quoteIsInPage } from "./proof.ts";

export type Scan = { id: number; started_at: string; finished_at: string; insight_error: string | null };
export type Target = { id: number; mine: number; name: string; host: string; url: string; status: "waiting" | "read" | "failed"; error: string | null };
export type Answer = { id: number; target_id: number; aspect_id: number; aspect: string; definition: string; status: "found" | "not_found" | "rejected" | "failed"; pages_checked: number; note: string | null };
export type Value = {
  id: number; answer_id: number; target_id: number; aspect_id: number; company: string; mine: number; aspect: string; label: string | null; value: string;
  amount: number | null; currency: string | null; quote: string; url: string; title: string | null; scraped_at: string; comparable: number | null; comparable_unit: string | null;
};
export type PageRow = { id: number; url: string; title: string | null; status_code: number | null; error: string | null; scraped_at: string };
export type Change = { aspect: string; before: string; now: string; otherCurrency: boolean };

/** Newest first. */
export const finishedScans = (businessId: number) => all<Scan>("SELECT * FROM scan WHERE business_id = ? AND finished_at IS NOT NULL ORDER BY id DESC", businessId);
export const targetsOf = (scanId: number) => all<Target>("SELECT id, mine, name, host, url, status, error FROM target WHERE scan_id = ? ORDER BY mine DESC, id", scanId);
export const answersOf = (scanId: number) => all<Answer>(`SELECT a.id, a.target_id, a.aspect_id, s.text AS aspect, a.definition, a.status, a.pages_checked, a.note
  FROM answer a JOIN aspect s ON s.id = a.aspect_id JOIN target t ON t.id = a.target_id WHERE t.scan_id = ? ORDER BY s.position, s.id`, scanId);
export const scanValues = (scanId: number) => all<Value>(`SELECT v.id, v.answer_id, a.target_id, a.aspect_id, t.name AS company, t.mine, s.text AS aspect, nullif(v.label, v.value) AS label, v.value, v.amount, v.currency, v.quote,
  p.url, p.title, p.scraped_at, v.comparable, v.comparable_unit
  FROM value v JOIN answer a ON a.id = v.answer_id JOIN target t ON t.id = a.target_id JOIN aspect s ON s.id = a.aspect_id JOIN page p ON p.id = v.page_id
  WHERE t.scan_id = ? ORDER BY s.position, t.mine DESC, t.id, v.id`, scanId);
export const insightsOf = (scanId: number) => all<{ id: number; kind: "insight" | "action"; text: string; value_ids: string }>("SELECT id, kind, text, value_ids FROM insight WHERE scan_id = ? ORDER BY id", scanId)
  .map((i) => ({ ...i, value_ids: JSON.parse(i.value_ids) as number[] }));
export const pagesOf = (targetId: number) => all<PageRow>("SELECT id, url, title, status_code, error, scraped_at FROM page WHERE target_id = ? ORDER BY id", targetId);

export type Comparison = { aspectId: number; aspect: string; unit: string; values: Value[] };

/** Aspects where companies each have exactly 1 number in the same unit. `why` explains the others that hold numbers. */
export function comparisons(scanId: number): { fair: Comparison[]; unfair: { aspect: string; why: string }[] } {
  const fair: Comparison[] = [], unfair: { aspect: string; why: string }[] = [];
  const byAspect = Map.groupBy(scanValues(scanId), (v) => v.aspect_id);
  for (const [aspectId, values] of byAspect) {
    const numbers = values.filter((v) => v.comparable !== null), aspect = values[0].aspect;
    if (new Set(numbers.map((v) => v.target_id)).size < 2) continue;
    const several = [...Map.groupBy(values, (v) => v.target_id).values()].some((x) => x.length > 1);
    const units = new Set(numbers.map((v) => v.comparable_unit ?? ""));
    if (several) unfair.push({ aspect, why: "at least 1 company lists several values" });
    else if (units.size > 1) unfair.push({ aspect, why: `the values use different units (${[...units].map((u) => u || "none").join(", ")})` });
    else fair.push({ aspectId, aspect, unit: [...units][0], values: numbers });
  }
  return { fair, unfair };
}

export function standings(scanId: number) {
  return comparisons(scanId).fair.map(({ aspect, unit, values }) => {
    const n = values.map((v) => v.comparable!), at = (x: number) => values.filter((v) => v.comparable === x).map((v) => v.company);
    return { aspect, unit, lowest: at(Math.min(...n)), highest: at(Math.max(...n)) };
  });
}

export type Position = { aspect: string; unit: string; mine: Value; rank: number; tied: boolean; of: number; median: number; difference: number; percent: number | null; lowest: Value[]; highest: Value[] };

/** Where my business stands among the numbers that can be compared. The median is that of the competitors only. */
export function positions(scanId: number): Position[] {
  return comparisons(scanId).fair.flatMap(({ aspect, unit, values }) => {
    const mine = values.find((v) => v.mine), others = values.filter((v) => !v.mine);
    if (!mine || !others.length) return [];
    const own = mine.comparable!, all = values.map((v) => v.comparable!), middle = median(others.map((v) => v.comparable!));
    const at = (x: number) => values.filter((v) => v.comparable === x);
    return [{ aspect, unit, mine, rank: all.filter((x) => x < own).length + 1, tied: at(own).length > 1, of: all.length, median: middle,
      difference: own - middle, percent: middle > 0 ? ((own - middle) / middle) * 100 : null, lowest: at(Math.min(...all)), highest: at(Math.max(...all)) }];
  });
}

export function median(numbers: number[]): number {
  const n = numbers.toSorted((a, b) => a - b), half = Math.floor(n.length / 2);
  return n.length % 2 ? n[half] : (n[half - 1] + n[half]) / 2;
}

export type Gap = { aspectId: number; aspect: string; found: Target[]; notFound: Target[] };

/** missing: found for competitors, not for me. extra: found for me, not for some competitors. "Not found" only speaks of the pages read. */
export function gaps(scanId: number): { missing: Gap[]; extra: Gap[] } {
  const targets = targetsOf(scanId).filter((t) => t.status === "read"), missing: Gap[] = [], extra: Gap[] = [];
  for (const [aspectId, answers] of Map.groupBy(answersOf(scanId), (a) => a.aspect_id)) {
    const with_ = (status: Answer["status"]) => targets.filter((t) => !t.mine && answers.some((a) => a.target_id === t.id && a.status === status));
    const mine = answers.find((a) => targets.some((t) => t.mine && t.id === a.target_id)), gap = { aspectId, aspect: answers[0].aspect, found: with_("found"), notFound: with_("not_found") };
    if (mine?.status === "not_found" && gap.found.length) missing.push(gap);
    if (mine?.status === "found" && gap.notFound.length) extra.push(gap);
  }
  return { missing, extra };
}

/** 1 website in each finished scan, newest first. */
export function historyOf(host: string, scans: Scan[]) {
  return scans.flatMap((scan) => {
    const target = targetsOf(scan.id).find((t) => t.host === host);
    return target ? [{ scan, target, answers: answersOf(scan.id).filter((a) => a.target_id === target.id), values: scanValues(scan.id).filter((v) => v.target_id === target.id) }] : [];
  });
}

/** Differences with the scan before, for 1 company. A new wording is not a change if the old quote is still on the pages read.
 *  A value found or lost only because other pages were read this time is not a change either. */
export function changesOf(target: Target, scan: Scan, before: Scan | undefined): Change[] {
  const old = before && targetsOf(before.id).find((t) => t.host === target.host && t.status === "read");
  if (!old || target.status !== "read") return [];
  const texts = all<{ markdown: string }>("SELECT markdown FROM page WHERE target_id = ? AND error IS NULL", target.id);
  const readIn = (id: number) => new Set(pagesOf(id).filter((p) => !p.error).map((p) => p.url));
  const readNow = readIn(target.id), readThen = readIn(old.id);
  const oldAnswers = answersOf(before.id).filter((a) => a.target_id === old.id), oldValues = scanValues(before.id);
  const values = scanValues(scan.id);
  const write = (list: Value[]) => list.map((v) => (v.label ? `${v.label}: ${v.value}` : v.value)).join("; ");
  return answersOf(scan.id).filter((a) => a.target_id === target.id).flatMap((a) => {
    const was = oldAnswers.find((x) => x.aspect_id === a.aspect_id);
    if (!was || was.definition !== a.definition) return [];
    const now = values.filter((v) => v.answer_id === a.id), then = oldValues.filter((v) => v.answer_id === was.id);
    const settled = (s: Answer["status"]) => s === "found" || s === "not_found";
    if (!settled(a.status) || !settled(was.status) || write(now) === write(then)) return [];
    if (then.length && then.every((v) => texts.some((p) => quoteIsInPage(v.quote, p.markdown)))) return [];
    if (!then.some((v) => readNow.has(v.url)) && !now.some((v) => readThen.has(v.url))) return [];
    const empty = (x: Answer) => `Not found on ${x.pages_checked} ${x.pages_checked === 1 ? "page" : "pages"}`;
    const money = (list: Value[]) => [...new Set(list.flatMap((v) => v.currency ?? []))].sort().join();
    return [{ otherCurrency: !!money(now) && !!money(then) && money(now) !== money(then), aspect: a.aspect, before: write(then) || empty(was), now: write(now) || empty(a) }];
  });
}
