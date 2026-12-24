// Executions: launch, live progress per task, logs and errors (owner: P2).
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, type Execution } from "../../api/client";
import { Badge, Button, Card, Empty, ErrorBox, Table, fmtDate } from "../../components/ui";
import type { TabProps } from "../projects/ProjectPage";
import { pickExecution, useExecution, useExecutions } from "./useExecutions";

const STAGES = ["acquisition", "processing", "analysis", "reporting", "done"];

export default function ExecutionsTab({ projectId, executionId, setExecutionId }: TabProps) {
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
      <Card title="Run history" actions={<Button onClick={() => launch.mutate()} disabled={launch.isPending}>Launch execution</Button>}>
        <ErrorBox error={launch.error} />
        {list.data?.length === 0 && <Empty>No execution yet.</Empty>}
        <ul className="mt-2 space-y-1">
          {list.data?.map((e) => (
            <li key={e.id}>
              <button onClick={() => setExecutionId(e.id)}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm ${e.id === current?.id ? "bg-indigo-50" : "hover:bg-slate-50"}`}>
                <span>{fmtDate(e.created_at)}<span className="block text-xs text-slate-500">config v{e.config_version}</span></span>
                <Badge value={e.status} />
              </button>
            </li>
          ))}
        </ul>
      </Card>

      <div className="space-y-6 lg:col-span-2">
        {d && (
          <Card title={<>Execution <code className="text-sm text-slate-500">{d.id.slice(0, 8)}</code></>}
            actions={["pending", "running"].includes(d.status) ? <Button variant="danger" onClick={() => cancel.mutate(d.id)}>Cancel</Button> : <Badge value={d.status} />}>
            <ol className="mb-4 grid grid-cols-4 gap-2 text-xs">
              {STAGES.slice(0, 4).map((s, i) => (
                <li key={s} className={`rounded-md px-2 py-1.5 text-center ${stageIndex > i || d.stage === "done" ? "bg-emerald-100 text-emerald-800" : stageIndex === i ? "animate-pulse bg-blue-100 text-blue-800" : "bg-slate-100 text-slate-500"}`}>{s}</li>
              ))}
            </ol>
            {d.error && <ErrorBox error={{ message: d.error }} />}
            <Table head={["Task", "Type", "Connector", "Status", "Records", "Notes / errors"]}>
              {d.tasks.map((t) => (
                <tr key={t.id}>
                  <td className="px-3 py-2 font-medium">{t.source_name}</td>
                  <td className="px-3 py-2">{t.task_type}</td>
                  <td className="px-3 py-2 text-slate-500">{t.connector ?? "—"}</td>
                  <td className="px-3 py-2"><Badge value={t.status} /></td>
                  <td className="px-3 py-2 text-right">{t.records}</td>
                  <td className="max-w-sm px-3 py-2 text-xs text-slate-600">{[t.error, ...t.notes].filter(Boolean).join("; ")}</td>
                </tr>
              ))}
            </Table>
          </Card>
        )}
        {d && (
          <Card title="Agent log">
            <pre className="max-h-80 overflow-auto rounded-lg bg-slate-900 p-4 text-xs leading-relaxed text-slate-100">{d.log.join("\n") || "Waiting for the worker…"}</pre>
          </Card>
        )}
      </div>
    </div>
  );
}
