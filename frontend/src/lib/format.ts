import { currentLanguage } from "../i18n";

const locale = () => currentLanguage().locale;

export const fmtDate = (d?: string | null) =>
  d ? new Date(d).toLocaleString(locale(), { dateStyle: "medium", timeStyle: "short" }) : "—";
export const fmtNum = (n?: number | null) =>
  n == null ? "—" : n.toLocaleString(locale(), { maximumFractionDigits: 2 });
export const fmtUsd = (n: number) =>                       // small amounts matter: 0.014 must not read as 0.01
  n.toLocaleString(locale(), { style: "currency", currency: "USD", maximumFractionDigits: n > 0 && n < 1 ? 3 : 2 });
export const fmtPercent = (n?: number | null) =>          // n is already a percentage: 2.3 -> 2.3 %
  n == null ? "—" : (n / 100).toLocaleString(locale(), { style: "percent", maximumFractionDigits: 1 });
