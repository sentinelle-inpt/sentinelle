// Standalone readers for the published API. The team can plug in M6's richer visualizations.
import { useQuery } from '@tanstack/react-query'
import { api, downloadFile, type AnalysisResult, type Report } from '../../api/client'
import {
  Button,
  Card,
  Empty,
  ErrorBox,
  human,
  fmtDate,
  useAction,
  Table,
} from '../../components/ui'
import type { ReactNode } from 'react'
import { active, pickExecution, useExecutions } from '../executions/useExecutions'
import ExecutionPicker from '../executions/ExecutionPicker'
import type { TabProps } from './ProjectPage'

export function AnalysisTab(props: TabProps) {
  return <Results {...props} reports={false} />
}
export function ReportsTab(props: TabProps) {
  return <Results {...props} reports />
}

const titles: Record<string, string> = {
  competitor_comparison: 'Competitor comparison',
  swot: 'SWOT analysis',
  price_monitoring: 'Price monitoring',
  trend_detection: 'News trends',
}
function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

// Analysis payloads are open-ended in the supplied schema. Preserve fields from new modules.
function display(value: unknown, level = 0): ReactNode {
  if (value == null || value === '') return '—'
  if (typeof value !== 'object') return String(value)
  if (level > 3) return <pre>{JSON.stringify(value, null, 2)}</pre>
  if (Array.isArray(value)) {
    if (!value.length) return '—'
    if (value.every(isRecord)) {
      const keys = Array.from(new Set(value.flatMap((item) => Object.keys(item))))
      return (
        <Table head={keys.map(human)}>
          {value.map((item, i) => (
            <tr key={i}>
              {keys.map((k) => (
                <td key={k}>{display(item[k], level + 1)}</td>
              ))}
            </tr>
          ))}
        </Table>
      )
    }
    return (
      <ul className="insights">
        {value.map((item, i) => (
          <li key={i}>{display(item, level + 1)}</li>
        ))}
      </ul>
    )
  }
  return (
    <dl>
      {Object.entries(value).map(([key, item]) => (
        <div key={key}>
          <dt>{human(key)}</dt>
          <dd>{display(item, level + 1)}</dd>
        </div>
      ))}
    </dl>
  )
}

function AnalysisCard({ result }: { result: AnalysisResult }) {
  const entries = Object.entries(result.payload)
  const findings = result.payload.findings
  const swot =
    result.analysis_type === 'swot' &&
    entries.length === 4 &&
    entries.every(([key]) => /^(strengths|weaknesses|opportunities|threats)$/i.test(key))
  return (
    <Card
      title={titles[result.analysis_type] ?? human(result.analysis_type)}
      actions={<small>Configuration v{result.config_version}</small>}
    >
      {(!Array.isArray(findings) || !findings.some((f) => isRecord(f) && f.confidence)) && (
        <p>Confidence unavailable</p>
      )}
      {(!Array.isArray(result.payload.limitations) || !result.payload.limitations.length) && (
        <p>No limitations reported.</p>
      )}
      {swot ? (
        <div className="pair swot">
          {entries.map(([key, value]) => (
            <div key={key} className={key.toLowerCase()}>
              <h3>{key}</h3>
              {display(value)}
            </div>
          ))}
        </div>
      ) : entries.length ? (
        display(result.payload)
      ) : (
        <Empty>No findings returned.</Empty>
      )}
    </Card>
  )
}

function Results({
  projectId,
  executionId,
  setExecutionId,
  reports,
}: TabProps & { reports: boolean }) {
  const list = useExecutions(projectId)
  const run = pickExecution(list.data, executionId)
  const path = '/api/executions/' + run?.id
  const ready = !!run && !active(run)
  const analysis = useQuery({
    queryKey: ['analysis', run?.id],
    enabled: ready && !reports,
    queryFn: () => api.get<AnalysisResult[]>(path + '/results'),
  })
  const files = useQuery({
    queryKey: ['reports', run?.id],
    enabled: ready && reports,
    queryFn: () => api.get<Report[]>(path + '/reports'),
  })
  const action = useAction()
  const result = reports ? files : analysis
  if (list.error) return <ErrorBox error={list.error} />
  if (!run) return <Empty>{list.isLoading ? 'Loading…' : 'No executions yet.'}</Empty>
  return (
    <div className="stack">
      <ExecutionPicker list={list.data ?? []} value={run.id} onChange={setExecutionId} />
      <ErrorBox error={result.error || action.error} />
      {!ready ? (
        <Empty>Waiting for this execution to finish.</Empty>
      ) : result.isLoading ? (
        <p>Loading…</p>
      ) : !result.data?.length ? (
        <Empty>No {reports ? 'reports' : 'analysis results'} available for this run.</Empty>
      ) : reports ? (
        files.data?.map((f) => (
          <Card
            key={f.id}
            title={f.format.toUpperCase() + ' report'}
            actions={
              <Button
                disabled={action.busy}
                onClick={() =>
                  action.run(() =>
                    downloadFile(
                      path + '/reports/' + f.id + '/download',
                      'Sentinelle-' + run.id.slice(0, 8) + '.' + f.format.toLowerCase(),
                    ),
                  )
                }
              >
                Download
              </Button>
            }
          >
            <p>
              {fmtDate(f.created_at)} · configuration v{run.config_version}
            </p>
          </Card>
        ))
      ) : (
        analysis.data?.map((a) => <AnalysisCard key={a.id} result={a} />)
      )}
    </div>
  )
}
