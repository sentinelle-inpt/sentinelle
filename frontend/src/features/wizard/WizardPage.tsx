// 5-step project creation wizard (owner: M2):
// 1 General information · 2 Objectives · 3 Research configuration · 4 Data sources · 5 Review and launch
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { api, type ConfigSettings, type Execution, type Project, type SourceIn } from "../../api/client";
import { Button, Card, ErrorBox, Field, Input, Select, Textarea } from "../../components/ui";

const STEPS = ["General information", "Objectives", "Research configuration", "Data sources", "Review and launch"];
const MODULES = [
  { id: "competitor_comparison", label: "Competitor comparison", required: true },
  { id: "price_monitoring", label: "Price monitoring (changes since the previous execution)", required: false },
  { id: "swot", label: "SWOT per competitor (derived from prices, catalogue, stock, news)", required: false },
  { id: "trend_detection", label: "News trends (share of voice, rising topics; needs an RSS source)", required: false },
] as const;

const EXAMPLE_SCHEMA = JSON.stringify({ baseSelector: "div.product", fields: [
  { name: "product_name", selector: "h2.title", type: "text" },
  { name: "price_raw", selector: "p.price", type: "text" },
  { name: "availability", selector: "p.stock", type: "text" }] }, null, 2);

const split = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);

export default function WizardPage() {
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
                  language: research.language || null, time_range_days: null, max_items_per_source: 200 },
    analysis: { modules: modules as NonNullable<ConfigSettings["analysis"]>["modules"], currency: research.currency },
  });

  function addSource() {
    setError(null);
    let schema: Record<string, unknown> | null = null;
    if (draft.source_type !== "rss_feed" && draft.schema.trim()) {
      try { schema = JSON.parse(draft.schema); } catch { setError({ message: "The extraction schema is not valid JSON." }); return; }
    }
    if (!draft.name || !draft.url) { setError({ message: "A source needs a name and a URL." }); return; }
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
      <h1 className="text-2xl font-semibold">New project</h1>
      <ol className="grid grid-cols-5 gap-2 text-xs">
        {STEPS.map((s, i) => (
          <li key={s} className={`rounded-lg border px-2 py-2 ${i === step ? "border-indigo-500 bg-indigo-50 font-medium text-indigo-800" : i < step ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-slate-200 bg-white text-slate-500"}`}>
            {i + 1}. {s}
          </li>
        ))}
      </ol>

      <Card title={STEPS[step]}>
        <div className="space-y-4">
          {step === 0 && <>
            <Field label="Project name"><Input value={info.name} onChange={(e) => setInfo({ ...info, name: e.target.value })} placeholder="Smartphones Morocco – competitor watch" /></Field>
            <Field label="Description"><Textarea className="font-sans" rows={3} value={info.description} onChange={(e) => setInfo({ ...info, description: e.target.value })} /></Field>
            <Field label="Industry or market (optional)"><Input value={info.industry} onChange={(e) => setInfo({ ...info, industry: e.target.value })} /></Field>
          </>}
          {step === 1 && <>
            <Field label="Analytical objective" hint="What decision should this project help with?">
              <Textarea className="font-sans" rows={3} value={objective} onChange={(e) => setObjective(e.target.value)} placeholder="Compare smartphone prices and availability across online retailers" />
            </Field>
            <div className="space-y-2">
              <p className="text-sm font-medium text-slate-700">Analyses to run</p>
              {MODULES.map((m) => (
                <label key={m.id} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" disabled={m.required} checked={modules.includes(m.id)}
                    onChange={(e) => setModules(e.target.checked ? [...modules, m.id] : modules.filter((x) => x !== m.id))} />
                  {m.label}{m.required && <span className="text-xs text-slate-400">(always on)</span>}
                </label>
              ))}
            </div>
          </>}
          {step === 2 && <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Topics" hint="Comma separated"><Input value={research.topics} onChange={(e) => setResearch({ ...research, topics: e.target.value })} /></Field>
            <Field label="Keywords" hint="Comma separated"><Input value={research.keywords} onChange={(e) => setResearch({ ...research, keywords: e.target.value })} /></Field>
            <Field label="Geographic scope"><Input value={research.geography} onChange={(e) => setResearch({ ...research, geography: e.target.value })} placeholder="Morocco" /></Field>
            <Field label="Language"><Select value={research.language} onChange={(e) => setResearch({ ...research, language: e.target.value })}><option value="fr">French</option><option value="en">English</option><option value="ar">Arabic</option></Select></Field>
            <Field label="Currency of prices"><Input value={research.currency} onChange={(e) => setResearch({ ...research, currency: e.target.value })} /></Field>
          </div>}
          {step === 3 && <>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Name"><Input value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} /></Field>
              <Field label="Competitor"><Input value={draft.competitor} onChange={(e) => setDraft({ ...draft, competitor: e.target.value })} /></Field>
              <Field label="URL" hint="Public pages only. Private or internal addresses are refused."><Input value={draft.url} onChange={(e) => setDraft({ ...draft, url: e.target.value })} placeholder="https://…" /></Field>
              <Field label="Type"><Select value={draft.source_type} onChange={(e) => setDraft({ ...draft, source_type: e.target.value })}>
                <option value="static_page">Static page</option><option value="dynamic_page">JavaScript page</option>
                <option value="api">JSON API</option><option value="rss_feed">RSS feed</option></Select></Field>
            </div>
            {draft.source_type === "dynamic_page" && <Field label="Wait for" hint='e.g. css:div.offer'><Input value={draft.wait_for} onChange={(e) => setDraft({ ...draft, wait_for: e.target.value })} /></Field>}
            {draft.source_type !== "rss_feed" && <Field label="Extraction schema (JSON)" hint="Where each item sits on the page (baseSelector) and where each field sits inside it.">
              <Textarea rows={7} value={draft.schema} onChange={(e) => setDraft({ ...draft, schema: e.target.value })} /></Field>}
            <Button variant="secondary" onClick={addSource}>Add source</Button>
            <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
              {sources.length === 0 && <li className="p-3 text-sm text-slate-500">No source yet.</li>}
              {sources.map((s, i) => (
                <li key={i} className="flex items-center justify-between p-3 text-sm">
                  <span><b>{s.name}</b> <span className="text-slate-500">{s.source_type} · {s.url}</span></span>
                  <Button variant="ghost" onClick={() => setSources(sources.filter((_, j) => j !== i))}>Remove</Button>
                </li>
              ))}
            </ul>
          </>}
          {step === 4 && <dl className="grid grid-cols-3 gap-x-4 gap-y-2 text-sm">
            <dt className="text-slate-500">Name</dt><dd className="col-span-2">{info.name}</dd>
            <dt className="text-slate-500">Objective</dt><dd className="col-span-2">{objective || <span className="text-amber-700">missing: required before launching</span>}</dd>
            <dt className="text-slate-500">Analyses</dt><dd className="col-span-2">{modules.join(", ")}</dd>
            <dt className="text-slate-500">Scope</dt><dd className="col-span-2">{[research.geography, research.language, research.currency].filter(Boolean).join(" · ")}</dd>
            <dt className="text-slate-500">Sources</dt><dd className="col-span-2">{sources.length} source(s)</dd>
          </dl>}
          <ErrorBox error={error} />
        </div>
      </Card>

      <div className="flex justify-between">
        <Button variant="secondary" disabled={step === 0} onClick={() => setStep(step - 1)}>Back</Button>
        <div className="flex gap-2">
          {step === 4 ? <>
            <Button variant="secondary" disabled={busy} onClick={() => save(false)}>Save as draft</Button>
            <Button disabled={busy} onClick={() => save(true)}>Save and launch</Button>
          </> : <Button disabled={!canNext} onClick={() => setStep(step + 1)}>Next</Button>}
        </div>
      </div>
    </div>
  );
}
