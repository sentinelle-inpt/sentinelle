// Shared UI primitives, in the shadcn/ui style: plain elements, design tokens, no raw colours.
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { useTranslation } from "react-i18next";
import { cn } from "../lib/cn";

export { fmtDate, fmtNum, fmtPercent, fmtUsd } from "../lib/format";

export const buttonStyles = cva(
  "inline-flex items-center justify-center gap-2 rounded-md text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        primary: "bg-primary text-primary-foreground hover:bg-primary/90",
        secondary: "border border-input bg-card hover:bg-muted",
        danger: "border border-danger/40 bg-card text-danger hover:bg-danger-soft",
        ghost: "text-muted-foreground hover:bg-muted hover:text-foreground",
      },
      size: { md: "h-9 px-4", icon: "size-9" },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);

export function Button({ variant, size, className, type = "button", ...p }:
  ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof buttonStyles>) {
  return <button type={type} {...p} className={cn(buttonStyles({ variant, size }), className)} />;
}

export function Card({ title, actions, children, className }: { title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cn("min-w-0 rounded-xl border bg-card p-5 shadow-xs", className)}>
      {(title || actions) && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          {title && <h2 className="text-base font-semibold">{title}</h2>}
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

const TONE = {
  success: "bg-success-soft text-success", warning: "bg-warning-soft text-warning", danger: "bg-danger-soft text-danger",
  info: "bg-info-soft text-info", accent: "bg-accent text-accent-foreground", neutral: "bg-muted text-muted-foreground",
};
const STATUS: Record<string, keyof typeof TONE> = {
  completed: "success", sent: "success", ready: "success", reading: "info", done: "success", waiting: "warning", succeeded: "success", in_stock: "success", rising: "success",
  partially_completed: "warning", partial: "warning", on_order: "warning", on_request: "warning", down: "warning", currency_changed: "warning",
  approved: "success", imported: "success", proposed: "accent", drift: "danger", content: "info",
  failed: "danger", out_of_stock: "danger", falling: "danger", running: "info", active: "accent", new: "accent",
};

export function Tag({ tone = "neutral", children }: { tone?: keyof typeof TONE; children: ReactNode }) {
  return <span className={cn("inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium", TONE[tone])}>{children}</span>;
}

export function Badge({ value }: { value?: string | null }) {
  const { t } = useTranslation();
  if (!value) return <span className="text-muted-foreground">—</span>;
  return <Tag tone={STATUS[value]}>{t(`status.${value}`, { defaultValue: value.replace(/_/g, " ") })}</Tag>;
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-medium">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-muted-foreground">{hint}</span>}
    </label>
  );
}

const control = "w-full rounded-md border border-input bg-card px-3 py-2 text-sm placeholder:text-muted-foreground";
export const Input = (p: InputHTMLAttributes<HTMLInputElement>) => <input {...p} className={cn(control, p.className)} />;
export const Textarea = (p: TextareaHTMLAttributes<HTMLTextAreaElement>) => <textarea {...p} className={cn(control, "font-mono", p.className)} />;
export const Select = (p: SelectHTMLAttributes<HTMLSelectElement>) => <select {...p} className={cn(control, p.className)} />;

export function ErrorBox({ error }: { error: unknown }) {
  if (!error) return null;
  const e = error as { message?: string; details?: string[] };
  return (
    <div role="alert" className="rounded-lg border border-danger/30 bg-danger-soft px-4 py-3 text-sm text-danger">
      <p className="font-medium">{e.message ?? String(error)}</p>
      {e.details?.length ? <ul className="mt-1 list-disc ps-5">{e.details.map((d) => <li key={d}>{d}</li>)}</ul> : null}
    </div>
  );
}

export function Stat({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <div className="rounded-xl border bg-card p-4 shadow-xs">
      <p className="text-xs font-medium text-muted-foreground">{label}</p>
      <div className="mt-1 text-2xl font-semibold tabular-nums">{value}</div>
      {sub && <p className="mt-0.5 text-xs text-muted-foreground">{sub}</p>}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="rounded-xl border border-dashed border-input p-8 text-center text-sm text-muted-foreground">{children}</div>;
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn("animate-pulse rounded-lg bg-muted", className)} />;
}

export function Table({ head, children }: { head: ReactNode[]; children: ReactNode }) {
  return (
    // Focusable so that keyboard users can scroll a wide table.
    // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
    <div className="overflow-x-auto rounded-lg border" tabIndex={0}>
      <table className="min-w-full divide-y text-sm">
        <thead className="bg-muted"><tr>{head.map((h, i) => <th key={i} scope="col" className="px-3 py-2 text-start font-medium text-muted-foreground">{h}</th>)}</tr></thead>
        <tbody className="divide-y">{children}</tbody>
      </table>
    </div>
  );
}
