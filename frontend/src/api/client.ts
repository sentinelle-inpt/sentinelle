// API client (owner: M2). Types come from schema.d.ts, generated from the backend:
//   npm run gen:api        (backend must be running on :8000)
import type { components } from "./schema";

export type S = components["schemas"];
export type Project = S["ProjectOut"];
export type Config = S["ConfigOut"];
export type ConfigSettings = S["ProjectConfig"];
export type Source = S["SourceOut"];
export type SourceIn = S["SourceIn"];
export type Execution = S["ExecutionOut"];
export type ExecutionDetail = S["ExecutionDetail"];
export type Task = S["TaskOut"];
export type Overview = S["OverviewOut"];
export type RawRecord = S["RawRecordOut"];
export type ProcessedRecord = S["ProcessedRecordOut"];
export type AnalysisResult = S["AnalysisResultOut"];
export type Report = S["ReportOut"];
export type User = S["UserOut"];
export type Template = S["ProjectTemplate"];
export type LlmStatus = S["LlmStatus"];
export type AgentRun = S["RunOut"];
export type AgentRunDetail = S["RunDetail"];
export type Plan = S["PlanOut"];
export type Proposal = S["ProposalOut"];
export type Schedule = S["ScheduleOut"];
export type PageChange = S["ChangeOut"];
export type SourceHealth = S["HealthOut"];
export type Credential = S["CredentialOut"];
export type DocumentFile = S["DocumentOut"];
export type Conversation = S["ConversationOut"];
export type ConversationDetail = S["ConversationDetail"];
export type ChatMessage = S["MessageOut"];
export type Vocabulary = S["Vocabulary"];
export type SemanticQuery = S["SemanticQuery"];
export type Widget = S["Widget"];
export type QueryResult = S["Result"];
export type SourceRow = S["SourceRow"];
export type Dashboard = S["DashboardOut"];
export type DashboardDetail = S["DashboardDetail"];
export type DataAnswer = S["DataAnswer"];
export type Channel = S["ChannelOut"];
export type AlertRule = S["RuleOut"];
export type AlertRuleIn = S["RuleIn"];
export type Alert = S["AlertOut"];
export type MatchReview = S["ReviewOut"];
export type Page<T> = { total: number; items: T[] };

const TOKEN_KEY = "sentinelle.token";

export const token = {
  get(): string | null {
    try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
  },
  set(value: string | null) {
    try { if (value) localStorage.setItem(TOKEN_KEY, value); else localStorage.removeItem(TOKEN_KEY); } catch { /* private mode */ }
  },
};

export class ApiError extends Error {
  constructor(public status: number, message: string, public details: string[] = []) { super(message); }
}

async function request<T>(method: string, path: string, body?: unknown, form = false): Promise<T> {
  const headers: Record<string, string> = {};
  const t = token.get();
  if (t) headers.Authorization = `Bearer ${t}`;
  let payload: BodyInit | undefined;
  if (body instanceof FormData) {
    payload = body;                                  // the browser writes the header, with its boundary
  } else if (form) {
    payload = new URLSearchParams(body as Record<string, string>);
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const res = await fetch(path, { method, headers, body: payload });
  if (res.status === 401 && t) {
    token.set(null);
    window.location.assign("/login");
  }
  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`;
    let details: string[] = [];
    try {
      const data = await res.json();
      const d = data.detail;
      if (typeof d === "string") message = d;
      else if (d?.message) { message = d.message; details = d.errors ?? []; }
      else if (Array.isArray(d)) details = d.map((e: { loc?: string[]; msg: string }) => `${e.loc?.slice(1).join(".")}: ${e.msg}`);
    } catch { /* not JSON */ }
    throw new ApiError(res.status, message, details);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export const api = {
  get: <T>(p: string) => request<T>("GET", p),
  post: <T>(p: string, b?: unknown) => request<T>("POST", p, b),
  put: <T>(p: string, b?: unknown) => request<T>("PUT", p, b),
  patch: <T>(p: string, b?: unknown) => request<T>("PATCH", p, b),
  del: (p: string) => request<void>("DELETE", p),
  login: (email: string, password: string) =>
    request<{ access_token: string }>("POST", "/api/auth/login", { username: email, password }, true),
};

/** Download a protected file (report, screenshot) with the auth header, then save or open it. */
export async function fetchBlob(path: string): Promise<Blob> {
  const t = token.get();
  const res = await fetch(path, { headers: t ? { Authorization: `Bearer ${t}` } : {} });
  if (!res.ok) throw new ApiError(res.status, "Download failed");
  return res.blob();
}

export async function downloadFile(path: string, filename: string) {
  const url = URL.createObjectURL(await fetchBlob(path));
  const a = Object.assign(document.createElement("a"), { href: url, download: filename });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
