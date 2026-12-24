import type { Metadata } from "next";
import Link from "next/link";
import { requireUser } from "@/lib/auth";
import { aspectsOf, competitorsOf, currentBusiness, latestJob, problemsOf } from "@/lib/db";
import { Refresh, Submit } from "../../form-ui";
import { confirmAndScan, retrySetup, setAutoScan, setRemoved } from "./actions";
import { AddCompetitor, AspectEditor, BusinessForm } from "./ui";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Setup" };

export default async function SetupPage({ searchParams }: { searchParams: Promise<{ edit?: string }> }) {
  const business = currentBusiness((await requireUser()).id);
  const { edit } = await searchParams;
  const job = business && latestJob(business.id, "setup");
  const scan = business && latestJob(business.id, "scan");
  const rivals = business ? competitorsOf(business.id) : [];
  if (!business || !job || (edit && job.status !== "running")) {
    return (
      <div className="max-w-3xl">
        <h1>Your Business</h1>
        <p className="muted mb-8 mt-2">Enter your business and what you want to compare. The app reads your website first, then looks for competitors.</p>
        <BusinessForm initial={business ? {
          name: business.name, website: business.website, category: business.category, country: business.country, language: business.language,
          max_pages: String(business.max_pages), aspects: aspectsOf(business.id).map((a) => a.text).join("\n"),
          competitors: rivals.filter((c) => c.source === "you" && c.status !== "removed").map((c) => c.url).join("\n"),
        } : { max_pages: "15" }} />
      </div>
    );
  }
  const problems = problemsOf(job.id);
  const problemList = problems.length > 0 && (
    <section className="mt-8">
      <h2>Not Everything Worked</h2>
      <ul className="mt-2 list-disc pl-5">{problems.map((p) => <li key={p.id} className="break-words">{p.message}</li>)}</ul>
    </section>
  );
  const top = (
    <div className="mb-8 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
      <h1 className="min-w-0 break-words" translate="no">{business.name}</h1>
      {job.status !== "running" && <Link href="/setup?edit=1">Edit Details</Link>}
    </div>
  );
  if (job.status === "running") return (
    <>{top}<Refresh /><p role="status" className="break-words"><span aria-hidden className="spinner" />{job.step}</p>
      <p className="muted mt-2">You can leave this page open or come back later.</p>{problemList}</>
  );
  if (job.status === "failed") return (
    <>{top}
      <div role="alert"><p className="font-medium">This step stopped: {job.step}</p><p className="error mt-1 break-words">{job.error}</p></div>
      <form action={retrySetup} className="mt-6"><Submit primary>Retry</Submit></form>{problemList}</>
  );

  const listed = rivals.filter((c) => c.status === "proposed" || c.status === "confirmed");
  const rejected = rivals.filter((c) => c.status === "rejected"), removed = rivals.filter((c) => c.status === "removed");
  return (
    <div className="max-w-3xl">
      {top}
      <section>
        <h2>Competitors to Compare</h2>
        {listed.length ? (
          <ul className="mt-3">
            {listed.map((c) => (
              <li key={c.id} className="flex items-start justify-between gap-4 border-t py-3">
                <div className="min-w-0 break-words">
                  <p><span className="font-medium" translate="no">{c.name}</span> <a href={c.url} target="_blank" rel="noreferrer" className="text-sm">{c.host}</a></p>
                  <p className="text-sm">{c.source === "you" ? "You added this website." : c.reason}</p>
                  {c.quote && c.source === "search" && <p className="muted text-sm">On its homepage: “{c.quote}”</p>}
                </div>
                <form action={setRemoved.bind(null, c.id, true)}><Submit>Remove<span className="sr-only"> {c.name}</span></Submit></form>
              </li>
            ))}
          </ul>
        ) : <p className="mt-2">No competitor in the list. Add 1 below, or edit your details and search again.</p>}
        <AddCompetitor />
        {[["Removed by You", removed] as const, ["Found, but Left Out", rejected] as const].map(([title, group]) => group.length > 0 && (
          <details key={title} className="mt-4">
            <summary>{title} ({group.length})</summary>
            <ul>{group.map((c) => (
              <li key={c.id} className="flex items-start justify-between gap-4 border-t py-3">
                <div className="min-w-0 break-words text-sm"><a href={c.url} target="_blank" rel="noreferrer">{c.host}</a>{c.reason && <p>{c.reason}</p>}</div>
                <form action={setRemoved.bind(null, c.id, false)}><Submit>Add<span className="sr-only"> {c.name}</span></Submit></form>
              </li>
            ))}</ul>
          </details>
        ))}
      </section>
      <section className="mt-10">
        <h2>What Each Aspect Means</h2>
        <p className="muted mb-4 mt-1">Check these before the scan. Changes save when you leave a field.</p>
        {aspectsOf(business.id).map((a) => <AspectEditor key={a.id} aspect={a} />)}
      </section>
      {problemList}
      <div className="mt-10 border-t pt-6">
        {scan?.status === "running" ? <p>A scan is running. <Link href="/">See Its Progress</Link></p> : listed.length > 0 && (
          <form action={confirmAndScan}>
            <p className="muted mb-3">Reads up to {(listed.length + 1) * business.max_pages} pages: {business.max_pages} on each website, yours included. Each page uses 1 Firecrawl credit.</p>
            <Submit primary>Confirm & Scan</Submit>
          </form>
        )}
      </div>
      <section className="mt-10 border-t pt-6">
        <h2>Weekly Scan</h2>
        <p className="muted mb-3 mt-1">{business.auto_scan
          ? `On. The app scans again 7 days after the last scan, if it is running then, and reads up to ${(listed.length + 1) * business.max_pages} pages each time.`
          : `Off. If you turn it on, the app scans again 7 days after the last scan, if it is running then. Each scan can use up to ${(listed.length + 1) * business.max_pages} Firecrawl credits for the pages.`}
          {!!business.auto_scan && !business.confirmed_at && " It waits until you confirm the list above with Confirm & Scan."}</p>
        <form action={setAutoScan.bind(null, !business.auto_scan)}><Submit>{business.auto_scan ? "Turn Off Weekly Scan" : "Turn On Weekly Scan"}</Submit></form>
      </section>
    </div>
  );
}
