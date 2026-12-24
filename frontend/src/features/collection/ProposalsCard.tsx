import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, type AgentRun, type LlmStatus, type Proposal, type Source } from "../../api/client";
import { Button, Card, ErrorBox, Table, Tag } from "../../components/ui";
import { currentLanguage } from "../../i18n";

const BUSY = ["pending", "running"];

export default function ProposalsCard({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [runId, setRunId] = useState<string>();
  const llm = useQuery({ queryKey: ["llm-status"], queryFn: () => api.get<LlmStatus>("/api/llm/status") });
  const run = useQuery({
    queryKey: ["agent-run", runId], enabled: !!runId, queryFn: () => api.get<AgentRun>(`/api/agent-runs/${runId}`),
    refetchInterval: (q) => (!q.state.data || BUSY.includes(q.state.data.status) ? 2000 : false),
  });
  const working = !!runId && (!run.data || BUSY.includes(run.data.status));
  // The run's status is part of the key: the list is read again when the Scout finishes.
  const list = useQuery({ queryKey: ["proposals", projectId, working], queryFn: () => api.get<Proposal[]>(`/api/projects/${projectId}/proposals`) });
  const scout = useMutation({ mutationFn: () => api.post<AgentRun>(`/api/projects/${projectId}/scout`, { language: currentLanguage().code }), onSuccess: (r) => setRunId(r.id) });
  const decide = useMutation({
    mutationFn: (body: { approve?: string[]; reject?: string[] }) => api.post<Source[]>(`/api/projects/${projectId}/proposals/decide`, body),
    onSettled: () => Promise.all(["proposals", "sources", "source-health", "overview"].map((k) => qc.invalidateQueries({ queryKey: [k, projectId] }))),
  });
  const open = list.data?.filter((p) => p.status === "proposed") ?? [];
  const failed = run.data?.status === "failed" ? { message: run.data.error ?? "" } : null;
  return (
    <Card title={t("collection.scout")} actions={<Button disabled={!llm.data?.enabled || working || scout.isPending} onClick={() => scout.mutate()}>{t("collection.scoutRun")}</Button>}>
      <p className="mb-4 text-sm text-muted-foreground">{llm.data && !llm.data.enabled ? t("start.aiOff") : t("collection.scoutHint")}</p>
      <ErrorBox error={scout.error ?? failed ?? list.error ?? decide.error} />
      {working && <p role="status" className="text-sm">{t("collection.scoutWorking")}</p>}
      {open.length > 0 ? (
        <Table head={[t("common.name"), t("collection.why"), t("collection.check"), ""]}>
          {open.map((p) => {
            const usable = p.robots === "allowed";
            return (
              <tr key={p.id} className="align-top">
                <td className="max-w-xs px-3 py-2"><span className="font-medium">{p.name}</span><a className="block truncate text-primary hover:underline" href={p.url} target="_blank" rel="noreferrer" title={p.url}><bdi>{p.url}</bdi></a><span className="text-xs text-muted-foreground">{t(`sourceType.${p.source_type}`)}{p.competitor && ` · ${p.competitor}`}</span></td>
                <td className="min-w-48 px-3 py-2">{p.reason} <span className="text-xs text-muted-foreground">{t("analysis.confidence", { level: t(`confidence.${p.confidence}`) })}</span></td>
                <td className="px-3 py-2"><Tag tone={!usable ? "danger" : p.reachable ? "success" : "warning"}>{t(!usable ? "collection.blocked" : p.reachable ? "collection.okToCollect" : "collection.unreachable")}</Tag>{p.note && <span className="mt-1 block text-xs text-muted-foreground">{p.note}</span>}</td>
                <td className="whitespace-nowrap px-3 py-2 text-end">
                  {usable && <Button variant="secondary" disabled={decide.isPending} aria-label={`${t("collection.approve")}: ${p.name}`} onClick={() => decide.mutate({ approve: [p.id] })}>{t("collection.approve")}</Button>}
                  <Button variant="ghost" disabled={decide.isPending} aria-label={`${t("collection.reject")}: ${p.name}`} onClick={() => decide.mutate({ reject: [p.id] })}>{t("collection.reject")}</Button>
                </td>
              </tr>
            );
          })}
        </Table>
      ) : !working && <p className="text-sm text-muted-foreground">{t("collection.noProposals")}</p>}
    </Card>
  );
}
