import type { SourceIn } from '../../api/client'
import { Field } from '../../components/ui'
import type { blank } from './model'
export default function SourceFields({
  entry,
  edit,
}: {
  entry: typeof blank
  edit: (value: typeof blank) => void
}) {
  return (
    <>
      {' '}
      <div className="pair">
        <Field label="Source name">
          <input
            value={entry.name}
            placeholder="Novatel"
            onChange={(e) => edit({ ...entry, name: e.target.value })}
          />
        </Field>
        <Field label="Competitor">
          <input
            value={entry.competitor}
            onChange={(e) => edit({ ...entry, competitor: e.target.value })}
          />
        </Field>
        <Field label="Source URL">
          <input
            type="url"
            value={entry.url}
            placeholder="https://example.com/products"
            onChange={(e) => edit({ ...entry, url: e.target.value })}
          />
        </Field>
        <Field label="Source type">
          <select
            value={entry.source_type}
            onChange={(e) =>
              edit({ ...entry, source_type: e.target.value as SourceIn['source_type'] })
            }
          >
            <option value="static_page">Static page</option>
            <option value="dynamic_page">JavaScript page</option>
            <option value="api">JSON API</option>
            <option value="rss_feed">RSS feed</option>
          </select>
        </Field>
      </div>
      {entry.source_type === 'dynamic_page' && (
        <Field label="Wait for selector">
          <input
            value={entry.wait_for}
            onChange={(e) => edit({ ...entry, wait_for: e.target.value })}
          />
        </Field>
      )}
      {entry.source_type !== 'rss_feed' && (
        <details>
          <summary>Extraction schema (JSON)</summary>
          <textarea
            aria-label="Extraction schema"
            rows={8}
            value={entry.schema}
            onChange={(e) => edit({ ...entry, schema: e.target.value })}
          />
        </details>
      )}
    </>
  )
}
