// Reports: downloadable PDF/CSV for each execution, with provenance (owner: M6).
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, downloadFile, type Report } from "../../api/client";
import { Button, Card, Empty, Table, fmtDate } from "../../components/ui";
import ExecutionPicker from "../executions/ExecutionPicker";
import { pickExecution, useExecutions } from "../executions/useExecutions";
import type { TabProps } from "../projects/ProjectPage";

export default function ReportsTab({ projectId, executionId, setExecutionId }: TabProps) {
  const { t } = useTranslation();
  const list = useExecutions(projectId);
  const ex = pickExecution(list.data, executionId);
  const { data } = useQuery({ queryKey: ["reports", ex?.id], enabled: !!ex,
    queryFn: () => api.get<Report[]>(`/api/executions/${ex!.id}/reports`) });

  if (!list.data?.length) return <Empty>{t("common.runFirst")}</Empty>;
  return (
    <div className="space-y-6">
      <ExecutionPicker list={list.data} value={ex?.id} onChange={setExecutionId} />
      <Card title={t("reports.title")}>
        {!data?.length ? <Empty>{t("reports.none")}</Empty> : (
          <Table head={[t("reports.file"), t("reports.generated"), t("runs.run"), ""]}>
            {data.map((r) => (
              <tr key={r.id}>
                <td className="px-3 py-2 font-medium">{t(`reports.${r.format}`, { defaultValue: r.format })}</td>
                <td className="px-3 py-2">{fmtDate(r.created_at)}</td>
                <td className="px-3 py-2 font-mono text-xs">{ex!.id.slice(0, 8)} · {t("project.config", { version: ex!.config_version })}</td>
                <td className="px-3 py-2 text-end">
                  <Button variant="secondary" onClick={() => downloadFile(`/api/executions/${ex!.id}/reports/${r.id}/download`, `sentinelle-${ex!.id.slice(0, 8)}.${r.format}`)}>{t("common.download")}</Button>
                </td>
              </tr>
            ))}
          </Table>
        )}
        <p className="mt-3 text-xs text-muted-foreground">{t("reports.note")}</p>
      </Card>
    </div>
  );
}
