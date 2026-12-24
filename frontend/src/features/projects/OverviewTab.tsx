// Overview: key figures, records by competitor and points to check in one run (owner: M2).
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { api, type Overview, type Page, type ProcessedRecord } from "../../api/client";
import { Badge, Card, Empty, ErrorBox, Stat, fmtDate, fmtNum } from "../../components/ui";
import ExecutionPicker from "../executions/ExecutionPicker";
import { pickExecution, useExecution, useExecutions } from "../executions/useExecutions";
import type { TabProps } from "./ProjectPage";

const SHOWN = 200;

export function countByCompetitor(records: Pick<ProcessedRecord, "competitor">[]): [string | null, number][] {
  const counts = new Map<string | null, number>();
  for (const { competitor } of records) counts.set(competitor || null, (counts.get(competitor || null) ?? 0) + 1);
  return [...counts].sort((a, b) => b[1] - a[1]);
}

export default function OverviewTab({ overview, projectId, executionId, setExecutionId }: TabProps & { overview?: Overview }) {
  const { t } = useTranslation();
  const list = useExecutions(projectId);
  const run = pickExecution(list.data, executionId);
  const active = run?.status === "pending" || run?.status === "running";
  const detail = useExecution(run?.id);
  const records = useQuery({
    queryKey: ["overview-records", run?.id, run?.status], enabled: !!run && !active,
    queryFn: () => api.get<Page<ProcessedRecord>>(`/api/executions/${run!.id}/processed?limit=${SHOWN}`),
  });
  if (!overview) return null;
  const last = overview.latest_execution;
  const groups = countByCompetitor(records.data?.items ?? []);
  const warnings = [...((detail.data?.quality?.warnings as string[] | undefined) ?? []), ...(detail.data?.error ? [detail.data.error] : [])];
  const link = "text-sm text-primary hover:underline";
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label={t("overview.sources")} value={overview.sources} />
        <Stat label={t("overview.executions")} value={overview.executions} />
        <Stat label={t("overview.configuration")} value={overview.config_version ? `v${overview.config_version}` : "—"} sub={t("overview.versioned")} />
        <Stat label={t("overview.latest")} value={last ? <Badge value={last.status} /> : "—"} sub={last ? fmtDate(last.created_at) : t("overview.neverRun")} />
      </div>
      <ErrorBox error={list.error ?? detail.error ?? records.error} />
      {run && <>
        <ExecutionPicker list={list.data!} value={run.id} onChange={setExecutionId} />
        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2" title={t("overview.byCompetitor")}
            actions={<Link className={link} to={`/projects/${projectId}/data`}>{t("overview.toData")}</Link>}>
            {groups.length ? (
              <ul className="space-y-4">
                {groups.map(([name, n]) => (
                  <li key={name ?? ""} className="grid grid-cols-[minmax(0,1fr)_minmax(0,3fr)_3rem] items-center gap-3 text-sm">
                    <bdi className="truncate">{name ?? t("overview.unassigned")}</bdi>
                    <span aria-hidden className="h-3 overflow-hidden rounded-sm bg-muted"><span className="block h-full bg-primary" style={{ width: `${(n / groups[0][1]) * 100}%` }} /></span>
                    <span className="text-end font-medium tabular-nums">{fmtNum(n)}</span>
                  </li>
                ))}
              </ul>
            ) : <Empty>{active ? t("overview.collecting") : records.isLoading ? t("common.loading") : t("overview.noRecords")}</Empty>}
            {!!records.data && records.data.total > SHOWN && <p className="mt-4 text-xs text-muted-foreground">{t("overview.firstOnly", { shown: SHOWN, total: records.data.total })}</p>}
          </Card>
          <Card title={t("overview.toCheck")}>
            {warnings.length
              ? <ul className="space-y-2">{warnings.map((w) => <li key={w} dir="auto" className="rounded-lg bg-warning-soft px-3 py-2 text-sm text-warning">{w}</li>)}</ul>
              : <p className="text-sm text-muted-foreground">{active || detail.isLoading ? t("common.loading") : t("overview.nothingToCheck")}</p>}
          </Card>
        </div>
      </>}
      <Card title={t("overview.about")}>
        <p dir="auto" className="text-sm text-foreground">{overview.project.description || t("projects.noDescription")}</p>
        {overview.project.industry && <p className="mt-2 text-sm text-muted-foreground">{t("overview.market", { name: overview.project.industry })}</p>}
        <div className="mt-4 flex gap-3">
          <Link className={link} to={`/projects/${projectId}/executions`}>{t("overview.toRuns")}</Link>
          {last && <Link className={link} to={`/projects/${projectId}/analysis`}>{t("overview.toAnalysis")}</Link>}
        </div>
      </Card>
    </div>
  );
}
