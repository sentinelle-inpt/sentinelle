// Edits one widget. Every choice comes from the project's own measures.
import { useTranslation } from "react-i18next";
import type { SemanticQuery, Vocabulary, Widget } from "../../api/client";
import { Field, Input, Select, Textarea } from "../../components/ui";

const TYPES = ["kpi", "line", "bar", "heatmap", "table", "text"] as const;
const AGGREGATIONS = ["avg", "min", "max", "median", "count", "latest"] as const;
const DIMENSIONS = ["competitor", "entity", "variant", "country", "day", "week", "month"] as const;
type By = NonNullable<SemanticQuery["by"]>;

export default function WidgetForm({ widget, vocabulary, onChange }: { widget: Widget; vocabulary: Vocabulary; onChange: (w: Widget) => void }) {
  const { t } = useTranslation();
  const q: SemanticQuery = widget.query ?? { metric: vocabulary.metrics[0].key, aggregation: "avg", by: [], filters: [], range: {} };
  const set = (p: Partial<SemanticQuery>) => onChange({ ...widget, query: { ...q, ...p } });
  const by = q.by ?? [];
  function setType(type: Widget["type"]) {
    const next: By = type === "kpi" ? [] : type === "line" ? ["day", "competitor"] : type === "heatmap" ? ["entity", "competitor"] : by.length ? by : ["competitor"];
    onChange({ ...widget, type, text: type === "text" ? widget.text || widget.title : "", query: type === "text" ? null : { ...q, by: next } });
  }
  return (
    <div className="mb-4 grid gap-3 rounded-lg bg-muted/50 p-3 sm:grid-cols-2">
      <Field label={t("dash.title")}><Input value={widget.title} maxLength={160} onChange={(e) => onChange({ ...widget, title: e.target.value })} /></Field>
      <Field label={t("dash.type")}><Select value={widget.type} onChange={(e) => setType(e.target.value as Widget["type"])}>{TYPES.map((x) => <option key={x} value={x}>{t(`chartType.${x}`)}</option>)}</Select></Field>
      {widget.type === "text" ? (
        <div className="sm:col-span-2"><Field label={t("dash.text")}><Textarea rows={4} value={widget.text ?? ""} onChange={(e) => onChange({ ...widget, text: e.target.value })} /></Field></div>
      ) : <>
        <Field label={t("dash.metric")}><Select value={q.metric} onChange={(e) => set({ metric: e.target.value })}>{vocabulary.metrics.map((m) => <option key={m.key} value={m.key}>{m.key === "availability" ? t("dash.availability") : m.label}</option>)}</Select></Field>
        <Field label={t("dash.calculation")}><Select value={q.aggregation} onChange={(e) => set({ aggregation: e.target.value as SemanticQuery["aggregation"] })}>{AGGREGATIONS.map((a) => <option key={a} value={a}>{t(`aggregation.${a}`)}</option>)}</Select></Field>
        {widget.type !== "kpi" && [0, 1].map((i) => (
          <Field key={i} label={t(i ? "dash.then" : "dash.by")}>
            <Select value={by[i] ?? ""} onChange={(e) => { const n = [by[0], by[1]]; n[i] = e.target.value as By[number]; set({ by: n.filter(Boolean) }); }}>
              <option value="">{t("dash.nothing")}</option>{DIMENSIONS.map((d) => <option key={d} value={d} disabled={by[1 - i] === d}>{t(`col.${d}`)}</option>)}
            </Select>
          </Field>
        ))}
        <Field label={t("dash.lastDays")}><Input type="number" min={1} max={3650} value={q.range?.last_days ?? ""} onChange={(e) => set({ range: { last_days: e.target.value ? Number(e.target.value) : null } })} /></Field>
      </>}
      <label className="flex items-center gap-2 self-end pb-2 text-sm"><input type="checkbox" className="size-4 accent-primary" checked={!!widget.wide} onChange={(e) => onChange({ ...widget, wide: e.target.checked })} />{t("dash.wide")}</label>
    </div>
  );
}
