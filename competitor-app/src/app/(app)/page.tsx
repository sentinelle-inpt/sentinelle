import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { requireBusiness } from "@/lib/auth";
import { nextScan } from "@/lib/auto-scan";
import { competitorsOf, latestJob, problemsOf } from "@/lib/db";
import { browserLocale } from "@/lib/locale";
import { answersOf, changesOf, comparisons, finishedScans, gaps, insightsOf, positions, scanValues, targetsOf, type Comparison } from "@/lib/results";
import { PrintButton, Refresh, Submit } from "../form-ui";
import { retryScan, scanAgain } from "./actions";
import { AnswerCell, pages, typeOf } from "./cell";
import { AnalysisView, Views } from "./analysis-view";
import { CoverageChart, DifferenceChart } from "./dashboard";
import { Gaps, PositionTable, Sentences, Sources } from "./findings";
import { ProofPanel, ValueLink } from "./proof-panel";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Comparison" };

export default async function ComparisonPage({ searchParams }: { searchParams: Promise<{ view?: string }> }) {
  const analysis = (await searchParams).view === "analysis";
  const b = await requireBusiness(), locale = await browserLocale();
  const job = latestJob(b.id, "scan"), [scan, before] = finishedScans(b.id);
  const confirmed = competitorsOf(b.id).filter((c) => c.status === "confirmed").length;
  if (!job && !scan) redirect("/setup");
  const running = job?.status === "running";
  const problems = job ? problemsOf(job.id) : [];
  const status = running
    ? <div className="mt-6"><Refresh /><p role="status" className="break-words"><span aria-hidden className="spinner" />{job.step}</p>
        <p className="muted text-sm">A scan takes a few minutes. You can close this page and come back.</p></div>
    : job?.status === "failed" && <div role="alert" className="mt-6"><p className="font-medium">The last scan stopped: {job.step}</p><p className="error break-words">{job.error}</p></div>;
  const notes = problems.length > 0 && (
    <details className="no-print mt-10" open={job?.status === "failed"}>
      <summary>Problems in the Last Scan ({problems.length})</summary>
      <ul className="list-disc pl-5">{problems.map((p) => <li key={p.id} className="break-words">{p.message}</li>)}</ul>
    </details>
  );
  if (!scan) return (
    <><h1 className="break-words" translate="no">{b.name}</h1>{status}
      {!running && <form action={retryScan} className="mt-6"><Submit primary>Retry</Submit></form>}{notes}</>
  );

  const targets = targetsOf(scan.id), answers = answersOf(scan.id), values = scanValues(scan.id), written = insightsOf(scan.id);
  const insights = written.filter((i) => i.kind === "insight"), actions = written.filter((i) => i.kind === "action");
  const standing = positions(scan.id), { missing, extra } = gaps(scan.id), next = nextScan(b);
  const { fair, unfair } = comparisons(scan.id), charts = fair.filter((c) => c.values.length >= 2);
  const aspects = [...new Map(answers.map((a) => [a.aspect_id, a])).values()];
  const changed = before ? targets.map((t) => ({ t, list: changesOf(t, scan, before) })).filter((x) => x.list.length) : [];
  const incomplete = targets.some((t) => t.status === "failed") || scan.insight_error || job?.status === "failed";
  const date = new Intl.DateTimeFormat(locale, { dateStyle: "long", timeStyle: "short" });
  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="break-words" translate="no">{b.name}</h1>
          <p className="muted mt-1">Compared with {targets.length - 1} {targets.length === 2 ? "competitor" : "competitors"} on <time dateTime={scan.finished_at}>{date.format(new Date(scan.finished_at))}</time></p>
        </div>
        {!running && (
          <div className="no-print sm:text-right">
            <div className="flex flex-wrap gap-2 sm:justify-end">
              {incomplete && <form action={retryScan}><Submit>{job?.status === "failed" ? "Continue the Last Scan" : "Retry What Failed"}</Submit></form>}
              <form action={scanAgain}><Submit primary>Scan Again</Submit></form>
            </div>
            <p className="muted mt-1 text-sm">A new scan reads up to {pages((confirmed + 1) * b.max_pages)}</p>
            {next && <p className="muted text-sm">Next weekly scan: {new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(next)}, if the app is running</p>}
          </div>
        )}
      </div>
      {status}
      <Views analysis={analysis} />
      <div className="no-print mt-6 flex flex-wrap gap-2"><a href={analysis ? "/export?list=products" : "/export"} download className="btn no-underline">{analysis ? "Export Products to Excel (CSV)" : "Export to Excel (CSV)"}</a><PrintButton /></div>
      {analysis ? <AnalysisView scan={scan} before={before} locale={locale} /> : <>
      <section aria-labelledby="insights" className="mt-8 max-w-3xl">
        <h2 id="insights" className="sr-only">Insights</h2>
        {insights.length > 0 && <Sentences list={insights} values={values} large />}
        {scan.insight_error && <p className="error break-words">Insights could not be written. {scan.insight_error}</p>}
        {!insights.length && !scan.insight_error && <p className="muted">No insight could be proven from the values of this scan.</p>}
      </section>
      {actions.length > 0 && (
        <section aria-labelledby="actions" className="mt-8 max-w-3xl">
          <h2 id="actions">Actions to Consider</h2>
          <p className="muted mb-3 text-sm">Suggested by Gemini from the values in this scan. The numbers open the values behind each one. You decide.</p>
          <Sentences list={actions} values={values} />
        </section>
      )}
      <section aria-labelledby="dashboard" className="mt-10">
        <h2 id="dashboard">Dashboard</h2>
        <div className="mt-4 grid gap-10 lg:grid-cols-2">
          <DifferenceChart list={standing} locale={locale} />
          <CoverageChart targets={targets} answers={answers} />
          {charts.map((c) => <Bars key={c.aspectId} data={c} locale={locale} />)}
        </div>
      </section>
      {/* Focusable so that the keyboard can scroll a wide table. */}
      <div className="mt-8 overflow-x-auto" tabIndex={0} role="region" aria-label="Comparison table">
        <table className="compare">
          <thead><tr><th scope="col">Aspect</th>{targets.map((t) => (
            <th key={t.id} scope="col" className={t.mine ? "mine" : undefined}><Link href={`/company/${t.id}`} translate="no">{t.name}</Link>{!!t.mine && <span className="block text-sm font-normal">Your business</span>}</th>
          ))}</tr></thead>
          <tbody>{aspects.map((a) => {
            const isNumber = ["money", "number"].includes(typeOf(a));
            return (
              <tr key={a.aspect_id}><th scope="row">{a.aspect}</th>{targets.map((t) => {
                const answer = answers.find((x) => x.target_id === t.id && x.aspect_id === a.aspect_id);
                return <td key={t.id} className={isNumber && answer?.status === "found" ? "text-right" : undefined}><AnswerCell target={t} answer={answer} values={values.filter((v) => v.answer_id === answer?.id)} /></td>;
              })}</tr>
            );
          })}</tbody>
        </table>
      </div>
      <PositionTable list={standing} locale={locale} />
      <Gaps missing={missing} extra={extra} values={values} />
      <section className="mt-10 max-w-3xl">
        <h2>What Changed</h2>
        {!before ? <p className="mt-2">Changes will appear after the next scan.</p>
          : !changed.length ? <p className="mt-2">Nothing changed since {date.format(new Date(before.finished_at))}.</p>
          : <ul className="mt-3">{changed.flatMap(({ t, list }) => list.map((c) => (
              <li key={`${t.id} ${c.aspect}`} className="break-words border-t py-3"><p><Link href={`/company/${t.id}`} translate="no" className="font-medium">{t.name}</Link>, {c.aspect}</p>
                <p>Now: {c.now}</p><p className="muted">Before: {c.before}</p>{c.otherCurrency && <p>The website showed another currency this time, so this may not be a price change.</p>}</li>
            )))}</ul>}
      </section>
      {unfair.length > 0 && <p className="muted mt-8 text-sm">Not drawn as charts: {unfair.map((u) => `“${u.aspect}”, because ${u.why}`).join("; ")}.</p>}
      {notes}
      <Sources values={values} locale={locale} />
      <ProofPanel values={values} locale={locale} />
      </>}
    </>
  );
}

function Bars({ data, locale }: { data: Comparison; locale: string }) {
  const max = Math.max(...data.values.map((v) => v.comparable!)), n = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 });
  const rows = data.values.toSorted((a, b) => a.comparable! - b.comparable!);
  return (
    <section>
      <h3 className="font-medium">{data.aspect}</h3>
      {data.unit && <p className="muted text-sm">In {data.unit}</p>}
      <ul className="mt-3 grid gap-2">
        {rows.map((v) => (
          <li key={v.id} className="grid grid-cols-[minmax(0,9rem)_1fr_auto] items-center gap-3">
            <span className={`truncate ${v.mine ? "font-semibold" : ""}`} title={v.company} translate="no">{v.company}</span>
            <span aria-hidden className="block h-4 border-l"><span className={`bar ${v.mine ? "bar-mine" : ""}`} style={{ width: `${max > 0 ? (v.comparable! / max) * 100 : 0}%` }} /></span>
            <ValueLink id={v.id} label={`${n.format(v.comparable!)} ${data.unit}, ${v.company}`}>{n.format(v.comparable!)}</ValueLink>
          </li>
        ))}
      </ul>
    </section>
  );
}
