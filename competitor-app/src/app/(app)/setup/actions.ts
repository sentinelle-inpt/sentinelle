"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireBusiness, requireUser } from "@/lib/auth";
import { competitorsOf, currentBusiness, db, now } from "@/lib/db";
import { isBusy } from "@/lib/job";
import { startScan } from "@/lib/scan-job";
import { startSetup } from "@/lib/setup-job";
import { hostOf, publicUrl } from "@/lib/url";
import { VALUE_TYPES } from "@/lib/value-types";

const FIELDS = ["name", "website", "category", "country", "language", "competitors", "aspects", "max_pages"] as const;
export type Field = (typeof FIELDS)[number];
export type FormState = { values: Partial<Record<Field, string>>; errors: Partial<Record<Field, string>>; message?: string };

const lines = (text: string) => [...new Set(text.split("\n").map((l) => l.trim()).filter(Boolean))];
const reason = (e: unknown) => (e instanceof Error ? e.message : String(e));

export async function saveBusiness(_: FormState, form: FormData): Promise<FormState> {
  const user = await requireUser(), open = currentBusiness(user.id);
  const values = Object.fromEntries(FIELDS.map((f) => [f, String(form.get(f) ?? "").trim()])) as Record<Field, string>;
  const errors: FormState["errors"] = {};
  const need: [Field, string][] = [["name", "Enter your business name."], ["website", "Enter your website."], ["category", "Say what you sell."],
    ["country", "Enter the country of your market."], ["language", "Enter the language of your market."], ["aspects", "Enter at least 1 aspect to compare."]];
  for (const [f, message] of need) if (!values[f]) errors[f] = message;
  const maxPages = Number(values.max_pages);
  if (!Number.isInteger(maxPages) || maxPages < 1 || maxPages > 100) errors.max_pages = "Enter a whole number from 1 to 100.";
  let website = "";
  if (values.website) try { website = await publicUrl(values.website); } catch (e) { errors.website = reason(e); }
  const rivals: string[] = [];
  if (!/^find them\.?$/i.test(values.competitors)) for (const line of lines(values.competitors)) {
    try {
      const url = await publicUrl(line);
      if (website && hostOf(url) === hostOf(website)) throw new Error(`“${line}” is your own website.`);
      rivals.push(url);
    } catch (e) { errors.competitors ??= reason(e); }
  }
  if (Object.keys(errors).length) return { values, errors };
  if (open && isBusy(open.id)) return { values, errors, message: "Work on your business is still running. Save again when it ends." };

  const d = db();
  d.exec("BEGIN");
  try {
    d.prepare(`INSERT INTO business (user_id, name, website, category, country, language, max_pages, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT (user_id, website) DO UPDATE SET name = excluded.name, category = excluded.category, country = excluded.country,
      language = excluded.language, max_pages = excluded.max_pages, confirmed_at = NULL, updated_at = excluded.updated_at`)
      .run(user.id, values.name, website, values.category, values.country, values.language, maxPages, now());
    const { id } = currentBusiness(user.id)!;
    d.prepare("UPDATE aspect SET active = 0 WHERE business_id = ?").run(id);
    lines(values.aspects).forEach((text, i) => d.prepare(`INSERT INTO aspect (business_id, position, text) VALUES (?, ?, ?)
      ON CONFLICT (business_id, text) DO UPDATE SET active = 1, position = excluded.position`).run(id, i, text));
    d.prepare("UPDATE competitor SET status = 'removed' WHERE business_id = ? AND source = 'you'").run(id);
    for (const url of rivals) addRival(id, url);
    d.exec("COMMIT");
  } catch (e) {
    d.exec("ROLLBACK");
    throw e;
  }
  startSetup(currentBusiness(user.id)!);
  redirect("/setup");
}

function addRival(businessId: number, url: string) {
  db().prepare(`INSERT INTO competitor (business_id, host, url, name, source, status) VALUES (?, ?, ?, ?, 'you', 'proposed')
    ON CONFLICT (business_id, host) DO UPDATE SET source = 'you', status = 'proposed', url = excluded.url`).run(businessId, hostOf(url), url, hostOf(url));
}

export async function retrySetup() {
  startSetup(await requireBusiness());
  revalidatePath("/setup");
}

export async function setRemoved(id: number, removed: boolean) {
  const b = await requireBusiness();
  db().prepare("UPDATE competitor SET status = ? WHERE id = ? AND business_id = ?").run(removed ? "removed" : "proposed", id, b.id);
  db().prepare("UPDATE business SET confirmed_at = NULL WHERE id = ?").run(b.id);
  revalidatePath("/setup");
}

export async function addCompetitor(_: { error?: string; value?: string }, form: FormData): Promise<{ error?: string; value?: string }> {
  const value = String(form.get("url") ?? "").trim();
  const b = await requireBusiness();
  if (!value) return { error: "Enter a web address." };
  try {
    const url = await publicUrl(value);
    if (hostOf(url) === hostOf(b.website)) return { error: "This is your own website.", value };
    addRival(b.id, url);
    db().prepare("UPDATE business SET confirmed_at = NULL WHERE id = ?").run(b.id);
  } catch (e) {
    return { error: reason(e), value };
  }
  revalidatePath("/setup");
  return {};
}

export async function setAutoScan(on: boolean) {
  const b = await requireBusiness();
  db().prepare("UPDATE business SET auto_scan = ? WHERE id = ?").run(on ? 1 : 0, b.id);
  revalidatePath("/setup");
}

export async function confirmAndScan() {
  const b = await requireBusiness();
  db().prepare("UPDATE competitor SET status = 'confirmed' WHERE business_id = ? AND status IN ('proposed', 'confirmed')").run(b.id);
  if (!competitorsOf(b.id).some((c) => c.status === "confirmed")) redirect("/setup");
  db().prepare("UPDATE business SET confirmed_at = ? WHERE id = ?").run(now(), b.id);
  startScan(b);
  redirect("/");
}

export async function saveAspect(id: number, values: { question: string; value_type: string; unit: string; page_kinds: string }): Promise<string | null> {
  const b = await requireBusiness();
  if (!values.question.trim()) return "Enter the question to answer.";
  if (!(VALUE_TYPES as readonly string[]).includes(values.value_type)) return "Choose a type.";
  db().prepare("UPDATE aspect SET question = ?, value_type = ?, unit = ?, page_kinds = ? WHERE id = ? AND business_id = ?")
    .run(values.question.trim(), values.value_type, values.unit.trim() || null, values.page_kinds.trim() || null, id, b.id);
  return null;
}
