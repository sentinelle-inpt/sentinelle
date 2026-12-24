// What a plan line is made of: fields to edit, a one-line summary, and an empty line to add.
import type { TFunction } from "i18next";
import type { S } from "../../api/client";

export type Item = S["SuggestionOut"]["proposed"];
export type Kind = Item["kind"];
export type Of<K extends Kind> = Extract<Item, { kind: K }>;
export type Line = { id: string; suggestionId?: string; item: Item; kept: boolean; reason: string; confidence?: string };

export const KINDS = ["scope", "competitor", "entity_type", "source", "news_query", "keyword", "kpi", "analysis", "chart", "schedule"] as const satisfies readonly Kind[];
export const AGGREGATIONS = ["avg", "min", "max", "median", "count", "latest"];
export const DIMENSIONS = ["competitor", "entity", "variant", "country", "day", "week", "month"];
export const ATTRIBUTE_TYPES = ["string", "number", "quantity", "money", "date", "boolean", "text"];
export const MODULES = ["competitor_comparison", "price_monitoring", "price_index", "promotions", "assortment", "swot", "trend_detection", "sentiment", "anomalies", "forecast", "battlecards", "briefing"];

export type FieldSpec = {
  name: string; type: "text" | "number" | "list" | "select" | "metric";
  options?: string[]; labels?: string;                  // labels: translation prefix of the options
  required?: boolean; upper?: boolean; min?: number; max?: number;
};

export const FIELDS: Record<Exclude<Kind, "entity_type">, FieldSpec[]> = {
  scope: [
    { name: "countries", type: "list", upper: true }, { name: "languages", type: "list" },
    { name: "currency", type: "text", required: true, upper: true }, { name: "timezone", type: "text", required: true },
    { name: "last_days", type: "number", min: 1, max: 3650 }],
  competitor: [{ name: "name", type: "text", required: true }, { name: "website", type: "text" }],
  source: [
    { name: "name", type: "text", required: true }, { name: "url", type: "text", required: true },
    { name: "source_type", type: "select", options: ["static_page", "dynamic_page", "rss_feed"], labels: "sourceType" },
    { name: "competitor", type: "text" }, { name: "country", type: "text", upper: true }],
  news_query: [{ name: "query", type: "text", required: true }, { name: "language", type: "text" }, { name: "country", type: "text", upper: true }],
  keyword: [{ name: "text", type: "text", required: true }],
  kpi: [
    { name: "label", type: "text", required: true }, { name: "metric", type: "metric" },
    { name: "aggregation", type: "select", options: AGGREGATIONS, labels: "aggregation" }],
  analysis: [{ name: "module", type: "select", options: MODULES, labels: "module" }],
  chart: [
    { name: "title", type: "text", required: true },
    { name: "chart", type: "select", options: ["line", "bar", "heatmap", "table"], labels: "chartType" },
    { name: "metric", type: "metric" },
    { name: "aggregation", type: "select", options: AGGREGATIONS, labels: "aggregation" },
    { name: "by", type: "list", required: true }],
  schedule: [
    { name: "frequency", type: "select", options: ["hourly", "daily", "weekly", "monthly"], labels: "frequency" },
    { name: "hour", type: "number", min: 0, max: 23, required: true }, { name: "minute", type: "number", min: 0, max: 59, required: true }],
};

/** Kinds that may hold several lines. The others are edited, not added. */
export const BLANK: { [K in Kind]?: () => Of<K> } = {
  competitor: () => ({ kind: "competitor", name: "", website: null }),
  source: () => ({ kind: "source", name: "", url: "", source_type: "static_page", competitor: null, country: null }),
  news_query: () => ({ kind: "news_query", query: "", language: null, country: null }),
  keyword: () => ({ kind: "keyword", text: "" }),
  kpi: () => ({ kind: "kpi", label: "", metric: "price", aggregation: "avg" }),
  analysis: () => ({ kind: "analysis", module: "price_monitoring" }),
  chart: () => ({ kind: "chart", title: "", chart: "bar", metric: "price", aggregation: "avg", by: ["competitor"] }),
};

export function missing(item: Item): string[] {
  if (item.kind === "entity_type") return (item.attributes ?? []).some((a) => !a.label.trim()) ? ["label"] : [];
  const values = item as unknown as Record<string, unknown>;
  return FIELDS[item.kind].filter((f) => {
    const v = values[f.name];
    return f.required && (v == null || (typeof v === "string" && !v.trim()) || (Array.isArray(v) && !v.length));
  }).map((f) => f.name);
}

/** Metrics that the kept entity type measures. Without one, the server uses a generic type with a price. */
export function metricsOf(lines: Line[]): string[] {
  const entities = lines.filter((l) => l.kept && l.item.kind === "entity_type").map((l) => l.item as Of<"entity_type">);
  const own = entities.flatMap((e) => (e.attributes ?? []).filter((a) => a.metric).map((a) => a.key));
  return [...new Set([...(entities.length ? own : ["price"]), "availability"])];
}

export function summary(item: Item, t: TFunction): { title: string; detail: string } {
  const join = (...parts: (string | null | undefined | false)[]) => parts.filter(Boolean).join(" · ");
  switch (item.kind) {
    case "scope": return { title: join(item.countries?.join(", "), item.currency),
      detail: join(item.languages?.join(", "), item.timezone, item.last_days != null && t("plan.lastDays", { days: item.last_days })) };
    case "competitor": return { title: item.name, detail: item.website ?? "" };
    case "entity_type": return { title: item.label, detail: (item.attributes ?? []).map((a) => a.label || a.key).join(", ") };
    case "source": return { title: item.name, detail: join(t(`sourceType.${item.source_type}`), item.competitor, item.country, item.url) };
    case "news_query": return { title: item.query, detail: join(item.language, item.country) };
    case "keyword": return { title: item.text, detail: "" };
    case "kpi": return { title: item.label, detail: join(t(`aggregation.${item.aggregation}`), item.metric) };
    case "analysis": return { title: t(`module.${item.module}`), detail: t(`moduleHint.${item.module}`) };
    case "chart": return { title: item.title, detail: join(t(`chartType.${item.chart}`), t(`aggregation.${item.aggregation}`), item.metric, item.by?.join(", ")) };
    case "schedule": return { title: t(`frequency.${item.frequency}`),
      detail: item.frequency === "hourly" ? "" : `${String(item.hour).padStart(2, "0")}:${String(item.minute).padStart(2, "0")}` };
  }
}
