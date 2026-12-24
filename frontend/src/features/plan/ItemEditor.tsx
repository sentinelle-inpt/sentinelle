// Edits one line of a plan. Simple kinds are described in items.ts; the entity type has its own table.
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button, Field, Input, Select } from "../../components/ui";
import { ATTRIBUTE_TYPES, FIELDS, type FieldSpec, type Item, type Of } from "./items";

type Values = Record<string, unknown>;
const split = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);

function ListInput({ value, upper, onChange }: { value: string[]; upper?: boolean; onChange: (v: string[]) => void }) {
  const [text, setText] = useState(value.join(", "));          // keeps the comma being typed
  return <Input value={text} onChange={(e) => {
    const v = upper ? e.target.value.toUpperCase() : e.target.value;
    setText(v);
    onChange(split(v));
  }} />;
}

function Control({ spec, value, metrics, onChange }: { spec: FieldSpec; value: unknown; metrics: string[]; onChange: (v: unknown) => void }) {
  const { t } = useTranslation();
  if (spec.type === "list") return <ListInput value={(value as string[] | undefined) ?? []} upper={spec.upper} onChange={onChange} />;
  if (spec.type === "number") {
    return <Input type="number" min={spec.min} max={spec.max} value={value == null ? "" : String(value)}
      onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))} />;
  }
  if (spec.type === "text") {
    return <Input value={(value as string | null) ?? ""} onChange={(e) => {
      const v = spec.upper ? e.target.value.toUpperCase() : e.target.value;
      onChange(v || (spec.required ? "" : null));
    }} />;
  }
  const options = spec.type === "metric" ? [...new Set([...metrics, String(value)])] : spec.options!;
  return (
    <Select value={String(value)} onChange={(e) => onChange(e.target.value)}>
      {options.map((o) => <option key={o} value={o}>{spec.labels ? t(`${spec.labels}.${o}`) : o}</option>)}
    </Select>
  );
}

function EntityEditor({ item, onChange }: { item: Of<"entity_type">; onChange: (i: Item) => void }) {
  const { t } = useTranslation();
  const attributes = item.attributes ?? [];
  const change = (i: number, values: Partial<(typeof attributes)[number]>) =>
    onChange({ ...item, attributes: attributes.map((a, j) => (j === i ? { ...a, ...values } : a)) });
  const remove = (key: string) => onChange({ ...item, attributes: attributes.filter((a) => a.key !== key),
    variant_on: item.variant_on?.filter((v) => v !== key) });
  const add = () => {
    let n = attributes.length + 1;
    while (attributes.some((a) => a.key === `attribute_${n}`)) n++;
    onChange({ ...item, attributes: [...attributes, { key: `attribute_${n}`, label: "", type: "string", metric: false, required: false }] });
  };
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={t("planField.label")}><Input value={item.label} onChange={(e) => onChange({ ...item, label: e.target.value })} /></Field>
        <Field label={t("planField.ignore_words")} hint={t("wizard.comma")}><ListInput value={item.ignore_words ?? []} onChange={(v) => onChange({ ...item, ignore_words: v })} /></Field>
      </div>
      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">{t("planField.attributes")}</legend>
        {attributes.map((a, i) => (
          <div key={a.key} className="flex flex-wrap items-center gap-2">
            <Input className="min-w-40 flex-1" aria-label={t("planField.label")} value={a.label} onChange={(e) => change(i, { label: e.target.value })} />
            <Select className="w-36" aria-label={t("common.type")} value={a.type} onChange={(e) => change(i, { type: e.target.value as typeof a.type })}>
              {[...new Set([...ATTRIBUTE_TYPES, a.type])].map((x) => <option key={x} value={x}>{t(`attributeType.${x}`)}</option>)}
            </Select>
            <label className="flex items-center gap-1.5 text-sm"><input type="checkbox" checked={a.metric} onChange={(e) => change(i, { metric: e.target.checked })} />{t("plan.metric")}</label>
            <label className="flex items-center gap-1.5 text-sm"><input type="checkbox" disabled={a.key === item.name_from} checked={item.variant_on?.includes(a.key) ?? false}
              onChange={(e) => onChange({ ...item, variant_on: e.target.checked ? [...(item.variant_on ?? []), a.key] : item.variant_on?.filter((v) => v !== a.key) })} />{t("plan.variant")}</label>
            {a.key === item.name_from ? <span className="px-4 text-xs text-muted-foreground">{t("plan.namesEntity")}</span>
              : <Button variant="ghost" onClick={() => remove(a.key)} aria-label={`${t("common.remove")}: ${a.label || a.key}`}>{t("common.remove")}</Button>}
          </div>
        ))}
        <p className="text-xs text-muted-foreground">{t("plan.variantHint")}</p>
        <Button variant="secondary" onClick={add}>{t("plan.addAttribute")}</Button>
      </fieldset>
    </div>
  );
}

export default function ItemEditor({ item, metrics, onChange }: { item: Item; metrics: string[]; onChange: (i: Item) => void }) {
  const { t } = useTranslation();
  if (item.kind === "entity_type") return <EntityEditor item={item} onChange={onChange} />;
  const values = item as unknown as Values;
  const hint = (f: FieldSpec) => (f.name === "by" ? t("plan.byHint") : f.type === "list" ? t("wizard.comma") : undefined);
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {FIELDS[item.kind].map((f) => (
        <Field key={f.name} label={t(`planField.${f.name}`)} hint={hint(f)}>
          <Control spec={f} value={values[f.name]} metrics={metrics} onChange={(v) => onChange({ ...values, [f.name]: v } as unknown as Item)} />
        </Field>
      ))}
    </div>
  );
}
