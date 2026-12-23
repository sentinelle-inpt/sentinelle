// Project creation by hand, in 5 steps (owner: M2):
// 1 General information · 2 Objectives · 3 Research configuration · 4 Data sources · 5 Review and launch
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { api, type ConfigSettings, type Execution, type Project, type SourceIn } from "../../api/client";
import { Button, Card, ErrorBox, Field, Input, Select, Textarea } from "../../components/ui";

const STEPS = [0, 1, 2, 3, 4];
const MODULES = [
  { id: "competitor_comparison", required: true },
  { id: "price_monitoring", required: false },
  { id: "swot", required: false },
  { id: "trend_detection", required: false },
] as const;

const EXAMPLE_SCHEMA = JSON.stringify({ baseSelector: "div.product", fields: [
  { name: "product_name", selector: "h2.title", type: "text" },
  { name: "price_raw", selector: "p.price", type: "text" },
  { name: "availability", selector: "p.stock", type: "text" }] }, null, 2);

const split = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);

export default function WizardPage() {
  const { t } = useTranslation();
  const nav = useNavigate();
  const qc = useQueryClient();
  const [step, setStep] = useState(0);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [info, setInfo] = useState({ name: "", description: "", industry: "" });
  const [objective, setObjective] = useState("");
  const [modules, setModules] = useState<string[]>(["competitor_comparison"]);
  const [research, setResearch] = useState({ topics: "", keywords: "", geography: "", language: "fr", currency: "MAD" });
  const [sources, setSources] = useState<SourceIn[]>([]);
  const [draft, setDraft] = useState({ name: "", url: "", source_type: "static_page", competitor: "", schema: EXAMPLE_SCHEMA, wait_for: "" });

  const config = (): ConfigSettings => ({
    objective,
    collection: { topics: split(research.topics), keywords: split(research.keywords), geography: research.geography || null,
                  language: research.language || null, time_range_days: null, news_must_match: false, timezone: "UTC", max_items_per_source: 200 },
    analysis: { modules: modules as NonNullable<ConfigSettings["analysis"]>["modules"], currency: research.currency, near_cheapest_pct: 2, max_rate_age_days: 10 },
  });

  function addSource() {
    setError(null);
    let schema: Record<string, unknown> | null = null;
    if (draft.source_type !== "rss_feed" && draft.schema.trim()) {
      try { schema = JSON.parse(draft.schema); } catch { setError({ message: t("wizard.badJson") }); return; }
    }
    if (!draft.name || !draft.url) { setError({ message: t("wizard.needNameUrl") }); return; }
    setSources([...sources, { name: draft.name, url: draft.url, source_type: draft.source_type as SourceIn["source_type"],
      competitor: draft.competitor || null, extraction_schema: schema, wait_for: draft.wait_for || null }]);
    setDraft({ ...draft, name: "", url: "", competitor: "" });
  }

  async function save(launch: boolean) {
    setBusy(true);
    setError(null);
    try {
      const project = await api.post<Project>("/api/projects", { ...info, status: "draft", config: config() });
      for (const s of sources) await api.post(`/api/projects/${project.id}/sources`, s);
      if (launch) await api.post<Execution>(`/api/projects/${project.id}/executions`);
      await qc.invalidateQueries({ queryKey: ["projects"] });
      nav(`/projects/${project.id}${launch ? "/executions" : ""}`);
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }

  const canNext = step !== 0 || info.name.trim().length >= 2;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <h1 className="text-2xl font-semibold">{t("projects.new")}</h1>
      <ol className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-5">
        {STEPS.map((s, i) => (
          <li key={s} aria-current={i === step ? "step" : undefined} className={`rounded-lg border px-2 py-2 ${i === step ? "border-primary bg-accent font-medium text-accent-foreground" : i < step ? "border-success/30 bg-success-soft text-success" : "border-border bg-card text-muted-foreground"}`}>
            {i + 1}. {t(`wizard.step${s}`)}
          </li>
        ))}
      </ol>

      <Card title={t(`wizard.step${step}`)}>
        <div className="space-y-4">
          {step === 0 && <>
            <Field label={t("wizard.projectName")}><Input value={info.name} onChange={(e) => setInfo({ ...info, name: e.target.value })} placeholder={t("wizard.namePlaceholder")} /></Field>
            <Field label={t("wizard.description")}><Textarea className="font-sans" rows={3} value={info.description} onChange={(e) => setInfo({ ...info, description: e.target.value })} /></Field>
            <Field label={t("wizard.industry")}><Input value={info.industry} onChange={(e) => setInfo({ ...info, industry: e.target.value })} /></Field>
          </>}
          {step === 1 && <>
            <Field label={t("wizard.objective")} hint={t("wizard.objectiveHint")}>
              <Textarea className="font-sans" rows={3} value={objective} onChange={(e) => setObjective(e.target.value)} placeholder={t("wizard.objectivePlaceholder")} />
            </Field>
            <div className="space-y-2">
              <p className="text-sm font-medium text-foreground">{t("wizard.modules")}</p>
              {MODULES.map((m) => (
                <label key={m.id} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" disabled={m.required} checked={modules.includes(m.id)}
                    onChange={(e) => setModules(e.target.checked ? [...modules, m.id] : modules.filter((x) => x !== m.id))} />
                  <span>{t(`module.${m.id}`)}<span className="block text-xs text-muted-foreground">{t(`moduleHint.${m.id}`)}</span></span>{m.required && <span className="text-xs text-muted-foreground">{t("wizard.always")}</span>}
                </label>
              ))}
            </div>
          </>}
          {step === 2 && <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("wizard.topics")} hint={t("wizard.comma")}><Input value={research.topics} onChange={(e) => setResearch({ ...research, topics: e.target.value })} /></Field>
            <Field label={t("config.keywords")} hint={t("wizard.comma")}><Input value={research.keywords} onChange={(e) => setResearch({ ...research, keywords: e.target.value })} /></Field>
            <Field label={t("wizard.geography")}><Input value={research.geography} onChange={(e) => setResearch({ ...research, geography: e.target.value })} placeholder={t("wizard.geographyPlaceholder")} /></Field>
            <Field label={t("nav.language")}><Select value={research.language} onChange={(e) => setResearch({ ...research, language: e.target.value })}><option value="fr">Français</option><option value="en">English</option><option value="ar">العربية</option></Select></Field>
            <Field label={t("wizard.currency")}><Input value={research.currency} onChange={(e) => setResearch({ ...research, currency: e.target.value })} /></Field>
          </div>}
          {step === 3 && <>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label={t("common.name")}><Input value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} /></Field>
              <Field label={t("common.competitor")}><Input value={draft.competitor} onChange={(e) => setDraft({ ...draft, competitor: e.target.value })} /></Field>
              <Field label={t("wizard.url")} hint={t("wizard.urlHint")}><Input value={draft.url} onChange={(e) => setDraft({ ...draft, url: e.target.value })} placeholder="https://…" /></Field>
              <Field label={t("common.type")}><Select value={draft.source_type} onChange={(e) => setDraft({ ...draft, source_type: e.target.value })}>
                <option value="static_page">{t("sourceType.static_page")}</option><option value="dynamic_page">{t("sourceType.dynamic_page")}</option>
                <option value="api">{t("sourceType.api")}</option><option value="rss_feed">{t("sourceType.rss_feed")}</option></Select></Field>
            </div>
            {draft.source_type === "dynamic_page" && <Field label={t("wizard.waitFor")} hint={t("wizard.waitHint")}><Input value={draft.wait_for} onChange={(e) => setDraft({ ...draft, wait_for: e.target.value })} /></Field>}
            {draft.source_type !== "rss_feed" && <Field label={t("wizard.schema")} hint={t("wizard.schemaHint")}>
              <Textarea dir="ltr" rows={7} value={draft.schema} onChange={(e) => setDraft({ ...draft, schema: e.target.value })} /></Field>}
            <Button variant="secondary" onClick={addSource}>{t("wizard.addSource")}</Button>
            <ul className="divide-y divide-border rounded-lg border border-border">
              {sources.length === 0 && <li className="p-3 text-sm text-muted-foreground">{t("wizard.noSource")}</li>}
              {sources.map((s, i) => (
                <li key={i} className="flex items-center justify-between p-3 text-sm">
                  <span><b>{s.name}</b> <span className="text-muted-foreground">{t(`sourceType.${s.source_type}`)} · <bdi>{s.url}</bdi></span></span>
                  <Button variant="ghost" onClick={() => setSources(sources.filter((_, j) => j !== i))}>{t("common.remove")}</Button>
                </li>
              ))}
            </ul>
          </>}
          {step === 4 && <dl className="grid grid-cols-3 gap-x-4 gap-y-2 text-sm">
            <dt className="text-muted-foreground">{t("common.name")}</dt><dd className="col-span-2">{info.name}</dd>
            <dt className="text-muted-foreground">{t("config.objective")}</dt><dd className="col-span-2">{objective || <span className="text-warning">{t("wizard.missing")}</span>}</dd>
            <dt className="text-muted-foreground">{t("config.analyses")}</dt><dd className="col-span-2">{modules.map((m) => t(`module.${m}`)).join(", ")}</dd>
            <dt className="text-muted-foreground">{t("config.scope")}</dt><dd className="col-span-2">{[research.geography, research.language, research.currency].filter(Boolean).join(" · ")}</dd>
            <dt className="text-muted-foreground">{t("config.sources")}</dt><dd className="col-span-2">{t("wizard.sourceCount", { count: sources.length })}</dd>
          </dl>}
          <ErrorBox error={error} />
        </div>
      </Card>

      <div className="flex justify-between">
        <Button variant="secondary" disabled={step === 0} onClick={() => setStep(step - 1)}>{t("common.back")}</Button>
        <div className="flex gap-2">
          {step === 4 ? <>
            <Button variant="secondary" disabled={busy} onClick={() => save(false)}>{t("wizard.draft")}</Button>
            <Button disabled={busy} onClick={() => save(true)}>{t("wizard.launch")}</Button>
          </> : <Button disabled={!canNext} onClick={() => setStep(step + 1)}>{t("common.next")}</Button>}
        </div>
      </div>
    </div>
  );
}
