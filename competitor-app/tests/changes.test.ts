// What counts as a change, on a database in memory.
import assert from "node:assert/strict";
import { test } from "node:test";
process.env.APP_DB = ":memory:";
const { db } = await import("../src/lib/db.ts");
const { changesOf, finishedScans, gaps, positions, targetsOf } = await import("../src/lib/results.ts");

const d = db(), add = (sql: string, ...x: (string | number | null)[]) => Number(d.prepare(sql).run(...x).lastInsertRowid);
const user = add("INSERT INTO user (email, password, created_at) VALUES ('a', 'b', 'c')");
const business = add("INSERT INTO business (user_id, name, website, category, country, language, max_pages, updated_at) VALUES (?, 'M', 'https://m.test/', 'c', 'c', 'l', 5, 'u')", user);
const job = add("INSERT INTO job (business_id, kind, status, step, pid, started_at) VALUES (?, 'scan', 'done', 's', 1, 'n')", business);
const aspects = ["one", "two"].map((text, i) => add("INSERT INTO aspect (business_id, position, text) VALUES (?, ?, ?)", business, i, text));

/** For each company: the pages read, and for each aspect a number with its page, or null for not found. */
function scan(companies: { host: string; pages: string[]; values: ([number, string] | null)[] }[]) {
  const id = add("INSERT INTO scan (business_id, started_at, finished_at) VALUES (?, 'n', 'n')", business);
  companies.forEach((c, i) => {
    const target = add("INSERT INTO target (scan_id, mine, name, host, url, status) VALUES (?, ?, ?, ?, ?, 'read')", id, i ? 0 : 1, c.host, c.host, c.host);
    const pages = new Map(c.pages.map((url) => [url, add("INSERT INTO page (business_id, job_id, target_id, url, markdown, scraped_at) VALUES (?, ?, ?, ?, ?, 'n')", business, job, target, url,
      c.values.filter((v) => v?.[1] === url).map((v) => `Costs ${v![0]} EUR`).join("\n"))]));
    c.values.forEach((v, n) => {
      const answer = add("INSERT INTO answer (target_id, aspect_id, definition, status, pages_checked) VALUES (?, ?, '[]', ?, 1)", target, aspects[n], v ? "found" : "not_found");
      if (v) add("INSERT INTO value (answer_id, page_id, value, amount, quote, comparable, comparable_unit) VALUES (?, ?, ?, ?, ?, ?, 'EUR')", answer, pages.get(v[1])!, `${v[0]} EUR`, v[0], `Costs ${v[0]} EUR`, v[0]);
    });
  });
  return id;
}

test("a change needs a page that was read both times", () => {
  scan([{ host: "m", pages: ["/a", "/b"], values: [[10, "/a"], [5, "/b"]] }]);
  scan([{ host: "m", pages: ["/a"], values: [[12, "/a"], null] }]);
  const [now, before] = finishedScans(business);
  assert.deepEqual(changesOf(targetsOf(now.id)[0], now, before).map((c) => [c.aspect, c.before, c.now]), [["one", "10 EUR", "12 EUR"]]);
  scan([{ host: "m", pages: ["/a", "/b"], values: [null, [5, "/b"]] }]);
  const [last, middle] = finishedScans(business);
  assert.deepEqual(changesOf(targetsOf(last.id)[0], last, middle).map((c) => [c.aspect, c.now]), [["one", "Not found on 1 page"]]);
});
test("position and gaps come from the saved values", () => {
  const id = scan([{ host: "m", pages: ["/a"], values: [[30, "/a"], null] }, { host: "x", pages: ["/a"], values: [[20, "/a"], [1, "/a"]] }, { host: "y", pages: ["/a"], values: [[30, "/a"], null] }, { host: "z", pages: ["/a"], values: [null, null] }]);
  const [p] = positions(id);
  assert.deepEqual([p.rank, p.tied, p.of, p.median, p.difference, p.percent], [2, true, 3, 25, 5, 20]);
  const { missing, extra } = gaps(id);
  assert.deepEqual(missing.map((g) => [g.aspect, g.found.map((t) => t.host)]), [["two", ["x"]]]);
  assert.deepEqual(extra.map((g) => [g.aspect, g.notFound.map((t) => t.host)]), [["one", ["z"]]]);
});
