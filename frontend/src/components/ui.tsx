import { useState, type ReactNode, type ComponentProps } from 'react'

type Content = { children?: ReactNode; className?: string }
export function Button({
  variant = 'primary',
  className = '',
  ...props
}: ComponentProps<'button'> & { variant?: 'primary' | 'secondary' | 'danger' | 'ghost' }) {
  return <button type="button" className={'btn ' + variant + ' ' + className} {...props} />
}
export function Field({ label, hint, children }: Content & { label: string; hint?: string }) {
  return (
    <label className="field">
      {label}
      {children}
      {hint && <small>{hint}</small>}
    </label>
  )
}
export function Input(p: ComponentProps<'input'>) {
  return <input {...p} />
}
export function Select(p: ComponentProps<'select'>) {
  return <select {...p} />
}
export function Textarea(p: ComponentProps<'textarea'>) {
  return <textarea {...p} />
}
export function Card({
  title,
  actions,
  children,
  className = '',
}: Content & { title?: ReactNode; actions?: ReactNode }) {
  return (
    <section className={'panel ' + className}>
      {(title || actions) && (
        <div className="row between panelTitle">
          <h2>{title}</h2>
          {actions}
        </div>
      )}
      {children}
    </section>
  )
}
export function Table({ head, children }: Content & { head: ReactNode[] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {head.map((h, i) => (
              <th key={i}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  )
}
export const human = (s?: string | null) => s?.replaceAll('_', ' ') || '—'
export function Badge({ value }: { value?: string | null }) {
  return <span className={'badge ' + value}>{human(value)}</span>
}
export function Stat({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <div className="stat">
      <small>{label}</small>
      <strong>{value}</strong>
      {sub && <small>{sub}</small>}
    </div>
  )
}
export function Empty({ children }: Content) {
  return <div className="empty">{children}</div>
}
export function ErrorBox({ error }: { error: unknown }) {
  return error ? (
    <div className="error" role="alert">
      {(error as Error).message || String(error)}
    </div>
  ) : null
}
export const fmtDate = (d?: string | null) =>
  d ? new Date(d).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' }) : '—'
export const fmtNum = (n?: number | null) =>
  n?.toLocaleString('en-GB', { maximumFractionDigits: 2 }) ?? '—'

export function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  async function run(action: () => Promise<void>) {
    if (busy) return
    setBusy(true)
    setError(null)
    try {
      await action()
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, run, setError }
}

const shapes = {
  plus: 'M12 5v14M5 12h14',
  arrow: 'M5 12h14m-6-6 6 6-6 6',
  folder: 'M3 7V5h7l2 2h9v12H3V7Zm0 3h18',
  logout: 'M10 4H4v16h6m5-13 5 5-5 5M9 12h11',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6',
  grid: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  list: 'M4 5h16M4 12h16M4 19h16',
  gallery: 'M7 4h10v16H7zM3 6v12M21 6v12',
  diagonal: 'M5 19 19 5M5 5h14v14',
  check: 'm4 12 5 5L20 6',
  clock: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM12 7v5l3 2',
  back: 'M19 12H5m6-6-6 6 6 6',
  play: 'M6 4v16l13-8Z',
  phone: 'M7 2h10v20H7zM11 18h2',
  laptop: 'M4 5h16v12H4zM2 20h20',
  bag: 'M5 8h14l2 13H3zM9 10V6a3 3 0 0 1 6 0v4',
  signal: 'M3 19v-2m6 2v-7m6 7V8m6 11V4',
  cup: 'M3 6h14v7a6 6 0 0 1-6 6H9a6 6 0 0 1-6-6zM17 8h2a3 3 0 0 1 0 6h-2M5 22h10',
  layers: 'm2 8 10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5',
}
export function Icon({ name, size = 18 }: { name: keyof typeof shapes; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={shapes[name]} />
    </svg>
  )
}
export function Brand() {
  return (
    <span className="brand">
      <svg
        width="34"
        height="34"
        viewBox="0 0 36 36"
        fill="none"
        stroke="currentColor"
        strokeWidth="3.2"
        aria-hidden="true"
      >
        {Array.from({ length: 15 }, (_, i) => (
          <path key={i} d="M17 12 22 1" transform={`rotate(${i * 24} 18 18)`} strokeWidth="3.3" />
        ))}
      </svg>
      Sentinelle
    </span>
  )
}
