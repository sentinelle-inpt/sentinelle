import type { Execution } from '../../api/client'
import { fmtDate, human } from '../../components/ui'
export default function ExecutionPicker({
  list,
  value,
  onChange,
}: {
  list: Execution[]
  value?: string
  onChange: (id: string) => void
}) {
  return (
    <label className="row picker">
      Execution
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {list.map((r) => (
          <option key={r.id} value={r.id}>
            {fmtDate(r.created_at)} · v{r.config_version} · {human(r.status)} · {r.id.slice(0, 8)}
          </option>
        ))}
      </select>
    </label>
  )
}
