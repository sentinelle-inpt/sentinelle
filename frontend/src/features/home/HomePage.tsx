// Home: what happened since the last visit, across projects.
import { useQueries, useQuery } from "@tanstack/react-query";
import { FolderKanban, Plus } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api, type AnalysisResult, type Overview, type Project, type User } from "../../api/client";
import { Badge, buttonStyles, Card, Empty, ErrorBox, Skeleton, Stat, fmtDate } from "../../components/ui";

type Finding = { title: string; detail: string; confidence: string; evidence: unknown[] };
const SHOWN = 6;

export default function HomePage() {
  const { t } = useTranslation();
  const me = useQuery({ queryKey: ["me"], queryFn: () => api.get<User>("/api/auth/me"), staleTime: Infinity });
  const projects = useQuery({ queryKey: ["projects"], queryFn: () => api.get<Project[]>("/api/projects") });
  const recent = projects.data?.slice(0, SHOWN) ?? [];
  const overviews = useQueries({ queries: recent.map((p) => ({
    queryKey: ["overview", p.id], queryFn: () => api.get<Overview>(`/api/projects/${p.id}/overview`) })) });
  const rows = overviews.flatMap((q) => (q.data ? [q.data] : []));
  const last = rows.filter((r) => r.latest_execution?.finished_at && r.latest_execution.status !== "failed")
    .sort((a, b) => b.latest_execution!.finished_at!.localeCompare(a.latest_execution!.finished_at!))[0];
  const results = useQuery({ queryKey: ["results", last?.latest_execution?.id], enabled: !!last,
    queryFn: () => api.get<AnalysisResult[]>(`/api/executions/${last!.latest_execution!.id}/results`) });
  const briefing = results.data?.filter((r) => r.analysis_type === "briefing") ?? [];      // it already chose the best ones
  const findings = (briefing.length ? briefing : results.data ?? []).flatMap((r) => (r.payload as { findings: Finding[] }).findings).slice(0, 5);

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">{me.data?.full_name ? t("home.greeting", { name: me.data.full_name }) : t("home.title")}</h1>
          <p className="mt-1 text-sm text-muted-foreground">{t("home.subtitle")}</p>
        </div>
        <Link to="/projects/new" className={buttonStyles()}><Plus />{t("projects.new")}</Link>
      </div>
      <ErrorBox error={projects.error} />
      {projects.isLoading && <div className="grid gap-4 sm:grid-cols-3"><Skeleton className="h-24" /><Skeleton className="h-24" /><Skeleton className="h-24" /></div>}
      {projects.data?.length === 0 && (
        <Empty>
          <FolderKanban aria-hidden className="mx-auto mb-3 size-8" />
          <p className="mb-4 text-base font-medium text-foreground">{t("home.emptyTitle")}</p>
          <p className="mb-5">{t("home.emptyBody")}</p>
          <Link to="/projects/new" className={buttonStyles()}>{t("projects.new")}</Link>
        </Empty>
      )}
      {!!projects.data?.length && <>
        <div className="grid gap-4 sm:grid-cols-3">
          <Stat label={t("home.projects")} value={projects.data.length} />
          <Stat label={t("home.sources")} value={rows.reduce((n, r) => n + r.sources, 0)} sub={t("home.recentScope", { count: recent.length })} />
          <Stat label={t("home.runs")} value={rows.reduce((n, r) => n + r.executions, 0)} sub={t("home.recentScope", { count: recent.length })} />
        </div>
        <div className="grid gap-6 lg:grid-cols-5">
          <Card className="lg:col-span-3" title={t("home.findings")}
            actions={last && <Link className="text-sm text-primary hover:underline" to={`/projects/${last.project.id}/analysis`}>{t("home.seeAnalysis")}</Link>}>
            {last && <p className="mb-4 text-sm text-muted-foreground">{last.project.name} · {fmtDate(last.latest_execution!.finished_at)}</p>}
            {findings.length === 0 ? <Empty>{t("home.noFindings")}</Empty> : (
              <ul className="space-y-4">
                {findings.map((f) => (
                  <li key={f.title} className="border-s-2 border-primary ps-4">
                    <p dir="auto" className="font-medium">{f.title}</p>
                    <p dir="auto" className="text-sm text-muted-foreground">{f.detail}</p>
                    <p className="mt-1 text-xs text-muted-foreground">{t("analysis.confidence", { level: t(`confidence.${f.confidence}`) })} · {t("home.evidence", { count: f.evidence.length })}</p>
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <Card className="lg:col-span-2" title={t("home.recent")}>
            <ul className="-mx-2 space-y-1">
              {rows.map((r) => (
                <li key={r.project.id}>
                  <Link to={`/projects/${r.project.id}`} className="flex items-center justify-between gap-3 rounded-md px-2 py-2.5 hover:bg-muted">
                    <span className="min-w-0"><span className="block truncate text-sm font-medium">{r.project.name}</span>
                      <span className="text-xs text-muted-foreground">{fmtDate(r.latest_execution?.created_at ?? r.project.updated_at)}</span></span>
                    <Badge value={r.latest_execution?.status ?? r.project.status} />
                  </Link>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </>}
    </div>
  );
}
