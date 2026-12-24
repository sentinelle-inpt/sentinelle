"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useFormStatus } from "react-dom";

export function Submit({ children, primary = false, plain = false }: { children: React.ReactNode; primary?: boolean; plain?: boolean }) {
  const { pending } = useFormStatus();
  return (
    <button type="submit" disabled={pending} aria-busy={pending} className={plain ? "menu-item" : primary ? "btn btn-primary" : "btn"}>
      {pending && <span aria-hidden className="spinner" />}{children}
    </button>
  );
}

/** The browser's print window can also save a PDF. */
export function PrintButton() {
  return <button type="button" className="btn" onClick={() => window.print()}>Print or Save as PDF…</button>;
}

/** Reads the saved progress again while work is running. */
export function Refresh() {
  const router = useRouter();
  useEffect(() => {
    const timer = setInterval(() => router.refresh(), 1500);
    return () => clearInterval(timer);
  }, [router]);
  return null;
}
