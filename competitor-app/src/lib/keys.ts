// Server only. Names the missing key; never prints a key.
export function requireKey(name: "FIRECRAWL_API_KEY" | "GEMINI_API_KEY"): string {
  const value = process.env[name]?.trim();
  if (!value) throw new Error(`${name} is missing. Add it to .env.local.`);
  return value;
}
