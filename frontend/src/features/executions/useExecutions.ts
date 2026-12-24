// Shared hooks for executions (owner: P2). Polls every 2 s while an execution is running.
import { useQuery } from "@tanstack/react-query";
import { api, type Execution, type ExecutionDetail } from "../../api/client";

const RUNNING = ["pending", "running"];

export function useExecutions(projectId: string) {
  return useQuery({
    queryKey: ["executions", projectId],
    queryFn: () => api.get<Execution[]>(`/api/projects/${projectId}/executions`),
    refetchInterval: (q) => (q.state.data?.some((e) => RUNNING.includes(e.status)) ? 2000 : false),
  });
}

export function useExecution(executionId?: string) {
  return useQuery({
    queryKey: ["execution", executionId],
    enabled: !!executionId,
    queryFn: () => api.get<ExecutionDetail>(`/api/executions/${executionId}`),
    refetchInterval: (q) => (q.state.data && RUNNING.includes(q.state.data.status) ? 2000 : false),
  });
}

/** The execution a results tab shows: the one picked by the user, else the latest finished one. */
export function pickExecution(list: Execution[] | undefined, chosen?: string | null) {
  if (!list?.length) return undefined;
  return list.find((e) => e.id === chosen) ?? list.find((e) => !RUNNING.includes(e.status)) ?? list[0];
}
