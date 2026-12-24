"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, useRef } from "react";
import { normalize } from "@/lib/proof";
import type { Value } from "@/lib/results";

const withValue = (id: number | null) => {
  const p = new URLSearchParams(location.search);
  if (id === null) p.delete("v"); else p.set("v", String(id));
  return `${location.pathname}${p.size ? `?${p}` : ""}`;
};

export function ValueLink({ id, children, label }: { id: number; children: React.ReactNode; label?: string }) {
  const params = new URLSearchParams(useSearchParams());
  params.set("v", String(id));
  return (
    <a href={`?${params}`} aria-haspopup="dialog" aria-label={label} className="value" onClick={(e) => {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;
      e.preventDefault();
      history.pushState({ proof: true }, "", withValue(id));
    }}>{children}</a>
  );
}

/** Shows the proof of the value named in the address. A native dialog handles focus and the Esc key. */
export function ProofPanel({ values, locale }: { values: Value[]; locale: string }) {
  const id = Number(useSearchParams().get("v")), value = values.find((v) => v.id === id);
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = dialog.current;
    if (value && !d?.open) d?.showModal();
    if (!value && d?.open) d.close();
  }, [value]);
  const closed = () => {
    if (new URLSearchParams(location.search).has("v")) history.replaceState(null, "", withValue(null));
  };
  return (
    <dialog ref={dialog} className="panel" aria-labelledby="proof-title" onClose={closed} onClick={(e) => { if (e.target === e.currentTarget) e.currentTarget.close(); }}>
      {value && (
        <div className="p-6">
          <div className="flex items-start justify-between gap-4">
            <div className="min-w-0">
              <h2 id="proof-title" className="break-words">{value.aspect}</h2>
              <p className="muted" translate="no">{value.company}</p>
            </div>
            <button type="button" className="btn" onClick={() => dialog.current?.close()}>Close</button>
          </div>
          <p className="mt-6 break-words text-xl font-semibold">{value.label && <span className="muted block text-base font-normal">{value.label}</span>}{value.value}</p>
          <h3 className="mt-6 font-medium">Quote from the Page</h3>
          <blockquote className="mt-1 break-words" translate="no">“{normalize(value.quote)}”</blockquote>
          <h3 className="mt-6 font-medium">Source</h3>
          <p className="mt-1 break-words"><a href={value.url} target="_blank" rel="noreferrer">{value.title || value.url}</a></p>
          <p className="muted break-all text-sm">{value.url}</p>
          <h3 className="mt-6 font-medium">Read On</h3>
          <p className="mt-1"><time dateTime={value.scraped_at}>{new Intl.DateTimeFormat(locale, { dateStyle: "long", timeStyle: "short" }).format(new Date(value.scraped_at))}</time></p>
        </div>
      )}
    </dialog>
  );
}
