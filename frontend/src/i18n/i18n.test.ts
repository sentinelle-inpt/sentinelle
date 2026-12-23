import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import i18n, { LANGUAGES } from ".";
import ar from "./ar.json";
import en from "./en.json";
import fr from "./fr.json";

const PLURAL = /_(zero|one|two|few|many|other)$/;
function flat(o: object, prefix = ""): Record<string, string> {
  return Object.entries(o).reduce((all, [k, v]) =>
    ({ ...all, ...(typeof v === "string" ? { [prefix + k]: v } : flat(v, `${prefix}${k}.`)) }), {});
}
const base = (o: object) => [...new Set(Object.keys(flat(o)).map((k) => k.replace(PLURAL, "")))].sort();
const files = (dir: string): string[] => readdirSync(dir, { withFileTypes: true }).flatMap((f) =>
  f.isDirectory() ? files(join(dir, f.name)) : /\.tsx?$/.test(f.name) && !f.name.includes(".test.") ? [join(dir, f.name)] : []);

describe("translations", () => {
  it("have the same keys and variables in every language", () => {
    expect(base(fr)).toEqual(base(en));
    expect(base(ar)).toEqual(base(en));
    const vars = (s: string) => (s.match(/{{\w+}}/g) ?? []).sort().join();
    const [e, f, a] = [flat(en), flat(fr), flat(ar)];
    for (const k of Object.keys(e).filter((x) => !PLURAL.test(x))) {
      expect(vars(f[k]), k).toBe(vars(e[k]));
      expect(vars(a[k]), k).toBe(vars(e[k]));
    }
  });
  it("cover every key used in the code", () => {
    const known = new Set(base(en));
    const used = files("src").flatMap((f) => [...readFileSync(f, "utf8").matchAll(/\bt\("([\w.]+)"/g)].map((m) => m[1]));
    expect(used.length).toBeGreaterThan(100);
    expect(used.filter((k) => !known.has(k))).toEqual([]);
  });
  it("set the page language and direction", async () => {
    for (const l of LANGUAGES) {
      await i18n.changeLanguage(l.code);
      expect(document.documentElement).toHaveAttribute("dir", l.dir);
      expect(document.documentElement).toHaveAttribute("lang", l.code);
    }
  });
});
