// From the rows of a query to what a chart draws. No React here, so that it can be tested alone.
import type { QueryResult, SemanticQuery, Vocabulary, Widget } from "../../api/client";

export const PERIODS = ["day", "week", "month"];
export const MAX_SERIES = 8, MAX_BARS = 20;
export type Row = Record<string, string | number | null>;

/** Colour belongs to the name, not to its rank: hiding a competitor does not repaint the others. */
export function colorOf(name: string, dimension: string, vocabulary: Vocabulary, shown: string[]): string {
  const all = vocabulary.values[dimension] ?? [];
  const i = all.length <= MAX_SERIES ? all.indexOf(name) : -1;
  return `var(--chart-${((i >= 0 ? i : shown.indexOf(name)) % MAX_SERIES) + 1})`;
}

export function shape(r: QueryResult): { x: string; series: string | null; names: string[]; data: Row[]; hidden: number } {
  const time = r.by.find((d) => PERIODS.includes(d));
  const x = time ?? r.by[0], series = r.by.find((d) => d !== x) ?? null;
  const rows = r.rows as Row[], label = (v: unknown) => String(v ?? "—");
  if (!series) {
    const data = rows.map((o) => ({ x: label(o[x]), value: o.value }));
    if (!time) data.sort((a, b) => Number(b.value) - Number(a.value));
    const kept = time ? data : data.slice(0, MAX_BARS);
    return { x, series, names: ["value"], data: kept, hidden: data.length - kept.length };
  }
  const weight = new Map<string, number>();
  for (const o of rows) weight.set(label(o[series]), (weight.get(label(o[series])) ?? 0) + 1);
  const names = [...weight.keys()].sort((a, b) => weight.get(b)! - weight.get(a)! || a.localeCompare(b)).slice(0, MAX_SERIES).sort();
  const points = new Map<string, Row>();
  for (const o of rows) {
    if (!names.includes(label(o[series]))) continue;
    const p = points.get(label(o[x])) ?? { x: label(o[x]) };
    p[label(o[series])] = o.value;
    points.set(label(o[x]), p);
  }
  const data = [...points.values()], kept = time ? data : data.slice(0, MAX_BARS);
  return { x, series, names, data: kept, hidden: weight.size - names.length + data.length - kept.length };
}

export type Filters = { country: string; competitor: string; days: string };

/** The filters above the dashboard narrow every chart; they never widen what a chart already excludes. */
export function narrow(q: SemanticQuery, f: Filters): SemanticQuery {
  const filters = [...(q.filters ?? [])];
  for (const field of ["country", "competitor"] as const) if (f[field]) filters.push({ field, op: "in", value: [f[field]] });
  return { ...q, filters, range: f.days ? { last_days: Number(f.days) } : q.range };
}

export function move<T>(list: T[], from: number, to: number): T[] {
  if (to < 0 || to >= list.length) return list;
  const out = [...list];
  out.splice(to, 0, ...out.splice(from, 1));
  return out;
}

export const newId = () => Math.random().toString(36).slice(2, 10);
/** Keep only what the chosen type can use, so that the server accepts it. */
export function tidy(w: Widget): Widget {
  if (w.type === "text") return { ...w, query: null };
  const q = w.query!, by = w.type === "kpi" ? [] : [...new Set(q.by ?? [])];
  return { ...w, text: "", query: { ...q, by } };
}
