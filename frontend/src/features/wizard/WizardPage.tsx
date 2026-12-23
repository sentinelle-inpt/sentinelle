import SourceFields from './SourceFields'
import { useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import type { S, SourceIn } from '../../api/client'
import { Button, Card, ErrorBox, Field, Icon, useAction } from '../../components/ui'
import { options, blank, parseSource, split, persist, type Checkpoint } from './model'

const steps = [
  'Project details',
  'Objective & analyses',
  'Collection scope',
  'Add sources',
  'Review & launch',
]
const modules = Object.keys(options) as S['AnalysisType'][]

export default function WizardPage() {
  const [step, go] = useState(0)
  const [form, set] = useState({
    name: '',
    objective: '',
    description: '',
    maximum: '200',
    industry: '',
    topics: '',
    keywords: '',
    geography: 'Morocco',
    language: 'fr',
    currency: 'MAD',
    days: '',
  })
  const [selected, choose] = useState<S['AnalysisType'][]>(['competitor_comparison'])
  const [sources, update] = useState<SourceIn[]>([])
  const [entry, edit] = useState(blank)
  const progress = useRef<Checkpoint>({ added: 0 })
  const action = useAction()
  const nav = useNavigate()
  const cache = useQueryClient()
  const field = (key: keyof typeof form) => ({
    value: form[key],
    onChange: (e: { target: { value: string } }) => set({ ...form, [key]: e.target.value }),
  })
  function add() {
    const source = parseSource(entry)
    if (sources.some((s) => s.url === source.url))
      throw Error('This URL is already on your source list.')
    update([...sources, source])
    edit(blank)
  }
  function advance() {
    action.setError(null)
    if (step === 0 && form.name.trim().length < 2)
      return action.setError(Error('Use at least two characters for the project name.'))
    if (step === 2 && (!Number.isSafeInteger(Number(form.maximum)) || Number(form.maximum) < 1))
      return action.setError(Error('Enter a positive whole number of items per source.'))
    if (step === 1 && !/^[a-z]{3}$/i.test(form.currency))
      return action.setError(Error('Use a three-letter currency code, such as MAD.'))
    if (step === 3 && (entry.name || entry.url || entry.competitor)) {
      try {
        add()
      } catch (e) {
        action.setError(e)
        return
      }
    }
    go(step + 1)
    window.scrollTo(0, 0)
  }
  function save(launch: boolean) {
    action.run(async () => {
      const { name, objective, industry, topics, keywords, geography, language, currency, days } =
        form
      const input: S['ProjectIn'] = {
        name: name.trim(),
        description: form.description.trim(),
        industry: industry.trim(),
        status: 'draft',
        config: {
          objective: objective.trim(),
          analysis: { modules: selected, currency: currency.toUpperCase() },
          collection: {
            topics: split(topics),
            keywords: split(keywords),
            geography: geography.trim() || null,
            language: language || null,
            time_range_days: days ? Number(days) : null,
            max_items_per_source: Number(form.maximum),
          },
        },
      }
      try {
        const { project, execution } = await persist(progress.current, input, sources, launch)
        nav(execution ? '/projects/' + project.id + '/executions?run=' + execution.id : '/projects')
      } finally {
        void cache.invalidateQueries({ queryKey: ['projects'] })
      }
    })
  }
  const locked = !!progress.current.project
  const ready = !!form.objective.trim() && sources.length > 0
  return (
    <div className="wizard stack page">
      <Link className="back" to="/projects">
        <Icon name="back" />
        Projects
      </Link>
      <h1>New project</h1>
      <ol className="steps">
        {steps.map((s, i) => (
          <li
            key={s}
            className={i < step ? 'done' : i === step ? 'current' : ''}
            aria-current={i === step ? 'step' : undefined}
          >
            <b>{i < step ? <Icon name="check" size={16} /> : i + 1}</b>
            <span>{s}</span>
          </li>
        ))}
      </ol>
      <Card title={steps[step]} actions={<small>Step {step + 1} of 5</small>}>
        <div className="stack">
          {step === 0 && (
            <>
              <Field label="Project name">
                <input {...field('name')} maxLength={160} placeholder="Laptops Morocco" />
              </Field>
              <Field label="Description">
                <textarea rows={3} {...field('description')} />
              </Field>
              <Field label="Industry (optional)">
                <input {...field('industry')} placeholder="Consumer electronics" />
              </Field>
            </>
          )}
          {step === 1 && (
            <>
              <Field
                label="Business objective"
                hint="You can complete this later if you save a draft."
              >
                <textarea
                  rows={3}
                  {...field('objective')}
                  placeholder="Compare laptop prices and availability across Moroccan retailers."
                />
              </Field>
              <Field label="Currency">
                <input {...field('currency')} maxLength={3} />
              </Field>
              <h3>Analyses</h3>
              <div className="pair">
                {modules.map((m) => (
                  <label key={m} className="choice">
                    <input
                      type="checkbox"
                      disabled={selected.length === 1 && selected.includes(m)}
                      checked={selected.includes(m)}
                      onChange={(e) =>
                        choose(
                          e.target.checked ? [...selected, m] : selected.filter((v) => v !== m),
                        )
                      }
                    />
                    <span>
                      {options[m]}
                      <small>
                        {
                          {
                            competitor_comparison: 'Compare prices and availability',
                            price_monitoring: 'Changes since the previous run',
                            swot: 'Strengths, weaknesses, opportunities and threats',
                            trend_detection: 'Add an RSS feed for news coverage',
                          }[m]
                        }
                      </small>
                    </span>
                  </label>
                ))}
              </div>
            </>
          )}
          {step === 2 && (
            <>
              <Field label="Research topics" hint="Separate topics with commas.">
                <input
                  {...field('topics')}
                  placeholder="Pricing strategy, product range, availability"
                />
              </Field>
              <Field label="Keywords" hint="Separate search terms with commas.">
                <input {...field('keywords')} placeholder="Laptop, SSD, 16 GB" />
              </Field>
              <div className="pair">
                <Field label="Region">
                  <input {...field('geography')} placeholder="All regions" />
                </Field>
                <Field label="Language">
                  <select {...field('language')}>
                    <option value="">Any language</option>
                    <option value="fr">French</option>
                    <option value="ar">Arabic</option>
                    <option value="en">English</option>
                  </select>
                </Field>
                <Field label="Time range">
                  <select {...field('days')}>
                    <option value="">Any time</option>
                    {[7, 30, 90, 180, 365].map((n) => (
                      <option key={n} value={n}>
                        Last {n} days
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label="Maximum items per source">
                  <input type="number" min="1" {...field('maximum')} />
                </Field>
              </div>
            </>
          )}
          {step === 3 && (
            <>
              {sources.map((s, i) => (
                <div className="row between source" key={s.url}>
                  <div>
                    <b>{s.name}</b>
                    <small>{s.url}</small>
                  </div>
                  <Button variant="ghost" onClick={() => update(sources.filter((_, j) => j !== i))}>
                    Remove
                  </Button>
                </div>
              ))}
              <SourceFields entry={entry} edit={edit} />
              <div className="row">
                <Button
                  variant="secondary"
                  onClick={() => {
                    try {
                      add()
                      action.setError(null)
                    } catch (e) {
                      action.setError(e)
                    }
                  }}
                >
                  <Icon name="plus" />
                  Add source
                </Button>
                <small>Next also adds the source you entered.</small>
              </div>
            </>
          )}
          {step === 4 && (
            <>
              <dl>
                {Object.entries({
                  Project: form.name,
                  Description: form.description,
                  Industry: form.industry,
                  'Items per source': form.maximum,
                  Objective: form.objective,
                  Analyses: selected.map((m) => options[m]).join(', '),
                  Topics: form.topics,
                  Keywords: form.keywords,
                  Scope: [
                    form.geography,
                    form.language,
                    form.currency,
                    form.days && form.days + ' days',
                  ]
                    .filter(Boolean)
                    .join(' · '),
                  Sources: sources.map((s) => s.name + ' (' + s.url + ')').join(', '),
                }).map(([k, v]) => (
                  <div key={k}>
                    <dt>{k}</dt>
                    <dd>{v || '—'}</dd>
                  </div>
                ))}
              </dl>
              <p className="notice">
                {ready
                  ? 'Saving a draft collects nothing. Launch validates your configuration before starting collection.'
                  : 'Add an objective and at least one source to launch. You can save a draft now.'}
              </p>
              {locked && action.error != null && (
                <p>
                  The project was created. Retry the remaining steps or{' '}
                  <Link
                    className="textLink"
                    to={'/projects/' + progress.current.project?.id + '/configuration'}
                  >
                    open its configuration
                  </Link>
                  .
                </p>
              )}
            </>
          )}
          <ErrorBox error={action.error} />
        </div>
        <div className="row bottom">
          {step > 0 && (
            <Button
              variant="ghost"
              disabled={action.busy || locked}
              onClick={() => {
                go(step - 1)
                action.setError(null)
              }}
            >
              <Icon name="back" />
              Back
            </Button>
          )}
          <div className="spacer" />
          {step < 4 ? (
            <Button onClick={advance}>
              Next
              <Icon name="arrow" />
            </Button>
          ) : (
            <>
              <Button disabled={action.busy} variant="secondary" onClick={() => save(false)}>
                Save as draft
              </Button>
              <Button disabled={action.busy || !ready} onClick={() => save(true)}>
                Save and launch
              </Button>
            </>
          )}
        </div>
      </Card>
    </div>
  )
}
