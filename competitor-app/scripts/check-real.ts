// Checks the saved data and the code: every value has its proof, and nothing invented is in the app.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { all } from "../src/lib/db.ts";
import { numbersAreIn } from "../src/lib/numbers.ts";
import { quoteIsInPage } from "../src/lib/proof.ts";

const words = new RegExp(["mock", "dummy", "faker", "lorem", "sam" + "ple", "de" + "mo\\b", "Math\\.random", "Ac" + "me", "example\\.com"].join("|"), "i");
let bad = 0;
for (const file of readdirSync("src", { recursive: true, withFileTypes: true }).filter((f) => f.isFile() && /\.(tsx?|css)$/.test(f.name))) {
  const path = join(file.parentPath, file.name);
  readFileSync(path, "utf8").split("\n").forEach((line, i) => { if (words.test(line)) { bad++; console.log(`WORD  ${path}:${i + 1}  ${line.trim()}`); } });
}
type Row = { scan: number; company: string; aspect: string; label: string | null; value: string; quote: string; url: string; scraped_at: string; markdown: string };
const rows = all<Row>(`SELECT t.scan_id AS scan, t.name AS company, s.text AS aspect, v.label, v.value, v.quote, p.url, p.scraped_at, p.markdown
  FROM value v JOIN answer a ON a.id = v.answer_id JOIN target t ON t.id = a.target_id JOIN aspect s ON s.id = a.aspect_id JOIN page p ON p.id = v.page_id ORDER BY t.scan_id, t.id, s.position`);
for (const r of rows) {
  const ok = r.url && r.scraped_at && quoteIsInPage(r.quote, r.markdown) && numbersAreIn(r.value, r.quote);
  if (!ok) bad++;
  console.log(`${ok ? "OK   " : "BAD  "} scan ${r.scan} | ${r.company} | ${r.aspect} | ${r.label ? `${r.label}: ` : ""}${r.value} | “${r.quote.replace(/\s+/g, " ").slice(0, 100)}” | ${r.url}`);
}
console.log(`\n${rows.length} saved values, ${bad} problems`);
process.exitCode = bad ? 1 : 0;
