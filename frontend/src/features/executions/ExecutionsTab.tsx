// Executions: launch, live progress per task, logs and errors (owner: M2).
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, type Execution } from "../../api/client";
import { Badge, Button, Card, Empty, ErrorBox, Table, fmtDate } from "../../components/ui";
import type { TabProps } from "../projects/ProjectPage";
import { pickExecution, useExecution, useExecutions } from "./useExecutions";

const STAGES = ["acquisition", "processing", "analysis", "reporting", "done"];

export default function ExecutionsTab({ projectId, executionId, setExecutionId }: TabProps) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const list = useExecutions(projectId);
  const current = pickExecution(list.data, executionId);
  const detail = useExecution(current?.id);

  const launch = useMutation({
    mutationFn: () => api.post<Execution>(`/api/projects/${projectId}/executions`),
    onSuccess: (ex) => { setExecutionId(ex.id); qc.invalidateQueries({ queryKey: ["executions", projectId] }); qc.invalidateQueries({ queryKey: ["overview", projectId] }); },
  });
  const cancel = useMutation({
    mutationFn: (id: string) => api.post(`/api/executions/${id}/cancel`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["executions", projectId] }),
  });

  const d = detail.data;
  const stageIndex = d ? STAGES.indexOf(d.stage) : -1;

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <Card title={t("runs.history")} actions={<Button onClick={() => launch.mutate()} disabled={launch.isPending}>{t("runs.launch")}</Button>}>
        <ErrorBox error={launch.error} />
        {list.data?.length === 0 && <Empty>{t("runs.none")}</Empty>}
        <ul className="mt-2 space-y-1">
          {list.data?.map((e) => (
            <li key={e.id}>
              <button onClick={() => setExecutionId(e.id)}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-start text-sm ${e.id === current?.id ? "bg-accent" : "hover:bg-muted"}`}>
                <span>{fmtDate(e.created_at)}<span className="block text-xs text-muted-foreground">{t("project.config", { version: e.config_version })}</span></span>
                <Badge value={e.status} />
              </button>
            </li>
          ))}
        </ul>
      </Card>

      <div className="space-y-6 lg:col-span-2">
        {d && (
          <Card title={<>{t("runs.run")} <code className="text-sm text-muted-foreground">{d.id.slice(0, 8)}</code></>}
            actions={["pending", "running"].includes(d.status) ? <Button variant="danger" onClick={() => cancel.mutate(d.id)}>{t("common.cancel")}</Button> : <Badge value={d.status} />}>
            <ol className="mb-4 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
              {STAGES.slice(0, 4).map((s, i) => (
                <li key={s} className={`rounded-md px-2 py-1.5 text-center ${stageIndex > i || d.stage === "done" ? "bg-success-soft text-success" : stageIndex === i ? "animate-pulse bg-info-soft text-info" : "bg-muted text-muted-foreground"}`}>{t(`stage.${s}`)}</li>
              ))}
            </ol>
            {d.error && <ErrorBox error={{ message: d.error }} />}
            <Table head={[t("runs.task"), t("common.type"), t("runs.connector"), t("common.status"), t("runs.records"), t("runs.notes")]}>
              {d.tasks.map((k) => (
                <tr key={k.id}>
                  <td className="px-3 py-2 font-medium">{k.source_name}</td>
                  <td className="px-3 py-2">{t(`stage.${k.task_type}`)}</td>
                  <td className="px-3 py-2 text-muted-foreground">{k.connector ?? "—"}</td>
                  <td className="px-3 py-2"><Badge value={k.status} /></td>
                  <td className="px-3 py-2 text-end">{k.records}</td>
                  <td className="max-w-sm px-3 py-2 text-xs text-muted-foreground">{[k.error, ...k.notes].filter(Boolean).join("; ")}</td>
                </tr>
              ))}
            </Table>
          </Card>
        )}
        {d && (
          <Card title={t("runs.log")}>
            {/* Focusable so that keyboard users can scroll it. */}
            {/* eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex */}
            <pre dir="ltr" tabIndex={0} aria-label={t("runs.log")} className="max-h-80 overflow-auto rounded-lg bg-[oklch(0.2_0.02_268)] p-4 text-xs leading-relaxed text-white">{d.log.join("\n") || t("runs.waiting")}</pre>
          </Card>
        )}
      </div>
    </div>
  );
}
