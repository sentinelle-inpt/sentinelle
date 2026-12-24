import assert from "node:assert/strict";
import { test } from "node:test";
import { quantile, rangesFor, typeOf, wordsOf } from "../src/lib/analysis.ts";
import { profit, typed } from "../src/lib/profit.ts";
import { pricesIn, productsIn } from "../src/lib/products.ts";

const read = (md: string) => productsIn(md, "https://x.test/").map((p) => [p.name, p.price, p.oldPrice]);
test("prices are read in the usual ways, without reductions", () => {
  assert.deepEqual(pricesIn("−50 DH 1 299,50 MAD, MAD 64.00, 1.299 €, 39.20 dh").map((p) => [p.amount, p.currency]), [[1299.5, "MAD"], [64, "MAD"], [1299, "EUR"], [39.2, "MAD"]]);
});
test("products are read from the 4 page layouts met so far", () => {
  assert.deepEqual(read("- [![](https://x.test/9.jxl)](/collections/a/products/1)\n\n40% off\n\n[Bear 32cm](/collections/a/products/1)\n\nPrix soldé101.40 dh\nPrix habituel169.00 dh\n\n[Cat](/collections/a/products/2)\n\nPrix habituel19.00 dh"), [["Bear 32cm", 101.4, 169], ["Cat", 19, null]]);
  assert.deepEqual(read("[![](/a.jpg)−98 DH\\\n**Trio** \\\n3 toys\\\n\\\n649 DH ~~747 DH~~](/products/trio)[![](/b.jpg)\\\n**Duo** \\\nDès 229 DH](/products/duo) [Choose · Duo](/products/duo)"), [["Trio", 649, 747], ["Duo", 229, null]]);
  assert.deepEqual(read("## [Piano](/kids/45-piano.html)\n\n[6932559632941](/kids/45-piano.html)\n\n[59,90\u00a0MAD](/kids/45-piano.html)\n\n[A toy](/kids/45-piano.html)"), [["Piano", 59.9, null]]);
  assert.deepEqual(read("[![T](/t.png)\\\n\\\n**Treat** \\\n\\\nMAD 109.00\\\n\\\nGratuite dès 299 DHPaiement](/products/treat)"), [["Treat", 109, null]]); // 299 is not an old price
});
test("a price far away or without a product is left out", () => {
  assert.deepEqual(read(`[Bear](/products/1) ${"word ".repeat(100)} 20 DH`), []);
  assert.deepEqual(read("[All](/collections/all) 20 DH"), []);
});
test("the statistics are exact", () => {
  assert.deepEqual([quantile([10, 20, 30, 40], 0.5), quantile([10, 20, 30], 0.25), quantile([5], 0.75)], [25, 15, 5]);
  assert.deepEqual(wordsOf("Peluches Éléphant 30 cm avec Peluche"), ["peluche", "elephant"]);
  assert.deepEqual(rangesFor([1, 1, 1]), [1]);
});
test("the kind of a product is the first word that says what it is", () => {
  assert.deepEqual(["Coussin en Peluche Chien", "Mini Sac Rose", "Peluches 30cm", "25 cm"].map(typeOf), ["coussin", "rose", "peluche", undefined]);
});
test("profit is exact, on sale too", () => {
  assert.deepEqual(profit(60, 100, 20), { earned: 40, margin: 40, salePrice: 80, onSale: 20, times: 2, mostOff: 40 });
  assert.equal(profit(60, 100, 50).times, null);
  assert.deepEqual([typed("1 299,50"), typed(""), typed("abc"), typed("-5")], [1299.5, null, null, null]);
});
