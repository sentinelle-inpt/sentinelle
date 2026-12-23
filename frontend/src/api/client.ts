import type { components } from './schema'

export type S = components['schemas']
export type Project = S['ProjectOut']
export type Config = S['ConfigOut']
export type ConfigSettings = S['ProjectConfig']
export type Source = S['SourceOut']
export type SourceIn = S['SourceIn']
export type Execution = S['ExecutionOut']
export type ExecutionDetail = S['ExecutionDetail']
export type Task = S['TaskOut']
export type Overview = S['OverviewOut']
export type RawRecord = S['RawRecordOut']
export type ProcessedRecord = S['ProcessedRecordOut']
export type AnalysisResult = S['AnalysisResultOut']
export type Report = S['ReportOut']
export type Page<T> = { items: T[]; total: number }

const key = 'sentinelle.m2.session'
export const token = {
  get: () => sessionStorage.getItem(key),
  set: (value: string | null) =>
    value ? sessionStorage.setItem(key, value) : sessionStorage.removeItem(key),
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public details: string[] = [],
  ) {
    super([message, ...details].join(' '))
  }
}

async function send(method: string, path: string, payload?: unknown) {
  if (!path.startsWith('/api/')) throw new Error('Expected a local API path.')
  const headers = new Headers()
  const auth = ['/api/auth/login', '/api/auth/register', '/api/health'].includes(path)
    ? null
    : token.get()
  if (auth) headers.set('Authorization', 'Bearer ' + auth)
  const isForm = payload instanceof URLSearchParams
  if (!isForm && payload !== undefined) headers.set('Content-Type', 'application/json')
  let response: Response
  try {
    response = await fetch(path, {
      method,
      headers,
      body: isForm ? payload : JSON.stringify(payload),
    })
  } catch {
    throw new Error('Cannot reach Sentinelle. Check the API connection and try again.')
  }
  if (response.ok) return response
  if (response.status === 401 && auth && token.get() === auth) {
    token.set(null)
    location.replace('/login')
  }
  const detail = (await response.json().catch(() => null))?.detail
  const fallback =
    response.status >= 500
      ? 'The server could not complete this request.'
      : 'Request failed (' + response.status + ').'
  if (Array.isArray(detail))
    throw new ApiError(
      response.status,
      'Check your entries.',
      detail.map((d) => d.msg),
    )
  throw new ApiError(
    response.status,
    typeof detail === 'string' ? detail : detail?.message || fallback,
    detail?.errors,
  )
}

function request(method: string) {
  return async <T = void>(path: string, payload?: unknown): Promise<T> => {
    const response = await send(method, path, payload)
    return response.status === 204 ? (undefined as T) : response.json()
  }
}
export const api = {
  get: request('GET'),
  post: request('POST'),
  put: request('PUT'),
  patch: request('PATCH'),
  del: request('DELETE'),
  login: (username: string, password: string) =>
    api.post<S['TokenOut']>('/api/auth/login', new URLSearchParams({ username, password })),
}

export async function fetchBlob(path: string) {
  return (await send('GET', path)).blob()
}
export async function downloadFile(path: string, filename: string) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(await fetchBlob(path))
  link.download = filename
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 30000)
}
