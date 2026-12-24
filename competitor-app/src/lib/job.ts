// Background work inside the server process, with its progress and problems saved as it goes.
import { db, latestJob, now, type JobKind } from "./db.ts";

export type JobContext = { jobId: number; step: (text: string) => void; problem: (message: string) => void };

export const isBusy = (businessId: number) => (["setup", "scan"] as const).some((k) => latestJob(businessId, k)?.status === "running");

/** Starts the work unless this business already has some running. */
export function startJob(businessId: number, kind: JobKind, work: (job: JobContext) => Promise<void>): boolean {
  if (isBusy(businessId)) return false;
  const { lastInsertRowid } = db().prepare("INSERT INTO job (business_id, kind, status, step, pid, started_at) VALUES (?, ?, 'running', 'Starting…', ?, ?)")
    .run(businessId, kind, process.pid, now());
  const jobId = Number(lastInsertRowid);
  const end = (status: string, error: string | null) => db().prepare("UPDATE job SET status = ?, error = ?, finished_at = ? WHERE id = ?").run(status, error, now(), jobId);
  work({
    jobId,
    step: (text) => db().prepare("UPDATE job SET step = ? WHERE id = ?").run(text, jobId),
    problem: (message) => db().prepare("INSERT INTO problem (job_id, at, message) VALUES (?, ?, ?)").run(jobId, now(), message),
  }).then(() => end("done", null), (e: unknown) => end("failed", e instanceof Error ? e.message : String(e)));
  return true;
}
