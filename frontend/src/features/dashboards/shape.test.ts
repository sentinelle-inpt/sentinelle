import { describe, expect, it } from "vitest";
import type { QueryResult, Vocabulary } from "../../api/client";
import { colorOf, move, narrow, shape } from "./shape";

const result = (by: string[], rows: object[]) => ({ by, rows, query: { metric: "price" } }) as unknown as QueryResult;
const vocabulary = { metrics: [], currency: "MAD", values: { competitor: ["A", "B", "C"] } } as Vocabulary;

describe("dashboard shapes", () => {
  it("puts time on the axis whatever the order", () => {
    const s = shape(result(["competitor", "day"], [{ competitor: "A", day: "2026-01-01", value: 1 }, { competitor: "B", day: "2026-01-01", value: 2 }]));
    expect(s).toMatchObject({ x: "day", series: "competitor", names: ["A", "B"], data: [{ x: "2026-01-01", A: 1, B: 2 }], hidden: 0 });
  });
  it("counts what it cannot show", () => {
    const s = shape(result(["day", "entity"], Array.from({ length: 11 }, (_, i) => ({ day: "d", entity: `e${i}`, value: i }))));
    expect([s.names.length, s.hidden]).toEqual([8, 3]);
    expect(shape(result(["entity"], Array.from({ length: 25 }, (_, i) => ({ entity: `e${i}`, value: i })))).hidden).toBe(5);
  });
  it("keeps the colour of a competitor when others are filtered out", () => {
    expect(colorOf("C", "competitor", vocabulary, ["C"])).toBe(colorOf("C", "competitor", vocabulary, ["A", "B", "C"]));
  });
  it("adds filters without removing those of the chart", () => {
    const q = narrow({ metric: "price", filters: [{ field: "country", op: "in", value: ["MA"] }] } as never, { country: "", competitor: "A", days: "30" });
    expect(q.filters).toHaveLength(2);
    expect(q.range).toEqual({ last_days: 30 });
  });
  it("moves within bounds", () => {
    expect(move([1, 2, 3], 0, 2)).toEqual([2, 3, 1]);
    expect(move([1, 2], 0, -1)).toEqual([1, 2]);
  });
});
