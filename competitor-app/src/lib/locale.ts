import { headers } from "next/headers";

/** The first language the browser asks for. */
export async function browserLocale(): Promise<string> {
  const first = (await headers()).get("accept-language")?.split(",")[0].split(";")[0].trim();
  try {
    return Intl.DateTimeFormat.supportedLocalesOf(first ?? "")[0] ?? "en";
  } catch {
    return "en"; // the browser sent something that is not a language
  }
}
