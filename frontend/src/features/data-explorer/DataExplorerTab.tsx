import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, fetchBlob, type S } from '../../api/client'
import {
  Button,
  Badge,
  Card,
  ErrorBox,
  Empty,
  Stat,
  Table,
  human,
  fmtNum,
} from '../../components/ui'
import { active, pickExecution, useExecution, useExecutions } from '../executions/useExecutions'
import ExecutionPicker from '../executions/ExecutionPicker'
import type { TabProps } from '../projects/ProjectPage'

function Evidence({ path, close }: { path: string; close: () => void }) {
  const [text, setText] = useState<string>()
  const [src, show] = useState('')
  const [error, fail] = useState<unknown>()
  useEffect(() => {
    let cancelled = false,
      url = ''
    fetchBlob(path)
      .then(async (blob) => {
        if (blob.type.startsWith('text/')) {
          const content = await blob.text()
          if (!cancelled) setText(content)
          return
        }
        if (!cancelled) {
          url = URL.createObjectURL(blob)
          show(url)
        }
      })
      .catch(fail)
    return () => {
      cancelled = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [path])
  return (
    <dialog
      ref={(el) => {
        if (el && !el.open) el.showModal()
      }}
      onCancel={close}
    >
      <div className="row between">
        <h2>Source evidence</h2>
        <Button variant="secondary" onClick={close}>
          Close
        </Button>
      </div>
      <ErrorBox error={error} />
      {text !== undefined && (
        <pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{text}</pre>
      )}
      {src && <img src={src} alt="Captured source page" />}
    </dialog>
  )
}

export default function DataExplorerTab({ projectId, executionId, setExecutionId }: TabProps) {
  const [raw, toggle] = useState(false)
  const runs = useExecutions(projectId)
  const run = pickExecution(runs.data, executionId)
  if (runs.error) return <ErrorBox error={runs.error} />
  if (!run)
    return (
      <Empty>
        {runs.isLoading ? 'Loading executions…' : 'Launch an execution to explore its records.'}
      </Empty>
    )
  return (
    <div className="stack">
      <ExecutionPicker list={runs.data ?? []} value={run.id} onChange={setExecutionId} />
      {active(run) ? (
        <Empty>Records will be available when collection finishes.</Empty>
      ) : (
        <Records key={run.id} id={run.id} raw={raw} toggle={toggle} />
      )}
    </div>
  )
}
function Records({
  id,
  raw,
  toggle,
}: {
  id: string
  raw: boolean
  toggle: (raw: boolean) => void
}) {
  const [source, setSource] = useState('')
  const [search, find] = useState('')
  const [offset, page] = useState(0)
  const [shot, setShot] = useState('')
  const detail = useExecution(id)
  const q = detail.data?.quality
  const base = '/api/executions/' + id
  const params = '?limit=25&offset=' + offset
  const clean = useQuery({
    queryKey: ['clean', id, search, offset],
    enabled: !raw,
    queryFn: () =>
      api.get<S['ProcessedPage']>(
        base + '/processed' + params + '&search=' + encodeURIComponent(search),
      ),
  })
  const original = useQuery({
    queryKey: ['raw', id, offset, source],
    enabled: raw,
    queryFn: () =>
      api.get<S['RawPage']>(
        base + '/records' + params + (source ? '&source_id=' + encodeURIComponent(source) : ''),
      ),
  })
  const view = raw ? original : clean
  const total = view.data?.total ?? 0
  return (
    <>
      {q && (
        <div className="stats">
          <Stat label="Raw records" value={String(q.raw_records ?? '—')} />
          <Stat label="Processed" value={String(q.processed_records ?? '—')} />
          <Stat label="Duplicates removed" value={String(q.duplicates_removed ?? '—')} />
          <Stat
            label="Completeness"
            value={
              Object.entries(q.completeness ?? {})
                .map(([k, v]) => human(k) + ' ' + Math.round(Number(v) * 100) + '%')
                .join(' · ') || '—'
            }
          />
        </div>
      )}
      {Array.isArray(q?.warnings) &&
        q.warnings.map((w, i) => (
          <p key={i} className="notice">
            {String(w)}
          </p>
        ))}
      <div className="row">
        {['Processed records', 'Raw records'].map((title, i) => (
          <Button
            key={title}
            variant={raw === !!i ? 'primary' : 'secondary'}
            onClick={() => {
              toggle(!!i)
              page(0)
            }}
          >
            {title}
          </Button>
        ))}
      </div>
      <Card
        title={(raw ? 'Raw' : 'Processed') + ' records · ' + total}
        actions={
          raw ? (
            <select
              aria-label="Filter by source"
              value={source}
              onChange={(e) => {
                setSource(e.target.value)
                page(0)
              }}
            >
              <option value="">All sources</option>
              {Array.from(
                new Map(
                  detail.data?.tasks
                    .filter((t) => t.source_id)
                    .map((t) => [t.source_id, t.source_name]),
                ).entries(),
              ).map(([key, name]) => (
                <option key={key} value={key!}>
                  {name || key}
                </option>
              ))}
            </select>
          ) : (
            <input
              type="search"
              placeholder="Search records"
              aria-label="Search records"
              value={search}
              onChange={(e) => {
                find(e.target.value)
                page(0)
              }}
            />
          )
        }
      >
        <ErrorBox error={view.error || detail.error} />
        {!view.data?.items.length ? (
          <Empty>{view.isLoading ? 'Loading…' : 'No matching records.'}</Empty>
        ) : raw ? (
          <Table head={['Competitor', 'Type', 'Original fields', 'Evidence', 'Hash']}>
            {original.data?.items.map((r) => (
              <tr key={r.id}>
                <td>{r.competitor}</td>
                <td>{human(r.record_type)}</td>
                <td>
                  <code>{JSON.stringify(r.fields)}</code>
                </td>
                <td>
                  {r.raw_storage_key && (
                    <Button variant="secondary" onClick={() => setShot(r.raw_storage_key!)}>
                      HTML
                    </Button>
                  )}
                  {r.screenshot_key ? (
                    <Button variant="secondary" onClick={() => setShot(r.screenshot_key!)}>
                      Screenshot
                    </Button>
                  ) : (
                    '—'
                  )}
                </td>
                <td>{r.content_hash.slice(0, 8)}</td>
              </tr>
            ))}
          </Table>
        ) : (
          <Table
            head={[
              'Competitor',
              'Entity',
              'Price',
              'Availability',
              'Language',
              'Attributes',
              'Source',
            ]}
          >
            {clean.data?.items.map((p) => (
              <tr key={p.id}>
                <td>{p.competitor}</td>
                <td>{p.entity}</td>
                <td>{p.price == null ? '—' : fmtNum(p.price) + ' ' + (p.currency ?? '')}</td>
                <td>
                  <Badge value={p.availability} />
                </td>
                <td>{p.language}</td>
                <td>
                  {Object.entries(p.attributes)
                    .map(([k, v]) => k + ' ' + String(v))
                    .join(', ')}
                </td>
                <td>
                  {import.meta.env.MODE === 'rehearsal' ? (
                    'Sample'
                  ) : /^https?:\/\//i.test(p.source_url) ? (
                    <a className="textLink" href={p.source_url} rel="noreferrer" target="_blank">
                      Open
                    </a>
                  ) : (
                    '—'
                  )}
                </td>
              </tr>
            ))}
          </Table>
        )}
        {total > 25 && (
          <div className="row bottom">
            <Button variant="secondary" disabled={!offset} onClick={() => page(offset - 25)}>
              Previous
            </Button>
            {offset + 1}–{Math.min(offset + 25, total)} of {total}
            <Button disabled={offset + 25 >= total} onClick={() => page(offset + 25)}>
              Next
            </Button>
          </div>
        )}
      </Card>
      {shot && (
        <Evidence
          path={base + '/evidence?key=' + encodeURIComponent(shot)}
          close={() => setShot('')}
        />
      )}
    </>
  )
}
