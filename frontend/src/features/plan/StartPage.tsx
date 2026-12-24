// New project: describe an objective (AI), start from a template, or set everything by hand.
import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api, type AgentRun, type LlmStatus, type Project, type Template } from "../../api/client";
import { Button, Card, ErrorBox, Field, Skeleton, Tag, Textarea, buttonStyles, fmtUsd } from "../../components/ui";
import { currentLanguage } from "../../i18n";

const MIN = 10;

export default function StartPage() {
  const { t } = useTranslation();
  const nav = useNavigate();
  const qc = useQueryClient();
  const lang = currentLanguage().code;
  const [objective, setObjective] = useState((useLocation().state as { objective?: string } | null)?.objective ?? "");
  const ai = useQuery({ queryKey: ["llm-status"], queryFn: () => api.get<LlmStatus>("/api/llm/status") });
  const templates = useQuery({ queryKey: ["templates"], staleTime: Infinity, queryFn: () => api.get<Template[]>("/api/templates") });

  const plan = useMutation({
    mutationFn: () => api.post<AgentRun>("/api/plans", { objective, language: lang }),
    onSuccess: (run) => nav(`/projects/new/plan/${run.id}`),
  });
  const fromTemplate = useMutation({
    mutationFn: async (x: Template) => {
      const project = await api.post<Project>("/api/projects", {
        name: x.name[lang] ?? x.name.en, description: x.description[lang] ?? x.description.en, industry: x.industry, config: x.config });
      for (const s of x.sources ?? []) await api.post(`/api/projects/${project.id}/sources`, s);
      return project;
    },
    onSuccess: async (p) => { await qc.invalidateQueries({ queryKey: ["projects"] }); nav(`/projects/${p.id}/configuration`); },
  });
  const submit = (e: FormEvent) => { e.preventDefault(); plan.mutate(); };
  const off = ai.data?.enabled === false;

  return (
    <div className="mx-auto max-w-5xl space-y-8">
      <h1 className="text-2xl font-semibold">{t("projects.new")}</h1>
      <Card title={t("start.describe")}>
        <form className="space-y-4" onSubmit={submit}>
          {off && <p role="status" className="rounded-lg bg-info-soft px-4 py-3 text-sm text-info">{t("start.aiOff")}</p>}
          <Field label={t("wizard.objective")} hint={t("start.objectiveHint")}>
            <Textarea className="font-sans" rows={4} maxLength={4000} disabled={off} value={objective} onChange={(e) => setObjective(e.target.value)} placeholder={t("start.placeholder")} />
          </Field>
          <ErrorBox error={plan.error ?? ai.error} />
          <div className="flex flex-wrap items-center gap-4">
            <Button type="submit" disabled={!ai.data?.enabled || plan.isPending || objective.trim().length < MIN}>{t("start.propose")}</Button>
            {ai.data?.enabled && <span className="text-xs text-muted-foreground">{t("start.budget", { spent: fmtUsd(ai.data.spent_usd), budget: fmtUsd(ai.data.budget_usd) })}</span>}
          </div>
        </form>
      </Card>

      <section aria-labelledby="templates" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="templates" className="text-lg font-semibold">{t("start.templates")}</h2>
          <Link to="/projects/new/manual" className={buttonStyles({ variant: "secondary" })}>{t("start.manual")}</Link>
        </div>
        <ErrorBox error={templates.error ?? fromTemplate.error} />
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {templates.isPending && [0, 1, 2].map((i) => <li key={i}><Skeleton className="h-44" /></li>)}
          {templates.data?.map((x) => (
            <li key={x.key} className="flex flex-col rounded-xl border bg-card p-5 shadow-xs">
              <h3 className="font-semibold">{x.name[lang] ?? x.name.en}</h3>
              <p className="mt-1 flex-1 text-sm text-muted-foreground">{x.description[lang] ?? x.description.en}</p>
              <div className="mt-3">{x.demo ? <Tag tone="info">{t("start.demo")}</Tag> : !x.sources?.length && <Tag>{t("start.noSources")}</Tag>}</div>
              <Button className="mt-4" variant="secondary" disabled={fromTemplate.isPending} onClick={() => fromTemplate.mutate(x)}
                aria-label={`${t("start.use")}: ${x.name[lang] ?? x.name.en}`}>{t("start.use")}</Button>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
