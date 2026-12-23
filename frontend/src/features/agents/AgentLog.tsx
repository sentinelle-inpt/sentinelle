// What an agent did, step by step, and what it cost.
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, type AgentRun, type AgentRunDetail } from "../../api/client";
import { Badge, Card, ErrorBox, Skeleton, fmtDate, fmtNum, fmtUsd } from "../../components/ui";

export function RunCost({ run }: { run: AgentRun }) {
  const { t } = useTranslation();
  return <span className="text-xs text-muted-foreground">{t("agents.cost", { tokens: fmtNum(run.input_tokens + run.output_tokens), cost: fmtUsd(run.cost_usd) })}</span>;
}

export function AgentSteps({ run }: { run: AgentRunDetail }) {
  const { t } = useTranslation();
  return (
    <ol className="space-y-2 text-sm">
      {run.steps.map((s) => {
        const model = s.detail.model as string | undefined, error = s.detail.error as string | undefined;
        return (
          <li key={s.position} className="flex flex-wrap items-baseline gap-x-3">
            <span className="w-20 shrink-0 text-xs text-muted-foreground">{t(`stepKind.${s.kind}`, { defaultValue: s.kind })}</span>
            <span>{t(`agentStep.${s.name}`, { defaultValue: s.name })}</span>
            {model && <span className="text-xs text-muted-foreground"><bdi>{model}</bdi> · {fmtNum((s.detail.ms as number) / 1000)} s</span>}
            {error && <span className="text-danger">{error}</span>}
          </li>
        );
      })}
    </ol>
  );
}

function Run({ run }: { run: AgentRun }) {
  const { t } = useTranslation();
  const detail = useQuery({ queryKey: ["agent-run", run.id], queryFn: () => api.get<AgentRunDetail>(`/api/agent-runs/${run.id}`) });
  return (
    <details className="rounded-lg border p-3">
      <summary className="cursor-pointer text-sm">
        <span className="me-3 font-medium">{t(`agent.${run.agent}`, { defaultValue: run.agent })}</span>
        <Badge value={run.status} /> <span className="mx-2 text-xs text-muted-foreground">{fmtDate(run.created_at)}</span><RunCost run={run} />
      </summary>
      <div className="mt-3">{detail.data ? <AgentSteps run={detail.data} /> : <Skeleton className="h-12" />}<ErrorBox error={detail.error} /></div>
    </details>
  );
}

/** AI work done for a project. Nothing is shown when there was none. */
export default function AgentLog({ projectId, className }: { projectId: string; className?: string }) {
  const { t } = useTranslation();
  const runs = useQuery({ queryKey: ["agent-runs", projectId], queryFn: () => api.get<AgentRun[]>(`/api/agent-runs?project_id=${projectId}`) });
  if (!runs.data?.length) return null;
  return <Card title={t("agents.title")} className={className}><div className="space-y-2">{runs.data.map((r) => <Run key={r.id} run={r} />)}</div></Card>;
}
