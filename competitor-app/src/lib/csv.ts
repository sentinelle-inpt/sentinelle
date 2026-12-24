type Cell = string | number | null;

/** A table that Excel opens. Text from websites that looks like a formula is kept as text. */
export function csv(rows: Cell[][], locale: string): string {
  const comma = new Intl.NumberFormat(locale).format(1.5).includes(","); // then Excel expects ";" between cells
  const between = comma ? ";" : ",";
  const write = (c: Cell) => {
    if (c === null) return "";
    const text = typeof c === "number" ? (comma ? String(c).replace(".", ",") : String(c)) : /^\s*[=+\-@]/.test(c) ? `'${c}` : c;
    return /["\n\r]/.test(text) || text.includes(between) ? `"${text.replace(/"/g, '""')}"` : text;
  };
  return `\ufeff${rows.map((r) => r.map(write).join(between)).join("\r\n")}\r\n`;
}
