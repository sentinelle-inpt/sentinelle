// Local SQLite file. Server only.
import { mkdirSync } from "node:fs";
import { dirname } from "node:path";
import { DatabaseSync } from "node:sqlite";

const SCHEMA = `
CREATE TABLE IF NOT EXISTS user (
  id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, password TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS session (
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES user(id), expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS business (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES user(id), name TEXT NOT NULL, website TEXT NOT NULL, category TEXT NOT NULL,
  country TEXT NOT NULL, language TEXT NOT NULL, max_pages INTEGER NOT NULL,
  confirmed_at TEXT, updated_at TEXT NOT NULL, UNIQUE (user_id, website));
CREATE TABLE IF NOT EXISTS aspect (
  id INTEGER PRIMARY KEY, business_id INTEGER NOT NULL REFERENCES business(id), position INTEGER NOT NULL,
  text TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
  question TEXT, value_type TEXT, unit TEXT, page_kinds TEXT, UNIQUE (business_id, text));
CREATE TABLE IF NOT EXISTS job (
  id INTEGER PRIMARY KEY, business_id INTEGER NOT NULL REFERENCES business(id), kind TEXT NOT NULL,
  status TEXT NOT NULL, step TEXT NOT NULL, error TEXT, pid INTEGER NOT NULL, started_at TEXT NOT NULL, finished_at TEXT);
CREATE TABLE IF NOT EXISTS problem (
  id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES job(id), at TEXT NOT NULL, message TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS page (
  id INTEGER PRIMARY KEY, business_id INTEGER NOT NULL REFERENCES business(id), job_id INTEGER NOT NULL REFERENCES job(id),
  target_id INTEGER REFERENCES target(id), url TEXT NOT NULL, title TEXT, status_code INTEGER,
  markdown TEXT NOT NULL, error TEXT, scraped_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS competitor (
  id INTEGER PRIMARY KEY, business_id INTEGER NOT NULL REFERENCES business(id), host TEXT NOT NULL, url TEXT NOT NULL,
  name TEXT NOT NULL, source TEXT NOT NULL, status TEXT NOT NULL, reason TEXT, quote TEXT, page_id INTEGER REFERENCES page(id),
  UNIQUE (business_id, host));
-- A scan is 1 snapshot. Its targets are the companies read (mine first), as they were at that time.
CREATE TABLE IF NOT EXISTS scan (
  id INTEGER PRIMARY KEY, business_id INTEGER NOT NULL REFERENCES business(id), started_at TEXT NOT NULL,
  finished_at TEXT, insight_error TEXT);
CREATE TABLE IF NOT EXISTS target (
  id INTEGER PRIMARY KEY, scan_id INTEGER NOT NULL REFERENCES scan(id), mine INTEGER NOT NULL, name TEXT NOT NULL,
  host TEXT NOT NULL, url TEXT NOT NULL, urls TEXT, status TEXT NOT NULL DEFAULT 'waiting', error TEXT);
CREATE TABLE IF NOT EXISTS answer (
  id INTEGER PRIMARY KEY, target_id INTEGER NOT NULL REFERENCES target(id), aspect_id INTEGER NOT NULL REFERENCES aspect(id),
  definition TEXT NOT NULL, status TEXT NOT NULL, pages_checked INTEGER NOT NULL, note TEXT, UNIQUE (target_id, aspect_id));
CREATE TABLE IF NOT EXISTS value (
  id INTEGER PRIMARY KEY, answer_id INTEGER NOT NULL REFERENCES answer(id), page_id INTEGER NOT NULL REFERENCES page(id),
  label TEXT, value TEXT NOT NULL, amount REAL, currency TEXT, period TEXT, unit TEXT, quote TEXT NOT NULL,
  comparable REAL, comparable_unit TEXT);
CREATE TABLE IF NOT EXISTS insight (
  id INTEGER PRIMARY KEY, scan_id INTEGER NOT NULL REFERENCES scan(id), text TEXT NOT NULL, value_ids TEXT NOT NULL);
`;

// Columns added after the first version. A database made before them gets them when it is opened.
const ADDED = [
  ["business", "auto_scan", "INTEGER NOT NULL DEFAULT 0"], // 1: scan again every week
  ["insight", "kind", "TEXT NOT NULL DEFAULT 'insight'"], // or 'action'
] as const;

const store = globalThis as unknown as { appDb?: DatabaseSync };

export function db(): DatabaseSync {
  if (!store.appDb) {
    const file = process.env.APP_DB ?? "data/app.db";
    mkdirSync(dirname(file), { recursive: true });
    const d = new DatabaseSync(file);
    d.exec("PRAGMA journal_mode = WAL; PRAGMA foreign_keys = ON;");
    d.exec(SCHEMA);
    for (const [table, column, type] of ADDED) {
      if (!d.prepare(`PRAGMA table_info(${table})`).all().some((c) => c.name === column)) d.exec(`ALTER TABLE ${table} ADD COLUMN ${column} ${type}`);
    }
    store.appDb = d;
  }
  return store.appDb;
}

export const now = () => new Date().toISOString();

export type Business = { id: number; name: string; website: string; category: string; country: string; language: string; max_pages: number; confirmed_at: string | null; auto_scan: number };
export type Aspect = { id: number; text: string; question: string | null; value_type: string | null; unit: string | null; page_kinds: string | null };
export type Job = { id: number; kind: string; status: "running" | "done" | "failed"; step: string; error: string | null; pid: number };
export type Competitor = { id: number; host: string; url: string; name: string; source: "you" | "search"; status: "proposed" | "confirmed" | "removed" | "rejected"; reason: string | null; quote: string | null };

export const all = <T>(sql: string, ...args: (string | number)[]) => db().prepare(sql).all(...args).map((r) => ({ ...r })) as T[];

export const currentBusiness = (userId: number): Business | undefined => all<Business>("SELECT * FROM business WHERE user_id = ? ORDER BY updated_at DESC LIMIT 1", userId)[0];
export const aspectsOf = (businessId: number) => all<Aspect>("SELECT id, text, question, value_type, unit, page_kinds FROM aspect WHERE business_id = ? AND active = 1 ORDER BY position", businessId);
export const competitorsOf = (businessId: number) => all<Competitor>("SELECT id, host, url, name, source, status, reason, quote FROM competitor WHERE business_id = ? ORDER BY id", businessId);
export const problemsOf = (jobId: number) => all<{ id: number; message: string }>("SELECT id, message FROM problem WHERE job_id = ? ORDER BY id", jobId);

export type JobKind = "setup" | "scan";

export function latestJob(businessId: number, kind: JobKind): Job | undefined {
  const job = all<Job>("SELECT * FROM job WHERE business_id = ? AND kind = ? ORDER BY id DESC LIMIT 1", businessId, kind)[0];
  if (job?.status === "running" && job.pid !== process.pid) {
    // The server that ran it is gone.
    const error = `The app was stopped during this step: ${job.step}`;
    db().prepare("UPDATE job SET status = 'failed', error = ?, finished_at = ? WHERE id = ?").run(error, now(), job.id);
    return { ...job, status: "failed", error };
  }
  return job;
}
