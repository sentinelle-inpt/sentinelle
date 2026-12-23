import { useQuery } from '@tanstack/react-query'
import { api, type Execution, type ExecutionDetail } from '../../api/client'
export const active = (run?: Execution) => run?.status === 'pending' || run?.status === 'running'
export function pickExecution(runs?: Execution[], chosen?: string | null) {
  return (
    runs?.find((r) => r.id === chosen) ??
    runs?.find((r) => ['completed', 'partially_completed'].includes(r.status)) ??
    runs?.[0]
  )
}
export function useExecutions(id: string) {
  return useQuery({
    queryKey: ['executions', id],
    queryFn: () => api.get<Execution[]>('/api/projects/' + id + '/executions'),
    refetchInterval: (q) => (q.state.data?.some(active) ? 2000 : false),
  })
}
export function useExecution(id?: string) {
  return useQuery({
    queryKey: ['execution', id],
    enabled: !!id,
    queryFn: () => api.get<ExecutionDetail>('/api/executions/' + id),
    refetchInterval: (q) => (active(q.state.data) ? 2000 : false),
  })
}
