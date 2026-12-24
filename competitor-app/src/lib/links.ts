/** Links written in a page, with their text. If there are too many, the middle goes: the menu is at the top and the footer at the end. */
export function linksIn(markdown: string, base: string, most: number): { url: string; title?: string }[] {
  const found = new Map<string, string>();
  for (const [, text, address] of markdown.replace(/!\[[^\]]*\]\([^)]*\)/g, "").matchAll(/\[([^\]]*)\]\(\s*<?([^)\s>]+)/g)) {
    if (!URL.canParse(address, base)) continue;
    const url = new URL(address, base);
    if (url.protocol !== "https:" && url.protocol !== "http:") continue;
    url.hash = url.search = "";
    const title = text.replace(/[*_`#\\]/g, "").replace(/\s+/g, " ").trim();
    if (!found.get(url.href)) found.set(url.href, title);
  }
  const links = [...found].map(([url, title]) => ({ url, title: title || undefined }));
  const half = Math.floor(most / 2);
  return links.length > most ? [...links.slice(0, half), ...links.slice(-half)] : links;
}
