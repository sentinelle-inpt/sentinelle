import { expect, it } from "vitest";
import { countByCompetitor } from "./OverviewTab";

it("counts records by competitor, most first, and keeps those without one", () => {
  const of = (...names: (string | null)[]) => names.map((competitor) => ({ competitor }));
  expect(countByCompetitor(of("A", "B", null, "B", ""))).toEqual([["B", 2], [null, 2], ["A", 1]]);
  expect(countByCompetitor([])).toEqual([]);
});
