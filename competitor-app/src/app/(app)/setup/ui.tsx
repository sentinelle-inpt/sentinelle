"use client";

import { useActionState, useEffect, useRef, useState } from "react";
import type { Aspect } from "@/lib/db";
import { VALUE_TYPES } from "@/lib/value-types";
import { Submit } from "../../form-ui";
import { addCompetitor, saveAspect, saveBusiness, type Field, type FormState } from "./actions";

const INPUTS: { name: Field; label: string; hint?: string; placeholder: string; rows?: number; type?: string; inputMode?: "numeric" }[] = [
  { name: "name", label: "Business Name", placeholder: "Your company…" },
  { name: "website", label: "Website", placeholder: "https://your-site.com…", type: "text" },
  { name: "category", label: "What You Sell", placeholder: "In your own words…" },
  { name: "country", label: "Country of Your Market", placeholder: "Country…" },
  { name: "language", label: "Language of Your Market", placeholder: "Language…" },
  { name: "competitors", label: "Competitors", hint: "One web address per line. Leave it empty to search for them.", placeholder: "https://competitor.com…", rows: 3 },
  { name: "aspects", label: "Aspects to Track", hint: "One per line, in your own words.", placeholder: "Monthly price of each plan…", rows: 5 },
  { name: "max_pages", label: "Pages per Competitor", hint: "The most pages to read on each website in 1 scan. Each page uses 1 Firecrawl credit.", placeholder: "15…", inputMode: "numeric" },
];

export function BusinessForm({ initial }: { initial: FormState["values"] }) {
  const [state, action] = useActionState(saveBusiness, { values: initial, errors: {} });
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => { form.current?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus(); }, [state]);
  return (
    <form ref={form} action={action} noValidate className="grid gap-6"
      onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) e.currentTarget.requestSubmit(); }}>
      {INPUTS.map(({ name, label, hint, rows, ...input }) => {
        const error = state.errors[name];
        const shared = {
          ...input, id: name, name, autoComplete: "off", defaultValue: state.values[name], spellCheck: name !== "website" && name !== "competitors",
          "aria-invalid": !!error, "aria-describedby": [hint && `${name}-hint`, error && `${name}-error`].filter(Boolean).join(" ") || undefined, className: "input",
        };
        return (
          <div key={name}>
            <label htmlFor={name} className="font-medium">{label}</label>
            {hint && <p id={`${name}-hint`} className="muted text-sm">{hint}</p>}
            {rows ? <textarea {...shared} rows={rows} /> : <input {...shared} />}
            {error && <p id={`${name}-error`} role="alert" className="error mt-1 text-sm">{error}</p>}
          </div>
        );
      })}
      {state.message && <p role="alert" className="error">{state.message}</p>}
      <div><Submit primary>{state.values.competitors ? "Save & Read My Website" : "Save & Find Competitors"}</Submit></div>
    </form>
  );
}

export function AddCompetitor() {
  const [state, action] = useActionState(addCompetitor, {});
  return (
    <form action={action} noValidate className="mt-4">
      <label htmlFor="url" className="font-medium">Add a Competitor</label>
      <div className="flex gap-2">
        <input id="url" name="url" className="input" autoComplete="off" spellCheck={false} placeholder="https://competitor.com…" defaultValue={state.value}
          aria-invalid={!!state.error} aria-describedby={state.error ? "url-error" : undefined} />
        <Submit>Add</Submit>
      </div>
      {state.error && <p id="url-error" role="alert" className="error mt-1 text-sm">{state.error}</p>}
    </form>
  );
}

export function AspectEditor({ aspect }: { aspect: Aspect }) {
  const [note, setNote] = useState<{ text: string; bad: boolean } | null>(null);
  async function save(form: HTMLFormElement) {
    const f = new FormData(form), get = (k: string) => String(f.get(k) ?? "");
    try {
      const error = await saveAspect(aspect.id, { question: get("question"), value_type: get("value_type"), unit: get("unit"), page_kinds: get("page_kinds") });
      setNote({ text: error ?? "Saved", bad: !!error });
    } catch (e) {
      setNote({ text: `Not saved: ${e instanceof Error ? e.message : String(e)}`, bad: true });
    }
  }
  const id = (k: string) => `${k}-${aspect.id}`;
  return (
    <form className="border-t py-5" onChange={() => setNote(null)} onSubmit={(e) => { e.preventDefault(); void save(e.currentTarget); }}
      onBlur={(e) => { if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) void save(e.currentTarget); }}>
      <div className="flex items-baseline justify-between gap-4">
        <h3 className="min-w-0 break-words font-medium">{aspect.text}</h3>
        <p aria-live="polite" className={`shrink-0 text-sm ${note?.bad ? "error" : "muted"}`}>{note?.text}</p>
      </div>
      <div className="mt-2 grid gap-3 sm:grid-cols-[1fr_8rem_9rem]">
        <div className="text-sm"><label htmlFor={id("question")}>Question to answer</label><input id={id("question")} name="question" className="input" defaultValue={aspect.question ?? ""} /></div>
        <div className="text-sm"><label htmlFor={id("type")}>Type</label>
          <select id={id("type")} name="value_type" className="input" defaultValue={aspect.value_type ?? "text"}>{VALUE_TYPES.map((v) => <option key={v}>{v}</option>)}</select></div>
        <div className="text-sm"><label htmlFor={id("unit")}>Unit</label><input id={id("unit")} name="unit" className="input" placeholder="None…" defaultValue={aspect.unit ?? ""} /></div>
        <div className="text-sm sm:col-span-3"><label htmlFor={id("pages")}>Pages that may hold it</label><input id={id("pages")} name="page_kinds" className="input" defaultValue={aspect.page_kinds ?? ""} /></div>
      </div>
      <button type="submit" className="sr-only" tabIndex={-1}>Save</button>
    </form>
  );
}
