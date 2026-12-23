import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api, type Overview, type ProcessedRecord, type S } from '../../api/client'
import { Card, Empty, ErrorBox, Icon, Stat, human } from '../../components/ui'
import { useExecution, useExecutions, pickExecution, active } from '../executions/useExecutions'
import ExecutionPicker from '../executions/ExecutionPicker'
import type { TabProps } from './ProjectPage'

export function summarize(records: ProcessedRecord[]) {
  const counts = new Map<string, number>()
  let missing = 0
  for (const record of records) {
    const name = record.competitor || 'Unassigned'
    counts.set(name, (counts.get(name) ?? 0) + 1)
    if (record.record_type === 'product_offer' && record.price == null) missing++
  }
  return { groups: [...counts].sort((a, b) => b[1] - a[1]), missing }
}
export default function OverviewTab({
  overview,
  projectId,
  executionId,
  setExecutionId,
}: TabProps & { overview: Overview }) {
  const runs = useExecutions(projectId)
  const run = pickExecution(runs.data, executionId ?? overview.latest_execution?.id)
  const detail = useExecution(run?.id)
  const records = useQuery({
    queryKey: ['dashboard', run?.id, run?.status],
    enabled: !!run && !active(run),
    queryFn: () =>
      api.get<S['ProcessedPage']>('/api/executions/' + run!.id + '/processed?limit=200'),
  })
  const { groups, missing } = summarize(records.data?.items ?? [])
  const quality = detail.data?.quality
  const warnings = Array.isArray(quality?.warnings) ? quality.warnings.map(String) : []
  const alerts = [
    ...warnings,
    missing === 1 ? '1 offer has no price.' : missing ? missing + ' offers have no price.' : '',
    detail.data?.error,
  ].filter(Boolean)
  const root = '/projects/' + projectId + '/'
  const suffix = run ? '?run=' + run.id : ''
  return (
    <div className="stack">
      <div className="row between">
        {run ? (
          <ExecutionPicker list={runs.data ?? []} value={run.id} onChange={setExecutionId} />
        ) : (
          <span>{overview.project.description}</span>
        )}
        <Link className="btn primary" to={root + 'executions' + suffix}>
          <Icon name="play" />
          View executions
        </Link>
      </div>
      {overview.latest_execution && (
        <Link className="textLink" to={root + 'executions?run=' + overview.latest_execution.id}>
          Latest execution · {human(overview.latest_execution.status)} ·{' '}
          {overview.latest_execution.stage} · v{overview.latest_execution.config_version} →
        </Link>
      )}
      <div className="stats">
        <Stat label="Sources" value={overview.sources} />
        <Stat label="Executions" value={runs.data?.length ?? overview.executions} />
        <Stat label="Run configuration" value={run ? 'v' + run.config_version : '—'} />
        <Stat label="Processed records" value={records.data?.total ?? '—'} />
      </div>
      <ErrorBox error={runs.error || detail.error || records.error} />
      {!run && !runs.isLoading && (
        <Empty>
          Check{' '}
          <Link className="textLink" to={root + 'configuration'}>
            configuration and sources
          </Link>
          , then launch your first execution.
        </Empty>
      )}
      {run && (
        <div className="columns reverse">
          <Card
            title="Competitor comparison"
            actions={
              <Link className="textLink" to={root + 'data' + suffix}>
                Explore data →
              </Link>
            }
          >
            <p>
              Processed records by competitor
              {records.data && records.data.total > records.data.items.length
                ? ' · first ' + records.data.items.length + ' only'
                : ''}
            </p>
            {groups.map(([name, n]) => (
              <div className="bar" key={name}>
                <span>{name}</span>
                <div>
                  <i style={{ width: (n / groups[0][1]) * 100 + '%' }} />
                </div>
                <b>{n}</b>
              </div>
            ))}
            {!groups.length && (
              <Empty>
                {active(run)
                  ? 'Collection is in progress.'
                  : records.isLoading
                    ? 'Loading records…'
                    : 'No processed records for this execution.'}
              </Empty>
            )}
          </Card>
          <Card title="Alerts">
            {alerts.length ? (
              alerts.map((a, i) => (
                <p key={i} className="notice">
                  {a}
                </p>
              ))
            ) : (
              <p>{active(run) ? 'Checking records…' : 'No alerts reported for this execution.'}</p>
            )}
            <Link className="textLink" to={root + 'reports' + suffix}>
              View reports →
            </Link>
          </Card>
        </div>
      )}
      {run && (
        <Card
          title="Intelligence analysis"
          actions={
            <Link className="textLink" to={root + 'analysis' + suffix}>
              Open analysis →
            </Link>
          }
        >
          <p>
            Execution {run.id.slice(0, 8)} · {human(run.status)} · configuration v
            {run.config_version}
          </p>
        </Card>
      )}
    </div>
  )
}
