import type { Answer, Target, Value } from "@/lib/results";
import { ValueLink } from "./proof-panel";

export const pages = (n: number) => `${n} ${n === 1 ? "page" : "pages"}`;
export const typeOf = (a: Answer) => (JSON.parse(a.definition) as [string, string, string])[1];

export function AnswerCell({ target, answer, values }: { target: Target; answer?: Answer; values: Value[] }) {
  if (target.status === "failed") return <span className="error text-sm">No result. Open the company to see why.</span>;
  if (!answer) return <span className="muted text-sm">Not checked in this scan.</span>;
  if (answer.status === "not_found") return <span className="muted text-sm">Not found on {pages(answer.pages_checked)}{answer.note && `. ${answer.note}`}</span>;
  if (answer.status !== "found") return <span className="muted text-sm">{answer.note}</span>;
  return (
    <ul className="grid gap-1">
      {values.map((v) => (
        <li key={v.id}><ValueLink id={v.id}>{v.label && <span className="muted">{v.label}: </span>}{v.value}</ValueLink></li>
      ))}
    </ul>
  );
}
