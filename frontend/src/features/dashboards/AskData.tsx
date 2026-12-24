// A question in plain language, answered with a chart. The AI writes the query; the figures come from the database.
import { useEffect, useState, type FormEvent } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, type AgentRun, type AgentRunDetail, type DataAnswer, type Vocabulary, type Widget } from "../../api/client";
import { Button, Card, ErrorBox, Field, Input } from "../../components/ui";
import { currentLanguage } from "../../i18n";
import WidgetCard from "./WidgetCard";

export default function AskData({ projectId, vocabulary, onAdd, onDesigned }:
  { projectId: string; vocabulary: Vocabulary; onAdd?: (w: Widget) => void; onDesigned: (dashboardId: string) => void }) {
  const { t } = useTranslation();
  const [question, setQuestion] = useState("");
  const base = `/api/projects/${projectId}`, body = () => ({ question, language: currentLanguage().code });
  const ask = useMutation({ mutationFn: () => api.post<DataAnswer>(`${base}/ask-data`, body()) });
  const design = useMutation({ mutationFn: () => api.post<AgentRun>(`${base}/dashboards/design`, body()) });
  const run = useQuery({ queryKey: ["agent-run", design.data?.id], enabled: !!design.data, queryFn: () => api.get<AgentRunDetail>(`/api/agent-runs/${design.data!.id}`),
    refetchInterval: (q) => (["pending", "running"].includes(q.state.data?.status ?? "pending") ? 1500 : false) });
  const made = run.data?.status === "done" ? (run.data.result?.dashboard_id as string) : undefined;
  useEffect(() => { if (made) onDesigned(made); }, [made]); // eslint-disable-line react-hooks/exhaustive-deps
  const leftOut = (run.data?.result?.left_out as string[] | undefined) ?? [];
  const working = design.isPending || ["pending", "running"].includes(run.data?.status ?? (design.data ? "pending" : ""));
  const submit = (e: FormEvent) => { e.preventDefault(); ask.mutate(); };
  return (
    <Card title={t("dash.askTitle")}>
      <form onSubmit={submit} className="grid items-end gap-3 sm:grid-cols-[1fr_auto_auto]">
        <Field label={t("dash.request")}><Input value={question} onChange={(e) => setQuestion(e.target.value)} minLength={3} maxLength={1000} required /></Field>
        <Button type="submit" disabled={ask.isPending}>{t("docs.send")}</Button>
        <Button variant="secondary" disabled={working || question.length < 3} onClick={() => design.mutate()}>{t("dash.design")}</Button>
      </form>
      <p className="mt-2 text-xs text-muted-foreground">{t("dash.askHint")}</p>
      <div aria-live="polite" className="mt-3 space-y-3">
        {working && <p className="text-sm text-muted-foreground">{t("dash.designing")}</p>}
        {leftOut.length > 0 && <p className="text-xs text-warning">{t("dash.leftOut", { items: leftOut.join("; ") })}</p>}
        <ErrorBox error={ask.error ?? design.error ?? run.error ?? (run.data?.error ? new Error(run.data.error) : null)} />
        {ask.data?.why_not && <p className="text-sm">{ask.data.why_not}</p>}
        {ask.data?.widget && <WidgetCard widget={ask.data.widget} projectId={projectId} vocabulary={vocabulary}
          actions={onAdd && <Button variant="secondary" onClick={() => onAdd(ask.data!.widget!)}>{t("dash.addToDashboard")}</Button>} />}
      </div>
    </Card>
  );
}
