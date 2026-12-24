// Project workspace with its six areas (owner: M2; Analysis and Reports tabs: M6).
import { lazy, Suspense, useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { NavLink, Navigate, Route, Routes, useParams } from "react-router-dom";
import { api, type Overview } from "../../api/client";
import { Badge, ErrorBox, Skeleton } from "../../components/ui";
import DataExplorerTab from "../data-explorer/DataExplorerTab";
import AgentsTab from "../agents/AgentsTab";
import AlertsTab from "../alerts/AlertsTab";
import DocumentsTab from "../documents/DocumentsTab";
import ExecutionsTab from "../executions/ExecutionsTab";
import ReportsTab from "../reports/ReportsTab";
import CollectionTab from "../collection/CollectionTab";
import ConfigTab from "./ConfigTab";
import OverviewTab from "./OverviewTab";

const AnalysisTab = lazy(() => import("../analysis/AnalysisTab"));      // brings the chart library
const DashboardsTab = lazy(() => import("../dashboards/DashboardsTab"));
const TABS = ["overview", "configuration", "collection", "executions", "data", "analysis", "dashboards", "documents", "alerts", "agents", "reports"] as const;

export default function ProjectPage() {
  const { t } = useTranslation();
  const { projectId = "" } = useParams();
  const [executionId, setExecutionId] = useState<string | undefined>();   // shared by the results tabs
  const { data, error } = useQuery({ queryKey: ["overview", projectId], queryFn: () => api.get<Overview>(`/api/projects/${projectId}/overview`) });
  const unread = useQuery({ queryKey: ["unread", projectId], queryFn: () => api.get<number>(`/api/projects/${projectId}/alerts/unread`), refetchInterval: 60_000 });
  const shared = { projectId, executionId, setExecutionId };

  return (
    <div className="space-y-6">
      <ErrorBox error={error} />
      {data && (
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-3xl font-semibold sm:text-4xl">{data.project.name}</h1>
          <Badge value={data.project.status} />
          {data.config_version && <span className="text-sm text-muted-foreground">{t("project.config", { version: data.config_version })}</span>}
        </div>
      )}
      <nav aria-label={data?.project.name} className="flex gap-1 overflow-x-auto border-b border-border">
        {TABS.map((path) => (
          <NavLink key={path} to={`/projects/${projectId}/${path}`} className={({ isActive }) =>
            `-mb-px whitespace-nowrap border-b-2 px-3 py-2 text-sm ${isActive ? "border-primary font-medium text-primary" : "border-transparent text-muted-foreground hover:text-foreground"}`}>
            {t(`tabs.${path}`)}
            {path === "alerts" && !!unread.data && <span className="ms-1.5 rounded-full bg-danger-soft px-1.5 text-xs font-medium text-danger">{unread.data}</span>}
          </NavLink>
        ))}
      </nav>
      <Suspense fallback={<Skeleton className="h-64" />}><Routes>
        <Route index element={<Navigate to={`/projects/${projectId}/overview`} replace />} />
        <Route path="overview" element={<OverviewTab overview={data} {...shared} />} />
        <Route path="configuration" element={<ConfigTab projectId={projectId} />} />
        <Route path="collection" element={<CollectionTab projectId={projectId} />} />
        <Route path="executions" element={<ExecutionsTab {...shared} />} />
        <Route path="data" element={<DataExplorerTab {...shared} />} />
        <Route path="analysis" element={<AnalysisTab {...shared} />} />
        <Route path="dashboards" element={<DashboardsTab projectId={projectId} />} />
        <Route path="documents" element={<DocumentsTab projectId={projectId} />} />
        <Route path="alerts" element={<AlertsTab projectId={projectId} />} />
        <Route path="agents" element={<AgentsTab projectId={projectId} />} />
        <Route path="reports" element={<ReportsTab {...shared} />} />
      </Routes></Suspense>
    </div>
  );
}

export type TabProps = { projectId: string; executionId?: string; setExecutionId: (id: string) => void };
