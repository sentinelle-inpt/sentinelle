import { useQueryClient } from '@tanstack/react-query'
import { api, type Execution, type S } from '../../api/client'
import {
  Button,
  Badge,
  Card,
  Empty,
  ErrorBox,
  Table,
  fmtDate,
  human,
  useAction,
  Icon,
} from '../../components/ui'
import type { TabProps } from '../projects/ProjectPage'
import { active, useExecution, useExecutions } from './useExecutions'

export default function ExecutionsTab({ projectId, executionId, setExecutionId }: TabProps) {
  const cache = useQueryClient()
  const list = useExecutions(projectId)
  const current = list.data?.find((r) => r.id === executionId) ?? list.data?.[0]
  const detail = useExecution(current?.id)
  const run = detail.data
  const action = useAction()
  async function refresh() {
    await Promise.all(
      [
        ['executions', projectId],
        ['overview', projectId],
        ['execution', current?.id],
        ['projects'],
      ].map((queryKey) => cache.invalidateQueries({ queryKey })),
    )
  }
  async function launch() {
    const path = '/api/projects/' + projectId
    const valid = await api.post<S['ValidationOut']>(path + '/validate')
    if (!valid.valid) throw Error(valid.errors.join(' ') || 'Review the project configuration.')
    const created = await api.post<Execution>(path + '/executions')
    setExecutionId(created.id)
    await refresh()
  }
  const stages = ['acquisition', 'processing', 'analysis', 'reporting', 'completed']
  return (
    <div className="columns">
      <Card title="Run history">
        <Button
          disabled={action.busy || list.data?.some(active)}
          onClick={() => action.run(launch)}
        >
          <Icon name="play" />
          Launch execution
        </Button>
        <ErrorBox error={action.error || list.error} />
        {!list.data?.length && !list.isLoading && (
          <p className="notice">No runs yet. Check your sources and launch the first execution.</p>
        )}
        {list.data?.map((e) => (
          <button
            className="history row between"
            aria-pressed={current?.id === e.id}
            key={e.id}
            onClick={() => setExecutionId(e.id)}
          >
            <span>
              {fmtDate(e.created_at)}
              <small>
                Config v{e.config_version} · {e.id.slice(0, 8)}
              </small>
            </span>
            <Badge value={e.status} />
          </button>
        ))}
      </Card>
      <div className="stack">
        <ErrorBox error={detail.error} />
        {run ? (
          <>
            <Card
              title={'Execution ' + run.id.slice(0, 8) + ' · v' + run.config_version}
              actions={
                active(run) ? (
                  <Button
                    variant="danger"
                    disabled={action.busy}
                    onClick={() =>
                      action.run(async () => {
                        await api.post('/api/executions/' + run.id + '/cancel')
                        await refresh()
                      })
                    }
                  >
                    Cancel
                  </Button>
                ) : (
                  <Badge value={run.status} />
                )
              }
            >
              <div className="pipeline">
                {stages.slice(0, 4).map((s, i) => (
                  <span
                    key={s}
                    className={
                      i < stages.indexOf(run.stage === 'done' ? 'completed' : run.stage)
                        ? 'finished'
                        : s === run.stage && active(run)
                          ? 'running'
                          : ''
                    }
                  >
                    {s}
                  </span>
                ))}
              </div>
              <ErrorBox error={run.error} />
              <Table head={['Source', 'Task', 'Connector', 'Status', 'Records', 'Notes']}>
                {run.tasks.map((t) => (
                  <tr key={t.id}>
                    <td>{t.source_name}</td>
                    <td>{human(t.task_type)}</td>
                    <td>{t.connector}</td>
                    <td>
                      <Badge value={t.status} />
                    </td>
                    <td>{t.records}</td>
                    <td>{[t.error, ...t.notes].filter(Boolean).join(' · ')}</td>
                  </tr>
                ))}
              </Table>
            </Card>
            <Card title="Agent log">
              <pre>{run.log.join('\n') || 'Waiting for the worker…'}</pre>
            </Card>
          </>
        ) : (
          <Empty>
            {current ? 'Loading execution…' : 'Execution stages and task logs will appear here.'}
          </Empty>
        )}
      </div>
    </div>
  )
}
