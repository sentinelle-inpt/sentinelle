/** Links and images keep their text and lose their address. Images go first, because a link can hold one. */
const withoutAddresses = (text: string) => text.replace(/!\[([^\]]*)\]\([^)]*\)/g, "$1").replace(/\[([^\]]*)\]\([^)]*\)/g, "$1");

/** The page as Gemini reads it: the same words without addresses and empty lines, so that long pages fit whole. */
export const readable = (markdown: string) => withoutAddresses(markdown).replace(/[ \t]+/g, " ").replace(/\s*\n\s*/g, "\n").trim();

/** Drops the first and last lines that a page shares with an earlier one: the menu and the footer, needed only once. */
export function withoutRepeats(pages: string[]): string[] {
  const split = pages.map((p) => p.split("\n"));
  return split.map((lines, i) => {
    let top = 0, end = 0;
    for (const other of split.slice(0, i)) {
      const least = Math.min(lines.length, other.length);
      let a = 0, b = 0;
      while (a < least && lines[a] === other[a]) a++;
      while (b < least - a && lines[lines.length - 1 - b] === other[other.length - 1 - b]) b++;
      top = Math.max(top, a);
      end = Math.max(end, b);
    }
    return lines.slice(top, Math.max(top, lines.length - end)).join("\n");
  });
}

// Proof that a quote really is in a saved page. Only whitespace, markdown marks and curly quotes are normalized.
export function normalize(text: string): string {
  return withoutAddresses(text)
    .replace(/[*_`#>|\\]/g, " ")
    .replace(/[‘’]/g, "'")
    .replace(/[“”]/g, '"')
    .replace(/\s+/g, " ")
    .trim();
}

export function quoteIsInPage(quote: string, page: string): boolean {
  const q = normalize(quote);
  return q.length > 0 && normalize(page).includes(q);
}
