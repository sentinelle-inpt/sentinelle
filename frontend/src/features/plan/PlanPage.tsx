// The proposed plan: every line can be kept, edited or removed before it becomes configuration version 1.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LoaderCircle } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type Plan, type Project } from "../../api/client";
import { Button, Card, ErrorBox, Field, Input, Skeleton, Tag, buttonStyles } from "../../components/ui";
import { cn } from "../../lib/cn";
import { AgentSteps, RunCost } from "../agents/AgentLog";
import ItemEditor from "./ItemEditor";
import { BLANK, KINDS, metricsOf, missing, summary, type Kind, type Line } from "./items";

const CONFIDENCE = { high: "success", medium: "neutral", low: "warning" } as const;
const UNVERIFIED: Kind[] = ["competitor", "source"];

function LineRow({ line, metrics, onChange, onDrop, startOpen }: {
  line: Line; metrics: string[]; onChange: (l: Line) => void; onDrop: () => void; startOpen: boolean }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(startOpen);
  const { title, detail } = summary(line.item, t);
  const gaps = missing(line.item);
  const wrongMetric = (line.item.kind === "kpi" || line.item.kind === "chart") && !metrics.includes(line.item.metric);
  const name = title || t("plan.untitled");
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className={cn("min-w-0 flex-1", !line.kept && "text-muted-foreground line-through")}>
          <p className="font-medium">{name}{line.confidence && <span className="ms-2 inline-block"><Tag tone={CONFIDENCE[line.confidence as keyof typeof CONFIDENCE]}>{t("analysis.confidence", { level: t(`confidence.${line.confidence}`) })}</Tag></span>}</p>
          {detail && <p className="break-words text-sm text-muted-foreground"><bdi>{detail}</bdi></p>}
          {line.reason && <p className="mt-1 text-sm">{line.reason}</p>}
          {line.kept && gaps.length > 0 && <p className="mt-1 text-sm text-danger">{t("plan.fill", { fields: gaps.map((g) => t(`planField.${g}`)).join(", ") })}</p>}
          {line.kept && wrongMetric && <p className="mt-1 text-sm text-danger">{t("plan.wrongMetric")}</p>}
        </div>
        <div className="flex gap-1">
          {line.kept && <Button variant="secondary" aria-expanded={open} aria-label={`${t(open ? "common.close" : "plan.edit")}: ${name}`} onClick={() => setOpen(!open)}>{t(open ? "common.close" : "plan.edit")}</Button>}
          <Button variant="ghost" aria-label={`${t(line.kept ? "common.remove" : "plan.restore")}: ${name}`}
            onClick={() => (line.suggestionId ? onChange({ ...line, kept: !line.kept }) : onDrop())}>{t(line.kept ? "common.remove" : "plan.restore")}</Button>
        </div>
      </div>
      {open && line.kept && <div className="mt-3 rounded-lg bg-muted/50 p-4"><ItemEditor item={line.item} metrics={metrics} onChange={(item) => onChange({ ...line, item })} /></div>}
    </li>
  );
}

function Review({ plan }: { plan: Plan }) {
  const { t } = useTranslation();
  const nav = useNavigate();
  const qc = useQueryClient();
  const [name, setName] = useState(plan.name);
  const [added, setAdded] = useState(0);
  const [lines, setLines] = useState<Line[]>(() => (plan.suggestions ?? []).map((s) =>
    ({ id: s.id, suggestionId: s.id, item: s.proposed, kept: true, reason: s.reason, confidence: s.confidence })));
  const metrics = metricsOf(lines);
  const kept = lines.filter((l) => l.kept);
  const blocked = name.trim().length < 2 || kept.some((l) => missing(l.item).length > 0
    || ((l.item.kind === "kpi" || l.item.kind === "chart") && !metrics.includes(l.item.metric)));

  const accept = useMutation({
    mutationFn: () => api.post<Project>(`/api/plans/${plan.run.id}/project`, {
      name, industry: plan.industry, items: kept.map((l) => ({ suggestion_id: l.suggestionId ?? null, item: l.item })) }),
    onSuccess: async (p) => { await qc.invalidateQueries({ queryKey: ["projects"] }); nav(`/projects/${p.id}/configuration`); },
  });
  const add = (kind: Kind) => {
    const blank = BLANK[kind]!();
    const item = "metric" in blank ? { ...blank, metric: metrics[0] } : blank;
    setAdded(added + 1);
    setLines([...lines, { id: `new-${added}`, item, kept: true, reason: "" }]);
  };

  return (
    <div className="space-y-6">
      {!!plan.warnings?.length && (
        <div className="rounded-lg bg-warning-soft px-4 py-3 text-sm text-warning">
          <p className="font-medium">{t("plan.warnings")}</p>
          <ul className="mt-1 list-disc ps-5">{plan.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>
        </div>
      )}
      <Card><Field label={t("wizard.projectName")}><Input value={name} maxLength={160} onChange={(e) => setName(e.target.value)} /></Field></Card>
      {KINDS.map((kind) => {
        const own = lines.filter((l) => l.item.kind === kind);
        if (!own.length && !BLANK[kind]) return null;
        return (
          <Card key={kind} title={t(`planKind.${kind}`)} actions={BLANK[kind] && <Button variant="secondary" onClick={() => add(kind)} aria-label={`${t("plan.add")}: ${t(`planKind.${kind}`)}`}>{t("plan.add")}</Button>}>
            {UNVERIFIED.includes(kind) && own.length > 0 && <p className="mb-2 text-sm text-muted-foreground">{t("plan.unverified")}</p>}
            {kind === "schedule" && <p className="mb-2 text-sm text-muted-foreground">{t("plan.scheduleLater")}</p>}
            {own.length ? <ul className="divide-y">{own.map((l) => (
              <LineRow key={l.id} line={l} metrics={metrics} startOpen={!l.suggestionId}
                onChange={(n) => setLines(lines.map((x) => (x.id === n.id ? n : x)))}
                onDrop={() => setLines(lines.filter((x) => x.id !== l.id))} />))}</ul>
              : <p className="text-sm text-muted-foreground">{t("plan.none")}</p>}
          </Card>
        );
      })}
      <ErrorBox error={accept.error} />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="text-sm text-muted-foreground">{t("plan.kept", { kept: kept.length, total: lines.length })}</span>
        <Button disabled={blocked || accept.isPending} onClick={() => accept.mutate()}>{t("plan.create")}</Button>
      </div>
    </div>
  );
}

export default function PlanPage() {
  const { t } = useTranslation();
  const { runId = "" } = useParams();
  const { data, error } = useQuery({
    queryKey: ["plan", runId], queryFn: () => api.get<Plan>(`/api/plans/${runId}`),
    refetchInterval: (q) => (["pending", "running"].includes(q.state.data?.run.status ?? "") ? 1500 : false),
  });
  const working = data && ["pending", "running"].includes(data.run.status);
  const restart = data && <Link to="/projects/new" state={{ objective: data.objective }} className={buttonStyles({ variant: "secondary" })}>{t("plan.restart")}</Link>;
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1"><h1 className="text-2xl font-semibold">{t("plan.title")}</h1>{data && <p className="mt-1 text-muted-foreground">{data.objective}</p>}</div>
        {restart}
      </div>
      <ErrorBox error={error} />
      {!data && !error && <Skeleton className="h-64" />}
      {working && <Card><p role="status" className="flex items-center gap-2"><LoaderCircle aria-hidden className="size-4 animate-spin" />{t("plan.working")}</p></Card>}
      {data?.run.status === "failed" && <ErrorBox error={{ message: data.run.error }} />}
      {data?.run.project_id
        ? <Card><p className="mb-4">{t("plan.already")}</p><Link to={`/projects/${data.run.project_id}`} className={buttonStyles()}>{t("plan.open")}</Link></Card>
        : data?.run.status === "done" && <Review key={runId} plan={data} />}
      {data && data.run.steps.length > 0 && (
        <details className="rounded-xl border bg-card p-5"><summary className="cursor-pointer text-sm font-medium">{t("agents.title")} <RunCost run={data.run} /></summary>
          <div className="mt-3"><AgentSteps run={data.run} /></div></details>
      )}
    </div>
  );
}
