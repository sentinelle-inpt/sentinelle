// What agents did, what waits for a person, and texts written from the findings.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, type AgentRun, type AgentRunDetail, type Channel, type MatchReview } from "../../api/client";
import { Badge, Button, Card, ErrorBox, fmtDate } from "../../components/ui";
import { currentLanguage } from "../../i18n";
import AgentLog from "./AgentLog";

type Text = { segments: { text: string; cites: string[] }[]; sources: { id: string; title: string; detail: string; source_url: string }[]; dropped: number };
const busy = (s?: string) => s === "pending" || s === "running";

function CitedText({ text, id }: { text: Text; id: string }) {
  const { t } = useTranslation();
  const n = new Map(text.sources.map((s, i) => [s.id, i + 1]));
  return (
    <div className="space-y-3 text-sm">
      <p dir="auto" className="whitespace-pre-line leading-relaxed">{text.segments.map((s, i) => <span key={i}>{s.text}{s.cites.map((c) => <a key={c} href={`#${id}-${c}`} aria-label={t("docs.source", { n: n.get(c) })} className="ms-1 rounded bg-accent px-1.5 text-xs font-medium text-accent-foreground">{n.get(c)}</a>)}</span>)}</p>
      {text.dropped > 0 && <p className="text-xs text-muted-foreground">{t("docs.dropped", { count: text.dropped })}</p>}
      <ol className="list-decimal space-y-1 ps-5 text-xs text-muted-foreground">
        {text.sources.map((s) => <li key={s.id} id={`${id}-${s.id}`} className="scroll-mt-20"><bdi>{s.title}. {s.detail}</bdi>{s.source_url && <a href={s.source_url} target="_blank" rel="noreferrer" className="ms-1 text-primary underline">{t("common.source")}</a>}</li>)}
      </ol>
    </div>
  );
}

function RunText({ run, refresh }: { run: AgentRun; refresh: () => void }) {
  const { t } = useTranslation();
  const detail = useQuery({ queryKey: ["agent-run", run.id, run.status], queryFn: () => api.get<AgentRunDetail>(`/api/agent-runs/${run.id}`) });
  const channels = useQuery({ queryKey: ["channels"], queryFn: () => api.get<Channel[]>("/api/channels") });
  const decide = useMutation({ mutationFn: (approved: boolean) => api.post(`/api/agent-runs/${run.id}/decision`, { approved }), onSuccess: refresh });
  const waiting = run.status === "waiting", text = (waiting ? (detail.data?.question?.payload as Text | undefined) : (detail.data?.result as Text | null)) ?? undefined;
  return (
    <article className="space-y-3 rounded-lg border p-4">
      <h3 className="text-sm font-medium">{t(`agent.${run.agent}`)} <Badge value={run.status} /> <span className="text-xs font-normal text-muted-foreground">{fmtDate(run.created_at)}</span></h3>
      {run.error && <p className="text-sm text-danger">{run.error}</p>}
      {text?.segments && <CitedText text={text} id={run.id} />}
      {waiting && <div className="flex flex-wrap items-center gap-2">
        <Button disabled={decide.isPending || !channels.data?.length} onClick={() => decide.mutate(true)}>{t("agentsTab.approve")}</Button>
        <Button variant="secondary" disabled={decide.isPending} onClick={() => decide.mutate(false)}>{t("agentsTab.reject")}</Button>
        <span className="text-xs text-muted-foreground">{t("agentsTab.sendsTo", { count: channels.data?.length ?? 0 })}</span>
      </div>}
      <ErrorBox error={detail.error ?? decide.error} />
    </article>
  );
}

export default function AgentsTab({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const base = `/api/projects/${projectId}`;
  const runs = useQuery({ queryKey: ["agent-runs", projectId], queryFn: () => api.get<AgentRun[]>(`/api/agent-runs?project_id=${projectId}`),
    refetchInterval: (q) => (q.state.data?.some((r) => busy(r.status)) ? 1500 : false) });
  const reviews = useQuery({ queryKey: ["reviews", projectId, runs.data?.find((r) => r.agent === "matcher")?.status], queryFn: () => api.get<MatchReview[]>(`${base}/match-reviews`) });
  const refresh = () => { void qc.invalidateQueries({ queryKey: ["agent-runs", projectId] }); };
  const start = useMutation({ mutationFn: (agent: string) => api.post(`${base}/agents/${agent}`, { language: currentLanguage().code }), onSuccess: refresh });
  const decide = useMutation({ mutationFn: (d: { id: string; same: boolean }) => api.post(`${base}/match-reviews/${d.id}`, { same: d.same }),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ["reviews", projectId] }); void qc.invalidateQueries({ queryKey: ["vocabulary", projectId] }); } });
  const texts = runs.data?.filter((r) => ["analyst", "report_writer"].includes(r.agent)) ?? [], waiting = texts.filter((r) => r.status === "waiting");
  return (
    <div className="space-y-6">
      <ErrorBox error={runs.error ?? reviews.error ?? start.error ?? decide.error} />
      {waiting.length > 0 && <Card title={t("agentsTab.approvals")}><div className="space-y-3">{waiting.map((r) => <RunText key={r.id} run={r} refresh={refresh} />)}</div></Card>}
      <Card title={t("agentsTab.write")} actions={<div className="flex flex-wrap gap-2">
        {["analyst", "report_writer"].map((a) => <Button key={a} variant="secondary" disabled={start.isPending} onClick={() => start.mutate(a)}>{t(`agentsTab.${a}`)}</Button>)}</div>}>
        <p className="mb-3 text-sm text-muted-foreground">{t("agentsTab.writeHint")}</p>
        <div className="space-y-3">{texts.filter((r) => r.status !== "waiting").slice(0, 3).map((r) => <RunText key={r.id} run={r} refresh={refresh} />)}</div>
      </Card>
      {!!reviews.data?.length && (
        <Card title={t("agentsTab.names")} actions={reviews.data.some((r) => !r.opinion) && <Button variant="secondary" disabled={start.isPending} onClick={() => start.mutate("matcher")}>{t("agentsTab.askOpinion")}</Button>}>
          <p className="mb-3 text-sm text-muted-foreground">{t("agentsTab.namesHint")}</p>
          <ul className="divide-y">
            {reviews.data.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 py-2 text-sm">
                <span><bdi className="font-medium">{r.name_a}</bdi> / <bdi className="font-medium">{r.name_b}</bdi> <span className="text-xs text-muted-foreground">{r.score}%</span>
                  {r.opinion && <span className="block text-xs text-muted-foreground">{t("agentsTab.opinion", { answer: t(`status.${r.opinion}`), reason: r.opinion_reason })}</span>}</span>
                <span className="flex gap-2">{[true, false].map((same) => <Button key={String(same)} variant="secondary" disabled={decide.isPending} aria-label={`${t(same ? "agentsTab.same" : "agentsTab.different")}: ${r.name_a} / ${r.name_b}`} onClick={() => decide.mutate({ id: r.id, same })}>{t(same ? "agentsTab.same" : "agentsTab.different")}</Button>)}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
      <AgentLog projectId={projectId} />
      {runs.data?.length === 0 && <p className="text-sm text-muted-foreground">{t("agentsTab.noRuns")}</p>}
    </div>
  );
}
