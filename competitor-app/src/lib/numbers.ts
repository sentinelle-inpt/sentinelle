// Reading and comparing numbers is done here, never by Gemini.

/** Every number a text may contain. “1.299” can be 1.299 or 1299, so both readings are kept. */
function readings(token: string): number[] {
  const t = token.replace(/[\s\u00a0\u202f'’]/g, "");
  const marks = t.match(/[.,]/g) ?? [];
  if (!marks.length) return [Number(t)];
  const last = Math.max(t.lastIndexOf("."), t.lastIndexOf(","));
  const whole = Number(t.replace(/[.,]/g, "")), decimal = Number(`${t.slice(0, last).replace(/[.,]/g, "")}.${t.slice(last + 1)}`);
  if (new Set(marks).size === 2) return [decimal];
  if (marks.length > 1) return [whole];
  return t.length - last - 1 === 3 ? [whole, decimal] : [decimal];
}

function tokens(text: string): string[] {
  return text.match(/\d{1,3}(?:[ \u00a0\u202f'’]\d{3})+(?!\d)(?:[.,]\d+)?|\d+(?:[.,]\d+)*/g) ?? [];
}

export function hasNumber(text: string, n: number): boolean {
  return tokens(text).some((t) => readings(t).includes(n) || tokens(t.replace(/[\s\u00a0\u202f'’]/g, "|")).some((x) => readings(x).includes(n)));
}

/** True if each number written in `claim` is also in `proof`. */
export function numbersAreIn(claim: string, proof: string): boolean {
  return tokens(claim).every((t) => readings(t).some((n) => hasNumber(proof, n)));
}

type Measure = { amount: number | null; currency: string | null; period: string | null; unit: string | null };

/** The value in a unit that can be compared fairly, or null. Only exact conversions. */
export function comparable({ amount, currency, period, unit }: Measure, type: string): { amount: number; unit: string } | null {
  if (amount === null) return null;
  if (type === "money" || currency) {
    if (!currency) return null;
    if (period === "year") return { amount: Math.round((amount / 12) * 100) / 100, unit: `${currency} per month` };
    return { amount, unit: period ? `${currency} per ${period}` : currency };
  }
  const u = unit?.trim().toLowerCase().replace(/s$/, "") ?? "";
  if (u === "week") return { amount: amount * 7, unit: "days" };
  if (u === "hour") return { amount: amount / 24, unit: "days" };
  if (u === "day") return { amount, unit: "days" };
  return { amount, unit: u };
}
