const LETTERS = [..."ABCDEFGHIJKLMNOPQRSTUVWXYZ"];
const plain = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();

/** The 2-letter code of a country written in English, French, Arabic or Spanish, or as its code. */
export function countryCode(name: string): string | null {
  const wanted = plain(name);
  if (wanted === "uk") return "GB";
  if (wanted === "usa") return "US";
  for (const language of ["en", "fr", "ar", "es"]) {
    const names = new Intl.DisplayNames([language], { type: "region", fallback: "none" });
    for (const a of LETTERS) for (const b of LETTERS) {
      const label = names.of(a + b);
      if (label && (plain(label) === wanted || plain(a + b) === wanted)) return a + b;
    }
  }
  return null;
}
