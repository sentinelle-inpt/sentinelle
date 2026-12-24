import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireBusiness } from "@/lib/auth";
import { browserLocale } from "@/lib/locale";
import { answersOf, changesOf, finishedScans, historyOf, pagesOf, scanValues, targetsOf } from "@/lib/results";
import { Submit } from "../../../form-ui";
import { retryScan } from "../../actions";
import { AnswerCell, pages } from "../../cell";
import { ProofPanel } from "../../proof-panel";

export const dynamic = "force-dynamic";

async function load(id: string) {
  const b = await requireBusiness(), scans = finishedScans(b.id);
  const scan = scans.find((s) => targetsOf(s.id).some((t) => t.id === Number(id)));
  if (!scan) notFound();
  return { scans, scan, latest: scan === scans[0], before: scans[scans.indexOf(scan) + 1], target: targetsOf(scan.id).find((t) => t.id === Number(id))! };
}

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  return { title: (await load((await params).id)).target.name };
}

export default async function CompanyPage({ params }: { params: Promise<{ id: string }> }) {
  const { scans, scan, latest, before, target } = await load((await params).id), locale = await browserLocale();
  const answers = answersOf(scan.id).filter((a) => a.target_id === target.id), values = scanValues(scan.id).filter((v) => v.target_id === target.id);
  const read = pagesOf(target.id), changes = changesOf(target, scan, before);
  const history = historyOf(target.host, scans), aspects = [...new Map(history.flatMap((h) => h.answers).map((a) => [a.aspect_id, a.aspect]))];
  const date = new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" });
  return (
    <div className="max-w-3xl">
      <p><Link href="/">Comparison</Link></p>
      <h1 className="mt-4 break-words" translate="no">{target.name}</h1>
      <p className="mt-1"><a href={target.url} target="_blank" rel="noreferrer">{target.host}</a>{!!target.mine && " (your business)"}</p>
      {!latest && <p className="muted mt-2">This is an older scan, from {date.format(new Date(scan.finished_at))}.</p>}
      {target.status === "failed" && (
        <div className="mt-6"><p className="error break-words">{target.error}</p>
          {latest && <form action={retryScan} className="mt-4"><Submit primary>Retry</Submit></form>}</div>
      )}
      <section className="mt-8">
        <h2>Values</h2>
        <dl className="mt-3">
          {answers.map((a) => (
            <div key={a.id} className="grid gap-x-6 border-t py-3 sm:grid-cols-[14rem_1fr]">
              <dt className="break-words font-medium">{a.aspect}</dt>
              <dd className="min-w-0"><AnswerCell target={target} answer={a} values={values.filter((v) => v.answer_id === a.id)} />
                {a.status === "found" && a.note && <p className="muted mt-1 text-sm">{a.note}</p>}</dd>
            </div>
          ))}
        </dl>
      </section>
      <section className="mt-10">
        <h2>What Changed</h2>
        {!before ? <p className="mt-2">Changes will appear after the next scan.</p> : !changes.length ? <p className="mt-2">Nothing changed since {date.format(new Date(before.finished_at))}.</p> : (
          <ul className="mt-3">{changes.map((c) => (
            <li key={c.aspect} className="break-words border-t py-3"><p className="font-medium">{c.aspect}</p><p>Now: {c.now}</p><p className="muted">Before: {c.before}</p>{c.otherCurrency && <p>The website showed another currency this time, so this may not be a price change.</p>}</li>
          ))}</ul>
        )}
      </section>
      <section className="mt-10">
        <h2>History</h2>
        {history.length < 2 ? <p className="mt-2">The history will appear after 2 scans of this website.</p> : (
          <div className="mt-3 overflow-x-auto" tabIndex={0} role="region" aria-label="Values in each scan">
            <table className="compare">
              <thead><tr><th scope="col">Aspect</th>{history.map((h) => <th key={h.target.id} scope="col"><time dateTime={h.scan.finished_at}>{date.format(new Date(h.scan.finished_at))}</time></th>)}</tr></thead>
              <tbody>{aspects.map(([id, name]) => {
                const newest = history.flatMap((h) => h.answers).find((a) => a.aspect_id === id);
                return (
                  <tr key={id}><th scope="row">{name}</th>{history.map((h) => {
                    const answer = h.answers.find((a) => a.aspect_id === id);
                    return <td key={h.target.id}><AnswerCell target={h.target} answer={answer} values={h.values.filter((v) => v.answer_id === answer?.id)} />
                      {answer && newest && answer.definition !== newest.definition && <p className="muted text-sm">The question was different then.</p>}</td>;
                  })}</tr>
                );
              })}</tbody>
            </table>
          </div>
        )}
      </section>
      <section className="mt-10">
        <h2>Pages Read</h2>
        <p className="muted text-sm">{pages(read.filter((p) => !p.error).length)} read{read.some((p) => p.error) && `, ${pages(read.filter((p) => p.error).length)} failed`}</p>
        <ul className="mt-3">{read.map((p) => (
          <li key={p.id} className="border-t py-3">
            <p className="break-words"><a href={p.url} target="_blank" rel="noreferrer">{p.title || p.url}</a></p>
            <p className="muted break-all text-sm">{p.url}</p>
            {p.error ? <p className="error break-words text-sm">{p.error}</p> : <p className="muted text-sm"><time dateTime={p.scraped_at}>{date.format(new Date(p.scraped_at))}</time></p>}
          </li>
        ))}</ul>
      </section>
      <ProofPanel values={[...values, ...history.filter((h) => h.target.id !== target.id).flatMap((h) => h.values)]} locale={locale} />
    </div>
  );
}
