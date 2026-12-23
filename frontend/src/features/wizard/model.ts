import { api, type SourceIn, type S, type Project, type Execution } from '../../api/client'

export const options = {
  competitor_comparison: 'Competitor comparison',
  price_monitoring: 'Price monitoring',
  swot: 'SWOT analysis',
  trend_detection: 'News trends',
} satisfies Record<S['AnalysisType'], string>
export const split = (value: string) => [
  ...new Set(
    value
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean),
  ),
]
export const schema = JSON.stringify(
  {
    baseSelector: 'div.product-card',
    fields: [
      { name: 'title', selector: 'h3', type: 'text' },
      { name: 'price', selector: '.price', type: 'text' },
      { name: 'availability', selector: '.stock', type: 'text' },
    ],
  },
  null,
  2,
)
export const blank = {
  name: '',
  url: '',
  competitor: '',
  source_type: 'static_page' as SourceIn['source_type'],
  schema,
  wait_for: '',
}
export function parseSource(entry: typeof blank): SourceIn {
  const { name, url, competitor, source_type, wait_for } = entry
  if (!name.trim() || !/^https?:\/\//i.test(url.trim()) || !URL.canParse(url.trim()))
    throw Error('Enter a source name and a valid HTTP or HTTPS address.')
  let extraction_schema = null
  if (source_type !== 'rss_feed' && entry.schema.trim()) {
    try {
      extraction_schema = JSON.parse(entry.schema)
    } catch {
      throw Error('Check the JSON syntax in the extraction schema.')
    }
    if (
      !extraction_schema ||
      typeof extraction_schema !== 'object' ||
      Array.isArray(extraction_schema)
    )
      throw Error('Use a JSON object for the extraction schema.')
  }
  return {
    name: name.trim(),
    url: url.trim(),
    competitor: competitor.trim() || null,
    source_type,
    extraction_schema,
    wait_for: source_type === 'dynamic_page' ? wait_for.trim() || null : null,
  }
}

// Keep a checkpoint after each accepted POST so retries can resume a partial save.
export type Checkpoint = { project?: Project; added: number }
export async function persist(
  progress: Checkpoint,
  input: S['ProjectIn'],
  sources: SourceIn[],
  launch: boolean,
) {
  const project = (progress.project ??= await api.post<Project>('/api/projects', input))
  const base = '/api/projects/' + project.id
  while (progress.added < sources.length) {
    await api.post(base + '/sources', sources[progress.added])
    progress.added++
  }
  if (!launch) return { project }
  const check = await api.post<S['ValidationOut']>(base + '/validate')
  if (!check.valid) throw Error(check.errors.join(' ') || 'Configuration needs changes.')
  const execution = await api.post<Execution>(base + '/executions')
  return { project, execution }
}
