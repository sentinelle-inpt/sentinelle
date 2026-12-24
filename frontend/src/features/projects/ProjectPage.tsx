// Project workspace with its six areas (owner: P2; Analysis and Reports tabs: P5).
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { NavLink, Navigate, Route, Routes, useParams } from "react-router-dom";
import { api, type Overview } from "../../api/client";
import { Badge, ErrorBox } from "../../components/ui";
import AnalysisTab from "../analysis/AnalysisTab";
import DataExplorerTab from "../data-explorer/DataExplorerTab";
import ExecutionsTab from "../executions/ExecutionsTab";
import ReportsTab from "../reports/ReportsTab";
import ConfigTab from "./ConfigTab";
import OverviewTab from "./OverviewTab";

const TABS = [
  ["overview", "Overview"], ["configuration", "Configuration & Sources"], ["executions", "Executions"],
  ["data", "Data Explorer"], ["analysis", "Analysis"], ["reports", "Reports"],
] as const;

export default function ProjectPage() {
  const { projectId = "" } = useParams();
  const [executionId, setExecutionId] = useState<string | undefined>();   // shared by the results tabs
  const { data, error } = useQuery({ queryKey: ["overview", projectId], queryFn: () => api.get<Overview>(`/api/projects/${projectId}/overview`) });
  const shared = { projectId, executionId, setExecutionId };

  return (
    <div className="space-y-6">
      <ErrorBox error={error} />
      {data && (
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-semibold">{data.project.name}</h1>
          <Badge value={data.project.status} />
          {data.config_version && <span className="text-sm text-slate-500">configuration v{data.config_version}</span>}
        </div>
      )}
      <nav className="flex flex-wrap gap-1 border-b border-slate-200">
        {TABS.map(([path, label]) => (
          <NavLink key={path} to={`/projects/${projectId}/${path}`} className={({ isActive }) =>
            `-mb-px border-b-2 px-3 py-2 text-sm ${isActive ? "border-indigo-600 font-medium text-indigo-700" : "border-transparent text-slate-600 hover:text-slate-900"}`}>
            {label}
          </NavLink>
        ))}
      </nav>
      <Routes>
        <Route index element={<Navigate to={`/projects/${projectId}/overview`} replace />} />
        <Route path="overview" element={<OverviewTab overview={data} projectId={projectId} />} />
        <Route path="configuration" element={<ConfigTab projectId={projectId} />} />
        <Route path="executions" element={<ExecutionsTab {...shared} />} />
        <Route path="data" element={<DataExplorerTab {...shared} />} />
        <Route path="analysis" element={<AnalysisTab {...shared} />} />
        <Route path="reports" element={<ReportsTab {...shared} />} />
      </Routes>
    </div>
  );
}

export type TabProps = { projectId: string; executionId?: string; setExecutionId: (id: string) => void };
