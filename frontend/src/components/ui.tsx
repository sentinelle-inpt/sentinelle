// Shared UI primitives (owner: M2). Keep them small; every feature reuses them.
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from "react";

const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");

export function Button({ variant = "primary", className, ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "danger" | "ghost" }) {
  const styles = {
    primary: "bg-indigo-600 text-white hover:bg-indigo-700 disabled:bg-indigo-300",
    secondary: "bg-white text-slate-700 border border-slate-300 hover:bg-slate-50 disabled:text-slate-400",
    danger: "bg-white text-red-600 border border-red-200 hover:bg-red-50",
    ghost: "text-slate-600 hover:bg-slate-100",
  }[variant];
  return <button {...p} className={cx("inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition disabled:cursor-not-allowed", styles, className)} />;
}

export function Card({ title, actions, children, className }: { title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cx("rounded-xl border border-slate-200 bg-white p-5 shadow-sm", className)}>
      {(title || actions) && (
        <div className="mb-4 flex items-center justify-between gap-3">
          {title && <h2 className="text-base font-semibold text-slate-800">{title}</h2>}
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

const STATUS: Record<string, string> = {
  completed: "bg-emerald-100 text-emerald-800", succeeded: "bg-emerald-100 text-emerald-800",
  partially_completed: "bg-amber-100 text-amber-800", partial: "bg-amber-100 text-amber-800",
  running: "bg-blue-100 text-blue-800", pending: "bg-slate-100 text-slate-700",
  failed: "bg-red-100 text-red-800", skipped: "bg-slate-200 text-slate-700", cancelled: "bg-slate-200 text-slate-700",
  draft: "bg-slate-100 text-slate-700", active: "bg-indigo-100 text-indigo-800", archived: "bg-slate-200 text-slate-600",
  in_stock: "bg-emerald-100 text-emerald-800", out_of_stock: "bg-red-100 text-red-800",
  on_order: "bg-amber-100 text-amber-800", on_request: "bg-amber-100 text-amber-800",
  rising: "bg-emerald-100 text-emerald-800", new: "bg-indigo-100 text-indigo-800", falling: "bg-red-100 text-red-800",
  stable: "bg-slate-100 text-slate-700", baseline: "bg-slate-100 text-slate-700",
  down: "bg-amber-100 text-amber-800", up: "bg-slate-200 text-slate-700", unchanged: "bg-slate-100 text-slate-600",
};

export function Badge({ value }: { value?: string | null }) {
  if (!value) return <span className="text-slate-400">—</span>;
  return <span className={cx("inline-block rounded-full px-2.5 py-0.5 text-xs font-medium", STATUS[value] ?? "bg-slate-100 text-slate-700")}>{value.replace(/_/g, " ")}</span>;
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium text-slate-700">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  );
}

const inputCls = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100";
export const Input = (p: InputHTMLAttributes<HTMLInputElement>) => <input {...p} className={cx(inputCls, p.className)} />;
export const Textarea = (p: TextareaHTMLAttributes<HTMLTextAreaElement>) => <textarea {...p} className={cx(inputCls, "font-mono", p.className)} />;
export const Select = (p: SelectHTMLAttributes<HTMLSelectElement>) => <select {...p} className={cx(inputCls, p.className)} />;

export function ErrorBox({ error }: { error: unknown }) {
  if (!error) return null;
  const e = error as { message?: string; details?: string[] };
  return (
    <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
      <p className="font-medium">{e.message ?? String(error)}</p>
      {e.details?.length ? <ul className="mt-1 list-disc pl-5">{e.details.map((d) => <li key={d}>{d}</li>)}</ul> : null}
    </div>
  );
}

export function Stat({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-slate-900">{value}</p>
      {sub && <p className="mt-0.5 text-xs text-slate-500">{sub}</p>}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="rounded-lg border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">{children}</p>;
}

export function Table({ head, children }: { head: ReactNode[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50"><tr>{head.map((h, i) => <th key={i} className="px-3 py-2 text-left font-medium text-slate-600">{h}</th>)}</tr></thead>
        <tbody className="divide-y divide-slate-100 bg-white">{children}</tbody>
      </table>
    </div>
  );
}

export const fmtDate = (d?: string | null) => (d ? new Date(d).toLocaleString() : "—");
export const fmtNum = (n?: number | null) => (n == null ? "—" : n.toLocaleString("fr-FR", { maximumFractionDigits: 2 }));
