import SourceFields from '../wizard/SourceFields'
import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type S, type Project, type Config, type Source } from '../../api/client'
import {
  Button,
  Badge,
  Card,
  Field,
  ErrorBox,
  Table,
  Empty,
  fmtDate,
  human,
  useAction,
} from '../../components/ui'
import { blank, parseSource, options, split } from '../wizard/model'

export default function ConfigTab({ projectId }: { projectId: string }) {
  const cache = useQueryClient()
  const path = '/api/projects/' + projectId
  const configs = useQuery({
    queryKey: ['configs', projectId],
    queryFn: () => api.get<Config[]>(path + '/configs'),
  })
  const sources = useQuery({
    queryKey: ['sources', projectId],
    queryFn: () => api.get<Source[]>(path + '/sources'),
  })
  const [entry, edit] = useState(blank)
  const [valid, setValid] = useState(false)
  const project = useQuery({
    queryKey: ['project', projectId],
    queryFn: () => api.get<Project>(path),
  })
  const config = useQuery({
    queryKey: ['config', projectId],
    queryFn: () => api.get<Config>(path + '/config'),
  })
  const action = useAction()
  const versions = configs.data?.slice().sort((a, b) => b.version - a.version)
  const current = config.data?.settings
  const scope = current?.collection
  async function refresh() {
    setValid(false)
    void cache.invalidateQueries({ queryKey: ['projects'] })
    await Promise.all(
      ['project', 'config', 'configs', 'sources', 'overview'].map((key) =>
        cache.invalidateQueries({ queryKey: [key, projectId] }),
      ),
    )
  }
  return (
    <div className="stack">
      <ErrorBox
        error={action.error || project.error || config.error || configs.error || sources.error}
      />
      {project.data && (
        <Card title="Project details">
          <form
            className="stack"
            key={project.data.updated_at}
            onSubmit={(event) => {
              event.preventDefault()
              const fields = new FormData(event.currentTarget)
              const patch: S['ProjectPatch'] = {
                name: String(fields.get('name')).trim(),
                description: String(fields.get('description')),
                industry: String(fields.get('industry')),
                status: String(fields.get('status')),
              }
              action.run(async () => {
                if (!patch.name || patch.name.length < 2)
                  throw Error('Use at least two characters for the project name.')
                await api.patch(path, patch)
                await refresh()
              })
            }}
          >
            <div className="pair">
              <Field label="Project name">
                <input
                  name="name"
                  required
                  minLength={2}
                  maxLength={160}
                  defaultValue={project.data.name}
                />
              </Field>
              <Field label="Industry">
                <input name="industry" defaultValue={project.data.industry} />
              </Field>
              <Field label="Description">
                <input name="description" defaultValue={project.data.description} />
              </Field>
              <Field label="Project status">
                <select name="status" defaultValue={project.data.status}>
                  {['draft', 'active', 'archived'].map((v) => (
                    <option key={v} value={v}>
                      {human(v)}
                    </option>
                  ))}
                </select>
              </Field>
            </div>
            <div>
              <Button type="submit" disabled={action.busy}>
                Save details
              </Button>
            </div>
          </form>
        </Card>
      )}
      <div className="columns reverse">
        <Card title="Current configuration">
          {current && (
            <form
              key={config.data?.version}
              className="stack"
              onSubmit={(event) => {
                event.preventDefault()
                const form = new FormData(event.currentTarget)
                const get = (name: string) => String(form.get(name) ?? '').trim()
                const modules = form.getAll('module') as S['AnalysisType'][]
                action.run(async () => {
                  if (!modules.length) throw Error('Select at least one analysis.')
                  const settings: S['ProjectConfig'] = {
                    ...current,
                    objective: get('objective'),
                    analysis: {
                      ...current.analysis,
                      modules,
                      currency: get('currency').toUpperCase(),
                    },
                    collection: {
                      ...scope,
                      topics: split(get('topics')),
                      keywords: split(get('keywords')),
                      language: get('language') || null,
                      geography: get('geography') || null,
                      time_range_days: Number(get('days')) || null,
                      max_items_per_source: Number(get('maximum')),
                    },
                  }
                  await api.put(path + '/config', settings)
                  await refresh()
                })
              }}
            >
              <Field
                label="Business objective"
                hint="Earlier runs keep their original configuration."
              >
                <textarea rows={3} name="objective" defaultValue={current.objective} />
              </Field>
              <fieldset>
                <legend>Analyses</legend>
                {Object.entries(options).map(([value, title]) => (
                  <label key={value} className="choice">
                    <input
                      type="checkbox"
                      name="module"
                      value={value}
                      defaultChecked={current.analysis?.modules?.includes(
                        value as S['AnalysisType'],
                      )}
                    />
                    {title}
                  </label>
                ))}
              </fieldset>
              <Field label="Topics (comma-separated)">
                <input name="topics" defaultValue={scope?.topics?.join(', ')} />
              </Field>
              <Field label="Keywords (comma-separated)">
                <input name="keywords" defaultValue={scope?.keywords?.join(', ')} />
              </Field>
              <div className="pair">
                <Field label="Region">
                  <input name="geography" defaultValue={scope?.geography ?? ''} />
                </Field>
                <Field label="Language">
                  <input name="language" defaultValue={scope?.language ?? ''} />
                </Field>
                <Field label="Time range (days)">
                  <input
                    name="days"
                    type="number"
                    min={1}
                    defaultValue={scope?.time_range_days ?? ''}
                  />
                </Field>
                <Field label="Maximum items per source">
                  <input
                    name="maximum"
                    type="number"
                    required
                    min={1}
                    defaultValue={scope?.max_items_per_source ?? 200}
                  />
                </Field>
                <Field label="Currency">
                  <input
                    name="currency"
                    required
                    pattern="[a-zA-Z]{3}"
                    defaultValue={current.analysis?.currency ?? 'MAD'}
                  />
                </Field>
              </div>
              <Button type="submit" disabled={action.busy}>
                Save as new version
              </Button>
            </form>
          )}
        </Card>
        <Card title="Version history">
          {versions?.map((c) => (
            <details key={c.id}>
              <summary>
                v{c.version} · {fmtDate(c.created_at)}
              </summary>
              <pre>{JSON.stringify(c.settings, null, 2)}</pre>
            </details>
          ))}
        </Card>
      </div>
      <Card title="Sources">
        {sources.data?.length ? (
          <Table head={['Name', 'Competitor', 'Type', 'URL', 'Status', '']}>
            {sources.data.map((s) => (
              <tr key={s.id}>
                <td>{s.name}</td>
                <td>{s.competitor || '—'}</td>
                <td>{human(s.source_type)}</td>
                <td>{s.url}</td>
                <td>
                  <Badge value={s.status} />
                </td>
                <td>
                  <Button
                    variant="danger"
                    disabled={action.busy}
                    onClick={() => {
                      if (confirm('Remove ' + s.name + ' from this project?'))
                        action.run(async () => {
                          await api.del(path + '/sources/' + s.id)
                          await refresh()
                        })
                    }}
                  >
                    Remove
                  </Button>
                </td>
              </tr>
            ))}
          </Table>
        ) : (
          <Empty>No sources added yet.</Empty>
        )}
        <details>
          <summary>Add a source</summary>
          <div className="stack">
            <SourceFields entry={entry} edit={edit} />
            <Button
              disabled={action.busy}
              onClick={() =>
                action.run(async () => {
                  await api.post(path + '/sources', parseSource(entry))
                  edit(blank)
                  await refresh()
                })
              }
            >
              Add source
            </Button>
          </div>
        </details>
        <Button
          variant="secondary"
          disabled={action.busy}
          onClick={() =>
            action.run(async () => {
              setValid(false)
              const check = await api.post<S['ValidationOut']>(path + '/validate')
              if (!check.valid) throw Error(check.errors.join(' ') || 'Check project settings.')
              setValid(true)
            })
          }
        >
          Validate saved project
        </Button>
        {valid && <p role="status">Ready to launch.</p>}
      </Card>
    </div>
  )
}
