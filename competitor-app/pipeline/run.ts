// The data pipeline: app database -> MinIO (raw text) -> checks -> Postgres (clean data).
// Every step can run again without making duplicates. Accounts and passwords are never copied.
import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { text } from "node:stream/consumers";
import { Client as Minio } from "minio";
import pg from "pg";
import { typeOf } from "../src/lib/analysis.ts";
import { productsIn } from "../src/lib/products.ts";

const VERSION = 1; // raise it when the reading of products changes: all pages are then read again from MinIO
const BUCKET = "raw-pages";
const need = (name: string) => process.env[name] || (() => { throw new Error(`${name} is missing`); })();

const minio = new Minio({ endPoint: need("MINIO_ENDPOINT"), port: Number(process.env.MINIO_PORT ?? 9000), useSSL: false, accessKey: need("MINIO_USER"), secretKey: need("MINIO_PASSWORD") });
const pool = new pg.Pool({ connectionString: need("DATABASE_URL") });
const file = need("APP_DB"), every = Number(process.env.EVERY_SECONDS ?? 0);

type Page = { id: number; target_id: number; scan_id: number; host: string; url: string; status_code: number | null; error: string | null; scraped_at: string; markdown: string };

async function run(): Promise<void> {
  const app = new DatabaseSync(file, { readOnly: true });
  const rows = <T>(sql: string) => app.prepare(sql).all() as T[];
  const runId = (await pool.query("INSERT INTO ops.run DEFAULT VALUES RETURNING id")).rows[0].id;
  const done = { stored: 0, processed: 0, prices: 0 };
  try {
    // 1. What was scanned.
    for (const s of rows<{ id: number; name: string; started_at: string; finished_at: string | null }>("SELECT s.id, b.name, s.started_at, s.finished_at FROM scan s JOIN business b ON b.id = s.business_id")) {
      await pool.query("INSERT INTO core.scan VALUES ($1, $2, $3, $4) ON CONFLICT (id) DO UPDATE SET finished_at = excluded.finished_at", [s.id, s.name, s.started_at, s.finished_at]);
    }
    for (const t of rows<{ id: number; scan_id: number; host: string; name: string; mine: number; status: string }>("SELECT id, scan_id, host, name, mine, status FROM target")) {
      await pool.query("INSERT INTO core.company VALUES ($1, $2, $3, $4, $5, $6) ON CONFLICT (id) DO UPDATE SET status = excluded.status", [t.id, t.scan_id, t.host, t.name, !!t.mine, t.status]);
    }
    // 2. Raw text to MinIO: never changed after it is written. Its SHA-256 proves it.
    const stored = new Set((await pool.query("SELECT id FROM raw.page")).rows.map((r) => r.id));
    const pages = rows<Page>("SELECT p.id, p.target_id, t.scan_id, t.host, p.url, p.status_code, p.error, p.scraped_at, p.markdown FROM page p JOIN target t ON t.id = p.target_id ORDER BY p.id");
    for (const p of pages.filter((x) => !stored.has(x.id))) {
      const body = Buffer.from(p.markdown), hash = createHash("sha256").update(body).digest("hex");
      const key = p.error ? null : `scan=${p.scan_id}/site=${p.host}/page-${p.id}.md`;
      if (key) await minio.putObject(BUCKET, key, body, body.length, { "Content-Type": "text/markdown; charset=utf-8", "x-amz-meta-url": new URL(p.url).href, "x-amz-meta-scraped-at": p.scraped_at, "x-amz-meta-sha256": hash });
      await pool.query("INSERT INTO raw.page (id, company_id, url, http_status, error, scraped_at, object_key, sha256, bytes) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9) ON CONFLICT (id) DO NOTHING",
        [p.id, p.target_id, p.url, p.status_code, p.error, p.scraped_at, key, key && hash, key && body.length]);
      done.stored += key ? 1 : 0;
    }
    // 3. Read back from MinIO, check, and load. A page and its prices are saved together or not at all.
    const todo = (await pool.query("SELECT id, company_id, url, object_key, sha256 FROM raw.page WHERE object_key IS NOT NULL AND processed_version IS DISTINCT FROM $1 ORDER BY id", [VERSION])).rows;
    if (todo.length) await pool.query("DELETE FROM core.price WHERE page_id = ANY($1)", [todo.map((p) => p.id)]);
    for (const p of todo) {
      const markdown = await text(await minio.getObject(BUCKET, p.object_key));
      if (createHash("sha256").update(markdown).digest("hex") !== p.sha256) throw new Error(`${p.object_key} was changed after it was stored`);
      const client = await pool.connect();
      try {
        await client.query("BEGIN");
        for (const x of productsIn(markdown, p.url)) {
          const { rowCount } = await client.query("INSERT INTO core.price VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10) ON CONFLICT DO NOTHING",
            [p.company_id, x.key, p.id, x.name, typeOf(x.name) ?? null, x.price, x.oldPrice, x.currency, x.quote, x.link]);
          done.prices += rowCount ?? 0;
        }
        await client.query("UPDATE raw.page SET processed_version = $1 WHERE id = $2", [VERSION, p.id]);
        await client.query("COMMIT");
      } catch (e) {
        await client.query("ROLLBACK");
        throw e;
      } finally {
        client.release();
      }
      done.processed++;
    }
    // 4. The values Gemini found and the app proved. Those of a site that was read again are replaced.
    const facts = rows<{ id: number; target_id: number; page_id: number; aspect: string; label: string | null; value: string; comparable: number | null; comparable_unit: string | null; quote: string }>(
      "SELECT v.id, a.target_id, v.page_id, s.text AS aspect, v.label, v.value, v.comparable, v.comparable_unit, v.quote FROM value v JOIN answer a ON a.id = v.answer_id JOIN aspect s ON s.id = a.aspect_id");
    const client = await pool.connect();
    try {
      await client.query("BEGIN");
      await client.query("DELETE FROM core.fact");
      for (const f of facts) await client.query("INSERT INTO core.fact VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)", [f.id, f.target_id, f.page_id, f.aspect, f.label, f.value, f.comparable, f.comparable_unit, f.quote]);
      await client.query("COMMIT");
    } catch (e) {
      await client.query("ROLLBACK");
      throw e;
    } finally {
      client.release();
    }
    if (every && !done.stored && !done.processed) await pool.query("DELETE FROM ops.run WHERE id = $1", [runId]); // nothing new: no line in the log
    else {
      await pool.query("UPDATE ops.run SET finished_at = now(), status = 'done', pages_stored = $2, pages_processed = $3, prices_loaded = $4 WHERE id = $1", [runId, done.stored, done.processed, done.prices]);
      console.log(new Date().toISOString(), `pages stored in MinIO: ${done.stored}, pages processed: ${done.processed}, prices loaded: ${done.prices}`);
    }
  } catch (e) {
    await pool.query("UPDATE ops.run SET finished_at = now(), status = 'failed', pages_stored = $2, pages_processed = $3, prices_loaded = $4, error = $5 WHERE id = $1", [runId, done.stored, done.processed, done.prices, e instanceof Error ? e.message : String(e)]);
    throw e;
  } finally {
    app.close();
  }
}

await pool.query(readFileSync(new URL("schema.sql", import.meta.url), "utf8"));
if (!(await minio.bucketExists(BUCKET))) await minio.makeBucket(BUCKET);
for (;;) {
  try {
    if (existsSync(file)) await run();
    else console.log("Waiting for the first data of the app.");
  } catch (e) {
    console.error(new Date().toISOString(), "The run failed:", e instanceof Error ? e.message : e);
    if (!every) process.exitCode = 1;
  }
  if (!every) break;
  await new Promise((done) => setTimeout(done, every * 1000));
}
await pool.end();
