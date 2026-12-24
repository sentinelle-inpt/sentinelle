import assert from "node:assert/strict";
import { test } from "node:test";
import { countryCode } from "../src/lib/country.ts";
import { comparable, hasNumber, numbersAreIn } from "../src/lib/numbers.ts";
import { csv } from "../src/lib/csv.ts";
import { linksIn } from "../src/lib/links.ts";
import { quoteIsInPage, readable, withoutRepeats } from "../src/lib/proof.ts";
import { median } from "../src/lib/results.ts";
import { secondsToWait } from "../src/lib/scrape.ts";
import { publicUrl } from "../src/lib/url.ts";

test("numbers are read in the usual ways of writing them", () => {
  for (const [text, n] of [["8 999,00 MAD", 8999], ["$1,299.50", 1299.5], ["1.299 €", 1299], ["12,5 %", 12.5], ["1’200", 1200], ["from 9€/mo", 9]] as const) assert.ok(hasNumber(text, n), text);
  assert.ok(!hasNumber("$19 per month", 9));
  assert.ok(!hasNumber("Contact us", 0));
});
test("a claim needs every number in its proof", () => {
  assert.ok(numbersAreIn("$9 for 14 days", "Try it 14 days, then $9.00"));
  assert.ok(!numbersAreIn("$90 per year", "$9 per month"));
  assert.ok(numbersAreIn("Free", "Free forever"));
});
test("quotes match through markdown and spaces, not when changed", () => {
  const page = "## Plans\n**Starter**   [$9 / month](https://x.test/buy)\nNo card “needed”";
  assert.ok(quoteIsInPage("Starter $9 / month", page) && quoteIsInPage('No card "needed"', page));
  assert.ok(!quoteIsInPage("Starter $8 / month", page) && !quoteIsInPage("", page));
});
test("only exact conversions are made", () => {
  const m = { amount: 120, currency: "EUR", period: "year", unit: null };
  assert.deepEqual(comparable(m, "money"), { amount: 10, unit: "EUR per month" });
  assert.equal(comparable({ ...m, currency: null }, "money"), null);
  assert.deepEqual(comparable({ amount: 2, currency: null, period: null, unit: "weeks" }, "number"), { amount: 14, unit: "days" });
  assert.deepEqual(comparable({ amount: 1, currency: null, period: null, unit: "month" }, "number"), { amount: 1, unit: "month" });
});
test("private addresses are refused", async () => {
  for (const u of ["localhost", "http://127.0.0.1", "http://[::1]/", "http://[::ffff:10.0.0.1]/", "10.1.2.3", "ftp://x.com"]) await assert.rejects(publicUrl(u), u);
});
test("countries are recognised in several languages", () => {
  assert.deepEqual(["Morocco", "maroc", "المغرب", "UK", "Estonia", "États-Unis", "Nowhere"].map(countryCode), ["MA", "MA", "MA", "GB", "EE", "US", null]);
});
test("links and images lose their address, not their words, even when nested", () => {
  const card = "[Choose](https://x.test/a)[![](https://x.test/i.jpg)\\\n**Blue Bear** \\\nFrom 229 DH](https://x.test/b)";
  assert.ok(quoteIsInPage("Blue Bear From 229 DH", card));
  assert.ok(!readable(card).includes("https://") && quoteIsInPage(readable(card), card));
});
test("links are read from a page, keeping the footer when there are too many", () => {
  assert.deepEqual(linksIn("[![logo](/l.png)](/) [Returns](/returns?x=1#a) [Mail](mailto:a@x.test)", "https://x.test/", 10).map((l) => l.url), ["https://x.test/", "https://x.test/returns"]);
  const many = Array.from({ length: 20 }, (_, i) => `[p${i}](/p${i})`).join(" ");
  assert.deepEqual(linksIn(many, "https://x.test/", 4).map((l) => l.title), ["p0", "p1", "p18", "p19"]);
});
test("a menu and a footer are kept once", () => {
  assert.deepEqual(withoutRepeats(["menu\na\nfoot", "menu\nb\nfoot", "c\nfoot", "menu\na\nfoot"]), ["menu\na\nfoot", "b", "c", ""]);
});
test("only a rate limit makes the app wait", () => {
  assert.equal(secondsToWait(new Error("Rate limit exceeded. Consumed (req/min): 11. please retry after 49s, resets at")), 49);
  assert.equal(secondsToWait(new Error("Payment Required: Insufficient credits")), null);
});
test("the median is exact", () => {
  assert.equal(median([40, 10, 30]), 30);
  assert.equal(median([10, 40]), 25);
});
test("the export fits Excel and holds no formula", () => {
  assert.equal(csv([["a;b", 1.5, null, "=1+1"]], "fr"), "\ufeff\"a;b\";1,5;;'=1+1\r\n");
  assert.equal(csv([["a", 1.5]], "en"), "\ufeffa,1.5\r\n");
});
