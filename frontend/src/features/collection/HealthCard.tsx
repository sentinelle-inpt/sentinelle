// How reliable each source is, and the extraction rules that wait for a decision.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, type AgentRun, type AgentRunDetail, type LlmStatus, type Source, type SourceHealth } from "../../api/client";
import { Badge, Button, Card, ErrorBox, Table, Tag, fmtDate, fmtPercent } from "../../components/ui";

type Ask = { items: number; filled: number; sample: Record<string, string | null>[]; rules: unknown };

function RulesDecision({ runId, projectId, name }: { runId: string; projectId: string; name: string }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const run = useQuery({ queryKey: ["agent-run", runId], queryFn: () => api.get<AgentRunDetail>(`/api/agent-runs/${runId}`),
    refetchInterval: (q) => (["pending", "running"].includes(q.state.data?.status ?? "pending") ? 2000 : false) });
  const decide = useMutation({
    mutationFn: (approved: boolean) => api.post<AgentRun>(`/api/agent-runs/${runId}/decision`, { approved }),
    onSettled: () => Promise.all([["agent-run", runId], ["source-health", projectId], ["sources", projectId]].map((queryKey) => qc.invalidateQueries({ queryKey }))),
  });
  if (run.data?.status !== "waiting") return null;
  const ask = run.data.question?.payload as Ask;
  const columns = Object.keys(ask.sample[0] ?? {});
  return (
    <div className="mb-4 space-y-3 rounded-lg border border-primary/40 p-4">
      <h3 className="text-sm font-semibold">{t("collection.rulesTitle")}: {name}</h3>
      <p className="text-sm">{t("collection.rulesFound", { items: ask.items, filled: fmtPercent(ask.filled * 100) })}</p>
      <Table head={columns}>{ask.sample.map((row, i) => <tr key={i}>{columns.map((c) => <td key={c} className="px-3 py-2">{row[c] ?? "—"}</td>)}</tr>)}</Table>
      <ErrorBox error={decide.error} />
      <div className="flex gap-2"><Button disabled={decide.isPending} onClick={() => decide.mutate(true)}>{t("collection.approve")}</Button><Button variant="secondary" disabled={decide.isPending} onClick={() => decide.mutate(false)}>{t("collection.reject")}</Button></div>
    </div>
  );
}

export default function HealthCard({ projectId, sources }: { projectId: string; sources: Source[] }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const llm = useQuery({ queryKey: ["llm-status"], queryFn: () => api.get<LlmStatus>("/api/llm/status") });
  const health = useQuery({ queryKey: ["source-health", projectId], queryFn: () => api.get<SourceHealth[]>(`/api/projects/${projectId}/sources/health`),
    refetchInterval: (q) => (q.state.data?.some((h) => h.rules_run) ? 4000 : false) });
  const write = useMutation({ mutationFn: (id: string) => api.post<AgentRun>(`/api/projects/${projectId}/sources/${id}/rules`), onSuccess: () => qc.invalidateQueries({ queryKey: ["source-health", projectId] }) });
  const of = (id: string) => health.data?.find((h) => h.source_id === id);
  return (
    <Card title={t("collection.health")}>
      <ErrorBox error={health.error ?? write.error} />
      {sources.map((s) => { const run = of(s.id)?.rules_run; return run && <RulesDecision key={run} runId={run} projectId={projectId} name={s.name} />; })}
      {sources.length ? (
        <Table head={[t("common.source"), t("collection.score"), t("collection.lastSuccess"), t("common.status"), ""]}>
          {sources.map((s) => {
            const h = of(s.id);
            return (
              <tr key={s.id}>
                <td className="px-3 py-2 font-medium">{s.name}</td>
                <td className="px-3 py-2 tabular-nums">{h?.score == null ? <span className="text-muted-foreground">{t("collection.neverRun")}</span> : fmtPercent(h.score)}</td>
                <td className="px-3 py-2">{fmtDate(h?.last_success)}</td>
                <td className="px-3 py-2">{h?.drifted ? <Tag tone="danger">{t("collection.drifted")}</Tag> : <Badge value={s.status} />}</td>
                <td className="whitespace-nowrap px-3 py-2 text-end">{h?.rules_run ? <span className="text-xs text-muted-foreground">{t("collection.writing")}</span>
                  : llm.data?.enabled && s.source_type.endsWith("_page") && (h?.drifted || !s.extraction_schema?.baseSelector) && <Button variant="secondary" disabled={write.isPending} onClick={() => write.mutate(s.id)}>{t("collection.writeRules")}</Button>}</td>
              </tr>
            );
          })}
        </Table>
      ) : <p className="text-sm text-muted-foreground">{t("wizard.noSource")}</p>}
    </Card>
  );
}
