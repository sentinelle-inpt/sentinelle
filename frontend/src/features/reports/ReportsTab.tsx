// Reports: downloadable PDF/CSV for each execution, with provenance (owner: M6).
import { useQuery } from "@tanstack/react-query";
import { api, downloadFile, type Report } from "../../api/client";
import { Button, Card, Empty, Table, fmtDate } from "../../components/ui";
import ExecutionPicker from "../executions/ExecutionPicker";
import { pickExecution, useExecutions } from "../executions/useExecutions";
import type { TabProps } from "../projects/ProjectPage";

const LABEL: Record<string, string> = { pdf: "PDF report", html: "Report (HTML)", csv: "Processed data (CSV)" };

export default function ReportsTab({ projectId, executionId, setExecutionId }: TabProps) {
  const list = useExecutions(projectId);
  const ex = pickExecution(list.data, executionId);
  const { data } = useQuery({ queryKey: ["reports", ex?.id], enabled: !!ex,
    queryFn: () => api.get<Report[]>(`/api/executions/${ex!.id}/reports`) });

  if (!list.data?.length) return <Empty>Run an execution first.</Empty>;
  return (
    <div className="space-y-6">
      <ExecutionPicker list={list.data} value={ex?.id} onChange={setExecutionId} />
      <Card title="Downloads">
        {!data?.length ? <Empty>No report for this execution yet.</Empty> : (
          <Table head={["File", "Generated", "Execution", ""]}>
            {data.map((r) => (
              <tr key={r.id}>
                <td className="px-3 py-2 font-medium">{LABEL[r.format] ?? r.format}</td>
                <td className="px-3 py-2">{fmtDate(r.created_at)}</td>
                <td className="px-3 py-2 font-mono text-xs">{ex!.id.slice(0, 8)} · config v{ex!.config_version}</td>
                <td className="px-3 py-2 text-right">
                  <Button variant="secondary" onClick={() => downloadFile(`/api/executions/${ex!.id}/reports/${r.id}/download`, `sentinelle-${ex!.id.slice(0, 8)}.${r.format}`)}>Download</Button>
                </td>
              </tr>
            ))}
          </Table>
        )}
        <p className="mt-3 text-xs text-slate-500">Each report names its execution, configuration version and sources; every figure links back to a stored page snapshot.</p>
      </Card>
    </div>
  );
}
